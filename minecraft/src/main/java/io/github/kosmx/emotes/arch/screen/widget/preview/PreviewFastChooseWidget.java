package io.github.kosmx.emotes.arch.screen.widget.preview;

import com.mojang.authlib.GameProfile;
import io.github.kosmx.emotes.PlatformTools;
import io.github.kosmx.emotes.arch.gui.animation.Timeline;
import io.github.kosmx.emotes.arch.gui.animation.Tween;
import io.github.kosmx.emotes.arch.gui.dropdown.DropdownLayer;
import io.github.kosmx.emotes.arch.gui.widgets.PlayerPreview;
import io.github.kosmx.emotes.arch.screen.widget.AbstractFastChooseWidget;
import io.github.kosmx.emotes.arch.screen.widget.FastChooseController;
import io.github.kosmx.emotes.arch.screen.widget.preview.elemets.PlayerChooseCircleElement;
import io.github.kosmx.emotes.arch.screen.widget.preview.elemets.PlayerChooseSquareElement;
import net.minecraft.SharedConstants;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.components.AbstractWidget;
import net.minecraft.client.gui.narration.NarrationElementOutput;
import net.minecraft.network.chat.CommonComponents;
import net.minecraft.util.EasingType;
import org.jspecify.annotations.NonNull;
import org.jspecify.annotations.Nullable;

public class PreviewFastChooseWidget extends AbstractFastChooseWidget {
    private static final Tween OPENING = new Tween(SharedConstants.TICKS_PER_SECOND / 3.0F, EasingType.OUT_CIRC);
    private final @Nullable Timeline opening;

    public PreviewFastChooseWidget(FastChooseController controller, DropdownLayer dropdowns, boolean animated, int x, int y, int size) {
        super(controller, dropdowns, x, y, size, CommonComponents.EMPTY);

        GameProfile profile = Minecraft.getInstance().getGameProfile();
        if (PlatformTools.getConfig().oldChooseWheel.get()) {
            addChild(new PlayerChooseCircleElement(this, profile, 0, 0F));
            addChild(new PlayerChooseCircleElement(this, profile, 1, 45F));
            addChild(new PlayerChooseCircleElement(this, profile, 2, 90F));
            addChild(new PlayerChooseCircleElement(this, profile, 3, 135F));
            addChild(new PlayerChooseCircleElement(this, profile, 4, 180f));
            addChild(new PlayerChooseCircleElement(this, profile, 5, 225F));
            addChild(new PlayerChooseCircleElement(this, profile, 6, 270F));
            addChild(new PlayerChooseCircleElement(this, profile, 7, 315F));
        } else {
            addChild(new PlayerChooseSquareElement(this, profile, 0, -1, -1));
            addChild(new PlayerChooseSquareElement(this, profile, 1, 0, -1));
            addChild(new PlayerChooseSquareElement(this, profile, 2, 1, -1));
            addChild(new PlayerChooseSquareElement(this, profile, 3, -1, 0));
            addChild(new PlayerChooseSquareElement(this, profile, 4, 1, 0));
            addChild(new PlayerChooseSquareElement(this, profile, 5, -1, 1));
            addChild(new PlayerChooseSquareElement(this, profile, 6, 0, 1));
            addChild(new PlayerChooseSquareElement(this, profile, 7, 1, 1));
        }
        this.opening = animated ? new Timeline() : null;
    }

    @Override
    protected void updateWidgetNarration(@NonNull NarrationElementOutput narrationElementOutput) {
        defaultButtonNarrationText(narrationElementOutput);
    }

    @Override
    public void tick() {
        for (AbstractWidget widget : this.children()) {
            if (widget instanceof PlayerPreview preview) preview.tick();
        }
    }

    @Override
    protected float openingProgress() {
        return this.opening == null ? 1.0F : OPENING.at(this.opening.elapsedTicks());
    }
}
