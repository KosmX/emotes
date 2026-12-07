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


def _find_custom_pivot_bones(rig_object, known_bone_names, excluded_bones=None):
    excluded = excluded_bones or set()
    return [
        bone.name for bone in rig_object.data.bones
        if bone.name not in known_bone_names
        and bone.name not in IK_HELPER_BONES
        and bone.name not in excluded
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


def _emote_save_path(action, override_save_path=None):
    """The .json file to write: the save path itself if it names a .json file, else `<action name>.json` inside it."""
    raw_path = override_save_path if override_save_path is not None else action.emote.emote_save_path
    save_path = Path(bpy.path.abspath(str(raw_path)))
    if save_path.suffix.lower() == ".json":
        return save_path
    return save_path / f"{action.name}.json"


_JSON_PRIMITIVES = (type(None), bool, int, float, str)


def _is_primitive_list(value):
    return isinstance(value, list) and all(isinstance(v, _JSON_PRIMITIVES) for v in value)


def _is_compact_model_dict(value):
    if not isinstance(value, dict) or "pivot" not in value:
        return False
    if not set(value.keys()) <= {"pivot", "parent"}:
        return False
    return all(isinstance(v, _JSON_PRIMITIVES) or _is_primitive_list(v) for v in value.values())


def _format_json(value, level=0, indent="    ", parent_key=None):
    if isinstance(value, _JSON_PRIMITIVES):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, list):
        if not value:
            return "[]"
        if parent_key in ("elements", "bages"):
            pad = indent * (level + 1)
            seps = (",", ":") if parent_key == "elements" else (", ", ": ")
            lines = [f"{pad}{json.dumps(item, ensure_ascii=False, separators=seps)}" for item in value]
            return "[\n" + ",\n".join(lines) + f"\n{indent * level}]"
        if _is_primitive_list(value):
            return json.dumps(value, ensure_ascii=False)
        pad = indent * (level + 1)
        lines = [f"{pad}{_format_json(item, level + 1, indent)}" for item in value]
        return "[\n" + ",\n".join(lines) + f"\n{indent * level}]"
    if isinstance(value, dict):
        if not value:
            return "{}"
        if _is_compact_model_dict(value):
            return json.dumps(value, ensure_ascii=False)
        pad = indent * (level + 1)
        lines = []
        for k, v in value.items():
            key_str = str(k)
            formatted_val = _format_json(v, level + 1, indent, parent_key=key_str)
            lines.append(f"{pad}{json.dumps(key_str, ensure_ascii=False)}: {formatted_val}")
        return "{\n" + ",\n".join(lines) + f"\n{indent * level}" + "}"
    return json.dumps(value, ensure_ascii=False)


def format_emote_json(emote):
    """Serialize emote JSON with 4-space indent, single-line vectors/pivots, and compact model entries."""
    return _format_json(emote, level=0, indent="    ")


def _resolve_rig_object():
    active = bpy.context.active_object
    if active is not None and active.type == 'ARMATURE' and active.animation_data is not None and active.animation_data.action is not None:
        return active
    rig = bpy.data.objects.get("export_armature")
    if rig is not None and rig.type == 'ARMATURE':
        return rig
    return active


def export_active_action(override_save_path=None):
    rig_object = _resolve_rig_object()
    if rig_object is None or rig_object.animation_data is None or rig_object.animation_data.action is None:
        raise RuntimeError("Select the rig object with the action you want to export first.")

    prev_active = bpy.context.view_layer.objects.active
    prev_active_mode = prev_active.mode if prev_active is not None else None
    switched_active = prev_active is not rig_object

    if switched_active:
        if prev_active is not None and prev_active.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        bpy.context.view_layer.objects.active = rig_object

    try:
        action = rig_object.animation_data.action
        scene = bpy.context.scene

        collect_animation_data = bpy.data.texts["collect_animation_data.py"].as_module().collect_animation_data
        set_up_bedrock = bpy.data.texts["set_up_bedrock.py"].as_module()
        export_sound = bpy.data.texts["export_sound.py"].as_module()
        cm_text = bpy.data.texts.get("custom_models.py")
        custom_models = cm_text.as_module() if cm_text is not None else None
        create_emote = set_up_bedrock.create_emote

        known_bone_names = set(EXPORT_BONES) | set(set_up_bedrock.DEFAULT_BONES) | {"settings"}
        excluded_model_bones = custom_models.get_excluded_model_bones(rig_object, action) if custom_models else set()
        if custom_models is not None:
            custom_models.sync_model_visibility(rig_object, action)
        export_bones = list(EXPORT_BONES)
        export_bones.extend(_find_custom_pivot_bones(rig_object, known_bone_names, excluded_model_bones))

        constant_model_bones = custom_models.get_constant_model_bones(rig_object, action) if custom_models else set()
        bones_to_collect = [b for b in export_bones if b not in constant_model_bones]

        print(f"Exporting {action.name}.json!")
        preview_frame = scene.frame_current
        pose_snapshot = _snapshot_pose(rig_object)
        try:
            scene.frame_set(0)

            animation_data, work_action, molang_modifiers = collect_animation_data(rig_object, bones_to_collect)
            emote = create_emote(rig_object, export_bones, animation_data, molang_modifiers=molang_modifiers)

            bpy.data.actions.remove(work_action)
        finally:
            scene.frame_set(preview_frame)
            _restore_pose(rig_object, pose_snapshot)

        player_animation_library = emote["animations"][action.name]["player_animation_library"]

        if action.emote.make_icon:
            print("Rendering icon...")
            player_animation_library["iconData"] = _render_icon_base64()

        player_animation_library["blender_rig_version"] = RIG_VERSION
        emote_json = format_emote_json(emote)

        emote_path = _emote_save_path(action, override_save_path=override_save_path)
        emote_path.parent.mkdir(parents=True, exist_ok=True)

        if action.emote.include_sound:
            sound_frame_start = int(action.frame_start) if action.use_frame_range else 0
            sound_path = emote_path.with_suffix(".opus")
            # The JSON is bigger than what the mod actually sends, so this errs on the safe side.
            emote_size = len(emote_json.encode("utf-8"))
            max_sound_bytes = export_sound.SOUND_SIZE_LIMIT - emote_size
            if max_sound_bytes <= 0:
                editor = scene.sequence_editor
                has_sound = editor is not None and any(
                    s.type == 'SOUND' and not s.mute and s.sound is not None and not editor.channels[s.channel].mute
                    for s in editor.strips_all
                )
                if has_sound:
                    raise RuntimeError(
                        f"Emote JSON ({emote_size // 1000} KB) leaves no room for sound under the 1 MB packet limit."
                    )
            else:
                animation = emote["animations"][action.name]
                loop_start = animation.get("loopTick", 0) if animation["loop"] is True else None
                export_sound.save_scene_sound(
                    scene, sound_frame_start, sound_path, max_sound_bytes, loop_start
                )

        print("Saving json...")
        emote_path.write_text(emote_json, encoding="utf-8")

        print("Emote has been exported successfuly!")
        return emote_path
    finally:
        if switched_active:
            if rig_object.mode != 'OBJECT':
                bpy.ops.object.mode_set(mode='OBJECT')
            bpy.context.view_layer.objects.active = prev_active
            if prev_active is not None and prev_active_mode and prev_active_mode != 'OBJECT':
                try:
                    bpy.ops.object.mode_set(mode=prev_active_mode)
                except Exception:
                    pass


if __name__ == "__main__":
    export_active_action()
