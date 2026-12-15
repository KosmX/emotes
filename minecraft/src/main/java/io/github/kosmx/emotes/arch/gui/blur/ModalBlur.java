package io.github.kosmx.emotes.arch.gui.blur;

import com.mojang.blaze3d.buffers.Std140SizeCalculator;
import com.mojang.blaze3d.pipeline.RenderTarget;
import io.github.kosmx.emotes.arch.McVersionCompat;
import io.github.kosmx.emotes.arch.library.modals.BaseModalScreen;
import io.github.kosmx.emotes.arch.screen.ingame.PlaybackFadeScreen;
import io.github.kosmx.emotes.mc.McUtils;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.GameRenderer;
import net.minecraft.client.renderer.MappableRingBuffer;
import net.minecraft.resources.Identifier;
import org.jetbrains.annotations.Nullable;

import java.util.function.Supplier;

/** The menu blur under a modal, split in two: the screen's own over its background, then the modal's over the screen, together as strong as the option. */
public final class ModalBlur implements AutoCloseable {
    public static final String LABEL = "Emotecraft modal blur";
    public static final Supplier<String> LABEL_SUPPLIER = () -> LABEL;
    public static final Identifier PIPELINE_ID = McUtils.newIdentifier("pipeline/box_blur");
    public static final Identifier SHADER = McUtils.newIdentifier("post/box_blur");
    public static final Identifier SHADER_PRE263 = McUtils.newIdentifier("post/box_blur_pre263");
    private static final int ITERATIONS = 3; // As vanilla's blur post chain

    private final Uniforms under = new Uniforms("under");
    private final Uniforms over = new Uniforms("over");
    private @Nullable RenderTarget swap;
    private float overRadius;

    public static float progress() {
        return McVersionCompat.INSTANCE.getScreen(Minecraft.getInstance()) instanceof BaseModalScreen modal ? modal.blurProgress() : 1.0F;
    }

    public void blurUnder(GameRenderer gameRenderer) {
        int option = McVersionCompat.INSTANCE.getMenuBackgroundBlurriness(gameRenderer);
        if (McVersionCompat.INSTANCE.getScreen(Minecraft.getInstance()) instanceof PlaybackFadeScreen fade) {
            // The second boundary ends the fade. Subtitles and notifications need no additional blur.
            this.overRadius = 0.0F;
            float radius = option * fade.blurProgress();
            if (radius > 0) blur(McVersionCompat.INSTANCE.getMainRenderTarget(gameRenderer), this.under, radius);
            return;
        }
        this.overRadius = option * progress();
        if (this.overRadius < option) {
            blur(McVersionCompat.INSTANCE.getMainRenderTarget(gameRenderer), this.under, radiusOf(variance(option) - variance(this.overRadius), option));
        }
    }

    /** The frame's only blur, a modal's own over a screen that didn't blur. */
    public void blurAlone(GameRenderer gameRenderer) {
        this.overRadius = McVersionCompat.INSTANCE.getMenuBackgroundBlurriness(gameRenderer) * progress();
        blurOver(gameRenderer);
    }

    public void blurOver(GameRenderer gameRenderer) {
        if (this.overRadius <= 0.0F) return;
        if (this.overRadius == McVersionCompat.INSTANCE.getMenuBackgroundBlurriness(gameRenderer)) {
            gameRenderer.processBlurEffect();
        } else {
            blur(McVersionCompat.INSTANCE.getMainRenderTarget(gameRenderer), this.over, this.overRadius);
        }
    }

    private void blur(RenderTarget target, Uniforms uniforms, float radius) {
        RenderTarget swap = swapFor(target);
        uniforms.write(target, radius);
        McVersionCompat compat = McVersionCompat.INSTANCE;
        for (int i = 0; i < ITERATIONS; i++) {
            compat.executeModalBlurPass(target, swap, uniforms.info, uniforms.horizontal);
            compat.executeModalBlurPass(swap, target, uniforms.info, uniforms.vertical);
        }
        uniforms.rotate();
    }

    private RenderTarget swapFor(RenderTarget target) {
        if (this.swap == null) {
            this.swap = McVersionCompat.INSTANCE.createModalBlurTarget(LABEL, target.width, target.height);
        } else if (this.swap.width != target.width || this.swap.height != target.height) {
            this.swap.resize(target.width, target.height);
        }
        return this.swap;
    }

    /** Of one pass's kernel along its axis: weight 1 up to the whole radius, its fraction one texel further. */
    private static float variance(float radius) {
        int whole = (int) radius;
        float fraction = radius - whole;
        return (whole * (whole + 1) * (2 * whole + 1) / 3.0F + 2.0F * fraction * (whole + 1) * (whole + 1)) / (2.0F * radius + 1.0F);
    }

    private static float radiusOf(float variance, float max) {
        float low = 0.0F;
        float high = max;
        for (int i = 0; i < 16; i++) {
            float middle = (low + high) / 2.0F;
            if (variance(middle) < variance) {
                low = middle;
            } else {
                high = middle;
            }
        }
        return high;
    }

    @Override
    public void close() {
        this.under.close();
        this.over.close();
        if (this.swap != null) this.swap.destroyBuffers();
    }

    private static final class Uniforms implements AutoCloseable {
        private static final int INFO_SIZE = new Std140SizeCalculator().putVec2().putVec2().get();
        private static final int CONFIG_SIZE = new Std140SizeCalculator().putVec2().putFloat().get();

        private final MappableRingBuffer info;
        private final MappableRingBuffer horizontal;
        private final MappableRingBuffer vertical;

        private Uniforms(String name) {
            McVersionCompat compat = McVersionCompat.INSTANCE;
            this.info = compat.createUniformRingBuffer(() -> "Emotecraft " + name + " blur SamplerInfo", INFO_SIZE);
            this.horizontal = compat.createUniformRingBuffer(() -> "Emotecraft " + name + " blur horizontal BlurConfig", CONFIG_SIZE);
            this.vertical = compat.createUniformRingBuffer(() -> "Emotecraft " + name + " blur vertical BlurConfig", CONFIG_SIZE);
        }

        private void write(RenderTarget target, float radius) {
            McVersionCompat compat = McVersionCompat.INSTANCE;
            compat.writeBlurSamplerInfo(this.info, target.width, target.height);
            compat.writeBlurConfig(this.horizontal, 1.0F, 0.0F, radius);
            compat.writeBlurConfig(this.vertical, 0.0F, 1.0F, radius);
        }

        private void rotate() {
            this.info.rotate();
            this.horizontal.rotate();
            this.vertical.rotate();
        }

        @Override
        public void close() {
            this.info.close();
            this.horizontal.close();
            this.vertical.close();
        }
    }
}
