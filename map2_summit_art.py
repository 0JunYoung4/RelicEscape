"""The ascent's summit doorway and automatic checkpoint beacon."""

from math import cos, tau

from pico2d import pico2d as pico

from lower_route_atmosphere import draw_layer, draw_soft_light, load_image
from player import ASSET_ROOT


ASSET_DIRECTORY = ASSET_ROOT / "terrain/map2-summit"
DOOR_AMBER = (245, 183, 107)
CHECKPOINT_TEAL = (119, 228, 191)
FRAME_LAMP_UV = (36 / 396, 115 / 524)
PLINTH_LAMP_Y = 34.5


class Map2SummitArt:
    def __init__(self):
        self.frame = load_image(ASSET_DIRECTORY / "door-frame.png")
        self.plinth = load_image(ASSET_DIRECTORY / "checkpoint-plinth.png")
        for image in (self.frame, self.plinth):
            pico.SDL_SetTextureBlendMode(image.texture, pico.SDL_BLENDMODE_BLEND)

    def draw_doorway(self, camera, bounds, reached):
        left, bottom, right, top = bounds
        height = top - bottom
        width = right - left
        if not _visible(camera, bounds):
            return
        lens = (left + width * FRAME_LAMP_UV[0], top - height * FRAME_LAMP_UV[1])
        draw_soft_light(camera, (left + width * .53, bottom + height * .47),
                        (width * .46, height * .48), (7, 14, 21), 188)
        draw_soft_light(camera, (left + width * .36, bottom + height * .56),
                        (width * .30, height * .31), DOOR_AMBER, 34 if reached else 25)
        draw_soft_light(camera, (right - width * .40, bottom + 5),
                        (width * .31, 8), DOOR_AMBER, 66 if reached else 49)
        draw_layer(self.frame, camera, bounds)
        draw_soft_light(camera, lens, (27, 24), DOOR_AMBER, 72)
        draw_soft_light(camera, lens, (7, 9), (255, 221, 158), 221)

    def draw_checkpoint(self, camera, bounds, active, now):
        left, floor, right, _ = bounds
        x = (left + right) / 2
        half_width, height = self.plinth.w / 4, self.plinth.h / 2
        fixture = (x - half_width, floor, x + half_width, floor + height)
        if not _visible(camera, fixture):
            return
        draw_layer(self.plinth, camera, fixture)
        lens = (x, floor + PLINTH_LAMP_Y)
        if active:
            pulse = .5 - .5 * cos(tau * now / 1.8)
            draw_soft_light(camera, (x, floor + 5), (30, 8), CHECKPOINT_TEAL, 47)
            draw_soft_light(camera, lens, (26, 27), CHECKPOINT_TEAL, round(61 + 18 * pulse))
        glow = (202, 255, 222) if active else (137, 207, 192)
        draw_soft_light(camera, lens, (7, 9), glow, 215 if active else 82)


def _visible(camera, bounds):
    left, bottom, right, top = bounds
    return (left < camera.x + camera.view_width and camera.x < right
            and bottom < camera.y + pico.canvas_height / camera.zoom and camera.y < top)
