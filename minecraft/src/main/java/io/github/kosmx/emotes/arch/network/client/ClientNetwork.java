package io.github.kosmx.emotes.arch.network.client;

import io.github.kosmx.emotes.PlatformTools;
import io.github.kosmx.emotes.arch.network.EmotePacketPayload;
import io.github.kosmx.emotes.arch.network.NetworkPlatformTools;
import io.github.kosmx.emotes.arch.screen.ingame.FastMenuScreen;
import io.github.kosmx.emotes.common.CommonData;
import io.github.kosmx.emotes.common.network.EmotePacket;
import io.github.kosmx.emotes.common.network.PacketConfig;
import io.github.kosmx.emotes.common.network.PacketTask;
import io.github.kosmx.emotes.common.network.objects.SongPacket;
import io.github.kosmx.emotes.main.EmoteHolder;
import io.github.kosmx.emotes.main.network.BaseClientNetwork;
import io.github.kosmx.emotes.main.network.ClientPacketManager;
import net.minecraft.client.Minecraft;
import net.minecraft.network.chat.Component;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.resources.Identifier;
import org.jetbrains.annotations.NotNull;
import org.jetbrains.annotations.Nullable;
import org.redlance.common.services.AdvancedService;
import org.redlance.common.services.ServiceUtils;

import java.util.function.Consumer;

/**
 * Don't forget to fire events:
 * - on player disconnect
 * - receive message (3x for 3 channels)
 * - handle configuration
 */
public abstract class ClientNetwork extends BaseClientNetwork implements AdvancedService {
    public static ClientNetwork INSTANCE = ServiceUtils.loadService(ClientNetwork.class);

    private volatile boolean isConfiguredNormally;

    @Override
    public boolean isActive() {
        return isServerChannelOpen(NetworkPlatformTools.EMOTE_CHANNEL_ID.id());
    }

    @Override
    public void sendMessage(EmotePacket.Builder builder, boolean updateVersions) {
        if (!isActive()) return;
        if (updateVersions) builder.setVersion(getVersions());

        EmotePacket writer = builder.build();
        sendPlayPacket(EmotePacketPayload.playPacket(writer));

        if (writer.data.emoteData != null && writer.data.skippedPackets.contains(PacketConfig.NBS_CONFIG)
                && (writer.data.emoteData.data().has(SongPacket.OPUS_KEY) || writer.data.emoteData.data().has(SongPacket.NBS_KEY))) {
            Minecraft.getInstance().execute(() -> PlatformTools.addToast(Component.translatable("emotecraft.song_too_big_to_send")));
        }
    }

    public abstract boolean isServerChannelOpen(Identifier id);
    public abstract void sendPlayPacket(CustomPacketPayload packet);

    /**
     *
     * @param packet received data
     * @param configPacketConsumer if config phase, packet consumer
     */
    @SuppressWarnings("unused")
    public void receiveStreamMessage(@NotNull EmotePacket packet, @Nullable Consumer<CustomPacketPayload> configPacketConsumer) {
        CommonData.LOGGER.error("Streaming message received!"); // TODO
    }

    public void receiveConfigMessage(@NotNull EmotePacket packet, @NotNull Consumer<CustomPacketPayload> consumer) {
        if (packet.data.purpose == PacketTask.CONFIG) {
            setVersions(packet.data.versions);
            consumer.accept(EmotePacketPayload.playPacket(createConfigurationPacket(false).build()));
            onConfigurationDone();
        } else if (packet.data.purpose == PacketTask.FILE) {
            EmoteHolder.addEmoteToList(packet.data.emoteData, this);
        } else {
            CommonData.LOGGER.warn("Invalid emotes packet type in configuration phase: {}", packet.data.purpose);
        }
    }

    /**
     * Used if the server has an outdated emotecraft that does not support the correct configuration
     * @deprecated Don't play on such servers
     */
    @Deprecated
    public void configureOnPlay(@NotNull Consumer<CustomPacketPayload> consumer) {
        if (!this.isConfiguredNormally && isActive()) {
            CommonData.LOGGER.warn("The server failed to configure the client, attempting to configure...");
            consumer.accept(EmotePacketPayload.playPacket(createConfigurationPacket(false).build()));
        }
    }

    @Override
    public void disconnect() {
        super.disconnect();
        this.isConfiguredNormally = false;
    }

    @Override
    public int maxDataSize() {
        return super.maxDataSize() - 16; // channel ID is 12, one extra int makes it 16 (string)
    }

    @Override
    protected void onConfigurationDone() {
        this.isConfiguredNormally = true;
        CommonData.LOGGER.info("The configuration of the {} is complete! {}", getClass().getName(), getVersions());
        if (ClientPacketManager.isInstanceOutdatedForStreaming(this)) {
            Minecraft.getInstance().execute(() -> PlatformTools.addToast(FastMenuScreen.WARN_DIFFERENT_SERVER));
        }
    }
}
