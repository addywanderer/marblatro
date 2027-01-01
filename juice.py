"""The juice: the small, short-lived effects that make a hit feel like a hit.

User request: "Start on the juice sprint, but make sure ui effects don't get in
the way of the player being able to understand where the marble is going and
what is getting triggered. don't include hit-stop."

Every effect here is built to stay OUT of the way of the two things the player
reads on the board: where the marble is going, and what it just triggered.

* Nothing is drawn over the marble. A burst goes into ``Game.fx_particles`` and
  is drawn with the board — under the ghost of the block in hand, under the
  marble's trail and under the marble itself (see ui._draw_world_contents) — so
  the one moving thing on screen is always the top layer. A spark starts a
  marble's width away from the hit rather than at its middle.
* A burst is small and brief. A spark lives about a third of a second and
  travels about one board cell; a ring is an OUTLINE that is gone in a quarter
  of a second, so the block it rings stays readable through it, and both are
  gone before the marble has bounced away.
* WHAT FIRED is marked, not covered: a scored block wears a short outline flash
  (``Block.trigger_flash``, drawn by ui._draw_block_flash) instead of a wash of
  colour over its face, so the shape, the scorer's colour and the effect icon
  all still read while it flashes.
* The shake a scoring hit adds (``SHAKE_KICKS``) is bounded: at most
  SHAKE_KICK_MAX_PIXELS, half of the fire's own throw (config.SHAKE_MAX_PIXELS)
  and less than a third of a bomb's (config.SHAKE_BURST_PIXELS), so it reads as
  a nudge and never as the screen moving about. It is a source of its own on
  the one shake sink (ui.shake_offset), on top of the fire and the bang.

The numbers that tune all of this live here, beside the effects they tune, the
way crt.py keeps its own: they are look-and-feel, and nothing in this module
changes what the game does or scores.
"""

import math
import random

import pygame

import scaled_canvas

# --- tuning -----------------------------------------------------------------

SPARK_LIFE = 0.32        # seconds a spark lives
SPARK_RADIUS = 2.6       # its radius the instant it is thrown
SPARK_OFFSET = 11.0      # px from the hit it starts at (clear of the marble)
SPARK_DRAG = 5.0         # how quickly its speed bleeds off (1/s)
SPARK_GRAVITY = 180.0    # px/s^2 pulling it down

RING_LIFE = 0.26         # seconds a ring takes to reach its full size
RING_START = 7.0         # radius it starts at
RING_END = 27.0          # radius it reaches as it dies
RING_WIDTH = 2

SHARD_LIFE = 0.45        # seconds a chip of a destroyed block lives
SHARD_RADIUS = 4.0
SHARD_GRAVITY = 380.0    # px/s^2 pulling it down

BLOCK_FLASH_SECONDS = 0.24   # how long a scored block stays lit

SHAKE_KICK_SECONDS = 0.20    # how long a hit's kick takes to die away
SHAKE_KICK_MAX_PIXELS = 3.0  # the hardest a scoring hit may throw the screen

# How many live particles the game will keep at once (see Game._emit_fx). A
# board that fires a dozen things in one frame must not bury the frame: past
# this the oldest bursts are dropped, so a busy run costs no more to draw than
# a quiet one.
MAX_PARTICLES = 200

# What one event throws: how many sparks, how fast they fly (px/s), how many
# rings, how many shards, and the colour a kind uses when its caller has none
# of its own (a scoring kind is handed the floating number's colour).
BURSTS = {
    "chips":   {"sparks": 6, "speed": (60, 130), "rings": 1, "shards": 0,
                "color": (50, 255, 50)},
    "mult":    {"sparks": 8, "speed": (70, 150), "rings": 1, "shards": 0,
                "color": (50, 50, 255)},
    "xmult":   {"sparks": 12, "speed": (90, 190), "rings": 2, "shards": 0,
                "color": (255, 50, 50)},
    "cash":    {"sparks": 6, "speed": (60, 130), "rings": 1, "shards": 0,
                "color": (255, 255, 50)},
    "points":  {"sparks": 5, "speed": (50, 110), "rings": 0, "shards": 0,
                "color": (255, 165, 0)},
    "generic": {"sparks": 5, "speed": (50, 110), "rings": 1, "shards": 0,
                "color": (235, 235, 245)},
    "destroy": {"sparks": 6, "speed": (70, 160), "rings": 1, "shards": 8,
                "color": (210, 210, 220)},
    "finish":  {"sparks": 14, "speed": (80, 180), "rings": 2, "shards": 0,
                "color": (255, 215, 0)},
}

# How hard a kind of event kicks the screen, in pixels (see Game._shake_kick
# and ui.kick_amount). A scoring kind that is not listed does not kick at all:
# a stream of small hits must never turn into a continuous rumble.
SHAKE_KICKS = {
    "mult": 0.8,
    "xmult": 1.8,
    "cash": 0.5,
    "destroy": 1.6,
    "finish": 2.0,
}

# A private stream: the bursts are noise, so they never draw from the global
# `random` — the game's own draws must not shift because a block scored.
_RNG = random.Random()


def _blend(a, b, t):
    """Colour ``a`` mixed ``t`` of the way to ``b``."""
    t = max(0.0, min(1.0, float(t)))
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Spark:
    """A bright fleck thrown out of a hit.

    It starts SPARK_OFFSET px from the hit (clear of the marble that made it)
    and flies outward, slowing (SPARK_DRAG) and pulled down a little
    (SPARK_GRAVITY) while it shrinks. It is drawn as two solid dots — the outer
    colour and a white-hot core — the same flat look the fire and the trail dots
    have, so it costs no surface and no alpha blend: it is a few pixels, and it
    is gone in a third of a second.
    """

    def __init__(self, x, y, angle, speed, color, life=SPARK_LIFE,
                 radius=SPARK_RADIUS):
        ox = math.cos(angle) * SPARK_OFFSET
        oy = math.sin(angle) * SPARK_OFFSET
        self.x = float(x) + ox
        self.y = float(y) + oy
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed
        self.color = tuple(color)
        self.core = _blend(color, (255, 255, 255), 0.65)
        self.radius = float(radius)
        self.life = float(life)
        self.age = 0.0

    def update(self, dt):
        self.age += dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        decay = math.exp(-SPARK_DRAG * dt)
        self.vx *= decay
        self.vy = self.vy * decay + SPARK_GRAVITY * dt

    def dead(self):
        return self.age >= self.life

    def draw(self, screen, camera=(0, 0)):
        t = min(self.age / self.life, 1.0)
        radius = self.radius * (1.0 - 0.55 * t)
        if radius < 0.5:
            return
        ix = round(self.x - camera[0])
        iy = round(self.y - camera[1])
        pygame.draw.circle(screen, self.color, (ix, iy),
                           max(1, round(radius)))
        if radius >= 1.6:
            pygame.draw.circle(screen, self.core, (ix, iy),
                               max(1, round(radius * 0.5)))


class Ring:
    """An expanding outline ring that marks where a hit landed.

    The ring is an OUTLINE and not a disc so that the block it rings — and the
    marble that hit it — stay readable through it. It eases out from RING_START
    to RING_END while its alpha falls, so it grows and fades together.
    """

    def __init__(self, x, y, color, start=RING_START, end=RING_END,
                 life=RING_LIFE):
        self.x = float(x)
        self.y = float(y)
        self.color = tuple(color)
        self.start = float(start)
        self.end = float(end)
        self.life = float(life)
        self.age = 0.0

    def update(self, dt):
        self.age += dt

    def dead(self):
        return self.age >= self.life

    def radius(self):
        """The ring's radius right now: fast out of the hit, slowing to its end."""
        t = min(self.age / self.life, 1.0)
        return self.start + (self.end - self.start) * (1.0 - (1.0 - t) ** 2)

    def draw(self, screen, camera=(0, 0)):
        t = min(self.age / self.life, 1.0)
        radius = round(self.radius())
        if radius < 1:
            return
        size = radius * 2 + 4
        alpha = int(255 * (1.0 - t) ** 1.5)
        centre = (round(self.x - camera[0]), round(self.y - camera[1]))
        if isinstance(screen, scaled_canvas.ScaledCanvas):
            # The ring is drawn at the zoom's resolution (see scaled_canvas),
            # so its outline stays a circle instead of an enlarged staircase.
            surf, layer = screen.layer((size, size))
            pygame.draw.circle(layer, self.color, (size // 2, size // 2),
                               radius, RING_WIDTH)
            surf.set_alpha(alpha)
            screen.blit_layer_centered(surf, (size, size), centre)
            return
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.circle(surf, self.color, (size // 2, size // 2),
                           radius, RING_WIDTH)
        surf.set_alpha(alpha)
        screen.blit(surf, surf.get_rect(center=centre))


class Shard:
    """A chip blown out of a destroyed block: a spinning, falling triangle."""

    def __init__(self, x, y, angle, speed, color, life=SHARD_LIFE,
                 radius=SHARD_RADIUS):
        self.x = float(x) + math.cos(angle) * SPARK_OFFSET
        self.y = float(y) + math.sin(angle) * SPARK_OFFSET
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed - 60.0
        self.color = tuple(color)
        self.radius = float(radius)
        self.rot = _RNG.uniform(0.0, 360.0)
        self.spin = _RNG.uniform(-540.0, 540.0)
        self.life = float(life)
        self.age = 0.0

    def update(self, dt):
        self.age += dt
        self.vy += SHARD_GRAVITY * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.rot += self.spin * dt

    def dead(self):
        return self.age >= self.life

    def draw(self, screen, camera=(0, 0)):
        t = min(self.age / self.life, 1.0)
        radius = self.radius * (1.0 - 0.5 * t)
        if radius < 0.5:
            return
        ix = self.x - camera[0]
        iy = self.y - camera[1]
        points = []
        for corner in range(3):
            angle = math.radians(self.rot + corner * 120.0)
            points.append((ix + math.cos(angle) * radius,
                           iy + math.sin(angle) * radius))
        pygame.draw.polygon(screen, self.color, points)


def burst(kind, x, y, color=None):
    """The particles one event throws, ready to be drawn (see Game._emit_fx).

    ``color`` is the event's own colour when it has one — the floating number's
    colour, so green chips, blue mult, red xMult and yellow cash each throw
    their own — and a kind with no caller colour falls back to its row of
    BURSTS. Returns a list (empty for an unknown kind that carries no spec).
    """
    spec = BURSTS.get(kind)
    if spec is None:
        spec = BURSTS["generic"]
    if color is not None:
        color = tuple(color)
    else:
        color = spec["color"]
    particles = []
    low, high = spec["speed"]
    sparks = int(spec["sparks"])
    for index in range(sparks):
        # an even fan with a little jitter each way, so a burst never reads as
        # a clock face
        angle = (2.0 * math.pi * index / max(1, sparks)
                 + _RNG.uniform(-0.35, 0.35))
        particles.append(Spark(x, y, angle, _RNG.uniform(low, high), color))
    for _ in range(int(spec["rings"])):
        particles.append(Ring(x, y, color))
    shards = int(spec["shards"])
    stone = _blend(color, (210, 210, 220), 0.5)
    for index in range(shards):
        angle = (2.0 * math.pi * index / max(1, shards)
                 + _RNG.uniform(-0.3, 0.3))
        particles.append(Shard(x, y, angle, _RNG.uniform(low, high), stone))
    return particles
