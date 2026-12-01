"""Compare grounded and airborne successful-hit recoil with real SDL sprites."""

import json
import os
from math import ceil
from pathlib import Path
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import ImageDraw, ImageFont
from pico2d import pico2d as pico
from lower_caves import LowerCaves
from pillbug import Pillbug
from player import (ASSET_ROOT, Animation, Player, ATTACK_RECOIL_DURATION,
                    ATTACK_RECOIL_SPEED, ATTACK_RECOIL_GROUND_FRICTION)
from tools.preview_lower_route_a import read_render


SIZE = (960, 400)
PANEL_WIDTH = SIZE[0] // 2
STEP = .02
OUTPUT = ROOT / "docs/attack-recoil"


class PanelCamera:
    zoom = .85

    def __init__(self, index):
        self.offset = index * PANEL_WIDTH

    def world_to_screen(self, x, y):
        return self.offset + (x - 350) * self.zoom, 45 + y * self.zoom


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    pico.open_canvas(*SIZE)
    try:
        folder = ASSET_ROOT / "sprites/enemies"
        crawl = Animation(folder / "stone-pillbug-moss-crawl-left.png",
                          [{"x": i % 4 * 170, "y": i // 4 * 72, "width": 170, "height": 72}
                           for i in range(8)], (85, 71), 1, 8)
        poses = pico.load_image(str(folder / "stone-pillbug-roll-flip.png"))
        hurt = pico.load_image(str(folder / "stone-pillbug-hurt.png"))
        cases, traces, frames = [], [], []
        for index, height in enumerate((0, 220)):
            player = Player(600, 0, 2000, spawn_y=height)
            bug = Pillbug(700, 1200, 0)
            bug.x, bug.floor_y = 700, height
            initial_hp = bug.hp
            gallery = LowerCaves.__new__(LowerCaves)
            gallery.room, gallery.pillbugs, gallery.hit_impacts = "gallery", [bug], []
            player.attack_animation_key = "air_attack" if height else "attack"
            player.attack_facing, player.swing_id = 1, 1
            player.attack_time = player.slash_starts[player.attack_animation_key]
            player.slash = (0, 1, player.attack_animation_key)
            gallery.update_enemies(player, 0)
            assert player.recoil_remaining == ATTACK_RECOIL_DURATION and bug.hp < initial_hp, (
                height, bug.hp, player.recoil_remaining, player.slash, bug.body_bounds())
            cases.append((player, bug, gallery, PanelCamera(index)))
        font = ImageFont.truetype("C:/Windows/Fonts/malgun.ttf", 18)
        count = ceil(ATTACK_RECOIL_DURATION / STEP) + 5
        for frame in range(count):
            pico.clear_canvas()
            values = []
            for index, (player, bug, gallery, camera) in enumerate(cases):
                if frame:
                    player.update(0, False, STEP)
                    gallery.update_enemies(player, STEP)
                clip = pico.SDL_Rect(index * PANEL_WIDTH, 0, PANEL_WIDTH, SIZE[1])
                pico.SDL_RenderSetClipRect(pico.renderer, clip)
                left = index * PANEL_WIDTH
                pico.draw_rectangle(left, 0, left + PANEL_WIDTH, SIZE[1], 12, 27, 34, filled=True)
                pico.draw_rectangle(left, 0, left + PANEL_WIDTH, 45, 31, 49, 49, filled=True)
                if index:
                    x0, y = camera.world_to_screen(670, 220)
                    pico.draw_rectangle(x0, y - 12, left + PANEL_WIDTH, y, 53, 76, 72, filled=True)
                bug.draw(crawl, poses, camera, hurt)
                player.draw(camera)
                pico.SDL_RenderSetClipRect(pico.renderer, None)
                values.append({"x": player.x, "y": player.y,
                               "remaining": player.recoil_remaining, "distance": 600 - player.x})
            picture = read_render(0, 0, *SIZE)
            labels = ImageDraw.Draw(picture)
            for index, label in enumerate(("지상 · 마찰로 빠르게 정지", "공중 · 긴 타격 반동")):
                labels.text((index * PANEL_WIDTH + 18, 12), label, font=font, fill=(205, 234, 220))
                labels.text((index * PANEL_WIDTH + 18, 38), f"{values[index]['distance']:.1f} 월드 단위",
                            font=font, fill=(155, 215, 200))
            frames.append(picture)
            traces.append({"time": frame * STEP, "ground": values[0], "air": values[1]})
        air = ATTACK_RECOIL_SPEED * ATTACK_RECOIL_DURATION / 2
        ground = air / ATTACK_RECOIL_GROUND_FRICTION
        assert abs(traces[-1]["ground"]["distance"] - ground) < 1e-6
        assert abs(traces[-1]["air"]["distance"] - air) < 1e-6
        frames[round(ATTACK_RECOIL_DURATION / STEP)].save(OUTPUT / "comparison.png")
        frames[0].save(OUTPUT / "comparison.webp", save_all=True, append_images=frames[1:],
                       duration=[250] + [40] * (count - 2) + [800], loop=0, quality=85)
        (OUTPUT / "trace.json").write_text(json.dumps(traces, indent=2) + "\n", encoding="utf-8")
        print(f"Successful hits: ground {ground:g}, air {air:g}; saved {count} SDL frames")
    finally:
        pico.close_canvas()


if __name__ == "__main__":
    main()
