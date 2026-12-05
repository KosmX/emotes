package io.github.kosmx.emotes.server.serializer;

import com.zigythebird.playeranimcore.animation.Animation;
import com.zigythebird.playeranimcore.animation.AnimationImage;
import com.zigythebird.playeranimcore.animation.ExtraAnimationData;
import io.github.kosmx.emotes.common.CommonData;
import io.github.kosmx.emotes.common.network.objects.SongPacket;
import io.github.kosmx.emotes.common.opus.OpusSound;
import io.github.kosmx.emotes.common.tools.UUIDMap;
import org.redlance.smalt.MediaException;
import org.redlance.smalt.image.ImageFormat;

import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.file.FileVisitOption;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Collections;
import java.util.Map;
import java.util.stream.Stream;

/**
 * Serializing emotes.
 */
public class EmoteSerializer {
    public static final String FOLDER_PATH_KEY = "folderpath";
    public static final String BUILT_IN_KEY = "isBuiltin";
    public static final String FILENAME_KEY = "fileName";

    public static void serializeEmotes(UUIDMap<Animation> emotes, Path externalEmotes) throws IOException {
        try (Stream<Path> paths = Files.walk(externalEmotes, FileVisitOption.FOLLOW_LINKS)) {
            paths.filter(Files::isRegularFile).filter(
                    file -> UniversalEmoteSerializer.findReader(file.getFileName().toString()).isPresent()
            ).parallel().forEach(file -> {
                String folderPath = externalEmotes.relativize(file.getParent()).normalize()
                        .toString().replace(externalEmotes.getFileSystem().getSeparator(), "/");
                if (folderPath.startsWith("server") || folderPath.contains("_export")) {
                    return;
                }
                emotes.addAll(serializeExternalEmote(file, folderPath).values());
            });
        }
    }

    public static Map<String, Animation> serializeExternalEmote(Path file) {
        return EmoteSerializer.serializeExternalEmote(file, null);
    }

    public static Map<String, Animation> serializeExternalEmote(Path file, String folderPath) {
        String fileName = file.getFileName().toString();
        String baseFileName = getBaseName(fileName);

        try (InputStream reader = Files.newInputStream(file)) {
            Map<String, Animation> emotes = UniversalEmoteSerializer.readData(reader, fileName);
            for (Animation emote : emotes.values()) { // Avoid lambda
                ExtraAnimationData data = emote.data();
                if (folderPath != null && !folderPath.isBlank()) {
                    data.put(EmoteSerializer.FOLDER_PATH_KEY, folderPath);
                }
                data.put(EmoteSerializer.FILENAME_KEY, fileName);
                data.data().remove(EmoteSerializer.BUILT_IN_KEY);
                decodeIcon(data);
            }

            Path icon = file.getParent().resolve(baseFileName + ".png");
            if (Files.isRegularFile(icon)) {
                try (InputStream iconStream = Files.newInputStream(icon)) {
                    final AnimationImage image = AnimationImage.decode(iconStream, ImageFormat.PNG);

                    for (Animation emote : emotes.values()) { // Avoid lambda
                        emote.data().put("iconData", image);
                    }
                } catch (Throwable th) {
                    CommonData.LOGGER.warn("Error while reading icon: {}", icon.getFileName(), th);
                }
            }

            Path sound = file.getParent().resolve(baseFileName + ".opus");
            if (Files.isRegularFile(sound)) {
                try {
                    OpusSound opus = OpusSound.read(sound);

                    for (Animation emote : emotes.values()) { // Avoid lambda
                        emote.data().put(SongPacket.OPUS_KEY, opus);
                    }
                } catch (Throwable th) {
                    CommonData.LOGGER.warn("Error while reading sound: {}", sound.getFileName(), th);
                }
            }

            // Only passed through, so clients old enough to still play it keep their sound
            Path song = file.getParent().resolve(baseFileName + ".nbs");
            if (Files.isRegularFile(song)) {
                try {
                    if (Files.size(song) > CommonData.MAX_PACKET_SIZE) throw new IOException("Song is too big to send");
                    // Read-only, or the first send converts it in place under the others
                    ByteBuffer nbs = ByteBuffer.wrap(Files.readAllBytes(song)).asReadOnlyBuffer();

                    for (Animation emote : emotes.values()) { // Avoid lambda
                        emote.data().put(SongPacket.NBS_KEY, nbs);
                    }
                } catch (Throwable th) {
                    CommonData.LOGGER.warn("Error while reading song: {}", song.getFileName(), th);
                }
            }

            return emotes;
        } catch (Throwable th) {
            CommonData.LOGGER.warn("Error while importing external emote: {}", file.getFileName(), th);
            return Collections.emptyMap();
        }
    }

    /**
     * Decodes the icon an emote file carries, such as the one Blender exports into the JSON, when the file is read
     * rather than when the icon is first drawn. An icon that is not a valid PNG or JPEG XL image is dropped.
     */
    private static void decodeIcon(ExtraAnimationData data) {
        try {
            data.getImage("iconData"); // decodes it once and keeps the image in its place
        } catch (MediaException | IllegalArgumentException e) {
            CommonData.LOGGER.warn("Can't read the icon of emote {}", data.name(), e);
            data.data().remove("iconData");
        }
    }

    protected static String getBaseName(String fileName) {
        int i = fileName.lastIndexOf('.');
        if (i > 0) {
            fileName = fileName.substring(0, i);
        }

        return fileName;
    }
}
