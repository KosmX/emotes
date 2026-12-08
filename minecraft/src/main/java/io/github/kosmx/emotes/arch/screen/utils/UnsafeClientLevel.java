package io.github.kosmx.emotes.arch.screen.utils;

import io.github.kosmx.emotes.arch.McVersionCompat;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.util.AbortableIterationConsumer;
import net.minecraft.world.Difficulty;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.level.chunk.PalettedContainerFactory;
import net.minecraft.world.level.entity.EntityTypeTest;
import net.minecraft.world.level.entity.LevelEntityGetter;
import net.minecraft.world.phys.AABB;
import org.jetbrains.annotations.NotNull;
import org.jetbrains.annotations.Nullable;

import java.util.Collections;
import java.util.UUID;
import java.util.function.Consumer;

public final class UnsafeClientLevel {
    public static final ClientLevel INSTANCE = McVersionCompat.INSTANCE.getUnsafeClientLevel();

    public static final ClientLevel.ClientLevelData CLIENT_LEVEL_DATA =
            new ClientLevel.ClientLevelData(Difficulty.PEACEFUL, false, true);

    public static final PalettedContainerFactory PALETTED_CONTAINER_FACTORY =
            McVersionCompat.INSTANCE.createPalettedContainerFactory();

    public static final LevelEntityGetter<Entity> EMPTY_ENTITIES = new LevelEntityGetter<>() {
        @Override
        public @Nullable Entity get(int id) {
            return null;
        }

        @Override
        public @Nullable Entity get(UUID uuid) {
            return null;
        }

        @Override
        public @NotNull Iterable<Entity> getAll() {
            return Collections.emptyList();
        }

        @Override
        public <U extends Entity> void get(EntityTypeTest<Entity, U> test, AbortableIterationConsumer<U> consumer) {
        }

        @Override
        public void get(AABB boundingBox, Consumer<Entity> consumer) {
        }

        @Override
        public <U extends Entity> void get(EntityTypeTest<Entity, U> test, AABB bounds, AbortableIterationConsumer<U> consumer) {
        }
    };

    private UnsafeClientLevel() {
    }
}
