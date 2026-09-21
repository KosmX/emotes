"""Exports the active object's active action as a Bedrock/GeckoLib emote JSON."""

import base64
import json
import os
import tempfile
from pathlib import Path

import bpy

RIG_VERSION = "2.2"

EXPORT_BONES = [
    "body", "body_control",
    "head",
    "left_arm", "right_arm",
    "left_leg", "right_leg",
    "waist", "torso", "cape",
    "left_item", "right_item",
]

# IK goal/pole bones - not part of the exported skeleton.
IK_HELPER_BONES = {
    "left_arm_ik_goal", "leftArm_ik_pole",
    "right_arm_ik_goal", "rightArm_ik_pole",
    "left_leg_ik_goal", "leftLeg_ik_pole",
    "right_leg_ik_goal", "rightLeg_ik_pole",
    "head_goal",
}


def _find_custom_pivot_bones(rig_object, known_bone_names):
    """Bones the artist added to the rig (e.g. an accessory bone) beyond the base skeleton."""
    return [
        bone.name for bone in rig_object.data.bones
        if bone.name not in known_bone_names
        and bone.name not in IK_HELPER_BONES
        and "_vanilla" not in bone.name
    ]


_POSE_TRANSFORM_PROPS = ("location", "rotation_quaternion", "rotation_euler", "rotation_axis_angle", "scale")


def _snapshot_pose_transforms(rig_object):
    """Capture every pose bone's raw transform so it can be restored after export."""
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

    collect_animation_data = bpy.data.texts["collect_animation_data.py"].as_module().collect_animation_data
    set_up_bedrock = bpy.data.texts["set_up_bedrock.py"].as_module()
    create_emote = set_up_bedrock.create_emote

    known_bone_names = set(EXPORT_BONES) | set(set_up_bedrock.DEFAULT_BONES) | {"settings"}
    export_bones = list(EXPORT_BONES)
    export_bones.extend(_find_custom_pivot_bones(rig_object, known_bone_names))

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
