package io.github.kosmx.emotes.pre264;

import io.github.kosmx.emotes.arch.McVersionCompat;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.AbstractSelectionList;
import net.minecraft.client.gui.components.Renderable;
import net.minecraft.client.gui.narration.NarratableEntry;
import net.minecraft.client.gui.narration.NarrationElementOutput;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.inventory.InventoryScreen;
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

public interface Pre264VersionCompat extends McVersionCompat {
    @Override
    default Identifier getMenuListBackground() {
        return AbstractSelectionList.MENU_LIST_BACKGROUND;
    }

    @Override
    default Identifier getInworldMenuListBackground() {
        return AbstractSelectionList.INWORLD_MENU_LIST_BACKGROUND;
    }

    @Override
    default PalettedContainerFactory createPalettedContainerFactory() {
        return new PalettedContainerFactory(
                Strategy.createForBlockStates(new IdMapper<>()), Blocks.AIR.defaultBlockState(), null,
                Strategy.createForBiomes(new IdMapper<>()), Holder.direct(null), null
        );
    }

    @Override
    default WeighedSoundEvents createEmoteSoundEvents(Sound sound) {
        return new Pre264EmoteSoundEvents(sound);
    }

    @Override
    default void releaseSkinTexture(Identifier texturePath) {
        Minecraft.getInstance().getTextureManager().release(texturePath);
    }

    @Override
    default boolean hasClickEvent(Component component) {
        return component.visit((style, _) -> Optional.ofNullable(style.getClickEvent()), Style.EMPTY).isPresent();
    }

    @Override
    default int getMouseX(GuiGraphicsExtractor graphics, int mouseX) {
        return mouseX;
    }

    @Override
    default int getMouseY(GuiGraphicsExtractor graphics, int mouseY) {
        return mouseY;
    }

    @Override
    default Screen.@Nullable NarratableSearchResult findNarratableWidget(List<? extends NarratableEntry> entries, NarrationElementOutput output) {
        return Screen.findNarratableWidget(entries, null);
    }

    @Override
    default void extractRenderable(Renderable renderable, GuiGraphicsExtractor graphics, int mouseX, int mouseY, float partialTick) {
        renderable.extractRenderState(graphics, mouseX, mouseY, partialTick);
    }

    @Override
    default void extractRenderableWithoutMouse(Renderable renderable, GuiGraphicsExtractor graphics, float partialTick) {
        renderable.extractRenderState(graphics, 0, 0, partialTick);
    }

    @Override
    default void extractBackgroundScreen(GuiGraphicsExtractor graphics, Screen backgroundScreen, int mouseX, int mouseY, float partialTick) {
        backgroundScreen.extractBackground(graphics, mouseX, mouseY, partialTick);
        graphics.nextStratum();
        backgroundScreen.extractRenderState(graphics, -1, -1, partialTick);
        graphics.nextStratum();
    }

    @Override
    default void extractPanorama(Screen screen, GuiGraphicsExtractor graphics, float partialTick) {
        screen.extractPanorama(graphics, partialTick);
    }

    @Override
    default void extractEntityInInventory(GuiGraphicsExtractor graphics, int x0, int y0, int x1, int y1, float scale, float yOffset, float mouseX, float mouseY, LivingEntity entity, boolean followMouse) {
        float lookX = followMouse ? mouseX : (x0 + x1) / 2.0F;
        float lookY = followMouse ? mouseY : (y0 + y1) / 2.0F;
        InventoryScreen.extractEntityInInventoryFollowsMouse(graphics, x0, y0, x1, y1, (int) scale, yOffset, lookX, lookY, entity);
    }

    @Override
    default Component getLoadingMessage() {
        return Component.translatable("gui.friends.button.loading");
    }
}
