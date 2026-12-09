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


# ------------------------------------------------------------
# Curve modifier -> MoLang compilation (GENERATOR & FNGENERATOR)
# ------------------------------------------------------------

def _fmt_molang_num(value, precision=6):
    rounded = round(float(value), precision) + 0.0
    if rounded == 0.0:
        return "0"
    if float(rounded).is_integer() and abs(rounded) < 1e15:
        return str(int(rounded))
    text = f"{rounded:.{precision}f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def _wrap_molang_parens(expr_str):
    s = str(expr_str).strip()
    if any(op in s for op in (" + ", " - ", " ? ", " || ", " && ")):
        return f"({s})"
    return s


def _wrap_ternary_parens(expr_str):
    s = str(expr_str).strip()
    if " ? " in s and not (s.startswith("(") and s.endswith(")")):
        return f"({s})"
    return s


def _fmt_linear_t(slope, offset, slope_prec=6, off_prec=6):
    s_val = round(float(slope), slope_prec) + 0.0
    o_val = round(float(offset), off_prec) + 0.0
    if s_val == 0.0:
        return _fmt_molang_num(o_val, off_prec)
    if s_val == 1.0:
        base = "q.anim_time"
    elif s_val == -1.0:
        base = "-q.anim_time"
    else:
        base = f"{_fmt_molang_num(s_val, slope_prec)} * q.anim_time"
    if o_val == 0.0:
        return base
    if o_val > 0.0:
        return f"{base} + {_fmt_molang_num(o_val, off_prec)}"
    return f"{base} - {_fmt_molang_num(-o_val, off_prec)}"


def _poly_add(a, b):
    n = max(len(a), len(b))
    out = [0.0] * n
    for i, v in enumerate(a):
        out[i] += v
    for i, v in enumerate(b):
        out[i] += v
    return out


def _poly_mul(a, b):
    out = [0.0] * (len(a) + len(b) - 1)
    for i, va in enumerate(a):
        for j, vb in enumerate(b):
            out[i + j] += va * vb
    return out


def _expand_generator_poly(mod, unit_scale, fps, value_precision, frame_start=0.0):
    coeffs = mod.get("coefficients") or [0.0]
    mode = mod.get("mode", "POLYNOMIAL")
    lin_f = [float(frame_start), float(fps)]

    if mode == "POLYNOMIAL_FACTORISED":
        order = max(0, int(mod.get("poly_order", 0)))
        poly = [1.0]
        for j in range(order):
            if 2 * j + 1 >= len(coeffs):
                break
            cx, c0 = float(coeffs[2 * j]), float(coeffs[2 * j + 1])
            poly = _poly_mul(poly, [cx * float(frame_start) + c0, cx * float(fps)])
    else:
        poly = [float(coeffs[-1])]
        for ck in reversed(coeffs[:-1]):
            poly = _poly_add(_poly_mul(poly, lin_f), [float(ck)])

    poly = [c * float(unit_scale) for c in poly]
    coef_prec = max(value_precision, 6)

    terms = []
    for k, c in enumerate(poly):
        prec = value_precision if k == 0 else coef_prec
        cv = round(c, prec) + 0.0
        if cv == 0.0:
            continue
        terms.append((k, cv, prec))

    if not terms:
        return True, 0.0
    if len(terms) == 1 and terms[0][0] == 0:
        return True, terms[0][1]
    if all(k == 0 for k, _, _ in terms):
        return True, terms[0][1]

    parts = []
    for idx, (k, cv, prec) in enumerate(terms):
        neg = cv < 0.0
        mag = abs(cv)
        if k == 0:
            atom = _fmt_molang_num(mag, prec)
        else:
            var = "q.anim_time" if k == 1 else f"math.pow(q.anim_time, {k})"
            atom = var if mag == 1.0 else f"{_fmt_molang_num(mag, prec)} * {var}"
        if idx == 0:
            parts.append(f"-{atom}" if neg else atom)
        else:
            parts.append(f" - {atom}" if neg else f" + {atom}")
    return False, "".join(parts)


def _format_scaled_fn(amp_num, off_num, core_expr, value_precision):
    if amp_num == 0.0:
        return _fmt_molang_num(off_num, value_precision)
    if amp_num == 1.0:
        scaled = core_expr
    elif amp_num == -1.0:
        scaled = f"-{core_expr}"
    else:
        scaled = f"{_fmt_molang_num(amp_num, value_precision)} * {core_expr}"
    if off_num == 0.0:
        return scaled
    if off_num > 0.0:
        return f"{scaled} + {_fmt_molang_num(off_num, value_precision)}"
    return f"{scaled} - {_fmt_molang_num(-off_num, value_precision)}"


def _compile_fngenerator(mod, unit_scale, fps, value_precision, frame_start=0.0):
    ftype = mod.get("function_type", "SIN")
    amp = float(unit_scale) * float(mod.get("amplitude", 1.0))
    off = float(unit_scale) * float(mod.get("value_offset", 0.0))
    pm = float(mod.get("phase_multiplier", 1.0))
    po = float(mod.get("phase_offset", 0.0))

    u_slope = pm * float(fps)
    u_off = pm * float(frame_start) + po
    time_prec = max(value_precision, 6)

    if abs(u_slope) <= 1e-12:
        if ftype == 'SIN':
            fn_val = math.sin(u_off)
        elif ftype == 'COS':
            fn_val = math.cos(u_off)
        elif ftype == 'TAN':
            fn_val = math.tan(u_off)
        elif ftype == 'SQRT':
            if u_off <= 0.0:
                return True, 0.0
            fn_val = math.sqrt(u_off)
        elif ftype == 'LN':
            if u_off <= 1.0:
                return True, 0.0
            fn_val = math.log(u_off)
        elif ftype == 'SINC':
            if abs(u_off) < 1e-6:
                fn_val = 1.0
            else:
                pu = math.pi * u_off
                fn_val = math.sin(pu) / pu
        else:
            fn_val = 0.0
        return True, round(amp * fn_val + off, value_precision) + 0.0

    amp_num = round(amp, value_precision) + 0.0
    off_num = round(off, value_precision) + 0.0
    if amp_num == 0.0 and ftype in ('SIN', 'COS', 'TAN', 'SINC'):
        return True, off_num

    if ftype in ('SIN', 'COS', 'TAN'):
        deg_scale = 180.0 / math.pi
        deg_expr = _fmt_linear_t(u_slope * deg_scale, u_off * deg_scale, time_prec, time_prec)
        if ftype == 'SIN':
            core = f"math.sin({deg_expr})"
        elif ftype == 'COS':
            core = f"math.cos({deg_expr})"
        else:
            core = f"(math.sin({deg_expr}) / math.cos({deg_expr}))"
        return False, _format_scaled_fn(amp_num, off_num, core, value_precision)

    u_expr = _fmt_linear_t(u_slope, u_off, time_prec, time_prec)
    if ftype == 'SQRT':
        if u_slope < 0.0 and u_off <= 0.0:
            return True, 0.0
        body = _format_scaled_fn(amp_num, off_num, f"math.sqrt({u_expr})", value_precision)
        if u_slope > 0.0 and u_off > 0.0:
            return False, body
        return False, f"({u_expr} > 0 ? ({body}) : 0)"

    if ftype == 'LN':
        if u_slope < 0.0 and u_off <= 1.0:
            return True, 0.0
        body = _format_scaled_fn(amp_num, off_num, f"math.ln({u_expr})", value_precision)
        if u_slope > 0.0 and u_off > 1.0:
            return False, body
        return False, f"({u_expr} > 1 ? ({body}) : 0)"

    if ftype == 'SINC':
        deg_pi_expr = _fmt_linear_t(u_slope * 180.0, u_off * 180.0, time_prec, time_prec)
        pi_u_expr = _wrap_molang_parens(_fmt_linear_t(u_slope * math.pi, u_off * math.pi, time_prec, time_prec))
        body = _format_scaled_fn(amp_num, off_num, f"(math.sin({deg_pi_expr}) / {pi_u_expr})", value_precision)
        if (u_slope > 0.0 and u_off >= 1e-4) or (u_slope < 0.0 and u_off <= -1e-4):
            return False, body
        at_zero = _fmt_molang_num(amp_num + off_num, value_precision)
        return False, f"(math.abs({u_expr}) < 0.0001 ? {at_zero} : ({body}))"

    raise ValueError(f"Unsupported FNGENERATOR function type '{ftype}'")


def _compile_single_modifier(mod, scale, fps, value_precision, frame_start=0.0):
    mtype = mod["type"]
    if mtype == 'GENERATOR':
        return _expand_generator_poly(mod, scale, fps, value_precision, frame_start=frame_start)
    if mtype == 'FNGENERATOR':
        return _compile_fngenerator(mod, scale, fps, value_precision, frame_start=frame_start)
    raise ValueError(f"Unsupported modifier type '{mtype}'")


def _compile_weight_info(mod, fps, time_prec=6, frame_start=0.0):
    """Return `(is_const, const_val_or_None, cond_str, inner_str, inf_val)` matching Blender's modifier influence."""
    inf = float(mod["influence"]) if mod.get("use_influence") else 1.0
    inf = round(inf, time_prec) + 0.0
    if inf <= 1e-6:
        return True, 0.0, None, None, 0.0
    if not mod.get("use_restricted_range"):
        return True, inf, None, None, inf

    f0 = float(mod["frame_start"])
    f1 = float(mod["frame_end"])
    if f0 > f1:
        return True, 0.0, None, None, 0.0

    t0 = (f0 - float(frame_start)) / float(fps)
    t1 = (f1 - float(frame_start)) / float(fps)
    if t1 < -1e-6:
        return True, 0.0, None, None, 0.0

    b_in = max(0.0, float(mod.get("blend_in", 0.0))) / float(fps)
    b_out = max(0.0, float(mod.get("blend_out", 0.0))) / float(fps)
    t0_s = _fmt_molang_num(t0, time_prec)
    t1_s = _fmt_molang_num(t1, time_prec)

    in_expr = None
    out_expr = None
    if b_in > 1e-6:
        in_cut = _fmt_molang_num(t0 + b_in, time_prec)
        in_val = _fmt_linear_t(1.0 / b_in, -t0 / b_in, time_prec, time_prec)
        in_expr = (in_cut, in_val)
    if b_out > 1e-6:
        out_cut = _fmt_molang_num(t1 - b_out, time_prec)
        out_val = _fmt_linear_t(-1.0 / b_out, t1 / b_out, time_prec, time_prec)
        out_expr = (out_cut, out_val)

    if in_expr and out_expr:
        inner = f"(q.anim_time <= {in_expr[0]} ? ({in_expr[1]}) : (q.anim_time >= {out_expr[0]} ? ({out_expr[1]}) : 1))"
    elif in_expr:
        inner = f"(q.anim_time <= {in_expr[0]} ? ({in_expr[1]}) : 1)"
    elif out_expr:
        inner = f"(q.anim_time >= {out_expr[0]} ? ({out_expr[1]}) : 1)"
    else:
        inner = "1"

    cond = f"q.anim_time >= {t0_s} && q.anim_time <= {t1_s}"
    return False, None, cond, inner, inf


def _molang_val_str(val, value_precision):
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        return _fmt_molang_num(val, value_precision)
    return str(val)


def _add_molang_values(a, b, value_precision):
    a_num = isinstance(a, (int, float)) and not isinstance(a, bool)
    b_num = isinstance(b, (int, float)) and not isinstance(b, bool)
    if a_num and b_num:
        return round(float(a) + float(b), value_precision) + 0.0
    if a_num and round(float(a), value_precision) == 0.0:
        return b
    if b_num and round(float(b), value_precision) == 0.0:
        return a
    if b_num:
        bv = round(float(b), value_precision) + 0.0
        a_s = _wrap_ternary_parens(a)
        return f"{a_s} + {_fmt_molang_num(bv, value_precision)}" if bv > 0.0 else f"{a_s} - {_fmt_molang_num(-bv, value_precision)}"

    b_str = str(b).strip()
    if a_num:
        av = round(float(a), value_precision) + 0.0
        if b_str.startswith("-") and " ? " not in b_str:
            return f"{_fmt_molang_num(av, value_precision)} - {b_str[1:].lstrip()}"
        return f"{_fmt_molang_num(av, value_precision)} + {_wrap_ternary_parens(b_str)}"

    a_s = _wrap_ternary_parens(a)
    if b_str.startswith("-") and " ? " not in b_str:
        return f"{a_s} - {b_str[1:].lstrip()}"
    return f"{a_s} + {_wrap_ternary_parens(b_str)}"


def compile_modifier_plan(plan, base_val, unit_scale, fps, value_precision, frame_start=0.0):
    """Compile a channel's GENERATOR/FNGENERATOR modifier stack into a float or single-expression MoLang string."""
    cur = round(float(base_val), value_precision) + 0.0
    time_prec = max(value_precision, 6)

    for mod in plan["modifiers"]:
        is_w_const, w_const, cond, inner, inf = _compile_weight_info(mod, fps, time_prec, frame_start=frame_start)
        if is_w_const and w_const == 0.0:
            continue

        if mod["use_additive"]:
            if is_w_const:
                _, g_val = _compile_single_modifier(mod, float(unit_scale) * w_const, fps, value_precision, frame_start=frame_start)
                cur = _add_molang_values(cur, g_val, value_precision)
            else:
                if inner == "1":
                    _, g_val = _compile_single_modifier(mod, float(unit_scale) * inf, fps, value_precision, frame_start=frame_start)
                    g_s = _molang_val_str(g_val, value_precision)
                    term = f"({cond} ? ({g_s}) : 0)"
                else:
                    _, g_val = _compile_single_modifier(mod, float(unit_scale) * inf, fps, value_precision, frame_start=frame_start)
                    g_s = _wrap_molang_parens(_molang_val_str(g_val, value_precision))
                    term = f"({cond} ? ({inner} * {g_s}) : 0)"
                cur = _add_molang_values(cur, term, value_precision)
        else:
            if is_w_const and abs(w_const - 1.0) <= 1e-6:
                _, g_val = _compile_single_modifier(mod, unit_scale, fps, value_precision, frame_start=frame_start)
                cur = g_val
            elif is_w_const:
                _, g_val = _compile_single_modifier(mod, unit_scale, fps, value_precision, frame_start=frame_start)
                cur_s = _molang_val_str(cur, value_precision)
                g_s = _molang_val_str(g_val, value_precision)
                cur = f"math.lerp({cur_s}, {g_s}, {_fmt_molang_num(w_const, time_prec)})"
            else:
                _, g_val = _compile_single_modifier(mod, unit_scale, fps, value_precision, frame_start=frame_start)
                cur_s = _molang_val_str(cur, value_precision)
                g_s = _molang_val_str(g_val, value_precision)
                if inner == "1" and abs(inf - 1.0) <= 1e-6:
                    cur = f"({cond} ? ({g_s}) : ({cur_s}))"
                else:
                    w_expr = f"({cond} ? ({inner}) : 0)" if abs(inf - 1.0) <= 1e-6 else f"({cond} ? ({inner} * {_fmt_molang_num(inf, time_prec)}) : 0)"
                    cur = f"math.lerp({cur_s}, {g_s}, {w_expr})"

    if isinstance(cur, (int, float)) and not isinstance(cur, bool):
        return round(float(cur), value_precision) + 0.0
    return str(cur)


def _merge_axis_easings(active_easings, active_args, active_count):
    """Merge shared easing names and easingArgs across active axes into un-suffixed keys.

    Easing type and easingArgs are merged independently so axes with identical easing types
    still collapse to a single `"easing"` even when their `"easingArgs<Axis>"` differ.
    """
    merged = {}
    if active_count > 0 and len(active_easings) == active_count and len(set(active_easings.values())) == 1:
        merged["easing"] = next(iter(active_easings.values()))
    else:
        for axis, easing in active_easings.items():
            merged[f"easing{axis}"] = easing

    if active_args:
        args_values = list(active_args.values())
        if len(active_args) == active_count and all(a == args_values[0] for a in args_values[1:]):
            merged["easingArgs"] = args_values[0]
        else:
            for axis, args in active_args.items():
                merged[f"easingArgs{axis}"] = args
    return merged


def _normalize_axis_val(val):
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        return val + 0.0
    return val


def _is_constant_axis(frames):
    """Return `(is_constant, normalized_value)` for one axis's `(val, easing, easing_args)` timeline."""
    if not frames:
        return True, "pal.disabled"

    first_val = _normalize_axis_val(frames[0][0])
    if len(frames) == 1:
        return True, first_val

    for i, (val, easing, easing_args) in enumerate(frames):
        norm_val = _normalize_axis_val(val)
        if norm_val != first_val:
            return False, None
        if easing == 'bezier' and easing_args and len(easing_args) >= 4:
            if i > 0 and easing_args[0] != 0:
                return False, None
            if i < len(frames) - 1 and easing_args[2] != 0:
                return False, None

    return True, first_val


def _try_static_channel(axis_timeline, mode):
    """Return a static timeless keyframe value/dict if every axis in the channel is constant, else None."""
    if mode == 'bend':
        is_const, val = _is_constant_axis(axis_timeline[0])
        if not is_const or val == "pal.disabled":
            return None
        # PAL's AnimationLoader reads bend `"value"` with `.getAsFloat()`, whereas bare string supports MoLang.
        return val if isinstance(val, str) else {"value": val}

    values = []
    for frames in axis_timeline:
        is_const, val = _is_constant_axis(frames)
        if not is_const:
            return None
        values.append(val)
    if all(v == "pal.disabled" for v in values):
        return None
    return {"vector": values}


def _keys_are_constant(keys):
    """Return True if raw `(time, Keyframe)` entries on one F-Curve axis hold a constant value."""
    if len(keys) <= 1:
        return True
    first_y = keys[0][1].co.y
    last = len(keys) - 1
    for i, (_t, kf) in enumerate(keys):
        if abs(kf.co.y - first_y) > 1e-5:
            return False
        if kf.interpolation == 'BEZIER':
            if i > 0 and abs(kf.handle_left.y - kf.co.y) > 1e-5:
                return False
            if i < last and abs(kf.handle_right.y - kf.co.y) > 1e-5:
                return False
    return True


def write_mode(bone_name: str, mode: str, animation_data, rig_object, default_bones, export_bones, molang_modifiers=None):
    """Build the Bedrock animation dict for one bone's position/rotation/scale/bend channel."""
    action = rig_object.animation_data.action
    scene = bpy.context.scene
    framerate = scene.render.fps / scene.render.fps_base
    value_precision = action.emote.value_precision
    export_frame_start = float(action.frame_start) if action.use_frame_range else 0.0

    source_bone = f"{bone_name}_bend" if mode == 'bend' else bone_name
    source_mode = "rotation" if mode == 'bend' else mode
    channel_indices = (0,) if mode == 'bend' else (0, 1, 2)
    ch_plans = [
        molang_modifiers.get((source_bone, source_mode, ch)) if molang_modifiers else None
        for ch in channel_indices
    ]

    if mode == 'bend':
        if bone_name not in BENDABLE_BONES:
            return None

        mode_dict = fcurves_to_mode_dict(animation_data[f"{bone_name}_bend"]["rotation"], is_bend=True)
    else:
        mode_dict = fcurves_to_mode_dict(animation_data[bone_name][mode])

    if len(mode_dict) == 0 and not any(ch_plans):
        return None

    bone_axis_difference = get_bone_axis_difference(rig_object, bone_name, mode)
    bb_channel = [bone_axis_difference[c][0] for c in [0, 1, 2]]
    sign = [bone_axis_difference[c][1] for c in [0, 1, 2]]
    base_unit_scale = 4.0 if mode == "position" else (math.degrees(1.0) if mode in ("rotation", "bend") else 1.0)

    # Easings per Bedrock axis, since the Blender channels may be shuffled onto other axes.
    segments = [{}, {}, {}]
    static_overrides = {}
    additive_deltas = {}
    sorted_times = sorted(mode_dict.keys())

    for ch in channel_indices:
        bb_ax = bb_channel[ch]
        keys = [
            (time, mode_dict[time]["vector"][ch]) for time in sorted_times
            if mode_dict[time]["vector"][ch] != "pal.disabled"
        ]
        plan = ch_plans[ch]
        if plan is None:
            segments[bb_ax] = get_channel_segments(keys, mode, round(sign[ch]))
            continue

        unit_scale = base_unit_scale * sign[ch]
        if plan["kind"] == "additive_only" and not _keys_are_constant(keys):
            additive_deltas[bb_ax] = compile_modifier_plan(
                plan, 0.0, unit_scale, framerate, value_precision, frame_start=export_frame_start
            )
            segments[bb_ax] = get_channel_segments(keys, mode, round(sign[ch]))
        else:
            const_base_bb = 0.0 if (plan["kind"] == "full_replace" or not keys) else (keys[0][1].co.y * unit_scale)
            static_overrides[bb_ax] = compile_modifier_plan(
                plan, const_base_bb, unit_scale, framerate, value_precision, frame_start=export_frame_start
            )

    if static_overrides and 0.0 not in mode_dict:
        mode_dict[0.0] = {"vector": ["pal.disabled", "pal.disabled", "pal.disabled"]}

    axis_timeline = [[], [], []]
    out_dict = {}
    for time in sorted(mode_dict.keys()):
        keyframes = mode_dict[time]["vector"]

        vector = ["pal.disabled"] * 3
        for channel in channel_indices:
            bb_ax = bb_channel[channel]
            if bb_ax in static_overrides:
                if time == 0.0:
                    vector[bb_ax] = static_overrides[bb_ax]
                continue
            if keyframes[channel] == "pal.disabled":
                continue
            value = keyframes[channel].co.y
            if mode == "position":
                value *= 4
            if mode in ["rotation", 'bend']:
                value = math.degrees(value)
            num_val = round(value * sign[channel], value_precision)
            if bb_ax in additive_deltas:
                vector[bb_ax] = _add_molang_values(num_val, additive_deltas[bb_ax], value_precision)
            else:
                vector[bb_ax] = num_val

        if all(v == "pal.disabled" for v in vector):
            continue

        active_easings = {}
        active_args = {}
        active_count = 0
        for index, axis in enumerate(('X', 'Y', 'Z')):
            if vector[index] == "pal.disabled":
                continue
            active_count += 1
            if index in static_overrides:
                easing, easing_args = ('linear', None)
            else:
                easing, easing_args = segments[index][time]
            axis_timeline[index].append((vector[index], easing, easing_args))
            if easing is not None:
                active_easings[axis] = easing
            if easing_args is not None:
                active_args[axis] = easing_args

        # save final keyframe
        if mode == 'bend':
            # PAL parses strings cleanly in `"vector": [expr, 0, 0]`, whereas `"value"` requires a float.
            entry = {"vector": [vector[0], 0, 0]} if isinstance(vector[0], str) else {"value": vector[0]}
        else:
            entry = {"vector": vector}
        entry.update(_merge_axis_easings(active_easings, active_args, active_count))
        out_dict[time] = entry

    if not out_dict:
        return None
    static_channel = _try_static_channel(axis_timeline, mode)
    if static_channel is not None:
        return static_channel
    return out_dict


def create_emote(rig_object, export_bones, animation_data, molang_modifiers=None):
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

    cm_text = bpy.data.texts.get("custom_models.py")
    custom_models = cm_text.as_module() if cm_text is not None else None

    edit_pivots = {}
    original_mode = rig_object.mode
    try:
        bpy.ops.object.mode_set(mode='EDIT')
        for bone in rig_object.data.edit_bones:
            if bone.name not in export_bones or "_vanilla" in bone.name or (bone.name in default_bones and bone.name.endswith("_bend")):
                continue
            if bone.name not in default_bones:
                edit_pivots[bone.name] = [
                    round(v, value_precision) + 0.0
                    for v in (-bone.head[0] * 4, bone.head[2] * 4, bone.head[1] * 4)
                ]

            if bone.parent is not None and bone.parent.name in export_bones and bone.parent.name != "body" and "_vanilla" not in bone.parent.name:
                parents[bone.name] = bone.parent.name
    finally:
        bpy.ops.object.mode_set(mode=original_mode)

    total_texture_pixels = 0
    for bone_name in export_bones:
        if "_vanilla" in bone_name or (bone_name in default_bones and bone_name.endswith("_bend")):
            continue
        if bone_name in default_bones or bone_name not in edit_pivots:
            continue

        data_bone = rig_object.data.bones.get(bone_name)
        if custom_models is not None and data_bone is not None and data_bone.get("pal_model_role") == "model":
            entry, px_count = custom_models.build_model_entry(
                rig_object, bone_name, value_precision, edit_pivot_pal=edit_pivots[bone_name]
            )
            total_texture_pixels += px_count
            if total_texture_pixels > custom_models.MAX_TEXTURE_PIXELS:
                raise ValueError(
                    f"Combined custom model textures ({total_texture_pixels:,} px) exceed PAL limit ({custom_models.MAX_TEXTURE_PIXELS:,} px)."
                )
            model[bone_name] = entry
        else:
            model[bone_name] = {"pivot": edit_pivots[bone_name]}

    print("Fixing animation data for bedrock...")
    is_vanilla = rig_object.pose.bones["settings"]["vanilla"]
    pose_bone_names = {b.name for b in rig_object.pose.bones}
    for bone_name in export_bones:
        if "_vanilla" in bone_name or (bone_name in default_bones and bone_name.endswith("_bend")):
            continue

        if bone_name not in pose_bone_names:
            print(bone_name, "doesn't exist!")
            continue

        if custom_models is not None and custom_models.is_constant_model_bone(rig_object, bone_name):
            bone_anim = custom_models.build_constant_bone_channels(rig_object, bone_name, value_precision)
            if bone_anim:
                emote["animations"][action.name]["bones"][bone_name] = bone_anim
            continue

        bone_anim = {}
        for mode in ["position", "rotation", "bend", "scale"]:
            if is_vanilla and (mode == "bend" or (bone_name == "torso_bend" and mode == "rotation")):
                continue

            k = write_mode(
                bone_name, mode, animation_data, rig_object, default_bones, export_bones,
                molang_modifiers=molang_modifiers,
            )
            if k is None:
                continue
            bone_anim[mode] = k
        if bone_anim != {}:
            emote["animations"][action.name]["bones"][bone_name] = bone_anim
    return emote
