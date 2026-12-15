package io.github.kosmx.emotes.arch.screen.components;

import com.zigythebird.playeranimcore.animation.Animation;
import io.github.kosmx.emotes.PlatformTools;
import io.github.kosmx.emotes.arch.McVersionCompat;
import io.github.kosmx.emotes.arch.gui.dropdown.DropdownLayer;
import io.github.kosmx.emotes.arch.gui.dropdown.MoreButton;
import io.github.kosmx.emotes.arch.gui.widgets.EmoteListWidget;
import io.github.kosmx.emotes.arch.gui.widgets.search.ISearchEngine;
import io.github.kosmx.emotes.arch.library.modals.AcceptPrivacyScreen;
import io.github.kosmx.emotes.arch.library.LibraryFolderEntry;
import io.github.kosmx.emotes.arch.library.LibraryNotifications;
import io.github.kosmx.emotes.arch.library.LibraryStatus;
import io.github.kosmx.emotes.arch.library.modals.BaseModalScreen;
import io.github.kosmx.emotes.arch.screen.ingame.PlaybackFadeScreen;
import io.github.kosmx.emotes.arch.screen.utils.EmoteListener;
import io.github.kosmx.emotes.common.CommonData;
import io.github.kosmx.emotes.server.config.Serializer;
import io.github.kosmx.emotes.server.serializer.EmoteSerializer;
import io.github.kosmx.emotes.server.serializer.EmoteWriter;
import io.github.kosmx.emotes.server.services.InstanceService;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.components.EditBox;
import net.minecraft.client.gui.layouts.LinearLayout;
import net.minecraft.client.gui.narration.NarrationElementOutput;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.options.OptionsSubScreen;
import net.minecraft.client.gui.screens.recipebook.RecipeBookComponent;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.network.chat.CommonComponents;
import net.minecraft.network.chat.Component;
import org.jetbrains.annotations.Nullable;
import org.jspecify.annotations.NonNull;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;

/**
 * Like {@link OptionsSubScreen} but with emotes.
 * Use to create your list of emotes. (dima_dencep uses it)
 */
public abstract class EmoteSubScreen extends PreviewScreen {
    private static final int SEARCH_GAP = Button.DEFAULT_SPACING / 2;
    protected static final Component ACTIONS_GUIDE = Component.translatable("emotecraft.guide.list", MoreButton.DOTS);

    protected final boolean reloadOnOpen;
    protected final ISearchEngine searchEngine;
    protected final DropdownLayer dropdowns = new DropdownLayer();

    @Nullable
    public EmoteListener watcher;
    @Nullable
    protected EmoteListWidget list;
    @Nullable
    protected EditBox searchBox;

    protected EmoteSubScreen(Component title, boolean reloadOnOpen, Screen lastScreen) {
        this(title, reloadOnOpen, ISearchEngine.getInstance(), lastScreen);
    }

    protected EmoteSubScreen(Component title, boolean reloadOnOpen, ISearchEngine searchEngine, Screen lastScreen) {
        super(title, lastScreen);
        this.reloadOnOpen = reloadOnOpen;
        this.searchEngine = searchEngine;
    }

    @Override
    protected void init() {
        super.init();
        this.renderables.add(this.searchEngine);
        this.renderables.add(this.dropdowns);
    }

    @Override
    public void added() {
        if (this.watcher == null) {
            this.watcher = EmoteListener.create(InstanceService.INSTANCE.getExternalEmoteDir());
            if (this.reloadOnOpen && this.watcher != null) this.watcher.load(this::addOptions, this.minecraft);
        }
        super.added();
    }

    @Override
    protected void addTitle() {
        if (this.list == null) {
            this.list = newEmoteListWidget();
            this.searchBox = this.searchEngine.createEditBox(this.font, RecipeBookComponent.SEARCH_HINT, this.list::getEmotes);
            this.searchBox.setHint(RecipeBookComponent.SEARCH_HINT);
            this.searchBox.setResponder(_ -> this.list.refreshFilter());
            addOptions();
        }
        LinearLayout navigation = this.layout.addToHeader(LinearLayout.horizontal().spacing(SEARCH_GAP));
        navigation.addChild(this.list.backButton());
        navigation.addChild(this.searchBox);
    }

    protected EmoteListWidget newEmoteListWidget() {
        return new EmoteListWidget(
                this.minecraft, width, this.layout.getContentHeight(), this.layout.getHeaderHeight(), 36, this.dropdowns
        ) {
            @Override
            public void setSelected(@Nullable EmoteListWidget.ListEntry entry) {
                super.setSelected(entry);
                if (!playsOnPress()) onPressed(entry, true);
            }

            @Override
            protected boolean playsOnPress() {
                return EmoteSubScreen.this.playsOnPress();
            }

            @Override
            protected void pressEmote(EmoteLikeEntry entry, boolean withSound) {
                onPressed(entry, withSound);
            }

            @Override
            public boolean setLastFolder(@Nullable FolderEntry folder) {
                if (folder instanceof LibraryFolderEntry libraryFolder && PlatformTools.getConfig().cloudLibraryStatus.get() != LibraryStatus.ENABLED) {
                    McVersionCompat.INSTANCE.setScreen(minecraft, new AcceptPrivacyScreen(EmoteSubScreen.this, () -> {
                        PlatformTools.getConfig().cloudLibraryStatus.set(LibraryStatus.ENABLED);
                        Serializer.INSTANCE.saveConfig();
                        LibraryNotifications.refresh(minecraft); // the library was just enabled
                        McVersionCompat.INSTANCE.setScreen(minecraft, EmoteSubScreen.this); // Re-show first, then navigate on the now-active screen.
                        navigate(libraryFolder);
                    }));
                    return false;
                }
                if (super.setLastFolder(folder)) {
                    if (searchBox != null) searchBox.setValue("");
                    if (preview != null) preview.getMannequin().stopEmote();
                    return true;
                }
                return false;
            }

            @Override
            public void refreshFilter() {
                if (searchBox == null) return;
                String search = searchBox.getValue();
                filter(search.isBlank() ? null : searchEngine, search);
            }
        };
    }

    @Override
    protected void addContents() {
        this.layout.addToContents(this.list);
    }

    protected abstract void addOptions();

    @Override
    protected void addFooter() {
        this.layout.addToFooter(Button.builder(CommonComponents.GUI_DONE,
                _ -> onClose()
        ).width(Button.BIG_WIDTH).build());
    }

    protected abstract void onPressed(@Nullable EmoteListWidget.ListEntry selected, boolean withSound);

    protected abstract boolean playsOnPress();

    @Override
    protected void repositionElements() {
        if (this.list != null && this.searchBox != null) {
            int available = this.width - 2 * Button.DEFAULT_SPACING - this.list.backButton().getWidth() - SEARCH_GAP;
            this.searchBox.setWidth(Math.clamp(available, Button.DEFAULT_HEIGHT, Button.BIG_WIDTH));
        }
        if (this.list != null) this.list.updateSize(this.width, this.layout);
        this.layout.arrangeElements();
        if (this.list != null) this.list.refreshScrollAmount(); // The entries follow the position the layout just gave the list
        repositionPreview(this.list != null ? this.list.getRowLeft() : this.width);
    }

    @Override
    public void tick() {
        if (this.watcher != null) {
            try {
                if (this.watcher.pollForChanges()) {
                    this.watcher.load(this::addOptions, this.minecraft);
                }
            } catch (IOException ex) {
                CommonData.LOGGER.warn("Failed to poll for directory changes, stopping", ex);
                this.closeWatcher();
            }
        }
        if (this.list != null) {
            EmoteListWidget.ListEntry hovered = this.list.getHovered();
            if (this.list.getSelected() == hovered) {
                hovered = null;
            }
            if (this.list.isScrolling()) {
                clearPreviewed(true); // Hidden while scrolling, only the emote the list stops on is loaded
            } else if (hovered instanceof EmoteListWidget.EmoteLikeEntry emote) {
                previewEmote(emote, emote::getEmote);
            } else {
                clearPreviewed(hovered instanceof EmoteListWidget.FolderEntry);
            }
        }
        super.tick();
    }

    @Override
    public void removed() {
        if (this.watcher != null) this.watcher.blockWhileLoading();
        super.removed();
    }

    /** Releases the list of the emote screen {@code next} takes away, and reopens the one it brings back; a modal drawn over it keeps it as it is. */
    public static void onScreenChange(@Nullable Screen current, @Nullable Screen next) {
        EmoteSubScreen left = shownBy(current);
        EmoteSubScreen shown = shownBy(next);
        if (left == shown) return;

        if (left != null && left.list != null) left.list.releaseEntries();
        if (shown != null && shown.list != null) shown.list.reopenEntries(); // init is not called again on return
    }

    private static @Nullable EmoteSubScreen shownBy(@Nullable Screen screen) {
        if (screen instanceof PlaybackFadeScreen fade) screen = fade.menu();
        if (screen instanceof EmoteSubScreen emotes) return emotes;
        return BaseModalScreen.backgroundOf(screen) instanceof EmoteSubScreen emotes ? emotes : null;
    }

    private void closeWatcher() {
        if (this.watcher != null) {
            try {
                this.watcher.close();
                this.watcher = null;
            } catch (Throwable th) {
                CommonData.LOGGER.warn("Failed to close watcher!", th);
            }
        }
    }

    @Override
    public void onClose() {
        if (this.watcher != null && this.watcher.isLoading()) {
            PlatformTools.addToast(EmoteListener.RELOADING_WAIT);
            return;
        }
        super.onClose();
    }

    @Override
    public boolean shouldCloseOnEsc() {
        return this.watcher == null || !this.watcher.isLoading();
    }

    @Override
    public boolean mouseClicked(@NonNull MouseButtonEvent event, boolean doubleClick) {
        return this.dropdowns.mouseClicked(event, doubleClick) || super.mouseClicked(event, doubleClick);
    }

    @Override
    public boolean keyPressed(@NonNull KeyEvent event) {
        return this.dropdowns.keyPressed(event) || super.keyPressed(event);
    }

    @Override
    protected void updateNarratedWidget(@NonNull NarrationElementOutput output) {
        if (!this.dropdowns.updateNarration(output)) super.updateNarratedWidget(output);
    }

    @Override
    public boolean mouseScrolled(double mouseX, double mouseY, double scrollX, double scrollY) {
        if (this.dropdowns.mouseScrolled(mouseX, mouseY, scrollX, scrollY) || this.searchEngine.mouseScrolled(mouseX, mouseY, scrollX, scrollY)) {
            return true;
        }
        return super.mouseScrolled(mouseX, mouseY, scrollX, scrollY);
    }

    @Override
    public void onFilesDrop(List<Path> paths) {
        for (Path path : paths) {
            try (Stream<Path> stream = Files.walk(path)) {
                stream.forEach(emote -> {
                    Map<String, Animation> animations = EmoteSerializer.serializeExternalEmote(emote);
                    if (animations.isEmpty()) return;

                    for (Animation animation : animations.values()) {
                        try {
                            EmoteWriter.writeAnimationInBestFormat(animation, InstanceService.INSTANCE.getExternalEmoteDir());
                        } catch (Throwable th) {
                            CommonData.LOGGER.warn("Failed to move animation!", th);
                        }
                    }
                });
            } catch (Throwable th) {
                CommonData.LOGGER.warn("Failed to walk!", th);
            }
        }
    }
}
