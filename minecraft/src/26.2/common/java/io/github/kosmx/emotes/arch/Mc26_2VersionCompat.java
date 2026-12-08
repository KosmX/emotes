package io.github.kosmx.emotes.arch;

import io.github.kosmx.emotes.arch.screen.utils.UnsafeClientLevel262To263;
import net.minecraft.client.multiplayer.ClientLevel;

public final class Mc26_2VersionCompat implements Pre263VersionCompat, Mc262PlusVersionCompat {
    @Override
    public ClientLevel getUnsafeClientLevel() {
        return UnsafeClientLevel262To263.INSTANCE;
    }

    @Override
    public boolean isServiceActive() {
        return McVersionCompat.is262Plus() && !McVersionCompat.is263Plus();
    }
}
