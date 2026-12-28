package io.github.kosmx.emotes.arch.network.client.neoforge;

import io.github.kosmx.emotes.arch.network.client.ClientNetwork;
import net.minecraft.client.Minecraft;
import net.minecraft.client.multiplayer.ClientPacketListener;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.resources.Identifier;
import net.neoforged.neoforge.client.network.ClientPacketDistributor;

public final class ClientNetworkImpl extends ClientNetwork {
    @Override
    public boolean isServerChannelOpen(Identifier id) {
        ClientPacketListener connection = Minecraft.getInstance().getConnection();
        return connection != null && connection.hasChannel(id); // no connection in the main menu or while logging out
    }

    @Override
    public void sendPlayPacket(CustomPacketPayload payload) {
        ClientPacketDistributor.sendToServer(payload);
    }

    @Override
    public boolean isServiceActive() {
        try {
            Class.forName("net.neoforged.neoforge.client.network.ClientPacketDistributor");
            return true;
        } catch (Exception ex) {
            return false;
        }
    }
}
