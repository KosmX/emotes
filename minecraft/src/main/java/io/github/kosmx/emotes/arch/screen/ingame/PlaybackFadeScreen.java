package io.github.kosmx.emotes.arch.screen.ingame;

import com.zigythebird.playeranimcore.animation.Animation;
import io.github.kosmx.emotes.arch.McVersionCompat;
import io.github.kosmx.emotes.arch.gui.animation.MotionScheme;
import io.github.kosmx.emotes.arch.gui.animation.Timeline;
import io.github.kosmx.emotes.arch.gui.animation.Tween;
import io.github.kosmx.emotes.main.EmoteHolder;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.screens.Screen;
import org.joml.Matrix4f;

/** Keeps the outgoing menu visible, without forwarding input to it while the emote starts. */
public final class PlaybackFadeScreen extends Screen {
    private static final Tween FADE = new Tween(3, MotionScheme.SMOOTH);

    private final Screen menu;
    private final boolean blur;
    private final Timeline timeline = new Timeline();
    private float opacity = 1.0F;

    private PlaybackFadeScreen(Screen menu, boolean blur) {
        super(menu.getTitle());
        this.menu = menu;
        this.blur = blur;
    }

    static boolean play(Screen menu, Animation animation) {
        Minecraft minecraft = Minecraft.getInstance();
        McVersionCompat compat = McVersionCompat.INSTANCE;
        if (compat.getScreen(minecraft) != menu || minecraft.player == null) return false;
        boolean blur = menu instanceof FullMenuScreen full && full.blursBackground();
        if (!EmoteHolder.playEmote(minecraft.player, animation)) return false;
        if (compat.getScreen(minecraft) == menu) compat.setScreen(minecraft, new PlaybackFadeScreen(menu, blur));
        return true;
    }

    public Screen menu() {
        return this.menu;
    }

    public float blurProgress() {
        return this.blur ? this.opacity : 0.0F;
    }

    public static float menuOpacity() {
        return McVersionCompat.INSTANCE.getScreen(Minecraft.getInstance()) instanceof PlaybackFadeScreen fade ? fade.opacity : 1.0F;
    }

    public static Matrix4f menuView() {
        // Same model-view as GuiRenderer.draw in 26.1–26.4, with a different color modulator.
        return new Matrix4f().setTranslation(0, 0, -11000.0F);
    }

    // 26.1-26.3
    public void extractBackground(GuiGraphicsExtractor graphics, int mouseX, int mouseY, float partialTick) {
        extractMenu(graphics, partialTick);
    }

    // 26.4+
    public void extractBackground(GuiGraphicsExtractor graphics) {
        extractMenu(graphics, 0.0F);
    }

    private void extractMenu(GuiGraphicsExtractor graphics, float partialTick) {
        this.opacity = 1.0F - FADE.at(this.timeline.elapsedTicks());

        // Use the two boundaries of the modal renderer to isolate the menu between the HUD and overlays.
        graphics.blurBeforeThisStratum();
        extractMenuBackground(graphics);
        graphics.nextStratum();
        McVersionCompat.INSTANCE.extractRenderableWithoutMouse(this.menu, graphics, partialTick);
        graphics.nextStratum();
        graphics.blurBeforeThisStratum();
        McVersionCompat.INSTANCE.extractDeferredSubtitles(this.minecraft);
    }

    @Override
    protected void repositionElements() {
        this.menu.resize(this.width, this.height);
    }

    @Override
    public void tick() {
        if (FADE.isOver(this.timeline.elapsedTicks())) onClose();
    }

    @Override
    public boolean isPauseScreen() {
        return false;
    }
}
