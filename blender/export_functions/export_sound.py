import os
import struct
import tempfile
from pathlib import Path

import bpy

SOUND_RATE = 48000
SOUND_BITRATE = 32000
SOUND_MIN_BITRATE = 6000
MAX_PACKET_SIZE = 1_048_576  # CommonData.MAX_PACKET_SIZE (1 MiB)
NETWORK_PACKET_LIMIT = MAX_PACKET_SIZE - 16  # ClientNetwork / McServerNetworkInstance.maxDataSize()
PACKET_SAFETY_MARGIN = 1024  # Small headroom for tiny-texture JXL / minor framing variance
SOUND_SIZE_LIMIT = NETWORK_PACKET_LIMIT - PACKET_SAFETY_MARGIN
SOUND_MAX_SECONDS = 10 * 60
SOUND_PEAK = 0.9


def _varint_size(value):
    """Return encoded byte length of an unsigned 32-bit Minecraft VarInt."""
    v = int(value) & 0xFFFFFFFF
    if v < (1 << 7):
        return 1
    if v < (1 << 14):
        return 2
    if v < (1 << 21):
        return 3
    if v < (1 << 28):
        return 4
    return 5


def _strip_sound_file(sound, temp_paths):
    if sound.packed_file is None:
        return bpy.path.abspath(sound.filepath, library=sound.library)

    with tempfile.NamedTemporaryFile(suffix=Path(sound.filepath).suffix, delete=False) as tmp:
        tmp.write(sound.packed_file.data)
    temp_paths.append(tmp.name)
    return tmp.name


# EBU R128 / ITU-R BS.1770 K-weighting at 48 kHz: a high shelf, then a high-pass.
_K_WEIGHTING = (
    ((1.53512485958697, -2.69169618940638, 1.19839281085285), (1.0, -1.69065929318241, 0.73248077421585)),
    ((1.0, -2.0, 1.0), (1.0, -1.99004745483398, 0.99007225036621)),
)
R128_REFERENCE_LUFS = -23.0


def _integrated_loudness(samples):
    import aud
    import numpy as np

    weighted = aud.Sound.buffer(samples, SOUND_RATE)
    for b, a in _K_WEIGHTING:
        weighted = weighted.filter(b, a)
    squared = weighted.data()[:, 0].astype(np.float64) ** 2
    block, step = SOUND_RATE * 4 // 10, SOUND_RATE // 10
    if len(squared) < block:
        return None
    sums = np.concatenate(([0.0], np.cumsum(squared)))
    starts = np.arange(0, len(squared) - block + 1, step)
    powers = (sums[starts + block] - sums[starts]) / block

    def loudness(power):
        return -0.691 + 10 * np.log10(power)

    with np.errstate(divide="ignore"):
        gated = powers[loudness(powers) > -70.0]
        if len(gated) == 0:
            return None
        gated = gated[loudness(gated) > loudness(gated.mean()) - 10.0]
    return float(loudness(gated.mean()))


def _ogg_crc(data):
    crc = 0
    for byte in data:
        crc = ((crc << 8) & 0xFFFFFFFF) ^ _OGG_CRC_TABLE[((crc >> 24) ^ byte) & 0xFF]
    return crc


def _make_ogg_crc_table():
    table = []
    for i in range(256):
        r = i << 24
        for _ in range(8):
            r = ((r << 1) ^ 0x04C11DB7) if r & 0x80000000 else (r << 1)
        table.append(r & 0xFFFFFFFF)
    return table


_OGG_CRC_TABLE = _make_ogg_crc_table()


def _ogg_page(header_type, granule, serial, sequence, segments, body):
    header = struct.pack("<4sBBqIIIB", b"OggS", 0, header_type, granule, serial, sequence, 0, len(segments))
    page = bytearray(header + bytes(segments) + body)
    struct.pack_into("<I", page, 22, _ogg_crc(page))
    return bytes(page)


def _parse_ogg_pages(data, path_label="<ogg>"):
    """Parse Ogg pages and return `(pages, tags_last_page)`."""
    pages = []
    pos = 0
    while pos < len(data):
        if data[pos:pos + 4] != b"OggS":
            raise RuntimeError(f"{path_label} isn't a valid Ogg file.")
        header_type, granule, serial, _, _, segment_count = struct.unpack_from("<BqIIIB", data, pos + 5)
        segments = data[pos + 27:pos + 27 + segment_count]
        body_start = pos + 27 + segment_count
        pos = body_start + sum(segments)
        pages.append((header_type, granule, serial, segments, data[body_start:pos]))

    tags_last_page = 1
    for tags_last_page in range(1, len(pages)):
        if pages[tags_last_page][3] and pages[tags_last_page][3][-1] < 255:
            break
    return pages, tags_last_page


def song_packet_wire_size(data, loop_sample=None):
    """Return exact `SongPacket` v3 wire size in bytes for raw Ogg Opus bytes."""
    pages, tags_last_page = _parse_ogg_pages(data)
    if len(pages) < 2 or len(pages[0][4]) < 18 or not pages[0][4].startswith(b"OpusHead"):
        raise RuntimeError("Missing valid OpusHead packet in Ogg Opus stream.")

    head = pages[0][4]
    pre_skip, = struct.unpack_from("<H", head, 10)
    output_gain, = struct.unpack_from("<h", head, 16)

    packet_lengths = []
    cur_len = 0
    for _, _, _, page_segments, _ in pages[tags_last_page + 1:]:
        for seg in page_segments:
            cur_len += seg
            if seg < 255:
                if cur_len > 0:
                    packet_lengths.append(cur_len)
                cur_len = 0
    if cur_len > 0:
        packet_lengths.append(cur_len)

    loop_encoded = (int(loop_sample) + 1) if (loop_sample is not None and loop_sample >= 0) else 0
    # 6B sub-packet header + preSkip/gain + endTrim (<=5760 -> <=2B) + loopStart + count + packet payloads
    return (
        6
        + _varint_size(((output_gain & 0xFFFF) << 16) | (pre_skip & 0xFFFF))
        + 2
        + _varint_size(loop_encoded)
        + _varint_size(len(packet_lengths))
        + sum(_varint_size(n) + n for n in packet_lengths)
    )


def _add_opus_tags(path, tags):
    """Add `tags` (name -> value) to the OpusTags packet of the Ogg Opus file at `path`."""
    data = Path(path).read_bytes()
    pages, tags_last_page = _parse_ogg_pages(data, path_label=str(path))
    tags_body = b"".join(pages[i][4] for i in range(1, tags_last_page + 1))

    vendor_length, = struct.unpack_from("<I", tags_body, 8)
    comments_pos = 12 + vendor_length
    comment_count, = struct.unpack_from("<I", tags_body, comments_pos)
    comments = []
    pos = comments_pos + 4
    for _ in range(comment_count):
        length, = struct.unpack_from("<I", tags_body, pos)
        comments.append(tags_body[pos + 4:pos + 4 + length])
        pos += 4 + length
    tag_names = {name.upper() for name in tags}
    comments = [c for c in comments if c.split(b"=", 1)[0].decode("utf-8", "replace").upper() not in tag_names]
    comments += [f"{name}={value}".encode("utf-8") for name, value in tags.items()]

    packet = tags_body[:comments_pos] + struct.pack("<I", len(comments))
    packet += b"".join(struct.pack("<I", len(c)) + c for c in comments)

    segments = [255] * (len(packet) // 255) + [len(packet) % 255]
    serial = pages[0][2]
    out = [data[:27 + len(pages[0][3]) + len(pages[0][4])]]
    body_pos = 0
    sequence = 1
    for i in range(0, len(segments), 255):
        page_segments = segments[i:i + 255]
        body = packet[body_pos:body_pos + sum(page_segments)]
        body_pos += len(body)
        out.append(_ogg_page(0 if i == 0 else 1, 0, serial, sequence, page_segments, body))
        sequence += 1
    for header_type, granule, page_serial, page_segments, body in pages[tags_last_page + 1:]:
        out.append(_ogg_page(header_type, granule, page_serial, sequence, page_segments, body))
        sequence += 1

    Path(path).write_bytes(b"".join(out))


def save_scene_sound(scene, frame_start, path, max_bytes, loop_start=None):
    import aud
    import numpy as np

    editor = scene.sequence_editor
    if editor is None:
        return 0

    framerate = scene.render.fps / scene.render.fps_base
    temp_paths = []
    mix = None

    try:
        for strip in editor.strips_all:
            if strip.type != 'SOUND' or strip.mute or strip.sound is None:
                continue
            if editor.channels[strip.channel].mute:
                continue

            play_start = max(strip.left_handle, frame_start)
            play_end = strip.right_handle
            if play_start >= play_end:
                continue
            file_time = lambda frame: (frame - strip.content_start) / framerate + strip.sound_offset

            sound = (
                aud.Sound(_strip_sound_file(strip.sound, temp_paths))
                .limit(file_time(play_start), file_time(play_end))
                .resample(SOUND_RATE, True)
                .rechannel(aud.CHANNELS_STEREO)
                .volume(strip.volume * scene.audio_volume)
                .delay((play_start - frame_start) / framerate)
            )
            mix = sound if mix is None else mix.mix(sound)

        if mix is None:
            return 0

        samples = mix.data().mean(axis=1, keepdims=True)
        peak = float(np.abs(samples).max(initial=0.0))
        if peak > SOUND_PEAK:
            samples *= SOUND_PEAK / peak
        samples = np.ascontiguousarray(samples, dtype=np.float32)
        mono = aud.Sound.buffer(samples, SOUND_RATE)

        seconds = len(samples) / SOUND_RATE
        if seconds > SOUND_MAX_SECONDS:
            print(f"WARNING: the sound is {seconds / 60:.1f} min long, Emotecraft only plays up to {SOUND_MAX_SECONDS // 60} min.")

        tags = {}
        if loop_start is not None:
            loop_sample = max(0, round(loop_start * SOUND_RATE))
            if loop_sample < len(samples):
                tags["LOOPSTART"] = loop_sample
            else:
                print("WARNING: the loop point is past the end of the sound, it will play once.")
        loudness = _integrated_loudness(samples)
        if loudness is not None:
            # Q7.8 fixed point dB, as in RFC 7845.
            tags["R128_TRACK_GAIN"] = max(-32768, min(32767, round((R128_REFERENCE_LUFS - loudness) * 256)))

        bitrate = SOUND_BITRATE
        while True:
            mono.write(str(path), SOUND_RATE, aud.CHANNELS_MONO, aud.FORMAT_S16,
                       aud.CONTAINER_OGG, aud.CODEC_OPUS, bitrate, 0)
            _add_opus_tags(path, tags)
            file_bytes = Path(path).read_bytes()
            file_size = len(file_bytes)
            wire_size = song_packet_wire_size(file_bytes, tags.get("LOOPSTART"))
            if wire_size <= max_bytes and file_size <= MAX_PACKET_SIZE:
                break
            if bitrate <= SOUND_MIN_BITRATE:
                os.remove(path)
                budget = min(max_bytes, MAX_PACKET_SIZE)
                raise RuntimeError(
                    f"The sound is too long to fit in {budget // 1000} KB even at the lowest quality, shorten it."
                )
            scale = min(max_bytes / max(1, wire_size), MAX_PACKET_SIZE / max(1, file_size))
            bitrate = max(SOUND_MIN_BITRATE, int(bitrate * scale * 0.95))

        print(f"Saved sound: {seconds:.1f} s, {bitrate // 1000} kbps, {file_size // 1000} KB file ({wire_size // 1000} KB wire), tags {tags}.")
        return wire_size
    finally:
        for temp_path in temp_paths:
            os.remove(temp_path)
