package io.github.kosmx.emotes.arch.mixin.mc261;

import io.github.kosmx.emotes.arch.online.OnlineEmotes;
import net.minecraft.client.Minecraft;
import net.minecraft.client.server.IntegratedServer;
import net.minecraft.world.level.GameType;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** Online Emotes runs in singleplayer only while the world is open to LAN. Called on the server thread. */
@Mixin(IntegratedServer.class)
public abstract class IntegratedServer261Mixin {
    @Inject(method = "publishServer(Lnet/minecraft/world/level/GameType;ZI)Z", at = @At("RETURN"))
    private void emotecraft$onPublishServer(GameType gameType, boolean allowCommands, int port, CallbackInfoReturnable<Boolean> cir) {
        if (cir.getReturnValue()) Minecraft.getInstance().execute(OnlineEmotes::connect);
    }
}
