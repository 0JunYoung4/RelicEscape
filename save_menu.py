"""Image-based save-slot selection before entering the game."""

from ctypes import byref, c_int
from dataclasses import dataclass
from datetime import datetime
import json
from math import isfinite
import os
from pathlib import Path
from time import perf_counter, sleep

from PIL import Image as PILImage
from pico2d import pico2d as pico

from input_events import poll_events
from player import ASSET_ROOT
from render_frame import clear_frame


ROOT = Path(__file__).resolve().parent
LAYOUT_PATH = ROOT / "data/save-menu.json"
ART = ASSET_ROOT / "ui/save-menu-v1"
BACKGROUND = ASSET_ROOT / "concepts/opening-cave-rune-loop-v4.png"
DEFAULT_LAYOUT = {
    "version": 1, "canvas": [960, 540],
    "slot_centers": [[480, 374], [480, 268], [480, 162]], "slot_size": [690, 92],
    "buttons": {"load": [365, 62, 210, 62], "new": [595, 62, 210, 62], "back": [98, 493, 146, 42]},
    "header": [480, 497], "notice": [480, 444], "hint": [480, 14],
}
READY_STATUSES = frozenset(("ready", "recovered"))


def load_menu_layout(path=LAYOUT_PATH):
    layout = json.loads(Path(path).read_text(encoding="utf-8")) if Path(path).is_file() else DEFAULT_LAYOUT
    if (not isinstance(layout, dict) or type(layout.get("version")) is not int
            or layout["version"] != 1):
        raise ValueError(f"{path}: 세이브 메뉴 버전 1이 필요합니다.")

    def vector(value, size, label, *, positive=False):
        if (not isinstance(value, list) or len(value) != size
                or not all(type(v) in (int, float) and isfinite(v) for v in value)
                or positive and not all(v > 0 for v in value)):
            raise ValueError(f"{path}.{label}: 올바른 좌표/크기가 필요합니다.")

    vector(layout.get("canvas"), 2, "canvas", positive=True)
    vector(layout.get("slot_size"), 2, "slot_size", positive=True)
    centers = layout.get("slot_centers")
    if not isinstance(centers, list) or len(centers) != 3:
        raise ValueError(f"{path}.slot_centers: 세 개의 슬롯 위치가 필요합니다.")
    for index, point in enumerate(centers):
        vector(point, 2, f"slot_centers[{index}]")
    for name in ("header", "notice", "hint"):
        vector(layout.get(name), 2, name)
    buttons = layout.get("buttons")
    if not isinstance(buttons, dict):
        raise ValueError(f"{path}.buttons: 버튼 배치가 필요합니다.")
    for name in ("load", "new", "back"):
        vector(buttons.get(name), 4, f"buttons.{name}")
        if any(size <= 0 for size in buttons[name][2:]):
            raise ValueError(f"{path}.buttons.{name}: 버튼 크기는 양수여야 합니다.")
    return layout


@dataclass(frozen=True)
class MenuResult:
    action: str
    slot: int | None
    fullscreen: bool


def _inside(point, rectangle):
    x, y = point
    cx, cy, width, height = rectangle
    return cx - width / 2 <= x <= cx + width / 2 and cy - height / 2 <= y <= cy + height / 2


class SaveMenuController:
    """Pure menu input state; it never reads, replaces or deletes a save."""

    def __init__(self, slots, *, layout=None, notice=""):
        self.layout = load_menu_layout() if layout is None else layout
        by_slot = {entry["slot"]: dict(entry) for entry in slots}
        self.slots = [by_slot.get(slot, {"slot": slot, "status": "empty"}) for slot in range(1, 4)]
        self.selected = next((i for i, slot in enumerate(self.slots) if slot.get("status") in READY_STATUSES), 0)
        self.focus = "load" if self.can_load else "new"
        self.confirm_slot = None
        self.confirm_overwrite = False
        self.notice = notice

    @property
    def current(self):
        return self.slots[self.selected]

    @property
    def can_load(self):
        return self.current.get("status") in READY_STATUSES

    @property
    def confirming(self):
        return self.confirm_slot is not None

    @property
    def buttons(self):
        buttons = self.layout["buttons"]
        if self.confirming:
            # A second click at the original New button cancels instead of overwriting.
            return {**buttons, "load": buttons["new"], "new": buttons["load"]}
        return buttons

    def choose_slot(self, index):
        self.selected = index % len(self.slots)
        self.focus = "load" if self.can_load else "new"
        self.notice = ""

    def activate(self, action):
        if self.confirming:
            if action == "new":
                return "new", self.confirm_slot
            self.confirm_slot = None
            self.confirm_overwrite = False
            self.notice = ""
            return None
        if action == "back":
            return "back", None
        if action == "load":
            if self.can_load:
                return "load", self.current["slot"]
            self.notice = ("이 기록은 읽을 수 없습니다. 새 게임을 시작할 수 있습니다."
                           if self.current.get("status") == "corrupt" else "빈 기록입니다. 새 게임을 선택하세요.")
        elif action == "new":
            if self.current.get("status") != "empty":
                self.confirm_slot = self.current["slot"]
                self.confirm_overwrite = False
                self.notice = "기존 기록을 지우고 처음부터 시작할까요?"
            else:
                return "new", self.current["slot"]
        return None

    def on_event(self, event):
        if event.type == pico.SDL_QUIT:
            return "quit", None
        if event.type == pico.SDL_KEYDOWN:
            key = event.key
            if key == pico.SDLK_ESCAPE:
                return self.activate("back" if not self.confirming else "load")
            if self.confirming:
                if key in (pico.SDLK_LEFT, pico.SDLK_RIGHT, pico.SDLK_TAB):
                    self.confirm_overwrite = not self.confirm_overwrite
                elif key in (pico.SDLK_RETURN, pico.SDLK_KP_ENTER):
                    return self.activate("new" if self.confirm_overwrite else "load")
            elif key in (pico.SDLK_UP, pico.SDLK_DOWN):
                self.choose_slot(self.selected + (1 if key == pico.SDLK_DOWN else -1))
            elif key in (pico.SDLK_LEFT, pico.SDLK_RIGHT, pico.SDLK_TAB):
                self.focus = "new" if self.focus == "load" else "load"
            elif key in (pico.SDLK_RETURN, pico.SDLK_KP_ENTER):
                return self.activate(self.focus)
        elif event.type in (pico.SDL_MOUSEMOTION, pico.SDL_MOUSEBUTTONDOWN):
            if event.type == pico.SDL_MOUSEBUTTONDOWN and event.button != pico.SDL_BUTTON_LEFT:
                return None
            # SDL_RenderSetLogicalSize already scales mouse events to logical pixels.
            point = event.x, self.layout["canvas"][1] - event.y
            for action, bounds in self.buttons.items():
                if _inside(point, bounds):
                    if self.confirming:
                        self.confirm_overwrite = action == "new"
                    else:
                        self.focus = action
                    if event.type == pico.SDL_MOUSEBUTTONDOWN:
                        return self.activate(action)
                    return None
            if not self.confirming:
                for index, center in enumerate(self.layout["slot_centers"]):
                    if _inside(point, (*center, *self.layout["slot_size"])):
                        if index != self.selected:
                            self.choose_slot(index)
                        return None
        return None


class _Sprite:
    def __init__(self, path):
        self.image = pico.load_image(str(path))
        pico.SDL_SetTextureScaleMode(self.image.texture, pico.SDL_ScaleModeLinear)
        with PILImage.open(path) as source:
            alpha = source.convert("RGBA").getchannel("A")
            self.bounds = alpha.point(lambda a: 255 if a >= 8 else 0).getbbox() or (0, 0, source.width, source.height)

    def draw(self, rectangle, *, tint=(255, 255, 255), opacity=1):
        left, top, right, bottom = self.bounds
        pico.SDL_SetTextureColorMod(self.image.texture, *tint)
        self.image.opacify(opacity)
        self.image.clip_draw(left, self.image.h - bottom, right - left, bottom - top, *rectangle)
        self.image.opacify(1)
        pico.SDL_SetTextureColorMod(self.image.texture, 255, 255, 255)


def ui_font_path():
    candidates = (
        ROOT / "assets/fonts/NotoSansKR-Regular.ttf",
        Path(os.getenv("SystemRoot", "C:/Windows")) / "Fonts/malgun.ttf",
        Path("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"),
        Path(os.getenv("SystemRoot", "C:/Windows")) / "Fonts/segoeui.ttf",
    )
    return next((path for path in candidates if path.is_file()), candidates[1])


class SaveMenuArt:
    """Draw independently generated raster controls over the title cave."""

    def __init__(self, *, art_dir=ART, background=BACKGROUND, layout=None):
        self.layout = load_menu_layout() if layout is None else layout
        self.sprites = {name: _Sprite(Path(art_dir) / filename) for name, filename in (
            ("slot", "save-slot-panel.png"), ("load", "button-load.png"), ("new", "button-new.png"),
            ("back", "button-back.png"), ("cursor", "selection-cursor.png"))}
        self.fonts = {size: pico.load_font(str(ui_font_path()), size) for size in (13, 15, 19, 28)}
        with PILImage.open(background) as image:
            pixels = image.convert("RGBA")
            self.background = pico.SDL_CreateTexture(pico.renderer, pico.SDL_PIXELFORMAT_RGBA32,
                                                     pico.SDL_TEXTUREACCESS_STATIC, *pixels.size)
            if not self.background or pico.SDL_UpdateTexture(self.background, None, pixels.tobytes(), pixels.width * 4):
                raise RuntimeError(pico.SDL_GetError())
        pico.SDL_SetTextureColorMod(self.background, 115, 135, 144)
        pico.SDL_SetTextureScaleMode(self.background, pico.SDL_ScaleModeLinear)

    def close(self):
        if self.background:
            pico.SDL_DestroyTexture(self.background)
            self.background = None
        for font in self.fonts.values():
            pico.TTF_CloseFont(font.font)
        self.fonts.clear()

    def text(self, value, x, y, *, size=15, color=(213, 226, 224), centered=False):
        font = self.fonts[size]
        if centered:
            width, height = c_int(), c_int()
            pico.TTF_SizeUTF8(font.font, value.encode("utf-8"), byref(width), byref(height))
            x -= width.value / 2
        font.draw(x, y, value, color)

    def draw(self, controller):
        clear_frame()
        pico.SDL_RenderCopy(pico.renderer, self.background, None, None)
        self.text("세이브 파일 선택", *self.layout["header"], size=28, centered=True)
        for index, (slot, center) in enumerate(zip(controller.slots, self.layout["slot_centers"])):
            selected = index == controller.selected
            self.sprites["slot"].draw((*center, *self.layout["slot_size"]),
                                       tint=(255, 255, 255) if selected else (152, 174, 181))
            cx, cy = center
            card_left = cx - self.layout["slot_size"][0] / 2
            left = card_left + 90
            self.text(f"기록 {slot['slot']:02d}", left, cy + 16, size=19,
                      color=(235, 236, 211) if selected else (168, 187, 190))
            seconds = max(0, int(slot.get("play_seconds", 0)))
            status = slot.get("status", "empty")
            self.text(f"{seconds // 3600}시간 {(seconds // 60) % 60}분" if status in READY_STATUSES else
                      ("읽기 오류" if status == "corrupt" else "빈 슬롯"), left, cy - 16, size=13)
            detail_x = card_left + 207
            if status in READY_STATUSES:
                self.text(str(slot.get("location", "모험의 시작"))[:28], detail_x, cy + 16, size=19)
                try:
                    saved = datetime.fromisoformat(slot.get("saved_at") or "").astimezone().strftime("%Y.%m.%d  %H:%M")
                except ValueError:
                    saved = "저장 시각 없음"
                self.text(("백업 복구 · " if status == "recovered" else "마지막 저장 · ") + saved,
                          detail_x, cy - 16, size=13)
            else:
                self.text("읽을 수 없는 기록" if status == "corrupt" else "새로운 모험을 시작하세요", detail_x, cy + 13, size=19)
                self.text("새 게임 선택 후 확인하면 이 슬롯을 다시 사용할 수 있습니다." if status == "corrupt" else
                          "새 게임은 동굴의 처음부터 시작합니다.", detail_x, cy - 15, size=13)
            if selected:
                self.sprites["cursor"].draw((card_left - 26, cy, 27, 34))
        for action, bounds in controller.buttons.items():
            if controller.confirming:
                focused = (action == "new") == controller.confirm_overwrite and action != "back"
                enabled = True
            else:
                focused = controller.focus == action
                enabled = action != "load" or controller.can_load
            tint = ((255, 255, 255) if focused else (187, 203, 207)) if enabled else (91, 111, 117)
            self.sprites[action].draw(bounds, tint=tint)
            label = {"load": "불러오기", "new": "새 게임", "back": "뒤로"}[action]
            if controller.confirming:
                label = {"load": "취소", "new": "덮어쓰기", "back": "취소"}[action]
            # The left-side painted motif remains unobstructed by the exact Korean label.
            self.text(label, bounds[0] + (10 if action != "back" else 4), bounds[1],
                      size=19 if action != "back" else 15, centered=True,
                      color=(243, 238, 208) if focused else (176, 198, 201) if enabled else (109, 131, 137))
        if controller.notice:
            self.text(controller.notice[:55], *self.layout["notice"], size=15,
                      centered=True, color=(242, 211, 164))
        self.text("↑↓ 기록 선택   ←→ 버튼 선택   Enter 확인   Esc 뒤로", *self.layout["hint"],
                  size=13, centered=True, color=(155, 179, 184))


def _toggle_fullscreen(enabled):
    if pico.SDL_SetWindowFullscreen(pico.window, pico.SDL_WINDOW_FULLSCREEN_DESKTOP if enabled else 0):
        return not enabled
    return bool(pico.SDL_GetWindowFlags(pico.window) & pico.SDL_WINDOW_FULLSCREEN)


def run_save_menu(fullscreen, store, *, notice="", toggle_fullscreen=None):
    """Return a confirmed choice; save creation/loading is performed by the caller."""
    controller = SaveMenuController(store.list_slots(), notice=notice)
    art = SaveMenuArt(layout=controller.layout)
    toggle_fullscreen = toggle_fullscreen or _toggle_fullscreen
    try:
        while True:
            started = perf_counter()
            for event in poll_events():
                if event.type == pico.SDL_KEYDOWN and event.key == pico.SDLK_F11:
                    fullscreen = toggle_fullscreen(not fullscreen)
                    continue
                result = controller.on_event(event)
                if result:
                    return MenuResult(result[0], result[1], fullscreen)
            art.draw(controller)
            pico.update_canvas()
            sleep(max(0, 1 / 60 - (perf_counter() - started)))
    finally:
        art.close()
