"""World-anchored shrine, ceiling shafts and drifting illuminated dust."""

import json
from ctypes import byref, c_int
from math import sin
from time import perf_counter

from pico2d import pico2d as pico

from player import ASSET_ROOT
from lower_route_atmosphere import draw_layer


class RelicShrine:
    def __init__(self, height):
        self.height = height
        path = ASSET_ROOT / "concepts/relic-acquisition-shrine-v1.json"
        self.metadata = json.loads(path.read_text(encoding="utf-8"))
        self.stone = pico.load_image(str(path.parent / self.metadata["image"]))
        self.glow = pico.load_image(str(ASSET_ROOT / "sprites/relic/relic-blue-glow-v1.png"))
        pico.SDL_SetTextureBlendMode(self.glow.texture, pico.SDL_BLENDMODE_ADD)
        pico.SDL_SetTextureScaleMode(self.glow.texture, pico.SDL_ScaleModeLinear)
        self.started = perf_counter()

    def draw_stone(self, camera, x, *, tint=None):
        anchor, ground = self.metadata["ground_anchor"]
        scale = self.metadata["world_height"] / ground
        left, bottom = x - anchor * scale, -(self.stone.h - ground) * scale
        if tint is None:
            self.stone.draw_to_origin(*camera.world_to_screen(left, bottom),
                self.stone.w * scale * camera.zoom, self.stone.h * scale * camera.zoom)
        else:
            draw_layer(self.stone, camera, (left, bottom, left + self.stone.w * scale,
                                           bottom + self.stone.h * scale), tint=tint)

    def glow_at(self, camera, x, y, width, height, alpha):
        pico.SDL_SetTextureAlphaMod(self.glow.texture, round(alpha))
        self.glow.draw(*camera.world_to_screen(x, y), width * camera.zoom, height * camera.zoom)

    def draw_light(self, camera, x, y, ceiling, *, collected=False, elapsed=None, backlit=False):
        if x + 650 < camera.x or x - 650 > camera.x + camera.view_width:
            return
        elapsed = perf_counter() - self.started if elapsed is None else elapsed
        if backlit:
            self.draw_backlit_focus(camera, x, y, collected=collected, elapsed=elapsed)
            return
        pulse = .94 + .06 * sin(elapsed * 1.3)
        # The quiet daylight remains after pickup; the magical halo disappears.
        strength = (.55 if collected else 1) * pulse
        previous = pico.SDL_BlendMode()
        pico.SDL_GetRenderDrawBlendMode(pico.renderer, byref(previous))
        pico.SDL_SetRenderDrawBlendMode(pico.renderer, pico.SDL_BLENDMODE_ADD)
        try:
            for offset, width, opacity in ((-65, 95, 65), (0, 55, 115), (78, 28, 78)):
                vertices, indices = [], []
                # Feather both sides and the foot instead of drawing solid triangles.
                for row, (height, spread, fade) in enumerate(((ceiling + 24, .32, .7),
                        (ceiling - 85, .48, 1), (y + 110, 1, .9),
                        (y, 1.05, .22), (0, 1.15, 0))):
                    descent = (height - y) / (ceiling - y)
                    center = x + 175 * descent + offset * (.35 + .65 * descent)
                    for across, weight in ((-1, 0), (-.55, .65), (0, 1), (.55, .65), (1, 0)):
                        sx, sy = camera.world_to_screen(center + width * spread * across, height)
                        vertices.append(pico.SDL_Vertex((sx, self.height - sy),
                            (177, 224, 250, round(opacity * fade * weight * strength))))
                    if row < 4:
                        for col in range(4):
                            start = row * 5 + col
                            indices.extend((start, start + 5, start + 1,
                                            start + 1, start + 5, start + 6))
                data = (pico.SDL_Vertex * len(vertices))(*vertices)
                triangles = (c_int * len(indices))(*indices)
                pico.SDL_RenderGeometry(pico.renderer, None, data, len(vertices), triangles, len(indices))
            self.glow_at(camera, x + 175, ceiling - 18, 165, 75, 140 * strength)
            self.glow_at(camera, x + 25, 25, 540, 90, 105 * strength)
            self.glow_at(camera, x, 170, 460, 440, 30 * strength)
            if not collected:
                self.glow_at(camera, x, y, 225, 210, 85 * pulse)
                self.glow_at(camera, x, y, 70, 65, 40 * pulse)
            for index in range(22):
                height = 32 + (index * 137.7 + elapsed * (9 + index % 5)) % (ceiling - 65)
                center = x + 175 * height / ceiling
                drift = sin(elapsed * .35 + index * 2.4) * 28
                px = center + (index * 73 % 210) - 105 + drift
                alpha = (32 + 65 * (.5 + .5 * sin(elapsed * .8 + index))) * strength
                size = 5 + index % 3 * 2
                self.glow_at(camera, px, height, size, size, alpha)
        finally:
            pico.SDL_SetTextureAlphaMod(self.glow.texture, 255)
            pico.SDL_SetRenderDrawBlendMode(pico.renderer, previous)

    def draw_backlit_focus(self, camera, x, y, *, collected, elapsed):
        """Keep the functional halo on its own plane; the daylight is drawn farther back."""
        pulse = .95 + .05 * sin(elapsed * 1.3)
        strength = (.55 if collected else 1) * pulse
        previous = pico.SDL_BlendMode()
        pico.SDL_GetRenderDrawBlendMode(pico.renderer, byref(previous))
        pico.SDL_SetRenderDrawBlendMode(pico.renderer, pico.SDL_BLENDMODE_ADD)
        try:
            self.glow_at(camera, x + 12, 16, 330, 48, 30 * strength)
            if not collected:
                self.glow_at(camera, x, y, 160, 170, 58 * pulse)
                self.glow_at(camera, x, y, 60, 58, 26 * pulse)
            for index in range(10):
                py = 32 + (index * 37.7 + elapsed * (5 + index % 3)) % 330
                px = x + (index * 73 % 190) - 95 + sin(elapsed * .3 + index) * 18
                alpha = (20 + 22 * (.5 + .5 * sin(elapsed * .8 + index))) * strength
                self.glow_at(camera, px, py, 4 + index % 2 * 2, 4 + index % 2 * 2, alpha)
        finally:
            pico.SDL_SetTextureAlphaMod(self.glow.texture, 255)
            pico.SDL_SetRenderDrawBlendMode(pico.renderer, previous)
