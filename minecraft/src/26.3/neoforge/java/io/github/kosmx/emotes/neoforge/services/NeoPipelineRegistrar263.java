package io.github.kosmx.emotes.neoforge.services;

import io.github.kosmx.emotes.arch.McVersionCompat;
import io.github.kosmx.emotes.arch.gui.blur.ModalBlur263;
import net.neoforged.neoforge.client.event.RegisterRenderPipelinesEvent;

public final class NeoPipelineRegistrar263 implements INeoPipelineRegistrar {
    @Override
    public void register(RegisterRenderPipelinesEvent event) {
        event.registerPipeline(ModalBlur263.PIPELINE);
    }

    @Override
    public boolean isServiceActive() {
        return McVersionCompat.is263Plus() && !McVersionCompat.is264Plus();
    }
}
