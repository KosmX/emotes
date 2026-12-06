import base64
import json
import os
import tempfile
from pathlib import Path

import bpy

RIG_VERSION = "3.0"

EXPORT_BONES = [
    "body", "body_control",
    "head",
    "left_arm", "right_arm",
    "left_leg", "right_leg",
    "waist", "torso", "torso_bend", "cape",
    "left_item", "right_item",
]

IK_HELPER_BONES = {
    "left_arm_ik_goal", "leftArm_ik_pole",
    "right_arm_ik_goal", "rightArm_ik_pole",
    "left_leg_ik_goal", "leftLeg_ik_pole",
    "right_leg_ik_goal", "rightLeg_ik_pole",
    "head_goal",
}


def _find_custom_pivot_bones(rig_object, known_bone_names):
    return [
        bone.name for bone in rig_object.data.bones
        if bone.name not in known_bone_names
        and bone.name not in IK_HELPER_BONES
        and "_vanilla" not in bone.name
    ]


_POSE_TRANSFORM_PROPS = ("location", "rotation_quaternion", "rotation_euler", "rotation_axis_angle", "scale")


def _snapshot_pose(rig_object):
    snapshot = {}
    for bone in rig_object.pose.bones:
        custom_props = {}
        for key in bone.keys():
            value = bone[key]
            if hasattr(value, "to_list"):
                custom_props[key] = value.to_list()
            elif isinstance(value, (int, float, bool, str)):
                custom_props[key] = value
        snapshot[bone.name] = (
            {prop: tuple(getattr(bone, prop)) for prop in _POSE_TRANSFORM_PROPS},
            custom_props,
        )
    return snapshot


def _restore_pose(rig_object, snapshot):
    for bone in rig_object.pose.bones:
        saved = snapshot.get(bone.name)
        if saved is None:
            continue
        transforms, custom_props = saved
        for prop, value in transforms.items():
            setattr(bone, prop, value)
        for key, value in custom_props.items():
            bone[key] = value


def _render_icon_base64():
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


def _emote_save_path(action):
    """The .json file to write: the save path itself if it names a .json file, else `<action name>.json` inside it."""
    save_path = Path(bpy.path.abspath(action.emote.emote_save_path))
    if save_path.suffix.lower() == ".json":
        return save_path
    return save_path / f"{action.name}.json"


def export_active_action():
    rig_object = bpy.context.active_object
    if rig_object is None or rig_object.animation_data is None or rig_object.animation_data.action is None:
        raise RuntimeError("Select the rig object with the action you want to export first.")

    action = rig_object.animation_data.action
    scene = bpy.context.scene

    collect_animation_data = bpy.data.texts["collect_animation_data.py"].as_module().collect_animation_data
    set_up_bedrock = bpy.data.texts["set_up_bedrock.py"].as_module()
    export_sound = bpy.data.texts["export_sound.py"].as_module()
    create_emote = set_up_bedrock.create_emote

    known_bone_names = set(EXPORT_BONES) | set(set_up_bedrock.DEFAULT_BONES) | {"settings"}
    export_bones = list(EXPORT_BONES)
    export_bones.extend(_find_custom_pivot_bones(rig_object, known_bone_names))

    print(f"Exporting {action.name}.json!")
    preview_frame = scene.frame_current
    pose_snapshot = _snapshot_pose(rig_object)
    try:
        scene.frame_set(0)

        animation_data, work_action = collect_animation_data(rig_object, export_bones)
        emote = create_emote(rig_object, export_bones, animation_data)

        bpy.data.actions.remove(work_action)
    finally:
        scene.frame_set(preview_frame)
        _restore_pose(rig_object, pose_snapshot)

    player_animation_library = emote["animations"][action.name]["player_animation_library"]

    if action.emote.make_icon:
        print("Rendering icon...")
        player_animation_library["iconData"] = _render_icon_base64()

    player_animation_library["blender_rig_version"] = RIG_VERSION

    emote_path = _emote_save_path(action)
    emote_path.parent.mkdir(parents=True, exist_ok=True)

    if action.emote.include_sound:
        sound_frame_start = int(action.frame_start) if action.use_frame_range else 0
        sound_path = emote_path.with_suffix(".opus")
        # The JSON is bigger than what the mod actually sends, so this errs on the safe side.
        emote_size = len(json.dumps(emote, ensure_ascii=False, indent=4).encode("utf-8"))
        animation = emote["animations"][action.name]
        loop_start = animation.get("loopTick", 0) if animation["loop"] is True else None
        export_sound.save_scene_sound(
            scene, sound_frame_start, sound_path, export_sound.SOUND_SIZE_LIMIT - emote_size, loop_start
        )

    print("Saving json...")
    emote_path.write_text(json.dumps(emote, ensure_ascii=False, indent=4), encoding="utf-8")

    print("Emote has been exported successfuly!")


if __name__ == "__main__":
    export_active_action()
