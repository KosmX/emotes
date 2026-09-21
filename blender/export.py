"""Exports the active object's active action as a Bedrock/GeckoLib emote JSON.

Run via the "Export" button in the Action Editor (see action_settings_panel.py), which
executes this text block with `bpy.ops.text.run_script()`.
"""

import base64
import json
import os
import tempfile
from pathlib import Path

import bpy

RIG_VERSION = "2.2"

# From what bones to read the animation. Pivot bones added by the artist (see
# action.emote.pivot_bones) are appended to this list below.
EXPORT_BONES = [
    "body", "body_control",
    "head",
    "left_arm", "right_arm",
    "left_leg", "right_leg",
    "waist", "torso", "cape",
    "left_item", "right_item",
]


# Raw pose bone channels that baking can write to (directly, or via visual_keying
# capturing a constraint/driver-influenced pose). Exporting has to put these back
# afterward - see _snapshot_pose_transforms below for why.
_POSE_TRANSFORM_PROPS = ("location", "rotation_quaternion", "rotation_euler", "rotation_axis_angle", "scale")


def _snapshot_pose_transforms(rig_object):
    """Capture every pose bone's raw transform so it can be restored after export.

    Exporting bakes *all* pose bones (visual_keying, so constraint-driven bones like the
    vanilla-style "_bend" helper bones get baked too, even though they usually have no
    keyframes of their own). Once the temporary baked/working actions are discarded and
    the object's action is swapped back to the original one, any bone that has no
    keyframe there is never re-evaluated - so without this, it's left holding whatever
    raw value baking last wrote into it instead of its original value.
    """
    return {
        bone.name: {prop: tuple(getattr(bone, prop)) for prop in _POSE_TRANSFORM_PROPS}
        for bone in rig_object.pose.bones
    }


def _restore_pose_transforms(rig_object, snapshot):
    for bone in rig_object.pose.bones:
        saved = snapshot.get(bone.name)
        if saved is None:
            continue
        for prop, value in saved.items():
            setattr(bone, prop, value)


def _render_icon_base64():
    """Render the current frame and return it as a base64-encoded PNG."""
    bpy.ops.render.render()
    image = bpy.data.images["Render Result"]

    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        path = tmp.name

    try:
        image.save_render(path)
        with open(path, "rb") as f:
            return base64.b64encode(f.read()).decode("ascii")
    finally:
        os.remove(path)


def export_active_action():
    rig_object = bpy.context.active_object
    if rig_object is None or rig_object.animation_data is None or rig_object.animation_data.action is None:
        raise RuntimeError("Select the rig object with the action you want to export first.")

    action = rig_object.animation_data.action
    scene = bpy.context.scene

    export_bones = list(EXPORT_BONES)
    export_bones.extend(pivot_bone.name for pivot_bone in action.emote.pivot_bones)

    collect_animation_data = bpy.data.texts["collect_animation_data.py"].as_module().collect_animation_data
    create_emote = bpy.data.texts["set_up_bedrock.py"].as_module().create_emote

    print(f"Exporting {action.name}.json!")
    preview_frame = scene.frame_current
    pose_snapshot = _snapshot_pose_transforms(rig_object)

    try:
        scene.frame_set(0)

        animation_data, work_action = collect_animation_data(rig_object, export_bones)
        emote = create_emote(rig_object, export_bones, animation_data)

        bpy.data.actions.remove(work_action)

        player_animation_library = emote["animations"][action.name]["player_animation_library"]

        if action.emote.make_icon:
            print("Rendering icon...")
            scene.frame_set(preview_frame)
            player_animation_library["iconData"] = _render_icon_base64()

        player_animation_library["blender_rig_version"] = RIG_VERSION

        print("Saving json...")
        emote_save_folder = Path(action.emote.emote_save_path)
        emote_save_folder.mkdir(parents=True, exist_ok=True)
        emote_path = emote_save_folder / f"{action.name}.json"
        emote_path.write_text(json.dumps(emote, ensure_ascii=False, indent=4), encoding="utf-8")
    finally:
        scene.frame_set(preview_frame)
        _restore_pose_transforms(rig_object, pose_snapshot)

    print("Emote has been exported successfuly!")


if __name__ == "__main__":
    export_active_action()
