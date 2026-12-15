package io.github.kosmx.emotes.arch.gui.widgets.search;

import com.blamejared.searchables.api.SearchableComponent;
import com.blamejared.searchables.api.SearchableType;
import com.blamejared.searchables.api.autcomplete.AutoCompletingEditBox;
import com.blamejared.searchables.api.context.ContextVisitor;
import com.blamejared.searchables.lang.StringSearcher;
import io.github.kosmx.emotes.arch.McVersionCompat;
import io.github.kosmx.emotes.arch.gui.widgets.EmoteListWidget;
import io.github.kosmx.emotes.main.EmoteHolder;
import io.github.kosmx.emotes.server.serializer.EmoteSerializer;
import net.minecraft.client.gui.Font;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.components.EditBox;
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.network.chat.Component;

import java.util.List;
import java.util.Optional;
import java.util.function.Consumer;
import java.util.function.Predicate;
import java.util.function.Supplier;

public class SearchablesSearch implements ISearchEngine {
    public static final SearchableType<EmoteListWidget.ListEntry> SEARCHABLE = new SearchableType.Builder<EmoteListWidget.ListEntry>()
            .defaultComponent(SearchableComponent.create("default",
                    holder -> Optional.ofNullable(holder.name)
                            .map(Component::getString)
                            .filter(str -> !str.isEmpty()),
                    EmoteListWidget.ListEntry::matches
            ))
            .component(SearchableComponent.create("name",
                    holder -> Optional.ofNullable(holder.name)
                            .map(Component::getString)
                            .filter(str -> !str.isEmpty())
            ))
            .component(SearchableComponent.create("description",
                    holder -> Optional.ofNullable(holder.description)
                            .map(Component::getString)
                            .filter(str -> !str.isEmpty())
            ))
            .component(SearchableComponent.create("author",
                    entry -> entry instanceof EmoteListWidget.EmoteLikeEntry holder ? Optional.ofNullable(holder.author)
                            .map(Component::getString)
                            .filter(str -> !str.isEmpty()) : Optional.empty()
            ))
            .component(SearchableComponent.create(EmoteSerializer.FILENAME_KEY,
                    entry -> entry instanceof EmoteHolder.EmoteHolderEntry holder ? Optional.ofNullable(holder.holder.fileName)
                            .map(Component::getString)
                            .filter(str -> !str.isEmpty()) : Optional.empty()
            ))
            .build();

    protected AutoCompletingEditBox<EmoteListWidget.ListEntry> search;

    @Override
    public EditBox createEditBox(Font font, Component message, Supplier<List<EmoteListWidget.ListEntry>> entries) {
        return this.search = new FixedAutoCompletingEditBox<>(font, 0, 0, Button.BIG_WIDTH, Button.DEFAULT_HEIGHT, message,
                SEARCHABLE, entries
        );
    }

    @Override
    public boolean mouseScrolled(double mouseX, double mouseY, double scrollX, double scrollY) {
        if (this.search == null) {
            return false;
        }
        return this.search.autoComplete().mouseScrolled(mouseX, mouseY, scrollX, scrollY);
    }

    // 26.1-26.3
    public void extractRenderState(GuiGraphicsExtractor graphics, int mouseX, int mouseY, float a) {
        if (this.search != null) {
            McVersionCompat.INSTANCE.extractRenderable(this.search.autoComplete(), graphics, mouseX, mouseY, a);
        }
    }

    // 26.4+
    public void extractRenderState(GuiGraphicsExtractor graphics) {
        if (this.search != null) {
            McVersionCompat.INSTANCE.extractRenderable(this.search.autoComplete(), graphics, 0, 0, 0.0F);
        }
    }

    @Override
    public void filter(EmoteListWidget.ListEntry mainFolder, String search, Consumer<EmoteListWidget.ListEntry> results) {
        Predicate<EmoteListWidget.ListEntry> context = StringSearcher.search(search, new ContextVisitor<EmoteListWidget.ListEntry>())
                .map(tSearchContext -> tSearchContext.createPredicate(SEARCHABLE))
                .orElse(_ -> true);
        mainFolder.searchFor(search, context, results);
    }

    public static class FixedAutoCompletingEditBox<T> extends AutoCompletingEditBox<T> {
        public FixedAutoCompletingEditBox(Font font, int x, int y, int width, int height, Component message, SearchableType<T> type, Supplier<List<T>> entries) {
            super(font, x, y, width, height, message, type, entries);
        }

        @Override
        public boolean mouseClicked(MouseButtonEvent event, boolean doubleClick) {
            if (!isHovered() && !isFocused()) return false;
            return super.mouseClicked(event, doubleClick);
        }

        @Override
        public void setX(int x) {
            autoComplete().setX(x);
            super.setX(x);
        }

        @Override
        public void setY(int y) {
            super.setY(y);
            autoComplete().setY(getY() + 2 + getHeight());
        }

        @Override
        public void setWidth(int width) {
            autoComplete().setWidth(width);
            super.setWidth(width);
        }

        @Override
        public void setHeight(int height) {
            autoComplete().setHeight(height);
            super.setHeight(height);
            autoComplete().setY(getY() + 2 + getHeight());
        }

        @Override
        public void setSize(int width, int height) {
            autoComplete().setSize(width, height);
            super.setSize(width, height);
            autoComplete().setY(getY() + 2 + getHeight());
        }
    }
}
