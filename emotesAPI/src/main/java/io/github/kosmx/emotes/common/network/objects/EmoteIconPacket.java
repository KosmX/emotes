package io.github.kosmx.emotes.common.network.objects;

import com.zigythebird.playeranimcore.animation.AnimationImage;
import com.zigythebird.playeranimcore.network.NetworkUtils;
import io.github.kosmx.emotes.common.network.PacketBound;
import io.github.kosmx.emotes.common.network.PacketConfig;
import io.github.kosmx.emotes.common.network.PacketTask;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufOutputStream;
import org.redlance.smalt.image.ImageFormat;

import java.io.IOException;
import java.util.Set;

public class EmoteIconPacket extends AbstractNetworkPacket {
    @Override
    public byte getID() {
        return PacketConfig.ICON_PACKET;
    }

    @Override
    public byte getVer() {
        return 0x13;
    }

    @Override
    public void read(ByteBuf byteBuf, NetData config, byte version) throws IOException {
        if (byteBuf.readableBytes() < Integer.BYTES) {
            throw new IOException("Invalid icon packet: missing size");
        }

        int size = byteBuf.readInt();
        if (size == 0 || (size < 0 && version < 0x13)) return;

        int length = Math.abs(size);
        if (length < 0 || length > byteBuf.readableBytes()) { // Integer.MIN_VALUE has no positive length
            throw new IOException("Invalid icon packet size: " + size);
        }

        if (version >= 0x13) { // Negative size = JPEG XL, positive size = PNG: the file PlayerAnimationLib sends
            ImageFormat format = size < 0 ? ImageFormat.JXL : ImageFormat.PNG;
            config.extraData.put("iconData", AnimationImage.read(byteBuf, length, format, NetworkUtils.MAX_TEXTURE_PIXELS));
        } else { // The PNG file an older version sends as it stored it
            config.extraData.put("iconData", AnimationImage.decode(byteBuf.readSlice(length).nioBuffer(), ImageFormat.PNG));
        }
    }

    @Override
    public void write(ByteBuf byteBuf, NetData config, byte version) throws IOException {
        assert config.emoteData != null;

        AnimationImage icon = config.emoteData.data().getImage("iconData");
        if (icon == null) {
            byteBuf.writeInt(0);
            return;
        }

        ImageFormat format = version >= 0x13 ? icon.network().format() : ImageFormat.PNG;
        int sizeIndex = byteBuf.writerIndex();
        byteBuf.writeInt(0);
        icon.write(format, new ByteBufOutputStream(byteBuf));
        int length = byteBuf.writerIndex() - sizeIndex - Integer.BYTES;
        byteBuf.setInt(sizeIndex, format == ImageFormat.JXL ? -length : length);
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
