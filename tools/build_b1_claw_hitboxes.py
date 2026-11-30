"""Export visually reviewed, separate pincer boxes in each authored frame."""

from argparse import ArgumentParser
from bisect import bisect_right
import json
from pathlib import Path
import sys

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.b1_body_scale import ROAR_BODY_SCALE
ART = ROOT / "assets/concepts/b1-hermit-crab"
CLAW_NAME = "claw-approach-slam-animation-v2.webp"
SCUTTLE_NAME = "boss-scuttle-poses-v1.png"
JUMP_NAME = "boss-jump-animation-v4.webp"
ROAR_NAME = "roar-v4/boss-roar-sheet.png"

# Both stone pincers reviewed in each of the 19 authored roar poses.
ROAR_CLAWS = (
    ((76,196,196,294), (347,199,468,298)),
    ((88,205,201,300), (346,209,464,300)),
    ((86,207,198,301), (346,215,467,307)),
    ((88,231,203,308), (345,230,462,307)),
    ((90,239,206,310), (334,238,464,313)),
    ((90,231,207,307), (333,239,460,307)),
    ((76,200,196,291), (344,216,457,305)),
    ((70,192,197,289), (343,215,465,306)),
    ((40,144,180,236), (344,177,475,263)),
    ((48,146,182,231), (341,166,476,244)),
    ((45,146,185,231), (344,162,480,241)),
    ((20,80,180,194), (340,93,492,204)),
    ((48,118,186,220), (341,64,489,188)),
    ((62,172,191,269), (341,120,483,243)),
    ((72,190,202,283), (339,188,480,285)),
    ((74,203,205,302), (341,174,485,281)),
    ((56,202,190,303), (341,191,486,287)),
    ((67,184,200,281), (342,196,472,294)),
    ((73,184,202,278), (343,194,475,293)),
)

# Source-frame coordinates. The intervals follow the stone pincers, not shoulders.
CLAW_LEFT = (64, 333, 204, 464)
CLAW_RIGHT = {
    0: (406, 331, 550, 463),
    2: (406, 331, 550, 463),
    4: (413, 307, 560, 441),
    6: (425, 280, 573, 414),
    8: (438, 250, 585, 385),
    10: (448, 217, 596, 352),
    12: (462, 180, 610, 317),
    14: (477, 145, 623, 282),
    16: (488, 109, 634, 246),
    18: (498, 78, 644, 215),
    20: (500, 66, 646, 204),
    22: (500, 66, 646, 204),
    24: (500, 85, 646, 223),
    26: (500, 132, 646, 270),
    28: (500, 197, 646, 335),
    30: (500, 294, 646, 432),
    31: (500, 365, 646, 503),
    36: (500, 365, 646, 503),
    38: (484, 357, 630, 495),
    40: (471, 348, 617, 486),
    42: (457, 342, 603, 480),
    44: (444, 335, 590, 473),
    46: (431, 330, 577, 468),
    48: (419, 326, 565, 464),
    50: (411, 326, 557, 464),
    52: (406, 331, 550, 463),
    57: (406, 331, 550, 463),
}

SCUTTLE_KEYS = {
    0: ((60, 214, 214, 349), (398, 230, 565, 352)),
    4: ((66, 207, 222, 333), (407, 226, 572, 357)),
    8: ((69, 215, 225, 342), (410, 229, 575, 355)),
    12: ((62, 211, 216, 346), (401, 221, 567, 346)),
    15: ((58, 216, 214, 353), (397, 231, 564, 352)),
    16: ((45, 223, 207, 354), (396, 220, 552, 345)),
    20: ((38, 219, 200, 359), (386, 213, 545, 337)),
    24: ((34, 222, 198, 357), (384, 221, 542, 346)),
    28: ((42, 215, 206, 340), (392, 218, 550, 353)),
    31: ((46, 224, 209, 352), (396, 223, 554, 350)),
}


JUMP_KEYS = {
    0: [[48,325,202,460],[386,330,540,460]],
    8: [[48,325,202,460],[386,330,540,460]],
    16: [[46,335,200,465],[388,340,541,465]],
    23: [[45,350,195,475],[390,365,545,475]],
    28: [[44,355,195,475],[390,370,546,475]],
    32: [[43,360,195,477],[390,375,548,477]],
    36: [[43,360,195,477],[390,375,548,477]],
    40: [[44,355,195,475],[390,370,546,475]],
    44: [[46,330,200,460],[388,340,542,460]],
    45: [],
    46: [],
    47: [],
    48: [],
    49: [],
    50: [],
    51: [],
    52: [],
    53: [[95,0,195,18],[400,0,502,18]],
    54: [[80,0,202,32],[390,0,518,32]],
    55: [[68,0,205,47],[390,0,532,47]],
    56: [[55,0,205,63],[390,0,540,63]],
    57: [[50,0,205,81],[390,0,542,81]],
    58: [[48,0,205,99],[390,0,544,99]],
    59: [[45,0,205,119],[390,0,550,119]],
    60: [[44,1,205,141],[390,6,550,141]],
    61: [[44,22,205,162],[390,27,550,162]],
    62: [[44,45,205,185],[390,50,550,185]],
    63: [[44,70,205,210],[390,75,550,210]],
    64: [[44,96,205,236],[390,101,550,236]],
    68: [[44,218,205,358],[390,223,550,358]],
    70: [[45,290,205,430],[390,295,550,430]],
    71: [[48,325,202,460],[386,330,540,460]],
    73: [[45,350,195,475],[390,360,545,475]],
    76: [[42,370,195,478],[390,385,548,478]],
    82: [[44,360,195,475],[390,375,546,475]],
    90: [[47,340,200,465],[388,345,542,465]],
    100: [[48,328,202,461],[386,333,540,461]],
    114: [[48,325,202,460],[386,330,540,460]],
}


def interpolate(keys, index):
    order = sorted(keys)
    after = bisect_right(order, index)
    if after == 0:
        return list(keys[order[0]])
    if after == len(order):
        return list(keys[order[-1]])
    low, high = order[after - 1], order[after]
    t = (index - low) / (high - low)
    return [round(a + (b - a) * t) for a, b in zip(keys[low], keys[high])]


def clip(box, size):
    width, height = size
    left, top, right, bottom = box
    result = [max(0, left), max(0, top), min(width, right), min(height, bottom)]
    return result if result[0] < result[2] and result[1] < result[3] else None


def load_frames(filename):
    with Image.open(ART / filename) as source:
        if filename == ROAR_NAME:
            spec = json.loads((ART / "roar-v4/boss-roar.json").read_text(encoding="utf-8"))
            width, height = spec["frame_size"]
            return [source.crop((f["column"] * width, f["row"] * height,
                                 (f["column"] + 1) * width, (f["row"] + 1) * height)).convert("RGBA")
                    for f in spec["frames"]]
        if filename == SCUTTLE_NAME:
            return [source.crop(((i % 8) * 616, (i // 8) * 410,
                                 (i % 8 + 1) * 616, (i // 8 + 1) * 410)).convert("RGBA")
                    for i in range(32)]
        frames = []
        for i in range(source.n_frames):
            source.seek(i)
            frames.append(source.convert("RGBA"))
        return frames


def scuttle_boxes(index):
    keys = {i: boxes for i, boxes in SCUTTLE_KEYS.items()
            if (i < 16) == (index < 16)}
    return [interpolate({i: pair[side] for i, pair in keys.items()}, index)
            for side in (0, 1)]


def jump_boxes(index):
    if 45 <= index <= 52:
        return []
    keys = {i: boxes for i, boxes in JUMP_KEYS.items()
            if boxes and ((i < 45) == (index < 45))}
    return [interpolate({i: pair[side] for i, pair in keys.items()}, index)
            for side in (0, 1)]


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ART / "boss-claw-hitboxes-v1.json")
    args = parser.parse_args()
    specs = ((CLAW_NAME, (310, 505), 58), (SCUTTLE_NAME, (308, 382), 32),
             (JUMP_NAME, (296, 504), 115), (ROAR_NAME, (275, 329), 19))
    sources, animations = {}, {}
    for name, anchor, count in specs:
        images = load_frames(name)
        assert len(images) == count
        sources[name] = images
        boxes = []
        for index, image in enumerate(images):
            if name == CLAW_NAME:
                raw = [list(CLAW_LEFT), interpolate(CLAW_RIGHT, index)]
            elif name == SCUTTLE_NAME:
                raw = scuttle_boxes(index)
            elif name == ROAR_NAME:
                raw = ROAR_CLAWS[index]
            else:
                raw = jump_boxes(index)
            visible = [clip(box, image.size) for box in raw]
            visible = [box for box in visible if box is not None]
            for box in visible:
                assert image.crop(tuple(box)).getchannel("A").getbbox(), (name, index, box)
            boxes.append(visible)
        animations[name] = dict(anchor=list(anchor), scale=2, frame_size=list(images[0].size),
                                frame_count=count, frames=boxes)
        if name == ROAR_NAME:
            animations[name]["scale"] *= ROAR_BODY_SCALE
            animations[name]["anchors"] = [[anchor[0], image.getchannel("A").point(
                lambda value: 255 if value >= 128 else 0).getbbox()[3]] for image in images]
    metadata = dict(coordinate_system="frame_top_left", box_format="left_top_right_bottom",
                    description="집게 몸체와 끝부분을 개별 검수한 프레임별 AABB. 몸통·연결 팔을 감싸는 통합 판정은 사용하지 않는다.",
                    method="원본 프레임의 검수된 키프레임 좌표를 프레임 번호로 보간. 화면 밖과 집게가 뚜렷하지 않은 점프45~52는 빈 목록.",
                    scuttle_facing="0~15와16~31은 각각 오른쪽·왼쪽 그림이 원본에 포함되어 있으며 두 구간 사이를 보간하지 않는다.",
                    animations=animations)
    args.output.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    selected = [(CLAW_NAME, i) for i in (0, 10, 22, 26, 31, 40, 57)]
    selected += [(SCUTTLE_NAME, i) for i in (0, 8, 16, 24)]
    selected += [(JUMP_NAME, i) for i in (0, 23, 40, 47, 52, 60, 70, 76, 100)]
    selected += [(ROAR_NAME, i) for i in (0, 4, 8, 11, 12, 15, 18)]
    columns, cell_width, cell_height = 4, 352, 300
    board = Image.new("RGB", (columns * cell_width,
                             ((len(selected) + columns - 1) // columns) * cell_height), (24, 35, 42))
    for ordinal, (name, index) in enumerate(selected):
        image = sources[name][index].copy()
        pen = ImageDraw.Draw(image)
        for side, box in enumerate(animations[name]["frames"][index]):
            pen.rectangle(tuple(box), outline=(255, 217, 75, 255) if side == 0 else (66, 223, 255, 255), width=4)
        image.thumbnail((348, 270))
        x, y = ordinal % columns * cell_width, ordinal // columns * cell_height
        board.paste(image, (x, y + 25), image)
        label = ("claw" if name == CLAW_NAME else "scuttle" if name == SCUTTLE_NAME else
                 "roar" if name == ROAR_NAME else "jump")
        ImageDraw.Draw(board).text((x + 6, y + 7), f"{label} {index}", fill=(238, 238, 224))
    reference = ROOT / "docs/b1-claw-hitboxes-reference.png"
    board.save(reference)
    print(args.output)
    print(reference)
    print({name: len(spec["frames"]) for name, spec in animations.items()})


if __name__ == "__main__":
    main()
