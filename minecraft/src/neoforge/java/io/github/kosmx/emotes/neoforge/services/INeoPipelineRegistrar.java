package io.github.kosmx.emotes.neoforge.services;

import net.neoforged.neoforge.client.event.RegisterRenderPipelinesEvent;
import org.redlance.common.services.AdvancedService;
import org.redlance.common.services.ServiceUtils;

public interface INeoPipelineRegistrar extends AdvancedService {
    INeoPipelineRegistrar INSTANCE = ServiceUtils.loadService(INeoPipelineRegistrar.class);

    void register(RegisterRenderPipelinesEvent event);
}
