package io.github.kosmx.emotes.arch.gui.widgets;

import io.github.kosmx.emotes.arch.McVersionCompat;
import io.github.kosmx.emotes.arch.gui.animation.Timeline;
import io.github.kosmx.emotes.arch.gui.animation.Tween;
import io.github.kosmx.emotes.arch.gui.widgets.EmoteListWidget.FolderEntry;
import io.github.kosmx.emotes.arch.gui.widgets.EmoteListWidget.HeaderEntry;
import io.github.kosmx.emotes.arch.gui.widgets.EmoteListWidget.ListEntry;
import io.github.kosmx.emotes.arch.library.modals.ShareScreen;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.AbstractScrollArea.ScrollbarSettings;
import net.minecraft.client.gui.navigation.ScreenRectangle;
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.util.ARGB;
import net.minecraft.util.Mth;
import org.jetbrains.annotations.Nullable;
import org.joml.Matrix3x2fStack;

import java.util.List;

import static io.github.kosmx.emotes.arch.gui.animation.MotionScheme.SMOOTH;

/** The list and the flying icon share one reversible timeline. */
final class FolderTransition {
    private static final float DURATION = 5;
    private static final float MAX_FINISH_TICKS = 1;
    // Keep the relative timings of the 47-frame reference as the duration changes.
    private static final float FRAME = DURATION / 47;
    private static final Tween SLIDE = new Tween(46 * FRAME, SMOOTH);
    private static final Tween PARENT_FADE = new Tween(22 * FRAME, SMOOTH);
    private static final Tween CHILD_FADE = new Tween(22 * FRAME, 24 * FRAME, SMOOTH);
    private static final Tween FLIGHT = new Tween(DURATION, SMOOTH);

    record Page(HeaderEntry header, List<ListEntry> rows, double scroll, @Nullable ScreenRectangle scroller) {
        Page(EmoteListWidget list) {
            this(list.header(), list.children().stream().filter(list::isVisibleRow).toList(), list.scrollAmount(), list.scrollerBounds());
        }
    }

    private final EmoteListWidget list;
    private Page source;
    private final FolderEntry folder;
    private final ShareScreen.Icon icon;
    private boolean back;
    private final Timeline timeline = new Timeline();
    private float start;
    private float time;
    private float speed = 1;
    private float delay;
    private @Nullable FolderTransition finishing;
    private @Nullable Page frozen;

    FolderTransition(EmoteListWidget list, Page source, @Nullable FolderEntry selected, @Nullable FolderTransition active) {
        this.list = list;
        this.source = source;
        this.back = selected == null;
        this.folder = selected == null ? source.header.folder : selected;
        this.icon = this.folder.icon(true);
        this.start = this.back ? DURATION : 0;
        this.time = this.start;
        if (active != null) {
            // Only finish the movement on screen. Rapid clicks never queue up a chain of flights.
            this.finishing = active.finishing == null ? active : active.finishing;
            if (this.finishing == active) active.frozen = source;
            this.delay = this.finishing.finishSoon();
        }
    }

    private float finishSoon() {
        float remaining = this.back ? this.time : DURATION - this.time;
        this.speed = Math.max(this.speed, remaining / MAX_FINISH_TICKS);
        this.delay = 0;
        this.start = this.time;
        this.timeline.restart();
        return remaining / this.speed;
    }

    boolean canReverse(HeaderEntry destination, boolean back) {
        return this.back != back && this.source.header.folder == destination.folder;
    }

    FolderTransition reverse(Page from) {
        this.list.setScrollAmount(this.source.scroll);
        if (this.finishing != null) {
            // The next flight hasn't begun. Keep the one still on screen.
            this.finishing.frozen = null;
            return this.finishing;
        }
        this.back = !this.back;
        this.source = from;
        this.delay = 0;
        this.speed = 1;
        this.start = this.time;
        this.timeline.restart();
        return this;
    }

    /** Hit-test only the visible incoming rows, in the coordinates used by their action buttons. */
    @Nullable MouseButtonEvent incomingClick(MouseButtonEvent event) {
        if (this.finishing != null || opacity(this.back) <= 0) return null;
        double x = event.x() - offset(this.back);
        if (x < this.list.getRowLeft() || x >= this.list.getRowRight()) return null;
        return new MouseButtonEvent(x, event.y(), event.buttonInfo());
    }

    private HeaderEntry path() {
        if (this.back) return this.source.header;
        return this.frozen == null ? this.list.header() : this.frozen.header;
    }

    boolean isFlying(ListEntry entry) {
        if (this.finishing != null) return this.finishing.isFlying(entry);
        return entry == this.folder || entry == path();
    }

    /** @return whether the transition has finished */
    boolean advance() {
        if (this.finishing != null) {
            if (!this.finishing.advance()) return false;
            this.finishing = null;
        }
        float elapsed = Math.max(0, this.timeline.elapsedTicks() - this.delay) * this.speed;
        this.time = this.start + (this.back ? -elapsed : elapsed);
        return this.back ? this.time <= 0 : this.time >= DURATION;
    }

    private float opacity(boolean parent) {
        return parent ? 1 - PARENT_FADE.at(this.time) : CHILD_FADE.at(this.time);
    }

    private float offset(boolean parent) {
        float slide = SLIDE.at(this.time);
        return this.list.getRowWidth() * (parent ? -0.27F * slide : 0.28F * (1 - slide));
    }

    void extractIncoming(GuiGraphicsExtractor graphics, ListEntry row) {
        if (this.finishing == null) extractRow(graphics, row, this.back);
    }

    private void extractRow(GuiGraphicsExtractor graphics, ListEntry row, boolean parent) {
        float alpha = opacity(parent);
        if (alpha <= 0) return;
        graphics.enableScissor(this.list.getRowLeft(), this.list.getY(), this.list.getRowRight(), this.list.getBottom());
        graphics.pose().pushMatrix();
        graphics.pose().translate(offset(parent), 0);
        row.extractEntryContentSafe(graphics, row == this.folder, alpha);
        graphics.pose().popMatrix();
        graphics.disableScissor();
    }

    void extract(GuiGraphicsExtractor graphics) {
        if (this.finishing != null) {
            this.finishing.extract(graphics);
            return;
        }
        for (ListEntry row : this.source.rows) extractRow(graphics, row, !this.back);
        if (this.frozen != null) {
            for (ListEntry row : this.frozen.rows) extractRow(graphics, row, this.back);
        }
        extractFlight(graphics);
    }

    void extractScrollbar(GuiGraphicsExtractor graphics, ScrollbarSettings settings) {
        if (this.finishing != null) {
            this.finishing.extractScrollbar(graphics, settings);
            return;
        }
        ScreenRectangle target = this.frozen == null ? this.list.scrollerBounds() : this.frozen.scroller;
        ScreenRectangle parent = this.back ? target : this.source.scroller;
        ScreenRectangle child = this.back ? this.source.scroller : target;
        if (parent == null && child == null) return;

        // A shared track stays opaque while the thumb moves between the two scroll positions.
        float t = FLIGHT.at(this.time);
        float alpha = parent == null ? t : child == null ? 1 - t : 1;
        if (alpha <= 0) return;
        ScreenRectangle thumb = parent == null ? child : parent;
        int top = thumb.top();
        int bottom = thumb.bottom();
        if (parent != null && child != null) {
            top = Mth.lerpInt(t, parent.top(), child.top());
            bottom = Mth.lerpInt(t, parent.bottom(), child.bottom());
        }
        int color = ARGB.white(alpha);
        McVersionCompat compat = McVersionCompat.INSTANCE;
        if (settings.backgroundSprite() != null) {
            compat.blitGuiTexturedSprite(graphics, settings.backgroundSprite(), thumb.left(), this.list.getY(), thumb.width(), this.list.getHeight(), color);
        }
        compat.blitGuiTexturedSprite(graphics, settings.scrollerSprite(), thumb.left(), top, thumb.width(), bottom - top, color);
    }

    private void extractFlight(GuiGraphicsExtractor graphics) {
        ScreenRectangle bounds = this.icon.bounds();
        HeaderEntry header = path();
        float t = FLIGHT.at(this.time);
        float startX = bounds.left() + bounds.width() / 2.0F;
        float startY = bounds.top() + bounds.height() / 2.0F;
        float endX = header.iconX() + HeaderEntry.ICON_SIZE / 2.0F;
        float endY = Math.max(this.list.getY() - HeaderEntry.ICON_SIZE / 2.0F, header.iconY() + HeaderEntry.ICON_SIZE / 2.0F);
        // A shallower arc on the first row keeps the icon below the search field.
        float lift = Math.clamp((bounds.top() - this.list.getY()) * 0.4F, 0, 16);
        float x = Mth.lerp(t, startX, endX);
        float y = Mth.lerp(t, startY, endY) - lift * (float) Math.sin(Math.PI * t);
        float size = Mth.lerp(t, bounds.width(), HeaderEntry.ICON_SIZE);

        Matrix3x2fStack pose = graphics.pose();
        pose.pushMatrix();
        pose.translate(x - startX, y - startY);
        pose.scaleAround(size / bounds.width(), startX, startY);
        EmoteListWidget.extractIcon(graphics, this.icon, 1);
        pose.popMatrix();
    }
}
