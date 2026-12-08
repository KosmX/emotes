package io.github.kosmx.emotes.mc263Plus;

import com.mojang.authlib.exceptions.AuthenticationException;
import com.mojang.blaze3d.Blaze3D;
import com.mojang.blaze3d.platform.InputConstants;
import io.github.kosmx.emotes.arch.Mc262PlusVersionCompat;
import net.minecraft.client.Minecraft;
import net.minecraft.client.input.KeyEvent;

import java.net.URI;
import java.nio.file.Path;
import java.util.OptionalInt;
import java.util.UUID;

public interface Mc263PlusVersionCompat extends Mc262PlusVersionCompat {
    @Override
    default void openPath(Path path) {
        Blaze3D.openPath(path);
    }

    @Override
    default void openUri(URI uri) {
        Blaze3D.openUri(uri);
    }

    @Override
    default OptionalInt getNumericKeyValue(KeyEvent keyEvent) {
        return InputConstants.getKey(keyEvent).getNumericKeyValue();
    }

    @Override
    default int getKeyB() {
        return InputConstants.KEY_B;
    }

    @Override
    default int getMouseButtonLeft() {
        return InputConstants.MOUSE_BUTTON_LEFT;
    }

    @Override
    default int getMouseButtonRight() {
        return InputConstants.MOUSE_BUTTON_RIGHT;
    }

    @Override
    default void joinServer(Minecraft mc, UUID profileId, String accessToken, String serverId) throws AuthenticationException {
        mc.services().sessionService().joinServer(profileId, accessToken, serverId);
    }
}
