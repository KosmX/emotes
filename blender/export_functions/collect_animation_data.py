"""Bakes the active object's action into per-bone F-Curves ready for Bedrock export.

The baked (constant frame-step) curves are fitted back into Bezier segments and merged
into a copy of the original hand-keyed action, so exported keyframes stay sparse wherever
the hand-keyed curve already matches the baked result.
"""

from contextlib import contextmanager

import bpy
from bpy_extras import anim_utils
from mathutils import Vector

PAL_TMP_SUFFIX = "_pal_export_tmp"

# Blender F-Curve property name -> Bedrock animation channel name.
CHANNEL_KEY_BY_PROPERTY = {
    "location": "position",
    "rotation_euler": "rotation",
    "scale": "scale",
}


# ------------------------------------------------------------
# Bezier curve fitting (least-squares fit of baked samples, in the
# style of the Graphics Gems "FitCurves" algorithm)
# ------------------------------------------------------------

def _normalize(v):
    if v.length == 0.0:
        return Vector((0.0, 0.0))
    return v.normalized()


def _chord_length_parameterize(points):
    u = [0.0]
    total = 0.0
    for i in range(1, len(points)):
        total += (points[i] - points[i - 1]).length
        u.append(total)
    if total == 0.0:
        return [0.0 for _ in points]
    return [val / total for val in u]


def _bezier_point(p0, p1, p2, p3, t):
    mt = 1.0 - t
    return (
        p0 * (mt ** 3) +
        p1 * (3.0 * t * (mt ** 2)) +
        p2 * (3.0 * (t ** 2) * mt) +
        p3 * (t ** 3)
    )


def _generate_bezier(points, u):
    p0 = points[0]
    p3 = points[-1]

    t_hat1 = _normalize(points[1] - points[0])
    t_hat2 = _normalize(points[-2] - points[-1])

    C = [[0.0, 0.0], [0.0, 0.0]]
    X = [0.0, 0.0]

    for i in range(len(points)):
        ui = u[i]
        mt = 1.0 - ui

        b0 = mt ** 3
        b1 = 3.0 * ui * (mt ** 2)
        b2 = 3.0 * (ui ** 2) * mt
        b3 = ui ** 3

        a1 = t_hat1 * b1
        a2 = t_hat2 * b2

        C[0][0] += a1.dot(a1)
        C[0][1] += a1.dot(a2)
        C[1][0] += a1.dot(a2)
        C[1][1] += a2.dot(a2)

        tmp = points[i] - (p0 * (b0 + b1) + p3 * (b2 + b3))

        X[0] += a1.dot(tmp)
        X[1] += a2.dot(tmp)

    det = C[0][0] * C[1][1] - C[0][1] * C[1][0]

    seg_len = (p3 - p0).length
    if abs(det) > 1e-12:
        alpha1 = (X[0] * C[1][1] - X[1] * C[0][1]) / det
        alpha2 = (C[0][0] * X[1] - C[1][0] * X[0]) / det
    else:
        alpha1 = alpha2 = seg_len / 3.0

    epsilon = 1e-6 * seg_len
    if alpha1 < epsilon or alpha2 < epsilon:
        alpha1 = alpha2 = seg_len / 3.0

    p1 = p0 + t_hat1 * alpha1
    p2 = p3 + t_hat2 * alpha2

    return p0, p1, p2, p3


def _compute_max_error(points, bezier, u):
    max_dist = 0.0
    split = len(points) // 2
    for i in range(1, len(points) - 1):
        p = _bezier_point(*bezier, u[i])
        dist = (p - points[i]).length
        if dist > max_dist:
            max_dist = dist
            split = i
    return max_dist, split


def _fit_curve(points, error):
    if len(points) == 2:
        p0 = points[0]
        p3 = points[1]
        delta = (p3 - p0) / 3.0
        return [(p0, p0 + delta, p3 - delta, p3)]

    u = _chord_length_parameterize(points)
    bezier = _generate_bezier(points, u)
    max_error, split = _compute_max_error(points, bezier, u)

    if max_error <= error:
        return [bezier]

    left = _fit_curve(points[:split + 1], error)
    right = _fit_curve(points[split:], error)
    return left + right


def baked_curve_to_bezier(obj, action_name=None, error_threshold=0.01):
    """Replace every baked (one-keyframe-per-frame) F-Curve on `action_name` with a
    fitted Bezier curve accurate to within `error_threshold`.
    """
    if obj.animation_data is None:
        raise ValueError("Object has no animation data")

    action = obj.animation_data.action
    if action_name:
        action = bpy.data.actions.get(action_name)

    if action is None:
        raise ValueError("Action not found")

    slot = obj.animation_data.action_slot
    channelbag = anim_utils.action_get_channelbag_for_slot(action, slot)

    for fcurve in channelbag.fcurves:
        raw = [(kp.co.x, kp.co.y) for kp in fcurve.keyframe_points]
        if len(raw) < 2:
            continue

        points = [Vector((x, y)) for x, y in raw]
        segments = _fit_curve(points, error_threshold)

        fcurve.keyframe_points.clear()

        first = True
        for p0, p1, p2, p3 in segments:
            if first:
                kp0 = fcurve.keyframe_points.insert(frame=p0.x, value=p0.y)
                kp0.interpolation = 'BEZIER'
                kp0.type = 'GENERATED'
                kp0.handle_right_type = 'FREE'
                kp0.handle_right = (p1.x, p1.y)
                first = False
            else:
                prev = fcurve.keyframe_points[-1]
                prev.handle_right_type = 'FREE'
                prev.handle_right = (p1.x, p1.y)

            kp1 = fcurve.keyframe_points.insert(frame=p3.x, value=p3.y)
            kp1.interpolation = 'BEZIER'
            kp1.handle_left_type = 'FREE'
            kp1.handle_left = (p2.x, p2.y)
            kp1.type = 'GENERATED'

        fcurve.update()


# ------------------------------------------------------------
# Merging the baked curve back into the hand-keyed curve
# ------------------------------------------------------------

def _insert_segment(base_fcurve, baked_fcurve, start, end):
    """Replace base_fcurve's keyframes in [start, end] with baked_fcurve's keyframes there.

    Any hand-keyed keyframe still inside that range (most commonly one sitting on a
    subframe, which will rarely land exactly on one of the baked curve's whole-frame
    samples) has to be removed first - otherwise it stays behind right next to a new
    baked keyframe a fraction of a frame away, and the two independent, unrelated
    Bezier handles produce a visible spike/wobble instead of a clean replacement.
    """
    # Removing a keyframe reindexes/reallocates the collection, which invalidates any
    # other Keyframe handles fetched beforehand - so each one has to be looked up fresh,
    # right before it's removed, walking backwards so already-visited indices don't shift.
    keyframe_points = base_fcurve.keyframe_points
    for i in reversed(range(len(keyframe_points))):
        kp = keyframe_points[i]
        if start <= kp.co.x <= end:
            keyframe_points.remove(kp, fast=True)

    for bk in baked_fcurve.keyframe_points:
        if start <= bk.co.x <= end:
            k = base_fcurve.keyframe_points.insert(
                frame=bk.co.x,
                value=bk.co.y,
                options={'FAST'}
            )
            k.interpolation = 'BEZIER'
            k.type = 'GENERATED'


def merge_fcurves(base_fcurve, baked_fcurve, threshold=1e-3):
    """Copy baked keyframes into `base_fcurve` wherever `baked_fcurve` diverges from it by
    more than `threshold`, leaving the rest of the hand-keyed curve untouched.

    This keeps procedural/driver-influenced motion (which only shows up in the baked
    curve) while preserving the original, sparser hand-keyed curve everywhere else.
    """
    if base_fcurve is None or baked_fcurve is None:
        return

    modifiers_state = [m.mute for m in base_fcurve.modifiers]
    for m in base_fcurve.modifiers:
        m.mute = True

    try:
        baked_keys = baked_fcurve.keyframe_points

        in_segment = False
        segment_start = None

        for i, bk in enumerate(baked_keys):
            frame = bk.co.x
            baked_val = bk.co.y
            base_val = base_fcurve.evaluate(frame)

            diverges = abs(baked_val - base_val) > threshold

            if diverges and not in_segment:
                in_segment = True
                segment_start = frame

            if not diverges and in_segment:
                in_segment = False
                _insert_segment(base_fcurve, baked_fcurve, segment_start, baked_keys[i - 1].co.x)

        if in_segment:
            _insert_segment(base_fcurve, baked_fcurve, segment_start, baked_keys[-1].co.x)

        base_fcurve.update()
    finally:
        for m, mute in zip(base_fcurve.modifiers, modifiers_state):
            m.mute = mute


# ------------------------------------------------------------
# Scene/object state helpers
#
# The baking step below has to temporarily reveal every bone collection, select
# only the rig, and switch through EDIT/POSE/OBJECT mode. Each helper here saves
# the relevant state on entry and puts it back on exit, so `collect_animation_data`
# never has to leave the scene in a different state than it found it.
# ------------------------------------------------------------

@contextmanager
def _all_bone_collections_visible(armature_data):
    """Temporarily reveal every bone collection so baking captures all channels."""
    visibility = {c.name: c.is_visible for c in armature_data.collections_all}
    for c in armature_data.collections_all:
        c.is_visible = True
    try:
        yield
    finally:
        for c in armature_data.collections_all:
            c.is_visible = visibility[c.name]


@contextmanager
def _restore_mode_and_selection(rig_object):
    """Restore the object's mode and the scene's selection once the `with` block exits."""
    original_mode = rig_object.mode
    original_selected_objects = list(bpy.context.selected_objects)
    try:
        yield
    finally:
        bpy.ops.object.select_all(action='DESELECT')
        for obj in original_selected_objects:
            obj.select_set(True)
        bpy.ops.object.mode_set(mode=original_mode)


@contextmanager
def _restore_action(rig_object):
    """Restore the object's active action and action slot once the `with` block exits."""
    original_action = rig_object.animation_data.action
    original_slot = rig_object.animation_data.action_slot
    try:
        yield original_action, original_slot
    finally:
        rig_object.animation_data.action = original_action
        rig_object.animation_data.action_slot = original_slot


def _discard_stale_temp_actions():
    """Remove leftover working copies from a previous export that crashed mid-run."""
    for stale in list(bpy.data.actions):
        if PAL_TMP_SUFFIX in stale.name and stale.users == 0:
            bpy.data.actions.remove(stale)


def _find_matching_slot(action, reference_slot):
    """Return the slot on `action` with the same identifier as `reference_slot`, if any."""
    if reference_slot is None:
        return None
    for slot in action.slots:
        if slot.identifier == reference_slot.identifier:
            return slot
    return None


def _collect_bone_fcurves(fcurves, pose_bone_names, export_bones, resolve_bone_name, warn_missing):
    """Look up the position/rotation/scale F-Curves for each exported bone.

    `resolve_bone_name` maps an export bone name to the pose bone whose F-Curves should
    actually be read (used to substitute in "_vanilla" bones for vanilla-style rigs).
    """
    collected = {}
    for bone in export_bones:
        if bone not in pose_bone_names:
            if warn_missing:
                print(f'You have selected for export a bone that doesn\'t exist:"{bone}"')
            continue

        target_bone = resolve_bone_name(bone)
        collected[bone] = {
            channel_key: [
                fcurves.find(data_path=f'pose.bones["{target_bone}"].{property_name}', index=axis)
                for axis in (0, 1, 2)
            ]
            for property_name, channel_key in CHANNEL_KEY_BY_PROPERTY.items()
        }
    return collected


# ------------------------------------------------------------
# Main entry point
# ------------------------------------------------------------

def collect_animation_data(rig_object, export_bones):
    """Bake `rig_object`'s active action and merge it with the hand-keyed curves.

    Returns `(animation_data, work_action)`, where `animation_data` maps each exported
    bone to its position/rotation/scale F-Curves (on `work_action`, a temporary copy of
    the original action) and `work_action` is the caller's responsibility to remove once
    it is done reading from it.
    """
    scene = bpy.context.scene
    is_vanilla = rig_object.pose.bones["settings"]["vanilla"]

    print("Collecting animation data...")

    with _restore_mode_and_selection(rig_object):
        bpy.ops.object.mode_set(mode='OBJECT')

        with _restore_action(rig_object) as (original_action, original_slot):
            baking_error_threshold = original_action.emote.baking_error_threshold

            export_frame_start = 0
            export_frame_end = int(scene.frame_end)
            if original_action.use_frame_range:
                export_frame_start = int(original_action.frame_start)
                export_frame_end = int(original_action.frame_end)

            _discard_stale_temp_actions()

            work_action = original_action.copy()
            work_action.name = original_action.name + PAL_TMP_SUFFIX

            rig_object.animation_data.action = work_action
            work_slot = _find_matching_slot(work_action, original_slot)
            if work_slot is None and rig_object.animation_data.action_suitable_slots:
                work_slot = rig_object.animation_data.action_suitable_slots[0]
            if work_slot is None:
                raise RuntimeError(f'No suitable slot on the copied action "{work_action.name}"')
            rig_object.animation_data.action_slot = work_slot

            bpy.ops.object.select_all(action='DESELECT')
            rig_object.select_set(True)

            for bone in ("left_arm", "right_arm", "left_leg", "right_leg"):
                export_bones.append(bone + "_vanilla")
            for bone in ("left_arm", "right_arm", "left_leg", "right_leg", "torso", "cape"):
                export_bones.append(bone + "_bend")

            with _all_bone_collections_visible(rig_object.data):
                bpy.ops.object.mode_set(mode='POSE')
                bpy.ops.nla.bake(
                    only_selected=False,
                    frame_start=export_frame_start,
                    frame_end=export_frame_end + 1,
                    step=1,
                    visual_keying=True,
                    use_current_action=False,
                    bake_types={'POSE'},
                    channel_types={'LOCATION', 'ROTATION', 'SCALE', 'PROPS'},
                )
            bpy.ops.object.mode_set(mode='OBJECT')

            baked_action = rig_object.animation_data.action
            baked_slot = rig_object.animation_data.action_slot
            baked_channelbag = anim_utils.action_get_channelbag_for_slot(baked_action, baked_slot)

            baked_curve_to_bezier(rig_object, baked_action.name, error_threshold=baking_error_threshold)

            pose_bone_names = {b.name for b in rig_object.pose.bones}

            def resolve_vanilla_bone(bone):
                vanilla_name = f"{bone}_vanilla"
                return vanilla_name if is_vanilla and vanilla_name in pose_bone_names else bone

            baked_animation_data = _collect_bone_fcurves(
                baked_channelbag.fcurves, pose_bone_names, export_bones,
                resolve_vanilla_bone, warn_missing=True,
            )

            rig_object.animation_data.action = work_action
            rig_object.animation_data.action_slot = work_slot
            channelbag = anim_utils.action_get_channelbag_for_slot(work_action, work_slot)

            animation_data = _collect_bone_fcurves(
                channelbag.fcurves, pose_bone_names, export_bones,
                lambda bone: bone, warn_missing=False,
            )

            for bone, modes in animation_data.items():
                for mode, curves in modes.items():
                    for channel, curve in enumerate(curves):
                        merge_fcurves(curve, baked_animation_data[bone][mode][channel])

            bpy.data.actions.remove(baked_action)

        return animation_data, work_action
