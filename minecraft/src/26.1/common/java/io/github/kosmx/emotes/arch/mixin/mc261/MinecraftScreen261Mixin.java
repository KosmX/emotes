package io.github.kosmx.emotes.arch.mixin.mc261;

import com.llamalad7.mixinextras.sugar.Local;
import io.github.kosmx.emotes.arch.screen.components.EmoteSubScreen;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.Screen;
import org.jetbrains.annotations.Nullable;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** Screen.removed() doesn't say which screen comes next; an emote screen keeps its list under a library modal. */
@Mixin(Minecraft.class)
public abstract class MinecraftScreen261Mixin {
    @Shadow
    public @Nullable Screen screen;

    @Inject(method = "setScreen", at = @At(value = "INVOKE", target = "Lnet/minecraft/client/gui/screens/Screen;removed()V"))
    private void emotecraft$onScreenRemoved(CallbackInfo ci, @Local(argsOnly = true) @Nullable Screen next) {
        EmoteSubScreen.onScreenChange(this.screen, next);
    }
}
