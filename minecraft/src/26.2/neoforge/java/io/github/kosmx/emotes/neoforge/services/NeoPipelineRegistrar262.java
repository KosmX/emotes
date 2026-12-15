package io.github.kosmx.emotes.neoforge.services;

import io.github.kosmx.emotes.arch.McVersionCompat;
import io.github.kosmx.emotes.arch.gui.blur.ModalBlur262;
import net.neoforged.neoforge.client.event.RegisterRenderPipelinesEvent;

public final class NeoPipelineRegistrar262 implements INeoPipelineRegistrar {
    @Override
    public void register(RegisterRenderPipelinesEvent event) {
        event.registerPipeline(ModalBlur262.PIPELINE);
    }

    @Override
    public boolean isServiceActive() {
        return McVersionCompat.is262Plus() && !McVersionCompat.is263Plus();
    }
}
