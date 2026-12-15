package io.github.kosmx.emotes.mc263Plus;

import com.mojang.authlib.exceptions.AuthenticationException;
import com.mojang.blaze3d.Blaze3D;
import com.mojang.blaze3d.buffers.Std140Builder;
import com.mojang.blaze3d.pipeline.RenderTarget;
import com.mojang.blaze3d.pipeline.TextureTarget;
import com.mojang.blaze3d.platform.InputConstants;
import com.mojang.renderpearl.api.GpuFormat;
import com.mojang.renderpearl.api.buffers.GpuBuffer;
import com.mojang.renderpearl.api.buffers.GpuBufferSlice;
import io.github.kosmx.emotes.arch.Mc262PlusVersionCompat;
import net.minecraft.client.Minecraft;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.client.renderer.MappableRingBuffer;
import net.minecraft.util.Mth;

import java.net.URI;
import java.nio.file.Path;
import java.util.OptionalInt;
import java.util.UUID;
import java.util.function.Supplier;

public interface Mc263PlusVersionCompat extends Mc262PlusVersionCompat {
    @Override
    default void openPath(Path path) {
        Blaze3D.openPath(path);
    }

    @Override
    default void openUri(URI uri) {
        Blaze3D.openUri(uri);
    }

    @Override
    default float smoothstep(float x) {
        return Mth.smoothstep(x);
    }

    @Override
    default OptionalInt getNumericKeyValue(KeyEvent keyEvent) {
        return InputConstants.getKey(keyEvent).getNumericKeyValue();
    }

    @Override
    default int getKeyB() {
        return InputConstants.KEY_B;
    }

    @Override
    default int getMouseButtonLeft() {
        return InputConstants.MOUSE_BUTTON_LEFT;
    }

    @Override
    default int getMouseButtonRight() {
        return InputConstants.MOUSE_BUTTON_RIGHT;
    }

    @Override
    default void joinServer(Minecraft mc, UUID profileId, String accessToken, String serverId) throws AuthenticationException {
        mc.services().sessionService().joinServer(profileId, accessToken, serverId);
    }

    @Override
    default RenderTarget createModalBlurTarget(String label, int width, int height) {
        return new TextureTarget(label, width, height, GpuFormat.RGBA8_UNORM, null);
    }

    @Override
    default MappableRingBuffer createUniformRingBuffer(Supplier<String> label, int size) {
        return new MappableRingBuffer(label, GpuBuffer.USAGE_UNIFORM | GpuBuffer.USAGE_MAP_WRITE, size);
    }

    @Override
    default void writeBlurSamplerInfo(MappableRingBuffer info, int width, int height) {
        try (GpuBufferSlice.MappedView view = info.currentBuffer().map(false, true)) {
            Std140Builder.intoBuffer(view.data()).putVec2(width, height).putVec2(width, height);
        }
    }

    @Override
    default void writeBlurConfig(MappableRingBuffer config, float dirX, float dirY, float radius) {
        try (GpuBufferSlice.MappedView view = config.currentBuffer().map(false, true)) {
            Std140Builder.intoBuffer(view.data()).putVec2(dirX, dirY).putFloat(radius);
        }
    }
}
