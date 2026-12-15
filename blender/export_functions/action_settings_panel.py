"""Per-action emote metadata: badges, export settings, and the export button."""

import bpy
from bpy.types import PropertyGroup
from bpy.props import (
    StringProperty,
    FloatProperty,
    IntProperty,
    BoolProperty,
    PointerProperty,
    CollectionProperty,
    FloatVectorProperty,
)
from bl_ui.space_dopesheet import DOPESHEET_PT_action
from pathlib import Path


class ActionBadge(PropertyGroup):
    text: StringProperty(
        name="",
        default="Badge",
    )

    color: FloatVectorProperty(
        name="",
        subtype='COLOR',
        size=3,
        min=0.0,
        max=1.0,
        default=(1.0, 1.0, 1.0),
    )


def _on_action_model_enabled_update(self, context):
    custom_models = _get_custom_models_module()
    if custom_models is None:
        return
    rig = custom_models.get_rig(context)
    if rig is None or rig.animation_data is None:
        return
    action = rig.animation_data.action
    if action is not None and getattr(self, "id_data", None) == action:
        custom_models.sync_model_visibility(rig, action)


class ActionCustomModelRef(PropertyGroup):
    bone_name: StringProperty()
    enabled: BoolProperty(default=True, update=_on_action_model_enabled_update)


class ActionMetadata(PropertyGroup):

    hold_on_last_frame: BoolProperty(
        name="Hold on last frame",
        default=False,
        description="Keep the animation on the last frame after it was played"
    )

    name: StringProperty(
        name="Name",
        default="Name",
        description="Uses the active action's name if left blank"
    )

    description: StringProperty(
        name="Description",
        default="Description"
    )

    author: StringProperty(
        name="Author",
        default="Author"
    )

    badges: CollectionProperty(
        type=ActionBadge
    )

    custom_models: CollectionProperty(
        type=ActionCustomModelRef
    )

    baking_error_threshold: FloatProperty(
        name="Baking Error Threshold",
        default=0.001,
        min=0.0,
        precision=3,
        step=0.1,
        description="How much error is fine when converting baked animation to bezier keyframes\n0: just keep it fully baked\n>0: curve is allowed to be off by this much"
    )

    value_precision: IntProperty(
        name="Value Precision",
        default=3,
        min=0,
        max=8,
        description="How many digits after the dot to keep in values"
    )

    export_modifiers_as_molang: BoolProperty(
        name="Modifiers as MoLang",
        default=True,
        description="Export Generator and Built-in Function curve modifiers as MoLang expressions instead of baking them into keyframes"
    )
    emote_save_path: StringProperty(
        name="",
        default=str(Path(bpy.data.filepath).parent),
        subtype='FILE_PATH',
        description="Where to save the emote: a folder (the file is named after the action) or a .json file to create or overwrite"
    )

    make_icon: BoolProperty(
        name="Make Icon",
        default=True,
        description="Render the current frame and embed it as the emote's icon"
    )

    include_sound: BoolProperty(
        name="Include Sound",
        default=True,
        description="Save the scene's sound strips next to the emote as an .opus file"
    )

    has_saved_frame_range: BoolProperty(
        default=False,
    )

    saved_frame_start: IntProperty(
        default=0,
    )

    saved_frame_end: IntProperty(
        default=0,
    )

    last_export_emote_bytes: IntProperty(
        default=-1,
    )

    last_export_sound_bytes: IntProperty(
        default=0,
    )

    last_export_network_limit: IntProperty(
        default=1_048_560,
    )


# ------------------------------------------------------------
# UI
# ------------------------------------------------------------

def _active_action(context):
    """Return the active object's active action, or None if there isn't one."""
    obj = context.object
    if obj is None or obj.animation_data is None:
        return None
    return obj.animation_data.action


_custom_models_module = None


def _get_custom_models_module(reload=False):
    global _custom_models_module
    if _custom_models_module is not None and not reload:
        return _custom_models_module
    cm_text = bpy.data.texts.get("custom_models.py")
    if cm_text is None:
        _custom_models_module = None
        return None
    _custom_models_module = cm_text.as_module()
    return _custom_models_module


def _format_network_size(num_bytes, unit_b, unit_kb):
    if abs(num_bytes) < 1024:
        return f"{num_bytes} {unit_b}"
    return f"{num_bytes / 1024:.1f} {unit_kb}"


def _build_network_size_lines(data):
    pgettext = bpy.app.translations.pgettext_iface
    limit = data.last_export_network_limit if data.last_export_network_limit > 0 else 1_048_560
    emote_b = data.last_export_emote_bytes
    sound_b = max(0, data.last_export_sound_bytes)
    total_b = emote_b + sound_b
    remaining_b = limit - total_b
    pct = round(100.0 * total_b / limit, 1)

    unit_b = pgettext("B", "Emote")
    unit_kb = pgettext("KB", "Emote")

    lines = [
        pgettext("Network: {used} / {limit} ({pct}%)").format(
            used=_format_network_size(total_b, unit_b, unit_kb),
            limit=_format_network_size(limit, unit_b, unit_kb),
            pct=pct,
        )
    ]
    if sound_b > 0:
        lines.append(
            pgettext("Emote: {emote} + Sound: {sound}").format(
                emote=_format_network_size(emote_b, unit_b, unit_kb),
                sound=_format_network_size(sound_b, unit_b, unit_kb),
            )
        )

    is_over = remaining_b < 0
    if is_over:
        lines.append(
            pgettext("Over limit by: {over}").format(
                over=_format_network_size(-remaining_b, unit_b, unit_kb)
            )
        )
    else:
        lines.append(
            pgettext("Free: {free}").format(
                free=_format_network_size(remaining_b, unit_b, unit_kb)
            )
        )
    return is_over, lines


def draw_emote_settings(self, context):
    action = _active_action(context)
    if action is None:
        return

    layout = self.layout
    data = action.emote

    if action.use_cyclic:
        layout.prop(data, "hold_on_last_frame")
        layout.separator()

    layout.prop(data, "name")
    layout.prop(data, "description")
    layout.prop(data, "author")

    box = layout.box()
    row = box.row()

    row.label(text="Badges")
    row.operator("action.add_badge", text="", icon='ADD')

    for i, badge in enumerate(data.badges):

        badge_box = box.box()
        row = badge_box.row()
        row.prop(badge, "text")
        row.prop(badge, "color")
        op = row.operator("action.remove_badge", text="", icon='X')
        op.index = i

    custom_models = _get_custom_models_module()
    if custom_models is not None:
        rig = custom_models.get_rig(context)
        roots = custom_models.get_model_root_bones(rig)
        cm_box = layout.box()
        cm_box.label(text="Custom Models", icon='OBJECT_DATA')
        if not roots:
            cm_box.label(text="No custom models in scene")
            cm_box.label(text="Add in 3D Viewport > N > Emote", icon='INFO')
        else:
            for bone in roots:
                enabled = custom_models.is_model_enabled_for_action(action, bone.name)
                mtype = bone.get("pal_model_type", "vanilla")
                label_suffix = bone.get("pal_model_parent") if mtype == "vanilla" else "cuboid"
                row = cm_box.row(align=True)
                op = row.operator(
                    "emote.toggle_action_model",
                    text=f"{bone.name} [{label_suffix}]",
                    icon='CHECKBOX_HLT' if enabled else 'CHECKBOX_DEHLT',
                    depress=enabled,
                )
                op.bone_name = bone.name
                if custom_models._missing_textures_for_bone(bone):
                    row.label(text="", icon='ERROR')

            px = custom_models.estimate_action_texture_pixels(rig, action)
            if px > 0:
                pct = round(100.0 * px / custom_models.MAX_TEXTURE_PIXELS, 1)
                cm_box.label(
                    text=f"Textures: {px:,} / {custom_models.MAX_TEXTURE_PIXELS:,} px ({pct}%)",
                    icon='ERROR' if px > custom_models.MAX_TEXTURE_PIXELS else 'IMAGE_DATA',
                )

    layout.separator()

    layout.label(text="Export")

    layout.prop(data, "baking_error_threshold")
    layout.prop(data, "value_precision")
    layout.prop(data, "export_modifiers_as_molang")
    layout.prop(data, "make_icon")
    layout.prop(data, "include_sound")

    layout.separator()

    layout.prop(data, "emote_save_path")
    layout.operator("action.export_animation", icon='EXPORT')

    if data.last_export_emote_bytes >= 0:
        is_over, lines = _build_network_size_lines(data)
        info_box = layout.box()
        col = info_box.column(align=True)
        for idx, line in enumerate(lines):
            row = col.row()
            if is_over and idx in (0, len(lines) - 1):
                row.alert = True
            row.label(
                text=line,
                icon=('ERROR' if is_over else 'INFO') if idx == 0 else 'NONE',
                translate=False,
            )


class _ActiveActionOperator(bpy.types.Operator):
    """Shared `poll` for operators that require an active action to do anything."""

    @classmethod
    def poll(cls, context):
        return _active_action(context) is not None


class ACTION_OT_add_badge(_ActiveActionOperator):
    bl_idname = "action.add_badge"
    bl_label = "Add Badge"

    def execute(self, context):
        badge = _active_action(context).emote.badges.add()
        badge.text = ""
        badge.color = (1.0, 1.0, 1.0)
        return {'FINISHED'}


class ACTION_OT_remove_badge(_ActiveActionOperator):
    bl_idname = "action.remove_badge"
    bl_label = "Remove Badge"

    index: IntProperty()

    def execute(self, context):
        _active_action(context).emote.badges.remove(self.index)
        return {'FINISHED'}


class ACTION_OT_export(_ActiveActionOperator):
    bl_idname = "action.export_animation"
    bl_label = "Export"
    bl_description = "Exports the current action as an emote"

    def execute(self, context):
        text = bpy.data.texts.get("export.py")

        if text is None:
            self.report({'ERROR'}, "Text 'export.py' not found")
            return {'CANCELLED'}

        override = context.copy()
        override["edit_text"] = text

        with context.temp_override(**override):
            bpy.ops.text.run_script()

        if context.screen is not None:
            for area in context.screen.areas:
                area.tag_redraw()

        self.report({'INFO'}, "Export finished")

        context.window_manager.popup_menu(
            lambda self, context: self.layout.label(text="Export finished successfully."),
            title=bpy.app.translations.pgettext_iface("Export"),
            icon='CHECKMARK'
        )

        return {'FINISHED'}


# ------------------------------------------------------------
# Per-action scene frame range tracking
# ------------------------------------------------------------

_last_action_per_object = {}
_last_rig_action_ptr = None


def _sync_rig_custom_model_visibility(force=False):
    global _last_rig_action_ptr
    custom_models = _get_custom_models_module()
    if custom_models is None:
        return
    rig = custom_models.get_rig()
    if rig is None:
        if force:
            _last_rig_action_ptr = None
        return
    action = rig.animation_data.action if rig.animation_data is not None else None
    ptr = action.as_pointer() if action is not None else 0
    if not force and ptr == _last_rig_action_ptr:
        return
    _last_rig_action_ptr = ptr
    custom_models.sync_model_visibility(rig, action)


def _sync_custom_models_handler(_scene=None, *_args):
    _sync_rig_custom_model_visibility(force=True)


def _track_action_frame_range(scene):
    try:
        view_layer = bpy.context.view_layer
    except AttributeError:
        return
    if view_layer is None:
        return

    _sync_rig_custom_model_visibility()

    obj = view_layer.objects.active
    if obj is None or obj.animation_data is None:
        return

    action = obj.animation_data.action

    if obj.name not in _last_action_per_object:
        _last_action_per_object[obj.name] = action
        return

    prev_action = _last_action_per_object[obj.name]
    if prev_action is action:
        return

    if prev_action is not None:
        try:
            prev_action.emote.saved_frame_start = scene.frame_start
            prev_action.emote.saved_frame_end = scene.frame_end
            prev_action.emote.has_saved_frame_range = True
        except ReferenceError:
            pass

    if action is not None and action.emote.has_saved_frame_range:
        scene.frame_start = action.emote.saved_frame_start
        scene.frame_end = action.emote.saved_frame_end

    _last_action_per_object[obj.name] = action


# ------------------------------------------------------------
# Registration
# ------------------------------------------------------------

def _translation_modules():
    locales = set(bpy.app.translations.locales)
    return [
        text.as_module() for text in bpy.data.texts
        if Path(text.name).stem in locales
    ]


classes = (
    ActionBadge,
    ActionCustomModelRef,
    ActionMetadata,
    ACTION_OT_export,
    ACTION_OT_add_badge,
    ACTION_OT_remove_badge,
)


def _remove_previous_run():
    """Drop the draw callback and handler left by an earlier run of this script.

    Each run creates new function objects, so `.remove(func)` can't find the old
    ones — match them by name instead.
    """
    global _last_rig_action_ptr
    _last_rig_action_ptr = None

    draw_funcs = getattr(DOPESHEET_PT_action.draw, "_draw_funcs", None)
    if draw_funcs is not None:
        draw_funcs[:] = [
            f for f in draw_funcs
            if getattr(f, "__name__", None) != draw_emote_settings.__name__
        ]

    handler_names = {
        _track_action_frame_range.__name__,
        _sync_custom_models_handler.__name__,
    }
    for handler_list in (
        bpy.app.handlers.depsgraph_update_post,
        bpy.app.handlers.undo_post,
        bpy.app.handlers.redo_post,
        bpy.app.handlers.load_post,
    ):
        for handler in list(handler_list):
            if getattr(handler, "__name__", None) in handler_names:
                handler_list.remove(handler)


def register():
    _remove_previous_run()

    for module in _translation_modules():
        module.register()

    for cls in classes:
        existing = getattr(bpy.types, cls.__name__, None)
        if existing is not None:
            try:
                bpy.utils.unregister_class(existing)
            except Exception:
                pass
        bpy.utils.register_class(cls)

    bpy.types.Action.emote = PointerProperty(
        type=ActionMetadata
    )
    DOPESHEET_PT_action.append(draw_emote_settings)
    bpy.app.handlers.depsgraph_update_post.append(_track_action_frame_range)
    bpy.app.handlers.undo_post.append(_sync_custom_models_handler)
    bpy.app.handlers.redo_post.append(_sync_custom_models_handler)
    bpy.app.handlers.load_post.append(_sync_custom_models_handler)

    cm_mod = _get_custom_models_module(reload=True)
    if cm_mod is not None:
        cm_mod.register()
    _sync_rig_custom_model_visibility(force=True)


def unregister():
    global _custom_models_module, _last_rig_action_ptr
    cm_mod = _custom_models_module
    if cm_mod is None:
        cm_text = bpy.data.texts.get("custom_models.py")
        if cm_text is not None:
            cm_mod = cm_text.as_module()
    if cm_mod is not None:
        try:
            cm_mod.unregister()
        except Exception:
            pass
    _custom_models_module = None
    _last_rig_action_ptr = None

    _remove_previous_run()
    _last_action_per_object.clear()
    if hasattr(bpy.types.Action, "emote"):
        del bpy.types.Action.emote

    for cls in reversed(classes):
        try:
            bpy.utils.unregister_class(cls)
        except Exception:
            pass

    for module in _translation_modules():
        module.unregister()


if __name__ == "__main__":
    register()
