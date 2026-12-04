package io.github.kosmx.emotes.arch;

public final class Mc26_2VersionCompat implements Pre263VersionCompat, Mc262PlusVersionCompat {
    @Override
    public boolean isServiceActive() {
        return Pre263VersionCompat.hasMultiplayerScope() && !Pre263VersionCompat.hasBlaze3DOpenPath();
    }
}
