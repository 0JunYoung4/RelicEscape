"""Capture actual enemy-hit rendering and the shared hit-stop clock in SDL."""

from argparse import ArgumentParser
from ctypes import c_ubyte
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import Image, ImageDraw, ImageFont
from pico2d import pico2d as pico

from crystal_golem import ATTACK_RELEASE, CrystalGolem
from hit_impact import IMPACT_DURATION, HitImpact
from hit_stop import HitStopClock
from pillbug import Pillbug
from player import ASSET_ROOT, Animation, Player
from shield_soldier import ShieldSoldier


SIZE = (1080, 320)
PANEL_WIDTH = SIZE[0] // 3
STEP_MS = 20
HIT_MS = 400
ATTACK_MS = HIT_MS - 80
END_MS = 2200


class PanelCamera:
    def __init__(self, index):
        # The light pillbug travels farther; frame its complete recoil too.
        self.zoom = .75 if index == 1 else 1.1
        self.x = 225 if index == 1 else 240
        self.y = -43 / self.zoom
        self.offset = index * PANEL_WIDTH

    def world_to_screen(self, x, y):
        return self.offset + (x - self.x) * self.zoom, (y - self.y) * self.zoom


def load_animation(stem):
    folder = ASSET_ROOT / "sprites/enemies"
    data = json.loads((folder / f"{stem}.json").read_text(encoding="utf-8"))
    return Animation(folder / data["image"], data["frames"], data["foot_anchor"],
                     data["scale"], data["fps"], data.get("frame_durations_ms", ()))


def fonts():
    path = Path("C:/Windows/Fonts/malgun.ttf")
    if path.exists():
        return ImageFont.truetype(str(path), 18), ImageFont.truetype(str(path), 13)
    return ImageFont.load_default(size=18), ImageFont.load_default(size=13)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "docs")
    options = parser.parse_args()
    output = options.output_dir
    output.mkdir(parents=True, exist_ok=True)
    pico.open_canvas(*SIZE)
    try:
        walk = load_animation("stone-crystal-golem-walk-left-v2")
        attack = load_animation("stone-crystal-golem-attack-left-v1")
        crawl = Animation(ASSET_ROOT / "sprites/enemies/stone-pillbug-moss-crawl-left.png",
                          [{"x": i % 4 * 170, "y": i // 4 * 72, "width": 170, "height": 72}
                           for i in range(8)], (85, 71), 1, 8)
        poses = pico.load_image(str(ASSET_ROOT / "sprites/enemies/stone-pillbug-roll-flip.png"))
        hurt = pico.load_image(str(ASSET_ROOT / "sprites/enemies/stone-pillbug-hurt.png"))
        crystal = pico.load_image(str(ASSET_ROOT / "sprites/projectiles/back-crystal-shard-v2.png"))
        golem = CrystalGolem(100, 1800)
        golem.x, golem.attack_time, golem.attack_target = 420, .10, (100, 70)
        bug = Pillbug(100, 1800, 0)
        bug.x, bug.attack_cooldown = 420, 10
        shield = ShieldSoldier(420, 0, 100, 1800)
        shield.cooldown = 10
        enemies = (golem, bug, shield)
        players = [Player(300, 0, 2000) for _ in enemies]
        cameras = [PanelCamera(i) for i in range(3)]
        clock = HitStopClock()
        projectiles, impacts, frames, trace = [], [[], [], []], [], []
        pixels = (c_ubyte * (SIZE[0] * SIZE[1] * 4))()
        title_font, detail_font = fonts()
        hit_state = None
        fired_ms = None
        frozen_matches = []
        stills = {}

        for real_ms in range(0, END_MS, STEP_MS):
            emitted = False
            dt = clock.advance(STEP_MS / 1000 if real_ms else 0)
            if dt > 0:
                for index, (enemy, player) in enumerate(zip(enemies, players)):
                    player.update(0, False, dt, attack_pressed=real_ms == ATTACK_MS)
                    if real_ms == HIT_MS:
                        strike = player.get_attack_hitbox()
                        body = enemy.body_bounds()
                        charge = golem.attack_time, golem.attack_target, golem.direction
                        direction = player.attack_facing
                        hit = (enemy.check_strike(strike, player.x, player.attack_power, player.swing_id)
                               if index == 2 else
                               enemy.check_strike(strike, direction, player.attack_power, player.swing_id))
                        if not hit:
                            raise AssertionError(f"Panel {index} sword did not cause damage")
                        if index == 0:
                            assert (golem.attack_time, golem.attack_target, golem.direction) == charge
                        clock.request()
                        player.recoil_from_hit(direction, player.swing_id)
                        impacts[index].append(HitImpact.from_strike(
                            strike, body, direction, downward=False, heavy=index == 0))
                    projectile = enemy.update(dt, player.get_hitbox(), (), 2000)
                    if projectile is not None:
                        projectiles.append(projectile)
                        fired_ms = real_ms
                        emitted = True
                    for impact in impacts[index]:
                        impact.age += dt
                    impacts[index] = [impact for impact in impacts[index] if impact.age < IMPACT_DURATION]
                for projectile in projectiles:
                    projectile.update(dt, (), 2000)

            pico.SDL_SetRenderDrawColor(pico.renderer, 14, 24, 30, 255)
            pico.SDL_RenderClear(pico.renderer)
            for index, (enemy, player, camera) in enumerate(zip(enemies, players, cameras)):
                clip = pico.SDL_Rect(index * PANEL_WIDTH, 55, PANEL_WIDTH, SIZE[1] - 55)
                pico.SDL_RenderSetClipRect(pico.renderer, clip)
                pico.draw_rectangle(index * PANEL_WIDTH, 0, (index + 1) * PANEL_WIDTH - 1, 42,
                                    26, 43, 46, filled=True)
                pico.draw_line(index * PANEL_WIDTH, 43, (index + 1) * PANEL_WIDTH - 1, 43,
                               67, 91, 81)
                if index == 0:
                    golem.draw(walk, camera, attack)
                    for projectile in projectiles:
                        projectile.draw(crystal, camera)
                elif index == 1:
                    bug.draw(crawl, poses, camera, hurt)
                else:
                    shield.draw(camera)
                player.draw(camera)
                for impact in impacts[index]:
                    impact.draw(camera)
            pico.SDL_RenderSetClipRect(pico.renderer, None)
            if pico.SDL_RenderReadPixels(pico.renderer, None, pico.SDL_PIXELFORMAT_RGBA32,
                                        pixels, SIZE[0] * 4) != 0:
                raise RuntimeError(pico.SDL_GetError())
            frame = Image.frombytes("RGBA", SIZE, bytes(pixels)).convert("RGB")
            scene_hash = sha256(frame.tobytes()).hexdigest()
            if real_ms == HIT_MS:
                hit_state = scene_hash
            elif real_ms > HIT_MS and dt == 0:
                frozen_matches.append(scene_hash == hit_state)
            draw = ImageDraw.Draw(frame)
            phase = "명중 / 정지" if real_ms >= HIT_MS and dt == 0 else "명중" if real_ms == HIT_MS else "공격 계속" if golem.fired else "진행"
            for index, label in enumerate(("수정 골렘 · 충전 유지", "공벌레", "방패병 · 후면 명중")):
                left = index * PANEL_WIDTH
                draw.text((left + 12, 8), label, font=title_font, fill=(225, 233, 225))
                draw.text((left + 12, 34), f"{phase}   {real_ms / 1000:.2f}s", font=detail_font,
                          fill=(239, 214, 139) if "명중" in phase else (130, 160, 168))
                if index:
                    draw.line((left, 0, left, SIZE[1]), fill=(42, 62, 67))
            frames.append(frame)
            if real_ms in (380, 400, 520):
                stills[real_ms] = frame.copy()
            if 380 <= real_ms <= 540 or emitted:
                trace.append(dict(real_ms=real_ms, game_ms=round(clock.now * 1000, 3),
                                  active_dt_ms=round(dt * 1000, 3),
                                  golem_charge=golem.attack_time, golem_fired=golem.fired,
                                  golem_flash=golem.hit_flash_remaining,
                                  scene_sha256=scene_hash))

        assert frozen_matches == [True, True], frozen_matches
        assert fired_ms is not None and golem.fired
        assert golem.attack_target == (100, 70)
        assert enemies[0].hp == 33 and enemies[1].hp == 18 and enemies[2].hp == 53
        # One shared palette preserves the short flash without per-frame color churn.
        palette_board = Image.new("RGB", (SIZE[0], SIZE[1] * 3))
        for row, sample in enumerate(stills.values()):
            palette_board.paste(sample, (0, row * SIZE[1]))
        palette = palette_board.quantize(colors=192, method=Image.Quantize.MEDIANCUT)
        gif_frames = [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in frames]
        destination = output / "enemy-hit-feedback.gif"
        gif_frames[0].save(destination, save_all=True, append_images=gif_frames[1:],
                           duration=STEP_MS, loop=0, optimize=True)
        stills[400].save(output / "enemy-hit-feedback.png")
        palette_board.save(output / "enemy-hit-feedback-contact-sheet.png")
        evidence = dict(renderer="SDL software; actual game classes and sprite draw methods",
                        capture_size=list(SIZE), real_duration_ms=END_MS, step_ms=STEP_MS,
                        hit_real_ms=HIT_MS, hitstop_ms=40, identical_frozen_scene_frames=frozen_matches,
                        golem_released_real_ms=fired_ms, golem_release_charge_seconds=ATTACK_RELEASE,
                        golem_original_target_preserved=True, hp_after_hit=[enemy.hp for enemy in enemies],
                        samples=trace)
        (output / "enemy-hit-feedback.json").write_text(
            json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({key: value for key, value in evidence.items() if key != "samples"},
                         ensure_ascii=False))
        print(destination)
    finally:
        pico.close_canvas()


if __name__ == "__main__":
    main()
