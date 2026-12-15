package io.github.kosmx.emotes.arch.gui.screen;

import com.mojang.serialization.Codec;
import io.github.kosmx.emotes.PlatformTools;
import io.github.kosmx.emotes.arch.McVersionCompat;
import io.github.kosmx.emotes.arch.library.modals.AcceptPrivacyScreen;
import io.github.kosmx.emotes.arch.library.LibraryNotifications;
import io.github.kosmx.emotes.arch.library.LibraryStatus;
import io.github.kosmx.emotes.arch.screen.EmoteMenu;
import io.github.kosmx.emotes.arch.screen.ExportMenu;
import io.github.kosmx.emotes.common.CommonData;
import io.github.kosmx.emotes.common.SerializableConfig;
import io.github.kosmx.emotes.main.config.ClientConfig;
import io.github.kosmx.emotes.server.config.Serializer;
import net.minecraft.ChatFormatting;
import net.minecraft.client.Minecraft;
import net.minecraft.client.OptionInstance;
import net.minecraft.client.Options;
import net.minecraft.client.gui.components.*;
import net.minecraft.client.gui.layouts.LinearLayout;
import net.minecraft.client.gui.screens.ConfirmLinkScreen;
import net.minecraft.client.gui.screens.ConfirmScreen;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.options.OptionsSubScreen;
import net.minecraft.network.chat.CommonComponents;
import net.minecraft.network.chat.Component;
import net.minecraft.util.Mth;
import org.jspecify.annotations.NonNull;
import org.jspecify.annotations.Nullable;

import java.net.URI;
import java.util.List;
import java.util.Optional;
import java.util.function.Consumer;

/**
 * Config with {@link SerializableConfig.ConfigEntry} objects
 * Every line will be auto-generated
 * I won't ever again need to add here anything
 * just to reimplement it in different environments (Forge/Fabric/1.16/1.12 etc...)
 */
public class ConfigScreen extends OptionsSubScreen {
    private static final Component TITLE = Component.translatable("emotecraft.otherconfig");
    private static final Component SUPPORT = Component.translatable("emotecraft.support").withStyle(ChatFormatting.GRAY);
    private static final int HEADER_GAP = 5;

    private static final Component RESET_CONFIG_TITLE = Component.translatable("emotecraft.resetConfig.title");
    private static final Component RESET_CONFIG_MSG = Component.translatable("emotecraft.resetConfig.message");

    private static final Component EXPORT = Component.translatable("emotecraft.options.export");

    protected final Serializer<?> serializer;
    protected final String namespace;
    private @Nullable MultiLineTextWidget supportText;
    private int supportLinksWidth;

    public ConfigScreen(Screen parent) {
        this(parent, Serializer.INSTANCE, CommonData.MOD_ID, TITLE);
    }

    public ConfigScreen(Screen parent, Serializer<?> serializer, String namespace, Component title) {
        super(parent, Minecraft.getInstance().options, title);
        this.serializer = serializer;
        this.namespace = namespace;
    }

    @Override
    protected void addTitle() {
        if (!CommonData.MOD_ID.equals(this.namespace)) {
            super.addTitle();
            return;
        }

        LinearLayout header = this.layout.addToHeader(LinearLayout.vertical().spacing(HEADER_GAP));
        header.defaultCellSetting().alignHorizontallyCenter();
        header.addChild(new StringWidget(this.title, this.font));

        LinearLayout row = header.addChild(LinearLayout.horizontal().spacing(Button.DEFAULT_SPACING));
        row.defaultCellSetting().alignVerticallyMiddle();
        this.supportText = row.addChild(new MultiLineTextWidget(SUPPORT, this.font).setCentered(true));
        PlainTextButton kofi = row.addChild(supportLink("Ko-fi", "https://ko-fi.com/dima_dencep"));
        PlainTextButton boosty = row.addChild(supportLink("Boosty", "https://boosty.to/dima_dencep"));
        this.supportLinksWidth = kofi.getWidth() + boosty.getWidth() + 2 * Button.DEFAULT_SPACING;
    }

    private PlainTextButton supportLink(String name, String url) {
        Component label = Component.literal(name).withStyle(ChatFormatting.AQUA);
        PlainTextButton link = new PlainTextButton(0, 0, this.font.width(label), this.font.lineHeight,
                label, ConfirmLinkScreen.confirmLink(this, URI.create(url)), this.font);
        link.setTabOrderGroup(1);
        return link;
    }

    @Override
    protected void repositionElements() {
        if (this.supportText != null) {
            this.supportText.setMaxWidth(Math.max(1, this.width - 2 * Button.DEFAULT_SPACING - this.supportLinksWidth));
            this.layout.setHeaderHeight(this.font.lineHeight + this.supportText.getHeight() + 3 * HEADER_GAP);
        }
        super.repositionElements();
    }

    @Override
    protected void addOptions() {
        assert this.list != null;
        this.serializer.readConfig(false).getCategories().forEach(this::addCategory);
    }

    protected void addCategory(String category, List<SerializableConfig.ConfigEntry<?>> entries) {
        assert this.list != null;
        this.list.addHeader(Component.translatable(this.namespace + ".otherconfig.category." + category));
        entries.forEach(entry -> addConfigEntry(entry, this.list));
    }

    @Override
    protected void addFooter() {
        LinearLayout linearLayout = this.layout.addToFooter(LinearLayout.horizontal().spacing(Button.DEFAULT_SPACING));

        boolean addExport = this.serializer.readConfig(false) instanceof ClientConfig;

        linearLayout.addChild(Button.builder(EmoteMenu.RESET, _ -> McVersionCompat.INSTANCE.setScreen(this.minecraft, new ConfirmScreen(
                this::resetAll, RESET_CONFIG_TITLE, RESET_CONFIG_MSG
        ))).width(addExport ? Button.SMALL_WIDTH : Button.DEFAULT_WIDTH).build());
        linearLayout.addChild(Button.builder(CommonComponents.GUI_DONE, _ -> onClose()).build());
        if (addExport) linearLayout.addChild(Button.builder(EXPORT, _ -> McVersionCompat.INSTANCE.setScreen(this.minecraft, new ExportMenu(this)))
                .width(Button.SMALL_WIDTH)
                .build()
        );
    }

    @SuppressWarnings("unchecked")
    protected <T> void addConfigEntry(SerializableConfig.ConfigEntry<T> entry, OptionsList options) {
        if (!entry.isHidden || (this.serializer.readConfig(false) instanceof ClientConfig clientConfig && clientConfig.showHiddenConfig.get())) {
            OptionInstance.TooltipSupplier<?> tooltip;
            if (entry.hasTooltip) {
                tooltip = _ -> Tooltip.create(
                        Component.translatable(this.namespace + ".otherconfig." + entry.getName() + ".tooltip")
                );
            } else {
                tooltip = OptionInstance.noTooltip();
            }

            if (entry.get() instanceof Boolean b) {
                options.addBig(McVersionCompat.INSTANCE.createBooleanOption(this.namespace + ".otherconfig." + entry.getName(),
                        (OptionInstance.TooltipSupplier<Boolean>) tooltip, b, (aBoolean) -> entry.set((T) aBoolean)
                ));
            } else if (entry instanceof SerializableConfig.NumberConfigEntry<?> numberEntry) {
                addNumberEntry(options, tooltip, numberEntry);
            } else if (entry instanceof SerializableConfig.EnumConfigEntry<?> enumEntry) {
                addEnumEntry(options, tooltip, enumEntry);
            } else {
                CommonData.LOGGER.warn("Unknown config entry: {}", entry);
            }
        }
    }

    @SuppressWarnings("unchecked")
    private <T extends Number & Comparable<T>> void addNumberEntry(OptionsList options, OptionInstance.TooltipSupplier<?> tooltip, SerializableConfig.NumberConfigEntry<T> entry) {
        NumberRange<T> range = new NumberRange<>(entry);
        options.addBig(McVersionCompat.INSTANCE.createOption(
                this.namespace + ".otherconfig." + entry.getName(),
                (OptionInstance.TooltipSupplier<@NonNull T>) tooltip,
                (component, object) -> Options.genericValueLabel(component, Component.literal(object.toString())),
                range,
                range.codec(),
                entry.get(),
                entry::set
        ));
    }

    @SuppressWarnings("unchecked")
    private <T extends Enum<T>> void addEnumEntry(OptionsList options, OptionInstance.TooltipSupplier<?> tooltip, SerializableConfig.EnumConfigEntry<T> entry) {
        Class<T> enumClass = entry.getEnumClass();
        T[] values = enumClass.getEnumConstants();

        Codec<T> codec = Codec.STRING.xmap(
                s -> Enum.valueOf(enumClass, s),
                Object::toString
        );

        final Consumer<T> onValueUpdate;
        if (entry == PlatformTools.getConfig().cloudLibraryStatus) {
            onValueUpdate = newValue -> {
                if (newValue == LibraryStatus.ENABLED && entry.get() != LibraryStatus.ENABLED) {
                    McVersionCompat.INSTANCE.setScreen(minecraft, new AcceptPrivacyScreen(this, () -> {
                        entry.set(newValue);
                        McVersionCompat.INSTANCE.setScreen(minecraft, this);
                    }));
                } else {
                    entry.set(newValue);
                }
            };
        } else {
            onValueUpdate = entry::set;
        }

        options.addBig(McVersionCompat.INSTANCE.createOption(
                this.namespace + ".otherconfig." + entry.getName(),
                (OptionInstance.TooltipSupplier<T>) tooltip,
                (_, value) -> Component.literal(value.name()),
                new OptionInstance.Enum<>(List.of(values), codec),
                codec,
                entry.get(),
                onValueUpdate
        ));
    }

    private void resetAll(boolean bl) {
        if (bl) this.serializer.readConfig(false).iterate(SerializableConfig.ConfigEntry::resetToDefault);
        McVersionCompat.INSTANCE.setScreen(this.minecraft, this);
        if (this.list != null) {
            this.list.clearEntries();
            addOptions();
        }
    }

    @Override
    public void onClose() {
        this.serializer.saveConfig();
        LibraryNotifications.refresh(this.minecraft); // the library or its notifications may have just been switched
        super.onClose();
    }

    public record NumberRange<T extends Number & Comparable<T>>(SerializableConfig.NumberConfigEntry<T> entry, boolean applyValueImmediately) implements OptionInstance.SliderableValueSet<@NonNull T> {
        public NumberRange(SerializableConfig.NumberConfigEntry<T> entry) {
            this(entry, true);
        }

        @Override
        public @NonNull Optional<@NonNull T> validateValue(final T value) {
            return value.compareTo(this.entry.min) >= 0 && value.compareTo(this.entry.max) <= 0 ? Optional.of(value) : Optional.empty();
        }

        @Override
        public @NonNull Codec<T> codec() {
            var checker = Codec.checkRange(this.entry.min, this.entry.max);
            return Codec.DOUBLE.xmap(this.entry::fromDouble, Number::doubleValue).flatXmap(checker, checker);
        }

        @Override
        public @NonNull Optional<@NonNull T> next(final T current) {
            return Optional.of(this.entry.fromDouble(current.doubleValue() + 1));
        }

        @Override
        public @NonNull Optional<@NonNull T> previous(final T current) {
            return Optional.of(this.entry.fromDouble(current.doubleValue() - 1));
        }

        @Override
        public double toSliderValue(final T value) {
            if (value.compareTo(this.entry.min) <= 0) {
                return 0.0;
            } else if (value.compareTo(this.entry.max) >= 0) {
                return 1.0;
            } else {
                return Mth.map(value.doubleValue(), this.entry.min.doubleValue(), this.entry.max.doubleValue(), 0.0, 1.0);
            }
        }

        @Override
        public @NonNull T fromSliderValue(double slider) {
            double min = this.entry.min.doubleValue();
            double max = this.entry.max.doubleValue();
            // A slider is dragged, not typed, so it means no more than two decimals of what it lands on
            double value = Math.round(Mth.map(slider, 0.0, 1.0, min, max) * 100.0) / 100.0;
            return this.entry.fromDouble(Math.clamp(value, min, max));
        }
    }
}
