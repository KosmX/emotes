package io.github.kosmx.emotes.arch;

import com.mojang.serialization.Codec;
import io.github.kosmx.emotes.arch.screen.utils.UnsafeClientLevel261;
import net.minecraft.client.Minecraft;
import net.minecraft.client.OptionInstance;
import net.minecraft.client.gui.components.toasts.ToastManager;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.resources.Identifier;
import org.jetbrains.annotations.Nullable;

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
    public boolean isServiceActive() {
        return !McVersionCompat.is262Plus();
    }
}
