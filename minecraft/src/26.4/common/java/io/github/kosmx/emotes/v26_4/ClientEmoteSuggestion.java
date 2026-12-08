package io.github.kosmx.emotes.v26_4;

import com.mojang.brigadier.context.CommandContext;
import com.mojang.brigadier.suggestion.Suggestions;
import com.mojang.brigadier.suggestion.SuggestionsBuilder;
import com.zigythebird.playeranimcore.animation.Animation;
import io.github.kosmx.emotes.mc.EmoteArgumentProvider;
import net.minecraft.commands.suggestions.SerializableCustomSuggestion;
import net.minecraft.commands.suggestions.SuggestionContext;
import org.jspecify.annotations.NullMarked;

import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.function.Supplier;

@NullMarked
final class ClientEmoteSuggestion implements SerializableCustomSuggestion {
    private final Supplier<Map<UUID, Animation>> emotes;
    private final Type<ClientEmoteSuggestion> type = SerializableCustomSuggestion.singletonType(this);

    ClientEmoteSuggestion(Supplier<Map<UUID, Animation>> emotes) {
        this.emotes = emotes;
    }

    @Override
    public CompletableFuture<Suggestions> generate(CommandContext<? extends SuggestionContext> context, SuggestionsBuilder builder) {
        return EmoteArgumentProvider.suggest(this.emotes.get(), builder);
    }

    @Override
    public Type<ClientEmoteSuggestion> type() {
        return this.type;
    }
}
