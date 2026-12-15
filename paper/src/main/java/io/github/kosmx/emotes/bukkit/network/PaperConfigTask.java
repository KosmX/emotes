package io.github.kosmx.emotes.bukkit.network;

import io.github.kosmx.emotes.common.network.EmotePacket;
import io.github.kosmx.emotes.mc.network.ConfigTask;
import net.minecraft.network.protocol.Packet;
import net.minecraft.network.protocol.common.ClientboundPingPacket;
import org.jetbrains.annotations.NotNull;

import java.util.function.Consumer;

public class PaperConfigTask extends ConfigTask {
    public static final PaperConfigTask INSTANCE = new PaperConfigTask();
    public static final int PING_MAGIC_INT = 0xEC7AF7;

    private PaperConfigTask() {
        // no-op
    }

    @Override
    public void start(@NotNull Consumer<Packet<?>> consumer) {
        super.start(consumer);
        consumer.accept(new ClientboundPingPacket(PING_MAGIC_INT));
    }

    @Override
    protected Packet<?> convert(EmotePacket packet) {
        return BukkitNetworkInstance.convertEmotePacket(packet);
    }
}
