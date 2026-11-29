"""Windowed editor using the bridge renderer and the game's SDL canvas."""

import os
import tkinter as tk
from copy import deepcopy
from ctypes import byref
from math import ceil, floor
from pathlib import Path
from time import perf_counter, sleep
from tkinter import filedialog, messagebox, simpledialog, ttk

from pico2d import pico2d as pico

import right_bridge
import section_layout as data


VIEW = (154, 61, 732, 491)  # SDL logical coordinates (top-left origin).
GRID = 32
INK = (225, 234, 237)
MUTED = (163, 184, 193)
ACCENT = (117, 223, 215)
PANEL = (23, 33, 42)
LAYERS = data.LAYERS
LAYER_NAMES = ("배경", "지형", "전경")
NO_CHANGE = "변경 사항이 없습니다."
LIST_TOP = 291
LIST_ROWS = 10
LIST_STEP = 19
BLOCK_TOOLS = {
    "floor": ("바닥", 480, 64),
    "platform": ("발판", 192, 32),
    "wall": ("벽", 64, 288),
    "ceiling": ("천장", 320, 64),
}
PLACEMENT_NAMES = {
    "bridge-floor": "다리 바닥", "entrance-floor": "입구 바닥", "entrance-landing": "입구 발판",
    "fortress-gate": "성채 문 위치", "bridge-seal": "에너지 장벽", "draft-door-step": "회랑 시험 발판",
    "bridge-window-wall": "창 회랑 배경",
}


def inside(point, rect):
    x, y = point
    return rect[0] <= x < rect[2] and rect[1] <= y < rect[3]


def numbers(text, count, label):
    try:
        values = [float(value.strip()) for value in text.split(",")]
    except ValueError:
        values = []
    if len(values) != count:
        raise ValueError(f"{label}에 숫자 {count}개를 쉼표로 구분해 입력해 주세요.")
    return values


def number_text(values):
    return ", ".join(str(int(value)) if value == int(value) else str(value) for value in values)


def coordinate(value, snap):
    if snap:
        value = round(value / GRID) * GRID
    return round(max(-100_000, min(100_000, value)), 4)


def screen_to_world(camera, x, y, screen_height):
    return camera.x + x / camera.zoom, camera.y + (screen_height - y) / camera.zoom


def sketch_objects(section):
    return [obj for obj in section["objects"]
            if obj["type"] in ("solid", "device")
            or obj["resource"] in ("fortress-gate", "bridge-window-wall",
                                   "bridge-window-bay", "bridge-window-bay-mirror")]


def sketch_bounds(obj):
    if obj["resource"] in ("bridge-window-wall", "bridge-window-bay", "bridge-window-bay-mirror"):
        return data.image_bounds(obj)
    return data.collision_bounds(obj) if obj["collision"] is not None else right_bridge.gate_guide_bounds(obj)


def placement_name(obj):
    if obj["id"] in PLACEMENT_NAMES:
        return PLACEMENT_NAMES[obj["id"]]
    role = obj.get("role")
    if isinstance(role, str) and role in BLOCK_TOOLS:
        return f"{BLOCK_TOOLS[role][0]} {obj['id'].split('-')[-1][:6]}"
    return obj["id"]


def set_solid_bounds(obj, bounds):
    left, bottom, right, top = bounds
    offset_x, offset_y = obj["collision"]["offset"]
    obj["position"] = [left - offset_x, bottom - offset_y]
    obj["collision"]["size"] = [right - left, top - bottom]


class EditSession:
    def __init__(self, document):
        self.document = document
        self.saved = deepcopy(document)
        self.undo = []
        self.redo = []

    @property
    def dirty(self):
        return self.document != self.saved

    def finish(self, before):
        if self.document == before:
            return False
        try:
            data.validate(self.document)
        except ValueError:
            self.document = before
            raise
        self.undo.append(before)
        del self.undo[:-100]
        self.redo.clear()
        return True

    def replace(self, document):
        before, self.document = self.document, document
        return self.finish(before)

    def step(self, redo=False):
        source, target = (self.redo, self.undo) if redo else (self.undo, self.redo)
        if not source:
            return False
        target.append(self.document)
        self.document = source.pop()
        return True


def dialog(call, *args, **kwargs):
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    try:
        return call(root, *args, **kwargs)
    finally:
        root.destroy()


class EditorDialog(simpledialog.Dialog):
    def buttonbox(self):
        buttons = ttk.Frame(self)
        ttk.Button(buttons, text="확인", command=self.ok, default=tk.ACTIVE).pack(side=tk.LEFT, padx=5, pady=5)
        ttk.Button(buttons, text="취소", command=self.cancel).pack(side=tk.LEFT, padx=5, pady=5)
        self.bind("<Return>", self.ok)
        self.bind("<Escape>", self.cancel)
        buttons.pack()


class Form(EditorDialog):
    def __init__(self, parent, title, fields, convert):
        self.fields = fields
        self.convert = convert
        self.inputs = {}
        super().__init__(parent, title)

    def body(self, parent):
        for row, (label, value, choices) in enumerate(self.fields):
            ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=7, pady=3)
            if choices:
                entry = ttk.Combobox(parent, values=choices, width=30, state="readonly")
                entry.set(value)
            else:
                entry = ttk.Entry(parent, width=33)
                entry.insert(0, value)
            entry.grid(row=row, column=1, sticky="ew", padx=7, pady=3)
            self.inputs[label] = entry
        return next(iter(self.inputs.values()))

    def validate(self):
        try:
            self.result = self.convert({label: entry.get() for label, entry in self.inputs.items()})
        except ValueError as error:
            messagebox.showerror("입력값 확인", str(error), parent=self)
            return False
        return True


class ChoiceDialog(EditorDialog):
    def __init__(self, parent, title, rows, *, multiple=False, selected=None):
        self.rows, self.multiple, self.selected = rows, multiple, selected
        super().__init__(parent, title)

    def body(self, parent):
        prompt = "반영할 항목을 하나씩 클릭해 주세요." if self.multiple else "구간을 선택해 주세요."
        ttk.Label(parent, text=prompt).pack(anchor="w", pady=4)
        frame = ttk.Frame(parent)
        frame.pack()
        scroll = ttk.Scrollbar(frame, orient=tk.VERTICAL)
        self.listbox = tk.Listbox(frame, width=52, height=min(14, max(4, len(self.rows))),
                                 selectmode=tk.MULTIPLE if self.multiple else tk.BROWSE,
                                 yscrollcommand=scroll.set, exportselection=False)
        scroll.config(command=self.listbox.yview)
        self.listbox.pack(side=tk.LEFT)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        for index, (value, label) in enumerate(self.rows):
            self.listbox.insert(tk.END, label)
            if value == self.selected:
                self.listbox.selection_set(index)
                self.listbox.see(index)
        if not self.multiple:
            self.listbox.bind("<Double-Button-1>", lambda _: self.ok())
        return self.listbox

    def apply(self):
        self.result = [self.rows[index][0] for index in self.listbox.curselection()]


def fill(rect, color):
    left, top, right, bottom = rect
    box = pico.SDL_Rect(left, top, right - left, bottom - top)
    pico.SDL_SetRenderDrawColor(pico.renderer, *color, 255)
    pico.SDL_RenderFillRect(pico.renderer, byref(box))


class SectionEditor:
    def __init__(self, path, camera_type):
        self.width, self.height = pico.canvas_width, pico.canvas_height
        self.camera = camera_type(self.width, data.TEST_WORLD_RIGHT)
        self.path = Path(path).resolve() if path else data.WORKSPACE
        self.status = "왼쪽에서 도구를 고르고, 맵에서 드래그해 지형 틀을 그리세요."
        try:
            document = data.load(self.path if path or self.path.exists() else data.SEED)
        except (ValueError, OSError) as error:
            document = data.load(data.SEED)
            self.status = f"{error} | 기본 샘플을 대신 열었습니다."
            self.path = None
        self.session = EditSession(document)
        self.section_id = document["sections"][0]["id"]
        self.selected = None
        self.draft = None
        self.preview = None
        self.preview_section = None
        self.preview_visible = None
        self.grid = True
        self.snap = False
        self.collisions = True
        self.sealed = False
        self.pick_spawn = False
        self.blockout = True
        self.tool = None
        self.drawing = None
        self.resize = None
        self.mouse = (0, 0)
        self.drag = None
        self.pan = None
        self.list_offset = 0
        self.action = None
        self.buttons = []
        self.bridge = right_bridge.RightBridge(self.height, document, blockout=True)
        font_root = Path(os.getenv("SystemRoot", "C:/Windows")) / "Fonts"
        font_path = font_root / "malgun.ttf"
        if not font_path.is_file():
            font_path = font_root / "segoeui.ttf"
        self.font = pico.load_font(str(font_path), 12)
        self.small_font = pico.load_font(str(font_path), 11)
        self.fit()

    @property
    def document(self):
        return self.preview if self.draft is not None else self.session.document

    @property
    def section(self):
        section_id = self.preview_section if self.draft is not None else self.section_id
        return data.find_section(self.document, section_id)

    @property
    def object(self):
        return next((obj for obj in sketch_objects(self.section) if obj["id"] == self.selected), None)

    @property
    def layer_locks(self):
        return self.session.document.get("editor", {}).get("locked_layers", ())

    @property
    def visible(self):
        if self.preview_visible is not None:
            return self.preview_visible
        return set(LAYERS).difference(self.document.get("editor", {}).get("hidden_layers", ()))

    def fit(self):
        left, bottom, width, height = self.section["bounds"]
        x0, y0, x1, y1 = VIEW
        self.camera.zoom = min(1.5, (x1 - x0 - 40) / width, (y1 - y0 - 40) / height)
        self.camera.x = left + width / 2 - (x1 + x0) / 2 / self.camera.zoom
        self.camera.y = bottom + height / 2 - (self.height - (y0 + y1) / 2) / self.camera.zoom

    def point(self, pixel, obj=None):
        camera = self.camera if obj is None else right_bridge.placement_camera(self.camera, obj)
        return screen_to_world(camera, *pixel, self.height)

    def zoom(self, delta, pixel):
        x, y = self.point(pixel)
        self.camera.zoom = max(.002, min(2.5, self.camera.zoom * 1.18 ** max(-10, min(10, delta))))
        self.camera.x = x - pixel[0] / self.camera.zoom
        self.camera.y = y - (self.height - pixel[1]) / self.camera.zoom

    def reason(self, obj):
        return data.lock_reason(self.section, obj, self.layer_locks)

    def require_edit(self):
        if self.draft is not None:
            raise ValueError("초안 미리보기입니다. 선택 적용하거나 작업으로 돌아가세요.")

    def require_object(self):
        self.require_edit()
        obj = self.object
        if obj is None:
            raise ValueError("지형을 먼저 선택해 주세요.")
        if reason := self.reason(obj):
            raise ValueError(reason)
        return obj

    def handle_error(self, action):
        try:
            action()
        except ValueError as error:
            self.status = str(error)
        except (OSError, tk.TclError) as error:
            self.status = f"작업을 처리하지 못했습니다. {error}"

    def edit_section(self, create=False):
        self.require_edit()
        current = self.section
        if create:
            x, y = (coordinate(value, True) for value in self.point(((VIEW[0] + VIEW[2]) // 2, (VIEW[1] + VIEW[3]) // 2)))
            section_id = data.new_id(self.document, "section")
            current = {"id": section_id, "name": "새 구간", "bounds": [x - 480, y - 240, 960, 480],
                       "spawn": [x, y], "locked": False, "objects": []}
        fields = [("이름", current["name"], None),
                  ("범위 (왼쪽 X, 아래 Y, 폭, 높이)", number_text(current["bounds"]), None),
                  ("시작점 (발 X, Y)", number_text(current["spawn"]), None),
                  ("구간 잠금", "잠금" if current["locked"] else "해제", ("해제", "잠금"))]

        def convert(values):
            candidate = deepcopy(self.document)
            target = deepcopy(current) if create else data.find_section(candidate, current["id"])
            name = values["이름"].strip()
            bounds = numbers(values["범위 (왼쪽 X, 아래 Y, 폭, 높이)"], 4, "범위")
            spawn = numbers(values["시작점 (발 X, Y)"], 2, "시작점")
            if current["locked"] and (name, bounds, spawn) != (current["name"], current["bounds"], current["spawn"]):
                raise ValueError("구간 잠금을 먼저 해제해 주세요.")
            target.update(name=name, bounds=bounds, spawn=spawn, locked=values["구간 잠금"] == "잠금")
            if create:
                candidate["sections"].append(target)
            return data.validate(candidate)

        result = dialog(Form, "새 구간" if create else "구간 설정", fields, convert).result
        if result is not None and self.session.replace(result):
            if create:
                self.section_id, self.selected, self.list_offset = current["id"], None, 0
            self.status = f"작업에 구간을 반영했습니다. [{self.section_id}]"

    def choose_section(self):
        sections = self.draft["sections"] if self.draft is not None else self.document["sections"]
        labels = [(section["id"], f"{section['name']}   [{section['id']}]") for section in sections]
        chosen = dialog(ChoiceDialog, "구간 선택", labels, selected=self.section["id"]).result
        if not chosen:
            return
        if self.draft is not None:
            self.show_preview(self.draft, chosen[0])
        else:
            self.section_id = chosen[0]
        self.selected, self.list_offset = None, 0
        self.fit()

    def choose_tool(self, tool):
        self.require_edit()
        if tool is not None:
            if self.section["locked"] or "play" in self.layer_locks:
                raise ValueError("구간 또는 지형 레이어의 잠금을 먼저 해제해 주세요.")
            if "play" not in self.visible:
                raise ValueError("지형 레이어를 표시해 주세요.")
            self.status = f"{BLOCK_TOOLS[tool][0]}을 그릴 위치에서 사각형을 드래그하세요."
        else:
            self.status = "사각형을 잡아 옮기거나, 선택한 지형의 모서리를 드래그해 크기를 바꾸세요."
        self.tool = tool
        self.pick_spawn = False

    def add_block(self, role, bounds):
        self.require_edit()
        if self.section["locked"] or "play" in self.layer_locks:
            raise ValueError("구간 또는 지형 레이어의 잠금을 먼저 해제해 주세요.")
        left, bottom, right, top = bounds
        size = [right - left, top - bottom]
        result = deepcopy(self.document)
        section = data.find_section(result, self.section_id)
        obj = {"id": data.new_id(result, role), "type": "solid", "resource": None, "role": role,
               "position": [left, bottom], "size": size.copy(), "anchor": [0, 0],
               "collision": {"offset": [0, 0], "size": size},
               "layer": "play", "order": 50, "parallax": [1, 1], "links": {}, "locked": False}
        section["objects"].append(obj)
        self.session.replace(result)
        self.select_list(obj["id"])
        self.status = f"{BLOCK_TOOLS[role][0]}을 추가했습니다. 폭 {size[0]:g}, 높이 {size[1]:g}"

    def edit_object(self):
        obj = self.require_object()
        left, bottom, right, top = sketch_bounds(obj)
        position_label = "위치 (왼쪽 X, 아래 Y)"
        size_label = "크기 (폭, 높이)"
        fields = [(position_label, number_text((left, bottom)), None)]
        if obj["type"] == "solid":
            fields.append((size_label, number_text((right - left, top - bottom)), None))

        def convert(values):
            x, y = numbers(values[position_label], 2, "위치")
            candidate = deepcopy(self.document)
            target = next(item for _, item in data.placements(candidate) if item["id"] == obj["id"])
            if obj["type"] == "solid":
                width, height = numbers(values[size_label], 2, "크기")
                set_solid_bounds(target, (x, y, x + width, y + height))
            else:
                target["position"] = [obj["position"][0] + x - left, obj["position"][1] + y - bottom]
            return data.validate(candidate)

        result = dialog(Form, placement_name(obj), fields, convert).result
        if result is not None and self.session.replace(result):
            self.status = "위치와 크기를 반영했습니다."

    def lock_object(self):
        self.require_edit()
        obj = self.object
        if obj is None:
            raise ValueError("지형을 먼저 선택해 주세요.")
        if obj["type"] == "device" or self.section["locked"] or obj["layer"] in self.layer_locks:
            raise ValueError(self.reason(obj))
        before = deepcopy(self.document)
        obj["locked"] = not obj["locked"]
        self.session.finish(before)
        self.status = "항목을 잠갔습니다." if obj["locked"] else "항목의 잠금을 해제했습니다."

    def duplicate_or_delete(self, *, duplicate=False):
        obj = self.require_object()
        if data.linked(self.document, obj):
            raise ValueError("연결된 항목은 복제·삭제할 수 없습니다.")
        before = deepcopy(self.document)
        if duplicate:
            new = deepcopy(obj)
            new["id"] = data.new_id(self.document, "object")
            new["position"] = [coordinate(value + GRID, self.snap) for value in new["position"]]
            self.section["objects"].append(new)
            self.select_list(new["id"])
        else:
            self.section["objects"].remove(obj)
            self.selected = None
        self.session.finish(before)
        self.status = "항목을 복제했습니다." if duplicate else "항목을 삭제했습니다."

    def history(self, redo=False):
        self.require_edit()
        if self.session.step(redo):
            if not any(section["id"] == self.section_id for section in self.document["sections"]):
                self.section_id = self.document["sections"][0]["id"]
            self.list_offset = 0
            self.status = "다시 실행했습니다." if redo else "실행을 취소했습니다."
        else:
            self.status = NO_CHANGE

    def workspace(self, save=False, choose=False):
        self.require_edit()
        options = {"filetypes": [("구간 JSON", "*.json"), ("모든 파일", "*.*")],
                   "initialdir": str((self.path or data.WORKSPACE).parent)}
        if save:
            path = self.path
            if choose or path is None or path in (data.SEED, data.DRAFT_EXAMPLE):
                filename = dialog(lambda parent: filedialog.asksaveasfilename(
                    parent=parent, title="작업 저장", defaultextension=".json", **options))
                if not filename:
                    return
                path = Path(filename).resolve()
            if path in (data.SEED, data.DRAFT_EXAMPLE):
                raise ValueError("작업을 다른 이름으로 저장해 주세요.")
            data.save(path, self.document)
            self.path = path
            self.session.saved = deepcopy(self.document)
            self.status = f"저장했습니다. {path.name}"
        else:
            filename = dialog(lambda parent: filedialog.askopenfilename(parent=parent, title="작업 열기", **options))
            if not filename:
                return
            path = Path(filename).resolve()
            document = data.load(path)
            if not self.confirm_discard():
                return
            self.path = path
            self.session = EditSession(document)
            self.section_id, self.selected, self.list_offset = document["sections"][0]["id"], None, 0
            self.fit()
            self.status = f"작업을 열었습니다. {path.name}"

    def confirm_discard(self):
        return not self.session.dirty or dialog(lambda parent: messagebox.askyesno(
            "저장되지 않은 작업", "저장하지 않은 변경 사항을 버릴까요?", parent=parent))

    def open_draft(self, example=False):
        path = data.DRAFT_EXAMPLE if example else dialog(lambda parent: filedialog.askopenfilename(
            parent=parent, title="AI 초안 열기", initialdir=str(data.DATA),
            filetypes=[("구간 JSON", "*.json"), ("모든 파일", "*.*")]))
        if not path:
            return
        draft = data.load(path, base=self.session.document)
        ids = {section["id"] for section in draft["sections"]}
        section_id = self.section_id if self.section_id in ids else draft["sections"][0]["id"]
        self.show_preview(draft, section_id)
        self.selected, self.list_offset = None, 0
        self.fit()

    def show_preview(self, draft, section_id):
        source = data.find_section(draft, section_id)
        ids = {obj["id"] for obj in source["objects"]}.union(source.get("remove", ()))
        preview, applied, skipped = data.apply_draft(self.session.document, draft, section_id, ids)
        if self.draft is None:
            self.before_preview = (self.camera.x, self.camera.y, self.camera.zoom, self.selected, self.list_offset)
            self.preview_visible = self.visible
        self.draft, self.preview, self.preview_section = draft, preview, section_id
        self.pick_spawn = False
        self.status = f"초안 [{section_id}] | 변경 {len(applied)}건 · 보호 {len(skipped)}건"

    def close_draft(self):
        if self.draft is None:
            return
        self.camera.x, self.camera.y, self.camera.zoom, self.selected, self.list_offset = self.before_preview
        self.draft = self.preview = self.preview_section = None
        self.preview_visible = None
        self.status = "작업으로 돌아왔습니다."

    def apply(self):
        if self.draft is None:
            raise ValueError("초안을 먼저 열어 주세요.")
        section_id = self.preview_section
        source = data.find_section(self.draft, section_id)
        current = data.find_section(self.session.document, section_id)
        existing = {obj["id"] for obj in current["objects"]}
        rows = [(obj["id"], f"{'수정' if obj['id'] in existing else '추가'}   {obj['id']}")
                for obj in source["objects"]]
        rows.extend((object_id, f"삭제   {object_id}") for object_id in source.get("remove", ()))
        ids = dialog(ChoiceDialog, f"[{section_id}]에 적용", rows, multiple=True).result
        if not ids:
            return
        result, applied, skipped = data.apply_draft(self.session.document, self.draft, section_id, set(ids))
        self.session.replace(result)
        self.close_draft()
        if applied:
            changed_section = self.section_id != section_id
            self.section_id, self.list_offset = section_id, 0
            self.select_list(applied[0])
            if changed_section:
                self.fit()
        message = f"[{section_id}]에 {len(applied)}건을 반영했습니다."
        self.status = f"{message} 보호된 항목 {', '.join(skipped)}" if skipped else message

    def set_spawn(self, pixel):
        self.require_edit()
        if self.section["locked"]:
            raise ValueError("구간 잠금을 먼저 해제해 주세요.")
        before = deepcopy(self.document)
        self.section["spawn"] = [coordinate(value, self.snap) for value in self.point(pixel)]
        self.session.finish(before)
        self.status = f"시작점을 옮겼습니다. {number_text(self.section['spawn'])}"
        self.pick_spawn = False

    def begin_play(self):
        self.require_edit()
        self.action = "play"

    def quit(self):
        if self.confirm_discard():
            self.action = "quit"

    def select_list(self, object_id):
        self.selected = object_id
        for index, obj in enumerate(sketch_objects(self.section)):
            if obj["id"] == object_id:
                self.list_offset = min(index, max(self.list_offset, index - LIST_ROWS + 1))
                return

    def pick(self, pixel):
        visible = self.visible
        objects = sorted(sketch_objects(self.section), key=lambda obj: (LAYERS.index(obj["layer"]), obj["order"]))
        for obj in reversed(objects):
            if obj["layer"] in visible and not self.reason(obj) and inside(self.point(pixel, obj), sketch_bounds(obj)):
                return obj
        return None

    def screen_corners(self, obj):
        left, bottom, right, top = sketch_bounds(obj)
        for index, (x, y) in enumerate(((left, bottom), (right, bottom), (left, top), (right, top))):
            u, v = self.camera.world_to_screen(x, y)
            yield index, round(u), self.height - round(v)

    def try_resize(self, pixel):
        obj = self.object
        if self.draft is not None or obj is None or obj["type"] != "solid" or self.reason(obj):
            return False
        if obj["layer"] not in self.visible:
            return False
        for index, x, y in self.screen_corners(obj):
            if abs(pixel[0] - x) <= 7 and abs(pixel[1] - y) <= 7:
                self.resize = (deepcopy(self.document), obj, pixel, index, sketch_bounds(obj))
                pico.SDL_CaptureMouse(True)
                return True
        return False

    def update_resize(self, pixel):
        _, obj, start, corner, bounds = self.resize
        if pixel == start:
            set_solid_bounds(obj, bounds)
            return
        left, bottom, right, top = bounds
        corner_x = right if corner % 2 else left
        corner_y = top if corner >= 2 else bottom
        x = coordinate(corner_x + (pixel[0] - start[0]) / self.camera.zoom, self.snap)
        y = coordinate(corner_y - (pixel[1] - start[1]) / self.camera.zoom, self.snap)
        minimum = GRID if self.snap else 1
        nx = max(left + minimum, x) if corner % 2 else min(right - minimum, x)
        ny = max(bottom + minimum, y) if corner >= 2 else min(top - minimum, y)
        set_solid_bounds(obj, (left if corner % 2 else nx, bottom if corner >= 2 else ny,
                               nx if corner % 2 else right, ny if corner >= 2 else top))

    def rectangle(self, pixel):
        x0, y0 = self.drawing
        x1, y1 = (coordinate(value, self.snap) for value in self.point(pixel))
        _, width, height = BLOCK_TOOLS[self.tool]
        if x1 == x0:
            x1 = x0 + width
        if y1 == y0:
            y1 = y0 + height
        return min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)

    def start_drag(self, pixel):
        obj = self.pick(pixel)
        self.select_list(obj["id"] if obj is not None else None)
        if obj is not None and self.draft is None:
            self.drag = (deepcopy(self.document), obj, pixel, self.point(pixel, obj), tuple(obj["position"]))
            pico.SDL_CaptureMouse(True)

    def translate(self, pixel):
        _, obj, start, origin, position = self.drag
        if pixel == start:
            obj["position"] = list(position)
            return
        point = self.point(pixel, obj)
        obj["position"] = [coordinate(value + new - old, self.snap)
                           for value, new, old in zip(position, point, origin)]

    def finish_gesture(self, *, cancel=False):
        transaction = self.resize or self.drag
        if self.drawing is not None or transaction is not None:
            self.drag = self.resize = self.drawing = None
            pico.SDL_CaptureMouse(False)
        if transaction is not None:
            before = transaction[0]
            if cancel:
                self.session.document = before
            elif self.session.finish(before):
                self.status = "지형 배치를 수정했습니다."

    def toggle_layer(self, field, layer):
        if self.draft is not None and field == "hidden_layers":
            self.preview_visible.symmetric_difference_update({layer})
            return
        self.require_edit()
        before = deepcopy(self.document)
        settings = self.document.setdefault("editor", {})
        changed = set(settings.get(field, ())).symmetric_difference({layer})
        settings[field] = [item for item in LAYERS if item in changed]
        self.session.finish(before)

    def click_spawn(self):
        self.require_edit()
        if self.section["locked"]:
            raise ValueError("구간 잠금을 먼저 해제해 주세요.")
        self.pick_spawn = not self.pick_spawn
        self.tool = None
        self.status = "맵에서 캐릭터의 발이 놓일 위치를 클릭하세요."

    def on_key(self, key, modifiers):
        control = modifiers & pico.KMOD_CTRL
        shift = modifiers & pico.KMOD_SHIFT
        if key == pico.SDLK_ESCAPE:
            if self.drag is not None or self.resize is not None or self.drawing is not None:
                self.finish_gesture(cancel=True)
            elif self.pick_spawn:
                self.pick_spawn = False
            elif self.draft is not None:
                self.close_draft()
            elif self.tool is not None:
                self.choose_tool(None)
            else:
                self.quit()
            return
        self.finish_gesture()
        if control and key == pico.SDLK_s:
            self.workspace(save=True, choose=bool(shift))
        elif control and key == pico.SDLK_o:
            self.workspace()
        elif control and key == pico.SDLK_i:
            self.open_draft()
        elif control and key == pico.SDLK_z:
            self.history(redo=bool(shift))
        elif control and key == pico.SDLK_y:
            self.history(redo=True)
        elif control and key == pico.SDLK_d:
            self.duplicate_or_delete(duplicate=True)
        elif key == pico.SDLK_DELETE:
            self.duplicate_or_delete()
        elif key == pico.SDLK_F5:
            self.begin_play()
        elif key == pico.SDLK_F6:
            self.blockout = not self.blockout
        elif key == pico.SDLK_f:
            self.fit()
        elif key == pico.SDLK_p:
            self.click_spawn()
        elif key == pico.SDLK_g:
            if shift:
                self.snap = not self.snap
            else:
                self.grid = not self.grid
        elif key == pico.SDLK_h:
            self.collisions = not self.collisions

    def on_event(self, event):
        if event.type == pico.SDL_QUIT:
            self.finish_gesture()
            self.quit()
        elif event.type == pico.SDL_WINDOWEVENT:
            self.finish_gesture(cancel=True)
            if self.pan is not None:
                self.pan = None
                pico.SDL_CaptureMouse(False)
        elif event.type == pico.SDL_KEYDOWN:
            self.on_key(event.key, event.mod)
        elif event.type == pico.SDL_MOUSEWHEEL:
            if (event.y and inside(self.mouse, VIEW)
                    and all(item is None for item in (self.drag, self.pan, self.resize, self.drawing))):
                self.zoom(event.y, self.mouse)
            elif event.y and self.mouse[0] >= VIEW[2] and LIST_TOP <= self.mouse[1] < VIEW[3]:
                maximum = max(0, len(sketch_objects(self.section)) - LIST_ROWS)
                self.list_offset = max(0, min(maximum, self.list_offset - event.y * 2))
        elif event.type == pico.SDL_MOUSEMOTION:
            self.mouse = (event.x, event.y)
            if self.pan is not None:
                self.camera.x -= (self.mouse[0] - self.pan[0]) / self.camera.zoom
                self.camera.y += (self.mouse[1] - self.pan[1]) / self.camera.zoom
                self.pan = self.mouse
            elif self.drag is not None:
                self.translate(self.mouse)
            elif self.resize is not None:
                self.update_resize(self.mouse)
        elif event.type == pico.SDL_MOUSEBUTTONDOWN:
            self.mouse = (event.x, event.y)
            if any(item is not None for item in (self.drag, self.pan, self.resize, self.drawing)):
                return
            if inside(self.mouse, VIEW):
                if event.button == pico.SDL_BUTTON_LEFT:
                    if self.pick_spawn:
                        self.set_spawn(self.mouse)
                    elif self.tool is not None and self.draft is None:
                        self.drawing = tuple(coordinate(value, self.snap) for value in self.point(self.mouse))
                        pico.SDL_CaptureMouse(True)
                    elif not self.try_resize(self.mouse):
                        self.start_drag(self.mouse)
                elif event.button == pico.SDL_BUTTON_MIDDLE:
                    self.pan = self.mouse
                    pico.SDL_CaptureMouse(True)
            elif event.button == pico.SDL_BUTTON_LEFT:
                for rect, action in self.buttons:
                    if inside(self.mouse, rect):
                        action()
                        break
        elif event.type == pico.SDL_MOUSEBUTTONUP:
            self.mouse = (event.x, event.y)
            if event.button == pico.SDL_BUTTON_LEFT:
                if self.drag is not None:
                    self.translate(self.mouse)
                elif self.resize is not None:
                    self.update_resize(self.mouse)
                elif self.drawing is not None:
                    bounds = self.rectangle(self.mouse)
                    self.finish_gesture()
                    self.add_block(self.tool, bounds)
                self.finish_gesture()
            elif event.button == pico.SDL_BUTTON_MIDDLE and self.pan is not None:
                self.pan = None
                pico.SDL_CaptureMouse(False)

    def label(self, x, y, value, color=INK, *, small=False):
        font = self.small_font if small else self.font
        font.draw(x, self.height - y, value, color)

    def button(self, x, y, width, text, action, *, active=False, height=23):
        rect = (x, y, x + width, y + height)
        hovered = inside(self.mouse, rect)
        fill(rect, (41, 76, 77) if active else (48, 65, 77) if hovered else (34, 48, 60))
        self.label(x + 5, y + height // 2, text, ACCENT if active else INK, small=True)
        self.buttons.append((rect, action))

    def box(self, bounds, color, camera=None):
        camera = camera or self.camera
        left, bottom = camera.world_to_screen(*bounds[:2])
        right, top = camera.world_to_screen(*bounds[2:])
        pico.draw_rectangle(round(left), round(bottom), round(right), round(top), *color)

    def draw_grid(self):
        left, bottom = self.point((VIEW[0], VIEW[3]))
        right, top = self.point((VIEW[2], VIEW[1]))
        step = GRID
        while step * self.camera.zoom < 11:
            step *= 2
        for x in range(floor(left / step) * step, ceil(right), step):
            u, _ = self.camera.world_to_screen(x, 0)
            pico.draw_line(round(u), self.height - VIEW[3], round(u), self.height - VIEW[1], 114, 157, 172, 62)
        for y in range(floor(bottom / step) * step, ceil(top), step):
            _, v = self.camera.world_to_screen(0, y)
            pico.draw_line(VIEW[0], round(v), VIEW[2], round(v), 114, 157, 172, 62)

    def draw_world(self):
        left, top, right, bottom = VIEW
        clip = pico.SDL_Rect(left, top, right - left, bottom - top)
        pico.SDL_RenderSetClipRect(pico.renderer, byref(clip))
        try:
            self.bridge.blockout = self.blockout
            self.bridge.draw(self.camera, sealed=self.sealed, layout=self.document, visible=self.visible)
            self.bridge.draw_foreground(self.camera, layout=self.document, visible=self.visible)
            if self.grid:
                previous = pico.SDL_BlendMode()
                pico.SDL_GetRenderDrawBlendMode(pico.renderer, byref(previous))
                pico.SDL_SetRenderDrawBlendMode(pico.renderer, pico.SDL_BLENDMODE_BLEND)
                try:
                    self.draw_grid()
                finally:
                    pico.SDL_SetRenderDrawBlendMode(pico.renderer, previous)
            if self.collisions and "play" in self.visible:
                for bounds in right_bridge.bridge_terrain(self.sealed, self.document):
                    self.box(bounds, (248, 156, 104))
                left, right = right_bridge.test_span(self.document)
                self.box((left, data.TEST_GROUND - 8, right, data.TEST_GROUND), (248, 156, 104))
            for section in self.document["sections"]:
                x, y, width, height = section["bounds"]
                color = ACCENT if section is self.section else (137, 158, 172)
                self.box((x, y, x + width, y + height), color)
                u, v = self.camera.world_to_screen(x, y + height)
                if VIEW[0] - 260 <= u < VIEW[2] and VIEW[1] <= self.height - v < VIEW[3]:
                    self.label(round(u) + 4, round(self.height - v) + 10, section["name"][:40], color)
            x, y = map(round, self.camera.world_to_screen(*self.section["spawn"]))
            pico.draw_line(x - 9, y, x + 9, y, *ACCENT)
            pico.draw_line(x, y - 9, x, y + 9, *ACCENT)
            obj = self.object
            if obj is not None and obj["layer"] in self.visible:
                self.box(sketch_bounds(obj), (255, 226, 132), right_bridge.placement_camera(self.camera, obj))
                if obj["type"] == "solid" and not self.reason(obj) and self.draft is None and self.tool is None:
                    for _, x, y in self.screen_corners(obj):
                        fill((x - 4, y - 4, x + 5, y + 5), (255, 226, 132))
            if self.drawing is not None:
                right_bridge.draw_block(self.camera, self.rectangle(self.mouse), ACCENT, (48, 90, 98))
        finally:
            pico.SDL_RenderSetClipRect(pico.renderer, None)

    def draw_toolbar(self):
        commands = (
            (79, "작업 열기", self.workspace), (60, "저장", lambda: self.workspace(save=True)),
            (65, "다른 이름", lambda: self.workspace(save=True, choose=True)),
            (78, "초안 열기", self.open_draft), (83, "예제 초안", lambda: self.open_draft(True)),
            (67, "선택 적용", self.apply), (68, "작업 복귀", self.close_draft), (84, "테스트 F5", self.begin_play),
        )
        x = 7
        for width, name, action in commands:
            self.button(x, 6, width, name, action, active=name.startswith("테스트"))
            x += width + 4
        mode = "초안 미리보기" if self.draft is not None else "편집 중"
        file = self.path.name if self.path is not None else "제목 없음"
        dirty = " *" if self.session.dirty else ""
        self.label(655, 17, f"{mode}  |  {file[:20]}{dirty}", ACCENT)
        self.button(7, 34, 68, "구간 맞춤 F", self.fit)
        self.button(79, 34, 70, "시작점 P", self.click_spawn, active=self.pick_spawn)
        for index, (layer, name) in enumerate(zip(LAYERS, LAYER_NAMES)):
            x = 155 + index * 119
            self.button(x, 34, 68, f"{name} {'표시' if layer in self.visible else '숨김'}",
                        lambda item=layer: self.toggle_layer("hidden_layers", item), active=layer in self.visible)
            self.button(x + 70, 34, 46, "잠금" if layer not in self.layer_locks else "잠김",
                        lambda item=layer: self.toggle_layer("locked_layers", item), active=layer in self.layer_locks)
        for x, width, text, field in ((514, 59, "격자 G", "grid"), (577, 62, "격자 맞춤", "snap"),
                                      (643, 85, "충돌 표시 H", "collisions")):
            self.button(x, 34, width, text, lambda item=field: setattr(self, item, not getattr(self, item)),
                        active=getattr(self, field))
        self.button(737, 34, 105, "장벽 닫힘" if self.sealed else "장벽 열림",
                    lambda: setattr(self, "sealed", not self.sealed), active=self.sealed)
        self.button(847, 34, 52, "실행 취소", self.history)
        self.button(903, 34, 51, "다시 실행", lambda: self.history(True))

    def draw_palette(self):
        section = self.section
        self.label(9, 76, section["name"][:18], ACCENT)
        self.label(9, 94, f"[{section['id'][:17]}]" + (" 잠김" if section["locked"] else ""), MUTED, small=True)
        self.button(7, 106, 83, "구간 선택", self.choose_section)
        self.button(94, 106, 54, "새 구간", lambda: self.edit_section(True))
        self.button(7, 133, 141, "구간 설정", self.edit_section)
        self.label(9, 174, "지형 그리기", ACCENT)
        self.button(7, 186, 141, "선택 · 이동", lambda: self.choose_tool(None), active=self.tool is None)
        for index, (key, (name, _, _)) in enumerate(BLOCK_TOOLS.items(), start=1):
            self.button(7, 186 + index * 27, 141, f"{name} 그리기",
                        lambda item=key: self.choose_tool(item), active=self.tool == key)
        self.label(9, 338, "끌어서 사각형 그리기", MUTED, small=True)
        self.label(9, 354, "모서리를 끌어 크기 조절", MUTED, small=True)
        self.button(7, 391, 141, "게임 화면 참고 F6" if self.blockout else "사각형으로 보기 F6",
                    lambda: setattr(self, "blockout", not self.blockout), active=not self.blockout)
        self.label(9, 431, "단위는 월드 좌표입니다.", MUTED, small=True)

    def draw_inspector(self):
        self.label(742, 75, "선택한 지형", ACCENT)
        obj = self.object
        if obj is not None:
            self.label(742, 94, placement_name(obj)[:23])
            self.label(742, 111, obj["id"][:28], MUTED, small=True)
            left, bottom, right, top = sketch_bounds(obj)
            self.label(742, 132, f"위치  {left:.1f}, {bottom:.1f}", small=True)
            self.label(742, 150, f"폭 {right - left:.1f}    높이 {top - bottom:.1f}", small=True)
            self.label(742, 174, "사각형 충돌" if obj["collision"] is not None else "문 위치 표시 · 충돌 없음",
                       MUTED, small=True)
            if obj["type"] == "device":
                self.label(742, 193, "B1 격파로 열리는 장벽입니다.", MUTED, small=True)
                self.label(742, 207, "게임에서 관리하는 장치입니다.", MUTED, small=True)
            elif self.reason(obj):
                self.label(742, 193, "구간·레이어·항목 잠금이 적용됩니다.", MUTED, small=True)
            elif data.linked(self.document, obj):
                self.label(742, 193, "연결된 항목은 복제·삭제할 수 없습니다.", MUTED, small=True)
        else:
            self.label(742, 95, "맵의 사각형이나 목록을 클릭하세요.", MUTED, small=True)
        self.button(739, 219, 108, "좌표 · 크기", self.edit_object)
        self.button(851, 219, 103, "잠금 해제" if obj and obj["locked"] else "항목 잠금", self.lock_object)
        self.button(739, 245, 108, "복제", lambda: self.duplicate_or_delete(duplicate=True))
        self.button(851, 245, 103, "삭제", self.duplicate_or_delete)
        objects = sketch_objects(self.section)
        self.label(742, 280, f"구간 배치 ({len(objects)})", ACCENT, small=True)
        self.list_offset = min(self.list_offset, max(0, len(objects) - LIST_ROWS))
        for row, item in enumerate(objects[self.list_offset:self.list_offset + LIST_ROWS]):
            prefix = ("*" if self.reason(item) else " ") + ("-" if item["layer"] not in self.visible else " ")
            self.button(739, LIST_TOP + row * LIST_STEP, 215, f"{prefix} {placement_name(item)[:24]}",
                        lambda object_id=item["id"]: self.select_list(object_id),
                        active=self.selected == item["id"], height=17)

    def draw(self):
        self.buttons.clear()
        fill((0, 0, self.width, self.height), PANEL)
        fill(VIEW, (12, 21, 29))
        self.draw_world()
        self.draw_toolbar()
        self.draw_palette()
        self.draw_inspector()
        self.label(8, 504, self.status[:100] or "편집할 준비가 되었습니다.", ACCENT)
        x, y = self.point(self.mouse)
        self.label(8, 525, f"가운데 버튼으로 이동  ·  휠로 확대·축소  ·  Shift+G 격자 맞춤  ·  Ctrl+Z 실행 취소    |    "
                            f"{self.camera.zoom:.2f}×   X {x:.0f}  Y {y:.0f}", MUTED)
        pico.update_canvas()


def run_editor(path, camera_type, poll_events, play, set_fullscreen):
    editor = SectionEditor(path, camera_type)
    editor.draw()
    while True:
        start = perf_counter()
        for event in poll_events():
            editor.handle_error(lambda: editor.on_event(event))
            if editor.action is not None:
                break
        if editor.action == "quit":
            return
        if editor.action == "play":
            editor.action = None
            snapshot = deepcopy(editor.document), tuple(editor.section["spawn"]), editor.sealed
            try:
                result = play(False, section_test=snapshot)
            except ValueError as error:
                editor.status = str(error)
            else:
                if result is None:
                    # Keep the editor open when closing the test with unsaved changes.
                    if editor.confirm_discard():
                        return
                if result or pico.SDL_GetWindowFlags(pico.window) & pico.SDL_WINDOW_FULLSCREEN:
                    set_fullscreen(False)
                editor.status = "플레이 테스트를 끝내고 편집으로 돌아왔습니다."
        editor.draw()
        sleep(max(0, 1 / 60 - (perf_counter() - start)))
