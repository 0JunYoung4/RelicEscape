"""Real-time acquisition overlay; the owner pauses world simulation while active."""

from ctypes import byref, c_float, c_ubyte
from pathlib import Path

from pico2d import pico2d as pico

from game_config import GAMEPLAY
from save_menu import ui_font_path


TUTORIAL_IMAGE = Path(__file__).resolve().parent / "assets/ui/relic-tutorial-v2/usage-guide.png"
CONTINUE_TEXT = "X 계속"
HINT_FONT_SIZE = 15
HINT_Y_RATIO = 1 / 30


def _smoothstep(value):
    value = min(1.0, max(0.0, value))
    return value * value * (3 - 2 * value)


class RelicTutorial:
    def __init__(self, config=GAMEPLAY.relic_tutorial):
        self.config = config
        self._image = None
        self._hint = None
        self._snapshot = None
        self.reset()

    @property
    def active(self):
        return self.phase != "hidden"

    @property
    def can_dismiss(self):
        return self.phase == "ready"

    @property
    def alpha(self):
        if self.phase == "hidden":
            return 0.0
        if self.phase == "fade_in":
            return _smoothstep(self._elapsed / self.config.fade_in_seconds)
        if self.phase == "fade_out":
            return 1 - _smoothstep(self._elapsed / self.config.fade_out_seconds)
        return 1.0

    def start(self):
        if self.active:
            return False
        self.phase = "fade_in"
        self._elapsed = 0.0
        self._snapshot = None
        return True

    def reset(self):
        self.phase = "hidden"
        self._elapsed = 0.0
        self._snapshot = None

    def update(self, real_dt, *, dismiss_pressed=False):
        if not self.active:
            return
        # A press made before the card is ready is discarded, never queued.
        if dismiss_pressed and self.can_dismiss:
            self.phase = "fade_out"
            self._elapsed = 0.0
            return
        remaining = max(0.0, real_dt)
        while self.phase not in ("hidden", "ready"):
            duration = {
                "fade_in": self.config.fade_in_seconds,
                "reading": self.config.minimum_read_seconds,
                "fade_out": self.config.fade_out_seconds,
            }[self.phase]
            consumed = min(remaining, max(0.0, duration - self._elapsed))
            self._elapsed += consumed
            remaining -= consumed
            if self._elapsed + 1e-9 < duration:
                break
            self.phase = {"fade_in": "reading", "reading": "ready", "fade_out": "hidden"}[self.phase]
            self._elapsed = 0.0

    def _load_image(self):
        if self._image is None:
            self._image = pico.load_image(str(TUTORIAL_IMAGE))
            # The source is RGB; its texture otherwise defaults to opaque copying.
            pico.SDL_SetTextureBlendMode(self._image.texture, pico.SDL_BLENDMODE_BLEND)
            pico.SDL_SetTextureScaleMode(self._image.texture, pico.SDL_ScaleModeLinear)

    def _capture_background(self):
        scale_x, scale_y = c_float(), c_float()
        pico.SDL_RenderGetScale(pico.renderer, byref(scale_x), byref(scale_y))
        viewport = pico.SDL_Rect()
        try:
            # GetViewport divides by render scale and truncates; ReadPixels needs
            # physical pixels, including the exact letterbox offset.
            pico.SDL_RenderSetScale(pico.renderer, 1, 1)
            pico.SDL_RenderGetViewport(pico.renderer, byref(viewport))
            pixels = (c_ubyte * (viewport.w * viewport.h * 4))()
            if pico.SDL_RenderReadPixels(pico.renderer, viewport, pico.SDL_PIXELFORMAT_RGBA32,
                                        pixels, viewport.w * 4):
                raise RuntimeError(pico.SDL_GetError())
        finally:
            pico.SDL_RenderSetScale(pico.renderer, scale_x.value, scale_y.value)
        texture = pico.SDL_CreateTexture(pico.renderer, pico.SDL_PIXELFORMAT_RGBA32,
                                         pico.SDL_TEXTUREACCESS_STATIC, viewport.w, viewport.h)
        if not texture:
            raise RuntimeError(pico.SDL_GetError())
        if pico.SDL_UpdateTexture(texture, None, pixels, viewport.w * 4):
            pico.SDL_DestroyTexture(texture)
            raise RuntimeError(pico.SDL_GetError())
        self._snapshot = pico.Image(texture)
        pico.SDL_SetTextureBlendMode(texture, pico.SDL_BLENDMODE_NONE)

    def _load_hint(self):
        if self._hint is not None:
            return
        font = pico.load_font(str(ui_font_path()), HINT_FONT_SIZE)
        try:
            surface = pico.TTF_RenderUTF8_Blended(
                font.font, CONTINUE_TEXT.encode("utf-8"), pico.SDL_Color(235, 232, 210, 255),
            )
            if not surface:
                raise RuntimeError(pico.SDL_GetError())
            try:
                texture = pico.SDL_CreateTextureFromSurface(pico.renderer, surface)
            finally:
                pico.SDL_FreeSurface(surface)
            if not texture:
                raise RuntimeError(pico.SDL_GetError())
            self._hint = pico.Image(texture)
        finally:
            pico.TTF_CloseFont(font.font)

    def draw(self, width, height):
        alpha = self.alpha
        if not self.active:
            # The closing frame is still paused; restore it once before releasing.
            if self._snapshot is not None:
                self._snapshot.draw(width / 2, height / 2, width, height)
                self._snapshot = None
            return
        if self._snapshot is None:
            self._capture_background()
        self._snapshot.draw(width / 2, height / 2, width, height)
        if alpha <= 0:
            return
        self._load_image()
        scale = min(width / self._image.w, height / self._image.h)
        draw_width, draw_height = round(self._image.w * scale), round(self._image.h * scale)
        left, top = (width - draw_width) // 2, (height - draw_height) // 2
        old_blend = pico.SDL_BlendMode()
        pico.SDL_GetRenderDrawBlendMode(pico.renderer, byref(old_blend))
        pico.SDL_SetRenderDrawBlendMode(pico.renderer, pico.SDL_BLENDMODE_BLEND)
        try:
            # Fill only letterboxing, so the world fades exactly once everywhere.
            pico.SDL_SetRenderDrawColor(pico.renderer, 0, 0, 0, round(alpha * 255))
            for x, y, w, h in (
                (0, 0, width, top), (0, top + draw_height, width, height - top - draw_height),
                (0, top, left, draw_height),
                (left + draw_width, top, width - left - draw_width, draw_height),
            ):
                if w > 0 and h > 0:
                    pico.SDL_RenderFillRect(pico.renderer, pico.SDL_Rect(x, y, w, h))
            self._image.opacify(alpha)
            pico.SDL_RenderCopy(pico.renderer, self._image.texture, None,
                                pico.SDL_Rect(left, top, draw_width, draw_height))
            if self.phase in ("ready", "fade_out"):
                self._load_hint()
                self._hint.opacify(alpha)
                self._hint.draw(width / 2, height * HINT_Y_RATIO)
        finally:
            self._image.opacify(1)
            if self._hint is not None:
                self._hint.opacify(1)
            pico.SDL_SetRenderDrawBlendMode(pico.renderer, old_blend)

    def close(self):
        self.reset()
        self._image = None
        self._hint = None
