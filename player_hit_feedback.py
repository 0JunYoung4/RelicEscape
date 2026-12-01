"""Directional, world-space impact rays and fragments for player damage."""

from ctypes import byref, c_int
from dataclasses import dataclass
from math import cos, pi, sin, tau

from pico2d import pico2d as pico

from game_config import GAMEPLAY


TUNING = GAMEPLAY.player_hit
IVORY = (255, 250, 225)
WARM_LIGHT = (255, 209, 146)
TEAL_LIGHT = (124, 197, 192)
FRAGMENT_SHADOW = (13, 28, 33)
FRAGMENT_EDGE = (68, 120, 122)
RING_SEGMENTS = 24


@dataclass
class PlayerHitFeedback:
    x: float
    y: float
    direction: int
    age: float = 0.0

    def build_geometry(self, camera):
        """Build a deterministic mesh without touching the SDL renderer."""
        vertices, indices = [], []
        if not 0 <= self.age < TUNING.effect_duration:
            return vertices, indices

        progress = self.age / TUNING.effect_duration
        radius = TUNING.burst_radius
        direction = -1 if self.direction < 0 else 1

        def polygon(points, color, alpha):
            alpha = max(0, min(255, round(alpha)))
            if not alpha:
                return
            start = len(vertices)
            for dx, dy in points:
                sx, sy = camera.world_to_screen(self.x + direction * dx, self.y + dy)
                vertices.append(pico.SDL_Vertex((sx, pico.canvas_height - sy), (*color, alpha)))
            for index in range(1, len(points) - 1):
                indices.extend((start, start + index, start + index + 1))

        def ray(x, y, angle, length, width, color, alpha):
            cosine, sine = cos(angle), sin(angle)
            polygon(tuple((x + dx * cosine - dy * sine, y + dx * sine + dy * cosine)
                          for dx, dy in ((-length * .25, 0), (0, width),
                                         (length, 0), (0, -width))), color, alpha)

        # The small bright contact and long, thin rays read even at the normal
        # 0.5 zoom. Their centre stays narrow enough to preserve the hurt pose.
        flash = max(0.0, 1 - progress / .25)
        if flash:
            for index, angle in enumerate((.16, pi / 2 + .20, pi + .16, -pi / 2 + .20)):
                length = radius * (.84 if index % 2 == 0 else .52) * (.8 + .2 * flash)
                ray(0, 0, angle, length, radius * .026, WARM_LIGHT, 200 * flash)
                ray(0, 0, angle, length * .76, radius * .013, IVORY, 255 * flash)
            core = radius * .075 * (.5 + .5 * flash)
            polygon(((-core, 0), (0, core), (core, 0), (0, -core)), IVORY, 255 * flash)

        # An expanding rim leaves the body visible through its centre. The
        # narrow transparent-facing edge avoids a solid circular explosion.
        ring_fade = max(0.0, 1 - progress / .42)
        if ring_fade:
            outer = radius * (.09 + .49 * (1 - ring_fade))
            inner = max(0.0, outer - radius * .019 * ring_fade)
            for segment in range(RING_SEGMENTS):
                first, last = tau * segment / RING_SEGMENTS, tau * (segment + 1) / RING_SEGMENTS
                polygon(((inner * cos(first), inner * sin(first)),
                         (outer * cos(first), outer * sin(first)),
                         (outer * cos(last), outer * sin(last)),
                         (inner * cos(last), inner * sin(last))), TEAL_LIGHT, 165 * ring_fade)

        for index in range(TUNING.spark_count):
            # Alternating reach and a fixed angular jitter keep the silhouette
            # irregular without randomising a frozen frame during hit-stop.
            angle = tau * index / TUNING.spark_count + .19 + .11 * sin(index * 2.7)
            reach = radius * (.70 + .24 * ((index * 7) % 5) / 4)
            distance = radius * .12 + reach * (1 - (1 - progress) ** 2)
            x, y = distance * cos(angle), distance * sin(angle)
            length = radius * (.21 + .09 * (index % 3)) * (1 - progress) ** 1.6
            width = radius * (.009 + .003 * (index % 2)) * (1 - progress)
            ray(x, y, angle, length, width * 2.5, FRAGMENT_SHADOW, 215 * (1 - progress))
            ray(x, y, angle, length * .82, width,
                IVORY if index % 3 else WARM_LIGHT, 245 * (1 - progress) ** 1.4)

        # Heavier teal fragments continue after the flash. A thin exposed edge
        # lets them read against both a pale sprite and the dark cave scenery.
        for index in range(7):
            angle = tau * index / 7 + .38
            speed = radius / TUNING.effect_duration * (.65 + .17 * (index % 3))
            x = cos(angle) * speed * self.age + radius * .04
            y = sin(angle) * speed * self.age - TUNING.particle_gravity * self.age ** 2 / 2
            size = radius * (.036 + .009 * (index % 3)) * (1 - progress * .55)
            turn = angle + self.age * (7 if index % 2 else -6)
            cosine, sine = cos(turn), sin(turn)
            shape = ((-size, -size * .42), (size * .42, -size * .64),
                     (size, size * .26), (-size * .36, size * .75))
            polygon(tuple((x + dx * cosine - dy * sine, y + dx * sine + dy * cosine)
                          for dx, dy in shape), FRAGMENT_SHADOW, 240 * (1 - progress))
            edge = (shape[1], shape[2], (0, size * .12))
            polygon(tuple((x + dx * cosine - dy * sine, y + dx * sine + dy * cosine)
                          for dx, dy in edge), FRAGMENT_EDGE, 210 * (1 - progress))

        return vertices, indices

    def draw(self, camera):
        vertices, indices = self.build_geometry(camera)
        if not indices:
            return
        blend_mode = pico.SDL_BlendMode()
        pico.SDL_GetRenderDrawBlendMode(pico.renderer, byref(blend_mode))
        pico.SDL_SetRenderDrawBlendMode(pico.renderer, pico.SDL_BLENDMODE_BLEND)
        try:
            points = (pico.SDL_Vertex * len(vertices))(*vertices)
            triangles = (c_int * len(indices))(*indices)
            pico.SDL_RenderGeometry(pico.renderer, None, points, len(points), triangles, len(triangles))
        finally:
            pico.SDL_SetRenderDrawBlendMode(pico.renderer, blend_mode)
