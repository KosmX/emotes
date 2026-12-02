package io.github.kosmx.emotes.arch;

import com.mojang.authlib.exceptions.AuthenticationException;
import com.mojang.blaze3d.Blaze3D;
import com.mojang.blaze3d.platform.InputConstants;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.client.renderer.RenderPipelines;
import net.minecraft.resources.Identifier;

import java.net.URI;
import java.nio.file.Path;
import java.util.OptionalInt;
import java.util.UUID;

public final class Mc26_3VersionCompat implements Mc262PlusVersionCompat {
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
