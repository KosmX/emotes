package io.github.kosmx.emotes.arch.screen.utils;

import com.google.gson.internal.UnsafeAllocator;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.client.multiplayer.ClientPacketListener;
import net.minecraft.client.renderer.extract.LevelExtractor;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Holder;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.LightLayer;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.chunk.ChunkAccess;
import net.minecraft.world.level.chunk.EmptyLevelChunk;
import net.minecraft.world.level.chunk.PalettedContainerFactory;
import net.minecraft.world.level.chunk.status.ChunkStatus;
import net.minecraft.world.level.dimension.DimensionType;
import net.minecraft.world.level.entity.LevelEntityGetter;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.scores.Scoreboard;
import org.jetbrains.annotations.NotNull;

import java.util.Collections;
import java.util.List;

public final class UnsafeClientLevel262To263 extends ClientLevel {
    public static final UnsafeClientLevel262To263 INSTANCE;
    static {
        try {
            INSTANCE = UnsafeAllocator.INSTANCE.newInstance(UnsafeClientLevel262To263.class);
        } catch (Exception e) {
            throw new RuntimeException(e);
        }
    }

    @SuppressWarnings("unused")
    private UnsafeClientLevel262To263(ClientPacketListener connection, ClientLevelData levelData, ResourceKey<Level> dimension, Holder<DimensionType> dimensionType, int serverChunkRadius, int serverSimulationDistance, LevelExtractor levelExtractor, boolean isDebug, long biomeZoomSeed, int seaLevel) {
        super(connection, levelData, dimension, dimensionType, serverChunkRadius, serverSimulationDistance, levelExtractor, isDebug, biomeZoomSeed, seaLevel);
    }

    @Override public int getBrightness(LightLayer lightType, BlockPos blockPos) { return 0; }
    @Override public @NotNull Scoreboard getScoreboard() { return new Scoreboard(); }
    @Override public boolean isOutsideBuildHeight(int y) { return true; }
    @Override public int getMinY() { return 1; }
    @Override public int getHeight() { return 1; }
    @Override public boolean isRaining() { return false; }
    @Override protected @NotNull LevelEntityGetter<Entity> getEntities() { return UnsafeClientLevel.EMPTY_ENTITIES; }
    @Override public ChunkAccess getChunk(int x, int z, ChunkStatus chunkStatus, boolean requireChunk) { return new EmptyLevelChunk(this, new ChunkPos(x, z), Holder.direct(null)); }
    @Override public @NotNull BlockState getBlockState(BlockPos pos) { return Blocks.VOID_AIR.defaultBlockState(); }
    @Override public long getGameTime() { return 0L; }
    @Override public long getOverworldClockTime() { return 0L; }
    @Override public @NotNull ClientLevelData getLevelData() { return UnsafeClientLevel.CLIENT_LEVEL_DATA; }
    @Override public @NotNull List<Entity> getPushableEntities(Entity entity, AABB boundingBox) { return Collections.emptyList(); }
    @Override public @NotNull PalettedContainerFactory palettedContainerFactory() { return UnsafeClientLevel.PALETTED_CONTAINER_FACTORY; }
    @Override public boolean isClientSide() { return true; }
}
