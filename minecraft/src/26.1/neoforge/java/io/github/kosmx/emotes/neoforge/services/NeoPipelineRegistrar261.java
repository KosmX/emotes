package io.github.kosmx.emotes.neoforge.services;

import io.github.kosmx.emotes.arch.McVersionCompat;
import io.github.kosmx.emotes.arch.gui.blur.ModalBlur261;
import net.neoforged.neoforge.client.event.RegisterRenderPipelinesEvent;

public final class NeoPipelineRegistrar261 implements INeoPipelineRegistrar {
    @Override
    public void register(RegisterRenderPipelinesEvent event) {
        event.registerPipeline(ModalBlur261.PIPELINE);
    }

    @Override
    public boolean isServiceActive() {
        return !McVersionCompat.is262Plus();
    }
}
