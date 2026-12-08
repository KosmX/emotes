package io.github.kosmx.emotes.common.tools;

import io.netty.buffer.ByteBuf;

import java.nio.ByteBuffer;

public class MathHelper {
    /**
     * If {@link ByteBuffer} is wrapped, it is safe to get the array
     * but if is direct manual read is required.
     * @param byteBuffer get the bytes from
     * @return the byte array
     */
    public static byte[] safeGetBytesFromBuffer(ByteBuffer byteBuffer) {
        if (byteBuffer.isDirect() || byteBuffer.isReadOnly()) {
            byte[] bytes = new byte[byteBuffer.remaining()];
            byteBuffer.get(bytes);
            return bytes;
        }
        else return byteBuffer.array();
    }

    public static byte[] readBytes(ByteBuf buf) {
        return readBytes(buf, buf.readableBytes());
    }

    public static byte[] readBytes(ByteBuf buf, int size) {
        byte[] bytes = new byte[size];
        buf.readBytes(bytes);
        return bytes;
    }
}
