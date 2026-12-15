"""Import, spawn, position, configure MoLang, and export PAL custom models."""

import array
import base64
import json
import math
import os
import re
import struct
import tempfile
import zlib
from pathlib import Path

import bmesh
import bpy
from bpy.props import (
    BoolProperty,
    EnumProperty,
    PointerProperty,
    StringProperty,
)
from bpy.types import Operator, Panel, PropertyGroup
from bpy_extras.io_utils import ImportHelper
from mathutils import Euler, Matrix, Vector

MAX_TEXTURE_PIXELS = 2048 * 2048
ATLAS_WIDTH = 1024
RESOURCE_LOCATION_RE = re.compile(r"^([a-z0-9_.-]+:)?[a-z0-9/._-]+$")

CUSTOM_MODEL_COLLECTION = "custom_models"
CUSTOM_BONE_COLLECTION = "custom_models"

STANDARD_PARENT_BONES = (
    "right_item",
    "left_item",
    "right_arm",
    "left_arm",
    "head",
    "torso_bend",
    "torso",
    "waist",
    "body_control",
    "body",
    "right_leg",
    "left_leg",
    "cape",
)

_BUILTIN_EXPORT_BONES = {
    "body", "body_control", "head",
    "left_arm", "right_arm", "left_leg", "right_leg",
    "waist", "torso", "torso_bend", "cape",
    "left_item", "right_item",
}
_DEFAULT_BONES = {
    "body", "head", "left_arm", "left_leg", "right_arm",
    "right_leg", "torso", "left_arm_bend", "left_leg_bend",
    "right_arm_bend", "right_leg_bend", "right_item",
    "left_item", "cape", "cape_bend",
}
_IK_HELPER_BONES = {
    "left_arm_ik_goal", "leftArm_ik_pole",
    "right_arm_ik_goal", "rightArm_ik_pole",
    "left_leg_ik_goal", "leftLeg_ik_pole",
    "right_leg_ik_goal", "rightLeg_ik_pole",
    "head_goal",
}
_KNOWN_BONES = _BUILTIN_EXPORT_BONES | _DEFAULT_BONES | _IK_HELPER_BONES | {"settings"}

# Proper rotation (det = +1) mapping Blender (x, y, z) <-> PAL/MC (-x, z, y).
COORD_T = Matrix((
    (-1.0, 0.0, 0.0),
    (0.0, 0.0, 1.0),
    (0.0, 1.0, 0.0),
))

DIRECTIONS = ("down", "up", "north", "south", "west", "east")
AXES = ("x", "y", "z")
NON_CUBE_SHAPES = {"mesh", "texture_mesh", "billboard", "spline_mesh"}
PRECISION = 10000.0

VANILLA_PRESETS = (
    ("minecraft:trident", "Trident", "minecraft:trident"),
    ("minecraft:carved_pumpkin", "Carved Pumpkin", "minecraft:carved_pumpkin"),
    ("minecraft:diamond_sword", "Diamond Sword", "minecraft:diamond_sword"),
    ("minecraft:lantern", "Lantern", "minecraft:lantern"),
    ("minecraft:torch", "Torch", "minecraft:torch"),
    ("minecraft:shield", "Shield", "minecraft:shield"),
    ("minecraft:apple", "Apple", "minecraft:apple"),
    ("CUSTOM", "Custom ID", "Enter any valid Minecraft/mod resource location"),
)

# PAL rest-space pivot (px) for special entity-rendered items; others default to [0, 8, 0].
VANILLA_SPECIAL_REST_PIVOTS_PAL = {
    "minecraft:trident": (-8.0, -12.0, -8.0),
    "trident": (-8.0, -12.0, -8.0),
}

# Items whose entity/in-hand 3D mesh should come from our custom 3D placeholder instead of MCprep's 2D sprite.
VANILLA_SPECIAL_3D_PLACEHOLDERS = frozenset({
    "minecraft:trident",
    "trident",
    "minecraft:shield",
    "shield",
})

# Minecraft scales player entities by 15/16 (0.9375), so blocks attached to a player rig
# need 16/15 scale to match full 1x1x1 world blocks.
PLAYER_MODEL_WORLD_SCALE = 0.9375
WORLD_BLOCK_SCALE = 1.0 / PLAYER_MODEL_WORLD_SCALE

VANILLA_BLOCK_PRESETS = frozenset({
    "minecraft:carved_pumpkin",
    "carved_pumpkin",
    "minecraft:lantern",
    "lantern",
    "minecraft:torch",
    "torch",
})

# Exact vanilla TridentModel boxes after TridentSpecialRenderer scale(1,-1,-1) and PAL (-8,0,-8) shift,
# expressed relative to the handle pivot [-8, -12, -8] px in Blender units (4 px = 1 BU).
_TRIDENT_LOCAL_BOXES_BL = (
    ("pole", -0.125, 0.125, -0.125, 0.125, -3.75, 2.5),
    ("base", -0.375, 0.375, -0.125, 0.125, 2.5, 3.0),
    ("left_spike", 0.375, 0.625, -0.125, 0.125, 2.75, 3.75),
    ("middle_spike", -0.125, 0.125, -0.125, 0.125, 3.0, 4.0),
    ("right_spike", -0.625, -0.375, -0.125, 0.125, 2.75, 3.75),
)

_SHIELD_LOCAL_BOXES_BL = (
    ("plate", -1.5, 1.5, -0.375, -0.125, -2.75, 2.75),
    ("handle", -0.25, 0.25, -0.125, 1.375, -0.75, 0.75),
)

# Blockbench project format flags matching PAL cbm-editor.tsx.
BB_FORMATS = {
    "java_block": {
        "centered": False, "bone_rig": False, "animated_textures": True,
        "per_texture_uv": lambda p: False, "single_texture": False,
        "single_texture_default": False, "per_group_texture": False,
    },
    "free": {
        "centered": True, "bone_rig": True, "animated_textures": True,
        "per_texture_uv": lambda p: True, "single_texture": False,
        "single_texture_default": False, "per_group_texture": False,
    },
    "bedrock": {
        "centered": True, "bone_rig": True, "animated_textures": True,
        "per_texture_uv": lambda p: bool(p.get("multi_file_ruleset")), "single_texture": True,
        "single_texture_default": False, "per_group_texture": False,
    },
    "bedrock_block": {
        "centered": True, "bone_rig": True, "animated_textures": True,
        "per_texture_uv": lambda p: False, "single_texture": False,
        "single_texture_default": True, "per_group_texture": False,
    },
    "bedrock_old": {
        "centered": True, "bone_rig": True, "animated_textures": True,
        "per_texture_uv": lambda p: False, "single_texture": True,
        "single_texture_default": False, "per_group_texture": False,
    },
    "modded_entity": {
        "centered": True, "bone_rig": True, "animated_textures": False,
        "per_texture_uv": lambda p: False, "single_texture": True,
        "single_texture_default": False, "per_group_texture": False,
    },
    "optifine_entity": {
        "centered": True, "bone_rig": True, "animated_textures": False,
        "per_texture_uv": lambda p: True, "single_texture": False,
        "single_texture_default": True, "per_group_texture": True,
    },
    "optifine_part": {
        "centered": True, "bone_rig": True, "animated_textures": False,
        "per_texture_uv": lambda p: True, "single_texture": False,
        "single_texture_default": True, "per_group_texture": True,
    },
    "skin": {
        "centered": True, "bone_rig": True, "animated_textures": False,
        "per_texture_uv": lambda p: False, "single_texture": True,
        "single_texture_default": False, "per_group_texture": False,
    },
    "geckolib_model": {
        "centered": True, "bone_rig": True, "animated_textures": True,
        "per_texture_uv": lambda p: False, "single_texture": True,
        "single_texture_default": False, "per_group_texture": False,
    },
}

_MOLANG_PROP_FIELDS = (
    "hide_right_hand", "hide_left_hand", "hide_head_gear",
    "hide_cape", "hide_first_person", "custom_visibility",
    "combine_mode",
    "pos_x", "pos_y", "pos_z",
    "rot_x", "rot_y", "rot_z",
    "scale_x", "scale_y", "scale_z",
)

# Caches for dynamic EnumProperty callbacks so Blender C pointers stay valid.
_PARENT_BONE_ITEMS_CACHE = []
_MODEL_BONE_ITEMS_CACHE = []
_MCPREP_MODEL_ITEMS_CACHE = []
_MCPREP_MODEL_ITEMS_KEY = None
_MCPREP_CACHE_GEN = 0
_BONE_TEX_SPECS_CACHE = {}


# ------------------------------------------------------------
# Coordinate & math helpers
# ------------------------------------------------------------

def pal_to_bl(vec):
    """Convert centered PAL pixel coords `(px, py, pz)` to Blender `(bx, by, bz)`."""
    return Vector((-vec[0] / 4.0, vec[2] / 4.0, vec[1] / 4.0))


def bl_to_pal(vec):
    """Convert Blender `(bx, by, bz)` to centered PAL pixel list `[px, py, pz]`."""
    return [-vec[0] * 4.0, vec[2] * 4.0, vec[1] * 4.0]


def _round_vec(vec, precision=4):
    return [round(float(v), precision) + 0.0 for v in vec]


def _tidy(value):
    return round(float(value) * PRECISION) / PRECISION


def euler_matrix_mc(angles_deg):
    """Build 3x3 rotation matrix Rz(z) @ Ry(y) @ Rx(x) from MC degree Euler angles."""
    rx, ry, rz = (math.radians(a) for a in angles_deg)
    return Euler((rx, ry, rz), 'XYZ').to_matrix()


def euler_angles_mc(mat):
    """Decompose 3x3 rotation matrix into `[x, y, z]` degrees in intrinsic ZYX / extrinsic XYZ order."""
    sy = -max(-1.0, min(1.0, mat[2][0]))
    y = math.asin(sy)
    if abs(mat[2][0]) < 0.9999999:
        x = math.atan2(mat[2][1], mat[2][2])
        z = math.atan2(mat[1][0], mat[0][0])
    else:
        x = 0.0
        z = math.atan2(-mat[0][1], mat[1][1])
    return [math.degrees(x), math.degrees(y), math.degrees(z)]


def _turned_about(rot_mat, offset, angles_deg, origin):
    r = euler_matrix_mc(angles_deg)
    shift = Vector(origin) - (r @ Vector(origin))
    return rot_mat @ r, (rot_mat @ shift) + offset


def rotation_dict_mc(angles_deg, origin, rescale=False):
    """Serialize a Minecraft element rotation dict, using short axis/angle form when valid."""
    cleaned = [_tidy(a) for a in angles_deg]
    nonzero = [(i, a) for i, a in enumerate(cleaned) if abs(a) > 1e-4]
    if not nonzero:
        return None

    origin_out = [_tidy(v) + 0.0 for v in origin]
    if len(nonzero) == 1 and abs(nonzero[0][1]) <= 45.0:
        idx, angle = nonzero[0]
        rot = {"origin": origin_out, "axis": AXES[idx], "angle": angle + 0.0}
    else:
        rot = {
            "origin": origin_out,
            "x": cleaned[0] + 0.0,
            "y": cleaned[1] + 0.0,
            "z": cleaned[2] + 0.0,
        }
    if rescale:
        rot["rescale"] = True
    return rot


def _element_rotation_matrix_mc(rot_dict):
    if not rot_dict:
        return Matrix.Identity(3)
    if "axis" in rot_dict and "angle" in rot_dict:
        idx = AXES.index(rot_dict["axis"].lower())
        angles = [0.0, 0.0, 0.0]
        angles[idx] = float(rot_dict["angle"])
        return euler_matrix_mc(angles)
    return euler_matrix_mc([
        float(rot_dict.get("x", 0.0)),
        float(rot_dict.get("y", 0.0)),
        float(rot_dict.get("z", 0.0)),
    ])


def _prebake_single_axis_rescale(from_v, to_v, origin_v, rot_dict):
    """Apply Minecraft single-axis rescale (`1 / cos(angle)`) directly to `from`/`to` bounds."""
    if not rot_dict or not rot_dict.get("rescale"):
        return list(from_v), list(to_v), dict(rot_dict) if rot_dict else None
    if "axis" not in rot_dict or "angle" not in rot_dict:
        out_rot = dict(rot_dict)
        out_rot.pop("rescale", None)
        return list(from_v), list(to_v), out_rot

    angle_rad = math.radians(float(rot_dict["angle"]))
    cos_a = math.cos(angle_rad)
    factor = 1.0 / cos_a if abs(cos_a) > 1e-6 else 1.0
    axis_idx = AXES.index(rot_dict["axis"].lower())

    new_from = list(from_v)
    new_to = list(to_v)
    for i in range(3):
        if i == axis_idx:
            continue
        new_from[i] = origin_v[i] + (from_v[i] - origin_v[i]) * factor
        new_to[i] = origin_v[i] + (to_v[i] - origin_v[i]) * factor

    out_rot = dict(rot_dict)
    out_rot.pop("rescale", None)
    return new_from, new_to, out_rot


# ------------------------------------------------------------
# PNG encoding, decoding & atlas packing (pure stdlib)
# ------------------------------------------------------------

def _png_chunk(tag, data):
    return (
        struct.pack(">I", len(data))
        + tag
        + data
        + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    )


def encode_png_rgba(width, height, top_down_rgba):
    """Encode top-down RGBA bytes (`width * height * 4`) into lossless PNG bytes."""
    stride = width * 4
    rows = bytearray((stride + 1) * height)
    for y in range(height):
        src_start = y * stride
        dst_start = y * (stride + 1)
        rows[dst_start] = 0
        rows[dst_start + 1:dst_start + 1 + stride] = top_down_rgba[src_start:src_start + stride]

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(rows), level=6)
    return b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr) + _png_chunk(b"IDAT", idat) + _png_chunk(b"IEND", b"")


def _configure_pixel_image(img):
    img.colorspace_settings.name = 'sRGB'
    img.alpha_mode = 'STRAIGHT'


def pack_png_image_from_bytes(name, png_bytes):
    """Load PNG bytes into a packed `bpy.data.images` datablock."""
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        tmp.write(png_bytes)
        tmp_path = tmp.name
    try:
        img = bpy.data.images.load(tmp_path, check_existing=False)
        img.name = name
        _configure_pixel_image(img)
        img.pack()
        img.filepath = ""
        img.filepath_raw = ""
        return img
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def pack_png_image_from_path(name, filepath):
    """Load an external PNG file into a packed `bpy.data.images` datablock."""
    raw_bytes = Path(filepath).read_bytes()
    return pack_png_image_from_bytes(name, raw_bytes)


def _image_raw_bytes(img):
    if img.packed_file is not None and img.packed_file.data:
        return bytes(img.packed_file.data)
    if img.filepath:
        abs_path = Path(bpy.path.abspath(img.filepath, library=img.library))
        if abs_path.is_file():
            return abs_path.read_bytes()
    return None


def extract_rgba_top_down(img):
    """Read `(width, height, bytearray)` top-down straight RGBA bytes without sRGB distortion."""
    raw = _image_raw_bytes(img)
    temp_img = None
    temp_path = None
    try:
        if raw is not None:
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
                tmp.write(raw)
                temp_path = tmp.name
            temp_img = bpy.data.images.load(temp_path, check_existing=False)
            temp_img.colorspace_settings.name = 'Non-Color'
            temp_img.alpha_mode = 'STRAIGHT'
            src = temp_img
        else:
            src = img

        w, h = int(src.size[0]), int(src.size[1])
        if w <= 0 or h <= 0:
            raise RuntimeError(f"Image '{img.name}' has invalid dimensions {w}x{h}")

        arr = array.array('f', [0.0]) * (w * h * 4)
        src.pixels.foreach_get(arr)
    finally:
        if temp_img is not None:
            bpy.data.images.remove(temp_img)
        if temp_path is not None and os.path.exists(temp_path):
            os.remove(temp_path)

    stride = w * 4
    out = bytearray(w * h * 4)
    # Blender stores pixels bottom-to-top; flip vertically to PNG top-to-bottom.
    for row_idx in range(h):
        src_row = h - 1 - row_idx
        base_src = src_row * stride
        base_dst = row_idx * stride
        out[base_dst:base_dst + stride] = bytes(
            max(0, min(255, int(arr[base_src + i] * 255.0 + 0.5)))
            for i in range(stride)
        )
    return w, h, out


def _compute_frame(img_w, img_h, tex_spec):
    """Compute `(x, y, width, height)` in top-down pixels for a texture slot's first frame."""
    mcmeta = tex_spec.get("mcmeta")
    if mcmeta is not None:
        side = min(img_w, img_h)
        fw = int(mcmeta.get("width") or (side if "height" not in mcmeta else img_w))
        fh = int(mcmeta.get("height") or (side if "width" not in mcmeta else img_h))
        frames = mcmeta.get("frames") or [0]
        first = frames[0]
        index = first if isinstance(first, int) else int(first.get("index", 0))
        cols = max(1, img_w // fw)
        fx = (index % cols) * fw
        fy = (index // cols) * fh
        return fx, fy, fw, fh

    if tex_spec.get("animated"):
        uv_w = max(1, int(tex_spec.get("uv_width", img_w)))
        uv_h = max(1, int(tex_spec.get("uv_height", img_h)))
        ratio = img_w / img_h
        uv_ratio = uv_w / uv_h
        frames = math.ceil(uv_ratio / ratio - 0.05) if abs(ratio - uv_ratio) > 1e-6 else 1
        if frames > 1:
            fh = max(1, round(img_h / frames))
            order_type = tex_spec.get("frame_order_type", "loop")
            order_str = str(tex_spec.get("frame_order", "")).strip()
            if order_type == "backwards":
                idx = frames - 1
            elif order_type == "custom" and order_str:
                idx = int(order_str.split()[0].split(":")[0])
            else:
                idx = 0
            idx = max(0, min(frames - 1, idx))
            return 0, idx * fh, img_w, fh

    return 0, 0, img_w, img_h


def pack_atlas(pieces):
    """Shelf-pack `(img_w, img_h, rgba_bytes, fx, fy, fw, fh)` pieces into one RGBA PNG atlas."""
    places = []
    atlas_w = 1
    atlas_h = 1
    x = 0
    y = 0
    row_h = 0

    for _iw, _ih, _rgba, _fx, _fy, fw, fh in pieces:
        if x > 0 and x + fw > ATLAS_WIDTH:
            y += row_h
            x = 0
            row_h = 0
        places.append((x, y, fw, fh))
        x += fw
        row_h = max(row_h, fh)
        atlas_w = max(atlas_w, x)
        atlas_h = max(atlas_h, y + fh)

    if atlas_w * atlas_h > MAX_TEXTURE_PIXELS:
        raise ValueError(
            f"Combined atlas size {atlas_w}x{atlas_h} exceeds PAL limit of {MAX_TEXTURE_PIXELS} pixels"
        )

    atlas_rgba = bytearray(atlas_w * atlas_h * 4)
    for piece, (px, py, fw, fh) in zip(pieces, places):
        iw, _ih, src_rgba, fx, fy, _fw, _fh = piece
        src_stride = iw * 4
        dst_stride = atlas_w * 4
        copy_bytes = fw * 4
        for row in range(fh):
            s_off = (fy + row) * src_stride + fx * 4
            d_off = (py + row) * dst_stride + px * 4
            atlas_rgba[d_off:d_off + copy_bytes] = src_rgba[s_off:s_off + copy_bytes]

    return places, atlas_w, atlas_h, encode_png_rgba(atlas_w, atlas_h, atlas_rgba)


def default_uv(direction, from_v, to_v):
    """Return Minecraft's default `[u1, v1, u2, v2]` UV in 0..16 space when omitted."""
    if direction == "down":
        return [from_v[0], 16.0 - to_v[2], to_v[0], 16.0 - from_v[2]]
    if direction == "up":
        return [from_v[0], from_v[2], to_v[0], to_v[2]]
    if direction == "north":
        return [16.0 - to_v[0], 16.0 - to_v[1], 16.0 - from_v[0], 16.0 - from_v[1]]
    if direction == "south":
        return [from_v[0], 16.0 - to_v[1], to_v[0], 16.0 - from_v[1]]
    if direction == "west":
        return [from_v[2], 16.0 - to_v[1], to_v[2], 16.0 - from_v[1]]
    return [16.0 - to_v[2], 16.0 - to_v[1], 16.0 - from_v[2], 16.0 - from_v[1]]


def _remap_uv_to_atlas(uv, place, atlas_w, atlas_h):
    px, py, pw, ph = place
    u1 = ((px + (uv[0] / 16.0) * pw) * 16.0) / atlas_w
    v1 = ((py + (uv[1] / 16.0) * ph) * 16.0) / atlas_h
    u2 = ((px + (uv[2] / 16.0) * pw) * 16.0) / atlas_w
    v2 = ((py + (uv[3] / 16.0) * ph) * 16.0) / atlas_h
    return [_tidy(u1) + 0.0, _tidy(v1) + 0.0, _tidy(u2) + 0.0, _tidy(v2) + 0.0]


# ------------------------------------------------------------
# Blockbench (.bbmodel) & Minecraft Java (.json) parser
# ------------------------------------------------------------

def _sprite_of(value):
    sprite = value.get("sprite") if isinstance(value, dict) else value
    return sprite if isinstance(sprite, str) else None


def _resolve_java_texture(variables, reference):
    if not isinstance(reference, str):
        return None
    seen = set()
    var = reference[1:] if reference.startswith("#") else reference
    while var not in seen:
        seen.add(var)
        sprite = _sprite_of(variables.get(var))
        if sprite is None:
            return None if var == "missing" else (f"#{var}", False)
        if not sprite.startswith("#"):
            return sprite, True
        var = sprite[1:]
    return None


def _list_and_reindex_textures(elements, order, describe_fn):
    rank = {key: i for i, key in enumerate(order)}
    faces = [face for elem in elements for face in elem["faces"].values()]
    keys = sorted({face["texture"] for face in faces}, key=lambda k: rank.get(k, len(order)))
    key_to_idx = {key: str(i) for i, key in enumerate(keys)}
    for face in faces:
        face["texture"] = key_to_idx[face["texture"]]
    return [describe_fn(key) for key in keys]


def _try_locate_pack_texture(json_path, sprite_key):
    if not sprite_key or sprite_key.startswith("#"):
        return None, None
    namespace, rel = sprite_key.split(":", 1) if ":" in sprite_key else ("minecraft", sprite_key)

    p = Path(json_path).resolve()
    for parent in p.parents:
        assets_dir = parent / "assets" / namespace / "textures"
        if assets_dir.is_dir():
            png = assets_dir / f"{rel}.png"
            if png.is_file():
                mcmeta_file = Path(f"{png}.mcmeta")
                mcmeta = None
                if mcmeta_file.is_file():
                    try:
                        mcmeta = json.loads(mcmeta_file.read_text(encoding="utf-8")).get("animation")
                    except Exception:
                        mcmeta = None
                return png, mcmeta
    return None, None


def _read_java_model(data, filepath):
    if not isinstance(data.get("elements"), list):
        parent = data.get("parent")
        if isinstance(parent, str):
            raise ValueError(
                f"This model has no cubes of its own (inherits from {parent}). "
                "Open it in Blockbench and save as .bbmodel, or use a model JSON with elements."
            )
        raise ValueError("This JSON model has no elements.")

    variables = data.get("textures") or {}
    undefined_vars = set()
    untextured = 0
    elements = []

    for elem in data["elements"]:
        faces = {}
        raw_faces = elem.get("faces") or {}
        for direction in DIRECTIONS:
            face = raw_faces.get(direction)
            if not face:
                continue
            resolved = _resolve_java_texture(variables, face.get("texture"))
            if resolved is None:
                untextured += 1
                continue
            key, defined = resolved
            if not defined:
                undefined_vars.add(key)
            face_out = {
                "texture": key,
            }
            if face.get("uv") is not None:
                face_out["uv"] = list(face["uv"])
            if face.get("rotation"):
                face_out["rotation"] = face["rotation"]
            if face.get("tintindex") is not None:
                face_out["tintindex"] = face["tintindex"]
            if face.get("cullface"):
                face_out["cullface"] = face["cullface"]
            faces[direction] = face_out

        if not faces:
            continue

        # Convert Java block model [0..16] into centered PAL space by shifting [-8, 0, -8].
        from_v = [float(v) - s for v, s in zip(elem["from"], (8.0, 0.0, 8.0))]
        to_v = [float(v) - s for v, s in zip(elem["to"], (8.0, 0.0, 8.0))]
        rot = elem.get("rotation")
        if rot is not None:
            rot = dict(rot)
            if "origin" in rot:
                rot["origin"] = [float(v) - s for v, s in zip(rot["origin"], (8.0, 0.0, 8.0))]

        item = {
            "from": from_v,
            "to": to_v,
            "faces": faces,
        }
        if rot:
            item["rotation"] = rot
        shade_override = elem.get("shade_direction_override")
        if shade_override is None and elem.get("shade") is False:
            shade_override = "up"
        if shade_override:
            item["shade_direction_override"] = shade_override
        if elem.get("light_emission"):
            item["light_emission"] = int(elem["light_emission"])
        elements.append(item)

    if not elements:
        raise ValueError("This model has no textured cubes to import.")

    order = []
    for var in variables:
        res = _resolve_java_texture(variables, var)
        if res is not None:
            order.append(res[0])

    def _describe(key):
        png_path, mcmeta = _try_locate_pack_texture(filepath, key)
        if key in undefined_vars:
            display = f"not defined ({key})"
        else:
            display = key
        return {
            "name": display,
            "png_bytes": png_path.read_bytes() if png_path is not None else None,
            "mcmeta": mcmeta,
            "animated": mcmeta is not None,
        }

    textures = _list_and_reindex_textures(elements, order, _describe)
    local_origin = _compute_bottom_center(elements)
    part = {
        "name": Path(filepath).stem,
        "origin_mc": local_origin,
        "parent_part": None,
        "animatable": False,
        "elements": _shift_elements(elements, [-v for v in local_origin]),
    }
    return {
        "name": Path(filepath).stem,
        "format": "Java block model",
        "textures": textures,
        "parts": [part],
        "skipped": 0,
        "untextured": untextured,
    }


def _groups_around_bb(project):
    by_uuid = {g["uuid"]: g for g in (project.get("groups") or []) if isinstance(g, dict) and "uuid" in g}
    around = {}

    def walk(nodes, parents):
        for node in nodes:
            if isinstance(node, str):
                around[node] = parents
            elif isinstance(node, dict):
                grp = by_uuid.get(node.get("uuid"), node)
                children = node.get("children")
                if isinstance(children, list):
                    walk(children, parents + [grp])

    walk(project.get("outliner") or [], [])
    return around, by_uuid


def _default_bb_texture(files, fmt):
    if fmt["single_texture_default"]:
        for idx, f in enumerate(files):
            if f.get("use_as_default"):
                return idx
    if len(files) > 1 and any(f.get("render_mode") == "layered" for f in files):
        for idx in range(len(files) - 1, -1, -1):
            if files[idx].get("visible") is not False:
                return idx
    return 0 if files else None


def _compute_bottom_center(elements):
    xs, ys, zs = [], [], []
    for elem in elements:
        xs.extend((elem["from"][0], elem["to"][0]))
        ys.extend((elem["from"][1], elem["to"][1]))
        zs.extend((elem["from"][2], elem["to"][2]))
    if not xs:
        return [0.0, 0.0, 0.0]
    return [
        (min(xs) + max(xs)) * 0.5,
        min(ys),
        (min(zs) + max(zs)) * 0.5,
    ]


def _shift_elements(elements, delta):
    shifted = []
    for elem in elements:
        item = {
            "from": [v + d for v, d in zip(elem["from"], delta)],
            "to": [v + d for v, d in zip(elem["to"], delta)],
            "faces": {d: dict(f) for d, f in elem["faces"].items()},
        }
        if "rotation" in elem and elem["rotation"]:
            rot = dict(elem["rotation"])
            if "origin" in rot:
                rot["origin"] = [v + d for v, d in zip(rot["origin"], delta)]
            item["rotation"] = rot
        if "shade_direction_override" in elem:
            item["shade_direction_override"] = elem["shade_direction_override"]
        if "light_emission" in elem:
            item["light_emission"] = elem["light_emission"]
        shifted.append(item)
    return shifted


def _read_bbmodel(project, filepath, split_groups=False):
    meta = project.get("meta") or {}
    format_name = meta.get("model_format") or ("bedrock_old" if meta.get("bone_rig") else "java_block")
    fmt = BB_FORMATS.get(format_name)
    if fmt is None:
        raise ValueError(
            f"Unsupported Blockbench format '{format_name}'. "
            "Use File -> Convert Project to Generic Model in Blockbench and save again."
        )

    resolution = project.get("resolution") or {"width": 16, "height": 16}
    files = project.get("textures") or []
    uuid_to_tex_idx = {f.get("uuid"): idx for idx, f in enumerate(files) if f.get("uuid")}
    fallback = _default_bb_texture(files, fmt)
    around, groups_by_uuid = _groups_around_bb(project)
    base_shift = (0.0, 0.0, 0.0) if fmt["centered"] else (-8.0, 0.0, -8.0)

    def _uv_size(file_obj):
        if fmt["per_texture_uv"](project):
            return (
                float(file_obj.get("uv_width") or resolution["width"]),
                float(file_obj.get("uv_height") or resolution["height"]),
            )
        return float(resolution["width"]), float(resolution["height"])

    def _texture_of(face, group):
        if fmt["per_group_texture"] and group and group.get("texture"):
            return uuid_to_tex_idx.get(group["texture"])
        tex_val = face.get("texture")
        if tex_val is None or tex_val is False:
            return None
        own = tex_val if isinstance(tex_val, int) and 0 <= tex_val < len(files) else None
        if fmt["single_texture"] or (fmt["single_texture_default"] and (fmt["per_group_texture"] or own is None)):
            return fallback
        return own

    skipped = 0
    untextured = 0
    raw_cubes = []

    for cube in project.get("elements") or []:
        ctype = cube.get("type", "cube")
        if ctype != "cube":
            if ctype in NON_CUBE_SHAPES:
                skipped += 1
            continue
        if cube.get("export") is False:
            continue

        groups = around.get(cube.get("uuid"), [])
        faces = {}
        raw_faces = cube.get("faces") or {}
        for direction in DIRECTIONS:
            face = raw_faces.get(direction)
            if not face:
                continue
            tex_idx = _texture_of(face, groups[-1] if groups else None)
            if tex_idx is None:
                # Explicitly transparent face vs untextured face
                if face.get("texture") is None:
                    continue
                untextured += 1
                continue
            uv_w, uv_h = _uv_size(files[tex_idx])
            face_out = {"texture": str(tex_idx)}
            if face.get("enabled") is not False and face.get("uv"):
                f_uv = face["uv"]
                face_out["uv"] = [
                    (f_uv[0] * 16.0) / uv_w,
                    (f_uv[1] * 16.0) / uv_h,
                    (f_uv[2] * 16.0) / uv_w,
                    (f_uv[3] * 16.0) / uv_h,
                ]
            if face.get("rotation"):
                face_out["rotation"] = face["rotation"]
            if face.get("tint") is not None and face.get("tint") >= 0:
                face_out["tintindex"] = face["tint"]
            if face.get("cullface"):
                face_out["cullface"] = face["cullface"]
            faces[direction] = face_out

        if not faces:
            continue

        inflate = float(cube.get("inflate") or 0.0)
        from_v = [float(v) - inflate + s for v, s in zip(cube["from"], base_shift)]
        to_v = [float(v) + inflate + s for v, s in zip(cube["to"], base_shift)]
        origin_v = [float(v) + s for v, s in zip(cube.get("origin") or (0.0, 0.0, 0.0), base_shift)]
        angles_v = [float(v) for v in (cube.get("rotation") or (0.0, 0.0, 0.0))]

        raw_cubes.append({
            "cube": cube,
            "groups": groups,
            "faces": faces,
            "from": from_v,
            "to": to_v,
            "origin": origin_v,
            "angles": angles_v,
            "rescale": bool(cube.get("rescale", False)),
            "shade_override": cube.get("shade_direction_override") or ("up" if cube.get("shade") is False else None),
            "light_emission": int(cube.get("light_emission") or 0),
        })

    if not raw_cubes:
        raise ValueError("This Blockbench model has no textured cubes to import.")

    all_elements = []
    parts = []

    if not split_groups or not fmt["bone_rig"]:
        for rc in raw_cubes:
            from_v, to_v, origin_v, angles_v = rc["from"], rc["to"], rc["origin"], rc["angles"]
            turning = [g for g in rc["groups"] if any(abs(a) > 1e-6 for a in (g.get("rotation") or ()))] if fmt["bone_rig"] else []
            if turning:
                rot_mat = Matrix.Identity(3)
                offset = Vector((0.0, 0.0, 0.0))
                for g in turning:
                    g_origin = [float(v) + s for v, s in zip(g.get("origin") or (0.0, 0.0, 0.0), base_shift)]
                    rot_mat, offset = _turned_about(rot_mat, offset, g.get("rotation") or (0.0, 0.0, 0.0), g_origin)
                rot_mat, offset = _turned_about(rot_mat, offset, angles_v, origin_v)
                pivot = (rot_mat @ Vector(origin_v)) + offset
                moved = pivot - Vector(origin_v)
                from_v = [_tidy(a + b) for a, b in zip(from_v, moved)]
                to_v = [_tidy(a + b) for a, b in zip(to_v, moved)]
                origin_v = [_tidy(v) for v in pivot]
                angles_v = [_tidy(v) for v in euler_angles_mc(rot_mat)]

            elem = {"from": from_v, "to": to_v, "faces": rc["faces"]}
            rot = rotation_dict_mc(angles_v, origin_v, rc["rescale"])
            if rot:
                elem["rotation"] = rot
            if rc["shade_override"]:
                elem["shade_direction_override"] = rc["shade_override"]
            if rc["light_emission"]:
                elem["light_emission"] = rc["light_emission"]
            all_elements.append(elem)

        local_origin = _compute_bottom_center(all_elements)
        parts.append({
            "name": Path(filepath).stem,
            "origin_mc": local_origin,
            "parent_part": None,
            "animatable": False,
            "elements": _shift_elements(all_elements, [-v for v in local_origin]),
        })
    else:
        # Build group hierarchy parts; each group becomes its own custom bone under the root part.
        root_name = Path(filepath).stem
        part_map = {}

        def _walk_groups(nodes, parent_part_name):
            for node in nodes:
                if isinstance(node, dict):
                    grp = groups_by_uuid.get(node.get("uuid"), node)
                    g_name = _sanitize_bone_name(grp.get("name") or "group")
                    unique_g = g_name
                    idx = 2
                    while unique_g in part_map or unique_g == root_name:
                        unique_g = f"{g_name}_{idx}"
                        idx += 1
                    g_origin = [float(v) + s for v, s in zip(grp.get("origin") or (0.0, 0.0, 0.0), base_shift)]
                    part_map[unique_g] = {
                        "uuid": grp.get("uuid"),
                        "name": unique_g,
                        "origin_mc": g_origin,
                        "parent_part": parent_part_name,
                        "animatable": True,
                        "elements": [],
                    }
                    children = node.get("children")
                    if isinstance(children, list):
                        _walk_groups(children, unique_g)

        _walk_groups(project.get("outliner") or [], root_name)
        uuid_to_part = {p["uuid"]: p for p in part_map.values() if p["uuid"]}
        root_elements = []

        for rc in raw_cubes:
            elem = {"from": rc["from"], "to": rc["to"], "faces": rc["faces"]}
            rot = rotation_dict_mc(rc["angles"], rc["origin"], rc["rescale"])
            if rot:
                elem["rotation"] = rot
            if rc["shade_override"]:
                elem["shade_direction_override"] = rc["shade_override"]
            if rc["light_emission"]:
                elem["light_emission"] = rc["light_emission"]
            all_elements.append(elem)

            target = None
            for g in reversed(rc["groups"]):
                target = uuid_to_part.get(g.get("uuid"))
                if target is not None:
                    break
            if target is not None:
                target["elements"].append(elem)
            else:
                root_elements.append(elem)

        root_origin = _compute_bottom_center(all_elements)
        parts.append({
            "name": root_name,
            "origin_mc": root_origin,
            "parent_part": None,
            "animatable": False,
            "elements": _shift_elements(root_elements, [-v for v in root_origin]),
        })
        for p in part_map.values():
            p["elements"] = _shift_elements(p["elements"], [-v for v in p["origin_mc"]])
            parts.append(p)

    bb_dir = Path(filepath).resolve().parent

    def _describe_bb(key):
        file_obj = files[int(key)]
        uv_w, uv_h = _uv_size(file_obj)
        src = file_obj.get("source")
        png_bytes = None
        if isinstance(src, str) and src.startswith("data:") and "," in src:
            png_bytes = base64.b64decode(src.split(",", 1)[1])
        else:
            disk_path = file_obj.get("path")
            if disk_path:
                cand = Path(disk_path)
                if not cand.is_absolute():
                    cand = bb_dir / cand
                if cand.is_file():
                    png_bytes = cand.read_bytes()

        folder = file_obj.get("folder")
        tex_name = f"{folder}/{file_obj.get('name', key)}" if folder else file_obj.get("name", f"texture_{key}")
        return {
            "name": tex_name,
            "png_bytes": png_bytes,
            "mcmeta": None,
            "animated": bool(fmt["animated_textures"]),
            "uv_width": uv_w,
            "uv_height": uv_h,
            "frame_order_type": file_obj.get("frame_order_type", "loop"),
            "frame_order": file_obj.get("frame_order", ""),
        }

    textures = _list_and_reindex_textures(all_elements, [str(i) for i in range(len(files))], _describe_bb)
    return {
        "name": Path(filepath).stem,
        "format": f"Blockbench ({format_name})",
        "textures": textures,
        "parts": parts,
        "skipped": skipped,
        "untextured": untextured,
    }


def read_model_file(filepath, split_groups=False):
    """Parse a `.bbmodel` or Java block/item `.json` into normalized PAL parts and textures."""
    path = Path(filepath)
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError(f"{path.name} is not a JSON object.")
    if "meta" in data and isinstance(data["meta"], dict):
        return _read_bbmodel(data, path, split_groups=split_groups)
    return _read_java_model(data, path)


# ------------------------------------------------------------
# Viewport cuboid mesh builder
# ------------------------------------------------------------

def _ensure_collection(name):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
    scene_col = bpy.context.scene.collection
    if col.name not in scene_col.children:
        scene_col.children.link(col)
    col.hide_viewport = False
    return col


def _ensure_placeholder_material(name, color):
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = color
    mat.diffuse_color = color
    return mat


def _build_textured_material(mat_name, image):
    mat = bpy.data.materials.new(name=mat_name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf is None:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")

    if image is not None:
        tex_node = nt.nodes.new("ShaderNodeTexImage")
        tex_node.image = image
        tex_node.interpolation = 'Closest'
        tex_node.location = (-320, 200)
        nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(tex_node.outputs["Alpha"], bsdf.inputs["Alpha"])
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = 0.85
    else:
        bsdf.inputs["Base Color"].default_value = (1.0, 0.2, 0.8, 1.0)
        mat.diffuse_color = (1.0, 0.2, 0.8, 1.0)
    return mat


def _cuboid_corners_mc(elem):
    x0, y0, z0 = elem["from"]
    x1, y1, z1 = elem["to"]
    rot = elem.get("rotation")
    if rot:
        origin = rot.get("origin") or [0.0, 0.0, 0.0]
        f_rescaled, t_rescaled, _ = _prebake_single_axis_rescale((x0, y0, z0), (x1, y1, z1), origin, rot)
        x0, y0, z0 = f_rescaled
        x1, y1, z1 = t_rescaled
        rot_mat = _element_rotation_matrix_mc(rot)
        origin_v = Vector(origin)

        def _xform(pt):
            return origin_v + (rot_mat @ (Vector(pt) - origin_v))
    else:
        def _xform(pt):
            return Vector(pt)

    # Corner order per direction: (TL, BL, BR, TR) CCW from outside.
    return {
        "north": (_xform((x1, y1, z0)), _xform((x1, y0, z0)), _xform((x0, y0, z0)), _xform((x0, y1, z0))),
        "south": (_xform((x0, y1, z1)), _xform((x0, y0, z1)), _xform((x1, y0, z1)), _xform((x1, y1, z1))),
        "west": (_xform((x0, y1, z0)), _xform((x0, y0, z0)), _xform((x0, y0, z1)), _xform((x0, y1, z1))),
        "east": (_xform((x1, y1, z1)), _xform((x1, y0, z1)), _xform((x1, y0, z0)), _xform((x1, y1, z0))),
        "up": (_xform((x0, y1, z0)), _xform((x0, y1, z1)), _xform((x1, y1, z1)), _xform((x1, y1, z0))),
        "down": (_xform((x0, y0, z1)), _xform((x0, y0, z0)), _xform((x1, y0, z0)), _xform((x1, y0, z1))),
    }


def _face_uv_coords(face, direction, elem, tex_spec, img):
    raw_uv = face.get("uv")
    if raw_uv is None:
        raw_uv = default_uv(direction, elem["from"], elem["to"])
    u1, v1, u2, v2 = raw_uv

    if img is not None and img.size[0] > 0 and img.size[1] > 0:
        iw, ih = int(img.size[0]), int(img.size[1])
        fx, fy, fw, fh = _compute_frame(iw, ih, tex_spec)
        u_a = (fx + (u1 / 16.0) * fw) / iw
        u_b = (fx + (u2 / 16.0) * fw) / iw
        v_top = 1.0 - (fy + (v1 / 16.0) * fh) / ih
        v_bot = 1.0 - (fy + (v2 / 16.0) * fh) / ih
    else:
        u_a, u_b = u1 / 16.0, u2 / 16.0
        v_top, v_bot = 1.0 - v1 / 16.0, 1.0 - v2 / 16.0

    # (TL, BL, BR, TR)
    uvs = [(u_a, v_top), (u_a, v_bot), (u_b, v_bot), (u_b, v_top)]
    rot_steps = (int(face.get("rotation") or 0) // 90) % 4
    if rot_steps:
        uvs = [uvs[(i + rot_steps) % 4] for i in range(4)]
    return uvs


def build_cuboid_mesh(mesh_name, elements_local, tex_specs, tex_images):
    """Build a Blender `Mesh` for `elements_local` (relative to object origin)."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    try:
        for elem in elements_local:
            corners_by_dir = _cuboid_corners_mc(elem)
            for direction, face in elem["faces"].items():
                if direction not in corners_by_dir:
                    continue
                tex_idx = int(face["texture"])
                verts = [bm.verts.new(pal_to_bl(pt)) for pt in corners_by_dir[direction]]
                try:
                    bm_face = bm.faces.new(verts)
                except ValueError:
                    continue
                bm_face.material_index = tex_idx
                img = tex_images[tex_idx] if tex_idx < len(tex_images) else None
                spec = tex_specs[tex_idx] if tex_idx < len(tex_specs) else {}
                uvs = _face_uv_coords(face, direction, elem, spec, img)
                for loop, uv in zip(bm_face.loops, uvs):
                    loop[uv_layer].uv = uv

        mesh = bpy.data.meshes.new(mesh_name)
        bm.to_mesh(mesh)
    finally:
        bm.free()

    for idx, img in enumerate(tex_images):
        mesh.materials.append(_build_textured_material(f"{mesh_name}_mat_{idx}", img))
    return mesh


def _build_boxes_mesh(mesh_name, boxes, material):
    bm = bmesh.new()
    try:
        for _name, x0, x1, y0, y1, z0, z1 in boxes:
            verts = [
                bm.verts.new((x0, y0, z0)),
                bm.verts.new((x1, y0, z0)),
                bm.verts.new((x1, y1, z0)),
                bm.verts.new((x0, y1, z0)),
                bm.verts.new((x0, y0, z1)),
                bm.verts.new((x1, y0, z1)),
                bm.verts.new((x1, y1, z1)),
                bm.verts.new((x0, y1, z1)),
            ]
            for idx in (
                (0, 3, 2, 1),
                (4, 5, 6, 7),
                (0, 1, 5, 4),
                (2, 3, 7, 6),
                (0, 4, 7, 3),
                (1, 2, 6, 5),
            ):
                bm.faces.new([verts[i] for i in idx])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new(mesh_name)
        bm.to_mesh(mesh)
    finally:
        bm.free()

    mesh.materials.append(material)
    return mesh


# ------------------------------------------------------------
# MCprep integration & vanilla fallback spawner
# ------------------------------------------------------------

def is_mcprep_available():
    return hasattr(bpy.ops, "mcprep") and hasattr(bpy.context.scene, "mcprep_props")


def get_mcprep_pack_roots(context=None):
    ctx = context or bpy.context
    roots = []
    if hasattr(ctx.scene, "mcprep_texturepack_path"):
        p = Path(bpy.path.abspath(ctx.scene.mcprep_texturepack_path))
        if p.is_dir():
            roots.append(p)
    for addon in ctx.preferences.addons.values():
        prefs = getattr(addon, "preferences", None)
        if prefs is not None and hasattr(prefs, "custom_texturepack_path"):
            p = Path(bpy.path.abspath(prefs.custom_texturepack_path))
            if p.is_dir() and p not in roots:
                roots.append(p)
    return roots


def _mcprep_entry_id(name, filepath):
    raw = Path(str(filepath).replace("\\", "/")).stem if filepath else name
    return re.sub(r"\s+", "_", str(raw).strip().lower())


def _parse_resource_id(parent_id):
    cleaned = parent_id.strip().lower()
    if ":" in cleaned:
        return cleaned.split(":", 1)
    return "minecraft", cleaned


def _vanilla_rest_pivot_pal(parent_id):
    cleaned = parent_id.strip().lower()
    if cleaned in VANILLA_SPECIAL_REST_PIVOTS_PAL:
        return VANILLA_SPECIAL_REST_PIVOTS_PAL[cleaned]
    return (0.0, 8.0, 0.0)


def _is_pure_2d_item_json(json_path):
    try:
        data = json.loads(json_path.read_text(encoding="utf-8-sig"))
    except Exception:
        return False
    if "elements" in data:
        return False
    parent = str(data.get("parent", "")).lower()
    return any(tag in parent for tag in ("generated", "handheld", "item/"))


def _join_spawned_objects(context, objs, target_name):
    meshes = [o for o in objs if o.type == 'MESH']
    if not meshes:
        return None
    if len(meshes) == 1:
        obj = meshes[0]
        obj.name = target_name
        return obj

    bpy.ops.object.select_all(action='DESELECT')
    for o in meshes:
        o.select_set(True)
    context.view_layer.objects.active = meshes[0]
    bpy.ops.object.join()
    obj = context.view_layer.objects.active
    obj.name = target_name
    return obj


def _is_vanilla_block_id(parent_id, props=None):
    cleaned = parent_id.strip().lower()
    if cleaned in VANILLA_SPECIAL_3D_PLACEHOLDERS:
        return False
    if cleaned in VANILLA_BLOCK_PRESETS:
        return True
    _, rel = _parse_resource_id(cleaned)
    if rel.startswith("block/"):
        return True
    if rel.startswith("item/"):
        return False
    if (
        props is not None
        and getattr(props, "vanilla_preset", None) == 'CUSTOM'
        and is_mcprep_available()
        and getattr(props, "mcprep_source", None) == 'BLOCK'
        and getattr(props, "mcprep_pick", None) == cleaned
    ):
        return True
    return False


def _try_spawn_via_mcprep(context, parent_id, rest_pivot_bl, target_name):
    if parent_id.strip().lower() in VANILLA_SPECIAL_3D_PLACEHOLDERS:
        return None, None
    if not is_mcprep_available():
        return None, None

    namespace, rel = _parse_resource_id(parent_id)
    roots = get_mcprep_pack_roots(context)

    model_candidates = []
    tex_candidates = []
    for root in roots:
        models_dir = root / "assets" / namespace / "models"
        textures_dir = root / "assets" / namespace / "textures"
        for sub in (rel, f"block/{rel}", f"item/{rel}_in_hand", f"item/{rel}"):
            cand = models_dir / f"{sub}.json"
            if cand.is_file():
                model_candidates.append(cand)
        for sub in (f"item/{rel}", f"block/{rel}", rel):
            cand = textures_dir / f"{sub}.png"
            if cand.is_file():
                tex_candidates.append(cand)

    # Also consult MCprep's indexed lists if direct path lookup missed.
    scn_props = context.scene.mcprep_props
    short_name = rel.rsplit("/", 1)[-1]
    if not model_candidates and hasattr(scn_props, "model_list"):
        for item in scn_props.model_list:
            if _mcprep_entry_id(item.name, item.filepath) == short_name and os.path.isfile(item.filepath):
                model_candidates.append(Path(item.filepath))
                break
    if not tex_candidates and hasattr(scn_props, "item_list"):
        for item in scn_props.item_list:
            if _mcprep_entry_id(item.name, item.path) == short_name and os.path.isfile(item.path):
                tex_candidates.append(Path(item.path))
                break

    view_layer = context.view_layer
    prev_active = view_layer.objects.active
    prev_mode = prev_active.mode if prev_active is not None else 'OBJECT'
    prev_selected = list(context.selected_objects)

    if prev_active is not None and prev_active.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')

    before_names = {o.name for o in bpy.data.objects}
    spawned_obj = None
    spawn_kind = None

    try:
        for model_path in model_candidates:
            if _is_pure_2d_item_json(model_path):
                continue
            try:
                res = bpy.ops.mcprep.spawn_model(filepath=str(model_path), location=(0.0, 0.0, 0.0), snapping="none")
                if 'FINISHED' in res:
                    parent_folder = Path(str(model_path).replace("\\", "/")).parent.name.lower()
                    spawn_kind = "item_model" if parent_folder == "item" else "block"
                    break
            except Exception:
                continue

        if spawn_kind is None:
            for tex_path in tex_candidates:
                try:
                    res = bpy.ops.mcprep.spawn_item_file(filepath=str(tex_path))
                    if 'FINISHED' in res:
                        spawn_kind = "item"
                        break
                except Exception:
                    continue

        if spawn_kind is not None:
            new_objs = [o for o in bpy.data.objects if o.name not in before_names]
            spawned_obj = _join_spawned_objects(context, new_objs, target_name)
            if spawned_obj is not None:
                # Apply any object-level transform first, then normalize into emote_creator rest-pivot space.
                spawned_obj.data.transform(spawned_obj.matrix_world)
                spawned_obj.matrix_world = Matrix.Identity(4)

                if spawn_kind in ("block", "item_model"):
                    # MCprep block models use 16 px = 1 BU centered at bottom; scale 4x and shift origin to rest_pivot_bl.
                    xform = Matrix.Translation(-rest_pivot_bl) @ Matrix.Scale(4.0, 4)
                else:
                    # MCprep item grid is 1x1 BU in XY plane; map to 4x4 BU standing vertically in XZ plane (det = +64).
                    xform = Matrix((
                        (-4.0, 0.0, 0.0, 0.0),
                        (0.0, 0.0, 4.0, 0.0),
                        (0.0, 4.0, 0.0, 0.0),
                        (0.0, 0.0, 0.0, 1.0),
                    ))
                    for mod in spawned_obj.modifiers:
                        if mod.type == 'SOLIDIFY':
                            mod.thickness *= 4.0
                spawned_obj.data.transform(xform)
                spawned_obj.data.update()
    finally:
        bpy.ops.object.select_all(action='DESELECT')
        for o in prev_selected:
            if o.name in bpy.data.objects:
                o.select_set(True)
        if prev_active is not None and prev_active.name in bpy.data.objects:
            view_layer.objects.active = prev_active
            if prev_mode != 'OBJECT':
                try:
                    bpy.ops.object.mode_set(mode=prev_mode)
                except Exception:
                    pass

    return spawned_obj, spawn_kind


def build_vanilla_placeholder_object(mesh_name, parent_id):
    """Build a fallback placeholder mesh object with origin at the model's rest pivot."""
    cleaned = parent_id.strip().lower()
    if cleaned in ("minecraft:trident", "trident"):
        mat = _ensure_placeholder_material("pal_trident_placeholder", (0.22, 0.68, 0.62, 1.0))
        mesh = _build_boxes_mesh(mesh_name, _TRIDENT_LOCAL_BOXES_BL, mat)
    elif cleaned in ("minecraft:shield", "shield"):
        mat = _ensure_placeholder_material("pal_shield_placeholder", (0.55, 0.42, 0.25, 1.0))
        mesh = _build_boxes_mesh(mesh_name, _SHIELD_LOCAL_BOXES_BL, mat)
    else:
        mat = _ensure_placeholder_material("pal_vanilla_placeholder", (0.85, 0.55, 0.22, 1.0))
        mesh = _build_boxes_mesh(mesh_name, (("block", -2.0, 2.0, -2.0, 2.0, -2.0, 2.0),), mat)

    obj = bpy.data.objects.new(mesh_name, mesh)
    _ensure_collection(CUSTOM_MODEL_COLLECTION).objects.link(obj)
    return obj


# ------------------------------------------------------------
# Armature / bone helpers & export API
# ------------------------------------------------------------

def get_rig(context=None):
    rig = bpy.data.objects.get("export_armature")
    if rig is not None and rig.type == 'ARMATURE':
        return rig
    ctx = context or bpy.context
    active = getattr(ctx, "active_object", None)
    if active is not None and active.type == 'ARMATURE':
        return active
    return None


def _sanitize_bone_name(name):
    cleaned = re.sub(r"[^a-zA-Z0-9_]", "_", name.strip()).strip("_")
    return cleaned or "custom_model"


def _unique_bone_name(rig, desired):
    base = _sanitize_bone_name(desired)
    if base in _KNOWN_BONES or "_vanilla" in base:
        base = f"model_{base}"
    if base not in rig.data.bones:
        return base
    idx = 2
    while f"{base}_{idx}" in rig.data.bones:
        idx += 1
    return f"{base}_{idx}"


def _snapshot_custom_bone_meta(rig):
    snap = {}
    for b in rig.data.bones:
        id_props = {k: b[k] for k in b.keys() if k.startswith("pal_")}
        molang = {}
        if hasattr(b, "pal_molang"):
            for field in _MOLANG_PROP_FIELDS:
                molang[field] = getattr(b.pal_molang, field)
        if id_props or molang:
            snap[b.name] = (id_props, molang)
    return snap


def _restore_custom_bone_meta(rig, snap):
    for bname, (id_props, molang) in snap.items():
        bone = rig.data.bones.get(bname)
        if bone is None:
            continue
        for k, v in id_props.items():
            if k not in bone:
                bone[k] = v
        if molang and hasattr(bone, "pal_molang"):
            for field, val in molang.items():
                if getattr(bone.pal_molang, field) != val:
                    setattr(bone.pal_molang, field, val)


def _edit_armature(rig, fn, object_fn=None):
    """Run `fn(rig.data.edit_bones)` cleanly, preserving mode, selection, and custom bone metadata."""
    view_layer = bpy.context.view_layer
    prev_active = view_layer.objects.active
    prev_mode = prev_active.mode if prev_active is not None else 'OBJECT'
    snap = _snapshot_custom_bone_meta(rig)

    if prev_active is not rig:
        if prev_active is not None and prev_active.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        view_layer.objects.active = rig

    try:
        if rig.mode != 'EDIT':
            bpy.ops.object.mode_set(mode='EDIT')
        result = fn(rig.data.edit_bones)
        bpy.ops.object.mode_set(mode='OBJECT')
        _restore_custom_bone_meta(rig, snap)
        if object_fn is not None:
            object_fn()
        return result
    finally:
        if prev_active is rig:
            if prev_mode != 'OBJECT' and rig.mode != prev_mode:
                bpy.ops.object.mode_set(mode=prev_mode)
        else:
            if rig.mode != 'OBJECT':
                bpy.ops.object.mode_set(mode='OBJECT')
            if prev_active is not None and prev_active.name in bpy.data.objects:
                view_layer.objects.active = prev_active
                if prev_mode != 'OBJECT':
                    try:
                        bpy.ops.object.mode_set(mode=prev_mode)
                    except Exception:
                        pass


def _assign_bone_collection(rig, bone_name):
    bcol = rig.data.collections.get(CUSTOM_BONE_COLLECTION)
    if bcol is None:
        bcol = rig.data.collections.new(CUSTOM_BONE_COLLECTION)
    bcol.is_visible = True
    bone = rig.data.bones.get(bone_name)
    if bone is not None:
        bcol.assign(bone)


def _lock_pose_bone(pose_bone, lock=True):
    pose_bone.rotation_mode = 'XYZ'
    pose_bone.lock_location = (lock, lock, lock)
    pose_bone.lock_rotation = (lock, lock, lock)
    pose_bone.lock_rotation_w = lock
    pose_bone.lock_scale = (lock, lock, lock)


def _bind_object_to_bone(obj, rig, bone_name):
    col = _ensure_collection(CUSTOM_MODEL_COLLECTION)
    for other_col in list(obj.users_collection):
        if other_col != col:
            other_col.objects.unlink(obj)
    if obj.name not in col.objects:
        col.objects.link(obj)

    for vg in list(obj.vertex_groups):
        obj.vertex_groups.remove(vg)
    vg = obj.vertex_groups.new(name=bone_name)
    if len(obj.data.vertices) > 0:
        vg.add(list(range(len(obj.data.vertices))), 1.0, 'REPLACE')

    for mod in list(obj.modifiers):
        if mod.type == 'ARMATURE':
            obj.modifiers.remove(mod)
    mod = obj.modifiers.new(name="Armature", type='ARMATURE')
    mod.object = rig
    mod.use_vertex_groups = True
    mod.use_bone_envelopes = False

    obj["pal_model_bone"] = bone_name


def find_model_object(bone_name):
    for obj in bpy.data.objects:
        if obj.get("pal_model_bone") == bone_name:
            return obj
    return None


def get_custom_pivot_bones(rig):
    if rig is None or rig.type != 'ARMATURE':
        return []
    return [
        b.name for b in rig.data.bones
        if b.name not in _KNOWN_BONES
        and "_vanilla" not in b.name
        and b.get("pal_model_role") != "model"
    ]


def get_model_root_bones(rig):
    if rig is None or rig.type != 'ARMATURE':
        return []
    roots = []
    for b in rig.data.bones:
        if b.get("pal_model_role") == "model" and b.get("pal_model_root") == b.name:
            roots.append(b)
    return roots


def is_model_enabled_for_action(action, root_bone_name):
    if action is None or not hasattr(action, "emote"):
        return False
    for ref in action.emote.custom_models:
        if ref.bone_name == root_bone_name:
            return bool(ref.enabled)
    return False


def sync_model_visibility(rig=None, action=None):
    """Hide custom model objects and model bones excluded from `action` in viewport and render."""
    if rig is None:
        rig = get_rig()
    if rig is None or rig.type != 'ARMATURE':
        return
    if action is None and rig.animation_data is not None:
        action = rig.animation_data.action

    bone_to_objs = {}
    for obj in bpy.data.objects:
        bname = obj.get("pal_model_bone")
        if bname:
            bone_to_objs.setdefault(bname, []).append(obj)

    pose_bones = rig.pose.bones
    for b in rig.data.bones:
        if b.get("pal_model_role") != "model":
            continue
        root = b.get("pal_model_root") or b.name
        enabled = True if action is None else is_model_enabled_for_action(action, root)
        should_hide = not enabled
        for obj in bone_to_objs.get(b.name, ()):
            if obj.hide_viewport != should_hide:
                obj.hide_viewport = should_hide
            if obj.hide_render != should_hide:
                obj.hide_render = should_hide
        pb = pose_bones.get(b.name)
        if pb is not None and hasattr(pb, "hide"):
            if pb.hide != should_hide:
                pb.hide = should_hide
        elif hasattr(b, "hide"):
            if b.hide != should_hide:
                b.hide = should_hide


def set_model_enabled_for_action(action, root_bone_name, enabled=True, rig=None):
    if action is None or not hasattr(action, "emote"):
        return
    updated = False
    for ref in action.emote.custom_models:
        if ref.bone_name == root_bone_name:
            ref.enabled = enabled
            updated = True
            break
    if not updated:
        ref = action.emote.custom_models.add()
        ref.bone_name = root_bone_name
        ref.enabled = enabled
    target_rig = rig if rig is not None else get_rig()
    if target_rig is not None and target_rig.animation_data is not None and target_rig.animation_data.action is action:
        sync_model_visibility(target_rig, action)


def get_excluded_model_bones(rig, action):
    """Return all model bone names whose root is disabled for `action`."""
    excluded = set()
    if rig is None or rig.type != 'ARMATURE':
        return excluded
    for b in rig.data.bones:
        if b.get("pal_model_role") != "model":
            continue
        root = b.get("pal_model_root") or b.name
        if not is_model_enabled_for_action(action, root):
            excluded.add(b.name)
    return excluded


def is_constant_model_bone(rig, bone_name):
    bone = rig.data.bones.get(bone_name) if rig is not None else None
    if bone is None:
        return False
    return bone.get("pal_model_role") == "model" and not bool(bone.get("pal_animatable", False))


def get_constant_model_bones(rig, action):
    result = set()
    if rig is None or rig.type != 'ARMATURE':
        return result
    for b in rig.data.bones:
        if is_constant_model_bone(rig, b.name):
            root = b.get("pal_model_root") or b.name
            if is_model_enabled_for_action(action, root):
                result.add(b.name)
    return result


def _get_bone_texture_specs(bone):
    """Return cached parsed texture specs list for a cuboid model bone."""
    if bone is None or bone.get("pal_model_type") != "cuboid":
        return []
    raw = bone.get("pal_model_data")
    if not raw:
        return []
    cached = _BONE_TEX_SPECS_CACHE.get(bone.name)
    if cached is not None and cached[0] == raw:
        return cached[1]
    data = json.loads(raw)
    specs = data.get("textures") or []
    _BONE_TEX_SPECS_CACHE[bone.name] = (raw, specs)
    return specs


def _missing_textures_for_bone(bone):
    specs = _get_bone_texture_specs(bone)
    if not specs:
        return []
    missing = []
    for idx, tex in enumerate(specs):
        img_name = tex.get("image_name")
        img = bpy.data.images.get(img_name) if img_name else None
        if img is None:
            missing.append((idx, tex.get("name", f"texture_{idx}")))
    return missing


def _molang_visibility_condition(molang):
    if molang is None:
        return ""
    conds = []
    if molang.hide_right_hand:
        conds.append("!q.is_item_equipped('right_hand')")
    if molang.hide_left_hand:
        conds.append("!q.is_item_equipped('left_hand')")
    if molang.hide_head_gear:
        conds.append("!q.has_head_gear")
    if molang.hide_cape:
        conds.append("!q.has_cape")
    if molang.hide_first_person:
        conds.append("!v.is_first_person")
    custom = molang.custom_visibility.strip()
    if custom:
        conds.append(custom)
    if not conds:
        return ""
    if len(conds) == 1:
        return conds[0]
    return " && ".join(f"({c})" if ("||" in c or "?" in c) else c for c in conds)


def _compose_axis_value(base_num, expr, is_scale, combine_mode, vis_cond, precision):
    base = round(float(base_num), precision) + 0.0
    cleaned = (expr or "").strip()
    if cleaned:
        if combine_mode == 'OVERRIDE':
            val = cleaned
        elif is_scale:
            val = cleaned if abs(base - 1.0) < 1e-6 else f"{base} * ({cleaned})"
        else:
            val = cleaned if abs(base) < 1e-6 else f"{base} + ({cleaned})"
    else:
        val = base

    if is_scale and vis_cond:
        val = f"({vis_cond}) ? ({val}) : 0"
    return val


def build_constant_bone_channels(rig, bone_name, value_precision):
    """Build constant/MoLang `position`, `rotation`, `scale` dict for a model-holder bone."""
    bone = rig.data.bones.get(bone_name)
    if bone is None:
        return {}

    obj = find_model_object(bone_name)
    model_type = bone.get("pal_model_type", "vanilla")

    if model_type == "vanilla" and obj is not None:
        m_rel = rig.matrix_world.inverted() @ obj.matrix_world
        loc_bl, rot_quat_bl, scale_bl = m_rel.decompose()
        rest_pivot_bl = Vector(bone.get("pal_model_rest_pivot", (0.0, 0.0, 2.0)))
        delta_bl = loc_bl - rest_pivot_bl
        base_pos = [4.0 * delta_bl.x, 4.0 * delta_bl.z, 4.0 * delta_bl.y]

        r_pal = COORD_T @ rot_quat_bl.to_matrix() @ COORD_T
        e_mc = r_pal.to_euler('XYZ')
        base_rot = [-math.degrees(e_mc.x), -math.degrees(e_mc.y), math.degrees(e_mc.z)]
        base_scale = [scale_bl.x, scale_bl.z, scale_bl.y]
    else:
        base_pos = [0.0, 0.0, 0.0]
        base_rot = [0.0, 0.0, 0.0]
        base_scale = [1.0, 1.0, 1.0]

    molang = getattr(bone, "pal_molang", None)
    combine_mode = molang.combine_mode if molang is not None else 'ADD'
    vis_cond = _molang_visibility_condition(molang)

    pos_exprs = (molang.pos_x, molang.pos_y, molang.pos_z) if molang else ("", "", "")
    rot_exprs = (molang.rot_x, molang.rot_y, molang.rot_z) if molang else ("", "", "")
    scale_exprs = (molang.scale_x, molang.scale_y, molang.scale_z) if molang else ("", "", "")

    pos_vec = [_compose_axis_value(base_pos[i], pos_exprs[i], False, combine_mode, "", value_precision) for i in range(3)]
    rot_vec = [_compose_axis_value(base_rot[i], rot_exprs[i], False, combine_mode, "", value_precision) for i in range(3)]
    scale_vec = [_compose_axis_value(base_scale[i], scale_exprs[i], True, combine_mode, vis_cond, value_precision) for i in range(3)]

    eps = 10.0 ** (-value_precision) * 0.5
    anim = {}
    if not all(isinstance(v, (int, float)) and abs(v) <= eps for v in pos_vec):
        anim["position"] = {"vector": pos_vec}
    if not all(isinstance(v, (int, float)) and abs(v) <= eps for v in rot_vec):
        anim["rotation"] = {"vector": rot_vec}
    if not all(isinstance(v, (int, float)) and abs(v - 1.0) <= eps for v in scale_vec):
        anim["scale"] = {"vector": scale_vec}
    return anim


def _bake_elements_with_transform(elements_local, m_rel, bone_name):
    loc_bl, rot_quat_bl, scale_bl = m_rel.decompose()
    loc_pal = Vector(bl_to_pal(loc_bl))
    s_mc = (float(scale_bl.x), float(scale_bl.z), float(scale_bl.y))
    r_obj_mc = COORD_T @ rot_quat_bl.to_matrix() @ COORD_T
    is_non_uniform = (max(s_mc) / max(1e-6, min(s_mc))) - 1.0 > 1e-3
    has_obj_rot = abs(rot_quat_bl.angle) > 1e-4

    baked = []
    for elem in elements_local:
        from_v = list(elem["from"])
        to_v = list(elem["to"])
        orig_rot = elem.get("rotation")
        origin_v = list(orig_rot.get("origin") or (0.0, 0.0, 0.0)) if orig_rot else [0.0, 0.0, 0.0]

        if orig_rot and orig_rot.get("rescale") and (has_obj_rot or is_non_uniform):
            from_v, to_v, orig_rot = _prebake_single_axis_rescale(from_v, to_v, origin_v, orig_rot)

        if orig_rot and is_non_uniform:
            print(f"WARNING: Non-uniform Object Scale on rotated cube in '{bone_name}' cannot represent shear in Minecraft.")

        from_s = [from_v[i] * s_mc[i] for i in range(3)]
        to_s = [to_v[i] * s_mc[i] for i in range(3)]
        for i in range(3):
            if from_s[i] > to_s[i]:
                from_s[i], to_s[i] = to_s[i], from_s[i]

        origin_s = Vector([origin_v[i] * s_mc[i] for i in range(3)])
        r_elem_mc = _element_rotation_matrix_mc(orig_rot)
        r_total_mc = r_obj_mc @ r_elem_mc

        new_origin = loc_pal + (r_obj_mc @ origin_s)
        shift = new_origin - origin_s
        out_from = [_tidy(from_s[i] + shift[i] + (8.0, 0.0, 8.0)[i]) + 0.0 for i in range(3)]
        out_to = [_tidy(to_s[i] + shift[i] + (8.0, 0.0, 8.0)[i]) + 0.0 for i in range(3)]
        out_origin = [new_origin[i] + (8.0, 0.0, 8.0)[i] for i in range(3)]

        out_elem = {
            "from": out_from,
            "to": out_to,
            "faces": {d: dict(f) for d, f in elem["faces"].items()},
        }
        new_angles = euler_angles_mc(r_total_mc)
        rescale_flag = bool(orig_rot.get("rescale")) if orig_rot else False
        rot_out = rotation_dict_mc(new_angles, out_origin, rescale_flag)
        if rot_out:
            out_elem["rotation"] = rot_out
        if "shade_direction_override" in elem:
            out_elem["shade_direction_override"] = elem["shade_direction_override"]
        if "light_emission" in elem:
            out_elem["light_emission"] = elem["light_emission"]
        baked.append(out_elem)
    return baked


def build_model_entry(rig, bone_name, value_precision, edit_pivot_pal=None):
    """Build `(model_json_dict, texture_pixel_count)` for one custom model bone."""
    bone = rig.data.bones.get(bone_name)
    if bone is None:
        raise ValueError(f"Bone '{bone_name}' not found")

    model_type = bone.get("pal_model_type", "vanilla")
    if model_type == "vanilla":
        parent_id = str(bone.get("pal_model_parent") or "").strip()
        if not RESOURCE_LOCATION_RE.match(parent_id):
            raise ValueError(f"Invalid custom model parent id '{parent_id}' on bone '{bone_name}'")
        rest_pivot_bl = Vector(bone.get("pal_model_rest_pivot", (0.0, 0.0, 2.0)))
        pivot_pal = _round_vec(bl_to_pal(rest_pivot_bl), value_precision)
        return {"pivot": pivot_pal, "parent": parent_id}, 0

    raw_data = bone.get("pal_model_data")
    if not raw_data:
        raise ValueError(f"Cuboid model bone '{bone_name}' is missing stored model data")
    data = json.loads(raw_data)
    elements_local = data.get("elements") or []
    tex_specs = data.get("textures") or []

    obj = find_model_object(bone_name)
    m_rel = (rig.matrix_world.inverted() @ obj.matrix_world) if obj is not None else Matrix.Identity(4)

    if is_constant_model_bone(rig, bone_name) or edit_pivot_pal is None:
        pivot_pal = _round_vec(bl_to_pal(m_rel.translation), value_precision)
    else:
        pivot_pal = _round_vec(edit_pivot_pal, value_precision)

    baked_elements = _bake_elements_with_transform(elements_local, m_rel, bone_name)
    if not baked_elements:
        return {"pivot": pivot_pal}, 0

    missing = _missing_textures_for_bone(bone)
    if missing:
        names = ", ".join(name for _, name in missing)
        raise RuntimeError(f"Model '{bone_name}' is missing PNG texture(s): {names}")

    imgs = [bpy.data.images.get(t["image_name"]) for t in tex_specs]

    # Single-texture whole-frame fast path preserves original PNG bytes directly.
    if len(tex_specs) == 1:
        img = imgs[0]
        iw, ih = int(img.size[0]), int(img.size[1])
        fx, fy, fw, fh = _compute_frame(iw, ih, tex_specs[0])
        raw_png = _image_raw_bytes(img)
        if fx == 0 and fy == 0 and fw == iw and fh == ih and raw_png and raw_png.startswith(b"\x89PNG\r\n\x1a\n"):
            pixel_count = iw * ih
            if pixel_count > MAX_TEXTURE_PIXELS:
                raise ValueError(f"Texture '{img.name}' ({iw}x{ih}) exceeds PAL pixel budget")
            for elem in baked_elements:
                for direction, face in elem["faces"].items():
                    face["texture"] = "#texture"
                    if "uv" not in face:
                        face["uv"] = default_uv(direction, elem["from"], elem["to"])
            return {
                "pivot": pivot_pal,
                "texture": base64.b64encode(raw_png).decode("ascii"),
                "elements": baked_elements,
            }, pixel_count

    pieces = []
    for img, spec in zip(imgs, tex_specs):
        iw, ih, rgba = extract_rgba_top_down(img)
        fx, fy, fw, fh = _compute_frame(iw, ih, spec)
        if fx < 0 or fy < 0 or fx + fw > iw or fy + fh > ih:
            raise ValueError(f"Animation frame for '{spec.get('name')}' does not fit {iw}x{ih}")
        pieces.append((iw, ih, rgba, fx, fy, fw, fh))

    places, atlas_w, atlas_h, atlas_png = pack_atlas(pieces)
    for elem in baked_elements:
        for direction, face in elem["faces"].items():
            tex_idx = int(face["texture"])
            raw_uv = face.get("uv") or default_uv(direction, elem["from"], elem["to"])
            face["uv"] = _remap_uv_to_atlas(raw_uv, places[tex_idx], atlas_w, atlas_h)
            face["texture"] = "#texture"

    return {
        "pivot": pivot_pal,
        "texture": base64.b64encode(atlas_png).decode("ascii"),
        "elements": baked_elements,
    }, atlas_w * atlas_h


def estimate_action_texture_pixels(rig, action):
    """Estimate combined exported texture pixels for enabled cuboid models in `action`."""
    total = 0
    if rig is None or action is None:
        return total
    for bone in rig.data.bones:
        if bone.get("pal_model_role") != "model" or bone.get("pal_model_type") != "cuboid":
            continue
        root = bone.get("pal_model_root") or bone.name
        if not is_model_enabled_for_action(action, root):
            continue
        for spec in _get_bone_texture_specs(bone):
            img = bpy.data.images.get(spec.get("image_name", ""))
            if img is not None and img.size[0] > 0 and img.size[1] > 0:
                _fx, _fy, fw, fh = _compute_frame(int(img.size[0]), int(img.size[1]), spec)
                total += fw * fh
    return total


# ------------------------------------------------------------
# PropertyGroups & dynamic Enum callbacks
# ------------------------------------------------------------

def _parent_bone_items(self, context):
    global _PARENT_BONE_ITEMS_CACHE
    rig = get_rig(context)
    items = []
    seen = set()
    if rig is not None:
        bone_names = {b.name for b in rig.data.bones}
        for name in STANDARD_PARENT_BONES:
            if name in bone_names:
                items.append((name, name, f"Attach under {name}"))
                seen.add(name)
        for name in get_custom_pivot_bones(rig):
            if name not in seen:
                items.append((name, f"{name} (custom)", f"Attach under custom bone {name}"))
                seen.add(name)
        for b in rig.data.bones:
            if b.get("pal_model_role") == "model" and b.get("pal_animatable") and b.name not in seen:
                items.append((b.name, f"{b.name} (model part)", f"Attach under model bone {b.name}"))
                seen.add(b.name)
    if not items:
        items.append(("NONE", "(No bones)", ""))
    _PARENT_BONE_ITEMS_CACHE = items
    return _PARENT_BONE_ITEMS_CACHE


def _model_bone_items(self, context):
    global _MODEL_BONE_ITEMS_CACHE
    rig = get_rig(context)
    roots = get_model_root_bones(rig)
    items = [(b.name, b.name, f"Select {b.name}") for b in roots] if roots else [("NONE", "(None)", "")]
    _MODEL_BONE_ITEMS_CACHE = items
    return _MODEL_BONE_ITEMS_CACHE


def _mcprep_model_items(self, context):
    global _MCPREP_MODEL_ITEMS_CACHE, _MCPREP_MODEL_ITEMS_KEY
    if not is_mcprep_available():
        key = ("UNAVAILABLE",)
        if _MCPREP_MODEL_ITEMS_KEY != key or not _MCPREP_MODEL_ITEMS_CACHE:
            _MCPREP_MODEL_ITEMS_CACHE = [("NONE", "(MCprep not installed)", "")]
            _MCPREP_MODEL_ITEMS_KEY = key
        return _MCPREP_MODEL_ITEMS_CACHE

    ctx = context if (
        context is not None
        and getattr(context, "scene", None) is not None
        and getattr(context, "window_manager", None) is not None
    ) else bpy.context
    props = ctx.window_manager.emote_custom_models
    scn_props = ctx.scene.mcprep_props
    src = props.mcprep_source
    needle = props.mcprep_search.strip().lower()
    src_list = getattr(scn_props, "model_list", None) if src == 'BLOCK' else getattr(scn_props, "item_list", None)
    list_len = len(src_list) if src_list is not None else 0
    first_name = src_list[0].name if list_len else ""
    last_name = src_list[-1].name if list_len else ""
    key = (src, needle, list_len, first_name, last_name, _MCPREP_CACHE_GEN)
    if key == _MCPREP_MODEL_ITEMS_KEY and _MCPREP_MODEL_ITEMS_CACHE:
        return _MCPREP_MODEL_ITEMS_CACHE

    items = []
    seen_ids = set()
    if src == 'BLOCK' and src_list is not None:
        for item in src_list:
            mid = _mcprep_entry_id(item.name, item.filepath)
            if needle and needle not in item.name.lower() and needle not in mid:
                continue
            full_id = f"minecraft:{mid}"
            if full_id in seen_ids:
                continue
            seen_ids.add(full_id)
            items.append((full_id, item.name, item.filepath))
            if len(items) >= 200:
                break
    elif src == 'ITEM' and src_list is not None:
        for item in src_list:
            iid = _mcprep_entry_id(item.name, item.path)
            if needle and needle not in item.name.lower() and needle not in iid:
                continue
            full_id = f"minecraft:{iid}"
            if full_id in seen_ids:
                continue
            seen_ids.add(full_id)
            items.append((full_id, item.name, item.path))
            if len(items) >= 200:
                break

    if not items:
        items.append(("NONE", "(No matches — reload MCprep pack)", ""))
    _MCPREP_MODEL_ITEMS_CACHE = items
    _MCPREP_MODEL_ITEMS_KEY = key
    return _MCPREP_MODEL_ITEMS_CACHE


def _on_vanilla_preset_update(self, context):
    if self.vanilla_preset != 'CUSTOM':
        self.vanilla_parent_id = self.vanilla_preset


def _on_mcprep_pick_update(self, context):
    if self.mcprep_pick != 'NONE':
        self.vanilla_preset = 'CUSTOM'
        self.vanilla_parent_id = self.mcprep_pick


def _on_mcprep_filter_update(self, context):
    items = _mcprep_model_items(self, context)
    picked = getattr(self, "mcprep_pick", "NONE")
    valid_ids = {i[0] for i in items}
    if picked not in valid_ids:
        picked = items[0][0] if items else "NONE"
        if picked != "NONE":
            self.mcprep_pick = picked
            return
    if picked and picked != "NONE":
        self.vanilla_preset = 'CUSTOM'
        self.vanilla_parent_id = picked


class PalModelMolangSettings(PropertyGroup):
    hide_right_hand: BoolProperty(
        name="Hide if Right Hand Equipped",
        default=False,
        options=set(),
        description="Hide model when the player holds an item in the right hand",
    )
    hide_left_hand: BoolProperty(
        name="Hide if Left Hand Equipped",
        default=False,
        options=set(),
        description="Hide model when the player holds an item in the left hand",
    )
    hide_head_gear: BoolProperty(
        name="Hide if Head Armor Equipped",
        default=False,
        options=set(),
        description="Hide model when an item or armor is worn in the head slot",
    )
    hide_cape: BoolProperty(
        name="Hide if Player Has Cape",
        default=False,
        options=set(),
        description="Hide model when the player's skin has a cape",
    )
    hide_first_person: BoolProperty(
        name="Hide in First Person",
        default=False,
        options=set(),
        description="Hide model during the first-person arm render pass",
    )
    custom_visibility: StringProperty(
        name="Visibility Condition",
        default="",
        options=set(),
        description="Optional MoLang boolean expression; model renders when non-zero (e.g. q.is_sneaking)",
    )
    combine_mode: EnumProperty(
        name="Channel Mode",
        items=(
            ('ADD', "Add / Multiply Placement", "Add position/rotation or multiply scale with object placement"),
            ('OVERRIDE', "Replace Placement", "Use only the non-empty MoLang expressions in place of placement values"),
        ),
        default='ADD',
        options=set(),
    )
    pos_x: StringProperty(name="Pos X", default="", options=set(), description="MoLang expression for X position (pixels)")
    pos_y: StringProperty(name="Pos Y", default="", options=set(), description="MoLang expression for Y position (pixels)")
    pos_z: StringProperty(name="Pos Z", default="", options=set(), description="MoLang expression for Z position (pixels)")
    rot_x: StringProperty(name="Rot X", default="", options=set(), description="MoLang expression for X rotation (degrees)")
    rot_y: StringProperty(name="Rot Y", default="", options=set(), description="MoLang expression for Y rotation (degrees)")
    rot_z: StringProperty(name="Rot Z", default="", options=set(), description="MoLang expression for Z rotation (degrees)")
    scale_x: StringProperty(name="Scale X", default="", options=set(), description="MoLang expression for X scale")
    scale_y: StringProperty(name="Scale Y", default="", options=set(), description="MoLang expression for Y scale")
    scale_z: StringProperty(name="Scale Z", default="", options=set(), description="MoLang expression for Z scale")


class EmoteCustomModelsProps(PropertyGroup):
    add_tab: EnumProperty(
        name="Source",
        items=(
            ('IMPORT', "Import (.bbmodel / .json)", "Import a Blockbench or Minecraft Java JSON model"),
            ('VANILLA', "Vanilla / Mod Model", "Attach a vanilla or modded item/block model via parent ID"),
        ),
        default='IMPORT',
        options=set(),
    )
    model_name: StringProperty(
        name="Bone Name",
        default="",
        options=set(),
        description="Name for the new dedicated model bone (leave blank for automatic name)",
    )
    parent_bone: EnumProperty(
        name="Parent",
        items=_parent_bone_items,
        options=set(),
        description="Rig or custom bone to attach the new model bone to",
    )
    snap_to_parent: BoolProperty(
        name="Place at Parent",
        default=True,
        options=set(),
        description="Place the imported/spawned model at the parent bone's location",
    )
    import_groups_as_bones: BoolProperty(
        name="Split .bbmodel Groups into Bones",
        default=False,
        options=set(),
        description="Create animatable child bones for Blockbench groups instead of one rigid model bone",
    )
    vanilla_preset: EnumProperty(
        name="Preset",
        items=VANILLA_PRESETS,
        default='minecraft:trident',
        options=set(),
        update=_on_vanilla_preset_update,
    )
    vanilla_parent_id: StringProperty(
        name="Model ID",
        default="minecraft:trident",
        options=set(),
        description="Minecraft or mod item, block, or resource-pack model ID (e.g. minecraft:trident)",
    )
    mcprep_source: EnumProperty(
        name="MCprep List",
        items=(
            ('BLOCK', "MCprep Blocks", "Pick from MCprep loaded block models"),
            ('ITEM', "MCprep Items", "Pick from MCprep loaded item textures"),
        ),
        default='BLOCK',
        options=set(),
        update=_on_mcprep_filter_update,
    )
    mcprep_search: StringProperty(
        name="Filter",
        default="",
        options=set(),
        description="Filter MCprep models/items by name",
        update=_on_mcprep_filter_update,
    )
    mcprep_pick: EnumProperty(
        name="MCprep Model",
        items=_mcprep_model_items,
        options=set(),
        update=_on_mcprep_pick_update,
    )
    active_model_bone: StringProperty(
        name="Expanded Model",
        default="",
        options=set(),
    )


# ------------------------------------------------------------
# Operators
# ------------------------------------------------------------

class EMOTE_OT_add_control_bone(Operator):
    bl_idname = "emote.add_control_bone"
    bl_label = "Add Control Bone"
    bl_description = "Create a new empty animatable custom pivot bone under the selected parent"
    bl_options = {'REGISTER', 'UNDO'}

    bone_name: StringProperty(
        name="Control Bone Name",
        default="prop_pivot",
    )

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        rig = get_rig(context)
        if rig is None:
            self.report({'ERROR'}, "Armature 'export_armature' not found")
            return {'CANCELLED'}

        props = context.window_manager.emote_custom_models
        parent_name = props.parent_bone
        new_name = _unique_bone_name(rig, self.bone_name or "prop_pivot")

        def _create(edit_bones):
            parent_eb = edit_bones.get(parent_name) if parent_name != 'NONE' else None
            head = Vector(parent_eb.head) if parent_eb is not None else Vector((0.0, 0.0, 0.0))
            eb = edit_bones.new(new_name)
            eb.head = head
            eb.tail = head + Vector((0.0, 0.0, 0.5))
            eb.roll = 0.0
            eb.use_deform = True
            eb.parent = parent_eb

        _edit_armature(rig, _create)
        _assign_bone_collection(rig, new_name)
        rig.pose.bones[new_name].rotation_mode = 'XYZ'
        props.parent_bone = new_name
        self.report({'INFO'}, f"Created control bone '{new_name}'")
        return {'FINISHED'}


class EMOTE_OT_import_custom_model(Operator, ImportHelper):
    bl_idname = "emote.import_custom_model"
    bl_label = "Import Blockbench / Java Model"
    bl_description = "Import a .bbmodel or Minecraft .json model onto a new dedicated model bone"
    bl_options = {'REGISTER', 'UNDO'}

    filename_ext = ".bbmodel"
    filter_glob: StringProperty(default="*.bbmodel;*.json", options={'HIDDEN'})

    def execute(self, context):
        rig = get_rig(context)
        if rig is None:
            self.report({'ERROR'}, "Armature 'export_armature' not found")
            return {'CANCELLED'}

        props = context.window_manager.emote_custom_models
        try:
            parsed = read_model_file(self.filepath, split_groups=props.import_groups_as_bones)
        except Exception as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}

        # Pack any embedded or auto-located PNG textures into bpy.data.images.
        packed_images = []
        tex_specs_meta = []
        for idx, tex in enumerate(parsed["textures"]):
            img = None
            if tex.get("png_bytes") is not None:
                img = pack_png_image_from_bytes(f"pal_tex_{parsed['name']}_{idx}.png", tex["png_bytes"])
            packed_images.append(img)
            tex_specs_meta.append({
                "name": tex["name"],
                "image_name": img.name if img is not None else "",
                "mcmeta": tex.get("mcmeta"),
                "animated": bool(tex.get("animated", False)),
                "uv_width": tex.get("uv_width", 16),
                "uv_height": tex.get("uv_height", 16),
                "frame_order_type": tex.get("frame_order_type", "loop"),
                "frame_order": tex.get("frame_order", ""),
            })

        parts = parsed["parts"]
        root_part = parts[0]
        desired_root = props.model_name.strip() or root_part["name"]
        parent_name = props.parent_bone
        parent_bone = rig.data.bones.get(parent_name) if parent_name != 'NONE' else None

        root_origin_bl = pal_to_bl(root_part["origin_mc"])
        snap_delta_bl = (Vector(parent_bone.head_local) - root_origin_bl) if (props.snap_to_parent and parent_bone is not None) else Vector((0.0, 0.0, 0.0))

        part_to_bone = {}
        created_bones = []
        for idx, part in enumerate(parts):
            bone_name = _unique_bone_name(rig, desired_root if idx == 0 else part["name"])
            part_to_bone[part["name"]] = bone_name
            created_bones.append((bone_name, part))

        root_bone_name = created_bones[0][0]

        def _create_all(edit_bones):
            for idx, (bone_name, part) in enumerate(created_bones):
                p_bl = pal_to_bl(part["origin_mc"]) + snap_delta_bl
                eb = edit_bones.new(bone_name)
                eb.head = p_bl
                eb.tail = p_bl + Vector((0.0, 0.0, 0.5))
                eb.roll = 0.0
                eb.use_deform = True
                if idx == 0:
                    eb.parent = edit_bones.get(parent_name) if parent_name != 'NONE' else None
                else:
                    eb.parent = edit_bones.get(part_to_bone[part["parent_part"]])

        _edit_armature(rig, _create_all)

        prev_obj = None
        for idx, (bone_name, part) in enumerate(created_bones):
            _assign_bone_collection(rig, bone_name)
            pose_bone = rig.pose.bones[bone_name]
            _lock_pose_bone(pose_bone, lock=not part["animatable"])

            bone = rig.data.bones[bone_name]
            bone["pal_model_role"] = "model"
            bone["pal_model_root"] = root_bone_name
            bone["pal_model_type"] = "cuboid"
            bone["pal_animatable"] = bool(part["animatable"])
            bone["pal_model_data"] = json.dumps({
                "elements": part["elements"],
                "textures": tex_specs_meta,
            })

            mesh = build_cuboid_mesh(f"pal_model_{bone_name}", part["elements"], tex_specs_meta, packed_images)
            obj = bpy.data.objects.new(f"pal_model_{bone_name}", mesh)
            obj.location = pal_to_bl(part["origin_mc"]) + snap_delta_bl
            _bind_object_to_bone(obj, rig, bone_name)
            if idx == 0:
                prev_obj = obj
            elif prev_obj is not None:
                obj.parent = prev_obj
                obj.matrix_parent_inverse = prev_obj.matrix_world.inverted()

        if rig.animation_data and rig.animation_data.action:
            set_model_enabled_for_action(rig.animation_data.action, root_bone_name, True)

        props.active_model_bone = root_bone_name
        notes = []
        if parsed["skipped"]:
            notes.append(f"skipped {parsed['skipped']} non-cube shape(s)")
        if parsed["untextured"]:
            notes.append(f"skipped {parsed['untextured']} untextured face(s)")
        missing = [t["name"] for t, img in zip(tex_specs_meta, packed_images) if img is None]
        if missing:
            notes.append(f"pick PNG for: {', '.join(missing)}")
        suffix = f" ({'; '.join(notes)})" if notes else ""
        self.report({'INFO'}, f"Imported '{root_bone_name}'{suffix}")
        return {'FINISHED'}


class EMOTE_OT_add_vanilla_model(Operator):
    bl_idname = "emote.add_vanilla_model"
    bl_label = "Add Vanilla / Mod Model"
    bl_description = "Attach a Minecraft or mod item/block model via PAL's parent field onto a new model bone"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        rig = get_rig(context)
        if rig is None:
            self.report({'ERROR'}, "Armature 'export_armature' not found")
            return {'CANCELLED'}

        props = context.window_manager.emote_custom_models
        parent_id = props.vanilla_parent_id.strip().lower()
        if not RESOURCE_LOCATION_RE.match(parent_id):
            self.report({'ERROR'}, f"Invalid resource location '{parent_id}'")
            return {'CANCELLED'}

        short = parent_id.split(":")[-1].rsplit("/", 1)[-1]
        desired = props.model_name.strip() or short
        bone_name = _unique_bone_name(rig, desired)

        parent_name = props.parent_bone
        parent_bone = rig.data.bones.get(parent_name) if parent_name != 'NONE' else None
        parent_head_bl = Vector(parent_bone.head_local) if parent_bone is not None else None

        rest_pivot_pal = _vanilla_rest_pivot_pal(parent_id)
        rest_pivot_bl = pal_to_bl(rest_pivot_pal)

        def _create(edit_bones):
            eb = edit_bones.new(bone_name)
            eb.head = Vector(rest_pivot_bl)
            eb.tail = Vector(rest_pivot_bl) + Vector((0.0, 0.0, 0.5))
            eb.roll = 0.0
            eb.use_deform = True
            if parent_name != 'NONE':
                eb.parent = edit_bones.get(parent_name)

        _edit_armature(rig, _create)
        _assign_bone_collection(rig, bone_name)
        _lock_pose_bone(rig.pose.bones[bone_name], lock=True)

        mesh_name = f"pal_model_{bone_name}"
        obj, spawn_kind = _try_spawn_via_mcprep(context, parent_id, rest_pivot_bl, mesh_name)
        used_mcprep = obj is not None
        if obj is None:
            obj = build_vanilla_placeholder_object(mesh_name, parent_id)

        is_block = (spawn_kind == "block") or (not used_mcprep and _is_vanilla_block_id(parent_id, props))
        default_scale = (
            (WORLD_BLOCK_SCALE, WORLD_BLOCK_SCALE, WORLD_BLOCK_SCALE)
            if is_block else (1.0, 1.0, 1.0)
        )

        bone = rig.data.bones[bone_name]
        bone["pal_model_role"] = "model"
        bone["pal_model_root"] = bone_name
        bone["pal_model_type"] = "vanilla"
        bone["pal_model_parent"] = parent_id
        bone["pal_model_rest_pivot"] = tuple(rest_pivot_bl)
        bone["pal_model_default_scale"] = default_scale
        bone["pal_animatable"] = False

        obj.scale = Vector(default_scale)
        if props.snap_to_parent and parent_head_bl is not None:
            obj.location = Vector(parent_head_bl)
        else:
            obj.location = Vector((rest_pivot_bl.x, rest_pivot_bl.y, rest_pivot_bl.z * default_scale[2]))
        _bind_object_to_bone(obj, rig, bone_name)
        context.view_layer.update()

        if rig.animation_data and rig.animation_data.action:
            set_model_enabled_for_action(rig.animation_data.action, bone_name, True)

        props.active_model_bone = bone_name
        src_note = " via MCprep" if used_mcprep else " (placeholder)"
        self.report({'INFO'}, f"Added '{parent_id}' on '{bone_name}'{src_note}")
        return {'FINISHED'}


class EMOTE_OT_select_model_mesh(Operator):
    bl_idname = "emote.select_model_mesh"
    bl_label = "Move / Rotate Mesh"
    bl_description = "Switch to Object Mode and select this model's mesh for positioning"

    bone_name: StringProperty()

    def execute(self, context):
        rig = get_rig(context)
        if rig is not None and rig.animation_data is not None and rig.animation_data.action is not None:
            bone = rig.data.bones.get(self.bone_name)
            root = (bone.get("pal_model_root") or bone.name) if bone is not None else self.bone_name
            if not is_model_enabled_for_action(rig.animation_data.action, root):
                self.report({'WARNING'}, f"'{root}' is excluded from the active action; enable it first")
                return {'CANCELLED'}

        obj = find_model_object(self.bone_name)
        if obj is None:
            self.report({'ERROR'}, f"Mesh for '{self.bone_name}' not found")
            return {'CANCELLED'}

        if context.active_object is not None and context.active_object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        bpy.ops.object.select_all(action='DESELECT')
        obj.hide_viewport = False
        obj.hide_set(False)
        obj.select_set(True)
        context.view_layer.objects.active = obj
        return {'FINISHED'}


class EMOTE_OT_select_model_parent_bone(Operator):
    bl_idname = "emote.select_model_parent_bone"
    bl_label = "Animate Parent"
    bl_description = "Switch to Pose Mode on export_armature and select this model's parent bone"

    bone_name: StringProperty()

    def execute(self, context):
        rig = get_rig(context)
        if rig is None or self.bone_name not in rig.data.bones:
            self.report({'ERROR'}, "Bone not found")
            return {'CANCELLED'}

        if context.active_object is not None and context.active_object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        bpy.ops.object.select_all(action='DESELECT')
        rig.select_set(True)
        context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode='POSE')

        bone = rig.data.bones[self.bone_name]
        target = bone.parent if bone.parent is not None else bone
        target_name = target.name
        for col in target.collections:
            c = col
            while c is not None:
                c.is_visible = True
                c = c.parent
        for pb in rig.pose.bones:
            is_target = (pb.name == target_name)
            if is_target and hasattr(pb, "hide"):
                pb.hide = False
            if hasattr(pb, "select"):
                pb.select = is_target
            elif hasattr(pb.bone, "select"):
                pb.bone.select = is_target
        rig.data.bones.active = target
        return {'FINISHED'}


class EMOTE_OT_snap_model_to_parent(Operator):
    bl_idname = "emote.snap_model_to_parent"
    bl_label = "Snap to Parent"
    bl_description = "Move the model object's origin to its parent bone's head"
    bl_options = {'REGISTER', 'UNDO'}

    bone_name: StringProperty()

    def execute(self, context):
        rig = get_rig(context)
        obj = find_model_object(self.bone_name)
        if rig is None or obj is None or self.bone_name not in rig.data.bones:
            self.report({'ERROR'}, "Model or bone not found")
            return {'CANCELLED'}
        bone = rig.data.bones[self.bone_name]
        if bone.parent is None:
            self.report({'WARNING'}, f"'{self.bone_name}' has no parent bone")
            return {'CANCELLED'}
        obj.location = rig.matrix_world @ bone.parent.head_local
        return {'FINISHED'}


class EMOTE_OT_reset_model_transform(Operator):
    bl_idname = "emote.reset_model_transform"
    bl_label = "Reset Transform"
    bl_description = "Reset model rotation and scale, returning it to its parent (or rest position)"
    bl_options = {'REGISTER', 'UNDO'}

    bone_name: StringProperty()

    def execute(self, context):
        rig = get_rig(context)
        obj = find_model_object(self.bone_name)
        if rig is None or obj is None or self.bone_name not in rig.data.bones:
            return {'CANCELLED'}
        bone = rig.data.bones[self.bone_name]
        default_scale = tuple(bone.get("pal_model_default_scale", (1.0, 1.0, 1.0)))
        obj.rotation_euler = (0.0, 0.0, 0.0)
        obj.scale = Vector(default_scale)
        if bone.parent is not None:
            obj.location = rig.matrix_world @ bone.parent.head_local
        elif "pal_model_rest_pivot" in bone:
            rp = Vector(bone["pal_model_rest_pivot"])
            obj.location = rig.matrix_world @ Vector((rp.x, rp.y, rp.z * default_scale[2]))
        else:
            obj.location = rig.matrix_world @ Vector(bone.head_local)
        return {'FINISHED'}


class EMOTE_OT_change_model_parent(Operator):
    bl_idname = "emote.change_model_parent"
    bl_label = "Change Parent Bone"
    bl_description = "Reparent this model bone to another rig or custom bone"
    bl_options = {'REGISTER', 'UNDO'}

    bone_name: StringProperty()
    new_parent: EnumProperty(name="New Parent", items=_parent_bone_items)

    def invoke(self, context, event):
        rig = get_rig(context)
        if rig is not None and self.bone_name in rig.data.bones:
            b = rig.data.bones[self.bone_name]
            if b.parent is not None and b.parent.name in {i[0] for i in _parent_bone_items(self, context)}:
                self.new_parent = b.parent.name
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        rig = get_rig(context)
        if rig is None or self.bone_name not in rig.data.bones:
            return {'CANCELLED'}
        if self.new_parent == self.bone_name:
            self.report({'ERROR'}, "A bone cannot parent itself")
            return {'CANCELLED'}

        def _reparent(edit_bones):
            eb = edit_bones[self.bone_name]
            eb.parent = edit_bones.get(self.new_parent) if self.new_parent != 'NONE' else None

        _edit_armature(rig, _reparent)
        self.report({'INFO'}, f"Parent of '{self.bone_name}' set to '{self.new_parent}'")
        return {'FINISHED'}


class EMOTE_OT_pick_model_texture(Operator, ImportHelper):
    bl_idname = "emote.pick_model_texture"
    bl_label = "Pick Texture PNG"
    bl_description = "Assign a PNG texture (and optional .png.mcmeta) to this model slot"
    bl_options = {'REGISTER', 'UNDO'}

    bone_name: StringProperty()
    tex_index: bpy.props.IntProperty()
    filter_glob: StringProperty(default="*.png;*.mcmeta", options={'HIDDEN'})

    def execute(self, context):
        rig = get_rig(context)
        if rig is None or self.bone_name not in rig.data.bones:
            return {'CANCELLED'}

        bone = rig.data.bones[self.bone_name]
        data = json.loads(bone["pal_model_data"])
        tex_specs = data["textures"]
        spec = tex_specs[self.tex_index]

        picked = Path(self.filepath)
        mcmeta_path = None
        if picked.name.endswith(".mcmeta"):
            mcmeta_path = picked
            png_candidate = Path(str(picked)[:-7])
            if png_candidate.is_file():
                picked = png_candidate
            else:
                self.report({'ERROR'}, "Matching .png file not found next to .mcmeta")
                return {'CANCELLED'}
        else:
            cand = Path(f"{picked}.mcmeta")
            if cand.is_file():
                mcmeta_path = cand

        img = pack_png_image_from_path(f"pal_tex_{self.bone_name}_{self.tex_index}.png", picked)
        spec["image_name"] = img.name
        if mcmeta_path is not None:
            try:
                spec["mcmeta"] = json.loads(mcmeta_path.read_text(encoding="utf-8")).get("animation")
                spec["animated"] = True
            except Exception:
                pass
        bone["pal_model_data"] = json.dumps(data)

        # Rebuild viewport mesh so UVs and material reflect the newly picked texture/mcmeta.
        obj = find_model_object(self.bone_name)
        if obj is not None:
            imgs = [bpy.data.images.get(t.get("image_name", "")) for t in tex_specs]
            new_mesh = build_cuboid_mesh(f"pal_model_{self.bone_name}", data["elements"], tex_specs, imgs)
            old_mesh = obj.data
            obj.data = new_mesh
            if old_mesh.users == 0:
                bpy.data.meshes.remove(old_mesh)

        self.report({'INFO'}, f"Assigned '{picked.name}'")
        return {'FINISHED'}


class EMOTE_OT_remove_custom_model(Operator):
    bl_idname = "emote.remove_custom_model"
    bl_label = "Remove Custom Model"
    bl_description = "Remove this custom model and its dedicated bone(s)"
    bl_options = {'REGISTER', 'UNDO'}

    bone_name: StringProperty()

    def execute(self, context):
        rig = get_rig(context)
        if rig is None:
            return {'CANCELLED'}

        to_remove = [
            b.name for b in rig.data.bones
            if b.get("pal_model_role") == "model" and (b.get("pal_model_root") or b.name) == self.bone_name
        ]
        if not to_remove and self.bone_name in rig.data.bones:
            to_remove = [self.bone_name]

        for bname in to_remove:
            obj = find_model_object(bname)
            if obj is not None:
                mesh = obj.data if obj.type == 'MESH' else None
                mats = list(mesh.materials) if mesh is not None else []
                bpy.data.objects.remove(obj, do_unlink=True)
                if mesh is not None and mesh.users == 0:
                    bpy.data.meshes.remove(mesh)
                for mat in mats:
                    if mat is not None and mat.users == 0 and mat.name.startswith("pal_"):
                        bpy.data.materials.remove(mat)

        def _delete_bones(edit_bones):
            for bname in to_remove:
                eb = edit_bones.get(bname)
                if eb is not None:
                    edit_bones.remove(eb)

        _edit_armature(rig, _delete_bones)
        for bname in to_remove:
            _BONE_TEX_SPECS_CACHE.pop(bname, None)

        for action in bpy.data.actions:
            if not hasattr(action, "emote"):
                continue
            for idx in reversed(range(len(action.emote.custom_models))):
                if action.emote.custom_models[idx].bone_name == self.bone_name:
                    action.emote.custom_models.remove(idx)

        self.report({'INFO'}, f"Removed custom model '{self.bone_name}'")
        return {'FINISHED'}


class EMOTE_OT_toggle_action_model(Operator):
    bl_idname = "emote.toggle_action_model"
    bl_label = "Include in Action"
    bl_description = "Toggle whether this custom model is exported with the active action (excluded models are hidden in viewport and render)"
    bl_options = {'REGISTER', 'UNDO'}

    bone_name: StringProperty()

    def execute(self, context):
        rig = get_rig(context)
        if rig is None or rig.animation_data is None or rig.animation_data.action is None:
            return {'CANCELLED'}
        action = rig.animation_data.action
        new_enabled = not is_model_enabled_for_action(action, self.bone_name)
        if not new_enabled:
            active_obj = context.active_object
            if active_obj is not None and active_obj.mode != 'OBJECT':
                active_bone_name = active_obj.get("pal_model_bone")
                if active_bone_name:
                    active_bone = rig.data.bones.get(active_bone_name)
                    active_root = (
                        (active_bone.get("pal_model_root") or active_bone.name)
                        if active_bone is not None else active_bone_name
                    )
                    if active_root == self.bone_name:
                        bpy.ops.object.mode_set(mode='OBJECT')
        set_model_enabled_for_action(action, self.bone_name, new_enabled, rig=rig)
        return {'FINISHED'}


class EMOTE_OT_reload_mcprep_models(Operator):
    bl_idname = "emote.reload_mcprep_models"
    bl_label = "Reload MCprep"
    bl_description = "Reload block and item lists from MCprep's active resource pack"

    def execute(self, context):
        global _MCPREP_CACHE_GEN, _MCPREP_MODEL_ITEMS_KEY
        if not is_mcprep_available():
            self.report({'WARNING'}, "MCprep addon is not enabled")
            return {'CANCELLED'}
        try:
            bpy.ops.mcprep.reload_models()
        except Exception:
            pass
        try:
            bpy.ops.mcprep.reload_items()
        except Exception:
            pass
        _MCPREP_CACHE_GEN += 1
        _MCPREP_MODEL_ITEMS_KEY = None
        return {'FINISHED'}


# ------------------------------------------------------------
# 3D Viewport N-Panel
# ------------------------------------------------------------

def _draw_molang_section(layout, bone):
    molang = bone.pal_molang
    box = layout.box()
    box.label(text="MoLang Visibility", icon='HIDE_OFF')
    col = box.column(align=True)
    col.prop(molang, "hide_right_hand")
    col.prop(molang, "hide_left_hand")
    col.prop(molang, "hide_head_gear")
    col.prop(molang, "hide_cape")
    col.prop(molang, "hide_first_person")
    box.prop(molang, "custom_visibility")

    ch_box = layout.box()
    ch_box.label(text="MoLang Channels", icon='DRIVER')
    ch_box.prop(molang, "combine_mode", text="Mode")
    for label, attrs in (
        ("Position", ("pos_x", "pos_y", "pos_z")),
        ("Rotation", ("rot_x", "rot_y", "rot_z")),
        ("Scale", ("scale_x", "scale_y", "scale_z")),
    ):
        ch_box.label(text=label)
        row = ch_box.row(align=True)
        for attr in attrs:
            row.prop(molang, attr, text="")


class EMOTE_OT_toggle_molang_panel(Operator):
    bl_idname = "emote.toggle_molang_panel"
    bl_label = "MoLang Settings"
    bl_description = "Show or hide MoLang visibility and channel settings for this model"

    bone_name: StringProperty()

    def execute(self, context):
        props = context.window_manager.emote_custom_models
        props.active_model_bone = "" if props.active_model_bone == self.bone_name else self.bone_name
        return {'FINISHED'}


class VIEW3D_PT_emote_custom_models(Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Emote'
    bl_label = "Custom Models"

    def draw(self, context):
        layout = self.layout
        rig = get_rig(context)
        if rig is None:
            layout.label(text="Armature 'export_armature' not found", icon='ERROR')
            return

        props = context.window_manager.emote_custom_models
        action = rig.animation_data.action if rig.animation_data else None

        add_box = layout.box()
        add_box.row().prop(props, "add_tab", expand=True)
        add_box.prop(props, "model_name")

        parent_row = add_box.row(align=True)
        parent_row.prop(props, "parent_bone")
        parent_row.operator("emote.add_control_bone", text="", icon='ADD')
        add_box.prop(props, "snap_to_parent")

        if props.add_tab == 'IMPORT':
            add_box.prop(props, "import_groups_as_bones")
            add_box.operator("emote.import_custom_model", icon='IMPORT')
        else:
            add_box.prop(props, "vanilla_preset")
            if props.vanilla_preset == 'CUSTOM':
                add_box.prop(props, "vanilla_parent_id")
            if is_mcprep_available():
                mc_box = add_box.box()
                hdr = mc_box.row()
                hdr.label(text="MCprep Resource Pack", icon='PACKAGE')
                hdr.operator("emote.reload_mcprep_models", text="", icon='FILE_REFRESH')
                mc_box.row().prop(props, "mcprep_source", expand=True)
                mc_box.prop(props, "mcprep_search")
                mc_box.prop(props, "mcprep_pick", text="")
            add_box.operator("emote.add_vanilla_model", icon='ADD')

        roots = get_model_root_bones(rig)
        list_box = layout.box()
        list_box.label(text=f"Scene Models ({len(roots)})", icon='OBJECT_DATA')

        if not roots:
            list_box.label(text="No custom models added yet")
        else:
            for bone in roots:
                item_box = list_box.box()
                mtype = bone.get("pal_model_type", "vanilla")
                enabled = is_model_enabled_for_action(action, bone.name) if action else False

                hdr = item_box.row(align=True)
                if action is not None:
                    op = hdr.operator(
                        "emote.toggle_action_model",
                        text="",
                        icon='CHECKBOX_HLT' if enabled else 'CHECKBOX_DEHLT',
                        depress=enabled,
                    )
                    op.bone_name = bone.name
                hdr.label(text=bone.name, icon='BONE_DATA')
                sub_label = bone.get("pal_model_parent") if mtype == "vanilla" else "cuboid"
                hdr.label(text=f"[{sub_label}]")

                p_row = item_box.row(align=True)
                parent_label = bone.parent.name if bone.parent else "<none>"
                p_row.label(text=f"Parent: {parent_label}")
                op = p_row.operator("emote.change_model_parent", text="Reparent")
                op.bone_name = bone.name

                for tex_idx, tex_name in _missing_textures_for_bone(bone):
                    miss_row = item_box.row(align=True)
                    miss_row.label(text=f"Missing: {tex_name}", icon='ERROR')
                    op = miss_row.operator("emote.pick_model_texture", text="Pick PNG")
                    op.bone_name = bone.name
                    op.tex_index = tex_idx

                act_row = item_box.row(align=True)
                move_sub = act_row.row(align=True)
                move_sub.enabled = (action is None or enabled)
                op = move_sub.operator("emote.select_model_mesh", text="Move Mesh", icon='OBJECT_ORIGIN')
                op.bone_name = bone.name
                op = act_row.operator("emote.select_model_parent_bone", text="Animate Parent", icon='POSE_HLT')
                op.bone_name = bone.name

                util_row = item_box.row(align=True)
                op = util_row.operator("emote.snap_model_to_parent", text="Snap")
                op.bone_name = bone.name
                op = util_row.operator("emote.reset_model_transform", text="Reset")
                op.bone_name = bone.name
                op = util_row.operator("emote.remove_custom_model", text="", icon='TRASH')
                op.bone_name = bone.name

                is_expanded = props.active_model_bone == bone.name
                op = item_box.operator(
                    "emote.toggle_molang_panel",
                    text="MoLang Settings",
                    icon='TRIA_DOWN' if is_expanded else 'TRIA_RIGHT',
                    depress=is_expanded,
                )
                op.bone_name = bone.name
                if is_expanded:
                    _draw_molang_section(item_box, bone)

        if action is not None:
            px = estimate_action_texture_pixels(rig, action)
            if px > 0:
                pct = round(100.0 * px / MAX_TEXTURE_PIXELS, 1)
                layout.label(
                    text=f"Textures: {px:,} / {MAX_TEXTURE_PIXELS:,} px ({pct}%)",
                    icon='ERROR' if px > MAX_TEXTURE_PIXELS else 'IMAGE_DATA',
                )


classes = (
    PalModelMolangSettings,
    EmoteCustomModelsProps,
    EMOTE_OT_add_control_bone,
    EMOTE_OT_import_custom_model,
    EMOTE_OT_add_vanilla_model,
    EMOTE_OT_select_model_mesh,
    EMOTE_OT_select_model_parent_bone,
    EMOTE_OT_snap_model_to_parent,
    EMOTE_OT_reset_model_transform,
    EMOTE_OT_change_model_parent,
    EMOTE_OT_pick_model_texture,
    EMOTE_OT_remove_custom_model,
    EMOTE_OT_toggle_action_model,
    EMOTE_OT_reload_mcprep_models,
    EMOTE_OT_toggle_molang_panel,
    VIEW3D_PT_emote_custom_models,
)


def register():
    for cls in classes:
        existing = getattr(bpy.types, cls.__name__, None)
        if existing is not None:
            try:
                bpy.utils.unregister_class(existing)
            except Exception:
                pass
        bpy.utils.register_class(cls)

    bpy.types.Bone.pal_molang = PointerProperty(type=PalModelMolangSettings)
    if hasattr(bpy.types.Scene, "emote_custom_models"):
        del bpy.types.Scene.emote_custom_models
    bpy.types.WindowManager.emote_custom_models = PointerProperty(type=EmoteCustomModelsProps)

    try:
        sync_model_visibility()
    except Exception:
        pass


def unregister():
    if hasattr(bpy.types.WindowManager, "emote_custom_models"):
        del bpy.types.WindowManager.emote_custom_models
    if hasattr(bpy.types.Scene, "emote_custom_models"):
        del bpy.types.Scene.emote_custom_models
    if hasattr(bpy.types.Bone, "pal_molang"):
        del bpy.types.Bone.pal_molang

    for cls in reversed(classes):
        try:
            bpy.utils.unregister_class(cls)
        except Exception:
            pass


if __name__ == "__main__":
    register()
