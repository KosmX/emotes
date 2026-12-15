package io.github.kosmx.emotes.arch.screen.widget;

import io.github.kosmx.emotes.PlatformTools;
import io.github.kosmx.emotes.arch.McVersionCompat;
import io.github.kosmx.emotes.arch.gui.dropdown.DropdownLayer;
import io.github.kosmx.emotes.arch.screen.utils.PageButton;
import io.github.kosmx.emotes.arch.screen.widget.preview.elemets.PlayerChooseElement;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.ComponentPath;
import net.minecraft.client.gui.Font;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.AbstractWidget;
import net.minecraft.client.gui.components.events.ContainerEventHandler;
import net.minecraft.client.gui.components.events.GuiEventListener;
import net.minecraft.client.gui.navigation.FocusNavigationEvent;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.client.gui.screens.recipebook.RecipeBookPage;
import net.minecraft.client.sounds.SoundManager;
import net.minecraft.network.chat.Component;
import org.jetbrains.annotations.NotNull;
import org.jetbrains.annotations.Nullable;
import org.jspecify.annotations.NonNull;

import java.util.ArrayList;
import java.util.List;

public abstract class AbstractFastChooseWidget extends AbstractWidget implements ContainerEventHandler {
    private final List<AbstractWidget> elements = new ArrayList<>();
    private final List<IChooseElement> chooseElements = new ArrayList<>();

    public final FastChooseController controller;
    public final DropdownLayer dropdowns;

    @Nullable
    private GuiEventListener focused;
    private boolean isDragging;

    protected final PageButton forwardButton = new PageButton(RecipeBookPage.PAGE_FORWARD_SPRITES, this::onForwardButton);
    protected final PageButton backButton = new PageButton(RecipeBookPage.PAGE_BACKWARD_SPRITES, this::onBackButton);

    private static int currentPage;

    protected AbstractFastChooseWidget(FastChooseController controller, DropdownLayer dropdowns, int x, int y, int size, Component message) {
        super(x, y, size, size, message);
        this.controller = controller;
        this.dropdowns = dropdowns;

        this.elements.add(this.forwardButton);
        this.elements.add(this.backButton);
    }

    // 26.1-26.3
    protected void extractWidgetRenderState(GuiGraphicsExtractor graphics, int mouseX, int mouseY, float a) {
        extractFastChoose(graphics, mouseX, mouseY, a);
    }

    // 26.4+
    protected void extractWidgetRenderState(GuiGraphicsExtractor graphics) {
        extractFastChoose(graphics, 0, 0, 0.0F);
    }

    private void extractFastChoose(GuiGraphicsExtractor graphics, int mouseX, int mouseY, float a) {
        int centerX = getX() + getWidth() / 2;
        int centerY = getY() + getHeight() / 2;

        Component text = Component.literal(String.valueOf(getCurrentPage() + 1));
        Font font = Minecraft.getInstance().font;
        int textWidth = font.width(text);

        int buttonPadding = Math.max((PageButton.PAGE_BUTTON_WIDTH + textWidth) / 2 + 2, globalPadding());
        this.forwardButton.setPosition(centerX - this.forwardButton.getWidth() / 2 + buttonPadding, centerY - this.forwardButton.getHeight() / 2);
        this.backButton.setPosition(centerX - this.backButton.getWidth() / 2 - buttonPadding, centerY - this.backButton.getHeight() / 2);

        graphics.text(font, text, centerX - (textWidth / 2), centerY - (font.lineHeight / 2), -1);

        // All slots share a frame. Vanilla checks hover before it draws each widget.
        float progress = openingProgress();
        for (AbstractWidget widget : this.elements) {
            if (widget instanceof PlayerChooseElement element) {
                element.layout(progress);
                if (progress <= 0.9F) {
                    McVersionCompat.INSTANCE.extractRenderableWithoutMouse(widget, graphics, a);
                    continue;
                }
            }
            McVersionCompat.INSTANCE.extractRenderable(widget, graphics, mouseX, mouseY, a);
        }
    }

    protected float openingProgress() {
        return 1.0F;
    }

    public int globalPadding() {
        return Math.min(getWidth() / 8, getHeight() / 8);
    }

    public abstract void tick();

    public void removed() {
        for (AbstractWidget widget : this.elements) {
            if (widget instanceof IChooseElement element) element.removed();
        }
    }

    @Override
    public @NotNull List<AbstractWidget> children() {
        return this.elements;
    }

    protected void addChild(AbstractWidget widget) {
        this.elements.add(widget);
        if (widget instanceof IChooseElement element) {
            this.chooseElements.add(element);
        }
    }

    public List<IChooseElement> getChooseElements() {
        return this.chooseElements;
    }

    @Override
    public boolean isDragging() {
        return this.isDragging;
    }

    @Override
    public void setDragging(boolean isDragging) {
        this.isDragging = isDragging;
    }

    @Override
    public @Nullable GuiEventListener getFocused() {
        return this.focused;
    }

    @Override
    public void setFocused(@Nullable GuiEventListener focused) {
        if (this.focused != null) this.focused.setFocused(false);
        if (focused != null) focused.setFocused(true);
        this.focused = focused;
    }

    public int getCurrentPage() {
        return AbstractFastChooseWidget.currentPage;
    }

    public void setSize(int size) {
        setSize(size, size);
    }

    @Override
    public void playDownSound(SoundManager handler) {
        // no-op
    }

    @Override
    public boolean mouseClicked(MouseButtonEvent event, boolean bl) {
        super.mouseClicked(event, bl);
        return ContainerEventHandler.super.mouseClicked(event, bl);
    }

    protected void onForwardButton(PageButton button) {
        if (AbstractFastChooseWidget.currentPage < PlatformTools.getConfig().fastMenuEmotes.length - 1) {
            currentPage += 1;
        } else {
            currentPage = 0;
        }
    }

    protected void onBackButton(PageButton button) {
        if (AbstractFastChooseWidget.currentPage > 0) {
            currentPage -= 1;
        } else {
            currentPage = PlatformTools.getConfig().fastMenuEmotes.length - 1;
        }
    }

    private double scrollAccumulator = 0.0;

    @Override
    public boolean mouseScrolled(double mouseX, double mouseY, double scrollX, double scrollY) {
        super.mouseScrolled(mouseX, mouseY, scrollX, scrollY);
        boolean ret = ContainerEventHandler.super.mouseScrolled(mouseX, mouseY, scrollX, scrollY);
        this.scrollAccumulator += scrollX;

        int maxPages = PlatformTools.getConfig().fastMenuEmotes.length;
        while (this.scrollAccumulator >= 2.0) {
            this.scrollAccumulator -= 2.0;
            currentPage = (currentPage + 1) % maxPages;
            ret = true;
        }
        while (this.scrollAccumulator <= -2.0) {
            this.scrollAccumulator += 2.0;
            currentPage = (currentPage - 1 + maxPages) % maxPages;
            ret = true;
        }
        return ret;
    }

    @Nullable
    @Override
    public ComponentPath nextFocusPath(FocusNavigationEvent event) {
        return ContainerEventHandler.super.nextFocusPath(event);
    }

    @Override
    public boolean mouseReleased(MouseButtonEvent event) {
        super.mouseReleased(event);
        return ContainerEventHandler.super.mouseReleased(event);
    }

    @Override
    public boolean mouseDragged(MouseButtonEvent event, double d, double e) {
        super.mouseDragged(event, d, e);
        return ContainerEventHandler.super.mouseDragged(event, d, e);
    }

    @Override
    public boolean isFocused() {
        return ContainerEventHandler.super.isFocused();
    }

    @Override
    public void setFocused(boolean focused) {
        ContainerEventHandler.super.setFocused(focused);
    }

    @Override
    public boolean keyPressed(@NonNull KeyEvent event) {
        if (this.controller.supportsKeyboardNavigation()) {
            if (event.isLeft()) onBackButton(this.backButton);
            if (event.isRight()) onForwardButton(this.forwardButton);
        }
        return ContainerEventHandler.super.keyPressed(event);
    }
}
