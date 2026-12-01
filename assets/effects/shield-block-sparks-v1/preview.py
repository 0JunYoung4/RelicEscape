"""Make the transparent sprite's enlarged timing preview on a dark checkerboard."""

import json
from pathlib import Path

from PIL import Image, ImageDraw


root = Path(__file__).resolve().parent
metadata = json.loads((root / "shield-block-sparks.json").read_text(encoding="utf-8"))
sheet = Image.open(root / metadata["meta"]["image"]).convert("RGBA")
width, height = metadata["meta"]["pixelfx"]["frameSize"]
background = Image.new("RGBA", (width, height), (18, 28, 32, 255))
draw = ImageDraw.Draw(background)
for x in range(0, width, 8):
    for y in range(0, height, 8):
        if (x // 8 + y // 8) % 2:
            draw.rectangle((x, y, x + 7, y + 7), fill=(24, 36, 40, 255))
frames = []
for entry in metadata["frames"]:
    frame = entry["frame"]
    x, y, w, h = (frame[key] for key in ("x", "y", "w", "h"))
    preview = background.copy()
    preview.alpha_composite(sheet.crop((x, y, x + w, y + h)))
    frames.append(preview.convert("RGB").resize((width * 3, height * 3), Image.Resampling.NEAREST))
frames[0].save(root / "preview.webp", save_all=True, append_images=frames[1:],
               duration=[entry["duration"] for entry in metadata["frames"]],
               loop=0, lossless=True)
