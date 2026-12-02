package io.github.kosmx.emotes.arch;

import com.mojang.serialization.Codec;
import io.github.kosmx.emotes.arch.screen.utils.UnsafeClientLevel262Plus;
import net.minecraft.client.Minecraft;
import net.minecraft.client.OptionInstance;
import net.minecraft.client.gui.components.toasts.ToastManager;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.resources.Identifier;
import org.jetbrains.annotations.Nullable;

import java.util.function.Consumer;

public final class Mc262PlusCompatHelper {
    public static final Identifier MODAL_BACKGROUND_SPRITE = Identifier.withDefaultNamespace("friends/background");

    private Mc262PlusCompatHelper() {
    }

    public static ClientLevel getUnsafeClientLevel() {
        return UnsafeClientLevel262Plus.INSTANCE;
    }

    public static void setScreen(Minecraft mc, @Nullable Screen screen) {
        mc.gui.setScreen(screen);
    }

    public static @Nullable Screen getScreen(Minecraft mc) {
        return mc.gui.screen();
    }

    public static ToastManager getToastManager(Minecraft mc) {
        return mc.gui.toastManager();
    }

    public static OptionInstance<Boolean> createBooleanOption(
            String caption,
            OptionInstance.TooltipSupplier<Boolean> tooltip,
            boolean initialValue,
            Consumer<Boolean> onValueUpdate
    ) {
        return OptionInstance.createBoolean(caption, tooltip, initialValue, onValueUpdate::accept);
    }

    public static <T> OptionInstance<T> createOption(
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
}
