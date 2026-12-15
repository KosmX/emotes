package io.github.kosmx.emotes.v26_4;

import com.mojang.blaze3d.pipeline.RenderTarget;
import com.mojang.blaze3d.systems.RenderSystem;
import com.mojang.renderpearl.api.commands.RenderPass;
import com.mojang.renderpearl.api.textures.FilterMode;
import io.github.kosmx.emotes.arch.McVersionCompat;
import io.github.kosmx.emotes.arch.gui.blur.ModalBlur;
import io.github.kosmx.emotes.mc263Plus.Mc263PlusVersionCompat;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.GuiPipeline;
import net.minecraft.client.gui.components.Renderable;
import net.minecraft.client.gui.narration.NarratableEntry;
import net.minecraft.client.gui.narration.NarrationElementOutput;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.social.EntityPortraitWidget;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.client.renderer.MappableRingBuffer;
import net.minecraft.client.renderer.RenderPassLayouts;
import net.minecraft.client.renderer.texture.TextureResources;
import net.minecraft.client.resources.sounds.Sound;
import net.minecraft.client.sounds.WeighedSoundEvents;
import net.minecraft.core.Holder;
import net.minecraft.core.IdMapper;
import net.minecraft.network.chat.Component;
import net.minecraft.network.chat.Style;
import net.minecraft.resources.Identifier;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.chunk.PalettedContainerFactory;
import net.minecraft.world.level.chunk.Strategy;
import org.jetbrains.annotations.Nullable;

import java.util.List;
import java.util.Optional;

public final class Mc26_4VersionCompat implements Mc263PlusVersionCompat {
    @Override
    public Identifier getMenuListBackground() {
        return Screen.MENU_LIST_BACKGROUND;
    }

    @Override
    public Identifier getInworldMenuListBackground() {
        return Screen.INWORLD_MENU_LIST_BACKGROUND;
    }

    @Override
    public ClientLevel getUnsafeClientLevel() {
        return UnsafeClientLevel264.INSTANCE;
    }

    @Override
    public PalettedContainerFactory createPalettedContainerFactory() {
        return new PalettedContainerFactory(
                Strategy.createForBlockStates(new IdMapper<>()), Blocks.AIR.defaultBlockState(), null,
                Holder.direct(null), Strategy.createForNoiseBiomes(new IdMapper<>()), null,
                Strategy.createForBiomes(new IdMapper<>()), null
        );
    }

    @Override
    public WeighedSoundEvents createEmoteSoundEvents(Sound sound) {
        return new EmoteSoundEvents264(sound);
    }

    @Override
    public void releaseSkinTexture(Identifier texturePath) {
        Minecraft mc = Minecraft.getInstance();
        mc.getTextureManager().release(texturePath);
        TextureResources resources = mc.getSkinManager().skinTextureDownloader.textures.remove(texturePath);
        if (resources != null) {
            resources.close();
        }
    }

    @Override
    public Component getLoadingMessage() {
        return Component.translatable("gui.loading");
    }

    @Override
    public boolean hasClickEvent(Component component) {
        return component.visitUnbounded((style, _) -> Optional.ofNullable(style.getClickEvent()), Style.EMPTY).isPresent();
    }

    @Override
    public int getMouseX(GuiGraphicsExtractor graphics, int mouseX) {
        return graphics.mouseX();
    }

    @Override
    public int getMouseY(GuiGraphicsExtractor graphics, int mouseY) {
        return graphics.mouseY();
    }

    @Override
    public Screen.@Nullable NarratableSearchResult findNarratableWidget(List<? extends NarratableEntry> entries, NarrationElementOutput output) {
        return Screen.findNarratableWidget(entries, null, output.narrationTrigger());
    }

    @Override
    public void extractRenderable(Renderable renderable, GuiGraphicsExtractor graphics, int mouseX, int mouseY, float partialTick) {
        renderable.extractRenderState(graphics);
    }

    @Override
    public void extractRenderableWithoutMouse(Renderable renderable, GuiGraphicsExtractor graphics, float partialTick) {
        graphics.extractWithoutMouse(() -> renderable.extractRenderState(graphics));
    }

    @Override
    public void extractBackgroundScreen(GuiGraphicsExtractor graphics, Screen backgroundScreen, int mouseX, int mouseY, float partialTick) {
        Screen.extractBackgroundScreen(graphics, backgroundScreen);
        graphics.nextStratum();
    }

    @Override
    public void extractPanorama(Screen screen, GuiGraphicsExtractor graphics, float partialTick) {
        screen.extractPanorama(graphics);
    }

    @Override
    public void extractEntityInInventory(GuiGraphicsExtractor graphics, int x0, int y0, int x1, int y1, float scale, float yOffset, float mouseX, float mouseY, LivingEntity entity, boolean followMouse) {
        if (followMouse) {
            EntityPortraitWidget.extractEntityInInventoryFollowsMouse(graphics, x0, y0, x1, y1, scale, yOffset, entity);
        } else {
            EntityPortraitWidget.extractEntityInInventoryFollowsMouse(graphics, x0, y0, x1, y1, scale, yOffset, 0.0F, EntityPortraitWidget.extractRenderState(entity));
        }
    }

    @Override
    public void blitGuiTextured(GuiGraphicsExtractor graphics, Identifier texture, int x, int y, float u, float v, int width, int height, int textureWidth, int textureHeight) {
        graphics.blit(GuiPipeline.TEXTURED, texture, x, y, u, v, width, height, textureWidth, textureHeight);
    }

    @Override
    public void blitGuiTextured(GuiGraphicsExtractor graphics, Identifier texture, int x, int y, float u, float v, int width, int height, int textureWidth, int textureHeight, int color) {
        graphics.blit(GuiPipeline.TEXTURED, texture, x, y, u, v, width, height, textureWidth, textureHeight, color);
    }

    @Override
    public void blitGuiTextured(GuiGraphicsExtractor graphics, Identifier texture, int x, int y, float u, float v, int width, int height, int regionWidth, int regionHeight, int textureWidth, int textureHeight) {
        graphics.blit(GuiPipeline.TEXTURED, texture, x, y, u, v, width, height, regionWidth, regionHeight, textureWidth, textureHeight);
    }

    @Override
    public void blitGuiTextured(GuiGraphicsExtractor graphics, Identifier texture, int x, int y, float u, float v, int width, int height, int regionWidth, int regionHeight, int textureWidth, int textureHeight, int color) {
        graphics.blit(GuiPipeline.TEXTURED, texture, x, y, u, v, width, height, regionWidth, regionHeight, textureWidth, textureHeight, color);
    }

    @Override
    public void blitGuiTexturedSprite(GuiGraphicsExtractor graphics, Identifier sprite, int x, int y, int width, int height) {
        graphics.blitSprite(GuiPipeline.TEXTURED, sprite, x, y, width, height);
    }

    @Override
    public void blitGuiTexturedSprite(GuiGraphicsExtractor graphics, Identifier sprite, int x, int y, int width, int height, int color) {
        graphics.blitSprite(GuiPipeline.TEXTURED, sprite, x, y, width, height, color);
    }

    @Override
    public void registerFabricRenderPipelines() {
    }

    @Override
    public void executeModalBlurPass(RenderTarget input, RenderTarget output, MappableRingBuffer info, MappableRingBuffer config) {
        try (RenderPass pass = RenderSystem.getDevice().createCommandEncoder().createRenderPass(ModalBlur.LABEL_SUPPLIER, RenderPassLayouts.COLOR_ONLY, output.getColorTextureView(), Optional.empty())) {
            pass.setPipeline(RenderSystem.getCompiledPipeline(ModalBlur264.PIPELINE, pass.activeSubpass()));
            RenderSystem.bindDefaultUniforms(pass);
            pass.setUniform("SamplerInfo", info.currentBuffer());
            pass.setUniform("BlurConfig", config.currentBuffer());
            pass.setUniform("InSampler", input.getColorTextureView(), RenderSystem.getSamplerCache().getClampToEdge(FilterMode.LINEAR));
            pass.draw(3, 1, 0, 0);
        }
    }

    @Override
    public boolean isServiceActive() {
        return McVersionCompat.is264Plus();
    }
}
