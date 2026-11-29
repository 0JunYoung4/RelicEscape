"""Preview the v9 monochrome barrier on the approved bridge panorama."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter


ART = Path(__file__).resolve().parents[1] / "assets/concepts/map2-fortress-bridge-v1"
AXIS = 1086
PATCH_ORIGIN = (884, 44)
MOUNT_SIZE = (134, 57)
ROOF_MOUNT_Y, DECK_MOUNT_Y = 87, 384
STREAM_SIZE = (124, 284)
STREAM_TOP = 124
DETAIL = (806, 39, 1366, 514)


def scenery():
    with Image.open(ART / "panorama.png") as original:
        background = original.convert("RGBA")
    with Image.open(ART / "bridge-mono-clean-center.png") as patch:
        background.alpha_composite(patch, PATCH_ORIGIN)
    with Image.open(ART / "energy-mounts-v4.png") as mounted:
        stone = mounted.crop((152, 148, 872, 456)).resize(MOUNT_SIZE, Image.Resampling.LANCZOS)
    shadow = Image.new("RGBA", (MOUNT_SIZE[0] + 24, 32))
    ImageDraw.Draw(shadow).ellipse((9, 7, shadow.width - 9, 24), fill=(8, 20, 23, 136))
    background.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(4)), (AXIS - shadow.width // 2, 420))
    return background, stone


def main():
    background, upper_stone = scenery()
    lower_stone = upper_stone.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    stone_left = AXIS - MOUNT_SIZE[0] // 2
    stream_left = AXIS - STREAM_SIZE[0] // 2
    details, durations = [], []
    with Image.open(ART / "energy-stream-v9-mono-loop.webp") as animation:
        for index in range(animation.n_frames):
            animation.seek(index)
            stream = animation.convert("RGBA").resize(STREAM_SIZE, Image.Resampling.LANCZOS)
            durations.append(animation.info["duration"])
            frame = background.copy()
            frame.alpha_composite(stream, (stream_left, STREAM_TOP))
            frame.alpha_composite(upper_stone, (stone_left, ROOF_MOUNT_Y))
            frame.alpha_composite(lower_stone, (stone_left, DECK_MOUNT_Y))
            if index == 0:
                frame.convert("RGB").save(ART / "bridge-mono-panorama.png", optimize=True)
            details.append(frame.crop(DETAIL).convert("RGB"))
    details[0].save(
        ART / "bridge-mono-detail.webp",
        save_all=True,
        append_images=details[1:],
        duration=durations,
        loop=0,
        lossless=True,
        method=4,
    )


if __name__ == "__main__":
    main()
