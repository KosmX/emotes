package io.github.kosmx.emotes.arch.screen.utils;

import io.github.kosmx.emotes.arch.McVersionCompat;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.AbstractButton;
import net.minecraft.client.gui.components.WidgetSprites;
import net.minecraft.client.gui.narration.NarrationElementOutput;
import net.minecraft.client.input.InputWithModifiers;
import net.minecraft.network.chat.CommonComponents;
import net.minecraft.network.chat.Component;
import net.minecraft.util.ARGB;

import java.util.function.Consumer;

/**
 * Centers a recipe book arrow at its native size within the button's hit area.
 */
public class PageButton extends AbstractButton {
    public static final int PAGE_BUTTON_WIDTH = 12;
    public static final int PAGE_BUTTON_HEIGHT = 17;

    protected final WidgetSprites sprites;
    protected final Consumer<PageButton> onPress;

    public PageButton(WidgetSprites sprites, Consumer<PageButton> onPress) {
        this(PAGE_BUTTON_WIDTH, PAGE_BUTTON_HEIGHT, sprites, CommonComponents.EMPTY, onPress);
    }

    public PageButton(int width, int height, WidgetSprites sprites, Component message, Consumer<PageButton> onPress) {
        super(0, 0, width, height, message);
        this.sprites = sprites;
        this.onPress = onPress;
    }

    // 26.1-26.3
    protected void extractContents(GuiGraphicsExtractor graphics, int mouseX, int mouseY, float partialTick) {
        extractContents(graphics);
    }

    // 26.4+
    protected void extractContents(GuiGraphicsExtractor graphics) {
        int x = getX() + (getWidth() - PAGE_BUTTON_WIDTH) / 2;
        int y = getY() + (getHeight() - PAGE_BUTTON_HEIGHT) / 2;
        boolean highlighted = this.active && (isHovered() || isFocused());
        McVersionCompat.INSTANCE.blitGuiTexturedSprite(graphics, this.sprites.get(this.active, highlighted), x, y,
                PAGE_BUTTON_WIDTH, PAGE_BUTTON_HEIGHT, ARGB.white(this.active ? this.alpha : this.alpha * 0.35F)
        );
    }

    @Override
    public void onPress(InputWithModifiers inputWithModifiers) {
        this.onPress.accept(this);
    }

    @Override
    protected void updateWidgetNarration(NarrationElementOutput narrationElementOutput) {
        defaultButtonNarrationText(narrationElementOutput);
    }
}
