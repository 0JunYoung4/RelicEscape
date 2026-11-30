"""Brief damage flash using the sprite's original alpha and draw transform."""

from ctypes import byref, c_int

from PIL import Image
from pico2d import pico2d as pico


FLASH_DURATION = .07
FLASH_FADE = .03
FLASH_COLOR = (255, 249, 225)


def trigger_hit_flash(actor):
    actor.hit_flash_remaining = FLASH_DURATION


def advance_hit_flash(actor, dt):
    actor.hit_flash_remaining = max(0.0, actor.hit_flash_remaining - max(0.0, dt))


def flash_strength(actor):
    return min(1.0, max(0.0, actor.hit_flash_remaining) / FLASH_FADE)


def register_flash_source(image, source):
    """Keep a path or an alpha image; create the extra SDL texture only if hit."""
    image._hit_flash_source = source


def draw_flash(image, method, args, strength):
    """Overlay a pale silhouette without changing the shared source texture."""
    if strength <= 0:
        return
    overlay = getattr(image, "_hit_flash_image", None)
    if overlay is None:
        source = image._hit_flash_source
        if isinstance(source, Image.Image):
            alpha = source
        else:
            with Image.open(source) as original:
                alpha = original.convert("RGBA").getchannel("A")
        white = Image.new("RGBA", alpha.size, (*FLASH_COLOR, 255))
        white.putalpha(alpha)
        width, height = white.size
        texture = pico.SDL_CreateTexture(pico.renderer, pico.SDL_PIXELFORMAT_RGBA32,
                                         pico.SDL_TEXTUREACCESS_STATIC, width, height)
        if not texture:
            raise RuntimeError(pico.SDL_GetError())
        overlay = pico.Image(texture)
        if pico.SDL_UpdateTexture(texture, None, white.tobytes(), width * 4) != 0:
            raise RuntimeError(pico.SDL_GetError())
        pico.SDL_SetTextureBlendMode(texture, pico.SDL_BLENDMODE_BLEND)
        scale_mode = c_int()
        if pico.SDL_GetTextureScaleMode(image.texture, byref(scale_mode)) == 0:
            pico.SDL_SetTextureScaleMode(texture, scale_mode.value)
        image._hit_flash_image = overlay
    pico.SDL_SetTextureAlphaMod(overlay.texture, round(240 * min(1.0, strength)))
    try:
        getattr(overlay, method)(*args)
    finally:
        pico.SDL_SetTextureAlphaMod(overlay.texture, 255)
