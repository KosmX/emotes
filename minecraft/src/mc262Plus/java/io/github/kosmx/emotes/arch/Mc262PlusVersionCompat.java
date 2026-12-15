package io.github.kosmx.emotes.arch;

import com.mojang.blaze3d.pipeline.RenderTarget;
import com.mojang.serialization.Codec;
import net.minecraft.client.Minecraft;
import net.minecraft.client.OptionInstance;
import net.minecraft.client.gui.components.toasts.ToastManager;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.renderer.GameRenderer;
import net.minecraft.resources.Identifier;
import org.jetbrains.annotations.Nullable;

import java.util.function.Consumer;

public interface Mc262PlusVersionCompat extends McVersionCompat {
    Identifier MODAL_BACKGROUND_SPRITE = Identifier.withDefaultNamespace("friends/background");

    @Override
    default Identifier getModalBackgroundSprite() {
        return MODAL_BACKGROUND_SPRITE;
    }

    @Override
    default void setScreen(Minecraft mc, @Nullable Screen screen) {
        mc.gui.setScreen(screen);
    }

    @Override
    default @Nullable Screen getScreen(Minecraft mc) {
        return mc.gui.screen();
    }

    @Override
    default ToastManager getToastManager(Minecraft mc) {
        return mc.gui.toastManager();
    }

    @Override
    default void extractDeferredSubtitles(Minecraft mc) {
        mc.gui.hud.extractDeferredSubtitles();
    }

    @Override
    default OptionInstance<Boolean> createBooleanOption(
            String caption,
            OptionInstance.TooltipSupplier<Boolean> tooltip,
            boolean initialValue,
            Consumer<Boolean> onValueUpdate
    ) {
        return OptionInstance.createBoolean(caption, tooltip, initialValue, onValueUpdate::accept);
    }

    @Override
    default <T> OptionInstance<T> createOption(
            String caption,
            OptionInstance.TooltipSupplier<T> tooltip,
            OptionInstance.CaptionBasedToString<T> toString,
            OptionInstance.ValueSet<T> values,
            Codec<T> codec,
            T initialValue,
            Consumer<T> onValueUpdate
    ) {
        return new OptionInstance<>(caption, tooltip, toString, values, codec, initialValue, onValueUpdate::accept);
    }

    @Override
    default int getMenuBackgroundBlurriness(GameRenderer gameRenderer) {
        return gameRenderer.gameRenderState().optionsRenderState.menuBackgroundBlurriness;
    }

    @Override
    default RenderTarget getMainRenderTarget(GameRenderer gameRenderer) {
        return gameRenderer.mainRenderTarget();
    }
}
