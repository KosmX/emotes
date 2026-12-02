package io.github.kosmx.emotes.arch.mixin.mc261;

import io.github.kosmx.emotes.arch.mixin.AbstractEmotecraftMixinPlugin;

public final class Mc261MixinPlugin extends AbstractEmotecraftMixinPlugin {
    @Override
    protected boolean isVersionSupported() {
        return !hasClass("net/minecraft/server/MinecraftServer$MultiplayerScope");
    }
}
