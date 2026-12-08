package io.github.kosmx.emotes.mc;

import com.mojang.brigadier.CommandDispatcher;
import com.mojang.brigadier.arguments.BoolArgumentType;
import com.mojang.brigadier.builder.LiteralArgumentBuilder;
import com.mojang.brigadier.context.CommandContext;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import com.mojang.brigadier.exceptions.SimpleCommandExceptionType;
import com.zigythebird.playeranimcore.animation.Animation;
import io.github.kosmx.emotes.api.events.server.ServerEmoteAPI;
import io.github.kosmx.emotes.mc.services.ICommandCompatService;
import io.github.kosmx.emotes.mc.services.IPermissionService;
import io.github.kosmx.emotes.server.network.AbstractServerEmotePlay;
import io.github.kosmx.emotes.server.serializer.UniversalEmoteSerializer;
import net.minecraft.commands.CommandBuildContext;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.commands.arguments.EntityArgument;
import net.minecraft.network.chat.Component;
import net.minecraft.server.permissions.PermissionLevel;
import net.minecraft.world.entity.Avatar;
import org.jetbrains.annotations.Nullable;

import java.util.*;

import static net.minecraft.commands.Commands.*;

/**
 * Server commands for Emotecraft (Fabric/Neoforge/Paper)
 * <p>
 * /emotes [play/stop]
 * - play [what ID/name] (Player) (forced:false)
 * - stop Player
 * status?
 */
public final class ServerCommands {
    @SuppressWarnings("unused")
    public static <T> void register(CommandDispatcher<T> dispatcher, CommandBuildContext registryAccess, Commands.CommandSelection environment) {
        register(dispatcher, environment == CommandSelection.DEDICATED);
    }

    @SuppressWarnings("unchecked")
    public static <T> void register(CommandDispatcher<T> dispatcher, boolean isDedicated) {
        ICommandCompatService commands = ICommandCompatService.INSTANCE;
        LiteralArgumentBuilder<CommandSourceStack> root = literal("emotes")
                .then(literal("play")
                        .then(argument("emote", commands.stringArgument())
                                .suggests(commands.serverEmoteSuggestions(ServerCommands::getEmotes))
                                .executes(context -> {
                                    UUID player = context.getSource().getPlayerOrException().getUUID();

                                    boolean admin = IPermissionService.INSTANCE.check(context.getSource(), PermissionKeys.STOP_FORCED, PermissionLevel.GAMEMASTERS);
                                    if (!admin && ServerEmoteAPI.isForcedEmote(player)) {
                                        throw new SimpleCommandExceptionType(Component.literal("Can't stop forced emote without admin rights")).create();
                                    }

                                    Animation emote = EmoteArgumentProvider.getEmote(getEmotes(context.getSource()), context, "emote");
                                    ServerEmoteAPI.playEmote(player, emote, false);
                                    return 0;
                                })
                                .then(argument("avatar", commands.entitiesArgument())
                                        .requires(IPermissionService.INSTANCE.require(PermissionKeys.PLAY_PLAYER, PermissionLevel.MODERATORS))
                                        .executes(context -> {
                                            ServerEmoteAPI.playEmote(
                                                    ServerCommands.getAvatar(context, "avatar").getUUID(),
                                                    EmoteArgumentProvider.getEmote(getEmotes(context.getSource()), context, "emote"),
                                                    false
                                            );
                                            return 0;
                                        })
                                        .then(argument("forced", commands.boolArgument())
                                                .executes(context -> {
                                                    ServerEmoteAPI.playEmote(
                                                            ServerCommands.getAvatar(context, "avatar").getUUID(),
                                                            EmoteArgumentProvider.getEmote(getEmotes(context.getSource()), context, "emote"),
                                                            BoolArgumentType.getBool(context, "forced"));
                                                    return 0;
                                                })
                                        )
                                )
                        )
                )
                .then(literal("stop")
                        .executes(context -> {
                            boolean admin = IPermissionService.INSTANCE.check(context.getSource(), PermissionKeys.STOP_FORCED, PermissionLevel.GAMEMASTERS);
                            var player = context.getSource().getPlayerOrException().getUUID();
                            if (admin || !ServerEmoteAPI.isForcedEmote(player)) {
                                ServerEmoteAPI.playEmote(player, null, false);
                                return 0;
                            }
                            throw new SimpleCommandExceptionType(Component.literal("Can't stop forced emote without admin rights")).create();
                        })
                        .then(argument("avatar", commands.entityArgument())
                                .requires(IPermissionService.INSTANCE.require(PermissionKeys.STOP_PLAYER, PermissionLevel.MODERATORS))
                                .executes(context -> {
                                    ServerEmoteAPI.playEmote(
                                            ServerCommands.getAvatar(context, "avatar").getUUID(),
                                            null,
                                            false
                                    );
                                    return 0;
                                })
                        )
                );

        if (isDedicated) {
            root.then(literal("reload")
                    .requires(IPermissionService.INSTANCE.require(PermissionKeys.RELOAD, PermissionLevel.ADMINS))
                    .executes(_ -> {
                        Set<UUID> removedIds = UniversalEmoteSerializer.loadEmotes(); // Reload server-side emotes
                        if (removedIds.isEmpty()) return 0;
                        AbstractServerEmotePlay.getInstance().updateClientEmotes(removedIds);
                        return 0;
                    })
            );
        }

        dispatcher.register((LiteralArgumentBuilder<T>) root);
    }

    private static Map<UUID, Animation> getEmotes(@Nullable CommandSourceStack source) {
        if (source != null && IPermissionService.INSTANCE.check(source, PermissionKeys.SHOW_HIDDEN, PermissionLevel.MODERATORS)) {
            return UniversalEmoteSerializer.getLoadedEmotes();
        }
        return UniversalEmoteSerializer.SERVER_EMOTES;
    }

    public static Avatar getAvatar(CommandContext<CommandSourceStack> context, String name) throws CommandSyntaxException {
        if (EntityArgument.getEntity(context, name) instanceof Avatar avatar) {
            return avatar;
        } else {
            throw new SimpleCommandExceptionType(Component.literal("The specified entity must be an avatar!")).create();
        }
    }
}
