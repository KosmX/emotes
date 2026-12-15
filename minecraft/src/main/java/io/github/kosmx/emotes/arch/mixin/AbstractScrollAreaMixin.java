package io.github.kosmx.emotes.arch.mixin;

import com.llamalad7.mixinextras.sugar.Local;
import io.github.kosmx.emotes.arch.gui.widgets.EmoteListWidget;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.AbstractScrollArea;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(AbstractScrollArea.class)
public abstract class AbstractScrollAreaMixin {
    @Shadow @Final private AbstractScrollArea.ScrollbarSettings scrollbarSettings;

    @Inject(method = "extractScrollbar", at = @At("HEAD"), cancellable = true)
    private void emotecraft$folderScrollbar(CallbackInfo ci, @Local(argsOnly = true) GuiGraphicsExtractor graphics) {
        if ((Object) this instanceof EmoteListWidget list && list.extractTransitionScrollbar(graphics, this.scrollbarSettings)) {
            ci.cancel();
        }
    }
}
