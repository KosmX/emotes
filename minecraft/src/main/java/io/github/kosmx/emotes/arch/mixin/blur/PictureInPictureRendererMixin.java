package io.github.kosmx.emotes.arch.mixin.blur;

import io.github.kosmx.emotes.arch.screen.ingame.PlaybackFadeScreen;
import net.minecraft.client.gui.render.pip.PictureInPictureRenderer;
import net.minecraft.client.renderer.entity.state.AvatarRenderState;
import net.minecraft.client.renderer.state.gui.pip.GuiEntityRenderState;
import net.minecraft.client.renderer.state.gui.pip.PictureInPictureRenderState;
import net.minecraft.util.ARGB;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.Constant;
import org.spongepowered.asm.mixin.injection.ModifyConstant;

@Mixin(PictureInPictureRenderer.class)
public abstract class PictureInPictureRendererMixin {
    // Entity previews use premultiplied alpha, so their RGB has to follow the menu's alpha too.
    @ModifyConstant(method = "blitTexture", constant = @Constant(intValue = -1))
    private int emotecraft$fadePreview(int color, PictureInPictureRenderState state) {
        if (!(state instanceof GuiEntityRenderState entity) || !(entity.renderState() instanceof AvatarRenderState)) return color;
        float opacity = PlaybackFadeScreen.menuOpacity();
        return opacity < 1.0F ? ARGB.scaleRGB(color, opacity) : color;
    }
}
