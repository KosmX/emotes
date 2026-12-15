package io.github.kosmx.emotes.arch.mixin.blur;

import com.zigythebird.playeranim.accessors.IAvatarAnimationState;
import io.github.kosmx.emotes.arch.screen.ingame.PlaybackFadeScreen;
import io.github.kosmx.emotes.arch.screen.utils.UnsafeMannequin;
import net.minecraft.client.gui.render.pip.PictureInPictureRenderer;
import net.minecraft.client.renderer.state.gui.pip.GuiEntityRenderState;
import net.minecraft.client.renderer.state.gui.pip.PictureInPictureRenderState;
import net.minecraft.util.ARGB;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.Constant;
import org.spongepowered.asm.mixin.injection.ModifyConstant;

@Mixin(PictureInPictureRenderer.class)
public abstract class PictureInPictureRendererMixin {
    @ModifyConstant(method = "blitTexture", constant = @Constant(intValue = -1))
    private int emotecraft$fadePreview(int color, PictureInPictureRenderState state) {
        if (!(state instanceof GuiEntityRenderState entity) || !(entity.renderState() instanceof IAvatarAnimationState avatar)) return color;
        var manager = avatar.playerAnimLib$getAnimManager();
        float alpha = manager != null && manager.getAvatar() instanceof UnsafeMannequin mannequin ? mannequin.previewAlpha : 1.0F;

        // The menu shader already applies its alpha. Premultiplied RGB needs both fades here.
        float rgbScale = alpha * PlaybackFadeScreen.menuOpacity();
        return rgbScale < 1.0F ? ARGB.scaleRGB(ARGB.multiplyAlpha(color, alpha), rgbScale) : color;
    }
}
