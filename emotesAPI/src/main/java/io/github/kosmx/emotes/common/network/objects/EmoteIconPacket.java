package io.github.kosmx.emotes.common.network.objects;

import io.github.kosmx.emotes.common.network.PacketBound;
import io.github.kosmx.emotes.common.network.PacketConfig;
import io.github.kosmx.emotes.common.network.PacketTask;
import io.github.kosmx.emotes.common.tools.MathHelper;
import io.netty.buffer.ByteBuf;
import org.redlance.platformtools.webp.decoder.DecodedImage;

import java.io.IOException;
import java.util.Set;

public class EmoteIconPacket extends AbstractNetworkPacket {
    @Override
    public byte getID() {
        return PacketConfig.ICON_PACKET;
    }

    @Override
    public byte getVer() {
        return 0x12;
    }

    @Override
    public void read(ByteBuf byteBuf, NetData config, byte version) throws IOException {
        if (byteBuf.readableBytes() < Integer.BYTES) {
            throw new IOException("Invalid icon packet: missing size");
        }

        int size = byteBuf.readInt();
        if (size <= 0) return;

        if (size > byteBuf.readableBytes()) {
            throw new IOException("Invalid icon packet size: " + size);
        }

        byte[] iconData = MathHelper.readBytes(byteBuf, size);
        config.extraData.put("iconData", DecodedImage.fromPng(iconData));
    }

    @Override
    public void write(ByteBuf byteBuf, NetData config, byte version) throws IOException {
        assert config.emoteData != null;

        DecodedImage iconData = config.emoteData.data().getImage("iconData");
        if (iconData == null) {
            byteBuf.writeInt(0);
            return;
        }

        byte[] pngData = iconData.toPng();
        byteBuf.writeInt(pngData.length);
        byteBuf.writeBytes(pngData);
    }

    @Override
    public boolean doWrite(NetData config) {
        return config.purpose == PacketTask.FILE && config.emoteData != null && config.emoteData.data().has("iconData");
    }

    @Override
    public boolean isOptional() {
        return true;
    }

    @Override
    public Set<PacketBound> boundsTo() {
        return PacketBound.TO_CLIENT;
    }
}
