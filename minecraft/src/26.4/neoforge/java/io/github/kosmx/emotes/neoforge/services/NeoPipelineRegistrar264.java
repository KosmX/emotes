package io.github.kosmx.emotes.neoforge.services;

import io.github.kosmx.emotes.arch.McVersionCompat;
import io.github.kosmx.emotes.v26_4.ModalBlur264;
import net.minecraft.client.renderer.RenderPassLayouts;
import net.neoforged.neoforge.client.event.RegisterRenderPipelinesEvent;

public final class NeoPipelineRegistrar264 implements INeoPipelineRegistrar {
    @Override
    public void register(RegisterRenderPipelinesEvent event) {
        event.registerStaticPipeline(ModalBlur264.PIPELINE, RenderPassLayouts.COLOR_ONLY);
    }

    @Override
    public boolean isServiceActive() {
        return McVersionCompat.is264Plus();
    }
}
