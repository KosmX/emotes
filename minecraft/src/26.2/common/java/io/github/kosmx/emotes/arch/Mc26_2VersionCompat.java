package io.github.kosmx.emotes.arch;

import com.mojang.blaze3d.GpuFormat;
import com.mojang.blaze3d.buffers.GpuBufferSlice;
import com.mojang.blaze3d.buffers.Std140Builder;
import com.mojang.blaze3d.pipeline.RenderTarget;
import com.mojang.blaze3d.pipeline.TextureTarget;
import com.mojang.blaze3d.systems.RenderPass;
import com.mojang.blaze3d.systems.RenderSystem;
import com.mojang.blaze3d.textures.FilterMode;
import io.github.kosmx.emotes.arch.gui.blur.ModalBlur;
import io.github.kosmx.emotes.arch.gui.blur.ModalBlur262;
import io.github.kosmx.emotes.arch.screen.utils.UnsafeClientLevel262To263;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.client.renderer.MappableRingBuffer;
import net.minecraft.client.renderer.RenderPipelines;

import java.util.Optional;
import java.util.OptionalDouble;

public final class Mc26_2VersionCompat implements Pre263VersionCompat, Mc262PlusVersionCompat {
    @Override
    public ClientLevel getUnsafeClientLevel() {
        return UnsafeClientLevel262To263.INSTANCE;
    }

    @Override
    public void registerFabricRenderPipelines() {
        RenderPipelines.register(ModalBlur262.PIPELINE);
    }

    @Override
    public RenderTarget createModalBlurTarget(String label, int width, int height) {
        return new TextureTarget(label, width, height, false, GpuFormat.RGBA8_UNORM);
    }

    @Override
    public void writeBlurSamplerInfo(MappableRingBuffer info, int width, int height) {
        try (GpuBufferSlice.MappedView view = info.currentBuffer().map(false, true)) {
            Std140Builder.intoBuffer(view.data()).putVec2(width, height).putVec2(width, height);
        }
    }

    @Override
    public void writeBlurConfig(MappableRingBuffer config, float dirX, float dirY, float radius) {
        try (GpuBufferSlice.MappedView view = config.currentBuffer().map(false, true)) {
            Std140Builder.intoBuffer(view.data()).putVec2(dirX, dirY).putFloat(radius);
        }
    }

    @Override
    public void executeModalBlurPass(RenderTarget input, RenderTarget output, MappableRingBuffer info, MappableRingBuffer config) {
        try (RenderPass pass = RenderSystem.getDevice().createCommandEncoder().createRenderPass(ModalBlur.LABEL_SUPPLIER, output.getColorTextureView(), Optional.empty(), null, OptionalDouble.empty())) {
            pass.setPipeline(ModalBlur262.PIPELINE);
            RenderSystem.bindDefaultUniforms(pass);
            pass.setUniform("SamplerInfo", info.currentBuffer());
            pass.setUniform("BlurConfig", config.currentBuffer());
            pass.bindTexture("InSampler", input.getColorTextureView(), RenderSystem.getSamplerCache().getClampToEdge(FilterMode.LINEAR));
            pass.draw(3, 1, 0, 0);
        }
    }

    @Override
    public boolean isServiceActive() {
        return McVersionCompat.is262Plus() && !McVersionCompat.is263Plus();
    }
}
