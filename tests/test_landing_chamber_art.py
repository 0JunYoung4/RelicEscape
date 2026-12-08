"""Check the first landing's settings, compositing state and viewport coverage."""

from ctypes import byref
import gc
import json
import os
from pathlib import Path
import tempfile
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")

from pico2d import pico2d as pico

from game_config import ConfigError
from landing_chamber_art import DEFAULTS, LANDING_ZOOM, LandingChamberArt, load_landing_config
from main import Camera
from tools.preview_lower_route_a import read_render


class LandingChamberConfigTests(unittest.TestCase):
    def test_optional_settings_have_defaults_and_bad_layers_report_the_field(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "landing.json"
            self.assertEqual(load_landing_config(path), DEFAULTS)
            path.write_text(json.dumps({"layers": {"middle": {"parallax": .55}}}), encoding="utf-8")
            self.assertEqual(load_landing_config(path)["layers"]["middle"]["parallax"], .55)
            for patch, field in (({"layers": {"far": {"parallax": float("nan")}}}, "parallax"),
                                 ({"layers": {"play": {"parallax": .9}}}, "play.parallax"),
                                 ({"layers": {"far": {"bounds": [1, 0, 0, 1]}}}, "bounds"),
                                 ({"middle_fog": {"opacity": 256}}, "opacity")):
                with self.subTest(field=field):
                    path.write_text(json.dumps(patch), encoding="utf-8")
                    with self.assertRaisesRegex(ConfigError, field):
                        load_landing_config(path)


class LandingChamberArtTests(unittest.TestCase):
    def test_landing_planes_cover_both_camera_edges_and_restore_sdl_state(self):
        # Finalize textures from closed test canvases before SDL can reuse their addresses.
        gc.collect()
        pico.open_canvas(960, 540)
        art = LandingChamberArt(960, 540, 4096)
        camera = Camera(960, 4096, zoom=LANDING_ZOOM, y=-108 / LANDING_ZOOM)
        try:
            for camera.x in (0, 2048 - camera.view_width / 2, 4096 - camera.view_width):
                with self.subTest(x=camera.x):
                    pico.SDL_RenderSetClipRect(pico.renderer, None)
                    pico.SDL_SetRenderDrawBlendMode(pico.renderer, pico.SDL_BLENDMODE_NONE)
                    pico.SDL_SetRenderDrawColor(pico.renderer, 255, 0, 255, 255)
                    pico.SDL_RenderClear(pico.renderer)
                    pico.SDL_SetRenderDrawBlendMode(pico.renderer, pico.SDL_BLENDMODE_ADD)
                    pico.SDL_ClearError()
                    art.draw(camera)
                    art.draw_foreground(camera)
                    self.assertFalse(pico.SDL_GetError())
                    blend = pico.SDL_BlendMode()
                    pico.SDL_GetRenderDrawBlendMode(pico.renderer, byref(blend))
                    self.assertEqual(blend.value, pico.SDL_BLENDMODE_ADD)
                    pixels = read_render(0, 0, 960, 540)
                    border = [(x, y) for x in range(0, 960, 32) for y in (0, 539)]
                    border.extend((x, y) for y in range(0, 540, 32) for x in (0, 959))
                    self.assertTrue(all(pixels.getpixel(point) != (255, 0, 255) for point in border))
            before = pico.SDL_Rect(30, 20, 890, 490)
            pico.SDL_RenderSetClipRect(pico.renderer, byref(before))
            art.draw(camera)
            after = pico.SDL_Rect()
            pico.SDL_RenderGetClipRect(pico.renderer, byref(after))
            self.assertEqual((after.x, after.y, after.w, after.h), (30, 20, 890, 490))
        finally:
            del art
            gc.collect()
            pico.close_canvas()
