package io.github.kosmx.emotes.mc.services;

import com.mojang.brigadier.arguments.ArgumentType;
import com.mojang.brigadier.suggestion.SuggestionProvider;
import com.zigythebird.playeranimcore.animation.Animation;
import io.github.kosmx.emotes.mc.services.impl.Pre264CommandCompatService;
import net.minecraft.commands.CommandSourceStack;
import org.jetbrains.annotations.Nullable;
import org.redlance.common.services.AdvancedService;
import org.redlance.common.services.ServiceUtils;

import java.util.Map;
import java.util.UUID;
import java.util.function.Function;
import java.util.function.Supplier;

public interface ICommandCompatService extends AdvancedService {
    ICommandCompatService INSTANCE = ServiceUtils.loadService(ICommandCompatService.class, Pre264CommandCompatService::new);

    static boolean is264Plus() {
        return ICommandCompatService.class.getClassLoader().getResource("net/minecraft/commands/CommandBox.class") != null;
    }

    ArgumentType<String> stringArgument();

    ArgumentType<Boolean> boolArgument();

    ArgumentType<?> entityArgument();

    ArgumentType<?> entitiesArgument();

    SuggestionProvider<CommandSourceStack> serverEmoteSuggestions(Function<@Nullable CommandSourceStack, Map<UUID, Animation>> emotes);

    SuggestionProvider<CommandSourceStack> clientEmoteSuggestions(Supplier<Map<UUID, Animation>> emotes);
}
