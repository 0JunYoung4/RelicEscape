"""Clear the physical display before drawing a logical game frame."""

from pico2d import pico2d as pico


def clear_frame():
    # SDL_RenderClear includes letterboxes; pico.clear_canvas() uses pale gray.
    pico.SDL_SetRenderDrawColor(pico.renderer, 0, 0, 0, 255)
    pico.SDL_RenderClear(pico.renderer)
