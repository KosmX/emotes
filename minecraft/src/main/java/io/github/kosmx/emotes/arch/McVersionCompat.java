package io.github.kosmx.emotes.arch;

import com.mojang.authlib.exceptions.AuthenticationException;
import com.mojang.serialization.Codec;
import net.minecraft.client.Minecraft;
import net.minecraft.client.OptionInstance;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.toasts.ToastManager;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.resources.Identifier;
import org.jetbrains.annotations.Nullable;
import org.redlance.common.services.AdvancedService;
import org.redlance.common.services.ServiceUtils;

import java.net.URI;
import java.nio.file.Path;
import java.util.OptionalInt;
import java.util.UUID;
import java.util.function.Consumer;

public interface McVersionCompat extends AdvancedService {
    McVersionCompat INSTANCE = ServiceUtils.loadService(McVersionCompat.class);

    void openPath(Path path);
    void openUri(URI uri);
    OptionalInt getNumericKeyValue(KeyEvent keyEvent);
    int getKeyB();
    int getMouseButtonLeft();
    int getMouseButtonRight();
    Identifier getModalBackgroundSprite();
    ClientLevel getUnsafeClientLevel();

    void setScreen(Minecraft mc, @Nullable Screen screen);
    @Nullable Screen getScreen(Minecraft mc);
    ToastManager getToastManager(Minecraft mc);

    OptionInstance<Boolean> createBooleanOption(
            String caption,
            OptionInstance.TooltipSupplier<Boolean> tooltip,
            boolean initialValue,
            Consumer<Boolean> onValueUpdate
    );

    <T> OptionInstance<T> createOption(
            String caption,
            OptionInstance.TooltipSupplier<T> tooltip,
            OptionInstance.CaptionBasedToString<T> toString,
            OptionInstance.ValueSet<T> values,
            Codec<T> codec,
            T initialValue,
            Consumer<T> onValueUpdate
    );

    void joinServer(Minecraft mc, UUID profileId, String accessToken, String serverId) throws AuthenticationException;

    void blitGuiTextured(GuiGraphicsExtractor graphics, Identifier texture, int x, int y, float u, float v, int width, int height, int textureWidth, int textureHeight);
    void blitGuiTextured(GuiGraphicsExtractor graphics, Identifier texture, int x, int y, float u, float v, int width, int height, int textureWidth, int textureHeight, int color);
    void blitGuiTextured(GuiGraphicsExtractor graphics, Identifier texture, int x, int y, float u, float v, int width, int height, int regionWidth, int regionHeight, int textureWidth, int textureHeight);
    void blitGuiTexturedSprite(GuiGraphicsExtractor graphics, Identifier sprite, int x, int y, int width, int height);
    void blitGuiTexturedSprite(GuiGraphicsExtractor graphics, Identifier sprite, int x, int y, int width, int height, int color);
}
