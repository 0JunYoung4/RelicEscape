"""Draw the original Korean title lettering and ornaments with Pillow."""

from argparse import ArgumentParser
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont


OUTPUT = Path(__file__).resolve().parents[1] / "assets/ui/title-cards"
SCALE = 3


def diamond(draw, x, y, width, height, ink):
    draw.polygon([(round(px * SCALE), round(py * SCALE)) for px, py in (
        (x - width, y), (x, y - height), (x + width, y), (x, y + height),
    )], fill=ink)


def curved_line(draw, points, ink, width):
    samples = []
    for index in range(33):
        t = index / 32
        weights = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t**2 * (1 - t), t**3)
        samples.append(tuple(round(SCALE * sum(weight * point[axis]
                                               for weight, point in zip(weights, points))) for axis in (0, 1)))
    draw.line(samples, fill=ink, width=round(width * SCALE))


def draw_cavern_ornament(draw, center):
    ink, leaf = (172, 193, 164, 220), (198, 210, 179, 240)
    for side in (-1, 1):
        def stem(points, tone, thickness):
            curved_line(draw, [(center + side * x, y) for x, y in points], tone, thickness)

        stem(((8, 54), (36, 56), (54, 34), (100, 54)), ink, 1.5)
        stem(((23, 53), (47, 37), (60, 35), (64, 38)), leaf, 0.8)
        stem(((9, 113), (39, 107), (67, 122), (113, 111)), ink, 1.25)
        stem(((53, 115), (65, 120), (84, 123), (94, 122)), ink, 0.7)
        diamond(draw, center + side * 102, 54, 2.5, 1.3, leaf)
    diamond(draw, center, 52, 6, 7.5, leaf)
    diamond(draw, center, 114, 4.5, 4, leaf)


def draw_guardian_ornament(draw, center):
    line, edge = (184, 166, 141, 205), (211, 193, 159, 235)
    diamond(draw, center, 77, 6, 4, edge)
    for side in (-1, 1):
        curved_line(draw, [(center + side * x, y) for x, y in (
            (12, 77), (37, 80), (80, 75), (122, 76),
        )], line, 1)
        curved_line(draw, [(center + side * x, y) for x, y in (
            (9, 80), (32, 88), (48, 86), (58, 83),
        )], edge, 0.75)
        diamond(draw, center + side * 124, 76, 2.5, 1.2, line)


def lettering(canvas_size, text, size, tracking, center_y, font_path):
    mask = Image.new("L", canvas_size)
    draw = ImageDraw.Draw(mask)
    font = ImageFont.truetype(str(font_path), size * SCALE)
    advances = [font.getlength(character) for character in text]
    left, top, right, bottom = font.getbbox(text)
    width = right - left + tracking * SCALE * (len(text) - 1)
    x = (canvas_size[0] - width) / 2 - left
    y = center_y * SCALE - (top + bottom) / 2
    for character, advance in zip(text, advances):
        draw.text((round(x), round(y)), character, font=font, fill=255, stroke_width=1)
        x += advance + tracking * SCALE
    return mask


def make_card(filename, text, size, font_path, *, font_size, tracking, text_y, ink, ornament):
    width, height = size
    canvas_size = width * SCALE, height * SCALE
    # A soft local shade keeps the lettering legible against bright scenery.
    shade = Image.new("L", canvas_size)
    draw = ImageDraw.Draw(shade)
    draw.ellipse(tuple(round(point * SCALE) for point in (width * .19, height * .26, width * .81, height * .74)),
                 fill=112)
    canvas = Image.new("RGBA", canvas_size, (7, 11, 14))
    canvas.putalpha(shade.filter(ImageFilter.GaussianBlur(13 * SCALE)))

    text_mask = lettering(canvas_size, text, font_size, tracking, text_y, font_path)
    shadow = Image.new("RGBA", canvas_size, (0, 0, 0))
    shadow.putalpha(text_mask.filter(ImageFilter.MaxFilter(2 * SCALE + 1))
                    .filter(ImageFilter.GaussianBlur(2 * SCALE)))
    canvas.alpha_composite(shadow, (0, 2 * SCALE))
    canvas.paste(ink, mask=text_mask)

    ornaments = Image.new("RGBA", canvas_size)
    ornament(ImageDraw.Draw(ornaments), width / 2)
    canvas.alpha_composite(ornaments)
    canvas.resize(size, Image.Resampling.LANCZOS).save(OUTPUT / filename, optimize=True)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("font", type=Path, help="path to a Korean serif font, such as Windows batang.ttc")
    args = parser.parse_args()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    make_card("green-cavern.png", "녹색 동굴", (624, 164), args.font,
              font_size=44, tracking=4.5, text_y=82, ink=(246, 239, 212, 255), ornament=draw_cavern_ornament)
    make_card("forgotten-guardian.png", "잊혀진 수호자", (536, 112), args.font,
              font_size=35, tracking=3.0, text_y=49, ink=(249, 236, 217, 255), ornament=draw_guardian_ornament)


if __name__ == "__main__":
    main()
