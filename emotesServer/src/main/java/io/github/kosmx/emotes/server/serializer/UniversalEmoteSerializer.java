package io.github.kosmx.emotes.server.serializer;

import com.zigythebird.playeranimcore.animation.Animation;
import com.zigythebird.playeranimcore.animation.AnimationImage;
import io.github.kosmx.emotes.common.CommonData;
import io.github.kosmx.emotes.common.network.EmotePacket;
import io.github.kosmx.emotes.common.network.objects.SongPacket;
import io.github.kosmx.emotes.common.opus.OpusSound;
import io.github.kosmx.emotes.common.tools.UUIDMap;
import io.github.kosmx.emotes.server.config.Serializer;
import io.github.kosmx.emotes.server.serializer.type.*;

import io.github.kosmx.emotes.server.services.InstanceService;
import org.jetbrains.annotations.Nullable;
import org.redlance.common.services.ServiceUtils;
import org.redlance.smalt.image.ImageFormat;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import java.util.stream.Stream;

@SuppressWarnings("unused") // API
public class UniversalEmoteSerializer {
    public static final List<IReader> READERS = ServiceUtils.loadServicesSorted(IReader.class).toList();
    public static final List<IWriter> WRITERS = ServiceUtils.loadServicesSorted(IWriter.class).toList();

    public static final UUIDMap<Animation> SERVER_EMOTES = new UUIDMap<>(); // Emotes have stable hash function.
    public static final UUIDMap<Animation> HIDDEN_SERVER_EMOTES = new UUIDMap<>(); // server-side loaded but NOT streamed emotes.

    /**
     * Read an emote file
     * @param inputStream binary reader. No physical file needed
     * @param filename filename. can be null
     * @param format lowercase format string
     * @return Map of reader emotes.
     * @throws EmoteSerializerException If the file is not valid or cannot be readed.
     */
    public static Map<String, Animation> readData(InputStream inputStream, @Nullable String filename, String format) throws EmoteSerializerException {
        return UniversalEmoteSerializer.readData(inputStream, Objects.requireNonNullElse(filename, "emote." + format));
    }

    /**
     * Read an emote file
     * @param inputStream binary file reader
     * @param fileName filename. can NOT be null if no format parameter is supplied.
     * @return map of emotes
     * @throws EmoteSerializerException exception if something goes wrong
     */
    public static Map<String, Animation> readData(InputStream inputStream, String fileName) throws EmoteSerializerException {
        if (fileName == null || fileName.isEmpty()) {
            throw new IllegalArgumentException("filename can not be null if no format type was given");
        }

        try {
            return UniversalEmoteSerializer.findReader(fileName)
                    .orElseThrow(() -> new EmoteSerializerException("No known reader for format", fileName))
                    .read(inputStream, fileName);
        } catch (EmoteSerializerException e) {
            throw e; //We don't need to catch it.
        } catch (Throwable cause) {
            throw new EmoteSerializerException("Error has occurred while serializing an emote", fileName, cause);
        }
    }

    public static Optional<IReader> findReader(String fileName) {
        return UniversalEmoteSerializer.READERS.stream()
                .filter(reader -> reader.canRead(fileName))
                .findFirst();
    }

    private static final Comparator<IWriter> WRITTER_COMPARATOR = Comparator
            .comparingInt((IWriter w) -> w.onlyEmoteFile() ? 0 : 1)
            .thenComparingInt(w -> w.possibleDataLoss() ? 0 : 1);

    public static IWriter findWriter(@Nullable String fileName) throws EmoteSerializerException {
        return UniversalEmoteSerializer.WRITERS.stream()
                .filter(writer -> fileName == null || writer.canWrite(fileName))
                .max(WRITTER_COMPARATOR)
                .orElseThrow(() -> new EmoteSerializerException("No writer has been found!", null));
    }

    /**
     * Write emote into an OStream
     * @param stream output stream
     * @param emote emote
     * @param fileName target format.
     * @throws EmoteSerializerException this is a dangerous task, can go wrong
     */
    public static void writeKeyframeAnimation(OutputStream stream, Animation emote, String fileName) throws EmoteSerializerException {
        IWriter writer = UniversalEmoteSerializer.findWriter(fileName);
        if (writer.possibleDataLoss()) CommonData.LOGGER.warn("Writing in {} format may result in data loss or incorrect playback of the final file!", writer.getExtension());
        writer.write(emote, stream, fileName);
    }

    /**
     * @return UUIDs of emotes that are removed after a reload
     */
    public static Set<UUID> loadEmotes() {
        Set<UUID> oldServerEmotes = new HashSet<>(SERVER_EMOTES.keySet());
        SERVER_EMOTES.clear();
        HIDDEN_SERVER_EMOTES.clear();

        serializeInternalJson("waving");
        serializeInternalJson("clap");
        serializeInternalJson("crying");
        serializeInternalJson("point");
        serializeInternalJson("here");
        serializeInternalJson("palm");
        serializeInternalJson("backflip");
        serializeInternalJson("roblox_potion_dance");
        serializeInternalJson("kazotsky_kick");
        serializeInternalJson("twerk");
        serializeInternalJson("club_penguin_dance");
        serializeInternalJson("take_the_l");
        serializeInternalJson("caramell_dance");
        serializeInternalJson("lets_groove");
        serializeInternalJson("rock_paper_scissors");

        Path path = InstanceService.INSTANCE.getExternalEmoteDir();
        if (!Files.isDirectory(path)) {
            try {
                Files.createDirectories(path);
            } catch(IOException ignored) {}
        }

        try {
            EmoteSerializer.serializeEmotes(Serializer.getConfig().loadEmotesServerSide.get() ? SERVER_EMOTES : HIDDEN_SERVER_EMOTES, path);
        } catch (IOException e) {
            CommonData.LOGGER.warn("Failed to walk emotes!", e);
        }

        Path serverEmotesDir = path.resolve("server");
        if (Files.isDirectory(serverEmotesDir)) {
            try {
                EmoteSerializer.serializeEmotes(SERVER_EMOTES, serverEmotesDir);
            } catch (IOException e) {
                CommonData.LOGGER.warn("Failed to walk server emotes!", e);
            }
        }

        oldServerEmotes.removeAll(SERVER_EMOTES.keySet());
        return oldServerEmotes;
    }

    private static void serializeInternalJson(String name) {
        if (!Serializer.getConfig().loadBuiltinEmotes.get()) {
            return;
        }
        try (InputStream stream = UniversalEmoteSerializer.class.getClassLoader().getResourceAsStream("assets/" + CommonData.MOD_ID + "/emotes/" + name + ".json")) {
            Map<String, Animation> emotes = UniversalEmoteSerializer.readData(stream, name + ".json");

            for (Animation emote : emotes.values()) {
                emote.data().put(EmoteSerializer.BUILT_IN_KEY, true);

                try (InputStream iconStream = UniversalEmoteSerializer.class.getClassLoader().getResourceAsStream("assets/" + CommonData.MOD_ID + "/emotes/" + name + ".png")) {
                    if (iconStream != null) {
                        emote.data().put("iconData", AnimationImage.decode(iconStream, ImageFormat.PNG));
                    }
                } catch (Throwable th) { // an icon the mod cannot read should not cost the emote itself
                    CommonData.LOGGER.warn("Error while reading built-in icon: {}", name, th);
                }

                try (InputStream soundStream = UniversalEmoteSerializer.class.getClassLoader().getResourceAsStream("assets/" + CommonData.MOD_ID + "/emotes/" + name + ".opus")) {
                    if (soundStream != null) {
                        emote.data().put(SongPacket.OPUS_KEY, OpusSound.read(soundStream));
                    }
                } catch (Throwable th) { // a sound the mod cannot read should not cost the emote itself
                    CommonData.LOGGER.warn("Error while reading built-in sound: {}", name, th);
                }
            }

            HIDDEN_SERVER_EMOTES.addAll(emotes.values());
        } catch (EmoteSerializerException | IOException e) {
            CommonData.LOGGER.warn("Failed to load built-in emote!", e);
        }
    }

    /**
     * Get the emote by its UUID
     * @param uuid Emotes UUID
     * @return Emote or null if no such emote
     */
    @Nullable
    public static Animation getEmote(UUID uuid) {
        return SERVER_EMOTES.getOrDefault(uuid, HIDDEN_SERVER_EMOTES.get(uuid));
    }

    /**
     * Returns a copy of the list of all loaded emotes
     * @return all server-side loaded emotes
     */
    public static UUIDMap<Animation> getLoadedEmotes() {
        UUIDMap<Animation> map = new UUIDMap<>();
        map.putAll(UniversalEmoteSerializer.HIDDEN_SERVER_EMOTES);
        map.putAll(UniversalEmoteSerializer.SERVER_EMOTES);
        return map;
    }

    public static Stream<EmotePacket.Builder> preparePackets() {
        return UniversalEmoteSerializer.SERVER_EMOTES.values().stream().map(emote -> {
            try {
                return new EmotePacket.Builder().configureToSaveEmote(emote);
            } catch (Throwable e) {
                CommonData.LOGGER.warn("Failed to prepare emote packet!", e);
                return null;
            }
        }).filter(Objects::nonNull);
    }
}
