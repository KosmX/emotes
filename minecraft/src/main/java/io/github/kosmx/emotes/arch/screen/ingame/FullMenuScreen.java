package io.github.kosmx.emotes.arch.screen.ingame;

import com.zigythebird.playeranim.util.ClientUtil;
import io.github.kosmx.emotes.arch.McVersionCompat;
import io.github.kosmx.emotes.arch.gui.widgets.EmoteListWidget;
import io.github.kosmx.emotes.arch.gui.widgets.GuideWidget;
import io.github.kosmx.emotes.arch.library.LibraryModals;
import io.github.kosmx.emotes.arch.screen.EmoteMenu;
import io.github.kosmx.emotes.arch.screen.components.EmoteSubScreen;
import io.github.kosmx.emotes.common.CommonData;
import io.github.kosmx.emotes.main.EmoteHolder;
import io.github.kosmx.emotes.main.emotePlay.EmotePlayer;
import io.github.kosmx.emotes.main.mixinFunctions.IPlayerEntity;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.layouts.LinearLayout;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.network.chat.CommonComponents;
import net.minecraft.network.chat.Component;
import org.jetbrains.annotations.Nullable;
import org.jspecify.annotations.NonNull;

public class FullMenuScreen extends EmoteSubScreen {
    protected static final Component TITLE = Component.translatable("emotecraft.emotelist");
    protected static final Component CONFIG = Component.translatable("emotecraft.config");

    @Nullable
    private GuideWidget guide;

    public FullMenuScreen(Screen parent) {
        super(TITLE, false, parent);
    }

    @Override
    protected void addOptions() {
        this.list.setEmotes(EmoteHolder.list, false);
    }

    @Override
    protected void addPlayerPreview() {
        super.addPlayerPreview();
        if (this.guide == null) {
            this.guide = new GuideWidget(ACTIONS_GUIDE, this.font, Button.SMALL_WIDTH * 2);
        }
        addRenderableWidget(this.guide); // After the list, whose background runs under it; not in the layout, it is placed right of the list
    }

    @Override
    protected void addFooter() {
        LinearLayout linearLayout = this.layout.addToFooter(LinearLayout.horizontal().spacing(Button.DEFAULT_SPACING));

        if (this.list != null) linearLayout.addChild(this.list.createBackButton());

        linearLayout.addChild(Button.builder(CommonComponents.GUI_CANCEL, _ -> onClose())
                .build()
        );
        linearLayout.addChild(Button.builder(FullMenuScreen.CONFIG, _ -> McVersionCompat.INSTANCE.setScreen(this.minecraft, new EmoteMenu(this)))
                .build()
        );
    }

    @Override
    protected void repositionElements() {
        super.repositionElements();
        if (this.guide != null && this.list != null) {
            this.guide.centerIn(this.list.getScrollbarRight(), this.layout.getHeaderHeight(), this.width, this.layout.getHeaderHeight() + this.layout.getContentHeight());
        }
    }

    @Override
    protected void onPressed(EmoteListWidget.ListEntry selected, boolean withSound) {
        if (selected instanceof EmoteListWidget.EmoteLikeEntry entry) {
            entry.getEmote().whenCompleteAsync((animation, throwable) -> {
                if (throwable != null) {
                    LibraryModals.show(throwable);
                    CommonData.LOGGER.error("Failed to load emote!", throwable);
                    return;
                }
                EmoteHolder.playEmote(ClientUtil.getClientPlayer(), withSound ? animation : EmoteHolder.withoutSound(animation));
            }, this.minecraft);
            if (this.lastScreen instanceof FastMenuScreen fast) this.lastScreen = fast.parent;
        }
    }

    @Override
    protected boolean playsOnPress() {
        return true;
    }

    @Override
    protected void extractBlurredBackground(@NonNull GuiGraphicsExtractor graphics) {
        if (this.minecraft.player instanceof IPlayerEntity entity &&
                EmotePlayer.isRunningEmote(entity.emotecraft$getEmote())
        ) {
            return;
        }

        super.extractBlurredBackground(graphics);
    }

    @Override
    public void tick() {
        if (this.preview != null && this.list.getSelected() == this.list.getHovered()) {
            this.preview.getMannequin().stopEmote();
        }
        super.tick();
    }

    @Override
    public boolean isPauseScreen() {
        return false;
    }
}
