package io.github.kosmx.emotes.bukkit.fuckery;

import io.github.kosmx.emotes.bukkit.BukkitWrapper;
import io.github.kosmx.emotes.bukkit.network.ServerSideEmotePlay;
import io.github.kosmx.emotes.common.CommonData;
import io.github.kosmx.emotes.mc.McUtils;
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToMessageDecoder;
import net.minecraft.network.Connection;
import net.minecraft.network.FriendlyByteBuf;
import net.minecraft.network.HandlerNames;
import net.minecraft.network.PacketListener;
import net.minecraft.network.ProtocolInfo;
import net.minecraft.network.protocol.PacketType;
import net.minecraft.network.protocol.common.CommonPacketTypes;
import net.minecraft.network.protocol.configuration.ConfigurationProtocols;
import net.minecraft.network.protocol.game.GameProtocols;
import net.minecraft.resources.Identifier;
import net.minecraft.server.network.ServerConfigurationPacketListenerImpl;
import net.minecraft.server.network.ServerGamePacketListenerImpl;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

@ChannelHandler.Sharable
public class EmotePayloadHandler extends MessageToMessageDecoder<ByteBuf> {
    public static final EmotePayloadHandler INSTANCE = new EmotePayloadHandler();

    public static final Identifier PLAY_PAYLOAD = McUtils.newIdentifier(CommonData.playEmoteID);
    private static final int CONFIG_PAYLOAD_ID = packetId(ConfigurationProtocols.SERVERBOUND_TEMPLATE, CommonPacketTypes.SERVERBOUND_CUSTOM_PAYLOAD);
    private static final int GAME_PAYLOAD_ID = packetId(GameProtocols.SERVERBOUND_TEMPLATE, CommonPacketTypes.SERVERBOUND_CUSTOM_PAYLOAD);
    private static final int CONFIG_PONG_ID = packetId(ConfigurationProtocols.SERVERBOUND_TEMPLATE, CommonPacketTypes.SERVERBOUND_PONG);

    private EmotePayloadHandler() {
        // no-op
    }

    @Override
    protected void decode(ChannelHandlerContext ctx, ByteBuf in, List<Object> out) {
        if (in.readableBytes() == 0 || !ctx.channel().isActive() || !ctx.channel().config().isAutoRead()) {
            out.add(in.retain());
            return;
        }

        if (!(ctx.pipeline().get(HandlerNames.PACKET_HANDLER) instanceof Connection connection)) {
            out.add(in.retain());
            return;
        }

        PacketListener listener = connection.getPacketListener();
        int payloadId;
        if (listener instanceof ServerConfigurationPacketListenerImpl) {
            payloadId = CONFIG_PAYLOAD_ID;
        } else if (listener instanceof ServerGamePacketListenerImpl) {
            payloadId = GAME_PAYLOAD_ID;
        } else {
            out.add(in.retain());
            return;
        }

        int readerIndex = in.readerIndex();
        FriendlyByteBuf buf = new FriendlyByteBuf(in);
        int packetId = buf.readVarInt();

        if (packetId == payloadId) {
            if (PLAY_PAYLOAD.equals(buf.readIdentifier())) {
                int i = buf.readableBytes();
                if (i <= 0 || i > CommonData.MAX_PACKET_SIZE) {
                    throw new IllegalArgumentException("Payload may not be larger than " + CommonData.MAX_PACKET_SIZE + " bytes");
                }

                byte[] data = new byte[i];
                buf.readBytes(data);

                if (listener instanceof ServerConfigurationPacketListenerImpl impl) {
                    ServerSideEmotePlay.getInstance().onConfigMessageReceived(impl, data);
                } else if (listener instanceof ServerGamePacketListenerImpl impl) {
                    ServerSideEmotePlay.getInstance().registerPlayer(impl.player); // Force register
                    ServerSideEmotePlay.getInstance().onPluginMessageReceived(BukkitWrapper.EMOTE_PACKET, impl.getCraftPlayer(), data);
                }
                return;
            }
        } else if (packetId == CONFIG_PONG_ID && listener instanceof ServerConfigurationPacketListenerImpl impl) {
            ServerSideEmotePlay.getInstance().onPongMessageReceived(impl, buf.readInt());
        }

        in.readerIndex(readerIndex);
        out.add(in.retain());
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        // Clean up config-phase bookkeeping for connections that drop before completing/aborting the emote config task
        if (ctx.pipeline().get(HandlerNames.PACKET_HANDLER) instanceof Connection connection) {
            ServerSideEmotePlay.getInstance().onConnectionClosed(connection);
        }
        super.channelInactive(ctx);
    }

    private static int packetId(ProtocolInfo.DetailsProvider protocol, PacketType<?> target) {
        Map<PacketType<?>, Integer> ids = new HashMap<>();
        protocol.details().listPackets(ids::put);
        return Objects.requireNonNull(ids.get(target), () -> "Packet " + target + " not found in " + protocol.details().id());
    }
}
