import base64
import json
import math
import os
import re
import struct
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


_DIRECTION_NAMES = ("down", "up", "north", "south", "west", "east")
_AXIS_NAMES = ("x", "y", "z")
_EASING_IDS = {
    "linear": 0,
    "constant": 1,
    "easeinsine": 6,
    "easeoutsine": 7,
    "easeinoutsine": 8,
    "easeincubic": 9,
    "easeoutcubic": 10,
    "easeinoutcubic": 11,
    "easeinquad": 12,
    "easeoutquad": 13,
    "easeinoutquad": 14,
    "easeinquart": 15,
    "easeoutquart": 16,
    "easeinoutquart": 17,
    "easeinquint": 18,
    "easeoutquint": 19,
    "easeinoutquint": 20,
    "easeinexpo": 21,
    "easeoutexpo": 22,
    "easeinoutexpo": 23,
    "easeincirc": 24,
    "easeoutcirc": 25,
    "easeinoutcirc": 26,
    "easeinback": 27,
    "easeoutback": 28,
    "easeinoutback": 29,
    "easeinelastic": 30,
    "easeoutelastic": 31,
    "easeinoutelastic": 32,
    "easeinbounce": 33,
    "easeoutbounce": 34,
    "easeinoutbounce": 35,
    "catmullrom": 36,
    "step": 37,
    "bezier": 38,
}
_CAMEL_RE = re.compile(r"([A-Z])")
_MOLANG_TOKEN_RE = re.compile(
    r"'[^']*'"
    r"|\.[A-Za-z_][A-Za-z0-9_]*"
    r"|(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?"
    r"|[A-Za-z_][A-Za-z0-9_]*"
    r"|&&|\|\||==|!=|<=|>=|\?\?|->"
    r"|[+\-*/<>=!(\[{;?),:\]}]"
)


def _varint_size(value):
    v = int(value) & 0xFFFFFFFF
    if v < (1 << 7):
        return 1
    if v < (1 << 14):
        return 2
    if v < (1 << 21):
        return 3
    if v < (1 << 28):
        return 4
    return 5


def _protocol_string_size(text):
    if text is None:
        return 1
    raw_len = len(str(text).encode("utf-8"))
    return _varint_size(raw_len) + raw_len


def _f32(value):
    return struct.unpack("<f", struct.pack("<f", float(value)))[0]


def _canonical_bone_name(name):
    return _CAMEL_RE.sub(r"_\1", str(name)).lower()


def _norm_easing(value, default="linear"):
    if not isinstance(value, str) or not value:
        return default
    return value.strip().lower()


def _is_numeric_constant(val):
    if isinstance(val, bool):
        return False
    if isinstance(val, (int, float)):
        return math.isfinite(float(val))
    if isinstance(val, str):
        try:
            return math.isfinite(float(val.strip()))
        except ValueError:
            return False
    return False


def _is_channel_value_enabled(val):
    if not isinstance(val, str):
        return True
    return val.strip().rstrip(";").strip().lower() not in ("pal.disabled", "pal.skip")


def _molang_expr_list_size(expr_str):
    """Estimate `ExprBytesUtils.writeExpressions` byte size for a MoLang string."""
    size = 1  # VarInt list size (1 expression)
    prev_kind = "START"
    for match in _MOLANG_TOKEN_RE.finditer(str(expr_str)):
        tok = match.group(0)
        if tok.startswith("'"):
            size += 1 + _protocol_string_size(tok[1:-1])
            prev_kind = "LIT"
        elif tok.startswith("."):
            size += 1 + _protocol_string_size(tok[1:])
            prev_kind = "PROP"
        elif tok[0].isdigit():
            size += 5  # FloatExpression: 1B tag + 4B float
            prev_kind = "LIT"
        elif tok[0].isalpha() or tok[0] == "_":
            size += 1 + _protocol_string_size(tok)
            prev_kind = "IDENT"
        elif tok == "(":
            if prev_kind in ("IDENT", "PROP", ")", "]"):
                size += 2  # CallExpression: 1B tag + 1B arg count
            prev_kind = "OP"
        elif tok == "[":
            size += 1  # ArrayAccessExpression tag
            prev_kind = "OP"
        elif tok == "{":
            size += 2  # ExecutionScopeExpression tag + 1B count
            prev_kind = "OP"
        elif tok == ";":
            size += 2
            prev_kind = "OP"
        elif tok == "?":
            size += 1  # TernaryConditionalExpression tag
            prev_kind = "OP"
        elif tok in (")", "]"):
            prev_kind = tok
        elif tok in (",", ":", "}"):
            prev_kind = "OP"
        else:
            size += 2  # Binary/Unary expression: 1B tag + 1B op enum
            prev_kind = "OP"
    return size


def _extract_bedrock_vector(kf):
    if isinstance(kf, list):
        return kf
    if isinstance(kf, (int, float, bool, str)):
        return [kf, 0, 0]
    if isinstance(kf, dict):
        if "vector" in kf:
            return kf["vector"]
        if "pre" in kf:
            return _extract_bedrock_vector(kf["pre"])
        if "post" in kf:
            return _extract_bedrock_vector(kf["post"])
    return [0, 0, 0]


def _parse_float(raw, default=0.0):
    try:
        return float(raw)
    except (TypeError, ValueError):
        return default


def _extract_channel_entries(channel_elem):
    if channel_elem is None:
        return []
    if isinstance(channel_elem, (int, float, bool, str)):
        channel_elem = [channel_elem, channel_elem, channel_elem]
    if isinstance(channel_elem, list):
        return [(0.0, channel_elem)]
    if not isinstance(channel_elem, dict):
        return []
    if "vector" in channel_elem:
        return [(0.0, channel_elem)]
    if "value" in channel_elem:
        entry = {k: v for k, v in channel_elem.items() if k != "value"}
        entry["vector"] = [channel_elem["value"], 0, 0]
        return [(0.0, entry)]

    entries = []
    for k, v in channel_elem.items():
        ts = _parse_float(k, 0.0)
        if isinstance(v, dict):
            if "value" in v:
                entry = {ek: ev for ek, ev in v.items() if ek != "value"}
                entry["vector"] = [v["value"], 0, 0]
                entries.append((ts, entry))
            elif "vector" not in v:
                if "pre" in v:
                    pre_vec = _extract_bedrock_vector(v["pre"])
                    pre_ts = ts if ts == 0.0 else _f32(_f32(ts) - _f32(0.001))
                    if "easing" in v:
                        pre_obj = {"vector": pre_vec, "easing": v["easing"]}
                        if "easingArgs" in v:
                            pre_obj["easingArgs"] = v["easingArgs"]
                        entries.append((pre_ts, pre_obj))
                    else:
                        entries.append((pre_ts, pre_vec))
                if "post" in v:
                    post_vec = _extract_bedrock_vector(v["post"])
                    if "lerp_mode" in v:
                        entries.append((ts, {"vector": post_vec, "easing": v["lerp_mode"]}))
                    else:
                        entries.append((ts, post_vec))
            else:
                entries.append((ts, v))
        else:
            entries.append((ts, v))
    return entries


def _add_args_for_keyframes(frames):
    """Mirror `AnimationLoader.addArgsForKeyframes` easing/arg propagation."""
    if not frames:
        return frames
    if len(frames) == 1:
        if frames[0]["easing"] != "linear":
            frames[0]["easing"] = "linear"
            frames[0]["args"] = []
        return frames

    for i, frame in enumerate(frames):
        easing = frame["easing"]
        if easing == "catmullrom":
            start_val = frames[0]["val"] if i == 0 else frames[i - 1]["val"]
            p0 = start_val if i < 2 else frames[i - 2]["val"]
            p1 = frames[-1]["val"] if i + 1 >= len(frames) else frames[i + 1]["val"]
            frame["args"] = [p0, p1]
        elif easing == "bezier" and len(frame["args"]) >= 4:
            args = frame["args"]
            left_val, left_time, right_val, right_time = args[0], args[1], args[2], args[3]
            new_args = [left_val, left_time]
            if len(args) > 4:
                new_args.extend((args[4], args[5]))
            frame["args"] = new_args
            if i + 1 < len(frames):
                nxt = frames[i + 1]
                if nxt["easing"] != "bezier":
                    nxt["easing"] = "bezier"
                    nxt["args"] = [0.0, 0.0, right_val, right_time]
                else:
                    nxt["args"].extend((right_val, right_time))
    return frames


def _build_bone_channels(bone_obj):
    """Return 10 channel lists `[rot_x, rot_y, rot_z, pos_x, pos_y, pos_z, scale_x, scale_y, scale_z, bend]`."""
    channels = []
    for channel_name in ("rotation", "position", "scale", "bend"):
        entries = _extract_channel_entries(bone_obj.get(channel_name))
        if not entries:
            axis_count = 1 if channel_name == "bend" else 3
            channels.extend([] for _ in range(axis_count))
            continue

        prev_times = [_f32(0.0), _f32(0.0), _f32(0.0)]
        axis_frames = [[], [], []]
        for cur_time, elem in entries:
            cur_t = _f32(cur_time)
            if isinstance(elem, dict):
                vec = elem.get("vector")
                entry_obj = elem
            else:
                vec = elem
                entry_obj = None
            base_easing = _norm_easing(entry_obj.get("easing") if entry_obj else None)
            base_args = list(entry_obj.get("easingArgs") or []) if entry_obj else []

            for idx, axis in ((0, "X"), (1, "Y"), (2, "Z")):
                val = vec[idx] if isinstance(vec, list) and idx < len(vec) else 0
                if not _is_channel_value_enabled(val):
                    continue
                length = _f32(_f32(cur_t - prev_times[idx]) * _f32(20.0))
                prev_times[idx] = cur_t
                ax_easing = _norm_easing(entry_obj.get(f"easing{axis}"), default=base_easing) if entry_obj else base_easing
                ax_args = list(entry_obj.get(f"easingArgs{axis}", base_args)) if entry_obj else list(base_args)
                axis_frames[idx].append({"length": length, "val": val, "easing": ax_easing, "args": ax_args})

        if channel_name == "bend":
            channels.append(_add_args_for_keyframes(axis_frames[0]))
        else:
            for idx in range(3):
                channels.append(_add_args_for_keyframes(axis_frames[idx]))
    return channels


def _estimate_keyframe_list_size(frames):
    size = _varint_size(len(frames))
    for frame in frames:
        is_const = _is_numeric_constant(frame["val"])
        args = frame["args"]
        has_args = len(args) > 0
        length = frame["length"]
        flags = (
            (1 if is_const else 0)
            | (2 if has_args else 0)
            | (4 if length == 0.0 else (8 if length == 1.0 else 0))
        )
        easing_id = _EASING_IDS.get(frame["easing"], 0)
        size += _varint_size((easing_id << 4) | flags)
        size += 4 if is_const else _molang_expr_list_size(frame["val"])
        if (flags & (4 | 8)) == 0:
            size += 4
        if has_args:
            size += _varint_size(len(args))
            for arg in args:
                size += 6 if _is_numeric_constant(arg) else _molang_expr_list_size(arg)
    return size


def _estimate_block_element_size(element):
    has_from = "from" in element
    has_to = "to" in element
    has_rot = "rotation" in element
    has_shade = "shade_direction_override" in element
    light = max(0, min(15, int(element.get("light_emission", 0) or 0)))

    flags = (1 if has_from else 0) | (2 if has_to else 0) | (4 if has_rot else 0) | (8 if has_shade else 0) | (light << 4)
    size = _varint_size(flags)
    if has_from:
        size += 12
    if has_to:
        size += 12
    if has_shade:
        size += 1

    faces = element.get("faces") or {}
    faces_bitmask = 0
    for d, name in enumerate(_DIRECTION_NAMES):
        if name in faces:
            faces_bitmask |= 1 << d
    size += _varint_size(faces_bitmask)

    for d, name in enumerate(_DIRECTION_NAMES):
        if (faces_bitmask & (1 << d)) == 0:
            continue
        face = faces[name]
        has_tex = "texture" in face
        has_uv = "uv" in face
        tint = int(face.get("tintindex", -1))
        has_tint = tint != -1
        cull = face.get("cullface")
        cull_dir = _DIRECTION_NAMES.index(cull) if cull in _DIRECTION_NAMES else 7
        has_face_rot = "rotation" in face
        face_flags = (
            (1 if has_tex else 0)
            | (2 if has_uv else 0)
            | (4 if has_tint else 0)
            | ((cull_dir & 0x7) << 3)
            | (64 if has_face_rot else 0)
        )
        size += _varint_size(face_flags)
        if has_tex:
            size += _protocol_string_size(face["texture"])
        if has_tint:
            size += _varint_size(tint)
        if has_uv:
            size += 16
        if has_face_rot:
            size += _varint_size(int(face["rotation"]))

    if has_rot:
        rot = element["rotation"]
        size += 12  # origin vec3f
        size += 1   # rotFlags
        is_euler = "axis" not in rot and "angle" not in rot
        size += 12 if is_euler else 5
    return size


def _estimate_model_size(model_dict):
    size = _varint_size(len(model_dict))
    for bone_name, entry in model_dict.items():
        size += _protocol_string_size(_canonical_bone_name(bone_name))
        size += 12  # pivot vec3f
        size += 1   # boneFlags (0..15)
        tex = entry.get("texture")
        if tex:
            b64 = tex.split(",", 1)[1] if isinstance(tex, str) and tex.startswith("data:") else tex
            raw_len = len(base64.b64decode(b64)) if isinstance(b64, str) else len(b64)
            # PAL re-encodes PNG to lossless JXL (smaller except ~64B overhead on tiny textures).
            tex_wire_len = raw_len + 64
            size += _varint_size(tex_wire_len) + tex_wire_len
        elements = entry.get("elements")
        if elements is not None:
            size += _varint_size(len(elements))
            size += sum(_estimate_block_element_size(el) for el in elements)
        parent = entry.get("parent")
        if parent:
            size += _protocol_string_size(parent)
    return size


def _estimate_event_keyframes_size(animation):
    sounds = animation.get("sound_effects") or {}
    particles = animation.get("particle_effects") or {}
    timeline = animation.get("timeline") or {}

    size = _varint_size(len(sounds))
    for v in sounds.values():
        effect = v.get("effect", "") if isinstance(v, dict) else ""
        size += 4 + _protocol_string_size(effect)

    size += _varint_size(len(particles))
    for v in particles.values():
        if isinstance(v, dict):
            effect = v.get("effect", "")
            locator = v.get("locator", "")
            script = v.get("pre_effect_script", "")
        else:
            effect = locator = script = ""
        size += 4 + _protocol_string_size(effect) + _protocol_string_size(locator) + _protocol_string_size(script)

    size += _varint_size(len(timeline))
    for v in timeline.values():
        instr = str(v) if isinstance(v, list) else (v if isinstance(v, str) else "")
        size += 4 + _protocol_string_size(instr)
    return size


def estimate_network_packet_size(animation):
    """Estimate `PacketTask.STREAM` `EmotePacket` wire size (excludes `iconData` and header metadata)."""
    # EmotePacket header (6B) + PlayerDataPacket v1 (23B) + NewAnimPacket header & tick (10B)
    size = 6 + 23 + 10

    loop_val = animation.get("loop")
    has_loop_tick = "loopTick" in animation or loop_val is True or (isinstance(loop_val, str) and loop_val.strip().lower() == "true")
    pal = animation.get("player_animation_library") or {}
    begin_tick = pal.get("beginTick")
    end_tick = pal.get("endTick")
    has_begin_tick = isinstance(begin_tick, (int, float)) and not isinstance(begin_tick, bool) and math.isfinite(float(begin_tick))
    has_end_tick = isinstance(end_tick, (int, float)) and not isinstance(end_tick, bool) and math.isfinite(float(end_tick))

    # AnimationBinaryV6 header: flags (1B) + length (4B) + optional floats + UUID (16B)
    size += 1 + 4 + (4 if has_loop_tick else 0) + (4 if has_begin_tick else 0) + (4 if has_end_tick else 0) + 16

    bones = animation.get("bones") or {}
    size += _varint_size(len(bones))
    for bone_name, bone_obj in bones.items():
        size += _protocol_string_size(_canonical_bone_name(bone_name))
        channels = _build_bone_channels(bone_obj if isinstance(bone_obj, dict) else {})
        presence_flags = 0
        channel_sizes = 0
        for ch_idx, frames in enumerate(channels):
            if frames:
                presence_flags |= 1 << ch_idx
                channel_sizes += _estimate_keyframe_list_size(frames)
        size += _varint_size(presence_flags) + channel_sizes

    size += _estimate_event_keyframes_size(animation)
    size += _estimate_model_size(animation.get("model") or {})

    parents = animation.get("parents") or {}
    size += _varint_size(len(parents))
    for child, parent in parents.items():
        size += _protocol_string_size(_canonical_bone_name(child))
        size += _protocol_string_size(_canonical_bone_name(parent))
    return size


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

        animation = emote["animations"][action.name]
        emote_size = estimate_network_packet_size(animation)
        sound_wire_size = 0

        if action.emote.include_sound:
            sound_frame_start = int(action.frame_start) if action.use_frame_range else 0
            sound_path = emote_path.with_suffix(".opus")
            max_sound_bytes = export_sound.SOUND_SIZE_LIMIT - emote_size
            if max_sound_bytes <= 6:
                editor = scene.sequence_editor
                has_sound = editor is not None and any(
                    s.type == 'SOUND' and not s.mute and s.sound is not None and not editor.channels[s.channel].mute
                    for s in editor.strips_all
                )
                if has_sound:
                    raise RuntimeError(
                        f"Emote network data ({emote_size // 1000} KB) leaves no room for sound under the 1 MB packet limit."
                    )
            else:
                loop_start = animation.get("loopTick", 0) if animation["loop"] is True else None
                sound_wire_size = int(export_sound.save_scene_sound(
                    scene, sound_frame_start, sound_path, max_sound_bytes, loop_start
                ) or 0)

        print("Saving json...")
        emote_path.write_text(emote_json, encoding="utf-8")

        if hasattr(action.emote, "last_export_emote_bytes"):
            action.emote.last_export_emote_bytes = int(emote_size)
            action.emote.last_export_sound_bytes = int(sound_wire_size)
            action.emote.last_export_network_limit = int(export_sound.NETWORK_PACKET_LIMIT)

        total_wire_size = emote_size + sound_wire_size
        print(f"Network packet size: {total_wire_size} / {export_sound.NETWORK_PACKET_LIMIT} B")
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
