"""Draw the implemented map 2 geometry directly from its current section data."""

from argparse import ArgumentParser
import json
from math import atan2, cos, hypot, radians, sin
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from launcher import Crossbow
from map2_ending import load_ending
from map2_layout import H, load_ascent
from save_menu import ui_font_path
from section_layout import SEED, collision_bounds, load


OUT = ROOT / ".cache/map2-ending-overview.png"
ASCENT_RECORD = ROOT / "docs/map2-blockout-verification/verification.json"
INK, MUTED = "#e2edf4", "#9aaebc"
PANEL, EDGE, BLUE = "#15242f", "#314957", "#80b7ef"
GOLD, GREEN, PINK = "#e6bd72", "#85deae", "#dc6b91"
WIDTH, HEIGHT = 1680, 1600


def render(output):
    section = load_ascent()
    hall = next(item for item in load(SEED)["sections"] if item["id"] == "map2-a")
    bounds = {obj["id"]: collision_bounds(obj) for obj in section["objects"]}
    ending = load_ending()
    report = json.loads(ASCENT_RECORD.read_text(encoding="utf-8"))
    image = Image.new("RGB", (WIDTH, HEIGHT), "#0b151e")
    draw = ImageDraw.Draw(image)
    font_path = ui_font_path()
    fonts = {}

    def text(x, y, value, size=25, fill=INK, anchor=None):
        if size not in fonts:
            fonts[size] = ImageFont.truetype(str(font_path), size)
        draw.text((x, y), value, font=fonts[size], fill=fill, anchor=anchor)

    def panel(rectangle):
        draw.rounded_rectangle(rectangle, radius=22, fill=PANEL, outline=EDGE, width=2)

    def arrow(start, end, color=BLUE, width=3, dashed=False):
        dx, dy = end[0] - start[0], end[1] - start[1]
        length = hypot(dx, dy)
        if not length:
            return
        if dashed:
            for distance in range(0, round(length), 17):
                a, b = distance / length, min(1, (distance + 9) / length)
                draw.line((start[0] + dx * a, start[1] + dy * a,
                           start[0] + dx * b, start[1] + dy * b), fill=color, width=width)
        else:
            draw.line((start, end), fill=color, width=width)
        angle = atan2(dy, dx)
        draw.polygon((end, (end[0] - 11 * cos(angle - .45), end[1] - 11 * sin(angle - .45)),
                      (end[0] - 11 * cos(angle + .45), end[1] - 11 * sin(angle + .45))), fill=color)

    text(48, 33, "MAP 02 / IMPLEMENTED STRUCTURE", 23, BLUE)
    text(48, 76, "맵 2 · 현재 구현된 전체 구조", 49)
    text(51, 143, "실제 배치 데이터 기준  ·  A 입구홀, 성채 상승로, 엔딩 회랑", 24, MUTED)
    panel((40, 203, 1030, 1517))
    panel((1060, 203, 1640, 624))
    panel((1060, 650, 1640, 1090))
    panel((1060, 1116, 1640, 1517))
    text(75, 229, "성채 상승로 / 전체 충돌 구조", 30)
    text(75, 274, "아래 → 위로 진행 · 숫자는 발판 순서", 21, MUTED)

    # Keep the shaft's aspect ratio. All terrain, supports and markers share this transform.
    top = max(rect[3] for rect in bounds.values())
    bottom = section["pit"]["recovery_y"] - H / 2
    scale = 1120 / (top - bottom)
    origin_x, origin_y = 330, 1435 + bottom * scale

    def point(x, y):
        return origin_x + x * scale, origin_y - y * scale

    def rectangle(rect, fill=None, outline=None, width=1):
        left, down, right, up = rect
        draw.rectangle((*point(left, up), *point(right, down)), fill=fill, outline=outline, width=width)

    colors = {key: tuple(value) for key, value in section["render_palette"].items()}
    left, right = section["corridor"]
    rectangle((-360, bottom, right + 300, top), colors["background"])
    for support in section["platform_supports"]:
        rectangle(support["bounds"], colors["support"])
    ascent_left = section["bounds"][0]
    for obj in section["objects"]:
        rect = bounds[obj["id"]]
        if rect[2] <= ascent_left:
            continue
        rect = (max(rect[0], ascent_left), *rect[1:])
        wall = obj.get("role") == "wall"
        rectangle(rect, colors["wall"] if wall else colors["platform"])
        if wall and (rect[2] <= left or rect[0] >= right):
            face = section["wall_face_width"]
            core = ((-450, rect[1], rect[2] - face, rect[3]) if rect[2] <= left else
                    (rect[0] + face, rect[1], right + 430, rect[3]))
            rectangle(core, colors["wall_core"])
        if not wall:
            draw.line((point(rect[0], rect[3]), point(rect[2], rect[3])), fill=colors["edge"], width=2)

    for marker in section["markers"]:
        rect = marker["bounds"]
        if marker["kind"] == "laser":
            y = (rect[1] + rect[3]) / 2
            a, b = point(rect[0], y), point(rect[2], y)
            for x in range(round(a[0]), round(b[0]), 14):
                draw.line((x, a[1], min(x + 7, b[0]), b[1]), fill=PINK, width=3)
        else:
            is_left = rect[0] <= left
            root, tip = (rect[0], rect[2]) if is_left else (rect[2], rect[0])
            for y in range(round(rect[1]), round(rect[3]), 42):
                draw.polygon((point(root, y), point(tip, y + 20), point(root, y + 40)), fill=PINK)

    # Show the actual default ballistic shot; the arrow is not a guessed straight line.
    crossbow = Crossbow(*section["crossbow"]["position"], None, None)
    crossbow.angle = radians(section["crossbow"]["angle_degrees"])
    crossbow.facing = section["crossbow"]["facing"]
    crossbow.fire()
    flight = crossbow.flight
    path = [point(*flight.position)]
    while not flight.landed and len(path) < 600:
        flight.update(1 / 120, tuple(bounds.values()), section["pit"]["bottom"],
                      section["bounds"][0] + section["bounds"][2])
        path.append(point(*flight.position))
    for index in range(0, len(path) - 1, 3):
        draw.line(path[index:index + 2], fill=GOLD, width=3)
    x, y = point(*section["crossbow"]["position"])
    draw.line((x, y, x, y - 28), fill=GOLD, width=4)
    draw.line((x - 15, y - 22, x + 15, y - 34), fill=GOLD, width=4)
    draw.line((x - 13, y, x + 13, y), fill=GOLD, width=4)

    rail = section["rail"]
    arrow(point(*rail["start"]), point(*rail["end"]), colors["edge"], 6)
    for dock in (rail["start"], rail["end"]):
        x, y = point(*dock)
        draw.ellipse((x - 7, y - 7, x + 7, y + 7), fill=colors["edge"], outline=INK, width=2)

    for index, object_id in enumerate(section["route"], 1):
        rect = bounds[object_id]
        x, y = point((rect[0] + rect[2]) / 2, rect[3])
        draw.rounded_rectangle((x - 16, y - 26, x + 16, y - 2), radius=7, fill="#27475d")
        text(x, y - 14, str(index), 17, INK, "mm")
    rectangle(section["checkpoint"]["bounds"], outline=GREEN, width=3)

    # Thin callouts leave all collision edges visible.
    def callout(position, title, subtitle, y, color=INK):
        x0, y0 = point(*position)
        draw.line((x0, y0, 790, y + 25, 800, y + 25), fill=EDGE, width=2)
        text(810, y, title, 23, color)
        for line, value in enumerate(subtitle):
            text(810, y + 35 + 28 * line, value, 19, MUTED)

    summit = bounds[section["checkpoint"]["platform"]]
    callout((section["checkpoint"]["spawn"][0], summit[3]), "⑤ 정상", ("체크포인트", "← 연결 통로"), 357, GREEN)
    upper_laser = next(item["bounds"] for item in section["markers"] if item["id"] == "upper-laser")
    callout(((upper_laser[0] + upper_laser[2]) / 2, upper_laser[1]), "④ 상단", ("왼쪽 엄폐", "계단·벽점프", "함정은 표식"), 604)
    mid = ((rail["start"][0] + rail["end"][0]) / 2, (rail["start"][1] + rail["end"][1]) / 2)
    rise = bounds[rail["end_platform"]][3] - bounds[rail["start_platform"]][3]
    callout(mid, "③ 유물 레일", ("E 장착 → X", "이동 후 E", f"단차 +{rise:g}"), 861, colors["edge"])
    lower_cover = bounds["lower-cover-platform"]
    callout(((lower_cover[0] + lower_cover[2]) / 2, lower_cover[3]), "② 하단", ("짧은 발판", "오른쪽 엄폐", "넓은 착지대"), 1062)
    first = bounds["first-landing"]
    callout((first[0] + 100, first[3]), "① 첫 행동", ("석궁 발사", "E 순간이동", f"첫 착지 +{first[3]:g}"), 1259, GOLD)

    x, y = point(section["entry_return"]["bounds"][0], 0)
    arrow((x - 108, y - 22), (x + 22, y - 22), BLUE, dashed=True)
    text(x - 112, y - 66, "A 홀에서", 21, BLUE)
    text(89, 1455, f"통로 폭 {right - left:,.0f} = {(right - left) / H:g}H   |   H={H:g}   |   정상 +{summit[3]:,.0f}", 22, MUTED)

    # A hall is shown in its own scale because the game switches to local ascent coordinates.
    text(1093, 231, "연결부 / 기존 A 입구홀", 30)
    text(1093, 277, "맵 1 다리 → A 홀 → 상승로 입구", 23, BLUE)
    hall_floor = next(collision_bounds(obj) for obj in hall["objects"] if obj["type"] == "solid")
    hall_width = hall_floor[2] - hall_floor[0]
    draw.rectangle((1110, 417, 1595, 435), fill=colors["platform"])
    draw.line((1110, 417, 1595, 417), fill=colors["edge"], width=3)
    arrow((1115, 375), (1585, 375), BLUE)
    text(1350, 334, f"A 입구홀 폭 {hall_width:,.0f}", 25, INK, "mm")
    text(1104, 452, "다리에서 진입", 22, MUTED)
    text(1430, 452, "오른쪽 끝 →", 22, BLUE)
    text(1093, 508, "오른쪽 끝에서 상승로 시작점으로 전환", 22)
    text(1093, 547, "위 전체도와 별도 축척 / 별도 월드 좌표", 21, MUTED)
    text(1093, 581, "상승로 내부는 정상까지 한 방", 22, GREEN)

    text(1093, 678, "현재 구현 범위", 30)
    for index, value in enumerate(("기본 벽·발판·엄폐 충돌", "석궁·유물 이동·레일", "낙하 복구·정상 체크포인트")):
        draw.ellipse((1095, 747 + index * 46, 1105, 757 + index * 46), fill=GREEN)
        text(1124, 734 + index * 46, value, 25)
    draw.line((1093, 908, 1605, 908), fill=EDGE, width=2)
    text(1093, 933, "분홍색은 함정 위치", 24, PINK)
    text(1093, 978, "상단 레이저와 엄폐 구간", 24, MUTED)
    text(1093, 1023, "정상 연결 통로 끝에서 아래 구간으로 전환", 22, MUTED)

    text(1093, 1143, "별도 구간 · 문양 방", 30)
    end_left, end_bottom, end_width, end_height = ending["bounds"]
    strip_left, strip_right = 1105, 1589
    strip_top, strip_bottom = 1204, 1337

    def ending_point(x, y):
        return (strip_left + (x - end_left) * (strip_right - strip_left) / end_width,
                strip_bottom - (y - end_bottom) * (strip_bottom - strip_top) / end_height)

    draw.rectangle((strip_left, strip_top, strip_right, strip_bottom), fill=colors["background"])
    for wall in ending["objects"]:
        x1, y1, x2, y2 = collision_bounds(wall)
        left_px, top_px = ending_point(x1, y2)
        right_px, bottom_px = ending_point(x2, y1)
        draw.rectangle((max(strip_left, left_px), max(strip_top, top_px),
                        min(strip_right, right_px), min(strip_bottom, bottom_px)), fill=colors["platform"])
    marker_left, marker_bottom, marker_right, marker_top = ending["marker_bounds"]
    marker_middle = (marker_left + marker_right) / 2
    marker_x, marker_high = ending_point(marker_middle, marker_top)
    _, marker_low = ending_point(marker_middle, marker_bottom)
    draw.line((marker_x, marker_high, marker_x, marker_low), fill=GOLD, width=4)
    arrow((strip_right - 22, 1294), (marker_x + 14, 1294))
    text(strip_left, 1347, "문양 벽 · E 조사", 22, GOLD)
    text(strip_right, 1347, "오른쪽 입구", 22, GREEN, "ra")
    text(1093, 1390, "조사 후 시작 동굴로 귀환", 22, MUTED)
    text(1093, 1432, f"초기 상승로 입력 기록 {report['frames']:,}프레임", 20, MUTED)
    text(49, 1540, "자료: map2-ascent.json · map2-ending.json · bridge.json / 지형 형상과 높이는 실제 구현값", 22, MUTED)
    output.parent.mkdir(parents=True, exist_ok=True)
    image.save(output)
    print(json.dumps({"output": str(output), "solid_count": len(bounds),
                      "platforms": len(section["route"]), "size": list(image.size)}, ensure_ascii=False))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUT)
    render(parser.parse_args().output)
