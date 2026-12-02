package io.github.kosmx.emotes.arch.mixin.mc262plus;

import io.github.kosmx.emotes.arch.mixin.AbstractEmotecraftMixinPlugin;

public final class Mc262PlusMixinPlugin extends AbstractEmotecraftMixinPlugin {
    @Override
    protected boolean isVersionSupported() {
        return hasClass("net/minecraft/server/MinecraftServer$MultiplayerScope");
    }
}
