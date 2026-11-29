"""Bake the upward bridge barrier into an RGBA sprite sheet and looping WebP."""

from argparse import ArgumentParser
from dataclasses import dataclass
from math import pi, sin, tau
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter


OUTPUT = Path(__file__).resolve().parents[1] / "assets/concepts/map2-fortress-bridge-v1"
SOURCE_CROP = (352, 424, 672, 1320)
WIDTH, HEIGHT = 160, 448
FRAME_COUNT, COLUMNS, FRAME_MS = 24, 6, 50
CENTER_X = WIDTH / 2
HEAD_Y, EMITTER_Y = 12, 434
TRAILS = ((0.02, -1, 47), (0.25, 1, 58), (0.50, -1, 36), (0.75, 1, 46))
FLOW_PACKETS = (
    (0.02, -5, (24, 120), 0.59),
    (0.36, 4, (27, 115), 0.52),
    (0.69, -1, (21, 133), 0.57),
)
PRESSURE_Y = 15
MONOCHROME_BLUE = (13, 29, 47)
CURRENT_PERIOD = 240
CURRENT_BLEND_ROWS = 40


@dataclass(frozen=True)
class EnergyStyle:
    source_crop: tuple[int, int, int, int]
    core_sway: float
    rim_curve: float
    rim_opacity: int


V6_STYLE = EnergyStyle(source_crop=SOURCE_CROP, core_sway=1.0, rim_curve=7, rim_opacity=190)
V7_STYLE = EnergyStyle(source_crop=(392, 272, 632, 1328), core_sway=0.4, rim_curve=2.5, rim_opacity=168)
V8_STYLE = EnergyStyle(source_crop=(392, 342, 632, 1328), core_sway=0.4, rim_curve=2.5, rim_opacity=140)
V9_STYLE = EnergyStyle(source_crop=(392, 342, 632, 1328), core_sway=0.4, rim_curve=2.5, rim_opacity=78)
STYLES = {"v6": V6_STYLE, "v7": V7_STYLE, "v8": V8_STYLE, "v9": V9_STYLE, "v9-mono": V9_STYLE}


def prepare_source(variant="v6"):
    artwork = variant.removesuffix("-mono")
    with Image.open(OUTPUT / f"energy-stream-{artwork}.png") as original:
        source = original.convert("RGBA").crop(STYLES[variant].source_crop)
    source = source.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)

    pixels = []
    for index, (red, green, blue, alpha) in enumerate(source.get_flattened_data()):
        y = index // WIDTH
        above_emitter = max(0, min(1, (EMITTER_Y - 12 - y) / 38))
        bright_rim = max(0, min(1, (green - 32) / 72))
        # Attenuate painted highlights so the rising strands carry the motion.
        shade = 1 - 0.66 * above_emitter * bright_rim
        pixels.append((round(red * shade), round(green * shade), round(blue * shade), alpha))
    source.putdata(pixels)
    return source


def core_offset(y, turn, style=V6_STYLE):
    # A fixed envelope keeps both ends and the central shaft in place.
    height = max(0, min(1, (y - HEAD_Y) / (EMITTER_Y - HEAD_Y)))
    envelope = sin(pi * height) ** 2
    return envelope * style.core_sway * (
        1.7 * sin(tau * (turn + y / 176))
        + 0.8 * sin(tau * (2 * turn + y / 102))
    )


def rim_frame(turn, style=V6_STYLE):
    supersample = 3
    rim = Image.new("RGBA", (WIDTH * supersample, HEIGHT * supersample))
    draw = ImageDraw.Draw(rim)

    for offset, side, length in TRAILS:
        progress = (turn + offset) % 1
        head = EMITTER_Y - (EMITTER_Y - HEAD_Y) * progress
        life = min(1, progress / 0.09, (1 - progress) / 0.14)

        points = []
        for step in range(17):
            portion = step / 16
            y = head + length * portion
            x = CENTER_X + side * (26 + style.rim_curve * sin(y / 29 + offset * tau))
            x += core_offset(y, turn, style)
            points.append((round(x * supersample), round(y * supersample)))

        for step, (start, end) in enumerate(zip(points, points[1:])):
            portion = (step + 0.5) / 16
            y = head + length * portion
            edge_fade = max(0, min(1, (y - HEAD_Y) / 26, (EMITTER_Y - y) / 34))
            profile = sin(pi * portion) ** 1.25
            alpha = round(style.rim_opacity * life * edge_fade * profile)
            if alpha:
                draw.line((start, end), fill=(72, 150, 190, alpha), width=3)

    return rim.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)


def prepare_flow_sprite():
    with Image.open(OUTPUT / "energy-stream-v8-flow-source.png") as original:
        sprite = original.convert("RGBA")
    visible = sprite.getchannel("A").point(lambda alpha: 255 if alpha > 8 else 0)
    bounds = visible.getbbox()
    if bounds is None:
        raise ValueError("The bridge energy flow sprite is empty.")
    sprite = sprite.crop(bounds)
    palette = Image.new("RGB", sprite.size, (90, 157, 207))
    tinted = ImageChops.multiply(sprite.convert("RGB"), palette)
    end_fade = Image.new("L", (1, sprite.height))
    end_fade.putdata([
        round(255 * sin(pi * (row + 0.5) / sprite.height) ** 0.65)
        for row in range(sprite.height)
    ])
    tinted.putalpha(ImageChops.multiply(sprite.getchannel("A"), end_fade.resize(sprite.size)))
    return tinted


def composite_sprite(layer, sprite, size, center, opacity):
    detail = sprite.resize(size, Image.Resampling.LANCZOS)
    detail.putalpha(detail.getchannel("A").point(lambda alpha: round(alpha * opacity)))
    x = round(center[0] - detail.width / 2)
    y = round(center[1] - detail.height / 2)
    layer.alpha_composite(detail, (x, y))


def draw_internal_flow(frame, sprite, turn):
    body_alpha = frame.getchannel("A")
    flow = Image.new("RGBA", frame.size)
    for offset, x_offset, size, strength in FLOW_PACKETS:
        progress = (turn + offset) % 1
        fade = min(1, progress / 0.13, (1 - progress) / 0.14)
        y = EMITTER_Y - (EMITTER_Y - PRESSURE_Y) * progress
        composite_sprite(flow, sprite, size, (CENTER_X + x_offset, y), strength * fade)

    # Keep rising texture inside the existing dark body without widening it.
    flow.putalpha(ImageChops.multiply(flow.getchannel("A"), body_alpha))
    frame.alpha_composite(flow)
    frame.putalpha(body_alpha)

    terminal = sprite.transpose(Image.Transpose.ROTATE_90)
    for offset, _, _, _ in FLOW_PACKETS:
        # The cap responds as each rising packet approaches it.
        progress = ((turn + offset + 0.075) % 1) / 0.16
        if progress < 1:
            width = round(27 + 22 * progress)
            y = PRESSURE_Y + 11 * (1 - progress)
            composite_sprite(frame, terminal, (width, 6), (CENTER_X, y), 0.56 * sin(pi * progress))


def energy_frame(source, turn, style=V6_STYLE, flow_sprite=None):
    mesh = []
    for top in range(0, HEIGHT, 8):
        bottom = min(top + 8, HEIGHT)
        top_offset = core_offset(top, turn, style)
        bottom_offset = core_offset(bottom, turn, style)
        mesh.append((
            (0, top, WIDTH, bottom),
            (
                -top_offset, top, -bottom_offset, bottom,
                WIDTH - bottom_offset, bottom, WIDTH - top_offset, top,
            ),
        ))
    frame = source.transform(source.size, Image.Transform.MESH, mesh, Image.Resampling.BICUBIC)
    frame.alpha_composite(rim_frame(turn, style))
    if flow_sprite is not None:
        draw_internal_flow(frame, flow_sprite, turn)
    return frame


def prepare_current_texture(source):
    # Sample the same painted current as the silhouette. The overlapping rows make
    # the strip tile vertically without a hard horizontal join.
    top = 76
    blue = source.getchannel("B").crop((0, top, WIDTH, top + CURRENT_PERIOD + CURRENT_BLEND_ROWS))
    relief = ImageChops.subtract(blue, blue.filter(ImageFilter.GaussianBlur(13)), scale=0.55, offset=128)
    tile = relief.crop((0, 0, WIDTH, CURRENT_PERIOD))
    blend = Image.new("L", (1, CURRENT_BLEND_ROWS))
    blend.putdata([
        round(255 * sin(pi * row / (2 * (CURRENT_BLEND_ROWS - 1))) ** 2)
        for row in range(CURRENT_BLEND_ROWS)
    ])
    head = relief.crop((0, 0, WIDTH, CURRENT_BLEND_ROWS))
    tail = relief.crop((0, CURRENT_PERIOD, WIDTH, CURRENT_PERIOD + CURRENT_BLEND_ROWS))
    tile.paste(Image.composite(head, tail, blend.resize(head.size)))
    return tile.get_flattened_data()


def cohesive_frame(source, texture, cap, turn, monochrome=False):
    frame = energy_frame(source, turn, V9_STYLE)
    phase = (2 * turn) % 1
    width = round(46 + 22 * phase)
    composite_sprite(
        frame, cap, (width, 8), (CENTER_X, PRESSURE_Y + 8 * (1 - phase)),
        0.39 * sin(pi * phase),
    )

    pixels = []
    frame_pixels = frame.get_flattened_data()
    shift = round(CURRENT_PERIOD * turn)
    for y in range(HEIGHT):
        strength = max(0, min(1, (y - HEAD_Y) / 32, (EMITTER_Y - y) / 44))
        texture_row = (y + shift) % CURRENT_PERIOD * WIDTH
        for x in range(WIDTH):
            red, green, blue, alpha = frame_pixels[y * WIDTH + x]
            variation = (texture[texture_row + x] - 128) * strength * (alpha / 255) ** 2
            if monochrome:
                density = max(0, min(1, 0.90 + 0.007 * variation))
                pixels.append((*MONOCHROME_BLUE, round(alpha * density)))
            else:
                pixels.append((
                    round(max(0, min(255, red + 0.25 * variation))),
                    round(max(0, min(255, green + 0.90 * variation))),
                    round(max(0, min(255, blue + 1.45 * variation))),
                    alpha,
                ))
    frame.putdata(pixels)
    return frame


def main(variant="v6"):
    source = prepare_source(variant)
    style = STYLES[variant]
    if style is V9_STYLE:
        texture = prepare_current_texture(source)
        cap = source.crop((40, PRESSURE_Y - 8, 120, PRESSURE_Y + 12))
        frames = [
            cohesive_frame(source, texture, cap, index / FRAME_COUNT, variant == "v9-mono")
            for index in range(FRAME_COUNT)
        ]
    else:
        flow_sprite = prepare_flow_sprite() if variant == "v8" else None
        frames = [
            energy_frame(source, index / FRAME_COUNT, style, flow_sprite)
            for index in range(FRAME_COUNT)
        ]

    sheet = Image.new("RGBA", (WIDTH * COLUMNS, HEIGHT * (FRAME_COUNT // COLUMNS)))
    for index, frame in enumerate(frames):
        row, column = divmod(index, COLUMNS)
        sheet.paste(frame, (column * WIDTH, row * HEIGHT))
    sheet.save(OUTPUT / f"energy-stream-{variant}-sheet.png", optimize=True)

    frames[0].save(
        OUTPUT / f"energy-stream-{variant}-loop.webp",
        save_all=True,
        append_images=frames[1:],
        duration=FRAME_MS,
        loop=0,
        lossless=True,
        method=4,
    )


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--variant", choices=STYLES, default="v6")
    main(parser.parse_args().variant)
