package io.github.kosmx.emotes.bukkit.services;

import com.mojang.brigadier.arguments.ArgumentType;
import com.mojang.brigadier.suggestion.SuggestionProvider;
import com.zigythebird.playeranimcore.animation.Animation;
import io.github.kosmx.emotes.mc.EmoteArgumentProvider;
import io.github.kosmx.emotes.mc.services.ICommandCompatService;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.arguments.BooleanArgument;
import net.minecraft.commands.arguments.EntityArgument;
import net.minecraft.commands.arguments.StringArgument;
import net.minecraft.commands.suggestions.ServerOnlyCustomSuggestion;
import net.minecraft.server.level.ServerPlayer;
import org.jetbrains.annotations.Nullable;

import java.util.Map;
import java.util.UUID;
import java.util.function.Function;
import java.util.function.Supplier;

public final class PaperCommandCompatService implements ICommandCompatService {
    @Override
    public ArgumentType<String> stringArgument() {
        return StringArgument.string();
    }

    @Override
    public ArgumentType<Boolean> boolArgument() {
        return BooleanArgument.bool();
    }

    @Override
    public ArgumentType<?> entityArgument() {
        return EntityArgument.entity();
    }

    @Override
    public ArgumentType<?> entitiesArgument() {
        return EntityArgument.entities();
    }

    @Override
    public SuggestionProvider<CommandSourceStack> serverEmoteSuggestions(Function<@Nullable CommandSourceStack, Map<UUID, Animation>> emotes) {
        return ((ServerOnlyCustomSuggestion) (server, context, builder) -> {
            CommandSourceStack source = context.getSource().entity() instanceof ServerPlayer player
                    ? player.createCommandSourceStack()
                    : null;
            return EmoteArgumentProvider.suggest(emotes.apply(source), builder);
        }).toBrigadier();
    }

    @Override
    public SuggestionProvider<CommandSourceStack> clientEmoteSuggestions(Supplier<Map<UUID, Animation>> emotes) {
        throw new UnsupportedOperationException("Client commands are not supported on Paper");
    }

    @Override
    public boolean isServiceActive() {
        return ICommandCompatService.is264Plus();
    }
}
