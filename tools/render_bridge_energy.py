"""Bake the upward bridge barrier into an RGBA sprite sheet and looping WebP."""

from math import pi, sin, tau
from pathlib import Path

from PIL import Image, ImageDraw


OUTPUT = Path(__file__).resolve().parents[1] / "assets/concepts/map2-fortress-bridge-v1"
SOURCE_CROP = (352, 424, 672, 1320)
WIDTH, HEIGHT = 160, 448
FRAME_COUNT, COLUMNS, FRAME_MS = 24, 6, 50
CENTER_X = WIDTH / 2
HEAD_Y, EMITTER_Y = 12, 434
TRAILS = ((0.02, -1, 47), (0.25, 1, 58), (0.50, -1, 36), (0.75, 1, 46))


def prepare_source():
    with Image.open(OUTPUT / "energy-stream-v6.png") as original:
        source = original.convert("RGBA").crop(SOURCE_CROP)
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


def core_offset(y, turn):
    # A fixed envelope keeps both ends and the central shaft in place.
    height = max(0, min(1, (y - HEAD_Y) / (EMITTER_Y - HEAD_Y)))
    envelope = sin(pi * height) ** 2
    return envelope * (
        1.7 * sin(tau * (turn + y / 176))
        + 0.8 * sin(tau * (2 * turn + y / 102))
    )


def rim_frame(turn):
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
            x = CENTER_X + side * (26 + 7 * sin(y / 29 + offset * tau))
            x += core_offset(y, turn)
            points.append((round(x * supersample), round(y * supersample)))

        for step, (start, end) in enumerate(zip(points, points[1:])):
            portion = (step + 0.5) / 16
            y = head + length * portion
            edge_fade = max(0, min(1, (y - HEAD_Y) / 26, (EMITTER_Y - y) / 34))
            profile = sin(pi * portion) ** 1.25
            alpha = round(190 * life * edge_fade * profile)
            if alpha:
                draw.line((start, end), fill=(72, 150, 190, alpha), width=3)

    return rim.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)


def energy_frame(source, turn):
    mesh = []
    for top in range(0, HEIGHT, 8):
        bottom = min(top + 8, HEIGHT)
        top_offset = core_offset(top, turn)
        bottom_offset = core_offset(bottom, turn)
        mesh.append((
            (0, top, WIDTH, bottom),
            (
                -top_offset, top, -bottom_offset, bottom,
                WIDTH - bottom_offset, bottom, WIDTH - top_offset, top,
            ),
        ))
    frame = source.transform(source.size, Image.Transform.MESH, mesh, Image.Resampling.BICUBIC)
    frame.alpha_composite(rim_frame(turn))
    return frame


def main():
    source = prepare_source()
    frames = [energy_frame(source, index / FRAME_COUNT) for index in range(FRAME_COUNT)]

    sheet = Image.new("RGBA", (WIDTH * COLUMNS, HEIGHT * (FRAME_COUNT // COLUMNS)))
    for index, frame in enumerate(frames):
        row, column = divmod(index, COLUMNS)
        sheet.paste(frame, (column * WIDTH, row * HEIGHT))
    sheet.save(OUTPUT / "energy-stream-v6-sheet.png", optimize=True)

    frames[0].save(
        OUTPUT / "energy-stream-v6-loop.webp",
        save_all=True,
        append_images=frames[1:],
        duration=FRAME_MS,
        loop=0,
        lossless=True,
        method=4,
    )


if __name__ == "__main__":
    main()
