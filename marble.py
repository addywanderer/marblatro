"""The marble: the ball a run sends through the board.

Its physics state (position, velocity, radius, the effects it has picked up) and
its trail; the simulation itself lives in physics.py. The top bar's marble
COLUMN (the queue the next roll comes off) is here too: MarbleColumn.
"""

import math
from collections import deque

import numpy as np
import pygame

from components import (
    MarbleType,
    marble_stats,
)
from config import *
from physics import PhysicsEngine
from rolling import *


class Marble:
    def __init__(self, x, y):
        self.position = np.array([x, y], dtype=float)
        self.velocity = np.array([0.0, 0.0])
        self._size = MARBLE_RADIUS
        self._color = MARBLE_COLOR
        self._color2 = self._color  # second half-color for two-tone marbles
        # The marble type chosen for this save (see MarbleType); it drives the
        # marble's appearance and special behavior (8-ball retriggers scoring,
        # rubber ball bounces off blocks and borders).
        self.marble_type = MarbleType.VANILLA
        # Rubber-ball marbles bounce off blocks and borders with full energy.
        self.bouncy = False
        # The marble's own bounciness when it hits a plain block or border
        # (the fraction of the incoming speed reflected): 0 for a vanilla
        # marble, 0.35 for the ping-pong ball. Bouncy blocks always reflect
        # with full energy regardless of this.
        self.restitution = RESTITUTION
        # Sticky-block state: while sticky_timer > 0 the marble is held in
        # place; when it expires the marble is released with sticky_velocity
        # (its damped impact speed). None once not stuck.
        self.sticky_timer = 0.0
        self.sticky_velocity = None
        # Phase-effect state: phase_timer counts down the seconds of "pass
        # through every block" left after touching a phase block, and
        # phase_block is the block that granted it. That block cannot phase the
        # marble again until the marble is clear of it, so a marble resting on
        # a phase block can't re-arm the phase forever.
        self.phase_timer = 0.0
        self.phase_block = None
        # bbaallll's duplication clock and Midas Ball's touch counter (see
        # MARBLE_STATS and Game._update_marble_duplication /
        # _apply_marble_touch). Defaults keep a hand-built marble harmless.
        self.duplicate_period = 0.0
        self.duplicate_timer = 0.0
        self.gild_period = 0
        self.gild_touches = 0
        # Mimic Ball: the first block it touches lends it every effect it has
        # for the rest of the roll (see Game._mimic_block_effects).
        self.mimic = False
        self.mimic_done = False
        self.mimic_effects = set()
        self.mimic_magnitudes = {}
        self.mimic_sticky_eject = 0.0
        self.mimic_bouncy = None
        self.mimic_acceleration = None
        self.mimic_belt = None
        # Moneyball: dollars paid each time this marble collides with a block.
        self.collision_cash = 0
        # Hex Ball: every N-th hit block has its magnitudes scaled by -1.5.
        self.hex_period = 0
        self.hex_hits = 0
        # How many times a Growing block has doubled this marble's radius this
        # run. Growing stops at GROW_MAX_TRIGGERS (see physics.update).
        self.grow_triggers = 0
        # The key numbers this marble has collected this run: passing through a
        # Key block remembers its pairing number (see Game._gate_key_and_lock),
        # and the Gate whole card pays when THIS marble then passes through the
        # matching opened Lock. Per marble, not per run: a lock another marble's
        # key opened pays this one nothing.
        self.collected_keys = set()
        # The collision normal physics resolved against each block this frame
        # (block -> unit normal), and the velocity the marble arrived with, both
        # keyed by block. The splitter reads them to send its copy off the
        # surface the marble actually hit.
        self.contact_normals = {}
        self.contact_incoming = {}
        # This marble's own SCORE, which it carries as it flies (user request:
        # "Make each individual marble have a chips and mult associated with
        # it"): a block's scorer only ever moves the chips and mult of the
        # marble that collided with it, so two marbles on the board can be worth
        # very different amounts. Both are seeded from the run's base when the
        # marble is released (see Game._release_start_marble) and RESET TO ZERO
        # when it hits an enemy (see Game._damage_enemy).
        self.chips = 0
        self.mult = 0
        # Accumulated roll angle (radians) for the 3D rotating marble drawing;
        # advanced by the physics engine from the marble's angular velocity.
        self.spin_angle = 0.0
        # Last motion direction (unit vector), used to orient the roll axis when
        # the marble stops (the painted feature keeps its last orientation).
        self._move_dir = np.array([1.0, 0.0])
        self.angular_velocity = 0.0
        self.mass = MARBLE_MASS
        self.on_slope = False
        self.grounded = False
        self.finished = False
        # Trial modifiers set per run by reset_run: the dead-zone trial doubles
        # gravity in the rows BELOW the Start block (`dead_zone_row` is that
        # block's bottom edge, see Game._release_start_marble); the
        # bouncy-castle trial makes every solid block reflect the marble like a
        # bouncy block.
        self.dead_zone = False
        self.dead_zone_row = None
        self.bouncy_castle = False
        # The marble-weight trial scales only EFFECT pushes (pistons, bouncy
        # blocks, rotating shapes, accelerators, black holes) by 1/effect_mass.
        # Fall speed uses marble.mass and is never affected by this field.
        self.effect_mass_mult = 1.0
        # True while a black hole is pulling this marble this frame; the
        # astronaut card times it.
        self.under_black_hole = False
        self.distance = 0.0
        # Decaying peak of the marble's speed, sampled before collision
        # resolution each frame. The Quick scorer reads it so an effect that
        # pins the marble to rest still awards chips for how fast it arrived.
        self.recent_speed = 0.0
        # The marble's current airborne streak (seconds since it last touched
        # any block, including Shape.None/pipes/portals). The Airball scorer
        # rewards +8 mult per second of air before a touch. Grows while the
        # marble has no contact this frame; reset while it is in contact.
        self.air_streak = 0.0
        # Trail bookkeeping: distance moved since the last trail dot was
        # spawned, and the marble's total distance at that time.
        self._trail_accum = 0.0
        self._last_trail_distance = 0.0
        self.collisions_last_tick = []
        self.collisions_this_tick = []
        self._pre_move_position = None
        self.start_block = None  # the START block this marble was released from
        # (cell_a, cell_b) grid-cell rects of the portal pair this marble most
        # recently teleported through; None once it leaves both cells. Only that
        # pair is skipped, so other portal pairs work independently.
        self.last_portal_cells = None
        # The portal block this marble came out of last (None before its first
        # teleport): the pair that was really used shares one trigger count (see
        # Game._sync_portal_pair_triggers).
        self.last_portal_partner = None
        # The direction a GRAVITY block last redirected this marble to, or the
        # direction the Vertigo trial started it on — None while its gravity is
        # the plain downward one. It is a STATE, not a per-touch push: the marble
        # keeps the direction after it leaves the block, which is why it lives on
        # the marble rather than being re-derived each frame (see
        # PhysicsEngine.update). The change only lasts gravity_timer seconds
        # (user request: "make the gravity effect and vertigo trial only their
        # changes to gravity for 1 second"): the timer counts down in the physics
        # step and the marble falls straight down again when it runs out.
        self.gravity_dir_override = None
        self.gravity_timer = 0.0
        self.physics = PhysicsEngine()
        # The marble's last second of motion state, one snapshot per frame:
        # oldest first, and a full deque is exactly PROCRASTINATION_REWIND_FRAMES
        # frames — one second — deep (see motion_state / Game._procrastination_rewind).
        # Game._release_start_marble grows it when a Procrastination's magnitude
        # rewinds further than that (see set_history_frames).
        self.history = deque(maxlen=PROCRASTINATION_REWIND_FRAMES + 1)

    @property
    def size(self):
        """The marble's signed size: negative size inverts it (see radius)."""
        return self._size

    @size.setter
    def size(self, value):
        self._size = value

    @property
    def radius(self):
        """The marble's actual (absolute) size, as used by physics and drawing."""
        return abs(self._size)

    @radius.setter
    def radius(self, value):
        self._size = value

    @property
    def magnitude_sign(self):
        """1.0 for a normal marble, -1.0 while its size is negative."""
        return -1.0 if self._size < 0 else 1.0

    def base_colors(self):
        """The marble's raw colors, before any negative-size inversion."""
        return self._color, self._color2

    @property
    def color(self):
        if self._size < 0:
            return tuple(255 - c for c in self._color)
        return self._color

    @color.setter
    def color(self, value):
        self._color = value

    @property
    def color2(self):
        if self._size < 0:
            return tuple(255 - c for c in self._color2)
        return self._color2

    @color2.setter
    def color2(self, value):
        self._color2 = value

    def set_history_frames(self, frames):
        """Keep the last ``frames`` snapshots (plus the current one) of motion.

        Procrastination's magnitude is the seconds it rewinds, so a strengthened
        card needs a longer history than the catalogue's one second: the game
        resizes each marble to the furthest rewind its cards carry when the
        marble is made (see Game._procrastination_history_frames). Whatever the
        deque already holds is kept, dropping the oldest if it shrinks.
        """
        maxlen = max(1, int(frames)) + 1
        if self.history.maxlen == maxlen:
            return
        kept = list(self.history)[-maxlen:]
        self.history = deque(kept, maxlen=maxlen)

    def motion_state(self):
        """The marble's motion state, as one Procrastination snapshot.

        Covers everything the physics engine moves the marble by: position,
        velocity, spin (angle and rate), size and mass, the sticky hold, the
        phase effect, and the flags effects set for the frame. Measurements the
        run accumulates (distance travelled, airborne streak, the decaying
        recent speed) and the run's clock are deliberately NOT here — the
        rewound second is played on top of them rather than replacing them, so
        a replay never un-earns progress.
        """
        sticky_velocity = self.sticky_velocity
        return (self.position.copy(), self.velocity.copy(), self.size,
                self.mass, self.angular_velocity, self.spin_angle,
                self._move_dir.copy(), self.sticky_timer,
                None if sticky_velocity is None else sticky_velocity.copy(),
                self.phase_timer, self.phase_block, self.grounded,
                self.on_slope, self.under_black_hole)

    def restore_motion_state(self, state):
        """Put this marble back into a state captured by motion_state."""
        (position, velocity, size, mass, angular_velocity, spin_angle,
         move_dir, sticky_timer, sticky_velocity, phase_timer, phase_block,
         grounded, on_slope, under_black_hole) = state
        self.position = position.copy()
        self.velocity = velocity.copy()
        self.size = size
        self.mass = mass
        self.angular_velocity = angular_velocity
        self.spin_angle = spin_angle
        self._move_dir = move_dir.copy()
        self.sticky_timer = sticky_timer
        self.sticky_velocity = (None if sticky_velocity is None
                                else sticky_velocity.copy())
        self.phase_timer = phase_timer
        self.phase_block = phase_block
        self.grounded = grounded
        self.on_slope = on_slope
        self.under_black_hole = under_black_hole
        # The mid-frame collision bookkeeping is rebuilt by the next physics
        # step, and the previous frame's contacts are gone with the rewound
        # second (a stale one would read as "still touching" on arrival).
        self._pre_move_position = None
        self.collisions_last_tick = []
        self.collisions_this_tick = []


def _configure_marble_type(marble, marble_type, colors=None):
    """Apply a marble type's look and behaviour to a freshly made marble.

    Called when a marble is released for a roll (see Game._release_start_marble),
    so every marble a run releases is configured identically; the new-save
    screen's previews use it too. The RULES come from components.MARBLE_STATS
    (one row per type: mass, bounciness, size, what slows it, what it does on a
    touch) and the COLOURS from config.MARBLE_PALETTE, so a new marble is a row
    in each table rather than another branch here.

    ``colors`` overrides the palette draw: a marble on SHOW wants the same
    colours on every frame (see display_marble), where a played one picks a
    random pair so a pile of one type wears several coats.
    """
    stats = marble_stats(marble_type)
    marble.marble_type = marble_type
    marble.bouncy = stats["bounce"]
    marble.mass = MARBLE_MASS * stats["mass"]
    marble.restitution = stats["restitution"]
    marble.size *= stats["scale"]
    # The trial's own weight factor is already on the marble (see
    # Game._release_start_marble), so the type's push scales it rather than
    # replacing it.
    marble.effect_mass_mult *= stats["push"]
    # What it does when it touches things (see Game._apply_marble_touch and
    # _damage_enemy). Each is a plain flag on the marble, so the hooks read the
    # marble rather than looking the type up again.
    marble.retrigger_chance = stats["retrigger"]
    marble.retrigger_period = int(stats["period"])
    marble.retrigger_touches = 0
    marble.duplicate_period = float(stats["duplicate_period"])
    marble.duplicate_timer = 0.0
    marble.gild_period = int(stats["gild_period"])
    marble.gild_touches = 0
    marble.mimic = bool(stats["mimic"])
    marble.mimic_done = False
    marble.mimic_effects = set()
    marble.mimic_magnitudes = {}
    marble.mimic_sticky_eject = 0.0
    marble.mimic_bouncy = None
    marble.mimic_acceleration = None
    marble.mimic_belt = None
    marble.collision_cash = int(stats["collision_cash"])
    marble.hex_period = int(stats["hex_period"])
    marble.hex_hits = 0
    marble.splits_once = stats["splits"]
    marble.split_done = False
    marble.keeps_value = stats["keeps"]
    marble.shatters = stats["shatters"]
    marble.shattered = False
    marble.gum = stats["gum"]
    marble.gum_used = False
    marble.ghost = stats["ghost"]
    marble.no_gravity = not stats["gravity"]
    marble.float_timer = stats["float"]
    marble.launch_speed = stats["launch"]
    if stats["phase"]:
        marble.phase_timer = max(marble.phase_timer, stats["phase"])
    if colors is None:
        palette = MARBLE_PALETTE.get(marble_type) or (MARBLE_COLOR,)
        color = random.choice(palette)
        colors = (color, random.choice([c for c in palette if c != color])
                  if len(palette) > 1 else color)
    marble.color, marble.color2 = colors


def marble_display_colors(marble_type):
    """The colours a marble TYPE is DISPLAYED in: the head of its palette.

    A PLAYED marble draws from its type's palette at random (see
    _configure_marble_type), so a pile of one type wears several coats. A
    DISPLAYED one must not: it is redrawn every frame, and a fresh draw each
    frame reads as flicker (user report: "when marbles are displayed, they
    flicker because their color changes each frame"). The head of the palette —
    its first colour, and the first one that differs from it, which is the same
    pair a two-shade art like the steel ball's is designed around — never
    changes.
    """
    palette = MARBLE_PALETTE.get(marble_type) or (MARBLE_COLOR,)
    color = palette[0]
    return color, next((c for c in palette if c != color), color)


# The on-show body of each marble type (see display_marble): one per type, so a
# displayed marble keeps its colours instead of being rebuilt every frame.
_DISPLAY_MARBLES = {}


def display_marble(marble_type):
    """The on-show marble for a TYPE: one body, fixed colours, turning slowly.

    User request: "when marbles are displayed, they flicker because their color
    changes each frame. instead, make them rotate slowly when displayed, with a
    fixed color." A marble on show — a codex cell, a pack's option, a slot of the
    column, the new-save screen's ladder — is not being played: nothing moves
    it. It used to be built again on every frame, and building one draws colours
    from the type's palette at random, so it changed colour every frame. One
    body per type is kept instead (wearing marble_display_colors) and its SPIN
    comes from the clock, so the painted face rolls slowly round exactly as a
    played marble's does (see ui._marble_roll).

    The caller places the body before drawing it (its position and radius): this
    is one shared marble, not a copy.
    """
    display = _DISPLAY_MARBLES.get(marble_type)
    if display is None:
        display = Marble(0, 0)
        _configure_marble_type(display, marble_type,
                               colors=marble_display_colors(marble_type))
        display.phase_timer = 0.0      # nothing on show is phasing anywhere
        display.velocity = np.array([0.0, 0.0])
        _DISPLAY_MARBLES[marble_type] = display
    display.spin_angle = (pygame.time.get_ticks() / 1000.0
                          * 2.0 * math.pi / MARBLE_DISPLAY_TURN_SECONDS)
    return display


class MarbleColumn:
    """The player's marbles as ONE COLUMN, the run's marble at its FRONT.

    User request: "turn the marble area into just a column of marbles, where the
    bottom one is used for the run and the other marbles drop to fill its space.
    the column should be 15 marbles high, which is its capacity." The column is
    drawn VERTICALLY at the bottom-right of the screen (user request: "Move the
    marble area to the bottom-right of the screen, and make it vertical instead of
    horizontal with the marble about to be used at the bottom"), so "the bottom"
    is the BOTTOM SLOT and the marbles behind it stack upwards.

    It replaces the box the marbles used to be piled in, and the drain sunk into
    that box's floor: there is no gravity and no settling. A column is a QUEUE,
    and reading it is nearly all there is to it -- slot 0 is the FRONT (the
    bottom slot), the marble the next roll uses (``Game.hole_marble``), and every
    marble above it slides down a slot when the one in front is spent (see
    Game.sync_marble_column).

    The ORDER is the player's: a marble can be dragged along the column before it
    falls (see Game.begin_marble_drag), which is why the column also answers
    WHERE a cursor is in it (slot_at for a marble, slot_index_at for a
    destination).

    Like the box it replaced, this is a VIEW of the tray, not the record: who
    owns which marble is ``Game.marbles_owned`` plus the loaded
    ``Game.hole_marble``, and the save stores those. The column only knows the
    ORDER those marbles stand in and where each slot is on screen.
    """

    def __init__(self, rect, capacity=None, slot=None):
        self.rect = pygame.Rect(rect)
        self.capacity = (MARBLE_COLUMN_CAPACITY if capacity is None
                         else max(1, int(capacity)))
        self.slot = MARBLE_COLUMN_SLOT if slot is None else max(1, int(slot))
        # The marble standing in each slot, FRONT FIRST (slot 0 is the BOTTOM of
        # the column, the one the next roll uses).
        self.types = []

    def sync(self, marble_types):
        """Show exactly these marbles, front first (the tray is the record)."""
        self.types = list(marble_types)[:self.capacity]

    @property
    def used(self):
        """How many of the column's slots are filled."""
        return len(self.types)

    @property
    def free(self):
        """How many more marbles the column can take (see its CAPACITY)."""
        return max(0, self.capacity - self.used)

    def slot_center(self, index):
        """The centre of slot ``index`` (0 is the FRONT, the BOTTOM slot)."""
        front = self.rect.bottom - MARBLE_COLUMN_PAD - self.slot // 2
        return (self.rect.centerx, front - int(index) * self.slot)

    def slot_rect(self, index):
        """The screen square of one slot, centred on its marble."""
        rect = pygame.Rect(0, 0, self.slot, self.slot)
        rect.center = self.slot_center(index)
        return rect

    def slot_at(self, pos):
        """The FILLED slot under ``pos``, or None (see Game.marble_at).

        Empty slots are not fillable and hold no marble, so they answer None:
        the info box has nothing to say about them.
        """
        index = self._raw_slot_index(pos)
        if index is not None and 0 <= index < self.used:
            return index
        return None

    def slot_index_at(self, pos):
        """The slot under ``pos``, filled or not, CLAMPED to the stack.

        A marble being dragged needs a destination even when the cursor is over
        an empty socket, so this is the raw slot (see slot_at for the strict
        one) clamped to the part of the column that holds marbles: let go past
        the last marble and the marble goes to the BACK of the queue, let go
        before the front one and it goes to the FRONT (user request: "make the
        player able to change the order that the marbles fall").
        """
        index = self._raw_slot_index(pos)
        if index is None or not self.used:
            return None
        return max(0, min(index, self.used - 1))

    def _raw_slot_index(self, pos):
        """The slot under ``pos``, unclamped, or None outside the column."""
        if not self.rect.collidepoint(pos):
            return None
        front = self.rect.bottom - MARBLE_COLUMN_PAD
        return int((front - pos[1]) // self.slot)

    def type_at(self, index):
        """The marble standing in a slot, or None for an empty slot."""
        if index is None:
            return None
        if 0 <= index < len(self.types):
            return self.types[index]
        return None
