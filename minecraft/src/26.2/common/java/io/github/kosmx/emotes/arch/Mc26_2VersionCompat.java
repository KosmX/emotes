package io.github.kosmx.emotes.arch;

import com.mojang.serialization.Codec;
import net.minecraft.client.Minecraft;
import net.minecraft.client.OptionInstance;
import net.minecraft.client.gui.components.toasts.ToastManager;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.resources.Identifier;
import org.jetbrains.annotations.Nullable;

import java.util.function.Consumer;

public final class Mc26_2VersionCompat extends AbstractPre263VersionCompat {
    @Override
    public Identifier getModalBackgroundSprite() {
        return Mc262PlusCompatHelper.MODAL_BACKGROUND_SPRITE;
    }

    @Override
    public ClientLevel getUnsafeClientLevel() {
        return Mc262PlusCompatHelper.getUnsafeClientLevel();
    }

    @Override
    public void setScreen(Minecraft mc, @Nullable Screen screen) {
        Mc262PlusCompatHelper.setScreen(mc, screen);
    }

    @Override
    public @Nullable Screen getScreen(Minecraft mc) {
        return Mc262PlusCompatHelper.getScreen(mc);
    }

    @Override
    public ToastManager getToastManager(Minecraft mc) {
        return Mc262PlusCompatHelper.getToastManager(mc);
    }

    @Override
    public OptionInstance<Boolean> createBooleanOption(
            String caption,
            OptionInstance.TooltipSupplier<Boolean> tooltip,
            boolean initialValue,
            Consumer<Boolean> onValueUpdate
    ) {
        return Mc262PlusCompatHelper.createBooleanOption(caption, tooltip, initialValue, onValueUpdate);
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
        return Mc262PlusCompatHelper.createOption(caption, tooltip, toString, values, codec, initialValue, onValueUpdate);
    }

    @Override
    public boolean isServiceActive() {
        return hasMultiplayerScope() && !hasBlaze3DOpenPath();
    }
}
