"""Bake the opening wall's painted face and exposed stone edge into sprite poses."""

import json
from math import ceil, cos, floor, radians, sin
from pathlib import Path
import sys

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from opening_cave import BACKDROP_IMAGE, END_WALL_X, GROUND_Y, WORLD_WIDTH
from opening_return_art import BRIDGE_EDGE, BRIDGE_LEFT, ORIGINAL_WALL_LENGTH


SOURCE = ROOT / "assets/terrain/opening-return-wall-fall-v2.png"
OUTPUT = SOURCE.with_stem("opening-return-wall-fall-v3")
POSE_COUNT = 33
FALL_HEADING = radians(40)  # From screen left toward the viewer, in the XZ plane.
CAMERA_ELEVATION = .29
GUTTER = 6
ROW_LIMIT = 2048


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


def build_profile(lit, painted, stone, turn, forward, progress, landing_pixels):
    # The perspective from the near edge exposes more of the rough side during the fall.
    thickness = round((landing_pixels - 26) * turn ** 1.15 + 34 * forward)
    face_width = round(lit.width + (26 - lit.width) * turn ** 1.55)
    exposure = ease(progress / .60)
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
            near_light = round(34 * forward * (1 - y / lit.height))
            # The side meets the cut-out silhouette row by row, including the original rock chips.
            for x, gain in enumerate(shade):
                color = tuple(channel * (gain + near_light) // 255 for channel in edge_pixels[x, y])
                profile.putpixel((first + x, y), (*color, min(255, 75 + x * 87)))
    profile.alpha_composite(face, (thickness, 0))
    return profile, thickness + face_width / 2


def ease(value):
    value = min(1.0, max(0.0, value))
    return value * value * (3 - 2 * value)


def sprite_pose(lit, painted, stone, first, final, angle, progress):
    units = first["size"][1] / lit.height
    thickness_pixels = round(final["size"][1] / units)
    turn, rise = (1, 0) if angle == 90 else (sin(radians(angle)), cos(radians(angle)))
    # Pitch the long axis around the foot into (-X, +Z). Bring the grounded pose
    # onto the side-view floor line as the perspective closes at the end of the fall.
    settle = ease((angle - 63) / (90 - 63))
    leftward = turn * (cos(FALL_HEADING) + settle * (1 - cos(FALL_HEADING)))
    forward = turn * sin(FALL_HEADING) * (1 - settle)
    # Calibrate the focal distance to keep the projected reach close to the resting length.
    focal_length = .86 * lit.height * sin(FALL_HEADING) / (1 - cos(FALL_HEADING))
    depth = forward * ease(angle / 27) / focal_length
    profile, hinge = build_profile(lit, painted, stone, turn, forward, progress, thickness_pixels)
    hinge_offset = -turn * hinge
    # Leave the low edge level with the floor even when the near end is magnified.
    vertical = max(rise - forward * CAMERA_ELEVATION, -hinge_offset * depth)

    def project(u, v):
        # v is negative toward the crown, so its positive Z makes it larger.
        scale = 1 / (1 + depth * v)
        return ((rise * u + leftward * v) * scale,
                (-turn * u + vertical * v) * scale + hinge_offset)

    corners = [project(x - hinge, y - profile.height)
               for x in (0, profile.width) for y in (0, profile.height)]
    left, top = floor(min(x for x, _ in corners)), floor(min(y for _, y in corners))
    right = ceil(max(x for x, _ in corners))
    # Invert the two projected axes, then undo the shared perspective divide.
    determinant = rise * vertical + leftward * turn
    row = top - hinge_offset
    u = (vertical / determinant, -leftward / determinant,
         (vertical * left - leftward * row) / determinant)
    v = (turn / determinant, rise / determinant, (turn * left + rise * row) / determinant)
    w = (-depth * v[0], -depth * v[1], 1 - depth * v[2])
    source_u = tuple((value + hinge * weight) / w[2] for value, weight in zip(u, w))
    source_v = tuple((value + profile.height * weight) / w[2] for value, weight in zip(v, w))
    image = profile.transform(
        (right - left, -top), Image.Transform.PERSPECTIVE,
        (*source_u, *source_v, w[0] / w[2], w[1] / w[2]),
        resample=Image.Resampling.BICUBIC,
    )
    base = first["position"][0] + first["size"][0] / 2
    rest = final["position"][0] + final["size"][0]
    base += (rest - base) * turn
    position = [round(base + left * units, 3), 0]
    size = [image.width * units, image.height * units]
    return image, {"position": position, "size": size}


def bake():
    first = json.loads(SOURCE.with_suffix(".json").read_text(encoding="utf-8"))["frames"][0]
    final = {"position": [BRIDGE_LEFT - END_WALL_X, 0], "size": [ORIGINAL_WALL_LENGTH, BRIDGE_EDGE]}
    with Image.open(SOURCE) as reference:
        lit, painted, stone = wall_materials(reference, first)
    poses = [(lit, {key: first[key] for key in ("start", "position", "size")})]
    for index in range(1, POSE_COUNT):
        progress = index / (POSE_COUNT - 1)
        # Sample at equal times. The small release speed builds into a fast impact.
        angle = 90 * progress * (10 + progress * (18 + 72 * progress)) / 100
        image, metadata = sprite_pose(lit, painted, stone, first, final, angle, progress)
        poses.append((image, {"start": progress, **metadata}))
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
