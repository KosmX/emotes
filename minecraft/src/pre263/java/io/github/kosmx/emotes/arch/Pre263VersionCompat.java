package io.github.kosmx.emotes.arch;

import com.mojang.authlib.exceptions.AuthenticationException;
import com.mojang.blaze3d.buffers.GpuBuffer;
import com.mojang.blaze3d.platform.InputConstants;
import io.github.kosmx.emotes.pre264.Pre264VersionCompat;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.client.renderer.MappableRingBuffer;
import net.minecraft.client.renderer.RenderPipelines;
import net.minecraft.resources.Identifier;
import net.minecraft.util.Mth;
import net.minecraft.util.Util;

import java.net.URI;
import java.nio.file.Path;
import java.util.OptionalInt;
import java.util.UUID;
import java.util.function.Supplier;

public interface Pre263VersionCompat extends Pre264VersionCompat {
    @Override
    default void openPath(Path path) {
        Util.getPlatform().openPath(path);
    }

    @Override
    default void openUri(URI uri) {
        Util.getPlatform().openUri(uri);
    }

    @Override
    default float smoothstep(float x) {
        return (float) Mth.smoothstep(x);
    }

    @Override
    default OptionalInt getNumericKeyValue(KeyEvent keyEvent) {
        int digit = keyEvent.getDigit();
        return digit >= 0 ? OptionalInt.of(digit) : OptionalInt.empty();
    }

    @Override
    default int getKeyB() {
        return InputConstants.KEY_B;
    }

    @Override
    default int getMouseButtonLeft() {
        return InputConstants.MOUSE_BUTTON_LEFT;
    }

    @Override
    default int getMouseButtonRight() {
        return InputConstants.MOUSE_BUTTON_RIGHT;
    }

    @Override
    default void joinServer(Minecraft mc, UUID profileId, String accessToken, String serverId) throws AuthenticationException {
        mc.services().sessionService().joinServer(profileId, accessToken, serverId);
    }

    @Override
    default void blitGuiTextured(GuiGraphicsExtractor graphics, Identifier texture, int x, int y, float u, float v, int width, int height, int textureWidth, int textureHeight) {
        graphics.blit(RenderPipelines.GUI_TEXTURED, texture, x, y, u, v, width, height, textureWidth, textureHeight);
    }

    @Override
    default void blitGuiTextured(GuiGraphicsExtractor graphics, Identifier texture, int x, int y, float u, float v, int width, int height, int textureWidth, int textureHeight, int color) {
        graphics.blit(RenderPipelines.GUI_TEXTURED, texture, x, y, u, v, width, height, textureWidth, textureHeight, color);
    }

    @Override
    default void blitGuiTextured(GuiGraphicsExtractor graphics, Identifier texture, int x, int y, float u, float v, int width, int height, int regionWidth, int regionHeight, int textureWidth, int textureHeight) {
        graphics.blit(RenderPipelines.GUI_TEXTURED, texture, x, y, u, v, width, height, regionWidth, regionHeight, textureWidth, textureHeight);
    }

    @Override
    default void blitGuiTextured(GuiGraphicsExtractor graphics, Identifier texture, int x, int y, float u, float v, int width, int height, int regionWidth, int regionHeight, int textureWidth, int textureHeight, int color) {
        graphics.blit(RenderPipelines.GUI_TEXTURED, texture, x, y, u, v, width, height, regionWidth, regionHeight, textureWidth, textureHeight, color);
    }

    @Override
    default void blitGuiTexturedSprite(GuiGraphicsExtractor graphics, Identifier sprite, int x, int y, int width, int height) {
        graphics.blitSprite(RenderPipelines.GUI_TEXTURED, sprite, x, y, width, height);
    }

    @Override
    default void blitGuiTexturedSprite(GuiGraphicsExtractor graphics, Identifier sprite, int x, int y, int width, int height, int color) {
        graphics.blitSprite(RenderPipelines.GUI_TEXTURED, sprite, x, y, width, height, color);
    }

    @Override
    default MappableRingBuffer createUniformRingBuffer(Supplier<String> label, int size) {
        return new MappableRingBuffer(label, GpuBuffer.USAGE_UNIFORM | GpuBuffer.USAGE_MAP_WRITE, size);
    }
}
