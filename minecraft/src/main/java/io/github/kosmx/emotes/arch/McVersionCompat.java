package io.github.kosmx.emotes.arch;

import com.mojang.authlib.exceptions.AuthenticationException;
import com.mojang.blaze3d.pipeline.RenderTarget;
import com.mojang.serialization.Codec;
import io.github.kosmx.emotes.mc.services.ICommandCompatService;
import net.minecraft.client.Minecraft;
import net.minecraft.client.OptionInstance;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.Renderable;
import net.minecraft.client.gui.components.toasts.ToastManager;
import net.minecraft.client.gui.narration.NarratableEntry;
import net.minecraft.client.gui.narration.NarrationElementOutput;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.client.renderer.GameRenderer;
import net.minecraft.client.renderer.MappableRingBuffer;
import net.minecraft.client.resources.sounds.Sound;
import net.minecraft.client.sounds.WeighedSoundEvents;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.Identifier;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.level.chunk.PalettedContainerFactory;
import org.jetbrains.annotations.Nullable;
import org.redlance.common.services.AdvancedService;
import org.redlance.common.services.ServiceUtils;

import java.net.URI;
import java.nio.file.Path;
import java.util.List;
import java.util.OptionalInt;
import java.util.UUID;
import java.util.function.Consumer;
import java.util.function.Supplier;

public interface McVersionCompat extends AdvancedService {
    McVersionCompat INSTANCE = ServiceUtils.loadService(McVersionCompat.class);

    private static boolean hasClass(String resource) {
        return McVersionCompat.class.getClassLoader().getResource(resource) != null;
    }

    static boolean is262Plus() {
        return hasClass("net/minecraft/server/MinecraftServer$MultiplayerScope.class");
    }

    static boolean is263Plus() {
        return hasClass("net/minecraft/core/PositionAndRotation.class");
    }

    static boolean is264Plus() {
        return ICommandCompatService.is264Plus();
    }

    void openPath(Path path);
    void openUri(URI uri);
    float smoothstep(float x);
    OptionalInt getNumericKeyValue(KeyEvent keyEvent);
    int getKeyB();
    int getMouseButtonLeft();
    int getMouseButtonRight();
    Identifier getModalBackgroundSprite();
    Identifier getMenuListBackground();
    Identifier getInworldMenuListBackground();
    ClientLevel getUnsafeClientLevel();
    PalettedContainerFactory createPalettedContainerFactory();
    WeighedSoundEvents createEmoteSoundEvents(Sound sound);
    void releaseSkinTexture(Identifier texturePath);

    Component getLoadingMessage();

    void setScreen(Minecraft mc, @Nullable Screen screen);
    @Nullable Screen getScreen(Minecraft mc);
    ToastManager getToastManager(Minecraft mc);

    boolean hasClickEvent(Component component);
    int getMouseX(GuiGraphicsExtractor graphics, int mouseX);
    int getMouseY(GuiGraphicsExtractor graphics, int mouseY);
    Screen.@Nullable NarratableSearchResult findNarratableWidget(List<? extends NarratableEntry> entries, NarrationElementOutput output);
    void extractRenderable(Renderable renderable, GuiGraphicsExtractor graphics, int mouseX, int mouseY, float partialTick);
    void extractRenderableWithoutMouse(Renderable renderable, GuiGraphicsExtractor graphics, float partialTick);
    void extractBackgroundScreen(GuiGraphicsExtractor graphics, Screen backgroundScreen, int mouseX, int mouseY, float partialTick);
    void extractPanorama(Screen screen, GuiGraphicsExtractor graphics, float partialTick);
    void extractDeferredSubtitles(Minecraft mc);
    void extractEntityInInventory(GuiGraphicsExtractor graphics, int x0, int y0, int x1, int y1, float scale, float yOffset, float mouseX, float mouseY, LivingEntity entity, boolean followMouse);

    OptionInstance<Boolean> createBooleanOption(
            String caption,
            OptionInstance.TooltipSupplier<Boolean> tooltip,
            boolean initialValue,
            Consumer<Boolean> onValueUpdate
    );

    <T> OptionInstance<T> createOption(
            String caption,
            OptionInstance.TooltipSupplier<T> tooltip,
            OptionInstance.CaptionBasedToString<T> toString,
            OptionInstance.ValueSet<T> values,
            Codec<T> codec,
            T initialValue,
            Consumer<T> onValueUpdate
    );

    void joinServer(Minecraft mc, UUID profileId, String accessToken, String serverId) throws AuthenticationException;

    void blitGuiTextured(GuiGraphicsExtractor graphics, Identifier texture, int x, int y, float u, float v, int width, int height, int textureWidth, int textureHeight);
    void blitGuiTextured(GuiGraphicsExtractor graphics, Identifier texture, int x, int y, float u, float v, int width, int height, int textureWidth, int textureHeight, int color);
    void blitGuiTextured(GuiGraphicsExtractor graphics, Identifier texture, int x, int y, float u, float v, int width, int height, int regionWidth, int regionHeight, int textureWidth, int textureHeight);
    void blitGuiTextured(GuiGraphicsExtractor graphics, Identifier texture, int x, int y, float u, float v, int width, int height, int regionWidth, int regionHeight, int textureWidth, int textureHeight, int color);
    void blitGuiTexturedSprite(GuiGraphicsExtractor graphics, Identifier sprite, int x, int y, int width, int height);
    void blitGuiTexturedSprite(GuiGraphicsExtractor graphics, Identifier sprite, int x, int y, int width, int height, int color);

    void registerFabricRenderPipelines();
    int getMenuBackgroundBlurriness(GameRenderer gameRenderer);
    RenderTarget getMainRenderTarget(GameRenderer gameRenderer);
    RenderTarget createModalBlurTarget(String label, int width, int height);
    MappableRingBuffer createUniformRingBuffer(Supplier<String> label, int size);
    void writeBlurSamplerInfo(MappableRingBuffer info, int width, int height);
    void writeBlurConfig(MappableRingBuffer config, float dirX, float dirY, float radius);
    void executeModalBlurPass(RenderTarget input, RenderTarget output, MappableRingBuffer info, MappableRingBuffer config);
}
