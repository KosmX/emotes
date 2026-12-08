package io.github.kosmx.emotes.bukkit.services;

import io.github.kosmx.emotes.mc.services.IPermissionService;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.resources.Identifier;
import net.minecraft.server.permissions.PermissionLevel;
import org.jetbrains.annotations.NotNull;

import java.util.Objects;
import java.util.Optional;
import java.util.function.Predicate;

public class BukkitPermissionService implements IPermissionService {
    @Override
    public Predicate<CommandSourceStack> require(@NotNull Identifier permission, PermissionLevel defaultValue) {
        Objects.requireNonNull(permission, "permission");
        return source -> check(source, permission, defaultValue);
    }

    @Override
    public Optional<Boolean> getPermissionValue(@NotNull CommandSourceStack source, @NotNull Identifier permission) {
        if (!source.isPlayer()) return Optional.empty();
        return Optional.of(source.getBukkitSender().hasPermission(permission.getPath()));
    }

    @Override
    public boolean isServiceActive() {
        return true;
    }
}
