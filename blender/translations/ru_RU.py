"""
Russian translation for the export panel
"""

import bpy

LOCALE = "ru_RU"
TRANSLATIONS_KEY = f"emote_creator_{LOCALE}"

MESSAGES = {
    "Hold on last frame": "Удерживать на последнем кадре",
    "Keep the animation on the last frame after it was played": "Оставлять анимацию на последнем кадре после проигрывания",
    "Name": "Имя",
    "Uses the active action's name if left blank": "Использует название текущего экшена, если поле пустое",
    "Description": "Описание",
    "Author": "Автор",
    "Baking Error Threshold": "Допуск ошибки запекания",
    "How much error is fine when converting baked animation to bezier keyframes\n0: just keep it fully baked\n>0: curve is allowed to be off by this much":
        "Допустимая ошибка при преобразовании запечённой анимации в ключевые кадры Безье\n0: оставить анимацию полностью запечённой\n>0: кривая может отклоняться не больше чем на это значение",
    "Value Precision": "Точность значений",
    "How many digits after the dot to keep in values": "Сколько знаков после запятой сохранять в значениях",
    "Where to save the emote: a folder (the file is named after the action) or a .json file to create or overwrite": "Куда сохранить эмоцию: папка (файл назовётся по имени экшена) или .json-файл, который будет создан или перезаписан",
    "Make Icon": "Создать иконку",
    "Render the current frame and embed it as the emote's icon": "Отрендерить текущий кадр и встроить его как иконку эмоции",
    "Include Sound": "Добавить звук",
    "Save the scene's sound strips next to the emote as an .opus file": "Сохранить звуковые дорожки сцены рядом с эмоцией в файл .opus",
    "Badges":"Значки",
    "Add Badge": "Добавить значок",
    "Remove Badge": "Удалить значок",
    "Export": "Экспорт",
    "Exports the current action as an emote": "Экспортирует текущее действие как эмоцию",
    "Text 'export.py' not found": "Текст 'export.py' не найден",
    "Export finished": "Экспорт завершён",
    "Export finished successfully.": "Экспорт успешно завершён.",
    "Custom Models": "Кастомные модели",
    "No custom models in scene": "В сцене нет кастомных моделей",
    "Add in 3D Viewport > N > Emote": "Добавьте в 3D Viewport > N > Emote",
    "No custom models added yet": "Кастомные модели ещё не добавлены",
    "MoLang Settings": "Настройки MoLang",
    "MoLang Visibility": "Видимость (MoLang)",
    "MoLang Channels": "Каналы (MoLang)",
    "MCprep Resource Pack": "Ресурс-пак MCprep",
    "Source": "Источник",
    "Import (.bbmodel / .json)": "Импорт (.bbmodel / .json)",
    "Import a Blockbench or Minecraft Java JSON model": "Импортировать модель Blockbench или Minecraft Java JSON",
    "Vanilla / Mod Model": "Ванильная / модовая модель",
    "Attach a vanilla or modded item/block model via parent ID": "Прикрепить ванильную или модовую модель предмета/блока через parent ID",
    "Bone Name": "Имя кости",
    "Name for the new dedicated model bone (leave blank for automatic name)": "Имя новой кости под модель (оставьте пустым для автоимени)",
    "Parent": "Родитель",
    "Rig or custom bone to attach the new model bone to": "Кость рига или кастомная кость, к которой прикрепится модель",
    "Place at Parent": "Поместить к родителю",
    "Place the imported/spawned model at the parent bone's location": "Разместить импортированную/созданную модель в позиции родительской кости",
    "Split .bbmodel Groups into Bones": "Разбить группы .bbmodel на кости",
    "Create animatable child bones for Blockbench groups instead of one rigid model bone": "Создавать анимируемые дочерние кости для групп Blockbench вместо одной цельной кости модели",
    "Preset": "Пресет",
    "Trident": "Трезубец",
    "Carved Pumpkin": "Вырезанная тыква",
    "Diamond Sword": "Алмазный меч",
    "Lantern": "Фонарь",
    "Torch": "Факел",
    "Shield": "Щит",
    "Apple": "Яблоко",
    "Custom ID": "Свой ID",
    "Enter any valid Minecraft/mod resource location": "Введите любой корректный resource location Minecraft или мода",
    "Model ID": "ID модели",
    "Minecraft or mod item, block, or resource-pack model ID (e.g. minecraft:trident)": "ID предмета, блока или модели из ресурс-пака (например, minecraft:trident)",
    "MCprep List": "Список MCprep",
    "MCprep Blocks": "Блоки MCprep",
    "Pick from MCprep loaded block models": "Выбрать из загруженных блоков MCprep",
    "MCprep Items": "Предметы MCprep",
    "Pick from MCprep loaded item textures": "Выбрать из загруженных предметов MCprep",
    "Filter": "Фильтр",
    "Filter MCprep models/items by name": "Фильтровать модели и предметы MCprep по названию",
    "MCprep Model": "Модель MCprep",
    "Mode": "Режим",
    "Channel Mode": "Режим каналов",
    "Add / Multiply Placement": "Сложить / умножить с позицией",
    "Add position/rotation or multiply scale with object placement": "Прибавить позицию/поворот или умножить масштаб на размещение объекта",
    "Replace Placement": "Заменить размещение",
    "Use only the non-empty MoLang expressions in place of placement values": "Использовать только непустые MoLang-выражения вместо значений размещения объекта",
    "Position": "Позиция",
    "Rotation": "Поворот",
    "Scale": "Масштаб",
    "Hide if Right Hand Equipped": "Скрывать, если занята правая рука",
    "Hide model when the player holds an item in the right hand": "Скрывать модель, если в правой руке игрока есть предмет",
    "Hide if Left Hand Equipped": "Скрывать, если занята левая рука",
    "Hide model when the player holds an item in the left hand": "Скрывать модель, если в левой руке игрока есть предмет",
    "Hide if Head Armor Equipped": "Скрывать, если надет шлем",
    "Hide model when an item or armor is worn in the head slot": "Скрывать модель, если в слоте головы есть предмет или броня",
    "Hide if Player Has Cape": "Скрывать, если есть плащ",
    "Hide model when the player's skin has a cape": "Скрывать модель, если у скина игрока есть плащ",
    "Hide in First Person": "Скрывать от 1-го лица",
    "Hide model during the first-person arm render pass": "Скрывать модель при рендере рук от первого лица",
    "Visibility Condition": "Условие видимости",
    "Optional MoLang boolean expression; model renders when non-zero (e.g. q.is_sneaking)": "Необязательное MoLang-условие: модель видна при ненулевом результате (например, q.is_sneaking)",
    "Add Control Bone": "Добавить управляющую кость",
    "Control Bone Name": "Имя управляющей кости",
    "Create a new empty animatable custom pivot bone under the selected parent": "Создать новую пустую анимируемую кастомную кость под выбранным родителем",
    "Import Blockbench / Java Model": "Импортировать модель Blockbench / Java",
    "Import a .bbmodel or Minecraft .json model onto a new dedicated model bone": "Импортировать модель .bbmodel или Minecraft .json на новую выделенную кость модели",
    "Add Vanilla / Mod Model": "Добавить ванильную / модовую модель",
    "Attach a Minecraft or mod item/block model via PAL's parent field onto a new model bone": "Прикрепить модель предмета/блока Minecraft или мода через поле parent PAL на новую кость модели",
    "Reparent": "Сменить родителя",
    "Change Parent Bone": "Сменить родительскую кость",
    "New Parent": "Новый родитель",
    "Reparent this model bone to another rig or custom bone": "Перепривязать кость этой модели к другой кости рига",
    "Pick PNG": "Выбрать PNG",
    "Pick Texture PNG": "Выбрать текстуру PNG",
    "Assign a PNG texture (and optional .png.mcmeta) to this model slot": "Назначить PNG-текстуру (и при наличии .png.mcmeta) этому слоту модели",
    "Move Mesh": "Двигать меш",
    "Move / Rotate Mesh": "Переместить / повернуть меш",
    "Switch to Object Mode and select this model's mesh for positioning": "Переключиться в Object Mode и выбрать меш этой модели для настройки позиции",
    "Animate Parent": "Анимировать родителя",
    "Switch to Pose Mode on export_armature and select this model's parent bone": "Переключиться в Pose Mode на export_armature и выбрать родительскую кость модели",
    "Snap": "Привязать",
    "Snap to Parent": "Привязать к родителю",
    "Move the model object's origin to its parent bone's head": "Перенести центр объекта модели к началу родительской кости",
    "Reset": "Сбросить",
    "Reset Transform": "Сбросить трансформ",
    "Reset model rotation and scale, returning it to its parent (or rest position)": "Сбросить поворот и масштаб модели, вернув её к родителю (или в исходную позу)",
    "Remove Custom Model": "Удалить кастомную модель",
    "Remove this custom model and its dedicated bone(s)": "Удалить эту кастомную модель и её кость (или кости)",
    "Include in Action": "Включить в экшен",
    "Toggle whether this custom model is exported with the active action (excluded models are hidden in viewport and render)": "Переключить экспорт этой кастомной модели вместе с текущим экшеном (исключённые модели скрываются во вьюпорте и рендере)",
    "Reload MCprep": "Обновить MCprep",
    "Reload block and item lists from MCprep's active resource pack": "Перезагрузить списки блоков и предметов из активного ресурс-пака MCprep",
    "Modifiers as MoLang": "Модификаторы как MoLang",
    "Export Generator and Built-in Function curve modifiers as MoLang expressions instead of baking them into keyframes": "Экспортировать модификаторы кривых «Генератор» и «Встроенная функция» в виде MoLang-выражений вместо запекания в ключи",
    "Network: {used} / {limit} ({pct}%)": "По сети: {used} / {limit} ({pct}%)",
    "Emote: {emote} + Sound: {sound}": "Эмоция: {emote} + Звук: {sound}",
    "Free: {free}": "Свободно: {free}",
    "Over limit by: {over}": "Превышение лимита: {over}",
}

CONTEXT_MESSAGES = {
    ("Emote", "B"): "Б",
    ("Emote", "KB"): "КБ",
}


def register():
    # Operator labels are looked up in the "Operator" context, everything else in "*".
    locale_translations = {
        (context, msgid): text
        for msgid, text in MESSAGES.items()
        for context in ("*", "Operator")
    }
    locale_translations.update(CONTEXT_MESSAGES)
    translations = {LOCALE: locale_translations}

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
