package io.github.kosmx.emotes.arch;

import io.github.kosmx.emotes.arch.screen.utils.UnsafeClientLevel262To263;
import io.github.kosmx.emotes.mc263Plus.Mc263PlusVersionCompat;
import io.github.kosmx.emotes.pre264.Pre264VersionCompat;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.client.renderer.RenderPipelines;
import net.minecraft.resources.Identifier;

public final class Mc26_3VersionCompat implements Pre264VersionCompat, Mc263PlusVersionCompat {
    @Override
    public ClientLevel getUnsafeClientLevel() {
        return UnsafeClientLevel262To263.INSTANCE;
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
        return McVersionCompat.is263Plus() && !McVersionCompat.is264Plus();
    }
}
