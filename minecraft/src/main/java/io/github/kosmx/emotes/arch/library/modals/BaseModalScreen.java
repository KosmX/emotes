package io.github.kosmx.emotes.arch.library.modals;

import io.github.kosmx.emotes.arch.McVersionCompat;
import io.github.kosmx.emotes.mc.WebsiteLinks;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.MultiLineTextWidget;
import net.minecraft.client.gui.components.Renderable;
import net.minecraft.client.gui.layouts.FrameLayout;
import net.minecraft.client.gui.layouts.GridLayout;
import net.minecraft.client.gui.layouts.LayoutElement;
import net.minecraft.client.gui.layouts.LinearLayout;
import net.minecraft.client.gui.navigation.ScreenRectangle;
import net.minecraft.client.gui.screens.ConfirmLinkScreen;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.network.chat.ClickEvent;
import net.minecraft.network.chat.Component;
import net.minecraft.util.ARGB;
import org.jspecify.annotations.Nullable;

import java.net.URI;

public abstract class BaseModalScreen extends Screen {
    protected final @Nullable Screen backgroundScreen;
    private @Nullable LinearLayout layout;
    private ScreenRectangle window = ScreenRectangle.empty();

    protected BaseModalScreen(Component title, @Nullable Screen backgroundScreen) {
        super(title);
        this.backgroundScreen = backgroundScreen;
    }

    @Override
    public void added() {
        super.added();
        if (this.backgroundScreen != null) {
            this.backgroundScreen.clearFocus();
        }
    }

    protected abstract LayoutElement addBody();

    protected LayoutElement createTextWidget(final Component message) {
        MultiLineTextWidget body = new MultiLineTextWidget(message, this.font).setMaxWidth(240).setCentered(true);
        body.setComponentClickHandler(style -> {
            if (style.getClickEvent() instanceof ClickEvent.OpenUrl openUrl) {
                ConfirmLinkScreen.confirmLinkNow(this, openUrl.uri());
            }
        });
        body.active = McVersionCompat.INSTANCE.hasClickEvent(message); // MultiLineTextWidget starts inactive; only text with links needs it, or mouseClicked bails and they don't fire
        return body;
    }

    @Override
    protected void init() {
        if (this.backgroundScreen != null) {
            this.backgroundScreen.init(this.width, this.height);
        }

        buildLayout();
        this.repositionElements();
    }

    protected void rebuildLayout() {
        this.clearWidgets();
        this.clearFocus();
        buildLayout();
        arrangeLayout();
    }

    private void buildLayout() {
        this.layout = LinearLayout.vertical();

        this.layout.addChild(new MultiLineTextWidget(this.title, this.font).setMaxWidth(240).setCentered(true),
                settings -> settings.alignHorizontallyCenter().padding(2, 2, 2, 4)
        );

        this.layout.addChild(addBody(),
                settings -> settings.alignHorizontallyCenter().padding(2, 2, 2, 5)
        );

        GridLayout gridLayout = this.layout.addChild(new GridLayout(), settings -> settings.alignHorizontallyCenter());
        gridLayout.defaultCellSetting().padding(2, 0, 2, 2);
        addButtons(gridLayout);

        this.layout.visitWidgets(this::addRenderableWidget);
    }

    protected abstract void addButtons(GridLayout gridLayout);

    @Override
    protected void repositionElements() {
        if (this.backgroundScreen != null) {
            this.backgroundScreen.resize(this.width, this.height);
        }

        arrangeLayout();
    }

    private void arrangeLayout() {
        this.layout.arrangeElements();
        FrameLayout.alignInRectangle(this.layout, this.getRectangle(), 0.5F, 0.5F);
        this.window = new ScreenRectangle(this.layout.getX() - 8, this.layout.getY() - 8, this.layout.getWidth() + 16, this.layout.getHeight() + 16 + 1);
    }

    protected ScreenRectangle window() {
        return this.window;
    }

    // 26.1-26.3
    public void extractBackground(final GuiGraphicsExtractor graphics, final int mouseX, final int mouseY, final float a) {
        extractModalBackground(graphics, mouseX, mouseY, a);
    }

    // 26.4+
    public void extractBackground(final GuiGraphicsExtractor graphics) {
        extractModalBackground(graphics, 0, 0, 0.0F);
    }

    private void extractModalBackground(final GuiGraphicsExtractor graphics, final int mouseX, final int mouseY, final float a) {
        if (this.backgroundScreen != null) {
            McVersionCompat.INSTANCE.extractBackgroundScreen(graphics, this.backgroundScreen, mouseX, mouseY, a);
            this.extractBlurredBackground(graphics);
        } else {
            if (this.isInGameUi()) {
                this.extractTransparentBackground(graphics);
            } else {
                if (this.minecraft.level == null) {
                    McVersionCompat.INSTANCE.extractPanorama(this, graphics, a);
                }
                this.extractBlurredBackground(graphics);
                this.extractMenuBackground(graphics);
            }
            McVersionCompat.INSTANCE.extractDeferredSubtitles(this.minecraft);
        }
    }

    // 26.1-26.3
    public void extractRenderState(final GuiGraphicsExtractor graphics, final int mouseX, final int mouseY, final float a) {
        extractWindow(graphics, mouseX, mouseY, a);
    }

    // 26.4+
    public void extractRenderState(final GuiGraphicsExtractor graphics) {
        extractWindow(graphics, 0, 0, 0.0F);
    }

    protected void extractWindow(final GuiGraphicsExtractor graphics, final int mouseX, final int mouseY, final float a) {
        float opacity = opacity();
        if (opacity < 1.0F) fadeWidgets(opacity); // It allocates an iterator, which only a fading window needs
        McVersionCompat.INSTANCE.blitGuiTexturedSprite(graphics, McVersionCompat.INSTANCE.getModalBackgroundSprite(), this.window.left(), this.window.top(), this.window.width(), this.window.height(), ARGB.white(opacity));
        for (Renderable renderable : this.renderables) {
            McVersionCompat.INSTANCE.extractRenderable(renderable, graphics, mouseX, mouseY, a);
        }
    }

    protected float opacity() {
        return 1.0F;
    }

    @Override
    public boolean mouseClicked(final MouseButtonEvent event, final boolean doubleClick) {
        if (this.window.containsPoint((int) event.x(), (int) event.y())) {
            return super.mouseClicked(event, doubleClick);
        }

        if (closesOnOutsideClick()) {
            onClose();
        }
        return true;
    }

    protected boolean closesOnOutsideClick() {
        return shouldCloseOnEsc();
    }

    @Override
    public void onClose() {
        McVersionCompat.INSTANCE.setScreen(this.minecraft, this.backgroundScreen);
    }

    @Override
    public boolean isPauseScreen() {
        return this.backgroundScreen != null && this.backgroundScreen.isPauseScreen(); // Pauses as the screen under it does
    }

    public float blurProgress() {
        return 1.0F;
    }

    /** @return the screen {@code screen} is drawn over, if it's a modal */
    public static @Nullable Screen backgroundOf(@Nullable Screen screen) {
        return screen instanceof BaseModalScreen modal ? modal.backgroundScreen : null;
    }

    protected static Component link(String key, URI uri) {
        return WebsiteLinks.link(Component.translatable(key), uri);
    }
}
