package io.github.kosmx.emotes.testing.common;

import com.zigythebird.playeranimcore.animation.AnimationImage;
import io.github.kosmx.emotes.common.network.PacketTask;
import io.github.kosmx.emotes.common.network.objects.EmoteIconPacket;
import io.github.kosmx.emotes.common.network.objects.NetData;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufUtil;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;
import org.redlance.smalt.image.ImageFormat;
import org.redlance.smalt.image.RgbaPicture;
import org.redlance.smalt.image.png.PngEncoder;

import java.io.IOException;

import static org.junit.jupiter.api.Assertions.*;

class EmoteIconPacketTest {
    private static final byte LEGACY = 0x12;
    private static final byte CURRENT = 0x13;

    private static byte[] png() {
        int[] argb = {0xFF112233, 0x00445566, 0x80778899, 0xFFAABBCC};
        byte[] rgba = new byte[argb.length * 4];
        for (int i = 0; i < argb.length; i++) {
            rgba[i * 4] = (byte) (argb[i] >> 16);
            rgba[i * 4 + 1] = (byte) (argb[i] >> 8);
            rgba[i * 4 + 2] = (byte) argb[i];
            rgba[i * 4 + 3] = (byte) (argb[i] >>> 24);
        }
        return PngEncoder.encode(RgbaPicture.of(2, 2, 8, rgba, true));
    }

    private static ByteBuf write(AnimationImage icon, byte version) throws IOException {
        NetData source = new NetData();
        source.purpose = PacketTask.FILE;
        source.emoteData = RandomEmoteData.generateEmotes().left();
        source.emoteData.data().put("iconData", icon);
        ByteBuf buf = Unpooled.buffer();
        new EmoteIconPacket().write(buf, source, version);
        return buf;
    }

    private static Object read(ByteBuf buf, byte version) throws IOException {
        NetData target = new NetData();
        target.purpose = PacketTask.FILE;
        target.emoteData = RandomEmoteData.generateEmotes().left();
        new EmoteIconPacket().read(buf, target, version);
        assertTrue(target.prepareAndValidate());
        return target.emoteData.data().getRaw("iconData");
    }

    @Test
    void olderVersionsGetPng() throws IOException {
        AnimationImage icon = AnimationImage.decode(png(), ImageFormat.PNG);
        ByteBuf buf = write(icon, LEGACY);
        try {
            int size = buf.getInt(buf.readerIndex());
            assertTrue(size > 0, "a PNG file has a positive size");
            assertEquals(size, buf.readableBytes() - Integer.BYTES);
            assertEquals(icon, read(buf, LEGACY));
        } finally {
            buf.release();
        }
    }

    @Test
    void currentVersionGetsTheJpegXlFileTheIconIsSentAs() throws IOException {
        AnimationImage icon = AnimationImage.decode(png(), ImageFormat.PNG);
        ByteBuf buf = write(icon, CURRENT);
        try {
            byte[] file = ByteBufUtil.getBytes(icon.network().bytes());
            assertEquals(-file.length, buf.getInt(buf.readerIndex()), "a JPEG XL file has a negative size");
            assertArrayEquals(file, ByteBufUtil.getBytes(buf, buf.readerIndex() + Integer.BYTES, file.length));
            AnimationImage received = (AnimationImage) read(buf, CURRENT);
            assertEquals(icon, received);
            assertFalse(buf.isReadable());
        } finally {
            buf.release();
        }
    }

    @Test
    void receivedPngIsForwardedAsItCame() throws IOException {
        byte[] png = png();
        ByteBuf packet = Unpooled.buffer();
        packet.writeInt(png.length).writeBytes(png);
        ByteBuf forwarded = null;
        try {
            AnimationImage icon = (AnimationImage) read(packet.duplicate(), CURRENT);
            forwarded = write(icon, CURRENT);
            assertEquals(packet, forwarded);
        } finally {
            packet.release();
            if (forwarded != null) forwarded.release();
        }
    }

    @Test
    void olderVersionsIgnoreANegativeSize() throws IOException {
        ByteBuf buf = Unpooled.buffer();
        buf.writeInt(-4).writeInt(0);
        try {
            assertNull(read(buf, LEGACY));
        } finally {
            buf.release();
        }
    }

    @Test
    void refusesASizeWithoutALength() {
        ByteBuf buf = Unpooled.buffer();
        buf.writeInt(Integer.MIN_VALUE);
        try {
            assertThrows(IOException.class, () -> read(buf, CURRENT));
        } finally {
            buf.release();
        }
    }
}
