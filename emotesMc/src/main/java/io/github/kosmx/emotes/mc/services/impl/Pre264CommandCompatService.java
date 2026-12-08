package io.github.kosmx.emotes.mc.services.impl;

import com.mojang.brigadier.arguments.ArgumentType;
import com.mojang.brigadier.arguments.BoolArgumentType;
import com.mojang.brigadier.arguments.StringArgumentType;
import com.mojang.brigadier.suggestion.SuggestionProvider;
import com.zigythebird.playeranimcore.animation.Animation;
import io.github.kosmx.emotes.mc.EmoteArgumentProvider;
import io.github.kosmx.emotes.mc.services.ICommandCompatService;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.arguments.EntityArgument;
import org.jetbrains.annotations.Nullable;
import org.redlance.common.services.ServiceUtils;

import java.util.Map;
import java.util.UUID;
import java.util.function.Function;
import java.util.function.Supplier;

public final class Pre264CommandCompatService implements ICommandCompatService {
    @Override
    public ArgumentType<String> stringArgument() {
        return StringArgumentType.string();
    }

    @Override
    public ArgumentType<Boolean> boolArgument() {
        return BoolArgumentType.bool();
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
        return (context, builder) -> EmoteArgumentProvider.suggest(emotes.apply(context.getSource()), builder);
    }

    @Override
    public SuggestionProvider<CommandSourceStack> clientEmoteSuggestions(Supplier<Map<UUID, Animation>> emotes) {
        return (context, builder) -> EmoteArgumentProvider.suggest(emotes.get(), builder);
    }

    @Override
    public boolean isServiceActive() {
        return !ICommandCompatService.is264Plus();
    }

    @Override
    public int getPriority() {
        return ServiceUtils.LOWEST_PRIORITY;
    }
}
