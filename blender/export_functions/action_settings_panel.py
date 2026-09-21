"""Per-action emote metadata: badges, pivot bones, export settings, and the export button.

Appended to Blender's built-in Dopesheet > Action Editor sidebar. The metadata is stored
on `bpy.types.Action.emote` so it travels with the action itself.
"""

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


class PivotBone(PropertyGroup):
    name: StringProperty(
        name="",
        description="Custom pivot bone name, the same as the name of the bone you created"
    )


class ActionMetadata(PropertyGroup):

    hold_on_last_frame: BoolProperty(
        name="Hold on last frame",
        default=False,
        description="Keep the animation on the last frame after it was played"
    )

    name: StringProperty(
        name="Name",
        default="Name"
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

    pivot_bones: CollectionProperty(
        type=PivotBone
    )

    baking_error_threshold: FloatProperty(
        name="Baking Error Threshold",
        default=0.001,
        precision=3,
        step=0.001,
        description="How much error is fine when converting baked animation to bezier keyframes\n0: just keep it fully baked\n>0: curve is allowed to be off by this much"
    )

    value_precision: IntProperty(
        name="Value Precision",
        default=3,
        min=0,
        max=8,
        description="How many digits after the dot to keep in values"
    )
    emote_save_path: StringProperty(
        name="",
        default=str(Path(bpy.data.filepath).parent),
        subtype='DIR_PATH',
        description="Directory to save the emote"
    )

    make_icon: BoolProperty(
        name="Make Icon",
        default=True,
        description="Render the current frame and embed it as the emote's icon"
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


# ------------------------------------------------------------
# UI
# ------------------------------------------------------------

def _active_action(context):
    """Return the active object's active action, or None if there isn't one."""
    obj = context.object
    if obj is None or obj.animation_data is None:
        return None
    return obj.animation_data.action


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

    layout.separator()

    layout.label(text="Export")

    box = layout.box()
    row = box.row()

    row.label(text="Pivot Bones")
    row.operator("action.add_pivot_bone", text="", icon='ADD')

    for i, pivot_bone in enumerate(data.pivot_bones):

        pivot_bone_box = box.box()
        row = pivot_bone_box.row()
        row.prop(pivot_bone, "name")
        op = row.operator("action.remove_pivot_bone", text="", icon='X')
        op.index = i

    layout.prop(data, "baking_error_threshold")
    layout.prop(data, "value_precision")
    layout.prop(data, "make_icon")

    layout.separator()

    layout.prop(data, "emote_save_path")
    layout.operator("action.export_animation", icon='EXPORT')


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

        self.report({'INFO'}, "Export finished")

        context.window_manager.popup_menu(
            lambda self, context: self.layout.label(text="Export finished successfully."),
            title="Export",
            icon='CHECKMARK'
        )

        return {'FINISHED'}


class ACTION_OT_add_pivot_bone(_ActiveActionOperator):
    bl_idname = "action.add_pivot_bone"
    bl_label = "Add Pivot Bone"

    def execute(self, context):
        _active_action(context).emote.pivot_bones.add()
        return {'FINISHED'}


class ACTION_OT_remove_pivot_bone(_ActiveActionOperator):
    bl_idname = "action.remove_pivot_bone"
    bl_label = "Remove Pivot Bone"

    index: IntProperty()

    def execute(self, context):
        _active_action(context).emote.pivot_bones.remove(self.index)
        return {'FINISHED'}


# ------------------------------------------------------------
# Per-action scene frame range tracking
#
# The action editor doesn't remember a per-action preview frame range on its own, so
# this handler saves the scene's frame range onto the action being left, and restores
# it from the action being entered, whenever the active action changes.
# ------------------------------------------------------------

_last_action_per_object = {}


def _track_action_frame_range(scene):
    try:
        view_layer = bpy.context.view_layer
    except AttributeError:
        return
    if view_layer is None:
        return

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

classes = (
    PivotBone,
    ActionBadge,
    ActionMetadata,
    ACTION_OT_export,
    ACTION_OT_add_badge,
    ACTION_OT_remove_badge,
    ACTION_OT_add_pivot_bone,
    ACTION_OT_remove_pivot_bone,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)

    bpy.types.Action.emote = PointerProperty(
        type=ActionMetadata
    )
    DOPESHEET_PT_action.append(draw_emote_settings)
    bpy.app.handlers.depsgraph_update_post.append(_track_action_frame_range)


def unregister():
    bpy.app.handlers.depsgraph_update_post.remove(_track_action_frame_range)
    _last_action_per_object.clear()
    DOPESHEET_PT_action.remove(draw_emote_settings)
    del bpy.types.Action.emote

    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
