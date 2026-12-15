package io.github.kosmx.emotes.neoforge;

import io.github.kosmx.emotes.arch.ClientCommands;
import io.github.kosmx.emotes.arch.EmotecraftClientMod;
import io.github.kosmx.emotes.arch.network.client.ClientNetwork;
import io.github.kosmx.emotes.arch.online.OnlineEmotes;
import io.github.kosmx.emotes.arch.online.OnlineNetworkInstance;
import io.github.kosmx.emotes.arch.screen.EmoteMenu;
import io.github.kosmx.emotes.common.CommonData;
import io.github.kosmx.emotes.neoforge.services.INeoPipelineRegistrar;
import net.minecraft.client.Minecraft;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.ModContainer;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.client.event.ClientPlayerNetworkEvent;
import net.neoforged.neoforge.client.event.ClientTickEvent;
import net.neoforged.neoforge.client.event.RegisterClientCommandsEvent;
import net.neoforged.neoforge.client.event.RegisterKeyMappingsEvent;
import net.neoforged.neoforge.client.event.RegisterRenderPipelinesEvent;
import net.neoforged.neoforge.client.event.lifecycle.ClientStartedEvent;
import net.neoforged.neoforge.client.event.lifecycle.ClientStoppingEvent;
import net.neoforged.neoforge.client.gui.IConfigScreenFactory;
import net.neoforged.neoforge.client.network.ClientPacketDistributor;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.entity.EntityJoinLevelEvent;
import net.neoforged.neoforge.event.entity.EntityLeaveLevelEvent;

@Mod(value = CommonData.MOD_ID, dist = Dist.CLIENT)
public class EmotecraftClientNeoMod extends EmotecraftClientMod {

    public EmotecraftClientNeoMod(ModContainer container, IEventBus modEventBus) {
        container.registerExtensionPoint(IConfigScreenFactory.class, (_, screen) -> new EmoteMenu(screen));
        super.onInitializeClient();

        NeoForge.EVENT_BUS.addListener(this::onClientStartedEvent);
        NeoForge.EVENT_BUS.addListener(this::onClientStoppingEvent);
        NeoForge.EVENT_BUS.addListener(this::onClientTickPost);
        NeoForge.EVENT_BUS.addListener(this::onLoggingOut);
        NeoForge.EVENT_BUS.addListener(this::onLoggingIn);
        NeoForge.EVENT_BUS.addListener(this::onEntityJoinLevel);
        NeoForge.EVENT_BUS.addListener(this::onEntityLeaveLevel);
        NeoForge.EVENT_BUS.addListener(this::onRegisterClientCommands);
        modEventBus.addListener(this::onRegisterKeyMappings);
        modEventBus.addListener(this::onRegisterRenderPipelines);
    }

    @SubscribeEvent
    public void onClientStartedEvent(ClientStartedEvent event) {
        super.onClientStarted(event.getClient());
    }

    @SubscribeEvent
    public void onClientStoppingEvent(ClientStoppingEvent event) {
        super.onClientStopping(event.getClient());
    }

    @SubscribeEvent
    public void onClientTickPost(ClientTickEvent.Post event) {
        super.onClientTick(Minecraft.getInstance());
    }

    @SubscribeEvent
    public void onLoggingOut(ClientPlayerNetworkEvent.LoggingOut event) {
        ClientNetwork.INSTANCE.disconnect();
        OnlineNetworkInstance.INSTANCE.disconnect();
    }

    @SubscribeEvent
    @SuppressWarnings("deprecation")
    public void onLoggingIn(ClientPlayerNetworkEvent.LoggingIn event) {
        ClientNetwork.INSTANCE.configureOnPlay(ClientPacketDistributor::sendToServer);
        OnlineEmotes.connect();
    }

    @SubscribeEvent
    public void onEntityJoinLevel(EntityJoinLevelEvent event) {
        if (event.getLevel().isClientSide()) OnlineNetworkInstance.INSTANCE.onTrackingStart(event.getEntity());
    }

    @SubscribeEvent
    public void onEntityLeaveLevel(EntityLeaveLevelEvent event) {
        if (event.getLevel().isClientSide()) OnlineNetworkInstance.INSTANCE.onTrackingEnd(event.getEntity());
    }

    public void onRegisterKeyMappings(RegisterKeyMappingsEvent event) {
        event.register(OPEN_MENU_KEY);
        event.register(STOP_EMOTE_KEY);
    }

    public void onRegisterRenderPipelines(RegisterRenderPipelinesEvent event) {
        INeoPipelineRegistrar.INSTANCE.register(event);
    }

    @SubscribeEvent
    public void onRegisterClientCommands(RegisterClientCommandsEvent event) {
        ClientCommands.register(event.getDispatcher(), event.getBuildContext());
    }
}
