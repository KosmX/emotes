package io.github.kosmx.emotes.arch;

import com.mojang.authlib.exceptions.AuthenticationException;
import com.mojang.blaze3d.Blaze3D;
import com.mojang.blaze3d.platform.InputConstants;
import com.mojang.serialization.Codec;
import net.minecraft.client.Minecraft;
import net.minecraft.client.OptionInstance;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.toasts.ToastManager;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.client.renderer.RenderPipelines;
import net.minecraft.resources.Identifier;
import org.jetbrains.annotations.Nullable;

import java.net.URI;
import java.nio.file.Path;
import java.util.OptionalInt;
import java.util.UUID;
import java.util.function.Consumer;

public final class Mc26_3VersionCompat implements McVersionCompat {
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
    public void openPath(Path path) {
        Blaze3D.openPath(path);
    }

    @Override
    public void openUri(URI uri) {
        Blaze3D.openUri(uri);
    }

    @Override
    public OptionalInt getNumericKeyValue(KeyEvent keyEvent) {
        return InputConstants.getKey(keyEvent).getNumericKeyValue();
    }

    @Override
    public int getKeyB() {
        return InputConstants.KEY_B;
    }

    @Override
    public int getMouseButtonLeft() {
        return InputConstants.MOUSE_BUTTON_LEFT;
    }

    @Override
    public int getMouseButtonRight() {
        return InputConstants.MOUSE_BUTTON_RIGHT;
    }

    @Override
    public void joinServer(Minecraft mc, UUID profileId, String accessToken, String serverId) throws AuthenticationException {
        mc.services().sessionService().joinServer(profileId, accessToken, serverId);
    }

    @Override
    public void blitGuiTextured(GuiGraphicsExtractor graphics, Identifier texture, int x, int y, float u, float v, int width, int height, int textureWidth, int textureHeight) {
        graphics.blit(RenderPipelines.GUI_TEXTURED, texture, x, y, u, v, width, height, textureWidth, textureHeight);
    }

    @Override
    public void blitGuiTextured(GuiGraphicsExtractor graphics, Identifier texture, int x, int y, float u, float v, int width, int height, int textureWidth, int textureHeight, int color) {
        graphics.blit(RenderPipelines.GUI_TEXTURED, texture, x, y, u, v, width, height, textureWidth, textureHeight, color);
    }

    @Override
    public void blitGuiTextured(GuiGraphicsExtractor graphics, Identifier texture, int x, int y, float u, float v, int width, int height, int regionWidth, int regionHeight, int textureWidth, int textureHeight) {
        graphics.blit(RenderPipelines.GUI_TEXTURED, texture, x, y, u, v, width, height, regionWidth, regionHeight, textureWidth, textureHeight);
    }

    @Override
    public void blitGuiTexturedSprite(GuiGraphicsExtractor graphics, Identifier sprite, int x, int y, int width, int height) {
        graphics.blitSprite(RenderPipelines.GUI_TEXTURED, sprite, x, y, width, height);
    }

    @Override
    public void blitGuiTexturedSprite(GuiGraphicsExtractor graphics, Identifier sprite, int x, int y, int width, int height, int color) {
        graphics.blitSprite(RenderPipelines.GUI_TEXTURED, sprite, x, y, width, height, color);
    }

    @Override
    public boolean isServiceActive() {
        try {
            Blaze3D.class.getMethod("openPath", Path.class);
            return true;
        } catch (Throwable ignored) {
            return false;
        }
    }
}
