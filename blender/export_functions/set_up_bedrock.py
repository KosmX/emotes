import math
import os
import time
import uuid

import bpy
from mathutils import Vector

DEFAULT_BONES = [
    "body", "head", "left_arm", "left_leg", "right_arm",
    "right_leg", "torso", "left_arm_bend", "left_leg_bend",
    "right_arm_bend", "right_leg_bend", "right_item",
    "left_item", "cape", "cape_bend",
]

BENDABLE_BONES = {
    "left_arm", "left_leg", "right_arm", "right_leg", "torso", "cape",
}


def uuid7():
    """TODO: replace this with uuid.uuid7 when blender updates to Python 3.14+."""
    rand = os.urandom(10)
    uuid_bytes = (
        int(time.time() * 1000).to_bytes(6, "big")
        + bytes([0x70 | (rand[0] & 0x0F), rand[1]])
        + bytes([0x80 | (rand[2] & 0x3F)])
        + rand[3:10]
    )
    return str(uuid.UUID(bytes=uuid_bytes))


def rgb_to_hex(color):
    r = round(color[0] * 255)
    g = round(color[1] * 255)
    b = round(color[2] * 255)
    return f"#{r:02X}{g:02X}{b:02X}"


def get_bone_axis_difference(rig_object, bone_name, mode):
    """
    return a list of pairs (blockench_axis, sign)
    blockbench_axis - index of a blockbench axis that is colinear to a blender one
    sign - -1 if it's oriented opposite to the blender axis
    (0=X, 1=Y, 2=Z)
    """
    prev_mode = rig_object.mode
    bpy.ops.object.mode_set(mode='EDIT')
    edit_bone = rig_object.data.edit_bones[bone_name + "_bend" * (mode == 'bend')]
    bone_axes = [
        edit_bone.x_axis,
        edit_bone.y_axis,
        edit_bone.z_axis,
    ]
    blockbench_axes = [
        Vector((1, 0, 0)),
        Vector((0, 0, 1)),
        Vector((0, 1, 0)),
    ]
    if mode == "rotation":
        blockbench_axes = [
            Vector((1, 0, 0)),
            Vector((0, 0, -1)),
            Vector((0, 1, 0)),
        ]
    result = [(0, 0), (0, 0), (0, 0)]
    for boi in 0, 1, 2:
        best_axis = None
        best_dot = 0
        for bli in 0, 1, 2:
            dot = bone_axes[boi].dot(blockbench_axes[bli])
            if abs(dot) > abs(best_dot):
                best_dot = dot
                best_axis = bli
        result[boi] = (best_axis, best_dot)
        if mode == "scale":
            result[boi] = (best_axis, abs(best_dot))
    bpy.ops.object.mode_set(mode=prev_mode)
    return result


def fcurves_to_mode_dict(fcurves, is_bend=False):
    """Write 3 fcurves as a json object"""
    def build_frame_map(fcurve):
        if fcurve is None:
            return {}
        return {round(kf.co.x, 6): kf for kf in fcurve.keyframe_points}

    scene = bpy.context.scene
    framerate = scene.render.fps / scene.render.fps_base

    maps = [build_frame_map(fc) for fc in fcurves]
    all_frames = set()
    for m in maps:
        all_frames |= set(m.keys())

    result = {}
    for frame in sorted(all_frames):
        time = round(frame / framerate, 3)
        if not is_bend:
            result[time] = {
                "vector": [
                    maps[0].get(frame, "pal.disabled"),
                    maps[1].get(frame, "pal.disabled"),
                    maps[2].get(frame, "pal.disabled"),
                ]
            }
        else:
            if maps[0].get(frame, "pal.disabled") == "pal.disabled":
                continue

            result[time] = {
                "vector": [
                    maps[0].get(frame),
                    "pal.disabled",
                    "pal.disabled",
                ]
            }
    return result


def get_bezier_args(keyframe, mode, multiplier, flat_left=False):
    """Return Bedrock's `[handle_left_y, handle_left_x, handle_right_y, handle_right_x]`
    easing args for a Bezier keyframe.

    `flat_left` zeroes the left handle's height, for the first keyframe of a channel: the game draws a
    Bezier from the start of the animation to it, which would bulge instead of holding the first value.
    """
    scene = bpy.context.scene
    framerate = scene.render.fps / scene.render.fps_base

    handle_left_y = 0 if flat_left else (keyframe.handle_left.y - keyframe.co.y) * multiplier
    handle_left_x = (keyframe.handle_left.x - keyframe.co.x) / framerate
    handle_right_y = (keyframe.handle_right.y - keyframe.co.y) * multiplier
    handle_right_x = (keyframe.handle_right.x - keyframe.co.x) / framerate

    if mode == "position":
        handle_left_y *= 4
        handle_right_y *= 4
    # The game converts rotation handles from degrees, but takes bend handles as radians as they are
    # (bend values themselves are still in degrees).
    if mode == "rotation":
        handle_left_y = math.degrees(handle_left_y)
        handle_right_y = math.degrees(handle_right_y)

    return [round(x, 6) for x in (handle_left_y, handle_left_x, handle_right_y, handle_right_x)]


def get_easingArgs(keyframe, mode, multiplier):
    """Return the Bedrock `easingArgs` value for one keyframe's interpolation, or None.

    Elastic isn't handled here: the game's formula can't match Blender's, so `collect_animation_data`
    bakes those segments into Beziers instead.
    """
    if keyframe == "pal.disabled":
        return None
    match keyframe.interpolation:
        case "BACK":
            # The game's overshoot is in units of 1.70158 (Blender's default), and Blender scales it up by 1.525 for Ease In Out.
            scale = 1.525 if keyframe.easing == 'EASE_IN_OUT' else 1.0
            return [round(keyframe.back * scale / 1.70158, 6)]
        case "BOUNCE":
            return [0.25]  # Blender's bounce is fixed, the game's bounciness of 0.25 is the same curve
        case _:
            return None


def get_bedrock_easing(keyframe):
    """Map a Blender keyframe's interpolation/easing mode to a Bedrock easing name."""
    if keyframe == "pal.disabled":
        return None

    interpolation = keyframe.interpolation.lower()

    if interpolation in ('linear', 'bezier', 'constant'):
        return interpolation

    direction = keyframe.easing
    if direction == 'AUTO':
        # Blender picks Ease Out for the dynamic types and Ease In for the rest.
        direction = 'EASE_OUT' if interpolation in ('back', 'bounce', 'elastic') else 'EASE_IN'

    if direction == 'EASE_IN_OUT':
        return 'easeinout' + interpolation

    # The game's bounce and elastic curves are mirrored compared to Blender's: its easeIn is Blender's Ease Out.
    if interpolation in ('bounce', 'elastic'):
        direction = 'EASE_IN' if direction == 'EASE_OUT' else 'EASE_OUT'

    return ('easein' if direction == 'EASE_IN' else 'easeout') + interpolation


def type_to_channel(axis_label: str):
    """Map an axis label ("x"/"y"/"z") to its Bedrock vector index."""
    axes_map = {
        "x": 0,
        "y": 1,
        "z": 2,
    }
    return axes_map[axis_label.lower()]


def get_channel_segments(keys, mode, multiplier):
    """Return `{time: (easing, easingArgs)}` for one Blender channel, as Bedrock stores it.

    Blender's interpolation on a keyframe drives the segment *after* it, while Bedrock's easing on a
    keyframe drives the segment *before* it. So each keyframe takes the interpolation of the one preceding
    it (the first one uses its own). The game also turns the segments on both sides of a Bezier keyframe
    into Beziers, so a keyframe is Bezier if the previous one or itself is (the last one can't make a
    segment after it, so its own interpolation doesn't count).

    `keys` is the channel's `[(time, keyframe), ...]` in time order.
    """
    segments = {}
    last = len(keys) - 1
    for i, (time, keyframe) in enumerate(keys):
        source = keys[i - 1][1] if i else keyframe
        easing = get_bedrock_easing(source)
        if easing == 'bezier' or (i < last and keyframe.interpolation == 'BEZIER'):
            # The first keyframe is drawn from the start value, which makes a Bezier bulge unless flattened.
            segments[time] = ('bezier', get_bezier_args(keyframe, mode, multiplier, flat_left=i == 0))
        else:
            segments[time] = (easing, get_easingArgs(source, mode, multiplier))
    return segments


def write_mode(bone_name: str, mode: str, animation_data, rig_object, default_bones, export_bones):
    """Build the Bedrock animation dict for one bone's position/rotation/scale/bend channel."""
    value_precision = rig_object.animation_data.action.emote.value_precision
    if mode == 'bend':
        if bone_name not in BENDABLE_BONES:
            return None

        mode_dict = fcurves_to_mode_dict(animation_data[f"{bone_name}_bend"]["rotation"], is_bend=True)
    else:
        mode_dict = fcurves_to_mode_dict(animation_data[bone_name][mode])

    if len(mode_dict) == 0:
        return None

    bone_axis_difference = get_bone_axis_difference(rig_object, bone_name, mode)
    bb_channel = [bone_axis_difference[c][0] for c in [0, 1, 2]]
    sign = [bone_axis_difference[c][1] for c in [0, 1, 2]]

    # Easings per Bedrock axis, since the Blender channels may be shuffled onto other axes.
    segments = [{}, {}, {}]
    for channel in 0, 1, 2:
        keys = [(time, mode_dict[time]["vector"][channel]) for time in mode_dict
                if mode_dict[time]["vector"][channel] != "pal.disabled"]
        segments[bb_channel[channel]] = get_channel_segments(keys, mode, round(sign[channel]))

    for time in mode_dict:
        keyframes = mode_dict[time]["vector"]

        vector = ["pal.disabled"] * 3
        for channel in 0, 1, 2:
            if keyframes[channel] == "pal.disabled":
                continue
            value = keyframes[channel].co.y
            if mode == "position":
                value *= 4
            if mode in ["rotation", 'bend']:
                value = math.degrees(value)
            vector[bb_channel[channel]] = round(value * sign[channel], value_precision)

        final_easings = {}
        for index, axis in enumerate(['X', 'Y', 'Z']):
            if vector[index] == "pal.disabled":
                continue
            if mode == 'bend':
                axis = ''

            easing, easing_args = segments[index][time]
            if easing is not None:
                final_easings[f"easing{axis}"] = easing
            if easing_args is not None:
                final_easings[f"easingArgs{axis}"] = easing_args

        # save final keyframe
        mode_dict[time] = {"vector": vector} if mode != 'bend' else {"value": vector[0]}

        if final_easings.get('easingX', None) == final_easings.get('easingY', None) == final_easings.get('easingZ', None) != None:
            if final_easings.get('easingX', None) != 'linear':
                if final_easings.get('easingArgsX', None) == final_easings.get('easingArgsY', None) == final_easings.get('easingArgsZ', None) != None:
                    final_easings = {
                        "easing": final_easings.get('easingX', None),
                        "easingArgs": final_easings.get('easingArgsX', None)
                    }
            else:
                final_easings = {"easing": "linear"}

        mode_dict[time].update(final_easings)

    return mode_dict


def create_emote(rig_object, export_bones, animation_data):
    """Build the full Bedrock/GeckoLib emote JSON structure for `rig_object`'s active action."""
    action = rig_object.animation_data.action
    scene = bpy.context.scene

    framerate = scene.render.fps / scene.render.fps_base
    value_precision = action.emote.value_precision

    loop_return_frame = scene.frame_start

    export_frame_start = 0
    export_frame_end = int(scene.frame_end)
    if action.use_frame_range:
        export_frame_start = int(action.frame_start)
        export_frame_end = int(action.frame_end)

    badges = [
        {"text": badge.text, "color": rgb_to_hex(badge.color)}
        for badge in action.emote.badges
    ]

    loop = action.use_cyclic
    if action.use_cyclic and action.emote.hold_on_last_frame:
        loop = "hold_on_last_frame"

    emote = {
        "format_version": "1.8.0",
        "geckolib_format_version": 2,
        "animations": {
            action.name: {
                "model": {},
                "parents": {},
                "animation_length": round((export_frame_end - export_frame_start) / framerate, value_precision),
                "loop": loop
            }
        }
    }
    if loop is True:
        emote["animations"][action.name]["loopTick"] = round((loop_return_frame - export_frame_start) / framerate, 3)
    emote["animations"][action.name]["player_animation_library"] = {
        "name": action.emote.name if action.emote.name != "" else action.name,
        "author": action.emote.author,
        "description": action.emote.description,
        "bages": badges,
        "uuid": uuid7(),
    }
    emote["animations"][action.name]["bones"] = {}

    print("Figuring out the custom bones...")
    default_bones = DEFAULT_BONES
    model = emote["animations"][action.name]["model"]
    parents = emote["animations"][action.name]["parents"]
    original_mode = rig_object.mode
    try:
        bpy.ops.object.mode_set(mode='EDIT')
        for bone in rig_object.data.edit_bones:
            if bone.name not in export_bones or "_vanilla" in bone.name or (bone.name in default_bones and bone.name.endswith("_bend")):
                continue
            if bone.name not in default_bones:
                pivot = bone.head
                pivot = [-pivot[0] * 4, pivot[2] * 4, pivot[1] * 4]
                model[bone.name] = {"pivot": pivot}

            if bone.parent is not None and bone.parent.name in export_bones and bone.parent.name != "body" and "_vanilla" not in bone.parent.name:
                parents[bone.name] = bone.parent.name

        print("Fixing animation data for bedrock...")
        is_vanilla = rig_object.pose.bones["settings"]["vanilla"]
        pose_bone_names = {b.name for b in rig_object.pose.bones}
        for bone_name in export_bones:
            if "_vanilla" in bone_name or (bone_name in default_bones and bone_name.endswith("_bend")):
                continue

            if bone_name not in pose_bone_names:
                print(bone_name, "doesn't exist!")
                continue
            bone_anim = {}
            for mode in ["position", "rotation", "bend", "scale"]:
                if is_vanilla and (mode == "bend" or (bone_name == "torso_bend" and mode == "rotation")):
                    continue

                k = write_mode(bone_name, mode, animation_data, rig_object, default_bones, export_bones)
                if k is None:
                    continue
                bone_anim[mode] = k
            if bone_anim != {}:
                emote["animations"][action.name]["bones"][bone_name] = bone_anim
    finally:
        bpy.ops.object.mode_set(mode=original_mode)
    return emote
