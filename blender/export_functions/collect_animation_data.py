import math
from contextlib import contextmanager

import bpy
from bpy_extras import anim_utils
from mathutils import Euler, Vector

PAL_TMP_SUFFIX = "_pal_export_tmp"

CHANNEL_KEY_BY_PROPERTY = {
    "location": "position",
    "rotation_euler": "rotation",
    "scale": "scale",
}


# ------------------------------------------------------------
# Bezier curve fitting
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


# ------------------------------------------------------------
# Rotation order the game uses
# ------------------------------------------------------------
# The game rotates around its own X, then Y, then Z. Which Blender axis each of those is depends on how the
# bone lies (on `body` the game's Y is Blender's Z, so it needs XZY), so a bone keyed in another Euler order
# would come out rotated differently in the game.

GAME_ROTATION_AXES = (Vector((1, 0, 0)), Vector((0, 0, -1)), Vector((0, 1, 0)))


def game_euler_order(bone):
    """The Blender Euler order that rotates `bone` the way the game does."""
    bone_axes = bone.matrix_local.to_3x3().col
    return "".join(
        "XYZ"[max(range(3), key=lambda i: abs(bone_axes[i].dot(game_axis)))]
        for game_axis in GAME_ROTATION_AXES
    )


def convert_baked_rotation_order(rig_object, channelbag, bone_names):
    """Rewrite the baked per-frame Euler rotations of `bone_names` into the order the game applies them in."""
    for bone_name in bone_names:
        pose_bone = rig_object.pose.bones.get(bone_name)
        if pose_bone is None or len(pose_bone.rotation_mode) != 3:
            continue  # quaternion/axis-angle bones aren't exported as Euler anyway
        order = game_euler_order(pose_bone.bone)
        if order == pose_bone.rotation_mode:
            continue

        curves = [channelbag.fcurves.find(data_path=f'pose.bones["{bone_name}"].rotation_euler', index=axis)
                  for axis in (0, 1, 2)]
        if None in curves:
            continue
        previous = None
        for keys in zip(*(curve.keyframe_points for curve in curves)):
            matrix = Euler([key.co.y for key in keys], pose_bone.rotation_mode).to_matrix()
            # Stay close to the previous frame so the angles don't jump by 360 degrees between frames.
            euler = matrix.to_euler(order, previous) if previous else matrix.to_euler(order)
            for key, value in zip(keys, euler):
                key.co.y = value
            previous = euler
        for curve in curves:
            curve.update()


# ------------------------------------------------------------
# Merging the baked curve back into the hand-keyed curve
# ------------------------------------------------------------

@contextmanager
def _modifiers_muted(fcurve):
    modifiers_state = [m.mute for m in fcurve.modifiers]
    for m in fcurve.modifiers:
        m.mute = True
    try:
        yield
    finally:
        for m, mute in zip(fcurve.modifiers, modifiers_state):
            m.mute = mute


def _diverging_spans(base_fcurve, samples, threshold):
    """Return `[(start, end), ...]`: the stretches of `base_fcurve` to rebuild from `samples`.

    Each one runs between the hand keyframes around the frames where the curve is off by more than
    `threshold`, because a Bezier segment can't be cut short without changing its shape. Where there's
    no hand keyframe on a side, it runs to the end of the samples.
    """
    hand_frames = sorted(k.co.x for k in base_fcurve.keyframe_points)
    spans = []
    for frame, value in samples:
        if abs(value - base_fcurve.evaluate(frame)) <= threshold:
            continue
        start = max((f for f in hand_frames if f < frame), default=samples[0][0])
        end = min((f for f in hand_frames if f > frame), default=samples[-1][0])
        if spans and start <= spans[-1][1]:
            spans[-1] = (spans[-1][0], max(spans[-1][1], end))
        else:
            spans.append((start, end))
    return spans


def _sample_at(samples, frame):
    """Linearly interpolate the per-frame `samples` at `frame`."""
    for (x0, y0), (x1, y1) in zip(samples, samples[1:]):
        if x0 <= frame <= x1:
            return y0 if x1 == x0 else y0 + (y1 - y0) * (frame - x0) / (x1 - x0)
    return samples[0][1] if frame < samples[0][0] else samples[-1][1]


def _keyframe_at(fcurve, frame):
    for keyframe in fcurve.keyframe_points:
        if abs(keyframe.co.x - frame) < 1e-4:
            return keyframe
    return None


def _replace_span(base_fcurve, samples, start, end, error_threshold):
    """Rebuild `base_fcurve` between `start` and `end` with Beziers fitted to `samples`.

    Hand keyframes at `start`/`end` stay, with their outer handle untouched, so the segments
    outside the span keep their shape.
    """
    points = [Vector((x, y)) for x, y in samples if start < x < end]
    points = [Vector((start, _sample_at(samples, start)))] + points + [Vector((end, _sample_at(samples, end)))]
    beziers = _fit_curve(points, error_threshold)

    keyframes = base_fcurve.keyframe_points
    for i in reversed(range(len(keyframes))):  # by index: removing one moves the others in memory
        if start < keyframes[i].co.x < end:
            keyframes.remove(keyframes[i], fast=True)
    for keyframe in keyframes:
        _freeze_handles(keyframe)  # so the keys added below can't make Blender recalculate them

    first, last = _keyframe_at(base_fcurve, start), _keyframe_at(base_fcurve, end)
    for p0, *_ in beziers[1:]:
        keyframes.insert(p0.x, p0.y, options={'FAST'}).type = 'GENERATED'
    if first is None:
        keyframes.insert(start, points[0].y, options={'FAST'}).type = 'GENERATED'
    if last is None:
        keyframes.insert(end, points[-1].y, options={'FAST'}).type = 'GENERATED'

    for p0, p1, p2, p3 in beziers:
        left, right = _keyframe_at(base_fcurve, p0.x), _keyframe_at(base_fcurve, p3.x)
        left.interpolation = 'BEZIER'
        left.handle_right_type = 'FREE'
        left.handle_right = p1
        right.handle_left_type = 'FREE'
        right.handle_left = p2
        if first is None and p0.x == start:
            left.handle_left = 2 * p0 - p1
        if last is None and p3.x == end:
            right.handle_right = 2 * p3 - p2
            right.interpolation = 'BEZIER'


def merge_fcurves(base_fcurve, baked_fcurve, error_threshold, threshold=1e-3):
    """Rebuild `base_fcurve` from the per-frame `baked_fcurve` wherever they differ by more than `threshold`,
    keeping the hand keyframes everywhere else.
    """
    if base_fcurve is None or baked_fcurve is None:
        return
    samples = [(k.co.x, k.co.y) for k in baked_fcurve.keyframe_points]
    if len(samples) < 2:
        return

    with _modifiers_muted(base_fcurve):
        for start, end in _diverging_spans(base_fcurve, samples, threshold):
            _replace_span(base_fcurve, samples, start, end, error_threshold)
        base_fcurve.update()


# ------------------------------------------------------------
# Easing the game can't reproduce
# ------------------------------------------------------------
# The game's back and bounce curves match Blender's (see `get_easingArgs`), but elastic doesn't, and
# Blender's bounce Ease In Out is mirrored. Those segments are rebuilt from keyframes the game handles.

MIN_BAKE_STEP = 0.125 
BAKE_SAMPLES_PER_FRAME = 8
SLOPE_STEP = 0.02
BOUNCE_OUT_CUSPS = (1 / 2.75, 2 / 2.75, 2.5 / 2.75)


def _slope(evaluate, frame, side):
    """Slope of `evaluate` at `frame` from `side` (1 = from the right, -1 = from the left), measured a bit
    away from `frame` so a jump or kink right at it doesn't throw it off.
    """
    a, b, c = (evaluate(frame + side * SLOPE_STEP * i) for i in (1, 2, 3))
    return side * (-2.5 * a + 4 * b - 1.5 * c) / SLOPE_STEP


def _hermite(start, end, start_value, end_value, start_slope, end_slope, frame):
    """Cubic through both ends with the given slopes, which is what a Bezier with handles a third of the way in is."""
    width = end - start
    s = (frame - start) / width
    return (
        (2 * s ** 3 - 3 * s ** 2 + 1) * start_value
        + (s ** 3 - 2 * s ** 2 + s) * width * start_slope
        + (-2 * s ** 3 + 3 * s ** 2) * end_value
        + (s ** 3 - s ** 2) * width * end_slope
    )


def _find_bake_knots(evaluate, start, end, threshold, fixed_knots=()):
    """Return `[(frame, value, slope_before, slope_after), ...]` from `start` to `end`: the keyframes cubic
    Beziers need to follow `evaluate` to within `threshold`. `fixed_knots` are frames that get one regardless
    (for kinks, which a Bezier can only have at a keyframe). Other knots land on whole frames where they can.
    """
    cache = {}
    min_step = MIN_BAKE_STEP if threshold > 0 else 0.5

    def knot(frame):
        if frame not in cache:
            value = evaluate(frame)
            slope_before = _slope(evaluate, frame, -1) if frame > start else 0.0
            slope_after = _slope(evaluate, frame, 1) if frame < end else 0.0
            cache[frame] = (frame, value, slope_before, slope_after)
        return cache[frame]

    def max_error(a, b):
        (_, a_value, _, a_slope), (_, b_value, b_slope, _) = knot(a), knot(b)
        count = max(4, math.ceil((b - a) * BAKE_SAMPLES_PER_FRAME))
        frames = [a + (b - a) * i / count for i in range(1, count)]
        return max(abs(evaluate(f) - _hermite(a, b, a_value, b_value, a_slope, b_slope, f)) for f in frames)

    knots = [knot(start)]

    def refine(a, b):
        if b - a >= 2 * min_step and max_error(a, b) > threshold:
            middle = round((a + b) / 2) if b - a >= 2 else (a + b) / 2
            refine(a, middle)
            refine(middle, b)
        else:
            knots.append(knot(b))

    fixed = [f for f in sorted(fixed_knots) if start + min_step <= f <= end - min_step]
    for a, b in zip([start] + fixed, fixed + [end]):
        refine(a, b)
    return knots


def _bounce_cusps(keyframe):
    """Where, from 0 to 1 along the segment after `keyframe`, its bounce has a kink."""
    if keyframe.easing == 'EASE_IN':
        return [1 - c for c in reversed(BOUNCE_OUT_CUSPS)]
    if keyframe.easing == 'EASE_IN_OUT':
        return [(1 - c) / 2 for c in reversed(BOUNCE_OUT_CUSPS)] + [0.5 + c / 2 for c in BOUNCE_OUT_CUSPS]
    return list(BOUNCE_OUT_CUSPS)


def _freeze_handles(keyframe):
    """Make `keyframe`'s handles FREE where they are now, so changing its neighbours can't move them."""
    left, right = Vector(keyframe.handle_left), Vector(keyframe.handle_right)
    keyframe.handle_left_type = keyframe.handle_right_type = 'FREE'
    keyframe.handle_left, keyframe.handle_right = left, right


def _bake_segment(fcurve, index, threshold):
    """Replace the segment after keyframe `index` with Bezier keyframes that follow the same curve."""
    keyframes = fcurve.keyframe_points
    start, end = keyframes[index].co.x, keyframes[index + 1].co.x
    fixed_knots = []
    if keyframes[index].interpolation == 'BOUNCE':
        fixed_knots = [start + c * (end - start) for c in _bounce_cusps(keyframes[index])]
    knots = _find_bake_knots(fcurve.evaluate, start, end, threshold, fixed_knots)

    _freeze_handles(keyframes[index])
    _freeze_handles(keyframes[index + 1])
    for frame, value, _, _ in knots[1:-1]:
        keyframes.insert(frame, value, options={'FAST'})

    for i, (frame, value, slope_before, slope_after) in enumerate(knots):
        keyframe = keyframes[index + i]
        if i > 0:
            step = (frame - knots[i - 1][0]) / 3
            keyframe.handle_left_type = 'FREE'
            keyframe.handle_left = (frame - step, value - slope_before * step)
        if i < len(knots) - 1:
            step = (knots[i + 1][0] - frame) / 3
            keyframe.handle_right_type = 'FREE'
            keyframe.handle_right = (frame + step, value + slope_after * step)
            keyframe.interpolation = 'BEZIER'
        if 0 < i < len(knots) - 1:
            keyframe.type = 'GENERATED'


def _split_bounce_ease_in_out(fcurve, index):
    """Split the bounce Ease In Out after keyframe `index` into an Ease In and an Ease Out at its middle.

    Blender bounces at both ends and the game in the middle, but its two halves match the game's Ease Out and Ease In.
    """
    keyframes = fcurve.keyframe_points
    start_frame, start_value = keyframes[index].co
    end_frame, end_value = keyframes[index + 1].co

    keyframes.insert((start_frame + end_frame) / 2, (start_value + end_value) / 2, options={'FAST'})
    keyframes[index].easing = 'EASE_IN'
    middle = keyframes[index + 1]
    middle.interpolation = 'BOUNCE'
    middle.easing = 'EASE_OUT'
    middle.type = 'GENERATED'


def bake_unsupported_easing(fcurve, error_threshold):
    """Rebuild `fcurve`'s segments whose easing the game can't reproduce, leaving everything else as it is.

    Elastic can't be reproduced, and neither can any easing next to a Bezier: the game turns every segment
    from a Bezier keyframe on into a Bezier. So if there's any Bezier in the curve, each other segment is baked
    to Beziers too (constant ones can't be, a step isn't a curve). Without one only bounce Ease In Out needs work.
    """
    if fcurve is None:
        return

    with _modifiers_muted(fcurve):
        keyframes = fcurve.keyframe_points
        segment_count = len(keyframes) - 1
        has_bezier = any(keyframes[i].interpolation in ('BEZIER', 'ELASTIC') for i in range(segment_count))

        # Backwards, so the keyframes these add don't shift the ones still to check.
        for index in reversed(range(segment_count)):
            keyframe = keyframes[index]
            if has_bezier:
                if keyframe.interpolation not in ('BEZIER', 'CONSTANT'):
                    _bake_segment(fcurve, index, error_threshold)
            elif keyframe.interpolation == 'BOUNCE' and keyframe.easing == 'EASE_IN_OUT':
                _split_bounce_ease_in_out(fcurve, index)

        fcurve.update()


# ------------------------------------------------------------
# Scene/object state helpers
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
    """Look up the position/rotation/scale F-Curves for each exported bone."""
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
# F-Curve modifier extraction for MoLang export
# ------------------------------------------------------------

MOLANG_MODIFIER_TYPES = frozenset({'GENERATOR', 'FNGENERATOR'})


def _snapshot_modifier(mod):
    """Copy a GENERATOR or FNGENERATOR modifier's parameters into a plain dict."""
    snap = {
        "type": mod.type,
        "use_additive": bool(mod.use_additive),
        "use_influence": bool(mod.use_influence),
        "influence": float(mod.influence),
        "use_restricted_range": bool(mod.use_restricted_range),
        "frame_start": float(mod.frame_start),
        "frame_end": float(mod.frame_end),
        "blend_in": float(mod.blend_in),
        "blend_out": float(mod.blend_out),
    }
    if mod.type == 'GENERATOR':
        snap["mode"] = mod.mode
        snap["poly_order"] = int(mod.poly_order)
        snap["coefficients"] = [float(c) for c in mod.coefficients]
    elif mod.type == 'FNGENERATOR':
        snap["function_type"] = mod.function_type
        snap["amplitude"] = float(mod.amplitude)
        snap["phase_multiplier"] = float(mod.phase_multiplier)
        snap["phase_offset"] = float(mod.phase_offset)
        snap["value_offset"] = float(mod.value_offset)
    return snap


def _is_full_replace_modifier(mod):
    return (
        not mod.use_additive
        and not mod.use_restricted_range
        and (not mod.use_influence or mod.influence >= 1.0 - 1e-6)
    )


def _base_curve_is_constant(fcurve):
    """Return True if `fcurve`'s underlying keyframes (modifiers muted) represent a constant value."""
    kfs = fcurve.keyframe_points
    if len(kfs) <= 1:
        return True
    first_y = kfs[0].co.y
    last = len(kfs) - 1
    for i, kf in enumerate(kfs):
        if abs(kf.co.y - first_y) > 1e-5:
            return False
        if kf.interpolation == 'BEZIER':
            if i > 0 and abs(kf.handle_left.y - kf.co.y) > 1e-5:
                return False
            if i < last and abs(kf.handle_right.y - kf.co.y) > 1e-5:
                return False
    return True


def _extract_molang_plan(fcurve):
    """Return a MoLang modifier stack plan for `fcurve`, or None if baking is required."""
    active_mods = [
        m for m in fcurve.modifiers
        if not m.mute and m.is_valid
        and not (m.use_influence and m.influence <= 1e-6)
        and not (m.use_restricted_range and m.frame_start > m.frame_end)
    ]
    if not active_mods:
        return None

    last_full_idx = None
    for idx, mod in enumerate(active_mods):
        if _is_full_replace_modifier(mod):
            last_full_idx = idx
    effective = active_mods[last_full_idx:] if last_full_idx is not None else active_mods

    if any(mod.type not in MOLANG_MODIFIER_TYPES for mod in effective):
        return None

    if _is_full_replace_modifier(effective[0]):
        kind = "full_replace"
    elif all(mod.use_additive for mod in effective):
        kind = "additive_only"
    else:
        if not _base_curve_is_constant(fcurve):
            return None
        kind = "partial_replace"

    return {
        "kind": kind,
        "modifiers": [_snapshot_modifier(m) for m in effective],
    }


def _baked_matches_fcurve(base_fcurve, baked_fcurve, is_rotation, threshold=1e-3):
    """Verify `baked_fcurve` agrees with `base_fcurve.evaluate` across all baked frames."""
    if baked_fcurve is None:
        return True
    for kf in baked_fcurve.keyframe_points:
        raw = base_fcurve.evaluate(kf.co.x) if base_fcurve is not None else 0.0
        diff = abs(kf.co.y - raw)
        if is_rotation:
            diff = abs((kf.co.y - raw + math.pi) % (2.0 * math.pi) - math.pi)
        if diff > threshold:
            return False
    return True


def _rotation_channels_match_baked(curves, baked_curves, threshold=1e-3):
    """Verify all 3 rotation axes match baked output modulo 2*pi (catches IK and Euler reorder coupling)."""
    for ch in (0, 1, 2):
        if not _baked_matches_fcurve(curves[ch], baked_curves[ch], is_rotation=True, threshold=threshold):
            return False
    return True


# ------------------------------------------------------------
# Main entry point
# ------------------------------------------------------------

def collect_animation_data(rig_object, export_bones):
    """Bake `rig_object`'s active action and merge it with the hand-keyed curves.

    Returns `(animation_data, work_action, molang_modifiers)`; the caller is responsible for removing
    `work_action` once it is done reading from it.
    """
    scene = bpy.context.scene
    is_vanilla = rig_object.pose.bones["settings"]["vanilla"]

    print("Collecting animation data...")

    with _restore_mode_and_selection(rig_object):
        bpy.ops.object.mode_set(mode='OBJECT')

        with _restore_action(rig_object) as (original_action, original_slot):
            baking_error_threshold = original_action.emote.baking_error_threshold
            export_molang = bool(getattr(original_action.emote, "export_modifiers_as_molang", True))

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

            bones_to_collect = list(export_bones)
            for bone in ("left_arm", "right_arm", "left_leg", "right_leg"):
                bones_to_collect.append(bone + "_vanilla")
            for bone in ("left_arm", "right_arm", "left_leg", "right_leg", "torso", "cape"):
                bend_bone = bone + "_bend"
                if bend_bone not in bones_to_collect:
                    bones_to_collect.append(bend_bone)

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
                    # Scale isn't baked: visual keying turns IK-induced shear into bogus scale values.
                    channel_types={'LOCATION', 'ROTATION', 'PROPS'},
                )
            bpy.ops.object.mode_set(mode='OBJECT')

            baked_action = rig_object.animation_data.action
            baked_slot = rig_object.animation_data.action_slot
            baked_channelbag = anim_utils.action_get_channelbag_for_slot(baked_action, baked_slot)

            pose_bone_names = {b.name for b in rig_object.pose.bones}

            def resolve_vanilla_bone(bone):
                vanilla_name = f"{bone}_vanilla"
                return vanilla_name if is_vanilla and vanilla_name in pose_bone_names else bone

            convert_baked_rotation_order(rig_object, baked_channelbag, {resolve_vanilla_bone(b) for b in bones_to_collect})

            baked_animation_data = _collect_bone_fcurves(
                baked_channelbag.fcurves, pose_bone_names, bones_to_collect,
                resolve_vanilla_bone, warn_missing=True,
            )

            rig_object.animation_data.action = work_action
            rig_object.animation_data.action_slot = work_slot
            channelbag = anim_utils.action_get_channelbag_for_slot(work_action, work_slot)

            animation_data = _collect_bone_fcurves(
                channelbag.fcurves, pose_bone_names, bones_to_collect,
                lambda bone: bone, warn_missing=False,
            )

            molang_modifiers = {}
            for bone, modes in animation_data.items():
                bone_is_vanilla = is_vanilla and f"{bone}_vanilla" in pose_bone_names
                for mode, curves in modes.items():
                    candidate_plans = [
                        _extract_molang_plan(curve) if (export_molang and not bone_is_vanilla and curve is not None) else None
                        for curve in curves
                    ]
                    rot_ok = False
                    if mode == "rotation" and any(candidate_plans):
                        rot_ok = _rotation_channels_match_baked(curves, baked_animation_data[bone][mode])

                    for channel, curve in enumerate(curves):
                        plan = candidate_plans[channel]
                        if plan is not None:
                            if mode == "rotation":
                                eligible = rot_ok
                            elif mode == "position":
                                eligible = _baked_matches_fcurve(
                                    curve, baked_animation_data[bone][mode][channel], is_rotation=False
                                )
                            else:
                                eligible = True
                        else:
                            eligible = False

                        if eligible:
                            molang_modifiers[(bone, mode, channel)] = plan
                            if plan["kind"] != "full_replace":
                                bake_unsupported_easing(curve, baking_error_threshold)
                        else:
                            if plan is not None:
                                print(f"Baking modifiers on {bone}.{mode}[{channel}] (overridden by IK/constraints/Euler order)")
                            merge_fcurves(curve, baked_animation_data[bone][mode][channel], baking_error_threshold)
                            bake_unsupported_easing(curve, baking_error_threshold)

            bpy.data.actions.remove(baked_action)

        return animation_data, work_action, molang_modifiers
