"""Keep the luminous approach's render state and seal release safe."""

from ctypes import byref
import gc
import os
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")

from pico2d import pico2d as pico

from main import Camera
import right_bridge


class BridgeApproachArtTests(unittest.TestCase):
    def setUp(self):
        pico.open_canvas(960, 540)
        self.art = right_bridge.RightBridge(540)
        self.camera = Camera(960, right_bridge.HALL_END,
                             zoom=right_bridge.APPROACH_ZOOM,
                             y=right_bridge.APPROACH_CAMERA_Y)
        self.camera.x = right_bridge.APPROACH_CAMERA_X

    def tearDown(self):
        del self.art
        gc.collect()
        pico.close_canvas()

    def test_native_approach_preserves_the_callers_clip_and_blend_mode(self):
        # The partial clip includes the bright exit and thin light geometry.
        for clip in (None, pico.SDL_Rect(300, 17, 600, 500)):
            with self.subTest(clip_enabled=clip is not None):
                pico.SDL_RenderSetClipRect(pico.renderer, byref(clip) if clip is not None else None)
                initial_blend = pico.SDL_BLENDMODE_ADD if clip is None else pico.SDL_BLENDMODE_BLEND
                pico.SDL_SetRenderDrawBlendMode(pico.renderer, initial_blend)
                pico.SDL_ClearError()
                self.art.draw(self.camera, sealed=False, approach=True)
                self.assertFalse(pico.SDL_GetError())
                restored_blend = pico.SDL_BlendMode()
                pico.SDL_GetRenderDrawBlendMode(pico.renderer, byref(restored_blend))
                self.assertEqual(restored_blend.value, initial_blend)
                self.assertEqual(bool(pico.SDL_RenderIsClipEnabled(pico.renderer)), clip is not None)
                if clip is not None:
                    restored = pico.SDL_Rect()
                    pico.SDL_RenderGetClipRect(pico.renderer, byref(restored))
                    self.assertEqual((restored.x, restored.y, restored.w, restored.h),
                                     (clip.x, clip.y, clip.w, clip.h))
        pico.SDL_RenderSetClipRect(pico.renderer, None)
        pico.SDL_SetRenderDrawBlendMode(pico.renderer, pico.SDL_BLENDMODE_BLEND)

    def test_release_takes_priority_over_the_still_sealed_state(self):
        age = right_bridge.RELEASE_DURATION / 2
        with patch.object(self.art, "_draw_release") as release, \
                patch.object(self.art, "_draw_seal") as seal:
            pico.SDL_ClearError()
            self.art.draw(self.camera, sealed=True, release_age=age, approach=True)
            self.assertFalse(pico.SDL_GetError())
            release.assert_called_once_with(self.camera, age)
            seal.assert_not_called()


if __name__ == "__main__":
    unittest.main()
