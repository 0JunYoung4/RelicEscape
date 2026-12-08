"""Bake the opening wall's painted face and exposed stone edge into sprite poses."""

import json
from math import ceil, cos, floor, pi, sin
from pathlib import Path
import sys

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from opening_cave import BACKDROP_IMAGE, END_WALL_X, GROUND_Y, WORLD_WIDTH
from opening_return_art import BRIDGE_EDGE, BRIDGE_LEFT, ORIGINAL_WALL_LENGTH


SOURCE = ROOT / "assets/terrain/opening-return-wall-fall-v2.png"
OUTPUT = SOURCE.with_stem("opening-return-wall-fall-v3")
POSE_ANGLES = (0, 2, 5, 9, 14, 20, 27, 34, 42, 50, 58, 66, 73, 79, 84, 88, 90)
GUTTER = 6
ROW_LIMIT = 1664


def toned(image, gains):
    tables = [round(value * gain) for gain in gains for value in range(256)]
    return image.convert("RGB").point(tables)


def wall_materials(reference, first):
    left, top, width, height = first["source"]
    lit_face = reference.crop((left, top, left + width, top + height))
    backdrop = Image.open(BACKDROP_IMAGE).convert("RGB")
    scale = backdrop.width / WORLD_WIDTH
    left = (END_WALL_X + first["position"][0]) * scale
    top = backdrop.height - (GROUND_Y + first["size"][1]) * scale
    width = first["size"][0] * scale
    height = first["size"][1] * scale
    painted_face = backdrop.transform(
        lit_face.size, Image.Transform.EXTENT, (left, top, left + width, top + height),
        resample=Image.Resampling.BICUBIC,
    )
    # Use the rock immediately to the left of the carved surface for the freshly exposed stone.
    cut_stone = backdrop.crop((round(left) - 115, round(top) + 30,
                               round(left) - 9, round(top + height)))
    return lit_face, toned(painted_face, (.53, .55, .59)), cut_stone


def build_profile(lit, painted, stone, turn, progress, landing_pixels):
    # As the face turns up toward the ground plane, more of the stone's thickness becomes visible.
    thickness = round((landing_pixels - 26) * turn ** 1.15)
    face_width = round(lit.width + (26 - lit.width) * turn ** 1.55)
    exposure = min(1.0, progress / .60)
    exposure = exposure * exposure * (3 - 2 * exposure)
    # Dim the light where the wall detaches, retaining a little light in the original central seam.
    blend_row = [
        round(255 * exposure * min(1, .77 + abs(x / lit.width - .54) * 1.28))
        for x in range(lit.width)
    ]
    blend = Image.frombytes("L", (lit.width, 1), bytes(blend_row)).resize(lit.size)
    face = Image.composite(painted, lit.convert("RGB"), blend)
    face.putalpha(lit.getchannel("A"))
    face = face.resize((face_width, lit.height), Image.Resampling.LANCZOS)
    profile = Image.new("RGBA", (face_width + thickness, lit.height))
    if thickness:
        edge = stone.resize((thickness, lit.height), Image.Resampling.BICUBIC)
        shade = [round(95 + 63 * x / thickness) for x in range(thickness)]
        edge_pixels = edge.load()
        mask = face.getchannel("A").load()
        for y in range(lit.height):
            first = next((x for x in range(face_width) if mask[x, y] >= 128), None)
            if first is None:
                continue
            # The side meets the cut-out silhouette row by row, including the original rock chips.
            for x, gain in enumerate(shade):
                color = tuple(channel * gain // 255 for channel in edge_pixels[x, y])
                profile.putpixel((first + x, y), (*color, min(255, 75 + x * 87)))
    profile.alpha_composite(face, (thickness, 0))
    return profile, thickness + face_width / 2


def sprite_pose(lit, painted, stone, first, final, angle, progress):
    units = first["size"][1] / lit.height
    thickness_pixels = round(final["size"][1] / units)
    s, c = (1, 0) if angle == 90 else (sin(angle * pi / 180), cos(angle * pi / 180))
    profile, hinge = build_profile(lit, painted, stone, s, progress, thickness_pixels)
    # The wall's long axis rotates around its foot. Keep both axis vectors at unit length.
    # The lowest edge stays on the cave floor, so the whole slab lands above it.
    hinge_offset = -s * hinge
    corners = [
        (c * (x - hinge) + s * (y - profile.height),
         -s * (x - hinge) + c * (y - profile.height) + hinge_offset)
        for x in (0, profile.width) for y in (0, profile.height)
    ]
    left, top = floor(min(x for x, _ in corners)), floor(min(y for _, y in corners))
    right, bottom = ceil(max(x for x, _ in corners)), ceil(max(y for _, y in corners))
    image = profile.transform(
        (right - left, bottom - top), Image.Transform.AFFINE,
        (c, -s, c * left - s * (top - hinge_offset) + hinge,
         s, c, s * left + c * (top - hinge_offset) + profile.height),
        resample=Image.Resampling.BICUBIC,
    )
    base = first["position"][0] + first["size"][0] / 2
    rest = final["position"][0] + final["size"][0]
    base += (rest - base) * s
    position = [round(base + left * units, 3), -bottom * units]
    size = [image.width * units, image.height * units]
    return image, {"position": position, "size": size}


def bake():
    entries = json.loads(SOURCE.with_suffix(".json").read_text(encoding="utf-8"))["frames"]
    first = entries[0]
    final = {"position": [BRIDGE_LEFT - END_WALL_X, 0], "size": [ORIGINAL_WALL_LENGTH, BRIDGE_EDGE]}
    with Image.open(SOURCE) as reference:
        lit, painted, stone = wall_materials(reference, first)
    poses = [(lit, {key: first[key] for key in ("start", "position", "size")})]
    for entry, angle in zip(entries[1:], POSE_ANGLES[1:], strict=True):
        image, metadata = sprite_pose(lit, painted, stone, first, final, angle, entry["start"])
        poses.append((image, {"start": entry["start"], **metadata}))
    assert poses[-1][1]["position"] == final["position"]
    assert poses[-1][1]["size"] == final["size"]

    left = top = GUTTER
    row_height = sheet_width = 0
    for image, metadata in poses:
        if left + image.width + GUTTER > ROW_LIMIT:
            left, top = GUTTER, top + row_height + GUTTER
            row_height = 0
        metadata["source"] = [left, top, image.width, image.height]
        left += image.width + GUTTER
        row_height = max(row_height, image.height)
        sheet_width = max(sheet_width, left)
    atlas = Image.new("RGBA", (sheet_width, top + row_height + GUTTER))
    for image, metadata in poses:
        atlas.paste(image, tuple(metadata["source"][:2]))
    atlas.save(OUTPUT, optimize=True)
    layout = {"frames": [metadata for _, metadata in poses]}
    OUTPUT.with_suffix(".json").write_text(json.dumps(layout, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    bake()
