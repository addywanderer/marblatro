"""The marble: the ball a run sends through the board.

Its physics state (position, velocity, radius, the effects it has picked up) and
its trail; the simulation itself lives in physics.py. The top bar's marble BOX
(the pile the player drags a marble out of) is here too: MarbleBox.
"""

import math
from collections import deque

import numpy as np
import pygame

import components
from components import (
    CARD_SCORERS,
    COMPONENT_PRICES,
    DEFAULT_DIFFICULTY,
    MAGNITUDE_ATAN_LIMIT,
    MAGNITUDE_MAX_STEPS,
    MAGNITUDE_SCALE,
    MAGNITUDE_STEP_DIVISOR,
    MAGNITUDES,
    MATCH_GROUPS,
    PIPE_GROUP_SHAPES,
    RESOURCE_PACK_FACTOR,
    RESOURCE_THRESHOLD,
    Action,
    Card,
    Component,
    Difficulty,
    Effect,
    MarbleType,
    Pack,
    Rarity,
    Scorer,
    Shape,
    Trial,
    block_price_for,
    card_description,
    card_price_for,
    card_scorer,
    effect_component_price,
    effect_description,
    effect_magnitude_floor,
    magnitude_precision,
    magnitude_step,
    marble_stats,
    match_group_card,
    match_group_card_meta,
    match_group_label,
    match_group_trigger,
    pack_price,
    paired_shape,
    points_text,
    resource_points_for,
    scorer_component_price,
    scorer_description,
    scorer_magnitude_floor,
    shape_description,
)
from config import *
from physics import PhysicsEngine
import rolling
from rolling import *




class Marble:
    def __init__(self, x, y):
        self.position = np.array([x, y], dtype=float)
        self.velocity = np.array([0.0, 0.0])
        self.radius = MARBLE_RADIUS
        self.color = MARBLE_COLOR
        self.color2 = self.color  # second half-color for two-tone marbles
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
        # Trial modifiers set per run by reset_run: the dead-zone trial triples
        # gravity in the marble box's bottom third; the all-finishes trial makes
        # the marble-box borders act as a finish block; the bouncy-castle trial
        # makes every solid block reflect the marble like a bouncy block.
        self.dead_zone = False
        self.finish_on_border = False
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
        self.physics = PhysicsEngine()
        # The marble's last second of motion state, one snapshot per frame:
        # oldest first, and a full deque is exactly PROCRASTINATION_REWIND_FRAMES
        # frames — one second — deep (see motion_state / Game._procrastination_rewind).
        self.history = deque(maxlen=PROCRASTINATION_REWIND_FRAMES + 1)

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
        return (self.position.copy(), self.velocity.copy(), self.radius,
                self.mass, self.angular_velocity, self.spin_angle,
                self._move_dir.copy(), self.sticky_timer,
                None if sticky_velocity is None else sticky_velocity.copy(),
                self.phase_timer, self.phase_block, self.grounded,
                self.on_slope, self.under_black_hole)

    def restore_motion_state(self, state):
        """Put this marble back into a state captured by motion_state."""
        (position, velocity, radius, mass, angular_velocity, spin_angle,
         move_dir, sticky_timer, sticky_velocity, phase_timer, phase_block,
         grounded, on_slope, under_black_hole) = state
        self.position = position.copy()
        self.velocity = velocity.copy()
        self.radius = radius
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
    marble.radius *= stats["scale"]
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
    fixed color." A marble on show — a codex cell, a pack's option, the hole in
    the tray, the new-save screen's ladder — is not being played: nothing moves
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


class MarbleBox:
    """The player's marbles as a BOX they fall about in, not a row of icons.

    User request: "instead of making a list of marbles to put into the hole, put
    the marbles in a box with gravity and collisions so that the marbles fall to
    the bottom of the box. Make the player actually need to select and drag a
    marble into the hole for the roll to start."

    So this is the small simulation that lives in the top bar: every marble the
    save owns is a real `Marble` body inside ``rect``, dropped in at the top and
    left to fall, bounce off the walls and the floor and settle against its
    neighbours. It is a VIEW of the tray, not the inventory — who owns which
    marble is still `Game.marbles_owned` (and saves still store that list); the
    box is re-synced from it whenever the tray changes (see Game.sync_marble_box).

    The HOLE is part of the box (user requests: "make the hole an actual hole
    that is connected to the marble area", "the hole should have the diameter of
    a marble"): ``pit`` is a bore exactly one marble wide sunk into the box's own
    floor at one end, its floor below the pile's, so the marbles' well ends at
    the bore's LIP and the hole is an opening in the floor they cannot roll into
    by themselves — only a marble the player carries there goes in, which is what
    loads it for the next roll (see Game._load_hole_marble). The loaded marble is
    not one of these bodies (it has left the tray), so ``hole_center`` is where
    the drawing puts it — and ``drop_into_hole`` makes it fall there from the
    cursor it was let go at.

    A body held by the mouse (``held``) ignores gravity and is not confined by
    anything: it sits exactly where the player has dragged it, which is how a
    marble is carried out of the pile and into the hole.
    """

    def __init__(self, rect, hole=None, radius=None):
        self.rect = pygame.Rect(rect)
        if hole is None:
            # No hole given: sink one into the box's own bottom-right corner, so
            # a box built anywhere still has somewhere to put a loaded marble.
            hole = pygame.Rect(0, 0, max(2 * MARBLE_RADIUS + 6, self.rect.width // 4),
                               max(2 * MARBLE_RADIUS + 6, self.rect.height // 2))
            hole.bottomright = (self.rect.right - 2, self.rect.bottom)
        self.pit = pygame.Rect(hole)
        self.radius = MARBLE_RADIUS if radius is None else float(radius)
        self.bodies = []
        # The body the player is dragging (its index), or None.
        self.held = None
        # Where the marble in the hole was let go, while it is still falling the
        # last few pixels onto the pit's floor (see drop_into_hole), and how fast
        # it is going. None once it has landed, which is where it is drawn.
        self.hole_marble_pos = None
        self.hole_marble_fall = 0.0

    @property
    def floor(self):
        """The y a marble's CENTRE rests at on the pile's floor.

        That floor is the hole's lip, so a marble sitting on it is level with the
        top of the hole rather than with the bottom of the box.
        """
        return self.pit.top - self.radius

    @property
    def left(self):
        return self.rect.left + self.radius + MARBLE_BOX_PAD

    @property
    def right(self):
        """The well's right edge: the lip of the hole, which the pile stops at.

        It stops at the drain's MOUTH, not at its throat, so no marble of the
        pile ever sits over the flared opening.
        """
        return (self.pit.left - MARBLE_HOLE_FLARE - self.radius
                - MARBLE_BOX_PAD)

    @property
    def ceiling(self):
        return self.rect.top + self.radius + MARBLE_BOX_PAD

    @property
    def hole_center(self):
        """Where the marble loaded into the HOLE sits (in the drain's throat)."""
        return (self.pit.centerx,
                self.pit.bottom - self.radius - MARBLE_BOX_PAD)

    @property
    def hole_mouth_y(self):
        """The y the drain's mouth is at: level with the pile's floor."""
        return self.pit.top

    def hole_half_width(self, y):
        """How wide the hole is at height ``y``, as a half-width in pixels.

        This is the DRAIN's profile: the mouth flares out to ``MARBLE_HOLE_FLARE``
        past the throat on each side, the sides curve in (concave, so the rim
        reads as a drain and not a slot) to the throat — exactly one marble
        across — and below the marble's widest point they follow a SEMICIRCLE of
        the marble's own radius, so the bowl holds it perfectly (user request:
        "make the bottom of the hole the shape of a semicircle that holds the
        marble perfectly"). Both the drawing (ui.draw_marble_tray) and the last of
        a dropped marble's fall (see _settle_hole_marble) are this one profile, so
        a marble let go over the mouth really does fall down the sides into the
        throat.
        """
        equator = float(self.hole_center[1])
        mouth = self.radius + MARBLE_HOLE_FLARE
        bowl = self.radius
        y = float(y)
        if y >= equator:
            # Under the marble's widest point: the semicircle it sits in — the
            # ball itself, to the pixel, so it rests in the bowl with no gap.
            drop = min(bowl, y - equator)
            return math.sqrt(max(0.0, bowl * bowl - drop * drop))
        # Above it: the mouth, curving in from the rim to the ball's shoulder.
        span = max(1.0, equator - float(self.pit.top))
        t = min(1.0, (equator - y) / span)
        return bowl + (mouth - bowl) * (t * t)

    def hole_profile(self, step=1):
        """The drain's outline as (left points, right points), top to bottom.

        One list per side, so the drawing can fill the hole and stroke its two
        curved walls without a line across the mouth, which is open.
        """
        left, right = [], []
        for y in range(int(self.pit.top), int(self.pit.bottom) + 1, max(1, step)):
            half = self.hole_half_width(y)
            left.append((int(round(self.pit.centerx - half)), y))
            right.append((int(round(self.pit.centerx + half)), y))
        return left, right

    def add(self, marble_type):
        """Drop a new marble in at the top of the box, with a little scatter."""
        marble = Marble(
            int(random.uniform(self.left, self.right)),
            int(self.ceiling + random.uniform(0, self.radius)))
        _configure_marble_type(marble, marble_type)
        marble.radius = self.radius
        marble.velocity = np.array([random.uniform(-30.0, 30.0),
                                    random.uniform(0.0, 40.0)])
        self.bodies.append(marble)
        return marble

    def sync(self, marble_types):
        """Make the bodies match the tray: one body per marble, in its order.

        The bodies are kept by INDEX, so a marble that leaves the tray (dragged
        into the hole) takes its body with it and the marble that comes back gets
        a fresh one at the top — which is exactly what the player's click did.
        A colour already shown on a body follows its slot, so a small change in
        the tray (a pack handing over copies) does not shuffle the whole pile.
        """
        types = list(marble_types)
        while len(self.bodies) > len(types):
            self.bodies.pop()
        if self.held is not None and self.held >= len(self.bodies):
            self.held = None
        while len(self.bodies) < len(types):
            self.add(types[len(self.bodies)])
        for marble, marble_type in zip(self.bodies, types):
            if marble.marble_type != marble_type:
                marble.marble_type = marble_type

    def body_at(self, pos):
        """The index of the body under ``pos`` (the topmost one, or None)."""
        best = None
        for index, marble in enumerate(self.bodies):
            dx = pos[0] - marble.position[0]
            dy = pos[1] - marble.position[1]
            if dx * dx + dy * dy <= (self.radius + 2) ** 2:
                # The last one drawn is the one on top, so a later body wins.
                best = index
        return best

    def take(self, index):
        """Remove a body (the marble it stands for has left the tray)."""
        if 0 <= index < len(self.bodies):
            if self.held == index:
                self.held = None
            elif self.held is not None and self.held > index:
                self.held -= 1
            return self.bodies.pop(index)
        return None

    def hold(self, index):
        """Grab a body: it stops falling and follows the mouse (see move_held)."""
        if 0 <= index < len(self.bodies):
            self.held = index
            self.bodies[index].velocity = np.array([0.0, 0.0])
            return True
        return False

    def move_held(self, pos):
        """Put the held body exactly under the cursor (it is being carried).

        Nothing confines a held body — not the walls, not the hole's lip — so it
        follows the cursor all the way into the hole and out over the board
        (user request: "the marble should move continuously into the hole, with
        the marble always being at the player's cursor"). It is in the player's
        hand, not in the box, until it is let go.
        """
        if self.held is None:
            return
        marble = self.bodies[self.held]
        marble.position = np.array([float(pos[0]), float(pos[1])])
        marble.velocity = np.array([0.0, 0.0])

    def release(self):
        """Let go of the held body: it falls back into the box from here."""
        if self.held is None:
            return None
        marble = self.bodies[self.held]
        self.held = None
        # It is dropped, not thrown: a nudge towards the box's middle is enough
        # to keep a marble hanging over an edge from sinking into the wall.
        centre = self.rect.centerx
        marble.velocity = np.array([(centre - marble.position[0]) * 0.6, 0.0])
        self._confine(marble)
        return marble

    def drop_into_hole(self, pos):
        """A marble was let go over the hole: start it falling into the drain.

        It starts exactly where the player released it — which may be well ABOVE
        the mouth, in the well's air space — and falls from there (see
        _settle_hole_marble). Without this the marble blinked from the cursor to
        the bottom of the hole (user reports: "the marble should move continuously
        into the hole", "when the player drags a marble to the area vertically
        above the hole, and then releases the marble, the marble should drop into
        the hole instead of being teleported back to the left").

        The mouth is wider than the marble, so the column it was let go in is
        kept (it falls down the side it was dropped on); it is only kept inside
        that column, since a marble cannot start the fall half inside the rim.
        """
        axis = float(self.hole_center[0])
        floor = float(self.hole_center[1])
        y = max(float(self.rect.top), min(floor, float(pos[1])))
        room = max(0.0, self.hole_half_width(y) - self.radius)
        x = min(max(float(pos[0]), axis - room), axis + room)
        self.hole_marble_pos = (x, y)
        self.hole_marble_fall = 0.0

    def clear_hole(self):
        """The hole is empty: there is no marble in it to draw or settle."""
        self.hole_marble_pos = None
        self.hole_marble_fall = 0.0

    @property
    def hole_draw_center(self):
        """Where the hole's marble is drawn right now (falling, or at rest)."""
        return self.hole_marble_pos or self.hole_center

    def update(self, dt):
        """One frame of gravity, walls, floor and marble-against-marble.

        Deliberately small and stiff: the box is a place for marbles to sit, so
        each frame is split into a few short steps, every marble is clamped
        inside the box, and overlapping pairs are pushed apart. Nothing here
        feeds the run's simulation — these bodies are the display of what the
        player owns.
        """
        dt = max(0.0, min(float(dt), 1 / 30))
        if dt <= 0:
            return
        # A couple of short steps per frame: enough for a dropped marble to
        # nudge the pile rather than pass through it.
        steps = max(1, min(3, int(round(dt / (1 / 180)))))
        step = dt / steps
        for _ in range(steps):
            for marble in self.bodies:
                if self.held is not None and marble is self.bodies[self.held]:
                    continue
                marble.velocity[1] += MARBLE_BOX_GRAVITY * step
                # Air drag keeps a jostled pile from buzzing for ever.
                marble.velocity *= (1.0 - MARBLE_BOX_DRAG * step)
                marble.position = marble.position + marble.velocity * step
                self._confine(marble)
                self._spin(marble, step)
            self._settle_hole_marble(step)
            self._separate()

    def _settle_hole_marble(self, step):
        """Let a marble just dropped into the hole finish falling into the drain.

        It falls under the same gravity as the box. Straight above the mouth it
        just drops; once it is in the drain the curved sides take it, so it rolls
        in towards the throat as they narrow — kept inside the profile at every
        height, so it lands in the bowl instead of hanging in mid-air or sinking
        through a wall.
        """
        if self.hole_marble_pos is None:
            return
        x, y = self.hole_marble_pos
        axis = float(self.hole_center[0])
        floor = float(self.hole_center[1])
        self.hole_marble_fall += MARBLE_BOX_GRAVITY * step
        y = min(floor, y + self.hole_marble_fall * step)
        if y >= float(self.pit.top):
            # In the mouth now: the sides curve in, so it rolls towards the throat.
            x += (axis - x) * min(1.0, 16.0 * step)
        room = max(0.0, self.hole_half_width(y) - self.radius)
        x = min(max(x, axis - room), axis + room)
        if y >= floor - 0.5:
            # It has landed: from here it is drawn in the throat.
            self.clear_hole()
            return
        self.hole_marble_pos = (x, y)

    def _spin(self, marble, step):
        """Roll the ball's painted face along its motion (it is drawn from this)."""
        speed = float(np.linalg.norm(marble.velocity))
        if step and speed > 1e-6:
            marble.spin_angle = (marble.spin_angle
                                 + speed / max(self.radius, 1.0) * step)

    def _confine(self, marble):
        """Keep a body inside the marbles' WELL, bouncing it off the walls.

        The well stops at the hole's lip, so the pile can never spill into the
        pit: a tray marble only gets in there by being carried there, which is a
        drop (see Game.end_marble_drag) rather than something gravity does.
        """
        x, y = float(marble.position[0]), float(marble.position[1])
        r = self.radius
        if x < self.left:
            x = self.left
            marble.velocity[0] = abs(marble.velocity[0]) * MARBLE_BOX_BOUNCE
        elif x > self.right:
            x = self.right
            marble.velocity[0] = -abs(marble.velocity[0]) * MARBLE_BOX_BOUNCE
        if y > self.floor:
            y = self.floor
            if marble.velocity[1] > 0:
                marble.velocity[1] = -marble.velocity[1] * MARBLE_BOX_BOUNCE
            # Friction: a marble lying on the floor slows down and stops.
            marble.velocity[0] *= (1.0 - MARBLE_BOX_FRICTION)
            if abs(marble.velocity[1]) < MARBLE_BOX_REST_SPEED:
                marble.velocity[1] = 0.0
        elif y < self.ceiling:
            # The box is closed at the top too: a marble may not be lost above
            # the bar, where it could not be clicked.
            y = self.ceiling
            marble.velocity[1] = abs(marble.velocity[1]) * MARBLE_BOX_BOUNCE
        marble.position = np.array([x, y])
        # `r` is only read above for clarity of the bounds; keep the radius exact
        # so a dragged body never changes size.
        marble.radius = r

    def _separate(self):
        """Push overlapping marbles apart, hardest first, so they settle in a pile."""
        count = len(self.bodies)
        for _ in range(3):
            moved = False
            for i in range(count):
                first = self.bodies[i]
                for j in range(i + 1, count):
                    second = self.bodies[j]
                    dx = float(second.position[0] - first.position[0])
                    dy = float(second.position[1] - first.position[1])
                    gap = (2 * self.radius) ** 2
                    distance = dx * dx + dy * dy
                    if distance >= gap or distance <= 1e-9:
                        continue
                    overlap = (2 * self.radius) - math.sqrt(distance)
                    nx, ny = dx / math.sqrt(distance), dy / math.sqrt(distance)
                    first_held = self.held is not None and first is self.bodies[self.held]
                    second_held = self.held is not None and second is self.bodies[self.held]
                    if first_held and second_held:
                        continue
                    first_share = 0.0 if first_held else (0.5 if not second_held else 1.0)
                    second_share = 1.0 - first_share
                    first.position = first.position - np.array(
                        [nx * overlap * first_share, ny * overlap * first_share])
                    second.position = second.position + np.array(
                        [nx * overlap * second_share, ny * overlap * second_share])
                    # Swap a little of their speed along the contact so a
                    # dropped marble nudges the pile instead of passing through.
                    first.velocity = first.velocity - np.array(
                        [nx, ny]) * 0.5 * MARBLE_BOX_BOUNCE
                    second.velocity = second.velocity + np.array(
                        [nx, ny]) * 0.5 * MARBLE_BOX_BOUNCE
                    moved = True
            if not moved:
                break
        for marble in self.bodies:
            # A HELD marble is in the player's hand: it sits exactly under the
            # cursor, so nothing here may move it back into the well.
            if self.held is not None and marble is self.bodies[self.held]:
                continue
            self._confine(marble)
