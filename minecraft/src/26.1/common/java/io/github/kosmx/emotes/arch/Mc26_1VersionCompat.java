package io.github.kosmx.emotes.arch;

import com.mojang.blaze3d.buffers.GpuBuffer;
import com.mojang.blaze3d.buffers.Std140Builder;
import com.mojang.blaze3d.pipeline.RenderTarget;
import com.mojang.blaze3d.pipeline.TextureTarget;
import com.mojang.blaze3d.systems.RenderPass;
import com.mojang.blaze3d.systems.RenderSystem;
import com.mojang.blaze3d.textures.FilterMode;
import com.mojang.serialization.Codec;
import io.github.kosmx.emotes.arch.gui.blur.ModalBlur;
import io.github.kosmx.emotes.arch.gui.blur.ModalBlur261;
import io.github.kosmx.emotes.arch.screen.utils.UnsafeClientLevel261;
import net.minecraft.client.Minecraft;
import net.minecraft.client.OptionInstance;
import net.minecraft.client.gui.components.toasts.ToastManager;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.client.renderer.GameRenderer;
import net.minecraft.client.renderer.MappableRingBuffer;
import net.minecraft.client.renderer.RenderPipelines;
import net.minecraft.resources.Identifier;
import org.jetbrains.annotations.Nullable;

import java.util.OptionalInt;
import java.util.function.Consumer;

public final class Mc26_1VersionCompat implements Pre263VersionCompat {
    private static final Identifier MODAL_BACKGROUND_SPRITE = Identifier.withDefaultNamespace("popup/background");

    @Override
    public Identifier getModalBackgroundSprite() {
        return MODAL_BACKGROUND_SPRITE;
    }

    @Override
    public ClientLevel getUnsafeClientLevel() {
        return UnsafeClientLevel261.INSTANCE;
    }

    @Override
    public void setScreen(Minecraft mc, @Nullable Screen screen) {
        mc.setScreen(screen);
    }

    @Override
    public @Nullable Screen getScreen(Minecraft mc) {
        return mc.screen;
    }

    @Override
    public ToastManager getToastManager(Minecraft mc) {
        return mc.getToastManager();
    }

    @Override
    public void extractDeferredSubtitles(Minecraft mc) {
        mc.gui.extractDeferredSubtitles();
    }

    @Override
    public OptionInstance<Boolean> createBooleanOption(
            String caption,
            OptionInstance.TooltipSupplier<Boolean> tooltip,
            boolean initialValue,
            Consumer<Boolean> onValueUpdate
    ) {
        return OptionInstance.createBoolean(caption, tooltip, initialValue, onValueUpdate);
    }

    @Override
    public <T> OptionInstance<T> createOption(
            String caption,
            OptionInstance.TooltipSupplier<T> tooltip,
            OptionInstance.CaptionBasedToString<T> toString,
            OptionInstance.ValueSet<T> values,
            Codec<T> codec,
            T initialValue,
            Consumer<T> onValueUpdate
    ) {
        return new OptionInstance<>(caption, tooltip, toString, values, codec, initialValue, onValueUpdate);
    }

    @Override
    public void registerFabricRenderPipelines() {
        RenderPipelines.register(ModalBlur261.PIPELINE);
    }

    @Override
    public int getMenuBackgroundBlurriness(GameRenderer gameRenderer) {
        return gameRenderer.getGameRenderState().optionsRenderState.menuBackgroundBlurriness;
    }

    @Override
    public RenderTarget getMainRenderTarget(GameRenderer gameRenderer) {
        return gameRenderer.getMinecraft().getMainRenderTarget();
    }

    @Override
    public RenderTarget createModalBlurTarget(String label, int width, int height) {
        return new TextureTarget(label, width, height, false);
    }

    @Override
    public void writeBlurSamplerInfo(MappableRingBuffer info, int width, int height) {
        try (GpuBuffer.MappedView view = RenderSystem.getDevice().createCommandEncoder().mapBuffer(info.currentBuffer(), false, true)) {
            Std140Builder.intoBuffer(view.data()).putVec2(width, height).putVec2(width, height);
        }
    }

    @Override
    public void writeBlurConfig(MappableRingBuffer config, float dirX, float dirY, float radius) {
        try (GpuBuffer.MappedView view = RenderSystem.getDevice().createCommandEncoder().mapBuffer(config.currentBuffer(), false, true)) {
            Std140Builder.intoBuffer(view.data()).putVec2(dirX, dirY).putFloat(radius);
        }
    }

    @Override
    public void executeModalBlurPass(RenderTarget input, RenderTarget output, MappableRingBuffer info, MappableRingBuffer config) {
        try (RenderPass pass = RenderSystem.getDevice().createCommandEncoder().createRenderPass(ModalBlur.LABEL_SUPPLIER, output.getColorTextureView(), OptionalInt.empty())) {
            pass.setPipeline(ModalBlur261.PIPELINE);
            RenderSystem.bindDefaultUniforms(pass);
            pass.setUniform("SamplerInfo", info.currentBuffer());
            pass.setUniform("BlurConfig", config.currentBuffer());
            pass.bindTexture("InSampler", input.getColorTextureView(), RenderSystem.getSamplerCache().getClampToEdge(FilterMode.LINEAR));
            pass.draw(0, 3);
        }
    }

    @Override
    public boolean isServiceActive() {
        return !McVersionCompat.is262Plus();
    }
}
