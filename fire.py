"""The marble-box fire: a heat-field simulation drawn in the game's flat fire art.

The old board fire was a row of flickering triangles. This module keeps the
heat simulation (a bottom-fed temperature grid carried upward by a
divergence-free curl flow, in the spirit of the DOOM fire algorithm) but draws
it in the same two solid, opaque colours as every other fire in the game: an
orange body (config.FIRE_BODY_COLOR) and a hotter yellow core
(config.FIRE_CORE_COLOR), with no gradient, transparency, bloom or other extra
tones. Its animation clock and waves run faster so the solid shapes flicker
briskly rather than reading as realistic fluid.

The simulation runs on a FIXED timestep from Game._update_fire, not during
drawing, so a paused or redrawn frame is pixel-for-pixel stable. The heat grid
is scaled with nearest-neighbour pixels so every shown fire pixel stays one of
the two solid colours.

References:
  * How DOOM fire was done — Fabien Sanglard
    https://fabiensanglard.net/doom_fire_psx/
  * DOOM fire algorithm playground — filipedeschamps
    https://github.com/filipedeschamps/doom-fire-algorithm
"""

import math

import numpy as np
import pygame

import scaled_canvas
from config import FIRE_BODY_COLOR, FIRE_CORE_COLOR, FIRE_MAX_INTENSITY


# The simulation grid is deliberately coarser than the screen: 3 world pixels
# per heat cell gives a 400-column, 64-row simulation at normal zoom, which
# runs comfortably at 60fps in numpy. The zoom has no limit, so a zoomed-out
# view spans more world pixels than the simulation could ever use: past
# MAX_COLS columns the heat cells simply stand for more than CELL world pixels
# each (the flame is drawn across the whole view width either way).
CELL = 3
MAX_COLS = 600
ROWS = 64
FIXED_STEP = 1.0 / 60.0
MAX_STEPS_PER_FRAME = 40
MAX_EMBERS = 90
# Faster waves and flow rotation than the old realistic simulation: the whole
# motion tempo is multiplied by this, so the solid flames flicker briskly.
FIRE_FLICKER_SPEED = 4.0
# Heat thresholds for the two flat fire colours. Below the body threshold a
# cell is transparent, from there up to the core threshold it is the solid
# orange body, and at/above the core threshold it is the solid yellow core.
FIRE_BODY_THRESHOLD = 0.08
FIRE_CORE_THRESHOLD = 0.58


def _build_palette():
    """A 256-entry lookup mapping heat to the game's two flat fire colours."""
    palette = np.zeros((256, 4), dtype=np.uint8)
    body = int(round(FIRE_BODY_THRESHOLD * 255))
    core = int(round(FIRE_CORE_THRESHOLD * 255))
    palette[body:core] = FIRE_BODY_COLOR + (255,)
    palette[core:] = FIRE_CORE_COLOR + (255,)
    return palette


PALETTE_RGBA = _build_palette()


def _source_power(intensity):
    """How much heat the bottom row gets at this fire strength."""
    if intensity <= 0.0:
        return 0.0
    fraction = min(1.0, max(0.0, intensity / max(FIRE_MAX_INTENSITY, 1e-6)))
    return fraction ** 0.55


class FireSimulation:
    """One save's heat field and its rising solid-colour embers."""

    def __init__(self, cols=300, rows=ROWS):
        self.cols = max(16, int(cols))
        self.rows = int(rows)
        self.heat = np.zeros((self.rows, self.cols), dtype=np.float32)
        self._x = np.linspace(0.0, 2.0 * math.pi, self.cols, endpoint=False,
                              dtype=np.float32)
        self._y = np.linspace(0.0, 2.0 * math.pi, self.rows, endpoint=False,
                              dtype=np.float32)
        self._rows_idx = np.arange(self.rows, dtype=np.float32)[:, None]
        self._cols_idx = np.arange(self.cols, dtype=np.float32)[None, :]
        self._build_flow()
        self.time = 0.0
        self.accumulator = 0.0
        self.embers = []
        self._ember_accum = 0.0
        # Its own generator: the fire must never consume the game's RNG.
        self._rng = np.random.default_rng(0xF1A3E)

    def resize(self, cols):
        cols = max(16, int(cols))
        if cols == self.cols:
            return
        old = self.heat
        old_cols = self.cols
        if old_cols > 1 and cols > 1:
            source = np.minimum(
                old_cols - 1,
                (np.arange(cols) * old_cols // cols).astype(np.intp))
            self.heat = np.ascontiguousarray(old[:, source])
        else:
            self.heat = np.zeros((self.rows, cols), dtype=np.float32)
        self.cols = cols
        self._x = np.linspace(0.0, 2.0 * math.pi, self.cols, endpoint=False,
                              dtype=np.float32)
        self._cols_idx = np.arange(self.cols, dtype=np.float32)[None, :]
        self._build_flow()

    def _build_flow(self):
        """Precompute the spatial part of the curl-noise flow field."""
        x = self._x[None, :]
        y = self._y[:, None]
        phases = (
            (1.9 * x + 2.2 * y + 0.3, 0.9),
            (4.7 * x - 3.1 * y + 1.7, -1.3),
            (7.9 * x + 5.3 * y + 2.1, 1.9),
            (13.3 * x - 9.7 * y + 0.7, -2.7),
        )
        self._flow = []
        for phase, frequency in phases:
            s = np.sin(phase).astype(np.float32)
            c = np.cos(phase).astype(np.float32)
            self._flow.append((s, c, frequency))

    def is_active(self):
        if self.embers:
            return True
        return bool(self.heat.size and float(self.heat.max()) > 0.012)

    def prime(self, intensity, steps=14):
        """Seed a visible fire when a draw arrives before the first update."""
        for _ in range(steps):
            self.time += FIXED_STEP
            self._step(intensity)

    def _sample(self, ys, xs):
        """Bilinear sample of the heat field at float grid coordinates."""
        rows, cols = self.heat.shape
        y0 = np.floor(ys).astype(np.int32)
        x0 = np.floor(xs).astype(np.int32)
        fy = (ys - y0).astype(np.float32)
        fx = (xs - x0).astype(np.float32)
        np.clip(y0, 0, rows - 1, out=y0)
        np.clip(x0, 0, cols - 2, out=x0)
        y1 = np.minimum(y0 + 1, rows - 1)
        x1 = x0 + 1
        v00 = self.heat[y0, x0]
        v01 = self.heat[y0, x1]
        v10 = self.heat[y1, x0]
        v11 = self.heat[y1, x1]
        top = v00 * (1.0 - fx) + v01 * fx
        bottom = v10 * (1.0 - fx) + v11 * fx
        return (top * (1.0 - fy) + bottom * fy).astype(np.float32)

    def _step(self, intensity):
        rng = self._rng
        rows, cols = self.heat.shape
        power = _source_power(intensity)
        tempo = self.time * FIRE_FLICKER_SPEED

        if power <= 0.0:
            source = np.zeros(cols, dtype=np.float32)
        else:
            waves = (
                0.16 * np.sin(1.7 * self._x + tempo * 1.45)
                + 0.12 * np.sin(5.3 * self._x - tempo * 2.35 + 1.3)
                + 0.09 * np.sin(13.1 * self._x + tempo * 3.75 + 0.4)
                + 0.07 * np.sin(29.7 * self._x - tempo * 4.9 + 2.0)
            )
            jitter = rng.uniform(-0.16, 0.16, size=cols).astype(np.float32)
            source = np.clip(
                power * np.clip(0.86 + waves + jitter, 0.20, 1.12), 0.0, 1.0
            ).astype(np.float32)

        c1, c2, c3, c4 = (
            c * math.cos(tempo * w) - s * math.sin(tempo * w)
            for s, c, w in self._flow
        )
        du_dy = 2.2 * c1 - 0.6 * 3.1 * c2 + 0.35 * 5.3 * c3 - 0.22 * 9.7 * c4
        dv_dx = -(1.9 * c1 + 0.6 * 4.7 * c2 + 0.35 * 7.9 * c3 + 0.22 * 13.3 * c4)
        swirl = 0.16
        ux = du_dy * swirl
        up = 1.15 + dv_dx * (swirl * 0.9)
        sampled = self._sample(self._rows_idx + up, self._cols_idx - ux)

        decay = (0.0065
                 + 0.013 * rng.random((rows, cols))).astype(np.float32)
        updated = np.clip(sampled - decay, 0.0, 1.0)
        updated[-1, :] = source
        self.heat = updated
        self._step_embers(power)

    def _step_embers(self, power):
        dt = FIXED_STEP
        alive = []
        for ember in self.embers:
            x, y, vx, vy, life, max_life, size, heat = ember
            life -= dt
            if life <= 0.0:
                continue
            vy += 0.10 * dt
            vx += math.sin(self.time * 3.1 + y * 11.0 + x * 9.0) * 0.16 * dt
            x += vx * dt
            y += vy * dt
            heat = max(0.0, heat - dt * 0.33)
            if y < 1.45 and x > -0.04 and x < 1.04:
                alive.append([x, y, vx, vy, life, max_life, size, heat])
        self.embers = alive
        if power <= 0.0:
            return
        self._ember_accum += (3.0 + 29.0 * power) * dt
        count = int(self._ember_accum)
        self._ember_accum -= count
        for _ in range(count):
            if len(self.embers) >= MAX_EMBERS:
                break
            x = float(self._rng.random())
            y = 0.0
            vx = (float(self._rng.random()) - 0.5) * 0.10
            vy = 0.20 + float(self._rng.random()) * 0.33
            max_life = 0.55 + float(self._rng.random()) * 1.15
            size = 1.0 + float(self._rng.random()) * 2.1
            heat = 0.62 + float(self._rng.random()) * 0.36
            self.embers.append(
                [x, y, vx, vy, max_life, max_life, size, heat])


def _fire_columns(game):
    """How many heat columns the simulation runs at this view width."""
    view = game.render_rect()
    return max(16, min(MAX_COLS, int(round(view.width / CELL))))


def _sim_for(game):
    sim = getattr(game, "_fire_sim", None)
    if sim is None:
        sim = FireSimulation(_fire_columns(game))
        game._fire_sim = sim
    return sim


def update(game, dt):
    """Advance the board fire by a frame (called from Game._update_fire)."""
    intensity = float(getattr(game, "fire_intensity", 0.0) or 0.0)
    sim = getattr(game, "_fire_sim", None)
    if sim is None:
        if intensity <= 0.01:
            return
        sim = _sim_for(game)
    sim.resize(_fire_columns(game))
    if intensity <= 0.0 and not sim.is_active():
        sim.accumulator = 0.0
        return
    if dt <= 0.0:
        return
    sim.accumulator += min(float(dt), 0.1)
    steps = 0
    while (sim.accumulator >= FIXED_STEP
           and steps < MAX_STEPS_PER_FRAME):
        sim.time += FIXED_STEP
        sim._step(intensity)
        sim.accumulator -= FIXED_STEP
        steps += 1
    if steps == MAX_STEPS_PER_FRAME:
        sim.accumulator = min(sim.accumulator, FIXED_STEP)


def _draw_embers(game, sim, view, dest_h):
    if not sim.embers:
        return
    width = view.width
    bottom = view.bottom
    for ember in sim.embers:
        x, y, _vx, _vy, life, max_life, size, heat = ember
        px = int(round(view.left + x * width))
        py = int(round(bottom - y * dest_h))
        if not (view.left <= px < view.right and view.top <= py < view.bottom):
            continue
        fade = max(0.0, min(1.0, life / max(max_life, 1e-6)))
        radius = max(1, int(round(size * (0.45 + 0.65 * fade))))
        color = FIRE_CORE_COLOR if heat >= 0.78 else FIRE_BODY_COLOR
        pygame.draw.circle(game.screen, color, (px, py), radius)


def draw(game):
    """Draw the flat-colour simulated fire along the bottom of the board view."""
    intensity = float(getattr(game, "fire_intensity", 0.0) or 0.0)
    sim = getattr(game, "_fire_sim", None)
    if sim is None:
        if intensity <= 0.01:
            return
        sim = _sim_for(game)
        sim.prime(intensity)
    elif intensity <= 0.01 and not sim.is_active():
        return
    view = game.render_rect()
    if view.width <= 0 or view.height <= 0:
        return
    sim.resize(_fire_columns(game))
    dest_h = min(sim.rows * CELL, view.height)
    if dest_h <= 0:
        return
    dest = (view.left, view.bottom - dest_h)

    indices = np.clip(sim.heat * 255.0, 0, 255).astype(np.uint8)
    rgba = np.ascontiguousarray(PALETTE_RGBA[indices])
    flame = pygame.image.frombytes(
        rgba.tobytes(), (sim.cols, sim.rows), "RGBA")
    # Nearest-neighbour scaling keeps every flame pixel a solid palette colour
    # instead of blending a gradient between the body and core. A zoomed board
    # (see scaled_canvas) draws the flame at the window's own pixel size, so the
    # solid fire colours never get resampled into gradients.
    screen = game.screen
    if isinstance(screen, scaled_canvas.ScaledCanvas):
        # The zoom has no limit, so the view's rounded width can stand for far
        # more window pixels than the window has: the flame is never drawn
        # bigger than the window itself.
        window_w, window_h = screen.target.get_size()
        pixels_w = max(1, min(window_w, round(view.width * screen.scale)))
        pixels_h = max(1, min(window_h, round(dest_h * screen.scale)))
        flame = pygame.transform.scale(flame, (pixels_w, pixels_h))
        screen.blit_pixels(flame, dest)
    else:
        flame = pygame.transform.scale(flame, (view.width, dest_h))
        screen.blit(flame, dest)

    _draw_embers(game, sim, view, dest_h)