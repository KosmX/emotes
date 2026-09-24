"""Russian translation for the export panel
"""

import bpy

LOCALE = "ru_RU"
TRANSLATIONS_KEY = f"emote_creator_{LOCALE}"

MESSAGES = {
    "Hold on last frame": "Удерживать на последнем кадре",
    "Keep the animation on the last frame after it was played": "Оставлять анимацию на последнем кадре после проигрывания",
    "Name": "Имя",
    "Description": "Описание",
    "Author": "Автор",
    "Baking Error Threshold": "Допуск ошибки запекания",
    "How much error is fine when converting baked animation to bezier keyframes\n0: just keep it fully baked\n>0: curve is allowed to be off by this much":
        "Допустимая ошибка при преобразовании запечённой анимации в ключевые кадры Безье\n0: оставить анимацию полностью запечённой\n>0: кривая может отклоняться не больше чем на это значение",
    "Value Precision": "Точность значений",
    "How many digits after the dot to keep in values": "Сколько знаков после запятой сохранять в значениях",
    "Directory to save the emote": "Папка для сохранения эмоции",
    "Make Icon": "Создать иконку",
    "Render the current frame and embed it as the emote's icon": "Отрендерить текущий кадр и встроить его как иконку эмоции",
    "Badges": "Значки",
    "Add Badge": "Добавить значок",
    "Remove Badge": "Удалить значок",
    "Export": "Экспорт",
    "Exports the current action as an emote": "Экспортирует текущее действие как эмоцию",
    "Text 'export.py' not found": "Текст 'export.py' не найден",
    "Export finished": "Экспорт завершён",
    "Export finished successfully.": "Экспорт успешно завершён.",
}


def register():
    # Operator labels are looked up in the "Operator" context, everything else in "*".
    translations = {
        LOCALE: {
            (context, msgid): text
            for msgid, text in MESSAGES.items()
            for context in ("*", "Operator")
        }
    }

    # Re-running the script would otherwise fail on the already-registered key.
    try:
        bpy.app.translations.unregister(TRANSLATIONS_KEY)
    except Exception:
        pass
    bpy.app.translations.register(TRANSLATIONS_KEY, translations)


def unregister():
    bpy.app.translations.unregister(TRANSLATIONS_KEY)


if __name__ == "__main__":
    register()
