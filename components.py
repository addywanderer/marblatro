"""Component definitions and metadata for Marblatro.

This module is the single source of truth for what a component is and how it
is described and priced:

- The ``Shape``, ``Effect``, and ``Scorer`` enums. Each component is
  identified by an integer ID — the class constant itself (e.g.
  ``Shape.PIPE == 6``, ``Effect.ROTATE == 7``, ``Scorer.CHIPS_ADD == 1``).
- Each component's display name (``*.NAMES``).
- Each scorer's color (``Scorer.COLORS``).
- Every effect, scorer and card magnitude, in one place: the ``MAGNITUDES``
  section (which binds ``Effect.MAGNITUDE`` and ``Scorer.DEFAULT_AMOUNT``).
- The one-line descriptions (``shape_description`` / ``effect_description`` /
  ``scorer_description``).
- The ``Component`` purchase piece (kind, value/id, amount, price, name).
- The fixed price table (``COMPONENT_PRICES``) and block pricing
  (``block_price_for``).

Game logic (``Block``, ``Marble``, the shop, the toolbox, etc.) lives in
``main.py`` and imports these names from here.
"""

import math
import re
from typing import ClassVar

# --- Colors used by the component metadata (scorer colors) ---
# Defined here so this module is self-contained (main.py has its own copies
# of the same RGB values for the rest of the game's drawing). GRAY is the
# neutral fallback (the None scorer); ORANGE is Quick's classic hue. Every
# scorer in Scorer.COLORS is chosen to be DIFFERENTIABLE from every other
# scorer: no two share a hue family at a similar brightness, so even a glance
# tells +Chips from xMult or Rubble from Drill. Muted/pastel tones (paper
# tan, brown, steel blue, pale cyan, periwinkle, white ghost, etc.) are used
# on purpose for the non-score scorers, while the vivid pure hues stay on the
# icons (+Chips green, +Mult blue, xMult violet, Cash yellow, Satanic red).
# WHITE is the single face color every condition tile uses.
GRAY = (128, 128, 128)
ORANGE = (255, 165, 0)
WHITE = (255, 255, 255)
# The Cozy card pays while the board has this many unlocked units or fewer.
COZY_BOARD_UNIT_LIMIT = 30


def shade(color, factor):
    """Blend a colour toward white (``factor`` > 0) or black (``factor`` < 0).

    ``factor`` is the fraction of the way to the target, so 0.3 is 30% lighter
    and -0.3 is 30% darker. Used to build a tile's palette (and the panels that
    echo it) out of one base colour.
    """
    target = 255 if factor >= 0 else 0
    amount = abs(factor)
    return tuple(round(c + (target - c) * amount) for c in color)


def color_gap(one, other):
    """How easy two colours are to tell apart: the biggest channel difference.

    The codebase's one measure of "are these different enough" — two colours
    are considered tellable apart when some channel differs by 50 or more (see
    the scorer and rarity colour tables).
    """
    return max(abs(a - b) for a, b in zip(one, other))


class Shape:
    """The block's hitbox geometry.

    Each class constant is a shape's ID number (e.g. ``Shape.PIPE == 6``).
    """
    RECT = 0
    SLOPE = 1
    LINE = 2
    NONE = 3  # No hitbox: an invisible field / decorative shape
    CIRCLE = 4
    CURVED_SLOPE = 5
    PIPE = 6
    DRAIN = 7
    PIPE_BEND = 8
    CONVEX_SLOPE = 9
    FLAT_LINE = 10  # a thin flat line along the bottom of the cell
    CURVED_SLOPE_LINE = 11  # the curved slope's arc with its straight legs removed
    HALF_PIPE = 12  # a bottom-semicircle line, open where its diameter would sit
    SPIKE = 13  # an upward triangle (base on the bottom edge, apex top-center)
    PLATFORM = 14  # a thick solid shelf filling the bottom half of the cell
    CORNER = 15  # an L bracket: a left column plus a bottom row
    PEG = 16  # a small solid circle (radius PEG_RADIUS / 5 px) at the cell center
    SAWTOOTH = 17  # a row of small upward teeth along the bottom edge
    # COMMENTED OUT (user request: "comment out the cradle shape"): the cradle.
    # Its id stays out of NAMES/ORDER/COMPONENT_PRICES below, so the shape is
    # never sold, never rolled into a block and never drawn; the collision code
    # and the block art that built it are commented out in physics.py, main.py
    # and ui.py. Id 18 is left free rather than reused, because every shape id
    # is written by hand (adding one never renumbers the others).
    # CRADLE = 18  # a V-shaped valley (two side wedges) that catches the marble
    BUMP = 19  # a solid half-disc dome along the bottom edge (a speed bump)
    KEY = 20  # a pass-through key pickup: touching it opens its matching lock
    LOCK = 21  # a solid locked door: blocks the marble until its key is touched

    NAMES: ClassVar[dict[int, str]] = {RECT: "Rect", SLOPE: "Slope", LINE: "Line", \
                                       NONE: "None", CIRCLE: "Circle", CURVED_SLOPE: "Curved Slope", \
                                       PIPE: "Pipe", DRAIN: "Drain", PIPE_BEND: "Pipe Bend", \
                                       CONVEX_SLOPE: "Convex Slope", FLAT_LINE: "Flat Line", \
                                       CURVED_SLOPE_LINE: "Curved Slope Line", HALF_PIPE: "Half Pipe", \
                                       SPIKE: "Spike", PLATFORM: "Platform", CORNER: "Corner", \
                                       PEG: "Peg", SAWTOOTH: "Sawtooth", \
                                       BUMP: "Bump", KEY: "Key", LOCK: "Lock"}
    ORDER: ClassVar[list[int]] = [RECT, SLOPE, LINE, NONE, CIRCLE, CURVED_SLOPE, PIPE, DRAIN, PIPE_BEND,
                                  CONVEX_SLOPE, FLAT_LINE, CURVED_SLOPE_LINE, HALF_PIPE,
                                  SPIKE, PLATFORM, CORNER, PEG, SAWTOOTH, BUMP,
                                  KEY, LOCK]

    @classmethod
    def name(cls, shape):
        return cls.NAMES.get(shape, "Unknown")

    @classmethod
    def cycle(cls, shape):
        idx = cls.ORDER.index(shape) if shape in cls.ORDER else 0
        return cls.ORDER[(idx + 1) % len(cls.ORDER)]


def paired_shape(shape):
    """The other half of a Key/Lock pair (Key <-> Lock), or None.

    A Key and a Lock always come as a matched pair: they share a pairing
    number, the Lock blocks the marble until a marble touches its Key, and
    every other shape has no pairing half (portals pair by an effect instead).
    """
    if shape == Shape.KEY:
        return Shape.LOCK
    if shape == Shape.LOCK:
        return Shape.KEY
    return None


# How long a CHANGE to a marble's gravity lasts, in seconds: touching a GRAVITY
# block points the marble's gravity the way the block's arrow faces for this
# long, and the Vertigo trial starts a marble on the direction its run rolled
# for the same window (user request: "make the gravity effect and vertigo trial
# only their changes to gravity for 1 second"). After it the marble falls
# straight down again (see PhysicsEngine.update and Marble.gravity_timer). It
# lives here, not in config, because the effect's own line states it — config
# re-exports it with the rest of the numbers that are typed once.
GRAVITY_CHANGE_SECONDS = 1.0

# How many times a portal pair may be travelled through in one ROLL (a marble
# teleporting through either half counts once); once the pair is used up it
# stops teleporting until the next roll hands the budget back (see
# Game._refill_portal_uses and PhysicsEngine's portal code). It lives here, not
# in config, because the effect's own line states it (user request: "make the
# "portal" effect have a max of 10 uses instead of 100"); config re-exports it
# with the rest of the numbers that are typed once.
PORTAL_MAX_ACTIVATIONS = 10


class Effect:
    """The physical effect a block has on the marble.

    Each class constant is an effect's ID number (e.g. ``Effect.ROTATE == 7``).
    """
    NONE = 0
    BOUNCY = 1
    ACCELERATOR = 2
    PISTON = 3
    GRAVITY = 4
    BLACK_HOLE = 5
    PORTAL = 6
    ROTATE = 7
    SLIPPERY = 8
    FRAGILE = 9
    GROWING = 10
    SHRINKING = 11
    STICKY = 12
    REPULSOR = 13  # the black hole's opposite: pushes marbles away, harder up close
    CONVEYOR = 14  # a belt that pushes marbles along its surface
    ZIPPER = 15  # a one-way gate: pass through in the arrow's direction, solid against it
    PHASE = 16  # touching it makes the marble pass through everything for 0.3 seconds
    SPLITTER = 17  # splits the marble in two; the copy leaves the opposite way
    GONDOLA = 18  # slides up/down or left/right along its arrow, turning back at walls
    WASTEFUL = 19  # usable in the build phase: throw this block and one other item away, draw one
    # Mime copies the two families it sits between (user request: "add an item,
    # 'Mime': on collision, draw a block. on use, draw a tool (0 targets, 1
    # energy)"): the marble hitting it draws a BLOCK, and using it with S draws a
    # TOOL for one energy (see Game._mime_draw_block / _use_mime).
    MIME = 20
    # Yeetus chases the marble that touched it (user request: "add an effect,
    # "yeetus": when touched, moves towards the marble that touched it at 200
    # px/s for 0.5 seconds, where 200 and 0.5 are its magnitudes"): the speed is
    # the effect's ordinary magnitude, the seconds a SECOND one (see
    # Effect.MAGNITUDES and Game._update_yeetus).
    YEETUS = 21

    NAMES: ClassVar[dict[int, str]] = {NONE: "None", BOUNCY: "Bouncy", ACCELERATOR: "Accelerator", \
                                       PISTON: "Piston", GRAVITY: "Gravity", BLACK_HOLE: "Black Hole", \
                                       PORTAL: "Portal", ROTATE: "Rotate", SLIPPERY: "Slippery", \
                                       FRAGILE: "Fragile", GROWING: "Growing", SHRINKING: "Shrinking", \
                                       STICKY: "Sticky", REPULSOR: "Repulsor", CONVEYOR: "Conveyor", \
                                       ZIPPER: "Zipper", PHASE: "Phase", SPLITTER: "Splitter", \
                                       GONDOLA: "Gondola", WASTEFUL: "Wasteful", MIME: "Mime", \
                                       YEETUS: "Yeetus"}
    ORDER: ClassVar[list[int]] = [NONE, BOUNCY, ACCELERATOR, PISTON, GRAVITY, BLACK_HOLE, PORTAL, ROTATE,
                                  SLIPPERY, FRAGILE, GROWING, SHRINKING, STICKY, REPULSOR, CONVEYOR,
                                  ZIPPER, PHASE, SPLITTER, GONDOLA, WASTEFUL, MIME, YEETUS]
    # The real, non-NONE effects a block can actually have.
    REAL_ORDER: ClassVar[list[int]] = [BOUNCY, ACCELERATOR, PISTON, GRAVITY, BLACK_HOLE, PORTAL, ROTATE,
                                       SLIPPERY, FRAGILE, GROWING, SHRINKING, STICKY, REPULSOR,
                                       CONVEYOR, ZIPPER, PHASE, SPLITTER, GONDOLA,
                                       WASTEFUL, MIME, YEETUS]
    # The effects whose strength is a NUMBER: each block rolls its own value
    # around the average in MAGNITUDES.EFFECTS (see the MAGNITUDES section
    # below; that table is bound back onto this class as MAGNITUDE, so every
    # Effect.MAGNITUDE read keeps working). Magnitudes roll with the same
    # 1/(x^2+1) distribution scorers use, one step at a time, where a step is
    # 10% of the average — so a piston is usually 1500 px/s of launch, often
    # 1350 or 1650, and once in a while a wild 900 or 2100.
    #
    # On/off effects have no magnitude: Fragile, Slippery, Zipper and
    # Splitter either do their thing or don't. Gravity's magnitude is how many
    # seconds it redirects gravity, Growing's and Shrinking's are the factor
    # the marble's size is multiplied by, and Portal's is the rows apart its
    # pair still reaches.
    # The unit each magnitude is spoken in (used by the descriptions).
    MAGNITUDE_UNIT: ClassVar[dict[int, str]] = {
        PISTON: "px/s", ACCELERATOR: "px/s^2", BLACK_HOLE: "px/s^2",
        REPULSOR: "px/s^2", CONVEYOR: "px/s", ROTATE: "deg/s",
        BOUNCY: "%", STICKY: "s", PHASE: "s", GONDOLA: "px/s",
        PORTAL: "rows", YEETUS: "px/s", GRAVITY: "s",
        GROWING: "factor", SHRINKING: "factor",
    }
    # Growing's factor must stay positive. Shrinking's may be negative: a
    # negative factor makes the marble's size negative (see physics.update).
    POSITIVE_MAGNITUDES: ClassVar[frozenset] = frozenset({GROWING})
    SIGNED_MAGNITUDES: ClassVar[frozenset] = frozenset({SHRINKING})

    @classmethod
    def magnitude(cls, effect):
        """The AVERAGE magnitude of a scalable effect (0 for the others)."""
        return cls.MAGNITUDE.get(effect, 0)

    @classmethod
    def name(cls, effect):
        return cls.NAMES.get(effect, "Unknown")

    @classmethod
    def cycle(cls, effect):
        idx = cls.ORDER.index(effect) if effect in cls.ORDER else 0
        return cls.ORDER[(idx + 1) % len(cls.ORDER)]


class Scorer:
    """The block's effect on the player's score (plus start/finish run roles).

    Each class constant is a scorer's ID number (e.g. ``Scorer.CHIPS_ADD == 1``).
    """
    NONE = 0
    CHIPS_ADD = 1
    MULT_ADD = 2
    MULT_MUL = 3
    START = 4
    FINISH = 5
    QUICK = 6
    CASH = 7
    SHARP = 8
    PARTS = 9  # 1 component per trigger (granted when the run is continued)
    SHREDS = 10
    RUBBLE = 11
    # (12 was IDEAS: it banked idea points, and a whole one converted into a
    # random ACTION. It is out of the game (user request: "remove the "ideas"
    # scorer and make sure all items that give "actions" instead give tools"),
    # so the number is never handed to a scorer again.)
    RANDOM = 13  # random payoff: +35 chips, +5 mult, or +0.3 xMult
    EFFECTIVE = 14  # +0.4 xMult for each effect its block has
    FRESH = 15  # 1 Reroll card on the board when touched
    PICKY = 16  # 1 unit: banks half a structure point a trigger; 1 point = a structure every run
    VOYAGER = 17  # +0.01 mult per px the marble traveled before the touch (rolled)
    SATANIC = 18  # x6.66 mult; a block dies once a marble leaves, a card after a run
    SUMMIT = 19  # +0.75 mult per row it sits above the lowest Start block
    AIRBALL = 20  # +8 mult per second the marble was airborne before the touch
    SEED = 21  # +3 mult (scorer_amount) per Seed block on the board when touched
    DRILL = 22  # when touched, gives two Board Units after the run
    LUCKY = 23  # per trigger, independent rolls: 0.33 chance +20 mult, 0.11 chance +$40
    ROOMY = 24  # +2 chips (scorer_amount) per unlocked board unit when touched
    RALLY = 25  # +1 mult per fresh block touch this run before it (re-touches count)
    ECHO = 26  # re-fires the scorer of the block touched right before it, at scorer_amount times its magnitude
    POWERLINE = 27  # +25 chips (scorer_amount) per block in its row (incl itself)
    FRONTIER = 28  # +3 mult per locked unit / board border orthogonally adjacent
    GILDED = 29  # +0.2 (scorer_amount) of current chips as mult
    BOMB = 30  # touched: immediately unlocks units within its blast radius, then destroyed
    CLUSTER = 31  # +3 mult per block orthogonally adjacent to it (no diagonals)
    COLOSSUS = 32  # +0.04 xMult per px of marble radius above the base size
    UNDERTAKER = 33  # +30 mult per block destroyed this run
    DEBT = 34  # +60 chips, but the run pays no interest afterwards
    PACKED = 35  # when touched, +1 energy for the NEXT roll (banked, paid at roll end)
    # Numbered past the enemy scorers below because an id is permanent (a save
    # stores it) and 40 was the next free one when the whistle was added.
    WHISTLE = 40  # when touched, +1 trigger to each orthogonally adjacent block
    # --- The ENEMY scorers (see ENEMY_SCORERS below) ---------------------
    # An enemy IS a scorer: a block whose scorer is one of these is a thing the
    # level asks the player to DESTROY (user request: "make enemies a scorer"),
    # it never scores for the player, and nothing that destroys the player's own
    # items may touch it. What KIND of enemy it is comes from the parts it is
    # built with (see EnemyType): a plain foe is a sitting target, a foe wearing
    # a gondola slides along its lane, and the three scorers below carry the
    # behaviours a player must not be able to strip off by taking the block
    # apart.
    ENEMY = 36  # the plain foe: it just has to be destroyed
    COWARD = 37  # keeps its distance: it backs away from the nearest marble
    ARMOURED = 38  # only ARMOURED_HITS hits land on it, whatever they deal
    MUNCHER = 39  # eats the marble that touches it

    # Each scorer's AVERAGE magnitude lives in MAGNITUDES.SCORERS (see the
    # MAGNITUDES section below), which is bound back onto this class as
    # DEFAULT_AMOUNT, so every Scorer.DEFAULT_AMOUNT read keeps working. An item
    # rolls its own amount around that average (see main.roll_scorer_amount).
    NAMES: ClassVar[dict[int, str]] = {
        NONE: "None",
        CHIPS_ADD: "+Chips",
        MULT_ADD: "+Mult",
        MULT_MUL: "xMult",
        START: "Start",
        FINISH: "Finish",
        QUICK: "Quick",
        CASH: "Cash",
        SHARP: "Sharp",
        PARTS: "Parts",
        SHREDS: "Shreds",
        RUBBLE: "Rubble",
        RANDOM: "Random",
        EFFECTIVE: "Effective",
        FRESH: "Fresh",
        PICKY: "Picky",
        VOYAGER: "Voyager",
        SATANIC: "Satanic",
        SUMMIT: "Summit",
        AIRBALL: "Airball",
        SEED: "Seed",
        DRILL: "Drill",
        LUCKY: "Lucky",
        ROOMY: "Roomy",
        RALLY: "Rally",
        ECHO: "Echo",
        POWERLINE: "Powerline",
        FRONTIER: "Frontier",
        GILDED: "Gilded",
        BOMB: "Bomb",
        CLUSTER: "Cluster",
        COLOSSUS: "Colossus",
        UNDERTAKER: "Undertaker",
        DEBT: "Debt",
        PACKED: "Packed",
        WHISTLE: "Whistle",
        ENEMY: "Foe",
        COWARD: "Coward",
        ARMOURED: "Armoured",
        MUNCHER: "Muncher",
    }
    COLORS: ClassVar[dict[int, tuple]] = {
        # Every scorer's color is chosen to be clearly different from every
        # other scorer's (no two share a hue family at a similar brightness),
        # so blocks are identifiable at a glance. The big three score parts
        # keep their classic hues (green/blue/violet) and Cash stays yellow;
        # the rest are spread across pinks, tans, browns, teals, greys and
        # pastels so nothing reads as a duplicate.
        NONE: (150, 150, 150),  # neutral gray (no scorer)
        CHIPS_ADD: (0, 255, 0),  # bright green (classic)
        MULT_ADD: (0, 0, 255),  # blue (classic)
        MULT_MUL: (150, 0, 255),  # violet (classic)
        START: (0, 140, 0),  # deep forest green (run start)
        FINISH: (190, 135, 0),  # bronze gold (run finish)
        QUICK: (255, 120, 0),  # orange
        CASH: (255, 255, 0),  # lemon yellow (money)
        SHARP: (255, 0, 150),  # magenta pink
        PARTS: (150, 255, 0),  # lime
        SHREDS: (215, 185, 140),  # light paper tan
        RUBBLE: (135, 65, 45),  # warm brown
        RANDOM: (0, 255, 255),  # cyan (wildcard)
        EFFECTIVE: (150, 255, 255),  # pale cyan
        FRESH: (0, 200, 80),  # leaf green
        PICKY: (255, 60, 0),  # vermilion
        VOYAGER: (0, 130, 150),  # deep teal
        SATANIC: (255, 0, 0),  # red
        SUMMIT: (170, 150, 230),  # light periwinkle (snowy peak)
        AIRBALL: (0, 160, 255),  # azure
        SEED: (120, 170, 60),  # olive green
        DRILL: (80, 105, 195),  # steel blue
        LUCKY: (255, 185, 0),  # gold coin
        ROOMY: (255, 90, 210),  # rose pink
        RALLY: (255, 170, 255),  # light pink
        ECHO: (245, 245, 245),  # white ghost (mirror)
        POWERLINE: (0, 255, 150),  # bright teal-green (electric)
        FRONTIER: (195, 145, 70),  # desert tan
        GILDED: (245, 205, 80),  # goldenrod
        BOMB: (45, 45, 60),  # near-black slate
        CLUSTER: (95, 45, 190),  # deep indigo (crowded)
        COLOSSUS: (75, 95, 60),  # moss stone (a growing mass)
        UNDERTAKER: (105, 90, 115),  # dusty violet grey (a grave)
        DEBT: (200, 30, 90),  # deep crimson (owed money)
        PACKED: (30, 60, 140),  # navy (a strapped crate)
        WHISTLE: (120, 245, 175),  # mint green (a referee's pea whistle)
        # The enemy scorers wear the level's warning reds: they never score for
        # the player, and their tile says so. Each is kept apart from every
        # other scorer's colour, like the rest (see tests/test_ui).
        ENEMY: (240, 80, 60),  # a flat foe red
        COWARD: (0, 60, 190),  # a cowardly deep blue
        ARMOURED: (70, 170, 80),  # plate green
        MUNCHER: (190, 60, 230),  # a hungry purple
    }
    # The player's own catalogue of scorers, in the order the game cycles and
    # lists them. The ENEMY scorers are deliberately NOT here: they are the
    # level's, never bought, rolled, assembled or collected (see ENEMY_SCORERS).
    ORDER: ClassVar[list[int]] = [NONE, CHIPS_ADD, MULT_ADD, MULT_MUL, START, FINISH,
                                  QUICK, CASH, SHARP, PARTS, SHREDS, RUBBLE,
                                  RANDOM, EFFECTIVE, FRESH, PICKY, VOYAGER, SATANIC,
                                  SUMMIT, AIRBALL, SEED, DRILL, LUCKY, ROOMY,
                                  RALLY, ECHO, POWERLINE, FRONTIER, GILDED, BOMB,
                                  CLUSTER, COLOSSUS, UNDERTAKER, DEBT, PACKED,
                                  WHISTLE]
    # Scorers the shop can offer. START and FINISH are run roles, but they are
    # sold like anything else: the shop offers them as plain Rect blocks (see
    # main.role_block_parts / Shop._scorer_offer) rather than as scorer
    # components, because a role is bought whole and never assembled onto the
    # physics of another block.
    SHOP_ORDER: ClassVar[list[int]] = [NONE, CHIPS_ADD, MULT_ADD, MULT_MUL, START,
                                       FINISH, QUICK,
                                       CASH, SHARP, PARTS, SHREDS, RUBBLE,
                                       RANDOM, EFFECTIVE, FRESH, PICKY, VOYAGER,
                                       SATANIC, SUMMIT, AIRBALL, SEED, DRILL, LUCKY, ROOMY,
                                       RALLY, ECHO, POWERLINE, FRONTIER, GILDED, BOMB, CLUSTER,
                                       COLOSSUS, UNDERTAKER, DEBT, PACKED, WHISTLE]
    # The scorers that PAY a multiplier of the score (xMult, Sharp, Satanic,
    # Effective). A Spirit token of one of these fires as the run SETTLES rather
    # than at its start, because its xMult belongs to what the run settles on
    # (see items.ScorerToken.fires_at_end).
    MULTIPLIER_SCORERS: ClassVar[tuple] = (MULT_MUL, SHARP, SATANIC, EFFECTIVE)
    # ...of which these are the ones whose MAGNITUDE IS that multiplier (a roll
    # under 1 makes the block a penalty rather than a weak payoff, which is the
    # risk the uncapped roll carries now — user request: "remove the cap on
    # magnitudes and allow them to be negative"; there is no floor to keep it
    # above 1 any more). Effective is NOT one of them: its
    # magnitude is the xMult it gains PER EFFECT (user request: "make the
    # 'effective' scorer give +0.4 xmult for each effect its block has"), so 0.4
    # is an ordinary roll and the factor it pays is 1 + 0.4 x effects, always
    # above 1 however the magnitude rolled.
    #
    # Echo is one: its magnitude is the factor the COPIED scorer is paid at (user
    # request: "for echo blocks, make their magnitude affect how much the
    # magnitude the scorer they are copying is multiplied by ... the echo block
    # should give 1.5 x 4 = 6 mult"), so a roll under 1 would make an echo pay
    # less than the block it echoes — a penalty for playing it.
    MULTIPLIER_MAGNITUDE: ClassVar[tuple] = (MULT_MUL, SHARP, SATANIC, ECHO)
    # The scorers whose payoff IS their own magnitude, and so the ones a block's
    # own effects scale (user request: "make effects scale the scorers of the
    # block they are on based on their magnitude"; see config.RESONANCE_SHARE,
    # Game._effect_resonance and Game._resonant_amount, which every payoff branch
    # for these reads). A scorer that pays a COUNT instead (Parts, Fresh, Drill,
    # PACKED's energy for the next roll, Whistle) or a fixed reward of its own
    # (Quick, Random, Lucky, Bomb, Echo) is not here: there is no single
    # magnitude for an effect to scale (Random's and Lucky's numbers ARE
    # magnitudes — see Scorer.MAGNITUDES — but a set of fixed rewards, which
    # the block's height scales and its own effects do not: see
    # Game._scorer_slot_amount). GILDED is here: its magnitude is the rate
    # it converts chips at (user request: "make 0.2 its magnitude"), so an effect
    # rolled strong above average makes a Gilded block gild a little harder. The
    # same list is what the info box reads to say a block's payoff is
    # resonating (see Game._resonance_row).
    RESONANT: ClassVar[tuple] = (
        CHIPS_ADD, MULT_ADD, MULT_MUL, SHARP, SATANIC, EFFECTIVE, CASH,
        SHREDS, RUBBLE, PICKY, VOYAGER, SEED, ROOMY, RALLY, POWERLINE,
        FRONTIER, CLUSTER, COLOSSUS, UNDERTAKER, DEBT, SUMMIT, AIRBALL, GILDED,
    )

    # The scorers that bank RESOURCE POINTS instead of a payoff. One whole
    # point converts into that scorer's reward (see RESOURCE_THRESHOLD), and the
    # rate says how many points a trigger banks per unit of its magnitude:
    # Shreds and Rubble bank a point a unit, Picky half a point. Parts banks
    # whole components rather than points and Fresh deals its Reroll card
    # immediately; neither appears here.
    RESOURCE_RATE: ClassVar[dict[int, float]] = {
        SHREDS: 1,
        RUBBLE: 1,
        PICKY: 0.5,
    }

    # The scorers that make a block an ENEMY (user request: "make enemies a
    # scorer"): the level owns the block, it must be destroyed for the level to
    # pass, it never pays the player anything, and nothing that destroys the
    # player's own items may remove it. A scorer is the enemy's IDENTITY; what a
    # particular enemy is made of (its shape and effects on top) lives in
    # ENEMY_PARTS.
    ENEMY_SCORERS: ClassVar[tuple] = (ENEMY, COWARD, ARMOURED, MUNCHER)

    @classmethod
    def is_enemy(cls, scorer):
        """True when this scorer makes a block the level's enemy."""
        return scorer in cls.ENEMY_SCORERS

    @classmethod
    def is_armoured(cls, scorer):
        """True when only ARMOURED_HITS hits land on the enemy at all."""
        return scorer == cls.ARMOURED

    @classmethod
    def is_muncher(cls, scorer):
        """True when the enemy eats the marble that touches it."""
        return scorer == cls.MUNCHER

    @classmethod
    def is_coward(cls, scorer):
        """True when the enemy backs away from the nearest marble."""
        return scorer == cls.COWARD

    @classmethod
    def blast_radius(cls, amount=None):
        """The Chebyshev radius, in cells, a Bomb with this magnitude blasts.

        The Bomb scorer's magnitude IS its blast radius (1 at the catalogue
        average). Rolls and modifiers can make it fractional, so the radius is
        rounded to whole cells and never falls below 1.
        """
        if not amount:
            amount = cls.DEFAULT_AMOUNT.get(cls.BOMB, 1)
        return max(1, int(round(float(amount))))

    @classmethod
    def name(cls, scorer):
        return cls.NAMES.get(scorer, "Unknown")

    @classmethod
    def color(cls, scorer):
        return cls.COLORS.get(scorer, GRAY)

    @classmethod
    def cycle(cls, scorer):
        idx = cls.ORDER.index(scorer) if scorer in cls.ORDER else 0
        return cls.ORDER[(idx + 1) % len(cls.ORDER)]


# Resource points: ONE point always converts into a reward (a card, a block, an
# action, a shop slot), whatever fraction of a point a trigger banked (see
# Scorer.RESOURCE_RATE). The Factory whole card halves the points a conversion
# needs, which is now a real half point rather than a rounding-up fudge.
RESOURCE_THRESHOLD = 1.0


class TileArt:
    """The tile art a run modifier wears: its colours and what fills the screen.

    A "tile" is one square LATTICE CELL — big enough that the whole screen tiles
    exactly — drawn as a TESSELLATION of a few shapes in a few shades of the
    modifier's own base colour (see Trial.TILE_STYLES for which shapes, ui for
    the drawing). The tile is both the modifier's ICON (its collection entry)
    and the pattern the whole screen is covered in while that modifier is in
    play, and the panels drawn over it (the board, the inventory, the shop, the
    info box) are filled from the same colour family one step lighter, so a run
    reads as one palette.

    The run modifiers are the TRIALS, so each trial inherits this: it spells out
    its own colour and tile style — as unlike the other trials as it is, and
    never repeating another trial's family — and gets the derived shades
    (palette, panel_color, locked_color) for free.
    """
    # The base colour of each modifier's tile: the field its tessellation is
    # built from, and the hue its icon in the collection and its tinted panels
    # (see panel_color) are derived from. One per modifier.
    COLORS: ClassVar[dict[int, tuple]] = {}
    # Which tessellation each modifier's tile is drawn with (see ui): the pattern
    # is always made of SHAPES — rows of triangles, rings, circles, chevrons,
    # scales, diamonds, octagons, split cells — never a plain rectangle of flat
    # colour, and no two modifiers share a family, so the pattern alone names
    # which one is in play.
    TILE_STYLES: ClassVar[dict[int, str]] = {}
    # The extra colours a tile may use besides the modifier's own: an accent
    # (gold by default: the game's "payoff" colour) and the two ends of the
    # light/dark range. Kept as fractions so every palette is derived from
    # COLORS.
    TILE_LIGHT = 0.34       # how much lighter the light shade is
    TILE_DARK = 0.34        # how much darker the dark shade is
    TILE_ACCENT_LIGHT = 0.72
    PANEL_LIGHT = 0.22      # the board/inventory/shop tint (see panel_color)
    LOCKED_DARK = 0.34      # how far a locked square sinks below a panel
    # A tile brighter than this gets its panels DARKENED instead of lightened:
    # the panels carry white text (the board/inventory/shop titles, prices and
    # messages), so an all-finishes run cannot have near-white panels.
    PANEL_LIGHT_LIMIT = 200

    @classmethod
    def base_color(cls, value):
        """The tile's base colour: one modifier's own, or the AVERAGE of several.

        A run playing two trials (difficulty 5) wears one MERGED tile whose
        background colour is the average of the two trials' own colours (user
        request: "the tile's background color is the average of the two
        trials") — ``value`` is then the tuple of trial ids and this averages
        their COLORS rows. Anything unknown, or no value at all, is the neutral
        grey a tile has always fallen back on.
        """
        if isinstance(value, tuple):
            colors = [cls.COLORS.get(one, (60, 60, 70)) for one in value]
            if not colors:
                return (60, 60, 70)
            count = len(colors)
            return tuple(sum(color[channel] for color in colors) // count
                         for channel in range(3))
        return cls.COLORS.get(value, (60, 60, 70))

    @classmethod
    def palette(cls, value):
        """The few colours one tile is built from.

        Four shades derived from the modifier's base colour — a light, the base
        itself, a dark, and a pale accent — so a tile reads as one colour FAMILY
        while its shapes still tell each other apart. The mesh lines drawn
        between the shapes use the dark shade, so the same palette covers the
        whole pattern.

        ``value`` may be a tuple of ids for a MERGED tile (see base_color): the
        shades then come from the average of the two colours.
        """
        base = cls.base_color(value)
        return {
            "light": shade(base, cls.TILE_LIGHT),
            "base": base,
            "dark": shade(base, -cls.TILE_DARK),
            "accent": shade(base, cls.TILE_ACCENT_LIGHT),
        }

    @classmethod
    def panel_color(cls, value):
        """The colour the board/inventory/shop panels are filled with.

        The modifier's tile colour, a little lighter, so the panels read as part
        of the run's palette instead of a separate red. The one exception is a
        tile that is already very light (the all-finishes trial is near-white):
        its panels are darkened instead of lightened, because they carry white
        text and near-white panels would swallow it. No modifier at all (or an
        unknown id) keeps the game's own panel colour.

        A MERGED tile (a tuple of ids, see base_color) answers with the panel
        of its averaged colour, so the panels follow the two trials together.
        """
        if value is None:
            return None
        base = cls.base_color(value)
        if sum(base) / 3 > cls.PANEL_LIGHT_LIMIT:
            return shade(base, -cls.TILE_DARK)
        return shade(base, cls.PANEL_LIGHT)

    @classmethod
    def locked_color(cls, value):
        """The colour a LOCKED board square is filled with during that modifier.

        Always taken a step DOWN from panel_color (LOCKED_DARK) rather than
        straight from the tile's base: the all-finishes tile is near-white and
        its panel is darkened rather than lightened, so a locked square derived
        from the base could come out the SAME as its own panel — or lighter.
        Deriving from the panel makes a locked square darker than the unlocked
        ones around it for every modifier, which is what keeps the playable
        region reading as raised out of the board it sits in. No modifier (or an
        unknown id) returns None, and the caller keeps its own locked colour.
        """
        panel = cls.panel_color(value)
        if panel is None:
            return None
        return shade(panel, -cls.LOCKED_DARK)


class Trial(TileArt):
    """A run-wide modifier applied to each run, exactly one per run.

    Each class constant is a trial's ID number (e.g. ``Trial.HANDS_TIED == 0``).
    The trial's description explains its effect on the run, and the tile art it
    wears while it runs — its colour and its tessellation — is the data below
    (see TileArt).
    """
    HANDS_TIED = 0
    CARD_CUTTER = 1
    DEAD_ZONE = 2
    ALL_FINISHES = 3
    SLIM_PICKINGS = 4
    LONG_RUN = 5
    SHUFFLED = 6
    BOUNCY_CASTLE = 7
    CRUMBLING = 8
    MARBLE_WEIGHT = 9
    SPEEDRUN = 10
    REPEATS_ONLY = 11
    INFLATION = 12
    EMPTY_POCKETS = 13
    DEAL_BREAKER = 14
    X_RAY = 15
    PHANTOM = 16
    VERTIGO = 17
    ELEPHANT = 18
    # The two that used to be the 24th run's FINAL BOSSES (user request: "make
    # the final bosses just normal bosses ... for the final boss, just use a
    # random normal boss"): they are ordinary run modifiers now, drawn from the
    # same pool as every other trial, with Sky High's target doubled rather than
    # tripled and the Singularity's mass growth slowed down.
    SKY_HIGH = 19
    SINGULARITY = 20

    NAMES: ClassVar[dict[int, str]] = {
        HANDS_TIED: "Hands tied",
        CARD_CUTTER: "Card cutter",
        DEAD_ZONE: "Dead zone",
        ALL_FINISHES: "All finishes",
        SLIM_PICKINGS: "Slim pickings",
        LONG_RUN: "Long level",
        SHUFFLED: "Shuffled",
        BOUNCY_CASTLE: "Bouncy castle",
        CRUMBLING: "Crumbling",
        MARBLE_WEIGHT: "Marble weight",
        SPEEDRUN: "Speedrun",
        REPEATS_ONLY: "Repeats only",
        INFLATION: "Inflation",
        EMPTY_POCKETS: "Empty pockets",
        DEAL_BREAKER: "Deal breaker",
        X_RAY: "X-ray",
        PHANTOM: "Phantom",
        VERTIGO: "Vertigo",
        ELEPHANT: "Elephant",
        SKY_HIGH: "Sky High",
        SINGULARITY: "Singularity",
    }
    DESCRIPTIONS: ClassVar[dict[int, str]] = {
        HANDS_TIED: "A random 1/4 of your blocks can score 1 fewer time per "
                    "level.",
        CARD_CUTTER: "Disables a random card.",
        DEAD_ZONE: "Gravity is doubled in the rows below the start block.",
        ALL_FINISHES: "A random 1/4 of the locked rim become finish blocks.",
        SLIM_PICKINGS: "The level offers one fewer structure.",
        LONG_RUN: "Time is penalized past double the normal length.",
        SHUFFLED: "Flips and shuffles your cards.",
        BOUNCY_CASTLE: "Every solid block bounces like a bouncy block.",
        CRUMBLING: "A random 1/4 of your blocks are fragile: they shatter "
                   "when touched.",
        MARBLE_WEIGHT: "Randomly heavier or lighter: its pushes change, not "
                       "its fall.",
        SPEEDRUN: "Time exponent is penalized after half the normal time.",
        REPEATS_ONLY: "Only block types touched twice count toward uniqueness.",
        INFLATION: "Every price is 50% higher: offers, upgrades, openings.",
        EMPTY_POCKETS: "The end-of-level award skips its score bonus; the rest "
                       "stays.",
        DEAL_BREAKER: "Blocks never score until you sell a card — one sale is "
                      "enough.",
        X_RAY: "You can't see the marble or its trail.",
        PHANTOM: "The marble phases for the first 0.3 seconds of the "
                 "roll.",
        VERTIGO: (f"Gravity pulls in a random direction for "
                  f"{GRAVITY_CHANGE_SECONDS:g} second."),
        ELEPHANT: "The marble starts at double its size.",
        SKY_HIGH: "The required score is doubled.",
        SINGULARITY: "The marble gains mass over time, falling ever faster.",
    }
    ORDER: ClassVar[list[int]] = [HANDS_TIED, CARD_CUTTER, DEAD_ZONE, ALL_FINISHES,
                                  SLIM_PICKINGS, LONG_RUN, SHUFFLED,
                                  BOUNCY_CASTLE, CRUMBLING, MARBLE_WEIGHT,
                                  SPEEDRUN, REPEATS_ONLY, INFLATION,
                                  EMPTY_POCKETS, DEAL_BREAKER, X_RAY, PHANTOM,
                                  VERTIGO, ELEPHANT, SKY_HIGH, SINGULARITY]
    # The base colour of each trial's tile (see TileArt.COLORS).
    COLORS: ClassVar[dict[int, tuple]] = {
        HANDS_TIED: (58, 62, 76),       # chained slate
        CARD_CUTTER: (150, 60, 120),    # cut magenta
        DEAD_ZONE: (48, 62, 150),       # heavy indigo
        ALL_FINISHES: (245, 245, 245),  # goal white
        SLIM_PICKINGS: (150, 140, 80),  # shelf olive
        LONG_RUN: (45, 120, 95),        # long sea green
        SHUFFLED: (110, 70, 160),       # shuffle purple
        BOUNCY_CASTLE: (200, 90, 140),  # bouncy pink
        CRUMBLING: (105, 105, 115),     # cracked stone
        MARBLE_WEIGHT: (40, 140, 145),  # scale teal
        SPEEDRUN: (215, 110, 35),       # speed orange
        REPEATS_ONLY: (40, 150, 185),   # repeat cyan
        INFLATION: (190, 60, 45),       # inflation red
        EMPTY_POCKETS: (120, 80, 50),   # empty brown
        DEAL_BREAKER: (140, 40, 60),    # broken crimson
        X_RAY: (120, 180, 210),         # scanning blue
        PHANTOM: (150, 205, 190),       # spectral green
        VERTIGO: (170, 60, 200),        # dizzy violet
        ELEPHANT: (140, 110, 95),       # heavy taupe
        # The two former final bosses keep the tiles they wore as bosses: the
        # event horizon's indigo and a very high sky's cerulean, neither of them
        # another trial's hue.
        SKY_HIGH: (86, 172, 220),       # sky cerulean
        SINGULARITY: (58, 46, 84),      # event-horizon indigo
    }
    # Which tessellation each trial's tile is drawn with (see ui): the family is
    # picked to echo what the trial does (interlocked rings for chained hands,
    # circles bouncing in a castle, chevrons for speed, scales for repetition,
    # cut cells for a cutter, climbing bars for inflation ...) and NO TWO
    # TRIALS SHARE ONE, so a pattern names its trial.
    TILE_STYLES: ClassVar[dict[int, str]] = {
        HANDS_TIED: "rings",         # links of a chain
        CARD_CUTTER: "splits",       # cards cut corner to corner
        DEAD_ZONE: "bands",          # bands, heavier down the tile
        ALL_FINISHES: "checker",     # the finish checkerboard, in triangles
        SLIM_PICKINGS: "octagons",   # tiles with gaps between them
        LONG_RUN: "bars",            # a long even track of bars
        SHUFFLED: "pinwheel",        # cells rotated every which way
        BOUNCY_CASTLE: "circles",    # balls, touching in a lattice
        CRUMBLING: "cracked",        # a broken triangle lattice
        MARBLE_WEIGHT: "dots",       # big marbles against small ones
        SPEEDRUN: "chevrons",        # speed
        REPEATS_ONLY: "scales",      # the same arc repeated
        INFLATION: "ramps",          # prices climbing, one step at a time
        EMPTY_POCKETS: "pockets",    # hollow rings, nothing inside
        DEAL_BREAKER: "tears",       # cells torn apart
        X_RAY: "mesh",              # the scan grid you look the board through
        PHANTOM: "crescents",       # moons fading in and out
        VERTIGO: "gyres",           # dials, each turned a quarter further
        ELEPHANT: "plates",         # heavy slabs, side by side
        # The two former bosses' own families: unit blocks stacked into a
        # climbing stair for the run whose target is doubled, and rings closing
        # on a black core for the marble that grows heavier.
        SKY_HIGH: "towers",         # blocks stacked into a stair
        SINGULARITY: "cores",       # rings collapsing into a black core
    }

    @classmethod
    def name(cls, trial):
        return cls.NAMES.get(trial, "Unknown")

    @classmethod
    def description(cls, trial):
        return cls.DESCRIPTIONS.get(trial, "Unknown trial.")

    @classmethod
    def rarity(cls, trial):
        """How rare this trial is (see TRIAL_RARITIES); Common if it has no row.

        A trial is not bought and has no price, so its tier cannot be its
        price's the way an item's is: it follows how much it costs the player
        instead (the table lives after Rarity, which it is keyed by).
        """
        return TRIAL_RARITIES.get(trial, Rarity.COMMON)

    @classmethod
    def cycle(cls, trial):
        idx = cls.ORDER.index(trial) if trial in cls.ORDER else 0
        return cls.ORDER[(idx + 1) % len(cls.ORDER)]


class Difficulty:
    """How hard a save's runs are, chosen when a new save begins.

    A level sets two knobs: how many of a round's runs play a trial (the
    round's LAST runs — see TRIALS_PER_ROUND, so difficulty 1-2 leave the
    round's first two runs clean) and the factor a run's required score grows
    by for the next run. The hardest level is the game's original balance —
    every run of a round plays its own trial and the target doubles each run —
    and each level below lightens one of those knobs, so difficulty 1 is the
    gentlest (a trial on a round's last run only, and 1.6x targets) and
    difficulty 4 is the game as it has always played.
    """
    LEVEL_1 = 1
    LEVEL_2 = 2
    LEVEL_3 = 3
    LEVEL_4 = 4
    LEVEL_5 = 5

    ORDER: ClassVar[list[int]] = [LEVEL_1, LEVEL_2, LEVEL_3, LEVEL_4, LEVEL_5]

    NAMES: ClassVar[dict[int, str]] = {
        LEVEL_1: "Difficulty 1",
        LEVEL_2: "Difficulty 2",
        LEVEL_3: "Difficulty 3",
        LEVEL_4: "Difficulty 4",
        LEVEL_5: "Difficulty 5",
    }
    DESCRIPTIONS: ClassVar[dict[int, str]] = {
        LEVEL_1: ("A trial on the last level of every round, and gentler "
                  "targets: each level asks 1.6x the last level's required score."),
        LEVEL_2: ("A trial on the last level of every round, with the required "
                  "score doubling every level."),
        LEVEL_3: ("The last two levels of every round each play a trial, with "
                  "the required score doubling every level."),
        LEVEL_4: ("Every level of every round plays a trial, with the required "
                  "score doubling every level."),
        LEVEL_5: ("Every level of every round plays TWO trials at once — their "
                  "rules both apply and their tiles are merged into one — "
                  "with the required score doubling every level."),
    }
    # The factor a run's required score grows by each run (see
    # main.get_next_required_score).
    SCORE_GROWTH: ClassVar[dict[int, float]] = {
        LEVEL_1: 1.6,
        LEVEL_2: 2.0,
        LEVEL_3: 2.0,
        LEVEL_4: 2.0,
        LEVEL_5: 2.0,
    }
    # How many of a round's LAST runs play a trial: 1 means only its final run
    # has one, 3 means every run of the round does (see
    # main.Game._choose_trial).
    TRIALS_PER_ROUND: ClassVar[dict[int, int]] = {
        LEVEL_1: 1,
        LEVEL_2: 1,
        LEVEL_3: 2,
        LEVEL_4: 3,
        LEVEL_5: 3,
    }
    # How many trials a run plays AT ONCE (user request: "add a difficulty,
    # difficulty 5, which has 2 trials per level"): one for every level below
    # the top, two for difficulty 5, where a run is played under both of its
    # trials at the same time (see Game._choose_trial / Game._apply_trial).
    TRIALS_PER_RUN: ClassVar[dict[int, int]] = {
        LEVEL_5: 2,
    }

    @classmethod
    def name(cls, level):
        return cls.NAMES.get(level, "Unknown")

    @classmethod
    def description(cls, level):
        return cls.DESCRIPTIONS.get(level, "Unknown difficulty.")

    @classmethod
    def score_growth(cls, level):
        """The factor a level's required score grows by each run."""
        return cls.SCORE_GROWTH.get(level, 2.0)

    @classmethod
    def trials_per_round(cls, level):
        """How many of a level's round's LAST runs play a trial.

        An unknown level falls back to the gentlest count (a round's last run
        only), so an unrecognised difficulty in a save is playable rather than
        broken.
        """
        return cls.TRIALS_PER_ROUND.get(level, 1)

    @classmethod
    def trials_per_run(cls, level):
        """How many trials a run plays AT ONCE (see TRIALS_PER_RUN).

        One for every difficulty but 5: difficulty 5 plays two trials at once
        in every level (user request: "add a difficulty, difficulty 5, which
        has 2 trials per level").
        """
        return cls.TRIALS_PER_RUN.get(level, 1)


# The level a save starts on when it has no difficulty of its own — the game's
# original balance (a trial per run, doubling targets), which is also how saves
# written before the difficulty picker existed are read.
DEFAULT_DIFFICULTY = Difficulty.LEVEL_4


class Mode:
    """What a save PLAYS: the authored ADVENTURE, or the level-less ENDLESS.

    User request: "make saves have 2 different modes: endless and adventure.
    adventure mode is the current game. Endless mode has no levels: unlocked
    board squares are the same and conserved across runs. all structures are
    random, and all enemies are random."

    Adventure walks the authored LEVELS (see components.LEVELS): every run is a
    level with its own shape of opened squares, its own furniture and its own
    cast, so the board is rebuilt for each run. Endless has no level at all: the
    squares the player has unlocked are the board, unchanged from run to run,
    and each run's wave — its STRUCTURES and its ENEMIES — is rolled at random
    (see components.EndlessLevel). Runs advance, trials are drawn, the same three
    losses end the game and the same runs win it. One rule is its own: a marble
    pack hands over HALF as many marbles here, rounded up (user request: "In
    endless mode, make marble packs give half as many marbles, rounded up"; see
    Game.marble_pack_grant), because an endless run is fed by the marbles it
    already holds rather than by a level's worth of them.
    """

    ADVENTURE = 0
    ENDLESS = 1

    ORDER: ClassVar[list[int]] = [ADVENTURE, ENDLESS]

    NAMES: ClassVar[dict[int, str]] = {
        ADVENTURE: "Adventure",
        ENDLESS: "Endless",
    }
    DESCRIPTIONS: ClassVar[dict[int, str]] = {
        ADVENTURE: ("Every level has its own shape of board, its own "
                    "furniture, its own structures and its own enemies."),
        ENDLESS: ("No levels: your unlocked squares stay exactly as they are, "
                  "and every level deals random structures and random enemies. "
                  "Marble packs give half as many marbles (rounded up)."),
    }

    @classmethod
    def name(cls, mode):
        return cls.NAMES.get(mode, "Adventure")

    @classmethod
    def description(cls, mode):
        return cls.DESCRIPTIONS.get(mode, cls.DESCRIPTIONS[cls.ADVENTURE])


# The mode a save plays when it does not name one: every save written before the
# mode picker existed is an adventure.
DEFAULT_MODE = Mode.ADVENTURE


class MarbleType:
    """The kind of marble a roll is made with.

    Each class constant is a marble type's ID number (e.g.
    ``MarbleType.EIGHT_BALL == 1``). A save stores the types it owns in its
    marbles, so these numbers are the save format: a new type takes the next free
    one and never renumbers an old one.
    """

    VANILLA = 0
    EIGHT_BALL = 1
    RUBBER_BALL = 2
    PING_PONG = 3
    # The marbles the ball packs grew into (user request: "add splitter ball
    # (epic), gumball (rare), ghost ball (uncommon), steel ball (common), feather
    # ball (epic), glass ball (rare), blunt ball (epic), loaded ball (rare), super
    # ball (legendary), and boulder (common) ... antigravity ball: gravity does
    # not affect this ball (common)").
    SPLITTER_BALL = 4
    GUM_BALL = 5
    GHOST_BALL = 6
    STEEL_BALL = 7
    FEATHER_BALL = 8
    GLASS_BALL = 9
    BLUNT_BALL = 10
    LOADED_BALL = 11
    SUPER_BALL = 12
    BOULDER = 13
    ANTIGRAVITY_BALL = 14
    BBAALLLL = 15
    MIDAS_BALL = 16
    MIMIC_BALL = 17
    MONEYBALL = 18
    HEX_BALL = 19

    NAMES: ClassVar[dict[int, str]] = {
        VANILLA: "Vanilla",
        EIGHT_BALL: "8 Ball",
        RUBBER_BALL: "Rubber Ball",
        PING_PONG: "Ping-Pong Ball",
        SPLITTER_BALL: "Splitter Ball",
        GUM_BALL: "Gum Ball",
        GHOST_BALL: "Ghost Ball",
        STEEL_BALL: "Steel Ball",
        FEATHER_BALL: "Feather Ball",
        GLASS_BALL: "Glass Ball",
        BLUNT_BALL: "Blunt Ball",
        LOADED_BALL: "Loaded Ball",
        SUPER_BALL: "Super Ball",
        BOULDER: "Boulder",
        ANTIGRAVITY_BALL: "Antigravity Ball",
        BBAALLLL: "Bbaallll",
        MIDAS_BALL: "Midas Ball",
        MIMIC_BALL: "Mimic Ball",
        MONEYBALL: "Moneyball",
        HEX_BALL: "Hex Ball",
    }
    DESCRIPTIONS: ClassVar[dict[int, str]] = {
        VANILLA: "A plain marble with no special effects.",
        EIGHT_BALL: "0.25 chance to retrigger a block's scoring effect on collision.",
        RUBBER_BALL: "Bounces off blocks and borders.",
        PING_PONG: ("Very light: it falls like any marble, but bounces a little and "
                    "the board's push effects move it much more."),
        SPLITTER_BALL: ("Splits in two the first time it hits a block it scores off; "
                        "both halves score."),
        GUM_BALL: ("Sticks to the first block it scores off, then springs off "
                   "slower."),
        GHOST_BALL: ("Passes through blocks for its first second and briefly after "
                    "each blow — the Finish and its enemies stay solid."),
        STEEL_BALL: ("Heavy: falls fast, lands dead (no bounce) and shrugs off "
                     "pistons, accelerators and black holes."),
        FEATHER_BALL: ("Very light and floaty: hangs in the air, bounces a little, "
                       "and effect pushes blow it about."),
        GLASS_BALL: "Pays triple on its first blow on an enemy, then shatters.",
        BLUNT_BALL: "Its blows multiply its own chips and mult by 0.9 instead of halving them.",
        LOADED_BALL: "Every third block it scores off pays twice.",
        SUPER_BALL: "Gains speed on every bounce instead of losing it.",
        BOULDER: ("Big and heavy: half again a marble's size, so it covers more "
                  "board and cannot fit a one-cell gap."),
        ANTIGRAVITY_BALL: ("Gravity does not affect it: it is thrown from the Start "
                           "block and flies until the field wears off."),
        BBAALLLL: "Duplicates itself every 3 seconds.",
        MIDAS_BALL: ("Every 5th block it touches becomes golden for the rest of the "
                     "level; the touch that gilds it already pays the golden effect."),
        MIMIC_BALL: ("Copies all the effects of the first block it touches for the "
                     "rest of the roll."),
        MONEYBALL: "Gains $1 any time it collides with a block.",
        HEX_BALL: ("Every second block it hits has the magnitudes of all its parts "
                   "(effects and scorer) multiplied by -1.5."),
    }
    # The ONE-LINE rule each type plays by, for the (trigger -> effect) line the
    # info box leads with (see Trigger): a marble's behaviour happens on
    # COLLISION, so this is the second half of that pair and nothing else. The
    # long DESCRIPTIONS above stay the item's own text; these are what the pair
    # says, one clause each.
    EFFECTS: ClassVar[dict[int, str]] = {
        VANILLA: "no special effect",
        EIGHT_BALL: "0.25 chance to retrigger the block",
        RUBBER_BALL: "bounces off blocks and borders",
        PING_PONG: "very light, bounces a little",
        SPLITTER_BALL: "splits in two once",
        GUM_BALL: "sticks, then springs off slower",
        GHOST_BALL: "phases through blocks",
        STEEL_BALL: "heavy, lands dead",
        FEATHER_BALL: "very light and floaty",
        GLASS_BALL: "triple pay, then it shatters",
        BLUNT_BALL: "its blows barely dent its chips and mult",
        LOADED_BALL: "every third block pays twice",
        SUPER_BALL: "gains speed on every bounce",
        BOULDER: "big and heavy",
        ANTIGRAVITY_BALL: "gravity does not affect it",
        BBAALLLL: "duplicates itself every 3 seconds",
        MIDAS_BALL: "every 5th block it touches becomes golden for the level",
        MIMIC_BALL: "copies all effects of the first block it touches for the roll",
        MONEYBALL: "gains $1 any time it collides with a block",
        HEX_BALL: "every 2nd block hit is scaled by -1.5",
    }
    ORDER: ClassVar[list[int]] = [
        VANILLA, EIGHT_BALL, RUBBER_BALL, PING_PONG,
        STEEL_BALL, BOULDER, ANTIGRAVITY_BALL,
        GHOST_BALL, GUM_BALL, GLASS_BALL, LOADED_BALL,
        SPLITTER_BALL, FEATHER_BALL, BLUNT_BALL, SUPER_BALL,
        BBAALLLL, MIDAS_BALL, MIMIC_BALL, MONEYBALL, HEX_BALL,
    ]

    @classmethod
    def name(cls, marble_type):
        return cls.NAMES.get(marble_type, "Unknown")

    @classmethod
    def description(cls, marble_type):
        return cls.DESCRIPTIONS.get(marble_type, "Unknown marble.")

    @classmethod
    def effect(cls, marble_type):
        """The one clause its (trigger -> effect) line says (see EFFECTS)."""
        return cls.EFFECTS.get(marble_type, "no special effect")


# --- What each marble DOES ---------------------------------------------------
#
# ONE table of the rules a marble type plays by, read by marble.py's
# _configure_marble_type (which puts the numbers on the marble) and by the hooks
# that act on them (see Game._apply_marble_touch and _damage_enemy). A new marble
# is a ROW here plus its art, not another branch somewhere else — the same rule
# the magnitudes follow.
#
#   mass        x MARBLE_MASS. Above 1 it falls faster; below 1 the driving
#               effects (pistons, accelerators, black holes) throw it further.
#   restitution What a bounce off a block or a border keeps (0 = a dead thud;
#               above 1 it gains speed, up to MAX_MARBLE_SPEED).
#   bounce      Lose nothing off ANY solid (what the Rubber Ball does).
#   scale       x MARBLE_RADIUS: half again as wide is the Boulder.
#   push        x how hard the board's driving effects move it (above 1 shrugs
#               them off, below 1 is blown about) — on top of what mass does.
#   retrigger   The 8 Ball's chance, per contact, of a free second score.
#   period      A free second score every N scoring contacts (the Loaded Ball).
#   phase       Seconds of passing through every block when the roll starts.
#   splits      True: half of itself comes off the first block it hits.
#   keeps       The share of its chips and mult the marble still has after an
#               enemy blow: the Blunt Ball's 0.9 (its blows shave a tenth off
#               each — user request: "Make the 'blunt' marble multiply the chips
#               and mult by 0.9 instead of 1"). False, the default, is the
#               ordinary rule: every other marble keeps HALF (see
#               Game._damage_enemy).
#   shatters    True: it breaks on its one big blow (the Glass Ball).
#   gravity     False: nothing pulls it while its float timer runs (the
#               Antigravity Ball).
#   float       Seconds the field lasts: after it, gravity has it like any other
#               marble, so an antigravity roll always comes back down.
#   launch      px/s it is THROWN out of the Start block at (nothing else will
#               start it moving if nothing pulls it).
#   gum         True: it sticks to the first block it touches, then springs off.
#   ghost       True: it re-phases for a moment after every blow it lands.
MARBLE_STATS: dict[int, dict] = {
    MarbleType.VANILLA: {},
    MarbleType.EIGHT_BALL: {"retrigger": 0.25},
    MarbleType.RUBBER_BALL: {"bounce": True},
    MarbleType.PING_PONG: {"mass": 0.35, "restitution": 0.35},
    MarbleType.SPLITTER_BALL: {"splits": True, "restitution": 0.2},
    MarbleType.GUM_BALL: {"gum": True},
    MarbleType.GHOST_BALL: {"phase": 1.0, "ghost": True, "mass": 0.8},
    MarbleType.STEEL_BALL: {"mass": 2.4, "push": 1.8},
    MarbleType.FEATHER_BALL: {"mass": 0.5, "restitution": 0.15, "push": 0.5},
    MarbleType.GLASS_BALL: {"shatters": True, "mass": 0.7},
    MarbleType.BLUNT_BALL: {"keeps": 0.9, "mass": 1.2},
    MarbleType.LOADED_BALL: {"period": 3},
    MarbleType.SUPER_BALL: {"restitution": 1.15, "mass": 0.9},
    MarbleType.BOULDER: {"mass": 1.8, "scale": 1.5, "push": 1.6},
    MarbleType.ANTIGRAVITY_BALL: {"gravity": False, "float": 6.0,
                                  "launch": 620.0, "restitution": 1.0},
    MarbleType.BBAALLLL: {"duplicate_period": 3.0},
    MarbleType.MIDAS_BALL: {"gild_period": 5},
    MarbleType.MIMIC_BALL: {"mimic": True},
    MarbleType.MONEYBALL: {"collision_cash": 1},
    MarbleType.HEX_BALL: {"hex_period": 2},
}
# What a marble's row says when it says nothing: a plain, dead, normal marble.
MARBLE_STAT_DEFAULTS: dict = {
    "mass": 1.0, "restitution": 0.0, "bounce": False, "scale": 1.0,
    "push": 1.0, "retrigger": 0.0, "period": 0, "phase": 0.0,
    "splits": False, "keeps": False, "shatters": False, "gravity": True,
    "float": 0.0, "launch": 0.0, "gum": False, "ghost": False,
    "duplicate_period": 0.0, "gild_period": 0, "mimic": False,
    "collision_cash": 0, "hex_period": 0,
}


def marble_stats(marble_type):
    """The numbers a marble TYPE is played with (see MARBLE_STATS).

    The defaults are filled in first, so a row only spells out where it differs
    from a plain vanilla marble — which is what keeps a new marble to one line.
    """
    stats = dict(MARBLE_STAT_DEFAULTS)
    stats.update(MARBLE_STATS.get(marble_type, {}))
    return stats


# --- Ball packs: the marbles a run deals ------------------------------------
#
# User request: "instead of the player choosing one marble and sticking with it
# for the entire game, replace it with a new system. give each marble a rarity.
# each run, a 'ball pack' appears on the board ... ball packs give 1 of 5
# options, where each option is a pack that contains marbles of a different
# rarity ... choosing one option in a marble pack creates a new pack on the
# board. each option in that pack is a marble type that matches the rarity of
# the pack's label. the number of options is based on the rarity of the ball
# pack: it ranges from 3-6. legendary marble packs give 1 copy of the selected
# marble, epic marble packs give 2 copies, rare packs give 3 copies, and so on."
#
# The tables themselves live just after Rarity, which they are keyed by (see
# MARBLE_POOLS / MARBLE_PACK_OPTIONS / MARBLE_PACK_COPIES).
#
# The marbles a brand-new save is dealt, all of them plain Vanilla: enough for a
# first roll or two before the run's own ball pack is opened.
MARBLE_START_COUNT = 3



class Rarity:
    """How rare an ITEM is: its tier, from Common up to Legendary.

    User request: "give all items a rarity." Every item has one — a card, an
    action, a tool, a passive, a part (a shape, an effect, a scorer), a pack and
    a structure (see Rarity.of, which answers for any of them). A block reads the
    tier of its parts and a Spirit token the tier of the block it keeps. A TRIAL
    has one of its own as well (user request: "give each trial a rarity"): it is
    a way to play a run rather than an item, so its tier is written down (see
    Trial.RARITIES) instead of following a price. The level's own things (a foe,
    its furniture) and the bar's readouts are not items and have no tier. The
    tiers are ORDERED — Common is the most ordinary and Legendary the rarest —
    and the ORDER is also the display order, so a list of the tiers reads
    cheapest first.

    ONE RULE: an item's tier is its PRICE's tier (see BANDS and from_price), so
    a $28 part and a $28 card and a $28 action are all Common. That is the
    codebase's usual rarity rule, and it is the same number a draw uses — a part
    is offered at its tier's weight (see component_weight) — so an
    item's stripe and its odds can never disagree. Card.RARITIES was authored on
    exactly these bands. The kinds not priced one item at a time say so
    themselves: a STRUCTURE is free (Structure.RARITIES), a PACK is priced by its
    size (Pack.RARITIES) and a TRIAL has no price at all (TRIAL_RARITIES).

    The tier sets how often an item comes up, EVERYWHERE one is drawn at
    random: WEIGHTS is a tier's frequency — 1 : 0.7 : 0.5 : 0.3 : 0.2 from Common
    up to Legendary — and every entry of a pool carries its own tier's weight
    (see main.rarity_weighted_choice), so a Legendary item is 0.2 times as likely
    as a Common one, item for item. That began with packs (user request: "make
    the frequency of finding an item in a pack higher if it has a lower rarity")
    and is now every pool in the game (user requests: "make the frequency of
    everything in the collection change based on its rarity, including in the
    shop, in the same way that rarity affects frequency in packs today" and "for
    everything that has a rarity, make things with higher rarities occur less
    frequently. These include but are not limited to trials, structures, etc."):
    a marble pack's tier is its own subject, and the shop's kinds, the packs it
    deals, the structures a level lays out, the parts inside a random block, the
    grants a conversion hands over and the TRIAL a run is given all follow their
    tier. A part handed over on its own follows it too — the SCORER half of a
    card offer (see rolling._random_card_scorer) and the effects a random
    blessing adds to a block (see Game._random_new_effects) are drawn by the
    tier of the part, not flat. A random BLOCK is the one item with no catalogue
    entry to weight — every block is generated — so its own tier is applied to
    the ROLL instead: it is kept with its tier's weight (see
    Shop._random_block_offer), which is why a Legendary block turns up in a
    block pack five times less often than an equally likely Common one. Every
    match-group CARD is COMMON, which is what the design asks for (a group card
    is priced by its group, not by its tier: see match_group_price) — but the
    half it pays is a part, so a Rare scorer half is a rarer find than a Common
    one even though both cards are Common (see rolling._random_card_scorer).
    """
    COMMON = 0
    UNUSUAL = 1
    RARE = 2
    EPIC = 3
    LEGENDARY = 4

    NAMES: ClassVar[dict[int, str]] = {
        COMMON: "Common",
        UNUSUAL: "Unusual",
        RARE: "Rare",
        EPIC: "Epic",
        LEGENDARY: "Legendary",
    }
    # The colour a card's BORDER is drawn in (see ui.draw_card), one per tier:
    # grey for the everyday cards, then progressively warmer and brighter up to
    # gold. A face in a colour too close to its own border is moved aside by
    # Card.face_color, so the border always reads.
    COLORS: ClassVar[dict[int, tuple]] = {
        COMMON: (165, 170, 180),    # plain grey
        UNUSUAL: (80, 200, 110),    # green
        RARE: (70, 140, 235),       # blue
        EPIC: (165, 85, 225),       # purple
        LEGENDARY: (240, 180, 50),  # gold
    }
    # How often each TIER comes up when something is drawn (user request: "make
    # each card rarity have a relative ratio for shop frequency: for the ratio
    # common:unusual:rare:epic:legendary, the ratios to their frequencies in the
    # shop should be 1:0.7:0.5:0.3:0.2"). The numbers are RELATIVE, and they are
    # each ENTRY's weight: an entry is drawn by its own tier's row (see
    # main.rarity_weighted_choice), so a Common item comes up five times as often
    # as a Legendary one, item for item (user request: "make the frequency of
    # finding an item in a pack higher if it has a lower rarity"). A tier's share
    # of a pool follows how many entries carry it — all 26 match groups PLUS the
    # cheap whole cards are Common, so Common dominates — but no single item ever
    # overtakes a commoner one. Every random pool reads this same table: a pack's
    # options, the shop counter's kinds, the packs and structures it deals, the
    # parts inside a random block, a conversion's grant and a run's TRIAL — and,
    # on its own, every part a draw hands over: the scorer half of a card offer
    # and the effects a random blessing adds (see rolling._random_card_scorer
    # and Game._random_new_effects). tests/test_rarity_frequency.py is the
    # inventory of those draws, so a pool that falls back to a flat choice fails
    # there rather than in play.
    WEIGHTS: ClassVar[dict[int, float]] = {
        COMMON: 1.0,
        UNUSUAL: 0.7,
        RARE: 0.5,
        EPIC: 0.3,
        LEGENDARY: 0.2,
    }
    ORDER: ClassVar[list[int]] = [COMMON, UNUSUAL, RARE, EPIC, LEGENDARY]
    # The price bands every item's tier follows, cheapest first: an item worth
    # up to the ceiling is that tier, and anything dearer is Legendary. Card's
    # whole cards were tiered on exactly these bands (the $28 Gate and Challenger
    # are Common, the $29-$38 helpers Unusual, the $48 Showman Legendary), which
    # is what makes one rule cover every kind of item.
    BANDS: ClassVar[tuple] = ((28, COMMON), (38, UNUSUAL), (44, RARE),
                              (47, EPIC))

    @classmethod
    def name(cls, rarity):
        return cls.NAMES.get(rarity, "Unknown")

    @classmethod
    def color(cls, rarity):
        return cls.COLORS.get(rarity, GRAY)

    @classmethod
    def weight(cls, rarity):
        """The tier's shop frequency weight (see WEIGHTS); Common if unknown."""
        return cls.WEIGHTS.get(rarity, cls.WEIGHTS[cls.COMMON])

    @classmethod
    def from_price(cls, price):
        """The tier an item of this price sits in (see BANDS).

        The one rarity rule: the dearer an item is, the rarer it is. A free item
        (a starter tool, a lump of dirt) is Common.
        """
        for ceiling, tier in cls.BANDS:
            if price <= ceiling:
                return tier
        return cls.LEGENDARY

    @classmethod
    def of_kind(cls, kind, value):
        """The tier of an item of this KIND and value, or None (see Rarity.of).

        A card and a match-group card read Card.RARITIES (every card built on a
        group is Common); a structure and a pack read their own table, because
        one is free and the other is priced by its size; everything else is
        priced one item at a time, so its tier is that price's tier.
        """
        if kind == "card":
            return Card.rarity(value)
        if kind == "match_group":
            # The codex's entry for a match group stands for every card built on
            # it, and every one of those is Common (see Card.RARITIES).
            return cls.COMMON
        if kind == "structure":
            return Structure.rarity(value)
        if kind == "pack":
            return Pack.rarity(value)
        if kind == "marble":
            return marble_rarity(value)
        if kind == "trial":
            # A trial is a way to play a run rather than an item the player
            # owns, so it has no price for a tier to follow: it writes its own
            # down (see Trial.RARITIES, which follows how much the trial costs
            # the player).
            return Trial.rarity(value)
        # COMMENTED OUT with the modifier items (user request: "convert golden,
        # diamond, negative, version 2, reusable, token into tools and comment
        # out all other modifier items").
        # if kind == "modifier":
        #     return Modifier.rarity(value)
        if kind in (Component.SHAPE, Component.EFFECT, Component.SCORER):
            return cls.from_price(COMPONENT_PRICES.get((kind, value), 0))
        if kind == "action":
            return cls.from_price(Action.PRICES.get(value, 0))
        if kind == "tool":
            return cls.from_price(Tool.PRICES.get(value, 0))
        if kind == "passive":
            return cls.from_price(Passive.PRICES.get(value, 0))
        return None

    @classmethod
    def of(cls, item):
        """The tier of an ITEM, or None for something that is not an item.

        The kinds without a price table are read from what they are MADE of: a
        block — built, offered or standing on the board — is worth the parts it
        is built from (see block_price_for), and a Spirit token keeps a whole
        block, so it wears that block's tier. The level's own things (an enemy,
        its furniture) are not the player's items and have no tier, exactly as
        they have no price.
        """
        if item is None:
            return None
        if (getattr(item, "is_enemy", False)
                or getattr(item, "is_level_prop", False)):
            return None
        kind = getattr(item, "kind", None)
        if kind == "token":
            return cls.of(getattr(item, "block", None))
        if kind == "pack":
            # A pack names what it holds by its TYPE, not by a `value` (see
            # items.offer_key, which resolves the same difference). A BALL or
            # MARBLE pack is not a shelf pack: a marble pack wears the tier whose
            # marbles it holds, and a ball pack — a choice of every tier — wears
            # none.
            pack_type = getattr(item, "pack_type", None)
            if isinstance(pack_type, str):
                return getattr(item, "rarity", None)
            return cls.of_kind("pack", pack_type)
        if kind is None and hasattr(item, "rect") and hasattr(item, "shape"):
            kind = "block"  # a block standing on the board carries no kind
        if kind == "block":
            effects = getattr(item, "effects", None) or ()
            return cls.from_price(block_price_for(item.shape, effects,
                                                  item.scorer))
        return cls.of_kind(kind, getattr(item, "value", None))


# --- Trial rarity -----------------------------------------------------------
#
# User request: "give each trial a rarity." A trial is not bought and has no
# price, so its tier cannot be its price's the way an item's is (see Rarity): it
# follows how much the run it spoils COSTS the player instead. A mild nuisance —
# a longer run, a smaller shelf, a marble with a little less push — is Common;
# one that takes a tool away (a disabled card, triple gravity, a dearer shop) is
# Unusual; one that changes how the run must be PLAYED (a shuffled deck, a
# crumbling board, half the time, no repeat credit) is Rare; one that takes money
# or scoring away is Epic; and the two that double the target or set the marble
# growing are Legendary. The table lives here, after Rarity, because it is keyed
# by it — exactly as the marble tables below are (see Trial.rarity).
TRIAL_RARITIES: dict[int, int] = {
    Trial.HANDS_TIED: Rarity.COMMON, Trial.LONG_RUN: Rarity.COMMON,
    Trial.MARBLE_WEIGHT: Rarity.COMMON, Trial.SLIM_PICKINGS: Rarity.COMMON,
    Trial.X_RAY: Rarity.COMMON, Trial.PHANTOM: Rarity.COMMON,
    # ALL_FINISHES is a BENEFIT rather than a burden (every border finishes the
    # run), so it sits at the bottom of the ladder too.
    Trial.ALL_FINISHES: Rarity.COMMON,
    Trial.CARD_CUTTER: Rarity.UNUSUAL, Trial.DEAD_ZONE: Rarity.UNUSUAL,
    Trial.INFLATION: Rarity.UNUSUAL, Trial.ELEPHANT: Rarity.UNUSUAL,
    Trial.SHUFFLED: Rarity.RARE, Trial.BOUNCY_CASTLE: Rarity.RARE,
    Trial.CRUMBLING: Rarity.RARE, Trial.SPEEDRUN: Rarity.RARE,
    Trial.REPEATS_ONLY: Rarity.RARE,
    Trial.VERTIGO: Rarity.EPIC, Trial.EMPTY_POCKETS: Rarity.EPIC,
    Trial.DEAL_BREAKER: Rarity.EPIC,
    Trial.SKY_HIGH: Rarity.LEGENDARY, Trial.SINGULARITY: Rarity.LEGENDARY,
}


# --- Ball packs -------------------------------------------------------------
#
# A marble's RARITY is the tier its TYPE belongs to (see MarbleType), and each
# tier's pool is the marbles dealt at that tier. The four original types keep the
# tier they entered at, and the new ones joined them (user request: "add splitter
# ball (epic), gumball (rare), ghost ball (uncommon), steel ball (common), feather
# ball (epic), glass ball (rare), blunt ball (epic), loaded ball (rare), super ball
# (legendary), and boulder (common) ... antigravity ball (common)"); the Legendary
# table also keeps the Ping-Pong Ball, so the rarest pack still offers a choice of
# two kinds rather than six copies of one.
#
# The numbers go one way as the tier goes up: a rarer pack offers MORE choice
# (6 options at Legendary, 3 at Common) and FEWER marbles (1 copy at Legendary,
# 5 at Common), so the tiers trade quantity for quality.
MARBLE_POOLS: dict[int, tuple[int, ...]] = {
    Rarity.COMMON: (MarbleType.VANILLA, MarbleType.STEEL_BALL,
                    MarbleType.BOULDER, MarbleType.ANTIGRAVITY_BALL),
    Rarity.UNUSUAL: (MarbleType.EIGHT_BALL, MarbleType.GHOST_BALL,
                     MarbleType.MONEYBALL),
    Rarity.RARE: (MarbleType.RUBBER_BALL, MarbleType.GUM_BALL,
                  MarbleType.GLASS_BALL, MarbleType.LOADED_BALL,
                  MarbleType.BBAALLLL),
    Rarity.EPIC: (MarbleType.PING_PONG, MarbleType.SPLITTER_BALL,
                  MarbleType.FEATHER_BALL, MarbleType.BLUNT_BALL,
                  MarbleType.MIDAS_BALL),
    Rarity.LEGENDARY: (MarbleType.SUPER_BALL, MarbleType.PING_PONG,
                       MarbleType.MIMIC_BALL, MarbleType.HEX_BALL),
}
# How many options a marble pack of each tier deals (3..6).
MARBLE_PACK_OPTIONS: dict[int, int] = {
    Rarity.COMMON: 3,
    Rarity.UNUSUAL: 3,
    Rarity.RARE: 4,
    Rarity.EPIC: 5,
    Rarity.LEGENDARY: 6,
}
# How many copies of the chosen marble each tier hands over (5..1).
MARBLE_PACK_COPIES: dict[int, int] = {
    Rarity.COMMON: 5,
    Rarity.UNUSUAL: 4,
    Rarity.RARE: 3,
    Rarity.EPIC: 2,
    Rarity.LEGENDARY: 1,
}


def marble_pool(rarity):
    """The marble types a pack of this tier deals (see MARBLE_POOLS)."""
    return MARBLE_POOLS.get(rarity, MARBLE_POOLS[Rarity.COMMON])


def marble_rarity(marble_type):
    """The tier a marble TYPE belongs to: the lowest one it appears in.

    A marble listed in two tiers (the ladder) is named after the tier it enters
    at — the Vanilla is Common even though a Rare table also offers it.
    """
    for rarity in Rarity.ORDER:
        if marble_type in MARBLE_POOLS.get(rarity, ()):
            return rarity
    return Rarity.COMMON


def marble_pack_option_count(rarity):
    """How many options a marble pack of this tier deals."""
    return MARBLE_PACK_OPTIONS.get(rarity, 3)


def marble_pack_copies(rarity):
    """How many marbles one pick from a pack of this tier hands over."""
    return MARBLE_PACK_COPIES.get(rarity, 1)


def marble_pack_name(rarity):
    """The label a marble pack wears: "Rare marble pack"."""
    return f"{Rarity.name(rarity)} marble pack"


def marble_name(marble_type):
    """A marble's name with its tier: "Rare Rubber Ball"."""
    return f"{Rarity.name(marble_rarity(marble_type))} {MarbleType.name(marble_type)}"


class Card:
    """An indivisible whole card bought from the shop.

    Every card is whole: nothing splits and nothing is assembled, and no card
    carries a rolled magnitude. Three families live here:

    * the NAMED CARDS (Joker ... Island) — the classic cards. Each is one
      effect that fires at the start of a run, at the end of it, or when a
      fragile block breaks (see Card.NAMED and cards.apply_cards), and each
      keeps the name, the flavour comment and the trigger prose of the named
      CONDITION it was briefly split into. Fountain, the one card in that table
      which never was a named condition, is measured exactly the same way, so
      it sits with them.
    * the utility cards (ERR 404's random grant, Blueprint's copy, Showman's
      duplicate rule, Garden's seeds, Coupon's multiplier, ...), which work
      through a passive rule read with Game._has_card or through the code that
      owns the mechanic, and
    * the MATCH GROUP cards, whose ids are no constants here at all: the
      catalogue at the end of this file generates one per (group x scorer).

    Each constant is the card's ID.
    """
    ERR_404 = 9
    BLUEPRINT = 10
    # --- The named cards ---
    # The fourteen classic cards, each rebuilt as ONE unsplittable card out of
    # the named condition it had become (user request: "add back the named
    # conditions you commented out, as unsplittable cards"): the trigger and the
    # payoff are baked into the card, exactly as the canonical (condition x
    # scorer) pairing used to play it. The ids are the named conditions' own ids
    # (START 0 ... FEW_BLOCKS 9, COZY 79, PAINTING 92, SYNTHESIZER 93, ISLAND
    # 99), so a save or a collection written while the conditions existed still
    # names the same card; Ripped Card (Few Blocks) is the one exception — 9 is
    # ERR 404's id — so it takes the first free id in the 11..77 band. What each
    # one does, and how it is measured, is in Card.NAMED below.
    JOKER = 0          # +0.02 to the height bonus blocks get per row above the Start
    EXPLORER = 1       # +0.2 mult per board unit a marble enters first this roll
    ASTRONAUT = 2      # +2 mult every 0.1s while a marble is pulled by a black hole
    PLANE = 3          # +15 chips per second in the air, at the end
    PILLAR = 4         # +2 mult per block in the fullest column, at the start
    BANKER = 5         # +0.3 chips per $1 held, at the start
    WRECKING_BALL = 6  # +10 mult per fragile break, permanent
    SKATER = 7         # x1.2 per slippery block owned, at the end
    GLITCH = 8         # +0..24 mult at random, at the start
    RIPPED_CARD = 11   # +120 chips at the start, with 5 of the player's blocks or fewer
    COZY = 79          # +90 chips at the start, while 10 units or fewer are unlocked
    PAINTING = 92      # +0.7 chips per $1 of the board's sell value, at the start
    SYNTHESIZER = 93   # +3 mult per card on the board, at the start
    ISLAND = 99        # +0.5 xMult per unconnected group of units, at the end
    # The measured family's newest member, and the first one that never was a
    # named condition: a whole card whose payoff is a per-run MEASUREMENT,
    # exactly like the named cards above (see Card.NAMED), so it plays through
    # the same start/end machinery. It takes the first free id in the 12..77
    # band: the named conditions' ids are all taken, and Fountain was never one
    # of them.
    FOUNTAIN = 12      # +0.25 xMult per sliding window of 3 pipe-group blocks
    # The second measured card that never was a named condition: it pays mult
    # for the TIME a marble spends inside things (see Card.NAMED).
    INTANGIBLE = 13    # +15 mult a second inside a block, +0.5 inside a locked unit
    # The Showman card deals the player their own goods: 1 in 10 shop and pack
    # options is not rolled at all but replaced with a COPY of a random item the
    # player owns (user request: "Make the 'showman' card do the following: 1 in
    # 10 shop or pack options are replaced with a random item you own" — see
    # Shop._showman_option and Game._showman_copy).
    SHOWMAN = 78
    # Garden doubles the per-seed payoff of Seed-scorer blocks (+3 -> +6 mult).
    # New whole-card ids stay in the free 12..77 band, or in the 79..99 one the
    # newer cards share with the named cards — 0..11 are the named cards'.
    GARDEN = 80
    # Rigged Casino re-weights Random blocks toward +xMult and away from +chips.
    RIGGED_CASINO = 81
    # Conquistador hands over board units after every run (user request: board
    # squares its owner picks, instead of squares it picked for them).
    CONQUISTADOR = 82
    # The nine utility whole cards: run-shape and economy modifiers that no
    # condition + scorer pair can express. Their ids continue the free 83..91
    # band that Garden (80), Rigged Casino (81) and Conquistador (82) opened —
    # every whole card shares one small id space (0..99), so a new card must
    # never reuse an id already taken: the named cards hold 0..11, and 12..77
    # are the free ones.
    PEDESTAL = 83  # retriggers the scorer of the first 3 blocks touched per run
    INFERNO = 84  # +0.07 to the total-score exponent
    DOPPELGANGER = 85  # each Start block releases extra marbles
    COMPOUND_INTEREST = 86  # doubles the run's interest
    COUPON = 87  # raising a block's trigger limit costs a multiple of its price
    FACTORY = 88  # resource conversions need half as many points
    MINESHAFT = 89  # board units cost a fraction of their original price
    MARKET = 90  # selling refunds 75% of the price instead of 50%
    WATCH = 91  # the time score decays 80% less than it otherwise would
    # The newest whole cards. Their ids continue the shared band upward;
    # Painting (92), Synthesizer (93) and Island (99) belong to the named cards,
    # so the free ids left in the band are 12..77.
    TESSERACT = 94  # permanently +0.1 xMult for every Reroll card used
    THOUSAND_HANDED = 95  # creates a random tool after every run
    PROCRASTINATION = 96  # ends the run a second late: rewinds it once per copy and refills triggers
    ESSENCE = 97  # $50 a run, 2 permanent tokens when sold
    CONCERT = 98  # +1 trigger per run for every block that is not a plain rect
    # The two newest whole cards. Hoard takes the first free id of the 12..77
    # band (nothing has claimed 14 yet); Infinity takes the next one.
    HOARD = 14  # middle-click an item to hoard it for the level: cannot be destroyed or discarded
    INFINITY = 15  # the distance and uniqueness score factors never level off
    # The two measured cards added after them. Both read a BUILD-state number
    # — the cards' own sell value, and the slots no OTHER card is filling — so
    # they fire at the start of a run like Painting and Synthesizer. They take
    # the next free ids in the 12..77 band.
    SWASHBUCKLER = 16  # +0.2 of the total sell price of your cards, as mult
    STENCIL = 17       # +1 xMult for each of 5 card slots no other card fills
    # The newest whole card: a passive rule like Coupon's or Showman's, read
    # where the collision happens (Game._brain_loop_roll), so it takes the next
    # free id in the 12..77 band.
    BRAIN_LOOP = 18  # a sticky touch has a 0.33 chance of handing over a tool
    # The four newest whole cards. Claustrophobia is a measured card (it counts
    # the plain walls on the board at the start of a run), so it joins
    # Card.NAMED; the other three are passives read where their mechanic lives —
    # the shop's magnitudes (Earthquake), the trial display's fees (Challenger)
    # and the inventory's own G key (Odyssey, the second card with a VERB, after
    # Hoard). All four take the next free ids in the 12..77 band.
    CLAUSTROPHOBIA = 19  # +3 mult at the start of a run for each plain wall
    EARTHQUAKE = 20      # everything a pack deals rolls 10% higher
    CHALLENGER = 21      # changing or disabling a trial costs half as much
    ODYSSEY = 22         # press G to bank an item for a run, for 7x its sell price
    # The two newest whole cards, taking the next free ids in the 12..77 band.
    # Matrix is a measured card (an end-phase one: it counts seconds inside a
    # locked board unit, which is only final once the marbles have stopped), so
    # it joins Card.NAMED; Gate is an event card, read where the key/lock
    # mechanic happens (Game._gate_key_and_lock).
    MATRIX = 23  # +45 chips an unphased second inside a locked board unit
    GATE = 24    # +30 chips each time a marble carries its key through the lock
    # Trash Can is the newest measured card, and an end-phase one: it counts the
    # items discarded back into the deck this run (see Game._discard_to_deck)
    # and pays MAGNITUDES.TRASH_CAN_CHIPS a unit for them. It takes the next
    # free id in the 12..77 band.
    TRASH_CAN = 25  # +20 chips per item discarded this run
    # Smelly Socks pays in TWO currencies at once (+30 chips and +4 mult at the
    # start of a run), which no measured row can express — Card.NAMED pays one
    # scorer — so it is a FIXED-payoff card read where its mechanic lives, like
    # Gate's chips and Essence's cash (see cards._apply_smelly_socks). Its other
    # half is a cost: a card drawn with it goes back into the deck. It takes the
    # next free id in the 12..77 band.
    SMELLY_SOCKS = 26
    # The four newest whole cards, taking the next free ids in the 12..77 band.
    # Each one reaches a system the catalogue had nothing for:
    #
    # * BOUNTY is the first card that pays for the FIGHT: every foe the marble
    #   destroys is worth MAGNITUDES.BOUNTY_CASH per copy (see
    #   Game._defeat_enemy), which is the only card-side word on enemies.
    # * BLUNT_INSTRUMENT changes how a blow on a foe is PAID: the marble keeps
    #   the chips and mult it hit with instead of having both halved (see
    #   Game._damage_enemy) — one big hit rather than a grinding fight.
    # * BATTERY is a card that raises the run's ENERGY budget (Game.max_energy
    #   reads it, one point per copy), which two Inaction uses also do.
    # * BULK_ORDER widens what a PACK gives: every pack keeps one more option
    #   (see Game.pack_keep), which nothing else in the game moves.
    BOUNTY = 27           # cash for every foe the marble destroys
    BLUNT_INSTRUMENT = 28  # a blow on a foe is not halved
    BATTERY = 29          # +1 max energy
    BULK_ORDER = 30       # packs keep one more option
    # The ten cards that reach the systems the catalogue had nothing for. Each
    # takes the next free id in the 12..77 band, and each one's number is in
    # MAGNITUDES so it is typed once:
    #
    # * PROSPECTOR, MARBLE_BAG, ATTRITION and CONNOISSEUR are the first cards
    #   that touch the MARBLES: the ball pack a run deals, the tray a run starts
    #   with, the marbles a run burns and the rarities the player has collected.
    # * CONTRACTOR reaches the level's STRUCTURES (nothing but Hoard touched
    #   them) and TINKERER reaches the TOOL ENERGY a run spends.
    # * WHOLESALER and SHOPKEEPER are the first cards that touch the pack SIZE
    #   ladder and the Shop structure's counter.
    # * DEALER widens the hand a run draws (Foresight was the only thing that
    #   ever did, and it is an action), and ANCHOR stops the enemies moving.
    PROSPECTOR = 31    # the run's ball pack is dealt one size bigger
    DEALER = 32        # one more item drawn each run
    CONTRACTOR = 33    # one more structure laid out each run
    MARBLE_BAG = 34    # extra marbles of your rarest type at the start of a run
    ATTRITION = 35     # mult at the end for each marble the run spent
    TINKERER = 36      # the first tool use of a run costs no energy
    WHOLESALER = 37    # pack size upgrades cost less
    SHOPKEEPER = 38    # the Shop counter deals more, and rerolls once for free
    CONNOISSEUR = 39   # xMult at the end for each marble rarity owned
    ANCHOR = 40        # enemies cannot move at all
    # Satoru Gojo reaches the one marble rule nothing had touched: the COLUMN's
    # 15-marble capacity (see Game.marble_column_free). With him the column never
    # fills — a grant is never withheld — and every marble obtained is doubled
    # (user request: "add a card, 'Satoru Gojo' (legendary): you can have
    # infinite marbles. Double quantity of all marbles obtained."). Its two
    # numbers live in MAGNITUDES (GOJO_MARBLE_MULTIPLIER), and the cap it lifts
    # is MARBLE_COLUMN_CAPACITY itself.
    SATORU_GOJO = 41
    # The Compulsive Gambler spends the run's ENERGY on cards (user request: "add
    # a card, 'Compulsive Gambler' (epic): when this card is drawn, create
    # rerolls equal to energy you have. (unplayable)"). It is the first card that
    # pays on the DRAW itself rather than on a use, a collision or a run
    # boundary, so it wears Trigger.DRAWN and is listed in Card.DRAWN below —
    # which is also where the info box learns to say "drawn" instead of
    # "always".
    COMPULSIVE_GAMBLER = 42
    # The One Die is the other side of the same coin: it answers every reroll
    # the player GAINS or LOSES, and pays at the start of a run for the ones they
    # hold (user request: "add a card, 'The One Die' (epic): 'When you gain a
    # reroll, lose two rerolls. When you lose a reroll, gain two rerolls if you
    # have 10 rerolls or less. At run start, gain +1 mult for each reroll you
    # have.' (unplayable)"). Its numbers all live in MAGNITUDES (ONE_DIE_*).
    THE_ONE_DIE = 43
    # Time Machine lets the game-over screen keep one more item for the next
    # game in the same save slot (user request: "add a card, 'time machine'
    # (rare): keep another item for the next game").
    TIME_MACHINE = 44
    # Director's Cut teleports every marble to the nearest finish after its
    # delay (user request: "add an unplayable card, 'Director's Cut' (rare):
    # teleports all marbles to the nearest finish 1 second after starting the
    # roll, where 1 is its magnitude (nonnegative, positive)").
    DIRECTORS_CUT = 45
    # The bar card: the total score becomes |x| ^ 1.11 (user request: "add an
    # unplayable card, '|' (legendary): '|x| ^ |.||'. The total score is taken
    # the absolute value of and then raised to the power of 1.11, where 1.11 is
    # NOT a magnitude.").
    ABS_CARD = 46

    NAMES: ClassVar[dict[int, str]] = {
        # The named cards (the classic cards).
        JOKER: "Joker",
        EXPLORER: "Explorer",
        ASTRONAUT: "Astronaut",
        PLANE: "Plane",
        PILLAR: "Pillar",
        BANKER: "Banker",
        WRECKING_BALL: "Wrecking Ball",
        SKATER: "Skater",
        GLITCH: "Glitch",
        RIPPED_CARD: "Ripped Card",
        COZY: "Cozy",
        PAINTING: "Painting",
        SYNTHESIZER: "Synthesizer",
        ISLAND: "Island",
        FOUNTAIN: "Fountain",
        INTANGIBLE: "Intangible",
        ERR_404: "[ERR 404: CARD NOT FOUND]",
        BLUEPRINT: "Blueprint",
        SHOWMAN: "Showman",
        GARDEN: "Garden",
        RIGGED_CASINO: "Rigged Casino",
        CONQUISTADOR: "Conquistador",
        PEDESTAL: "Pedestal",
        INFERNO: "Inferno",
        DOPPELGANGER: "Doppelganger",
        COMPOUND_INTEREST: "Compound Interest",
        COUPON: "Coupon",
        FACTORY: "Factory",
        MINESHAFT: "Mineshaft",
        MARKET: "Market",
        WATCH: "Watch",
        TESSERACT: "Tesseract",
        THOUSAND_HANDED: "1000-handed",
        PROCRASTINATION: "Procrastination",
        ESSENCE: "Essence",
        CONCERT: "Concert",
        HOARD: "Hoard",
        INFINITY: "Infinity",
        SWASHBUCKLER: "Swashbuckler",
        STENCIL: "Stencil",
        BRAIN_LOOP: "Brain Loop",
        CLAUSTROPHOBIA: "Claustrophobia",
        EARTHQUAKE: "Earthquake",
        CHALLENGER: "Challenger",
        ODYSSEY: "Odyssey",
        MATRIX: "Matrix",
        GATE: "Gate",
        TRASH_CAN: "Trash Can",
        BOUNTY: "Bounty",
        BLUNT_INSTRUMENT: "Blunt Instrument",
        BATTERY: "Battery",
        BULK_ORDER: "Bulk Order",
        SMELLY_SOCKS: "Smelly Socks",
        PROSPECTOR: "Prospector",
        DEALER: "Dealer",
        CONTRACTOR: "Contractor",
        MARBLE_BAG: "Marble Bag",
        ATTRITION: "Attrition",
        TINKERER: "Tinkerer",
        WHOLESALER: "Wholesaler",
        SHOPKEEPER: "Shopkeeper",
        CONNOISSEUR: "Connoisseur",
        ANCHOR: "Anchor",
        SATORU_GOJO: "Satoru Gojo",
        COMPULSIVE_GAMBLER: "Compulsive Gambler",
        THE_ONE_DIE: "The One Die",
        TIME_MACHINE: "Time Machine",
        DIRECTORS_CUT: "Director's Cut",
        ABS_CARD: "|",
    }
    # Short flavor lines, one per whole card. The named cards' lines are the
    # ones their named conditions carried, which are in turn the comments the
    # classic cards had before they were split.
    COMMENTS: ClassVar[dict[int, str]] = {
        JOKER: "Remember me?",
        EXPLORER: "The horizon calls.",
        ASTRONAUT: "Weightless.",
        PLANE: "Up, up and away.",
        PILLAR: "Built to last.",
        BANKER: "Money makes money.",
        WRECKING_BALL: "Demolition expert.",
        SKATER: "Radical.",
        GLITCH: "Now you see me.",
        RIPPED_CARD: "Barely holding together.",
        COZY: "Small and warm.",
        PAINTING: "A masterpiece.",
        SYNTHESIZER: "A chorus of parts.",
        ISLAND: "Surrounded by nothing.",
        FOUNTAIN: "Water always finds a way.",
        INTANGIBLE: "Not all there.",
        ERR_404: "This card does not exist.",
        BLUEPRINT: "Copy of a copy.",
        SHOWMAN: "The more the merrier.",
        GARDEN: "Everything grows.",
        RIGGED_CASINO: "The house always wins.",
        CONQUISTADOR: "More land, more glory.",
        PEDESTAL: "Worthy of an encore.",
        INFERNO: "Let it all burn.",
        DOPPELGANGER: "Two of a kind.",
        COMPOUND_INTEREST: "Money makes money.",
        COUPON: "Clip and save.",
        FACTORY: "Mass production.",
        MINESHAFT: "Dig deeper.",
        MARKET: "Buy low, sell high.",
        WATCH: "Time is money.",
        TESSERACT: "A cube in a cube.",
        THOUSAND_HANDED: "A thousand hands, all helping.",
        PROCRASTINATION: "I'll do it in a second.",
        ESSENCE: "Distilled to the last drop.",
        CONCERT: "Turn it up to eleven.",
        HOARD: "Mine, all mine.",
        INFINITY: "No ceiling.",
        SWASHBUCKLER: "Loot and plunder.",
        STENCIL: "Less is more.",
        BRAIN_LOOP: "Ideas on impact.",
        CLAUSTROPHOBIA: "Walls closing in.",
        EARTHQUAKE: "Everything shakes loose.",
        CHALLENGER: "Bring it on.",
        ODYSSEY: "A long way from home.",
        MATRIX: "Inside the grid.",
        GATE: "The way is open.",
        TRASH_CAN: "One man's junk.",
        SMELLY_SOCKS: "Something died in here.",
        BOUNTY: "Paid in full.",
        BLUNT_INSTRUMENT: "One good swing.",
        BATTERY: "Spare charge.",
        BULK_ORDER: "Buy in bulk.",
        PROSPECTOR: "There's gold in them thar packs.",
        DEALER: "I'll show you mine.",
        CONTRACTOR: "We'll take the job.",
        MARBLE_BAG: "A few spares.",
        ATTRITION: "By degrees.",
        TINKERER: "Just a quick fix.",
        WHOLESALER: "Buy the whole palette.",
        SHOPKEEPER: "Everything must go.",
        CONNOISSEUR: "Only the best.",
        ANCHOR: "Holding fast.",
        SATORU_GOJO: "DOMAIN EXPANSION: INFINITE MARBLES!!!",
        COMPULSIVE_GAMBLER: "AGAIN! AGAIN! AGAIN!",
        THE_ONE_DIE: "rerolling dice since 13,800,000,000 BCE.",
        TIME_MACHINE: "A second chance, carried forward.",
        DIRECTORS_CUT: "Cut to the chase.",
        ABS_CARD: "Absolute power.",
    }
    # What each whole card does. A named card's line states the payoff it pays
    # at its own magnitude (the card has no scorer half to roll, so the number
    # is fixed — see Card.NAMED for the arithmetic).
    DESCRIPTIONS: ClassVar[dict[int, str]] = {
        EXPLORER: ("Adds 0.2 mult each time any marble enters a board unit no "
                   "marble has been in yet this roll"),
        # Astronaut, Pillar, Banker, Wrecking Ball, Painting and Intangible state
        # their rates from MAGNITUDES too, which is declared after this class:
        # their lines are written out below, where the numbers exist.
        PLANE: "Adds 15 chips at the end of the level for each second the marble was in the air",
        SKATER: "Multiplies the multiplier by 1.2 at the end of the level for each slippery block you own",
        GLITCH: "Adds a random 0 to 24 mult at the start of the level",
        RIPPED_CARD: "Adds 120 chips at the start of the level while you have 5 blocks or fewer on the board",
        COZY: (f"Adds 90 chips at the start of the level while "
               f"{COZY_BOARD_UNIT_LIMIT} or fewer board units are unlocked"),
        # PAINTING is written out below, from MAGNITUDES.PAINTING_CHIPS.
        SYNTHESIZER: "Adds 3 mult at the start of the level for each card on your board",
        ISLAND: "Adds 0.125 xMult at the end of the level for each unconnected group of unlocked board units",
        FOUNTAIN: "Adds 0.25 xMult at the end of the level for every 3 Pipe, Drain or Pipe Bend blocks the marble touches in a row",
        # INTANGIBLE is written out below, from MAGNITUDES.INTANGIBLE_MULT.
        ERR_404: r"\marblatro\main.py, line 2339: 'self._return_card()' CardNotFoundError: Card was not found [FATAL]",
        BLUEPRINT: "Copies the function of the card to its immediate left on the board",
        SHOWMAN: "1 in 10 shop or pack options is not rolled at all: it is replaced with a copy of a random item you own",
        GARDEN: "Seed blocks give +8 mult per seed on the board instead of +4 — x2 seed payout",
        RIGGED_CASINO: "Random blocks give +xMult 3x more often and +chips 3x less often",
        CONQUISTADOR: "After each level, gives 4 Board Units — each one opens a locked board square you pick",
        PEDESTAL: "Retriggers the scorer of the first 3 blocks the marble touches in a level",
        INFERNO: "Adds 0.07 to the exponent the total score is raised to",
        DOPPELGANGER: "Each Start block releases 1 extra marble",
        COMPOUND_INTEREST: "Multiplies the interest on your cash by 2: $2 for every $10 you hold at the end of a level",
        COUPON: "Raising a block's trigger limit costs 0.75x as much",
        FACTORY: "Resource conversions need 0.5 as many points (rounded up)",
        MINESHAFT: "Board units cost 0.6 of their original price",
        MARKET: "Selling a card, block, or tool refunds 0.75 of its price instead of 0.5",
        WATCH: "The level's time penalties are multiplied by 0.2",
        TESSERACT: "Every Reroll card you use permanently adds +0.1 xMult, applied at the end of each level",
        THOUSAND_HANDED: "Creates 1 random tool after every level",
        PROCRASTINATION: "Rewinds the roll 1 second each time it finishes, refilling every trigger — one rewind per copy",
        ESSENCE: "Gives $50 at the end of every level, and selling it leaves 2 random permanent Spirit tokens",
        CONCERT: "Every block that is not a plain rect and has both an effect and a scorer can score 1 more time per level",
        HOARD: "Middle-click one of your items to hoard it for the level: it cannot be destroyed or discarded — 1 per copy",
        INFINITY: "Distance and uniqueness rise in straight lines instead of levelling off, meeting the usual curve at 0.75",
        SWASHBUCKLER: "Adds mult at the start of the level equal to 0.2 of the total sell price of your cards",
        STENCIL: ("Gives +1 xMult at the end of the level for each of the 5 card "
                  "slots no other card fills, counting its own"),
        BRAIN_LOOP: "Gives a 0.33 chance of a random tool each time a marble collides with a sticky block",
        CLAUSTROPHOBIA: "Adds 3 mult at the start of the level for each plain Rect block on your board",
        EARTHQUAKE: "Everything a pack deals rolls 0.1 higher: every magnitude it rolls, and the points a resource option pays",
        CHALLENGER: "Changing or disabling this level's trial costs 0.5 as much",
        ODYSSEY: "Press G to put a selected item away for a level; it returns with 7x its sell price in cash (one per copy)",
        MATRIX: "Adds 45 chips at the end of the level for each second a marble is inside a locked board unit, not phasing",
        GATE: "Adds 30 chips each time a marble that collected a key passes through its opened lock",
        # The ten new cards state their own numbers from MAGNITUDES, where they
        # live (see the generated lines after this class). Only the one with no
        # number at all reads here.
        ANCHOR: "Enemies cannot move at all: no drifting along their lanes and no fleeing from your marble",
        TIME_MACHINE: "Keep another item for the next game",
        ABS_CARD: "|x| ^ |.||",
    }
    # All whole-card prices are 20% lower (rounded down): 24->19, 42->33,
    # 60->48, 46->36, 48->38, 56->44. The nine utility cards are priced by how
    # much run they give back (Inferno the most, Market the least).
    #
    # A named card costs the same 80% of its parts, where its "parts" are the
    # two halves it used to be composed from: its named condition's price plus
    # its canonical scorer's (see Card.NAMED; the component prices survive in
    # COMPONENT_PRICES). Joker 14+17=31 -> $24, Explorer 16+25=41 -> $32,
    # Astronaut 17+17=34 -> $27, Plane 16+12=28 -> $22, Pillar 16+17=33 -> $26,
    # Banker 14+12=26 -> $20, Wrecking Ball 17+17=34 -> $27, Skater 16+25=41 ->
    # $32, Glitch 12+17=29 -> $23, Ripped Card 12+12=24 -> $19, Cozy 17+12=29 ->
    # $23, Painting 15+12=27 -> $21, Synthesizer 15+17=32 -> $25, Island
    # 16+25=41 -> $32. Fountain has no named condition behind it, so it is
    # priced off the two parts it is made of the same way: the PIPE GROUP it
    # watches (18, the price of a Pipe/Drain/Pipe Bend collision condition —
    # see match_group_price) plus the xMult scorer half (25) = 43 -> $34.
    # Intangible measures the time a marble spends inside things, so it is
    # priced the same way off the two parts it is built on: the pass-through
    # field it counts a marble sitting in — the (none) shape group's collision
    # condition (16) — plus the mult scorer half (17) = 33 -> $26. Its
    # locked-unit clause is a second rate on the same measure (see Card.NAMED),
    # not a second component.
    # Joker is priced into the Legendary band ($48): it is Legendary by its rule
    # (user request: "make the 'joker' card have the 'legendary' rarity"), and
    # the one rarity rule is that an item's tier IS its price's tier (see
    # Rarity.BANDS / from_price), so the price has to say so too.
    PRICES: ClassVar[dict[int, int]] = {JOKER: 48, EXPLORER: 32, ASTRONAUT: 27,
                                        PLANE: 22, PILLAR: 26, BANKER: 20,
                                        WRECKING_BALL: 27, SKATER: 32,
                                        GLITCH: 23, RIPPED_CARD: 19,
                                        COZY: 23, PAINTING: 21,
                                        SYNTHESIZER: 25, ISLAND: 32,
                                        FOUNTAIN: 34,
                                        INTANGIBLE: 26,
                                        ERR_404: 19, BLUEPRINT: 33, SHOWMAN: 48,
                                        GARDEN: 36, RIGGED_CASINO: 38,
                                        CONQUISTADOR: 44, PEDESTAL: 44,
                                        INFERNO: 50, DOPPELGANGER: 46,
                                        COMPOUND_INTEREST: 36, COUPON: 46,
                                        FACTORY: 44, MINESHAFT: 28,
                                        MARKET: 26, WATCH: 40, TESSERACT: 44,
                                        THOUSAND_HANDED: 42,
                                        PROCRASTINATION: 46, ESSENCE: 48,
                                        CONCERT: 44,
                                        # Hoard is priced as a cheap utility
                                        # (next to Coupon's multiplier) and
                                        # Infinity above Inferno: it rewrites
                                        # two of the three factors the total
                                        # score's exponent is made of, and it
                                        # is the only thing in the game that
                                        # has no ceiling at all.
                                        HOARD: 36, INFINITY: 52,
                                        # Swashbuckler is a mult engine fuelled
                                        # by what the player's cards are worth
                                        # (it counts its own price too, so it
                                        # pays about a Joker's worth even
                                        # alone), and Stencil is priced as a
                                        # build-defining multiplier: five
                                        # empty slots is x5, and it is paid
                                        # for by owning nothing else.
                                        SWASHBUCKLER: 42, STENCIL: 46,
                                        # Brain Loop is a Rare: it hands out
                                        # actions (worth $24-$70 each) for the
                                        # right blocks, where 1000-handed
                                        # ($42) hands one over after every run
                                        # whatever the board looks like.
                                        BRAIN_LOOP: 40,
                                        # Claustrophobia is a mult engine that
                                        # scales with the plainest thing in the
                                        # game (a free Rect wall), so it sits
                                        # beside Swashbuckler at the top of the
                                        # cheap band. Earthquake is a quiet
                                        # always-on buff to what the shop rolls,
                                        # Challenger only pays off for a player
                                        # who buys trials, and Odyssey is an
                                        # income card that never spends the item
                                        # it banks.
                                        CLAUSTROPHOBIA: 40, EARTHQUAKE: 38,
                                        CHALLENGER: 28, ODYSSEY: 40,
                                        # Matrix pays a big rate for a state
                                        # that is rare and easy to lose (a
                                        # marble inside a locked unit with its
                                        # phase off), so it sits beside the
                                        # other measured end cards; Gate is an
                                        # event card worth one standard chip
                                        # unit a pass, so it is priced with the
                                        # cheapest utility whole cards.
                                        MATRIX: 30, GATE: 24,
                                        # Trash Can pays a measured end payout
                                        # like Matrix's, but for something the
                                        # player chooses to do (throw items
                                        # away), so it sits beside the cheap
                                        # utility cards.
                                        TRASH_CAN: 26,
                                        # Smelly Socks pays half a Joker and
                                        # half a chips card at once, but hands
                                        # a drawn card back to the deck to do
                                        # it, so it costs a plain card.
                                        SMELLY_SOCKS: 24,
                                        # Bounty is a cash engine that only pays
                                        # while a level still owes foes, so it
                                        # sits with the utility cards rather than
                                        # the jackpot ones.
                                        BOUNTY: 40,
                                        # Blunt Instrument rewrites the fight:
                                        # one blow that is not halved is worth
                                        # more than any other fight card.
                                        BLUNT_INSTRUMENT: 44,
                                        # Battery is a permanent point of run
                                        # energy — the dearest thing the game
                                        # sells that is not a card slot.
                                        BATTERY: 46,
                                        # Bulk Order widens every pack the player
                                        # ever opens, for the rest of the game.
                                        BULK_ORDER: 36,
                                        # The ten new cards. Prospector,
                                        # Contractor and the two Epics rewrite how
                                        # a run is laid out or scored; the rest are
                                        # single-mechanic helpers priced off what
                                        # they give back each run.
                                        MARBLE_BAG: 26, TINKERER: 28,
                                        DEALER: 34, ATTRITION: 36,
                                        WHOLESALER: 32, ANCHOR: 30,
                                        PROSPECTOR: 40, CONTRACTOR: 42,
                                        SHOPKEEPER: 46, CONNOISSEUR: 46,
                                        # Satoru Gojo is the dearest card in
                                        # the game ($56, above Infinity's $52):
                                        # it rewrites the marble supply
                                        # itself — the column never fills and
                                        # every marble is worth two — which is
                                        # a whole game's worth of marbles.
                                        SATORU_GOJO: 56,
                                        # The Compulsive Gambler is an engine
                                        # rather than a payoff: it hands over
                                        # the whole energy bar as Reroll cards
                                        # every run it is drawn, which buys its
                                        # way to any structure on the board.
                                        COMPULSIVE_GAMBLER: 46,
                                        # The One Die turns the rerolls the
                                        # player already owns into an engine of
                                        # their own (every use hands two back
                                        # while they hold ten or fewer), so it is
                                        # the top of the Epic band.
                                        THE_ONE_DIE: 47,
                                        TIME_MACHINE: 42,
                                        DIRECTORS_CUT: 42, ABS_CARD: 50}
    # Face colors and center glyphs for the mini-card look (one per card).
    COLORS: ClassVar[dict[int, tuple]] = {
        # The named cards: one identity colour each (the jester's violet, the
        # explorer's teal, the astronaut's space blue, the wrecking ball's iron,
        # ...). Card.face_color moves any of them that lands too close to its
        # rarity border.
        JOKER: (150, 60, 200),      # jester violet
        EXPLORER: (60, 145, 120),   # compass teal
        ASTRONAUT: (70, 90, 170),   # space blue
        PLANE: (120, 195, 235),     # sky blue
        PILLAR: (150, 145, 135),    # stone
        BANKER: (200, 165, 40),     # coin gold
        WRECKING_BALL: (85, 85, 95),  # iron
        SKATER: (60, 190, 190),     # ice cyan
        GLITCH: (120, 220, 90),     # glitch green
        RIPPED_CARD: (205, 175, 150),  # torn paper
        COZY: (200, 120, 70),       # warm clay
        PAINTING: (200, 90, 130),   # canvas rose
        SYNTHESIZER: (140, 90, 210),  # synth violet
        ISLAND: (230, 200, 120),    # sand
        FOUNTAIN: (70, 155, 205),   # fountain water
        INTANGIBLE: (225, 235, 250),  # ghost pale
        ERR_404: (150, 40, 50),     # error red
        BLUEPRINT: (60, 110, 200),  # blueprint blue
        SHOWMAN: (210, 60, 90),     # showman red
        GARDEN: (90, 170, 70),      # garden green
        RIGGED_CASINO: (180, 45, 40),  # casino red
        CONQUISTADOR: (165, 120, 55),  # conquistador bronze
        PEDESTAL: (110, 105, 120),  # pedestal stone
        INFERNO: (200, 70, 20),     # molten orange
        DOPPELGANGER: (95, 70, 150),  # doubled violet
        COMPOUND_INTEREST: (35, 120, 100),  # banking teal
        COUPON: (170, 190, 60),     # coupon lime
        FACTORY: (80, 80, 95),      # industrial slate
        MINESHAFT: (120, 75, 45),   # mine brown
        MARKET: (60, 130, 80),      # market green
        WATCH: (170, 175, 185),     # watch steel
        TESSERACT: (45, 65, 155),   # hypercube indigo
        THOUSAND_HANDED: (205, 130, 30),  # saffron robe
        PROCRASTINATION: (125, 115, 160),  # sleepy lavender
        ESSENCE: (60, 150, 175),    # distilled cyan
        CONCERT: (185, 75, 150),    # stage magenta
        HOARD: (170, 140, 45),      # hoarded brass
        INFINITY: (205, 195, 235),  # silver-lilac
        SWASHBUCKLER: (140, 45, 60),  # buccaneer maroon
        STENCIL: (150, 165, 120),   # stencil sage
        BRAIN_LOOP: (205, 115, 170),  # synapse pink
        CLAUSTROPHOBIA: (115, 95, 80),  # crowding brown
        EARTHQUAKE: (135, 105, 70),   # fault-line earth
        CHALLENGER: (215, 120, 45),   # duel orange
        ODYSSEY: (40, 90, 130),       # open sea
        MATRIX: (60, 160, 95),        # terminal green
        GATE: (105, 115, 140),        # portcullis steel
        TRASH_CAN: (95, 120, 90),     # bin green
        SMELLY_SOCKS: (150, 128, 92), # woolly beige
        BOUNTY: (175, 140, 55),       # a wanted poster's parchment
        BLUNT_INSTRUMENT: (105, 105, 115),  # a dull iron head
        BATTERY: (70, 155, 120),      # a cell's acid green
        BULK_ORDER: (140, 105, 75),   # a crate's cardboard
        PROSPECTOR: (145, 120, 65),   # a gold pan's gravel
        DEALER: (90, 115, 145),       # a table's felt-shadow blue
        CONTRACTOR: (155, 112, 78),   # scaffold timber
        MARBLE_BAG: (120, 150, 180),  # a pouch's canvas blue
        ATTRITION: (160, 80, 70),     # worn-away red
        TINKERER: (130, 122, 92),     # an apron's canvas
        WHOLESALER: (100, 130, 110),  # a market's awning green
        SHOPKEEPER: (175, 92, 60),    # an open-sign orange
        CONNOISSEUR: (140, 80, 160),  # a critic's velvet
        ANCHOR: (88, 96, 110),        # harbour iron
        SATORU_GOJO: (36, 30, 78),    # the void behind a blindfold
        COMPULSIVE_GAMBLER: (66, 118, 92),  # a baize table's green
        THE_ONE_DIE: (206, 192, 162),  # a die's bone
        TIME_MACHINE: (72, 124, 156),  # an hourglass's blue glass
        DIRECTORS_CUT: (82, 74, 96),   # a clapperboard's slate
        ABS_CARD: (78, 86, 82),        # a chalkboard of bars
    }
    # How far a card's face has to sit from its rarity border to be worth the
    # name, and the shades that move a face which is too close (smallest first,
    # lighter before darker). 60 is a little above the codebase's "50 in some
    # channel is tellable apart" line, because the border is only 2px wide.
    FACE_GAP = 60
    FACE_SHADES: ClassVar[tuple] = (0.25, 0.4, 0.55, 0.8, 1.0)
    # The fallback letter for a card with no art at all; every card here has
    # art (see ui._build_whole_card_art), so these are a safety net.
    GLYPHS: ClassVar[dict[int, str]] = {
        JOKER: "?", EXPLORER: "*", ASTRONAUT: "O", PLANE: "P", PILLAR: "I",
        BANKER: "$", WRECKING_BALL: "H", SKATER: "S", GLITCH: "#",
        RIPPED_CARD: "R", COZY: "~", PAINTING: "P", SYNTHESIZER: "Y",
        ISLAND: "L",
        FOUNTAIN: "F",
        INTANGIBLE: "V",
        ERR_404: "4", BLUEPRINT: "B", SHOWMAN: "!",
        GARDEN: "G", RIGGED_CASINO: "R", CONQUISTADOR: "C",
        PEDESTAL: "P", INFERNO: "I", DOPPELGANGER: "D",
        COMPOUND_INTEREST: "%", COUPON: "C", FACTORY: "F",
        MINESHAFT: "M", MARKET: "S", WATCH: "W",
        TESSERACT: "T", THOUSAND_HANDED: "H",
        PROCRASTINATION: "Z",
        ESSENCE: "E",
        CONCERT: "N",
        HOARD: "H", INFINITY: "8",
        SWASHBUCKLER: "X", STENCIL: "A",
        BRAIN_LOOP: "Q",
        CLAUSTROPHOBIA: "C", EARTHQUAKE: "E",
        CHALLENGER: "K", ODYSSEY: "O",
        MATRIX: "M", GATE: "G",
        TRASH_CAN: "T",
        SMELLY_SOCKS: "S",
        BOUNTY: "$", BLUNT_INSTRUMENT: "H", BATTERY: "+", BULK_ORDER: "K",
        PROSPECTOR: "P", DEALER: "D", CONTRACTOR: "C", MARBLE_BAG: "B",
        ATTRITION: "A", TINKERER: "T", WHOLESALER: "W", SHOPKEEPER: "S",
        CONNOISSEUR: "N", ANCHOR: "V",
        SATORU_GOJO: "G",
        COMPULSIVE_GAMBLER: "?",
        THE_ONE_DIE: "1",
        TIME_MACHINE: "T",
        DIRECTORS_CUT: "D",
        ABS_CARD: "|",
    }
    # Every whole card, in id order, so the shop pool and the codex list the
    # named cards first and then the utility cards. The match-group cards are
    # not here (they are generated below, see MATCH_GROUP_CARD_OFFSET).
    ORDER: ClassVar[list[int]] = [JOKER, EXPLORER, ASTRONAUT, PLANE, PILLAR,
                                  BANKER, WRECKING_BALL, SKATER, GLITCH,
                                  ERR_404, BLUEPRINT, RIPPED_CARD,
                                  SHOWMAN, COZY, GARDEN,
                                  RIGGED_CASINO, CONQUISTADOR,
                                  PEDESTAL, INFERNO, DOPPELGANGER,
                                  COMPOUND_INTEREST, COUPON, FACTORY,
                                  MINESHAFT, MARKET, WATCH,
                                  PAINTING, SYNTHESIZER,
                                  TESSERACT,
                                  THOUSAND_HANDED, PROCRASTINATION, ESSENCE,
                                  CONCERT, ISLAND, FOUNTAIN, INTANGIBLE,
                                  HOARD, INFINITY,
                                  SWASHBUCKLER, STENCIL, BRAIN_LOOP,
                                  CLAUSTROPHOBIA, EARTHQUAKE, CHALLENGER,
                                  ODYSSEY, MATRIX, GATE, TRASH_CAN,
                                  SMELLY_SOCKS, BOUNTY, BLUNT_INSTRUMENT,
                                  BATTERY, BULK_ORDER,
                                  PROSPECTOR, DEALER, CONTRACTOR, MARBLE_BAG,
                                  ATTRITION, TINKERER, WHOLESALER, SHOPKEEPER,
                                  CONNOISSEUR, ANCHOR, SATORU_GOJO,
                                  COMPULSIVE_GAMBLER, THE_ONE_DIE,
                                  TIME_MACHINE, DIRECTORS_CUT, ABS_CARD]
    # How rare each whole card is. A whole card's tier follows its price, the
    # codebase's usual rarity rule (see component_weight): up to $28 Common,
    # $29-$38 Unusual, $39-$44 Rare, $45-$47 Epic, $48 and up Legendary — the
    # very bands Rarity.from_price reads (see Rarity.BANDS), so every card's row
    # here is the tier its price would give it anyway. They are written out
    # because a card's tier is also what the shop draws by (see Rarity.WEIGHTS),
    # so the table is the shop's odds, not just a label. The cheap economy cards
    # are Common and the cards that rewrite how a run is played (Showman,
    # Essence, Inferno) are Legendary. Every match-group card is COMMON instead
    # (set in the MATCH GROUPS catalogue below), so every tier above Common is a
    # whole card.
    RARITIES: ClassVar[dict[int, int]] = {
        # Common: the joke card and the cheap utility.
        ERR_404: Rarity.COMMON, MARKET: Rarity.COMMON,
        MINESHAFT: Rarity.COMMON,
        # The named cards and the measured cards added after them: everything
        # whose tier follows a price band, which is every whole card except the
        # three cheap utility ones below. The two dearest measured cards ($32)
        # are Unusual along with Fountain ($34), while Intangible ($26) is one of
        # the cheap measured cards.
        # Trash Can ($26) is a cheap measured card, so it joins this band.
        PLANE: Rarity.COMMON, BANKER: Rarity.COMMON,
        TRASH_CAN: Rarity.COMMON,
        PILLAR: Rarity.COMMON, ASTRONAUT: Rarity.COMMON,
        WRECKING_BALL: Rarity.COMMON, GLITCH: Rarity.COMMON,
        RIPPED_CARD: Rarity.COMMON, COZY: Rarity.COMMON,
        PAINTING: Rarity.COMMON, SYNTHESIZER: Rarity.COMMON,
        INTANGIBLE: Rarity.COMMON,
        EXPLORER: Rarity.UNUSUAL, SKATER: Rarity.UNUSUAL, ISLAND: Rarity.UNUSUAL,
        FOUNTAIN: Rarity.UNUSUAL,
        # Unusual: single-mechanic helpers.
        BLUEPRINT: Rarity.UNUSUAL, GARDEN: Rarity.UNUSUAL,
        COMPOUND_INTEREST: Rarity.UNUSUAL, RIGGED_CASINO: Rarity.UNUSUAL,
        HOARD: Rarity.UNUSUAL,
        # Rare: cards that change a rule for the whole game.
        WATCH: Rarity.RARE, THOUSAND_HANDED: Rarity.RARE,
        CONQUISTADOR: Rarity.RARE, PEDESTAL: Rarity.RARE,
        FACTORY: Rarity.RARE, TESSERACT: Rarity.RARE, CONCERT: Rarity.RARE,
        # Swashbuckler is Rare: the scaling mult engine (its own band), and so
        # is Brain Loop ($40), an action engine that needs sticky blocks.
        SWASHBUCKLER: Rarity.RARE, BRAIN_LOOP: Rarity.RARE,
        # Claustrophobia ($40) is the second Rare engine: it pays for walls,
        # and a wall is the one thing an assembled block is free to be. Odyssey
        # ($40) is Rare too: it is an income card that costs a card slot and
        # ties up an item for a run. Earthquake ($38) and Challenger ($28) are
        # utilities, so they sit in the tiers their prices put them in.
        CLAUSTROPHOBIA: Rarity.RARE, ODYSSEY: Rarity.RARE,
        EARTHQUAKE: Rarity.UNUSUAL, CHALLENGER: Rarity.COMMON,
        # Matrix ($30) is Unusual beside the other measured end cards, and Gate
        # ($24) is a Common, like the cheap utility whole cards it is priced
        # with.
        MATRIX: Rarity.UNUSUAL, GATE: Rarity.COMMON,
        # Smelly Socks is a cheap card ($24) with a real cost attached, so it
        # sits in the Common band with the other cheap whole cards.
        SMELLY_SOCKS: Rarity.COMMON,
        # Epic: the economy cards that compound over a whole game, and Stencil
        # ($46), whose x5 wants a deliberately empty card area.
        COUPON: Rarity.EPIC, DOPPELGANGER: Rarity.EPIC,
        PROCRASTINATION: Rarity.EPIC, STENCIL: Rarity.EPIC,
        # Legendary: the most expensive whole cards.
        JOKER: Rarity.LEGENDARY,
        SHOWMAN: Rarity.LEGENDARY, ESSENCE: Rarity.LEGENDARY,
        INFERNO: Rarity.LEGENDARY, INFINITY: Rarity.LEGENDARY,
        # The four newest whole cards, tiered by their own price bands: Bulk
        # Order ($36) is an Unusual utility, Bounty ($40) and Blunt Instrument
        # ($44) are Rares that rewrite how a level is played, and Battery ($46)
        # is an Epic engine ? the only thing in the game that raises the run's
        # energy budget.
        BULK_ORDER: Rarity.UNUSUAL, BOUNTY: Rarity.RARE,
        BLUNT_INSTRUMENT: Rarity.RARE, BATTERY: Rarity.EPIC,
        # The ten new cards, each in the band its own price puts it in (see
        # Rarity.BANDS): the cheap helpers are Common and the two systems
        # rewrites are Epic.
        MARBLE_BAG: Rarity.COMMON, TINKERER: Rarity.COMMON,
        DEALER: Rarity.UNUSUAL, ATTRITION: Rarity.UNUSUAL,
        WHOLESALER: Rarity.UNUSUAL, ANCHOR: Rarity.UNUSUAL,
        PROSPECTOR: Rarity.RARE, CONTRACTOR: Rarity.RARE,
        SHOPKEEPER: Rarity.EPIC, CONNOISSEUR: Rarity.EPIC,
        # Satoru Gojo is the dearest card in the game ($56), so it is Legendary
        # by its own price band like every other whole card.
        SATORU_GOJO: Rarity.LEGENDARY,
        # The Compulsive Gambler ($46) sits in the Epic band, which is what a
        # card that hands over the run's whole energy bar every run it is drawn
        # is worth.
        COMPULSIVE_GAMBLER: Rarity.EPIC,
        # The One Die ($47) is the top of the Epic band: it pays for itself the
        # moment the player owns a reroll or two.
        THE_ONE_DIE: Rarity.EPIC,
        TIME_MACHINE: Rarity.RARE,
        DIRECTORS_CUT: Rarity.RARE,
        ABS_CARD: Rarity.LEGENDARY,
    }
    # The whole cards that pay when they are DRAWN rather than when they are
    # used or collided with (see Trigger.DRAWN): their pair reads "(drawn ->
    # ...)" instead of the "(always -> ...)" every other utility card wears.
    DRAWN: ClassVar[tuple[int, ...]] = (COMPULSIVE_GAMBLER,)
    # The cards only obtainable in ADVENTURE mode (keyword ADVENTUROUS, see
    # Keyword.adventurous): every one of them reaches the FIGHT, and an ENDLESS
    # wave deals no enemies (see Game._roll_endless_plan). Every random card
    # door filters through Card.obtainable, so an ENDLESS save can never be
    # offered, dealt or granted one of them.
    ADVENTUROUS: ClassVar[frozenset[int]] = frozenset({
        BOUNTY, BLUNT_INSTRUMENT, ANCHOR,
    })
    # The measured whole cards' effects (id -> phase, scorer, ratio, measure)
    # live in the MAGNITUDES section below, where the ratio is the card's own
    # magnitude: see MAGNITUDES.CARD_RATIOS and the Card.NAMED table bound
    # there. Nothing about a card magnitude is written here.

    @classmethod
    def name(cls, card):
        return cls.NAMES.get(card, "Unknown")

    @classmethod
    def comment(cls, card):
        return cls.COMMENTS.get(card, "")

    @classmethod
    def description(cls, card):
        return cls.DESCRIPTIONS.get(card, "Unknown card.")

    @classmethod
    def rarity(cls, card):
        """The card's rarity tier (see Rarity); an unknown card is Common."""
        return cls.RARITIES.get(card, Rarity.COMMON)

    @classmethod
    def rarity_name(cls, card):
        return Rarity.name(cls.rarity(card))

    @classmethod
    def rarity_color(cls, card):
        return Rarity.color(cls.rarity(card))

    @classmethod
    def face_color(cls, card):
        """The colour a card's FACE is drawn in (see ui.draw_card).

        A card is outlined in its RARITY colour, so a face too close to that
        outline would swallow it — the Unusual Garden card is green on a green
        border. Such a face is moved away from its border by the SMALLEST shade
        of its own colour that clears FACE_GAP (lighter first, because the card
        colours are muted pastels and a lighter shade keeps the card looking
        like itself), so the tier outline reads while the card stays its own
        colour. A face that is already far enough from its border — almost every
        card — is returned untouched.
        """
        base = cls.COLORS.get(card, GRAY)
        border = Rarity.color(cls.rarity(card))
        if color_gap(base, border) >= cls.FACE_GAP:
            return base
        for factor in cls.FACE_SHADES:
            for direction in (1, -1):
                moved = shade(base, factor * direction)
                if color_gap(moved, border) >= cls.FACE_GAP:
                    return moved
        # Unreachable: a full white or black shade is far from every tier colour
        # (the loop's last factor), but never hand back a face that fights its
        # border.
        return WHITE if color_gap(WHITE, border) >= color_gap((0, 0, 0), border) else (0, 0, 0)


    @classmethod
    def adventurous(cls, card):
        """True when ``card`` is only obtainable in Adventure mode."""
        return card in cls.ADVENTUROUS

    @classmethod
    def obtainable(cls, card, endless=False):
        """True when an ENDLESS save's card pools may deal ``card``."""
        return not (endless and cls.adventurous(card))

    @classmethod
    def rarity_weight(cls, card):
        """The shop-frequency weight of the card's TIER (see Rarity.WEIGHTS).

        The tier is what the shop weighs and draws first; the card inside the
        tier is then drawn flat, so this is the tier's weight rather than the
        card's own odds (compare main.random_card_option_value).
        """
        return Rarity.weight(cls.rarity(card))


# =============================================================================
# MAGNITUDES: the one place every effect, scorer and card magnitude is set
# =============================================================================
# Every NUMBER an item rolls, pays or scales by is defined here and nowhere
# else. A reference anywhere in the codebase reads one of these tables; nothing
# re-types a magnitude. The price tables deliberately do NOT read them: a roll
# changes what an item DOES, never what it costs (see scorer_component_price).
#
#   Effect.MAGNITUDE      <- MAGNITUDES.EFFECTS     (bound below)
#   Scorer.DEFAULT_AMOUNT <- MAGNITUDES.SCORERS     (bound below)
#   Card.NAMED            <- MAGNITUDES.CARD_RATIOS (used by the table below)
class MAGNITUDES:
    # --- Effect magnitudes ---------------------------------------------------
    # The average each block rolls its own strength around (see
    # main.roll_effect_magnitude). On/off effects have no entry: Fragile,
    # Slippery, Zipper and Splitter either do their thing or don't. PORTAL's
    # entry is the distance its pair still reaches, in rows; GRAVITY's is the
    # seconds it redirects gravity; GROWING's and SHRINKING's are the factors
    # they multiply the marble's size by.
    EFFECTS: ClassVar[dict[int, float]] = {
        Effect.PISTON: 1500,        # px/s launch speed
        Effect.ACCELERATOR: 20000,  # px/s^2 of push along its arrow
        Effect.BLACK_HOLE: 3000,    # px/s^2 of pull at the edge of its range
        Effect.REPULSOR: 1500,      # px/s^2 of push at the edge of its range
        Effect.CONVEYOR: 300,       # px/s the belt carries a marble along at
        Effect.ROTATE: 900,         # deg/s the shape spins at
        Effect.BOUNCY: 100,         # % of the impact speed kept when bouncing
        # Seconds the marble is held against it (its FIRST magnitude: how fast
        # it is thrown back afterwards is STICKY_EJECT_FRACTION, below).
        Effect.STICKY: 0.4,
        # Seconds a GRAVITY block redirects the marble's gravity.
        Effect.GRAVITY: 1,
        # The factor a Growing/Shrinking block multiplies the marble's size by.
        Effect.GROWING: 2,
        Effect.SHRINKING: 0.5,
        # Rows apart a portal pair still reaches (user request: "add a
        # restriction to portals: they don't work if they are more than 10 rows
        # apart, where 10 is a magnitude"): a pair further apart than this is
        # inert, and the marble just passes through. It is a magnitude like any
        # other, so a pair rolls its own reach and a Strength widens it.
        Effect.PORTAL: 10,
        Effect.PHASE: 0.3,          # seconds of phasing a touch grants
        # px/s the cable car slides along its lane (100 x 20).
        Effect.GONDOLA: 2000,
        # The speed a Yeetus block chases the marble at, in px/s (user request:
        # "add an effect, "yeetus": when touched, moves towards the marble that
        # touched it at 200 px/s for 0.5 seconds, where 200 and 0.5 are its
        # magnitudes", with the speed later multiplied by 10). How long it
        # chases for is the effect's SECOND magnitude (see YEETUS_TIME, and
        # Effect.MAGNITUDES for the slot it is declared as).
        Effect.YEETUS: 2000,
    }

    # The seconds a Yeetus block chases the marble that touched it for (user
    # request: "... at 200 px/s for 0.5 seconds, where 200 and 0.5 are its
    # magnitudes"): the effect's second magnitude, declared as a slot of its own
    # (see Effect.MAGNITUDES) so a Strength aimed at the block moves the clock
    # with the speed.
    YEETUS_TIME = 0.5

    # The fraction of its ENTERING speed a Sticky block throws the marble back
    # at once the hold ends (user request: "make the 'sticky' effect hold the
    # marble for a certain amount of time (as it already does), and then eject
    # the marble at a certain fraction of its entering velocity in the direction
    # that it came in from, where the marble ejection speed is its second
    # magnitude apart from the amount of time the marble is held"). The hold
    # time is the effect's own magnitude (EFFECTS[Effect.STICKY]); this is its
    # SECOND magnitude, declared as a slot of its own (see Effect.MAGNITUDES and
    # effect_eject_key), so a Strength raises the hold AND the throw.
    STICKY_EJECT_FRACTION = 0.5

    # --- Scorer magnitudes ---------------------------------------------------
    # The average each item rolls its own amount around (see
    # main.roll_scorer_amount). A scorer that pays a FIXED reward rather than a
    # rolled amount (Quick, Random, Lucky, Glitch) has 0 here; its
    # magnitude is the matching constant further down this class. GILDED is a
    # rolled RATE rather than a fixed fraction (user request: "make 'gilded''s
    # proportion of converting 1/6 of chips into mult 0.2 instead, and make 0.2
    # its magnitude"), so its 0.2 is the average a Gilded block rolls around.
    SCORERS: ClassVar[dict[int, float]] = {
        Scorer.NONE: 0,
        Scorer.CHIPS_ADD: 30,
        Scorer.MULT_ADD: 4,
        Scorer.MULT_MUL: 1.5,  # xMult multiplies the multiplier by this
        Scorer.START: 0,
        Scorer.FINISH: 0,
        # Quick: mult per px/s of the marble's speed when it hits the block (user
        # request: "make the 'quick' scorer pay mult instead of chips,
        # proportional to the speed of the marble when it hits the block (ex.
        # +0.01 mult per px/s the marble is travelling when the marble hits it).
        # Make that proportion (ex. 0.01) that block's magnitude", then briefly
        # 0.1 a px/s, and back again: user request "scorers: quick: 0.01 mult
        # instead of 0.1"). It was the fixed 0.05 chips per px/s, written into
        # the payoff; the proportion is the block's own magnitude, exactly as
        # Voyager's rate is.
        Scorer.QUICK: 0.01,
        Scorer.CASH: 15,  # $15 per trigger
        Scorer.SHARP: 2,  # 2x mult per trigger
        Scorer.PARTS: 1,  # 1 component per trigger
        Scorer.SHREDS: 1,  # 1 unit; banks a shred point a trigger (RESOURCE_RATE)
        Scorer.RUBBLE: 1,  # 1 unit; banks a rubble point a trigger
        Scorer.RANDOM: 0,  # picks among fixed rewards; no single amount
        Scorer.EFFECTIVE: 0.4,  # +0.4 xMult for each effect its block has
        Scorer.FRESH: 1,  # 1 Reroll card per trigger
        Scorer.PICKY: 1,  # 1 unit; banks PICKY's half a structure point a trigger
        # mult per PIXEL the marble traveled before the touch (user request:
        # "voyager: 0.007 instead of 0.01")
        Scorer.VOYAGER: 0.007,
        Scorer.SATANIC: 6.66,  # multiplies the multiplier by 6.66 when touched
        Scorer.SUMMIT: 0.75,  # +0.75 mult per row above the lowest Start block
        Scorer.AIRBALL: 8,  # +8 mult per second of air time before the touch
        Scorer.SEED: 4,  # +4 mult per Seed block on the board
        Scorer.DRILL: 2,  # two Board Units after the run
        # Lucky: the two fixed rewards and the two chances are its own
        # magnitudes (see Scorer.MAGNITUDES), so there is no single amount to
        # roll.
        Scorer.LUCKY: 0,
        Scorer.ROOMY: 1,  # +1 chip per unlocked board unit (user request: "roomy: 1 instead of 2")
        Scorer.RALLY: 1,  # +1 mult per fresh touch before it
        # 1.0, not 1: the factor is multiplied by Strength (x1.5), and a WHOLE
        # number would round that to 2 (see components.scale_magnitude) instead
        # of the 1.5 the user asked for ("1.5 x 4 = 6 mult"). It prints as "1".
        Scorer.ECHO: 1.0,  # the FACTOR the copied scorer's magnitude is paid at
        Scorer.POWERLINE: 25,  # +25 chips per block in its row
        Scorer.FRONTIER: 3,  # +3 mult per locked unit / border orthogonally adjacent
        Scorer.GILDED: 0.2,  # 0.2 of the current chips as mult (a rolled rate)
        Scorer.BOMB: 1,  # blast radius in cells; detonates on touch, then destroyed
        Scorer.CLUSTER: 3,  # +3 mult per block orthogonally adjacent to it
        Scorer.COLOSSUS: 0.04,  # +0.04 xMult per px of radius above the base
        Scorer.UNDERTAKER: 30,  # +30 mult per block destroyed this run
        Scorer.DEBT: 60,  # 60 chips per trigger
        Scorer.PACKED: 1,  # 1 extra energy for the next roll per touch
        Scorer.WHISTLE: 1,  # 1 extra trigger per adjacent block, per touch
        # The enemy scorers have no magnitude: an enemy never pays the player
        # anything, so there is no amount to roll (an enemy's strength is its
        # HEALTH, split from the level's budget — see ENEMY_HP_SHARE).
        Scorer.ENEMY: 0,
        Scorer.COWARD: 0,
        Scorer.ARMOURED: 0,
        Scorer.MUNCHER: 0,
    }

    # --- Card magnitudes -----------------------------------------------------
    # What one card unit is worth before a card's ratio scales it. Declared
    # first because the ratios below are measured in these units (a card worth
    # +20 chips a unit has a ratio of 20/30).
    CHIPS_PER_UNIT = 30
    MULT_PER_UNIT = 4
    XMULT_PER_UNIT = 0.25
    # The chipper whole cards' own payoff, in chips a unit: the ratio below is
    # this over CHIPS_PER_UNIT, so the number is typed once.
    TRASH_CAN_CHIPS = 20  # Trash Can: +20 chips per item discarded this run
    # The rates a measured card pays per unit of its MEASURE, where the rate is
    # not a whole number of the standard bases (a chips card's is a fraction of
    # a chip a dollar — user requests: "make the painting card give 0.7 chips
    # per 1$ of board sell value instead of 3", and "Banker: 0.3 chips per $1
    # held, where 0.3 is its magnitude"). Every one is a magnitude like any
    # other: a Strength aimed at the card moves the rate (see
    # MAGNITUDES.CARD_RATIOS, which is built from these).
    BANKER_CHIPS = 0.3          # Banker: chips per $1 held
    PAINTING_CHIPS = 0.7        # Painting: chips per $1 of board sell value
    PILLAR_MULT = 2             # Pillar: mult per block in the fullest column
    WRECKING_BALL_MULT = 10     # Wrecking Ball: mult per fragile break
    ASTRONAUT_MULT = 2          # Astronaut: mult per check while a marble is pulled
    ASTRONAUT_CHECK_INTERVAL = 0.1  # Astronaut: seconds between checks
    # Intangible pays per second at the end of the run (user request: "reverse
    # the intangible card's values: 15 mult per second in a block, 0.5 mult per
    # second in a locked board unit"): the block rate is its ratio magnitude and
    # the locked rate its own `locked` magnitude (see Card.MAGNITUDES and
    # cards._apply_named_card).
    INTANGIBLE_MULT = 15
    INTANGIBLE_LOCKED_MULT = 0.5
    # The four newest whole cards' numbers, each read where its mechanic lives.
    BOUNTY_CASH = 12      # Bounty: cash for each foe a marble destroys
    BATTERY_ENERGY = 1    # Battery: run energy per copy (on top of MAX_ENERGY)
    BULK_ORDER_KEEP = 1   # Bulk Order: extra pack options each copy keeps
    # The ten cards that reach the systems the catalogue had nothing for. Every
    # one is read where its mechanic lives, so the card, its description and the
    # rule it changes all read one number.
    PROSPECTOR_SIZE_BONUS = 1   # Prospector: ball pack rungs a run's pack starts up
    DEALER_DRAWS = 1            # Dealer: extra items drawn each run
    CONTRACTOR_STRUCTURES = 1   # Contractor: structures a run lays out on top of its own
    MARBLE_BAG_COPIES = 2       # Marble Bag: marbles handed over at the start of a run
    ATTRITION_MULT = 4          # Attrition: mult per marble the run has spent
    TINKERER_FREE_USES = 1      # Tinkerer: tool uses a run that cost no energy
    WHOLESALER_DISCOUNT = 0.25  # Wholesaler: off the price of a pack size upgrade
    SHOPKEEPER_OFFERS = 2       # Shopkeeper: extra offers the shop counter deals
    SHOPKEEPER_REROLLS = 1      # Shopkeeper: free counter rerolls a run
    CONNOISSEUR_XMULT = 0.5     # Connoisseur: xMult per distinct marble rarity owned
    GOJO_MARBLE_MULTIPLIER = 2  # Satoru Gojo: every marble obtained is doubled
    # The One Die answers every reroll the player gains or loses, and pays for
    # the ones they hold. Three of its four numbers are the same rule read at
    # both ends, so they sit together (see Game._settle_one_die_gain /
    # _settle_one_die_loss and cards._apply_one_die).
    ONE_DIE_GAIN_COST = 2        # rerolls it takes back for every one gained
    ONE_DIE_LOSS_GAIN = 2        # rerolls it hands back for every one lost
    ONE_DIE_REROLL_CAP = 10      # the roll it pays while the player holds this many or fewer
    ONE_DIE_MULT_PER_REROLL = 1  # mult at the start of a run for each reroll held
    # The utility whole cards whose one number is a rule the game reads directly
    # (a price, a chance, a count of things). They are magnitudes like any other
    # — a Strength makes them bigger — so their numbers live here with the rest,
    # and config.py aliases the ones it used to own.
    MINESHAFT_PRICE_FACTOR = 0.6    # Mineshaft: board units cost this share of the base
    MARKET_SELL_FRACTION = 0.75     # Market: the share of a price a sale refunds
    CHALLENGER_FACTOR = 0.5         # Challenger: what a trial change/disable costs
    DOPPELGANGER_MARBLES = 1        # Doppelganger: extra marbles per Start block
    CONCERT_TRIGGERS = 1            # Concert: the extra score a qualifying block gets
    HOARD_OFFERS = 1                # Hoard: shop offers one copy holds in place
    THOUSAND_HANDED_ACTIONS = 1     # 1000-handed: actions fetched after a run
    PEDESTAL_BLOCKS = 3             # Pedestal: the first blocks that retrigger
    GARDEN_SEED_MULTIPLIER = 2      # Garden: what a Seed block's mult is multiplied by
    RIGGED_CASINO_ODDS = 3          # Rigged Casino: how much likelier each step is
    COMPOUND_CASH = 2               # Compound Interest: cash per INTEREST_PER held
    INTEREST_PER = 10               # ...and the block of cash it is paid on
    COUPON_MULTIPLIER = 0.75        # Coupon: multiplier on the trigger-limit upgrade cost
    FACTORY_FACTOR = 0.5            # Factory: the resource points a conversion needs
    # Brain Loop: the chance of a random action (user request: "for all fractions
    # that an item contains ..., convert that fraction into a decimal and make
    # that decimal a magnitude"). It was the fraction 1/3.
    BRAIN_LOOP_CHANCE = 0.33
    EARTHQUAKE_BONUS = 0.10         # Earthquake: how much higher every pack rolls
    # Joker: how much MORE height bonus every block gets per row it stands above
    # the Start block (user request: "make the 'joker' card have the 'legendary'
    # rarity and make it increase the buff per row above the start block that
    # blocks get (which starts at 0.04) by 0.02. for example, a block that
    # normally gives +4 mult that is placed 1 row above the start block will give
    # 4 * 1.04 = 4.16 mult, but with 1 joker card, it will give
    # 4 * (1 + 0.04 + 0.02) = 4.24 mult instead"). The 0.04 itself is
    # config.HEIGHT_MAGNITUDE_MULTIPLIER, which the game keeps its own copy of
    # (see Game.height_factor).
    JOKER_HEIGHT_BONUS = 0.02
    # Swashbuckler: the share of the card area's sell value it turns into mult at
    # the start of every run (user request: "for all fractions that an item
    # contains (ex. swashbuckler converts 1/5 of the sum of cards' sell values
    # into mult), convert that fraction into a decimal and make that decimal a
    # magnitude (ex. convert 1/5 to 0.2 and make 0.2 swashbuckler's magnitude)").
    # It was the fraction 1/5, written into the card's measured RATIO; the 0.2
    # it pays per dollar is the card's magnitude now.
    SWASHBUCKLER_FRACTION = 0.2
    # Explorer: the mult one board unit is worth the FIRST time any marble
    # enters it during a roll (user request: "Make the 'explorer' card give +0.2
    # mult when any marble visits a board unit that no marble has been in for
    # that roll, where 0.2 is a magnitude"). Paid on the spot as the unit is
    # entered (see Game._note_visited_cell / _pay_explorer_visits), not at the
    # end of the run.
    EXPLORER_MULT = 0.2
    # Showman: the share of a shop counter's offers, and of a pack's options,
    # that are not rolled but replaced with a copy of a random item the player
    # owns (user request: "Make the 'showman' card do the following: 1 in 10
    # shop or pack options are replaced with a random item you own" — see
    # Shop._showman_option). The card's own magnitude now (user request: "for
    # showman, instead of 1 in 10, make it 0.1 and make 0.1 its magnitude").
    SHOWMAN_CHANCE = 0.1
    # Watch: the factor a run's TIME penalty is multiplied by (user request:
    # "make watch's magnitude 0.2 (that is, time penalties are multiplied by
    # 0.2)"). Smaller is better — see ItemMagnitude.inverse.
    WATCH_TIME_PENALTY = 0.2
    # The share of the penalty Watch used to take away, kept as the alias old
    # callers knew: 1 - 0.2 = 0.8.
    WATCH_TIME_PENALTY_CUT = 1 - WATCH_TIME_PENALTY
    # Infinity: the factor value where its straight line meets the usual
    # distance/uniqueness curve (see rolling.infinity_factor). Smaller is
    # better (a lower anchor makes the line steeper), so it is inverse too.
    INFINITY_ANCHOR = 0.75
    # Blunt Instrument: the share of its chips and mult a marble loses when it
    # blows on a foe; 0.1 means it keeps 0.9x of each (user request: "make it
    # lose 0.1x of each (that is, multiply each chips and mult by 0.9), where
    # 0.1 is its magnitude"). Smaller is better — inverse.
    BLUNT_INSTRUMENT_LOSS = 0.1
    # Procrastination: the seconds it rewinds each time it fires.
    PROCRASTINATION_REWIND_SECONDS = 1.0
    # Director's Cut: the seconds after a roll starts before it teleports every
    # marble to the nearest finish.
    DIRECTORS_CUT_SECONDS = 1.0
    # Compulsive Gambler: the Reroll cards it deals per point of energy.
    COMPULSIVE_GAMBLER_REROLLS = 1

    # The Cozy card's gate: it pays while this many board units or fewer are
    # unlocked (see cards._named_card_units).
    COZY_UNLOCKED_UNITS = COZY_BOARD_UNIT_LIMIT
    # The measured whole cards' per-unit ratio. Each card fires once per run (or
    # once per fragile break) and pays a fixed amount, built by
    # components.magnitude_payoff(scorer, ratio, units): the standard bases above
    # (+30 chips / +4 mult / +0.25 xMult per unit) scaled by the ratio, times the
    # per-run number ``measure`` names (see cards._named_card_units). A whole
    # card has no scorer half to roll, so ``units`` is all that varies:
    # Plane's 0.5 is +15 chips an air second, Pillar's 0.5 is +2 mult a column
    # block, Banker's 0.01 is +0.3 chips per $1 held, Ripped Card's 4.0 is
    # +120 chips, Cozy's 3.0 is +90 chips, Painting's 0.0233 is +0.7 chips a
    # dollar of board sell value, Synthesizer's 0.75 is +3 mult a card, Island's
    # 0.5 is +0.125 xMult a group (1 + 0.25 x 0.5 x groups) and Intangible's
    # 3.75 is +15 mult a block second. A match-group card has no ratio here: it
    # pays one standard unit per matching collision and carries its scorer's
    # rolled magnitude instead.
    CARD_RATIOS: ClassVar[dict[int, float]] = {
        Card.PLANE: 0.5,
        Card.PILLAR: PILLAR_MULT / MULT_PER_UNIT,
        Card.BANKER: BANKER_CHIPS / CHIPS_PER_UNIT,
        Card.WRECKING_BALL: WRECKING_BALL_MULT / MULT_PER_UNIT,
        Card.SKATER: 0.8,
        Card.GLITCH: 1.0,
        Card.RIPPED_CARD: 4.0,
        Card.COZY: 3.0,
        Card.PAINTING: PAINTING_CHIPS / CHIPS_PER_UNIT,
        Card.SYNTHESIZER: 0.75,
        Card.ISLAND: 0.5,
        Card.FOUNTAIN: 1.0,
        Card.INTANGIBLE: INTANGIBLE_MULT / MULT_PER_UNIT,
        Card.STENCIL: 4.0,
        Card.CLAUSTROPHOBIA: 0.75,
        Card.MATRIX: 1.5,
        Card.TRASH_CAN: TRASH_CAN_CHIPS / CHIPS_PER_UNIT,
        # The two measured cards among the ten: Attrition pays ATTRITION_MULT a
        # marble spent, and Connoisseur CONNOISSEUR_XMULT a rarity owned.
        Card.ATTRITION: ATTRITION_MULT / MULT_PER_UNIT,
        Card.CONNOISSEUR: CONNOISSEUR_XMULT / XMULT_PER_UNIT,
    }

    # --- Passive item magnitudes ---------------------------------------------
    # An UNPLAYABLE item's payoff, in the currency its scorer names: Concrete
    # adds this many chips at the start of every run (see Passive.PAYOFFS).
    CONCRETE_CHIPS = 30

    # --- Tool magnitudes -----------------------------------------------------
    # The stacks of FORGOTTEN one shot of vodka pours into a card (see
    # Tool.MODIFIES and components.Modifier).
    VODKA_FORGOTTEN = 3

    # --- Action magnitudes ---------------------------------------------------
    # The one number an ACTION can carry is its own strength. The Lantern's is
    # the items it draws (see Game._action_lantern), so it is what an upgrade
    # doubles and what a golem doubles again: two Lanterns combined draw twice
    # as many items as one (see Structure.GOLEM).
    #
    # The classic actions carry the numbers their rules already used, so an
    # upgrade, a fold or a Strength raises the v2 behaviour along with the v1.
    DEATH_SELL_MULTIPLIER = 1.5
    RECOGNITION_PRICE_FACTOR = 0.5
    DEJA_VU_TRIGGERS = 1
    ANOINTMENT_EFFECTS = 2
    STRENGTH_FACTOR = 1.5
    SPIRIT_RUNS = 2
    EXPANSION_BOARD_UNITS = 4
    BRAINSTORM_REROLLS = 2
    MASS_PRODUCTION_FACTOR = 3.0
    MASS_PRODUCTION_FOREVER_FACTOR = 2.0
    GRACE_XMULT = 1.0
    FORESIGHT_DRAWS = 1
    LANTERN_DRAWS = 2
    # The three energy-costing actions carry the same kind of number: the cards
    # Eyeball draws out of the deck (the player picks which), and the packs Deep
    # Pockets creates — which is also the structures it destroys — so a golem
    # doubles what one use gives.
    EYEBALL_DRAWS = 1
    DEEP_POCKETS_PACKS = 1
    # The Nasty Cocktail's energy an use, for each modifier on the card (see
    # Game._action_nasty_cocktail). User request: "make the 'nasty cocktail' card
    # give 2 energy per modifier instead of 1."
    COCKTAIL_ENERGY_PER_MODIFIER = 2
    # The Reroll's: the cards it draws out of the deck after it has turned the
    # selected structure into another one (see Game._action_reroll), so a golem
    # doubles the draw with the rest of the card.
    REROLL_DRAWS = 1
    # The Dynamite's: the locked board squares one blast opens (user request:
    # "unlock 10 random board squares"). A golem-folded Dynamite opens twice as
    # many (see Game._action_dynamite).
    DYNAMITE_SQUARES = 10
    # The Horseshoe's: the items it draws ON TOP of the hand it threw back (user
    # request: "draw the same number plus 3 new items"), so a golem-folded one
    # draws two more than it threw away (see Game._action_horseshoe).
    HORSESHOE_EXTRA_DRAWS = 3
    # The two actions that used to widen an AREA (a card slot, an action slot)
    # now hand over a permanent RUN bonus instead — one because cards are
    # unlimited (see Game.max_cards) and one because a wider hand is the better
    # gift. Inaction's is the run energy its every INACTION_USES_PER_ENERGY use
    # buys (Game.max_energy reads it). Foresight's extra item per run lives in
    # config.FORESIGHT_EXTRA_DRAWS: it is banked per use rather than rolled.
    INACTION_ENERGY = 0.5
    # The Recycling's: the items it draws out of the deck after it has put the
    # selected item back (user request: "draw 2 items"), so a golem-folded one
    # draws two more (see Game._action_recycling).
    RECYCLING_DRAWS = 2
    # The Stormcloud's: the random structures it tears down after opening the one
    # it was aimed at (user request: "destroy 1 random structure"), so a
    # golem-folded one brings down two (see Game._action_stormcloud). Its v2 tears
    # nothing down at all, which is why a plain upgrade leaves this number alone
    # (see Action.upgraded_amount).
    STORMCLOUD_DESTROYS = 1
    # The Floor plans': the BLOCKS it draws out of the deck (user request: "draw
    # 5 blocks"), so a golem-folded one draws ten (see Game._action_floor_plans).
    FLOOR_PLANS_BLOCKS = 5
    # The Jug of Infinite Liquids': the items it draws FOR EACH ONE it threw back
    # into the deck (user request: "Draw items equal to twice the number of items
    # discarded"), so a golem-folded one draws four of each (see
    # Game._action_jug_of_infinite_liquids). Its uses are a separate number (see
    # Action.EXHAUST).
    JUG_DRAWS_PER_DISCARD = 2
    # The Multicard's three figures, shared by its text and its handler: the
    # card it draws out of the deck for the one it put back, the energy a use
    # hands back, and how many faces its chance to learn a verb has (1 in 3 —
    # user request: "1/3 chance to gain 'break', 'fix', 'reveal', or 'dig'").
    # None of them is the card's own MAGNITUDE: it carries none, so it is a
    # one-version card (see Action.can_upgrade) whose strength is the verbs it
    # grows rather than a number.
    MULTICARD_DRAWS = 1
    MULTICARD_ENERGY = 1
    # The chance a stolen verb is won, as a DECIMAL magnitude (user request:
    # "for all fractions that an item contains ..., convert that fraction into
    # a decimal and make that decimal a magnitude"): it was the count 3 that
    # the line read back as "1 in 3".
    MULTICARD_VERB_CHANCE = 0.33
    # Lightning in a Bottle's: the energy it hands back after opening a door —
    # and, because the card says "draw cards equal to the amount of energy this
    # card gives you", also the cards it draws (see
    # Game._action_lightning_in_a_bottle). So a golem-folded one gives (and
    # draws) 8, and the catalogue line reads the number out of here.
    LIGHTNING_ENERGY = 4
    # DeepSeek's: how much cheaper a use the card it lands on becomes (user
    # request: "make target card cost 1 less energy"), carried as that many
    # stacks of Modifier.DISCOUNT (see item_energy_cost).
    DEEPSEEK_DISCOUNT = 1
    # The six +buff cards' figures: what ONE stack of the grafted payoff is worth
    # (user request: "'+mult': ... '+4 mult'. '+chips': ... '+30 chips'"), and the
    # stacks one use pours — the card's own MAGNITUDE, so a golem-folded or
    # upgraded one pours two (see Game._action_buff).
    BUFF_CHIPS = 30
    BUFF_MULT = 4
    BUFF_STACKS = 1
    # The three payoffs that COMPLETE the family (user request: "finish the
    # payoff family. These are +xMult, +reroll, and +cash"), one figure per unit
    # a run can pay in: a slice of the multiplier, a Reroll card, and cash. Each
    # is what ONE stack (one graft) is worth, so the stacks a card pours scale it
    # like the two above.
    BUFF_XMULT = 0.25     # +xMult: the multiplier, times 1.25 a stack
    BUFF_REROLL = 1       # +Reroll: one Reroll card a stack, every run
    # +Cash: dollars at the end of every run, a stack (user request: "make the
    # +cash action and modifier give the chosen item 20 cash instead of 2").
    BUFF_CASH = 20


    # --- Fixed scorer rewards ------------------------------------------------
    # The scorers that pick among fixed payoffs rather than a rolled amount
    # (their SCORERS entry is 0). Both the block version (main.py) and the card
    # version (cards.py) of each read these.
    # Quick no longer has a fixed rate here: the mult it pays per px/s of the
    # marble's speed IS its magnitude (user request: "make the 'quick' scorer pay
    # mult instead of chips, proportional to the speed of the marble when it hits
    # the block (ex. +0.01 mult per px/s the marble is travelling when the marble
    # hits it). Make that proportion (ex. 0.01) that block's magnitude"), so it
    # lives in MAGNITUDES.SCORERS with every other rolled amount, and the payoff
    # reads the block's own amount (see Game._apply_block_score_effect).
    # Random: one of three fixed rewards, and all three are the scorer's OWN
    # magnitudes (user request: "make the "random" scorer's +35 chips, 5 mult or
    # +0.3 xmult all magnitudes of that scorer" — see Scorer.MAGNITUDES), so a
    # Strength aimed at a Random block raises whichever of them it rolled.
    RANDOM_CHIPS = 35
    RANDOM_MULT = 5
    RANDOM_XMULT = 0.3
    # Lucky: a 0.33 chance of LUCKY_MULT mult ... (user request: "make the
    # scorer, 'lucky', give 20 mult instead of 130 chips. make its 20 mult, 40
    # cash, and its 0.33/0.11 chance of each, respectively, all part of that
    # scorer's magnitude" — all four numbers are slots of the scorer, see
    # Scorer.MAGNITUDES)
    LUCKY_MULT = 20
    LUCKY_CASH = 40  # ... and a 0.11 chance of this much cash
    # ...and the two chances themselves, as DECIMAL magnitudes (user request:
    # "for all fractions that an item contains ..., convert that fraction into
    # a decimal and make that decimal a magnitude"): they were 1/3 and 1/9,
    # written into the roll.
    LUCKY_MULT_CHANCE = 0.33
    LUCKY_CASH_CHANCE = 0.11
    # Sharp: the chance a Sharp block (or card) is destroyed when the player
    # moves on from a run — the fraction 1/4 as a decimal magnitude, read off
    # the scorer (see Scorer.MAGNITUDES and Game._finish_run).
    SHARP_BREAK_CHANCE = 0.25
    GLITCH_MAX_UNITS = 6.0  # Glitch: a random 0..this many units

    # --- Fixed whole-card payoffs --------------------------------------------
    # Cards whose payoff is one fixed number, read where their mechanic lives.
    GATE_PASS_CHIPS = 30  # Gate: per pass through a lock whose key was collected
    ESSENCE_RUN_CASH = 50  # Essence: at the end of every run
    TESSERACT_REROLL_XMULT = 0.1  # Tesseract: permanent xMult per shop reroll
    INFERNO_EXPONENT_BONUS = 0.07  # Inferno: added to the total-score exponent
    ODYSSEY_SELL_MULTIPLIER = 7.0  # Odyssey: multiple of a banked item's sell price
    # Smelly Socks pays BOTH of these at the start of every run (see
    # cards._apply_smelly_socks), and charges for it by handing a card drawn
    # with it back to the deck.
    SMELLY_SOCKS_CHIPS = 30
    SMELLY_SOCKS_MULT = 4
    # The Conquistador whole card hands over this many Board Units after every
    # run (user request: "make conquistador give 4x board square when used").
    # The Drill scorer's own magnitude (SCORERS[Scorer.DRILL] = 2) is the number
    # of units it gives per trigger, so its "2x board square" needs no row here.
    BOARD_UNITS_PER_CONQUISTADOR = 4

    # --- Structure rewards that are not items --------------------------------
    # The doors that pay in something other than a pack (see Structure.RESULTS):
    # the currency, cash or board each one hands over. The ranges are drawn
    # between on every opening, so a door is worth roughly the same whenever it
    # is opened without ever being exactly the same (user request: "Make dice
    # tower give 3-4 rerolls and survey stone give 5-10 board units" — the
    # survey stone now OPENS those squares itself, user request: "Make the
    # 'survey stone' structure unlock random board squares off the frontier, on
    # the spot").
    DICE_TOWER_REROLLS_MIN = 3
    DICE_TOWER_REROLLS_MAX = 4
    SURVEY_STONE_SQUARES_MIN = 5
    SURVEY_STONE_SQUARES_MAX = 10
    CHEST_CASH_MIN = 20
    CHEST_CASH_MAX = 30
    # What the Wishing Well asks for before it pays (see Structure.COSTS).
    WISHING_WELL_COST = 25
    # How many marble strikes ONE ROLL must land on a Bellows (see
    # Structure.MARBLE_OPENS and Game._refill_marble_strikes).
    BELLOWS_STRIKES = 3
    # What one BOARD UNIT is worth, in cash: the price the top bar's button
    # charges for one (config.BOARD_UNIT_PRICE — repeated here because this
    # module prices things without importing the game's own tunables, and a test
    # keeps the two in step). What a SURVEY STONE's squares are worth (see
    # Structure.worth) is this many Board Units.
    BOARD_UNIT_WORTH = 7
    # What a BALL or MARBLE PACK is worth, in cash. Marbles are dealt by a ball
    # pack the run hands over for free (see Game._place_ball_pack) and carry no
    # price of their own, so this is the one number that prices them — used by
    # the Spring (a ball pack is its whole reward) and so by what a SPRING is
    # worth when the player sells one (see Structure.worth).
    MARBLE_PACK_WORTH = 22


# Bind the two average tables back onto the classes they describe, so every
# existing Effect.MAGNITUDE / Scorer.DEFAULT_AMOUNT read comes from the single
# section above.
Effect.MAGNITUDE = MAGNITUDES.EFFECTS
Scorer.DEFAULT_AMOUNT = MAGNITUDES.SCORERS


# The measured whole cards' effects: id -> (phase, scorer, ratio, measure).
#   phase   "start"  -> cards.apply_cards, at the start of every run
#           "end"    -> cards.apply_cards_on_finish, once the run is over
#           "fragile"-> cards.on_fragile_broken, each fragile break
# The ratio is the card's own magnitude and comes from MAGNITUDES.CARD_RATIOS;
# nothing here re-types it.
Card.NAMED = {
    # Joker is not measured here: it pays no run-scoped total at all. It raises
    # the height bonus every block gets per row above the Start (user request:
    # "make the 'joker' card have the 'legendary' rarity and make it increase the
    # buff per row above the start block that blocks get (which starts at 0.04)
    # by 0.02"), which is a rule the game reads while it stands on the board (see
    # Game.height_factor) rather than a payoff paid at the start of a run.
    # EXPLORER is not measured here either: its rule fires DURING a roll, the moment a
    # marble enters a unit the roll has not seen yet (see
    # MAGNITUDES.EXPLORER_MULT and Game._note_visited_cell), rather than paying
    # a run-scoped total at the start or the end.
# ASTRONAUT is not measured here either: it pays during a roll every 0.1s
# while a marble was pulled by a black hole (see Game._check_astronaut).
    Card.PLANE: ("end", Scorer.CHIPS_ADD,
                 MAGNITUDES.CARD_RATIOS[Card.PLANE], "air_time"),
    Card.PILLAR: ("start", Scorer.MULT_ADD,
                  MAGNITUDES.CARD_RATIOS[Card.PILLAR], "fullest_column"),
    Card.BANKER: ("start", Scorer.CHIPS_ADD,
                  MAGNITUDES.CARD_RATIOS[Card.BANKER], "cash_held"),
    Card.WRECKING_BALL: ("fragile", Scorer.MULT_ADD,
                         MAGNITUDES.CARD_RATIOS[Card.WRECKING_BALL],
                         "fragile_breaks"),
    Card.SKATER: ("end", Scorer.MULT_MUL,
                  MAGNITUDES.CARD_RATIOS[Card.SKATER], "slippery"),
    Card.GLITCH: ("start", Scorer.MULT_ADD,
                  MAGNITUDES.CARD_RATIOS[Card.GLITCH], "random"),
    Card.RIPPED_CARD: ("start", Scorer.CHIPS_ADD,
                       MAGNITUDES.CARD_RATIOS[Card.RIPPED_CARD], "few_blocks"),
    Card.COZY: ("start", Scorer.CHIPS_ADD,
                MAGNITUDES.CARD_RATIOS[Card.COZY], "cozy"),
    Card.PAINTING: ("start", Scorer.CHIPS_ADD,
                    MAGNITUDES.CARD_RATIOS[Card.PAINTING], "painting"),
    Card.SYNTHESIZER: ("start", Scorer.MULT_ADD,
                       MAGNITUDES.CARD_RATIOS[Card.SYNTHESIZER], "synthesizer"),
    # Island is an xMult card, and xMult is a run-end calculation: it pays with
    # the other end cards rather than at the start of the run.
    Card.ISLAND: ("end", Scorer.MULT_MUL,
                  MAGNITUDES.CARD_RATIOS[Card.ISLAND], "island"),
    # The first card here that was never a named condition: its ratio is exactly
    # 1.0, which is what makes one unit +0.25 xMult.
    Card.FOUNTAIN: ("end", Scorer.MULT_MUL,
                    MAGNITUDES.CARD_RATIOS[Card.FOUNTAIN], "pipe_streak"),
    # Intangible pays +15 mult a block second (ratio 3.75 x 4) and its own
    # locked-unit rate (the card's second magnitude, 0.5 mult a second); the
    # block measure and the locked magnitude are both read by
    # cards._apply_named_card.
    Card.INTANGIBLE: ("end", Scorer.MULT_ADD,
                      MAGNITUDES.CARD_RATIOS[Card.INTANGIBLE], "inside_time"),
    # Swashbuckler is NOT here: the fraction of the card area's sell value it
    # turns into mult is the card's own magnitude now
    # (MAGNITUDES.SWASHBUCKLER_FRACTION, Card.MAGNITUDES), paid by
    # cards._apply_swashbuckler.
    # Stencil is an xMult card, and an xMult a card pays is the RUN's own
    # calculation: it is measured and banked with the other end cards rather
    # than at the start of the run (user request: "make all unplayable cards
    # that give xmult apply their xmult at the end of the run").
    Card.STENCIL: ("end", Scorer.MULT_MUL,
                   MAGNITUDES.CARD_RATIOS[Card.STENCIL], "stencil_slots"),
    Card.CLAUSTROPHOBIA: ("start", Scorer.MULT_ADD,
                          MAGNITUDES.CARD_RATIOS[Card.CLAUSTROPHOBIA],
                          "plain_rects"),
    # Matrix is Intangible's locked-unit clause on its own, paying chips: ratio
    # 1.5 x 30 = the +45 chips a second the card asks for, counting only the
    # seconds the marble was NOT phasing (see Game._count_locked_no_phase_time).
    Card.MATRIX: ("end", Scorer.CHIPS_ADD,
                  MAGNITUDES.CARD_RATIOS[Card.MATRIX], "inside_locked_no_phase"),
    # Trash Can pays its own magnitude a unit for what the run discarded, read
    # at the end because discards happen all run long (see Game._discard_to_deck).
    Card.TRASH_CAN: ("end", Scorer.CHIPS_ADD,
                     MAGNITUDES.CARD_RATIOS[Card.TRASH_CAN], "items_discarded"),
    # Attrition pays mult for the marbles the run has BURNED (see
    # Game.roll_marbles_spent), read at the end because a run spends them one at
    # a time as it rolls.
    Card.ATTRITION: ("end", Scorer.MULT_ADD,
                     MAGNITUDES.CARD_RATIOS[Card.ATTRITION], "marbles_spent"),
    # Connoisseur pays xMult for the rarity tiers the player's marbles cover
    # (see cards.marble_rarity_count): a build that collects one marble of every
    # tier multiplies the run the way Stencil's empty card area does, but out of
    # the marble box instead of a card slot — and, like Stencil's, at the END of
    # the run (user request: "make all unplayable cards that give xmult apply
    # their xmult at the end of the run").
    Card.CONNOISSEUR: ("end", Scorer.MULT_MUL,
                       MAGNITUDES.CARD_RATIOS[Card.CONNOISSEUR],
                       "marble_rarities"),
}

# Explorer states its number from the one place it lives too: the description is
# a magnitude read back, so the card's face and the code that pays it can never
# drift apart (user request: "Make the 'explorer' card give +0.2 mult when any
# marble visits a board unit that no marble has been in for that roll, where 0.2
# is a magnitude").
Card.DESCRIPTIONS[Card.EXPLORER] = (
    f"Adds {MAGNITUDES.EXPLORER_MULT:g} mult each time any marble enters a board "
    f"unit no marble has been in yet this roll")

# Swashbuckler and Brain Loop state their numbers the same way, because the
# fraction each of them used to state is its magnitude now (user request: "for
# all fractions that an item contains (ex. swashbuckler converts 1/5 of the sum
# of cards' sell values into mult), convert that fraction into a decimal and make
# that decimal a magnitude (ex. convert 1/5 to 0.2 and make 0.2 swashbuckler's
# magnitude)"): 0.2 of the card area's sell value, and a 0.33 chance of an action.
Card.DESCRIPTIONS[Card.SWASHBUCKLER] = (
    f"Adds mult at the start of the level equal to "
    f"{MAGNITUDES.SWASHBUCKLER_FRACTION:g} of the total sell price of your cards")
Card.DESCRIPTIONS[Card.BRAIN_LOOP] = (
    f"Gives a {MAGNITUDES.BRAIN_LOOP_CHANCE:g} chance of a random tool each "
    f"time a marble collides with a sticky block")

# Joker's line states its own number the same way: the extra height bonus it
# gives every block per row above the Start (user request: "make the 'joker'
# card have the 'legendary' rarity and make it increase the buff per row above
# the start block that blocks get (which starts at 0.04) by 0.02").
Card.DESCRIPTIONS[Card.JOKER] = (
    f"Blocks get {MAGNITUDES.JOKER_HEIGHT_BONUS:g} more per row above the "
    f"Start block")

# Showman's line states its odds from the one place they live, exactly as
# Explorer's states its mult: the chance is MAGNITUDES.SHOWMAN_CHANCE and the
# card reads it back as 0.1 (user request: "for showman, instead of 1 in 10,
# make it 0.1 and make 0.1 its magnitude: 0.1 shop options are replaced with a
# random item you own").
Card.DESCRIPTIONS[Card.SHOWMAN] = (
    f"{MAGNITUDES.SHOWMAN_CHANCE:g} shop or pack options are replaced with a "
    f"copy of a random item you own")

# Watch's line states its magnitude from the one place it lives (user request:
# "make watch's magnitude 0.2 (that is, time penalties are multiplied by
# 0.2)").
Card.DESCRIPTIONS[Card.WATCH] = (
    f"The level's time penalties are multiplied by "
    f"{MAGNITUDES.WATCH_TIME_PENALTY:g}")

# Infinity's line states the anchor its straight lines meet the usual curve at
# (user request: "make infinity's magnitude 0.75").
Card.DESCRIPTIONS[Card.INFINITY] = (
    f"Distance and uniqueness rise in straight lines instead of levelling off, "
    f"meeting the usual curve at {MAGNITUDES.INFINITY_ANCHOR:g}")

# Procrastination's line states the seconds it rewinds (user request: "make
# procrastination's magnitude 1 (for 1 second rewinded)").
Card.DESCRIPTIONS[Card.PROCRASTINATION] = (
    f"Rewinds the roll {MAGNITUDES.PROCRASTINATION_REWIND_SECONDS:g} second "
    f"each time it finishes, refilling every trigger — one rewind per copy")

# Director's Cut states its delay from its own magnitude too: the seconds a
# roll runs before every marble is teleported to the nearest finish.
Card.DESCRIPTIONS[Card.DIRECTORS_CUT] = (
    f"Teleports all marbles to the nearest finish "
    f"{MAGNITUDES.DIRECTORS_CUT_SECONDS:g} second after starting the roll")

# Trash Can's catalogue line is generated from its magnitude, exactly as the
# Lantern's is from its own: the per-item chip count is typed once, in
# MAGNITUDES.TRASH_CAN_CHIPS, and this reads it back (the same arithmetic
# magnitude_payoff uses for a chips card).
Card.DESCRIPTIONS[Card.TRASH_CAN] = (
    f"Adds {int(MAGNITUDES.CHIPS_PER_UNIT * MAGNITUDES.CARD_RATIOS[Card.TRASH_CAN] + 0.5)} "
    f"chips at the end of the level for each item you discarded this level")

# Smelly Socks states both of its numbers from the one place they live too: the
# chip bonus, the mult bonus, and what it charges for them.
Card.DESCRIPTIONS[Card.SMELLY_SOCKS] = (
    f"Adds {MAGNITUDES.SMELLY_SOCKS_CHIPS:g} chips and "
    f"{MAGNITUDES.SMELLY_SOCKS_MULT:g} mult at the start of the level, but a "
    f"random card drawn with it is discarded back into the deck (unplayable)")

# The four newest whole cards state their own numbers from the one place they
# live, exactly as Trash Can and Smelly Socks do: how much a foe is worth, how
# much energy a Battery holds, and how many extra options a pack keeps.
Card.DESCRIPTIONS[Card.BOUNTY] = (
    f"Gives ${MAGNITUDES.BOUNTY_CASH:g} for every foe your marble destroys")
Card.DESCRIPTIONS[Card.BLUNT_INSTRUMENT] = (
    f"A marble's blow on a foe makes it lose "
    f"{MAGNITUDES.BLUNT_INSTRUMENT_LOSS:g}x of its chips and mult instead of "
    f"being halved")
Card.DESCRIPTIONS[Card.BATTERY] = (
    f"Gives +{MAGNITUDES.BATTERY_ENERGY:g} energy each level "
    f"({MAGNITUDES.BATTERY_ENERGY:g} per copy)")
Card.DESCRIPTIONS[Card.BULK_ORDER] = (
    f"Packs you open keep {MAGNITUDES.BULK_ORDER_KEEP:g} more option "
    f"({MAGNITUDES.BULK_ORDER_KEEP:g} per copy)")


def _plural(amount, word, plural=None):
    """``amount`` with ``word``, singular when the amount is exactly one."""
    return f"{amount:g} {word if amount == 1 else (plural or word + 's')}"


def _number_word(amount):
    """``amount`` as a word when it is one, and as digits otherwise."""
    return "one" if amount == 1 else f"{amount:g}"


# The ten new cards state their own numbers from MAGNITUDES too, so a card's
# line and the rule it changes can never disagree (Anchor, which has no number,
# is the one written into the table above).
Card.DESCRIPTIONS[Card.PROSPECTOR] = (
    f"The ball pack a level deals is "
    f"{_number_word(MAGNITUDES.PROSPECTOR_SIZE_BONUS)} "
    f"size{'' if MAGNITUDES.PROSPECTOR_SIZE_BONUS == 1 else 's'} bigger — "
    f"{MAGNITUDES.PROSPECTOR_SIZE_BONUS:g} "
    f"size{'' if MAGNITUDES.PROSPECTOR_SIZE_BONUS == 1 else 's'}")
Card.DESCRIPTIONS[Card.GARDEN] = (
    f"Seed blocks give "
    f"+{MAGNITUDES.SCORERS[Scorer.SEED] * MAGNITUDES.GARDEN_SEED_MULTIPLIER:g} "
    f"mult per seed on the board instead of "
    f"+{MAGNITUDES.SCORERS[Scorer.SEED]:g} — "
    f"x{MAGNITUDES.GARDEN_SEED_MULTIPLIER:g} seed payout")
Card.DESCRIPTIONS[Card.COMPOUND_INTEREST] = (
    f"Multiplies the interest on your cash by {MAGNITUDES.COMPOUND_CASH:g}: "
    f"${MAGNITUDES.COMPOUND_CASH:g} for every $10 you hold at the end of a level")
Card.DESCRIPTIONS[Card.THOUSAND_HANDED] = (
    f"Creates {MAGNITUDES.THOUSAND_HANDED_ACTIONS:g} random "
    f"tool{'' if MAGNITUDES.THOUSAND_HANDED_ACTIONS == 1 else 's'} after "
    f"every level")
Card.DESCRIPTIONS[Card.HOARD] = (
    f"Middle-click one of your items to hoard it for the level: it cannot be "
    f"destroyed or discarded — {MAGNITUDES.HOARD_OFFERS:g} per copy")
Card.DESCRIPTIONS[Card.ODYSSEY] = (
    f"Press G to put a selected item away for a level; it returns with "
    f"x{MAGNITUDES.ODYSSEY_SELL_MULTIPLIER:g} its sell price in cash "
    f"(one per copy)")
Card.DESCRIPTIONS[Card.DEALER] = (
    f"Draws {_plural(MAGNITUDES.DEALER_DRAWS, 'more item')} each roll")
Card.DESCRIPTIONS[Card.CONTRACTOR] = (
    f"Every level lays out {_plural(MAGNITUDES.CONTRACTOR_STRUCTURES, 'more structure')}")
Card.DESCRIPTIONS[Card.MARBLE_BAG] = (
    f"Start each level with {_plural(MAGNITUDES.MARBLE_BAG_COPIES, 'extra marble')} "
    f"of the rarest type you own")
Card.DESCRIPTIONS[Card.ATTRITION] = (
    f"Adds {MAGNITUDES.ATTRITION_MULT:g} mult at the end of the level for each "
    f"marble the level has spent")
Card.DESCRIPTIONS[Card.MINESHAFT] = (
    f"Board units cost {MAGNITUDES.MINESHAFT_PRICE_FACTOR:g} of their "
    f"original price")
Card.DESCRIPTIONS[Card.DOPPELGANGER] = (
    f"Each Start block releases "
    f"{_plural(MAGNITUDES.DOPPELGANGER_MARBLES, 'extra marble')}")

# The six measured cards whose rates are not a whole number of the standard
# bases state them from MAGNITUDES as well, so the line, the payoff and the
# magnitude slot can never disagree (user requests: "make the painting card give
# 0.7 chips per 1$ of board sell value instead of 3", "reverse the intangible
# card's values: 15 mult per second in a block, 0.5 mult per second in a locked
# board unit", "Banker: 0.3 chips per $1 held, where 0.3 is its magnitude",
# "attrition: +4 mult per marble spent instead of +2", "Pillar: +2 mult instead
# of +1", "wrecking ball: +10 mult instead of +3", "astronaut: +20 instead of
# +4").
Card.DESCRIPTIONS[Card.ASTRONAUT] = (
    f"Adds {MAGNITUDES.ASTRONAUT_MULT:g} mult if, in the last "
    f"{MAGNITUDES.ASTRONAUT_CHECK_INTERVAL:g}s, any marble was pulled by a "
    f"black hole (checks every {MAGNITUDES.ASTRONAUT_CHECK_INTERVAL:g}s)")
Card.DESCRIPTIONS[Card.PILLAR] = (
    f"Adds {MAGNITUDES.PILLAR_MULT:g} mult at the start of the level for each "
    f"block in the fullest column of the board")
Card.DESCRIPTIONS[Card.BANKER] = (
    f"Adds {MAGNITUDES.BANKER_CHIPS:g} chips at the start of the level for every "
    f"$1 you hold")
Card.DESCRIPTIONS[Card.WRECKING_BALL] = (
    f"Adds {MAGNITUDES.WRECKING_BALL_MULT:g} mult for each fragile block that "
    f"breaks, permanently (the gains are kept only if the level is continued)")
Card.DESCRIPTIONS[Card.PAINTING] = (
    f"Adds {MAGNITUDES.PAINTING_CHIPS:g} chips at the start of the level for "
    f"each $1 of the total sell price of the blocks on your board")
Card.DESCRIPTIONS[Card.INTANGIBLE] = (
    f"Adds, at the end of the level, {MAGNITUDES.INTANGIBLE_MULT:g} mult a second "
    f"inside a block and {MAGNITUDES.INTANGIBLE_LOCKED_MULT:g} a second inside "
    f"a locked board unit")
Card.DESCRIPTIONS[Card.TINKERER] = (
    "The first tool use of each level costs no energy — 1 free use"
    if MAGNITUDES.TINKERER_FREE_USES == 1 else
    f"The first {MAGNITUDES.TINKERER_FREE_USES:g} tool uses of each level "
    f"cost no energy — {MAGNITUDES.TINKERER_FREE_USES:g} free uses")
Card.DESCRIPTIONS[Card.WHOLESALER] = (
    f"Upgrading a pack's size costs {MAGNITUDES.WHOLESALER_DISCOUNT:g} less")
# Factory and Challenger are fractions where a SMALLER number is the better
# card (fewer points a conversion needs, a smaller share of the trial fee):
# inverse magnitudes whose lines state their own bases.
Card.DESCRIPTIONS[Card.FACTORY] = (
    f"Resource conversions need {MAGNITUDES.FACTORY_FACTOR:g} as many points "
    f"(rounded up)")
Card.DESCRIPTIONS[Card.CHALLENGER] = (
    f"Changing or disabling this level's trial costs "
    f"{MAGNITUDES.CHALLENGER_FACTOR:g} as much")
Card.DESCRIPTIONS[Card.SHOPKEEPER] = (
    f"The shop counter deals {_plural(MAGNITUDES.SHOPKEEPER_OFFERS, 'more offer')}, "
    f"and its first reroll each level is free — "
    f"{MAGNITUDES.SHOPKEEPER_REROLLS:g} free reroll")
Card.DESCRIPTIONS[Card.CONNOISSEUR] = (
    f"Adds {MAGNITUDES.CONNOISSEUR_XMULT:g} xMult at the end of the level for "
    f"each different marble rarity you own "
    f"({MAGNITUDES.CONNOISSEUR_XMULT:g} per copy)")

# Satoru Gojo states both of its rules from the one place each lives: the CAP it
# lifts is the column's own capacity (MARBLE_COLUMN_CAPACITY), so the line can
# never claim more (or less) than the grant doors really allow, and the
# multiplier it applies is MAGNITUDES.GOJO_MARBLE_MULTIPLIER.
Card.DESCRIPTIONS[Card.SATORU_GOJO] = (
    f"You can hold any number of marbles (the column is never full), and every "
    f"marble you obtain is multiplied by "
    f"{MAGNITUDES.GOJO_MARBLE_MULTIPLIER:g}")

# Compulsive Gambler states the Reroll cards it deals per point of energy from
# its own magnitude (user request: "make compulsive gambler give 1 reroll per
# point of energy you have, where 1 is its magnitude").
Card.DESCRIPTIONS[Card.COMPULSIVE_GAMBLER] = (
    f"Creates {_plural(MAGNITUDES.COMPULSIVE_GAMBLER_REROLLS, 'Reroll card')} "
    f"for each point of energy you have when this card is drawn")

# The One Die is written from its four numbers, and says which end of the roll
# each one is: what a GAIN costs, what a LOSS hands back and at what count, and
# what a reroll is worth at the start of a run. The die answers the events it
# did not cause (see Game._settle_one_die_gain), so "lose 2"/"gain 2" are not a
# loop — the sentence order is the rule.
Card.DESCRIPTIONS[Card.THE_ONE_DIE] = (
    f"Gain a reroll: lose {MAGNITUDES.ONE_DIE_GAIN_COST:g}. Lose one while "
    f"holding {MAGNITUDES.ONE_DIE_REROLL_CAP:g} or fewer: gain "
    f"{MAGNITUDES.ONE_DIE_LOSS_GAIN:g}. Level start: "
    f"+{MAGNITUDES.ONE_DIE_MULT_PER_REROLL:g} mult per reroll you have")


# The named cards, in catalogue order — the list the tests and the collection
# can walk without knowing which ids happen to be named (see Card.NAMED).
NAMED_CARD_ORDER: list[int] = [card for card in Card.ORDER if card in Card.NAMED]


def named_card_meta(card):
    """(phase, scorer, ratio, measure) for a named card, or None.

    None means the card is not one of the fourteen named cards: the utility
    whole cards and the match-group cards have no start/end/fragile effect of
    their own (a match-group card fires on a collision instead).
    """
    return Card.NAMED.get(card)


def named_card_phase(card):
    """When a named card fires: "start", "end", "fragile", or None."""
    meta = named_card_meta(card)
    return meta[0] if meta is not None else None


# ---------------------------------------------------------------------------
# COMMENTED OUT (user request: "comment out all the code for conditions").
# The whole condition system below is kept verbatim as a string literal so it
# can be restored by deleting the two wrapper lines around it; nothing in the
# game reads it. Cards are made of a MATCH GROUP and a scorer now — see the
# MATCH GROUPS section at the end of this file.
# ---------------------------------------------------------------------------
_COMMENTED_OUT_CONDITION_CLASS = r'''
class Condition:
    """The trigger half of a split card.

    Every splittable card splits into a scorer (what it does to the score) and
    a condition (when it does it). The named conditions fire once at the start
    or end of a run (some scaled by a per-run measure such as distance travelled
    or time in a black hole); collision conditions fire once per fresh marble
    collision with a matching block, with one condition per shape and one per
    effect (their ids live past the named triggers so the shape/effect payload
    can be recovered from the id). Each named condition is named after the
    original whole card it was split from (e.g. the start-of-run condition that
    used to be the Joker card is called "Joker"); pairing a condition with its
    original scorer recreates that card's effect exactly, and pairing it with
    any other card scorer gives the same trigger with that scorer's payoff
    scaled by the condition's magnitude (see NAMED_CONDITION_RATIO).
    """
    # Named triggers, each named after the card it was split from, and paired
    # with that card's canonical scorer (recreating it exactly).
    START = 0          # Joker (start of run, +Mult) — one unit
    DISTANCE = 1       # Explorer (end of run, xMult) — 4 units per full board
    BLACK_HOLE = 2     # legacy Astronaut condition (Astronaut checks every 0.1s now)
    AIR_TIME = 3       # Plane (end of run, +Chips) — one unit per air second
    FULLEST_COLUMN = 4 # Pillar (start of run, +Mult) — one unit per column block
    CASH_HELD = 5      # Banker (start of run, +Chips) — one unit per $10 held
    FRAGILE_BREAKS = 6 # Wrecking Ball (each fragile break, +Mult, permanent)
    SLIPPERY = 7       # Skater (end of run, xMult) — one unit per slippery block owned
    RANDOM = 8         # Glitch (start of run, +Mult) — random units
    FEW_BLOCKS = 9     # Ripped Card (start of run when few blocks, +Chips)
    # Cozy (start of run when the board has few units, 3x base). Its id sits in
    # the free 11..99 band below SHAPE_BASE so it never overlaps a whole-card
    # id (which share this space with the named conditions).
    COZY = 79
    # Painting (start of run, 1/10 base per $1 of the board's total sell value):
    # a board full of expensive blocks paints a big payoff. Its id continues
    # that same shared band, above the whole cards (83..91, 94..95).
    PAINTING = 92
    # Synthesizer (start of run, scaled by the cards you own): at its 3/4 ratio
    # the +Mult scorer pays +3 mult per card in the card area, so the canonical
    # Synthesizer card is "+3 mult at the start of the run for each card".
    SYNTHESIZER = 93
    # Island (start of run, scaled by the separate groups the unlocked board
    # units form): at its 2x ratio the xMult scorer multiplies by 1.5 per
    # group, so the canonical Island card is "+0.5 xMult for each unconnected
    # group of unlocked board units". Its id is the last free one in the shared
    # band below SHAPE_BASE (see class Card).
    ISLAND = 99
    # Collision conditions start here; ids in the SHAPE_BASE.. range map back to
    # a Shape, ids in EFFECT_BASE.. map back to an Effect. EFFECT_BASE is a
    # FIXED id (not SHAPE_BASE + len(Shape.ORDER)) so that adding new shapes to
    # Shape.ORDER — which pushes the shape-condition ids up — never renumbers
    # the effect collision-conditions (saved games and collection entries
    # reference these by id). Shape ids must stay below EFFECT_BASE.
    SHAPE_BASE = 100
    EFFECT_BASE = 140

    NAMES: ClassVar[dict[int, str]] = {
        START: "Joker",
        DISTANCE: "Explorer",
        BLACK_HOLE: "Astronaut",
        AIR_TIME: "Plane",
        FULLEST_COLUMN: "Pillar",
        CASH_HELD: "Banker",
        FRAGILE_BREAKS: "Wrecking Ball",
        SLIPPERY: "Skater",
        RANDOM: "Glitch",
        FEW_BLOCKS: "Ripped Card",
        COZY: "Cozy",
        PAINTING: "Painting",
        SYNTHESIZER: "Synthesizer",
        ISLAND: "Island",
    }
    GLYPHS: ClassVar[dict[int, str]] = {
        START: "?", DISTANCE: "*", BLACK_HOLE: "O", AIR_TIME: "P",
        FULLEST_COLUMN: "I", CASH_HELD: "$", FRAGILE_BREAKS: "H",
        SLIPPERY: "S", RANDOM: "#", FEW_BLOCKS: "R", COZY: "~",
        PAINTING: "P", SYNTHESIZER: "Y", ISLAND: "L",
    }
    # Flavor lines for the named conditions. These are the comments that used
    # to belong to the classic whole cards, moved onto the conditions they were
    # split into (e.g. the Joker's "Remember me?" now lives on the start-of-run
    # condition named "Joker").
    COMMENTS: ClassVar[dict[int, str]] = {
        START: "Remember me?",
        DISTANCE: "The horizon calls.",
        BLACK_HOLE: "Weightless.",
        AIR_TIME: "Up, up and away.",
        FULLEST_COLUMN: "Built to last.",
        CASH_HELD: "Money makes money.",
        FRAGILE_BREAKS: "Demolition expert.",
        SLIPPERY: "Radical.",
        RANDOM: "Now you see me.",
        FEW_BLOCKS: "Barely holding together.",
        COZY: "Small and warm.",
        PAINTING: "A masterpiece.",
        SYNTHESIZER: "A chorus of parts.",
        ISLAND: "Surrounded by nothing.",
    }
    # The trigger phrase for each named condition, used in the collection and
    # the card builder (collision triggers are built from their shape/effect).
    TRIGGERS: ClassVar[dict[int, str]] = {
        START: "at the start of the run",
        DISTANCE: "at the end of the run, scaled up to 4x base by the distance the marble travels",
        BLACK_HOLE: "at the end of the run, for each second the marble is pulled by a black hole",
        AIR_TIME: "at the end of the run, for each second the marble is in the air",
        FULLEST_COLUMN: "at the start of the run, for each block in the fullest column of the board",
        CASH_HELD: "at the start of the run, for every $10 you hold",
        FRAGILE_BREAKS: "each time a fragile block breaks",
        SLIPPERY: "at the end of the run, for each slippery block you own",
        RANDOM: "at the start of the run, choosing a random magnitude",
        FEW_BLOCKS: "at the start of the run, when you have 5 blocks or fewer on the board",
        COZY: (f"at the start of the run, when the board has "
               f"{COZY_BOARD_UNIT_LIMIT} unlocked units or fewer"),
        PAINTING: "at the start of the run, for each $1 of the total sell price of the blocks on your board",
        SYNTHESIZER: "at the start of the run, for each card on your board",
        ISLAND: "at the start of the run, for each unconnected group of unlocked board units",
    }
    # The same phrase for a FLAT card (a generic scorer: Cash, Sharp, Parts,
    # Summit, Voyager, ...). A flat card pays ONE block-style trigger instead of
    # scaling with the condition's measured units, so it only states the GATE —
    # the point at which the condition counts at all (the same gate the runtime
    # checks, see cards._condition_fired). A magnitude (unit-scorer) card keeps
    # the TRIGGERS phrasing above, which is accurate because it really does
    # scale per unit. Conditions that are already pure gates (Start, Few Blocks,
    # Cozy, Fragile Breaks) are not listed and read the same either way.
    FLAT_TRIGGERS: ClassVar[dict[int, str]] = {
        DISTANCE: "at the end of the run, once the marble has traveled",
        BLACK_HOLE: "at the end of the run, once the marble has been pulled by a black hole",
        AIR_TIME: "at the end of the run, once the marble has been in the air",
        FULLEST_COLUMN: "at the start of the run, if the board has any blocks",
        CASH_HELD: "at the start of the run, if you hold at least $10",
        SLIPPERY: "at the end of the run, if you own a slippery block",
        RANDOM: "at the start of the run",
        PAINTING: "at the start of the run, if the board is worth anything",
        SYNTHESIZER: "at the start of the run, if you own a card",
        ISLAND: "at the start of the run",
    }

    @classmethod
    def name(cls, condition):
        """A condition's short display name (a shape/effect name for collision)."""
        shape = condition_shape(condition)
        if shape is not None:
            return Shape.name(shape)
        effect = condition_effect(condition)
        if effect is not None:
            return Effect.name(effect)
        return cls.NAMES.get(condition, "Unknown")

    @classmethod
    def comment(cls, condition):
        """A condition's flavor comment (blank for collision conditions)."""
        return cls.COMMENTS.get(condition, "")
'''
# --- end of the commented-out Condition class --------------------------------


class Action:
    """A one-use power-up bought from the shop that modifies a block or a card.

    Each class constant is an action's ID number (e.g. ``Action.DEATH == 0``).
    Actions come in two versions: v1 (as bought) and v2 (upgraded for its own
    price — ACTION_UPGRADE_COST times UPGRADE_COST_MULTIPLIER below, so $200
    for every action but the Expansion's $4,000), with v2 being much stronger.
    v2 cannot be upgraded further. The player may hold any number of them (user
    request: "make the player able to have infinitely many actions"), and uses
    an action by
    selecting it, picking a block/card subject, and pressing S. A newly
    created action is usually v1, but a rare one (ACTION_V2_CHANCE, see
    ``random_action_version`` in main) is handed over already upgraded for
    free — so v2 is both a purchase and an occasional windfall.
    """
    DEATH = 0
    RECOGNITION = 1
    DEJA_VU = 2
    ANOINTMENT = 3
    STRENGTH = 4
    SPIRIT = 5
    CLEANSWEEP = 6
    EXPANSION = 7
    BRAINSTORM = 8
    MASS_PRODUCTION = 9
    GRACE = 10
    # The two "do nothing" actions. Inaction is the joke that pays: it does
    # nothing, but every INACTION_USES_PER_ENERGY of them used buy one more
    # point of run energy (see Game._action_inaction). Foresight is the dear
    # one: one more item drawn every run, for good.
    INACTION = 11
    FORESIGHT = 12
    # (13 was CLEANSING: it came out of the crystal pool and multiplied a
    # chosen item's magnitudes by 1.5 — or 2.5 upgraded. Both are out of the
    # game (user request: "remove the "crystal pool" structure and the
    # "cleansing" tool"), so the number is never handed to an action again, and
    # Strength — the magnifier that is still here — is the one way up the
    # ladder.)
    # The Lantern is the first action whose strength is a NUMBER (see
    # MAGNITUDES.ACTIONS): it draws its own magnitude in items from the deck and
    # then discards itself, so a golem combining two of them draws twice as
    # many (see Structure.GOLEM).
    LANTERN = 14
    # The three newest actions. Each costs energy from the run's own budget
    # (Action.ENERGY), which is what the four tools spend — an action that asks
    # for energy is a card you pay to play rather than a free one-shot.
    EYEBALL = 15       # 1 energy: draw the cards YOU pick out of your deck
    DEEP_POCKETS = 16  # 1 energy: a random pack, for a random structure
    NASTY_COCKTAIL = 17  # 0 energy: energy for each modifier it carries
    # The Reroll is what a reroll IS now that the shop has no refresh button
    # (see Fresh and Brainstorm, which deal this card instead of banking free
    # rerolls): 0 energy to point at a structure and turn it into another one,
    # then discard itself and draw a card (see Game._action_reroll).
    REROLL = 18
    # The Dynamite is the one card that both opens the BOARD and opens a
    # structure: used with nothing selected it blasts DYNAMITE_SQUARES random
    # locked squares open; used on a structure it digs or reveals it (user
    # request: "add a card, 'dynamite': when used with no items selected, unlock
    # 10 random board squares adjacent to the unlocked area this card was used
    # in. or, dig or reveal. costs 2 energy."). It is the one action that takes
    # a structure (see STRUCTURE_TARGET) without requiring one (OPTIONAL_TARGET).
    DYNAMITE = 19
    # The Horseshoe is the deck's own card (user request: "add a card:
    # 'horseshoe' (discard all items on the board that you own, draw the same
    # number plus 3 new items. costs 1 energy)"): it throws the hand back into
    # the deck and draws a bigger one, so it is a draw rather than a target —
    # no items selected, just S (see Game._action_horseshoe).
    HORSESHOE = 20
    # The Recycling takes ONE item (user request: "add a card, 'recycling'
    # (discard selected item, draw 2 items for 0 energy)"), so unlike the
    # Horseshoe it is aimed at the item it recycles. What it discards goes back
    # into the deck — the answer the Horseshoe's discard gave is the rule for
    # every discard that is not the card being used (see Game._to_deck) — and
    # the two draws come out of the same deck (see Game._action_recycling).
    RECYCLING = 21
    # The Stormcloud is the one action with a TOOL's reach (user request: "add a
    # card, 'stormcloud' (break, fix, dig, or reveal, and destroy 1 random
    # structure. costs 1 energy)"): it is aimed at a structure and opens it with
    # whichever of the four verbs it answers, then tears down one random other
    # structure on its way (see Game._action_stormcloud).
    STORMCLOUD = 22
    # The Floor plans is the deck's block card (user request: "add a new card,
    # 'floor plans' (draw 5 blocks. costs 1 energy)"): it draws BLOCKS — the
    # ready-made ones waiting in the deck, not cards or parts — so a run can be
    # built from what it deals (see Game._action_floor_plans).
    FLOOR_PLANS = 23
    # The Toad juice is the removal card (user request: "add a card, 'toad
    # juice': destroy selected item. costs 1 energy"): it is aimed at ANY of the
    # player's items and takes it out of the game for good, through the same
    # discard door Wasteful and a used card go through (see
    # Game._action_toad_juice / _discard_item).
    TOAD_JUICE = 24
    # The Lacquer is the one card that changes another card's KEYWORD (user
    # request: a card that makes an item "reusable"): it pours
    # Modifier.REUSABLE onto a chosen action or tool, which is what both the
    # discard rule (Game._discard_used_card) and a tool's own "back in the deck" rule
    # (Game._use_up_tool) already read. It has one version, so it wears no
    # version tag (see Action.can_upgrade).
    LACQUER = 25
    # The Jug of Infinite Liquids is the first card with the EXHAUST keyword
    # (user request: "add a card, 'Jug of Infinite Liquids' (legendary):
    # 'Discard all items on the board, including blocks. Draw items equal to
    # twice the number of items discarded.' (Exhaust 2, 0 targets, 1 energy)"):
    # its own row in Action.EXHAUST is how many times it can be used without
    # being discarded; the next use after those discards it (see
    # Keyword.exhaust_left / Game._spend_exhaust_use), and its magnitude is the
    # items it draws for each one it discarded.
    JUG_OF_INFINITE_LIQUIDS = 26
    # The Multicard is the deck's own card and the game's first REUSABLE action
    # out of the box (user request: "add a card, 'Multicard' (epic): 'discard
    # selected card, draw 1 card, gain 1 energy. 1/3 chance to gain 'break',
    # 'fix', 'reveal', or 'dig' when used if target card contains that keyword.'
    # (1 target, costs 1 energy. reusable)"). It is aimed at a card to cycle it
    # — the card goes back into the deck (see Game._to_deck), one comes out and
    # the use hands back the energy it charged — and every verb the card it ate
    # carried has a chance to be LEARNED by this one (see Modifier.GAINED_VERB).
    # A learned verb is what lets it be aimed at a STRUCTURE instead, exactly as
    # the Stormcloud is (see Action.EITHER_TARGET / Game._action_multicard), so
    # the card grows into a tool by eating tools.
    MULTICARD = 27
    # "Lightning in a Bottle" is the storm with a payout (user request: "add a
    # card, 'lightning in a bottle': (gain 4 energy, draw cards equal to the
    # amount of energy this card gives you. break, dig. 1 target, 3 energy).
    # Epic"): it is aimed at a structure, opens it with BREAK or DIG (see
    # Action.OPENS) and then hands back more energy than it charged plus that
    # many cards — its magnitude is the energy it gives, so the draws follow it
    # (see Game._action_lightning_in_a_bottle).
    LIGHTNING_IN_A_BOTTLE = 28
    # "DeepSeek" makes another card CHEAPER (user request: "add a card,
    # 'DeepSeek': 'make target card cost 1 less energy (1 target, 0 energy).
    # Uncommon"): it pours Modifier.DISCOUNT onto an action or a tool, which is
    # what components.item_energy_cost reads everywhere a use is priced, so the
    # badge, the refusal and the spend all fall by the same number.
    DEEPSEEK = 29
    # The six "+BUFF" cards: 0 energy, one target, and the target keeps what they
    # pour (user request: "add a bunch of new cards that cost 0 energy and
    # require 1 target, which gives the target certain buffs. Ex '+mult': gives
    # target block or card 'run start -> +4 mult'. '+chips': gives target block
    # or card 'run start -> +30 chips'. Add one buff for each keyword break, fix,
    # dig, reveal."). Two are a start-of-run PAYOFF (Modifier.BUFF_CHIPS /
    # BUFF_MULT, paid by Game._apply_item_buffs) and four are a VERB: the target
    # really can open a structure with it afterwards, whatever kind of item it is
    # (see Verb.of / Ability.of). Their magnitude is the STACKS they pour, so a
    # golem-folded or upgraded one pours two.
    PLUS_CHIPS = 30
    PLUS_MULT = 31
    PLUS_BREAK = 32
    PLUS_FIX = 33
    PLUS_DIG = 34
    PLUS_REVEAL = 35
    # The three that FINISH the payoff family (user request: "finish the payoff
    # family. These are +xMult, +reroll, and +cash"): the two the original six
    # left out (the multiplier itself, and the reroll every engine wants) and the
    # one unit a run pays in that had no graft at all (cash). Same shape as their
    # parents — 0 energy, one target, a permanent MODIFIER poured onto the item
    # (see Action.BUFFS) — but the unit decides when it pays: xMult and the
    # Reroll card at the start of every run (see Game._apply_item_buffs), cash at
    # the END of every run (see Game._award_cash), because a run's money is
    # counted when the run settles.
    PLUS_XMULT = 36
    PLUS_REROLL = 37
    PLUS_CASH = 38

    NAMES: ClassVar[dict[int, str]] = {
        DEATH: "Death",
        RECOGNITION: "Recognition",
        DEJA_VU: "Deja Vu",
        ANOINTMENT: "Anointment",
        STRENGTH: "Strength",
        SPIRIT: "Spirit",
        CLEANSWEEP: "Cleansweep",
        EXPANSION: "Expansion",
        BRAINSTORM: "Brainstorm",
        MASS_PRODUCTION: "Mass production",
        GRACE: "Grace",
        INACTION: "Inaction",
        FORESIGHT: "Foresight",
        LANTERN: "Lantern",
        EYEBALL: "Eyeball",
        DEEP_POCKETS: "Deep Pockets",
        NASTY_COCKTAIL: "Nasty Cocktail",
        REROLL: "Reroll",
        DYNAMITE: "Dynamite",
        HORSESHOE: "Horseshoe",
        RECYCLING: "Recycling",
        STORMCLOUD: "Stormcloud",
        FLOOR_PLANS: "Floor plans",
        TOAD_JUICE: "Toad juice",
        LACQUER: "Lacquer",
        JUG_OF_INFINITE_LIQUIDS: "Jug of Infinite Liquids",
        MULTICARD: "Multicard",
        LIGHTNING_IN_A_BOTTLE: "Lightning in a Bottle",
        DEEPSEEK: "DeepSeek",
        PLUS_CHIPS: "+Chips",
        PLUS_MULT: "+Mult",
        PLUS_BREAK: "+Break",
        PLUS_FIX: "+Fix",
        PLUS_DIG: "+Dig",
        PLUS_REVEAL: "+Reveal",
        PLUS_XMULT: "+xMult",
        PLUS_REROLL: "+Reroll",
        PLUS_CASH: "+Cash",
    }
    # What the v1 action does. The tail in brackets is the short teaser of the
    # v2 the catalogue has always carried; the info box drops it and shows the
    # v2 in full in its own row instead (see Action.upgrade_text), so the box
    # never states the upgrade twice.
    DESCRIPTIONS: ClassVar[dict[int, str]] = {
        DEATH: "Sells a chosen block or card for 1.5x its price (v2: 6x).",
        RECOGNITION: "Duplicates any item you own for 0.5x its price.",
        DEJA_VU: "Gives a chosen block +1 trigger (v2: +100 triggers).",
        ANOINTMENT: "Gives a chosen block 2 random effects (v2: gives every block you own one).",
        STRENGTH: "Multiplies every magnitude a chosen item has by 1.5x.",
        SPIRIT: "Destroys a chosen block and applies its scorer at the start of the next 2 levels (v2: permanently).",
        CLEANSWEEP: "Spends all your cash to fill every empty unlocked board square "
                    "with a random card (v2: keeps your cash).",
        EXPANSION: "Gives 4 Board Units — each opens one locked board square you pick (v2: unlocks the whole board instead).",
        BRAINSTORM: "Creates 2 Reroll cards.",
        MASS_PRODUCTION: "Multiplies the resource points this level earns by 3x (v2: doubles them for the "
                         "rest of the game).",
        GRACE: "Adds +1 xMult to this level (v2: this level's required score drops to 0).",
        INACTION: "...does nothing? Adds +0.5 max energy per level, for good (v2: buys it on the spot).",
        FORESIGHT: "Draws 1 extra item every roll, for good.",
        DEEPSEEK: "Makes the selected tool cost 1 less energy a use, for good.",
        # The Lantern states its own magnitude, so its line is built from it
        # (see Action.MAGNITUDE_TEXT and Action.description).
    }
    # What the upgraded (v2) action does.
    V2_DESCRIPTIONS: ClassVar[dict[int, str]] = {
        DEATH: "Sells a chosen block or card for {amount}x its price.",
        DEJA_VU: "Gives a chosen block +{amount} trigger{s}.",
        ANOINTMENT: "Gives every block on the board and in the inventory "
                    "{amount} new random effect{s}.",
        SPIRIT: "Destroys a chosen block and applies its scorer at the start of every level, permanently.",
        CLEANSWEEP: "Fills every empty unlocked board square with a random card, without spending your cash.",
        EXPANSION: "Unlocks every locked board square.",
        MASS_PRODUCTION: "Multiplies every resource point you earn by {amount}x, for the rest of the game.",
        GRACE: "This level's required score becomes 0: it is cleared whatever it scores.",
        INACTION: "...does nothing, and adds +{amount} max energy per level on the spot.",
        # The Stormcloud's v2 is a different RULE rather than a bigger number: it
        # stops tearing a random structure down and opens the door alone (user
        # request: "for the v2 upgrade of the action 'stormcloud', make it instead
        # not destroy a structure when used"). Its line is a template for the same
        # reason the v1 one is: the energy figure comes from Action.ENERGY.
        STORMCLOUD: ("Breaks, fixes, digs or reveals the selected structure, and "
                     "destroys nothing else ({energy} energy)."),
    }
    # Actions whose v2 rule changes the NUMBER the same way every time: the
    # ratio turns the v1 magnitude into the v2 one (Death sells for four times
    # the amount its v1 does; Anointment blesses each block with half the
    # effects it gives one block). An action whose v2 is a different rule with
    # no number of its own (Spirit becoming permanent) is left out.
    V2_MAGNITUDE_RATIO: ClassVar[dict[int, float]] = {
        DEATH: 4.0,
        DEJA_VU: 100.0,
        ANOINTMENT: 0.5,
        MASS_PRODUCTION: (MAGNITUDES.MASS_PRODUCTION_FOREVER_FACTOR
                          / MAGNITUDES.MASS_PRODUCTION_FACTOR),
        INACTION: 2.0,
    }
    # Actions whose magnitude is a PRICE (smaller is better), so improving
    # modifiers divide it and a v2 upgrade halves it.
    INVERSE_MAGNITUDES: ClassVar[frozenset] = frozenset({RECOGNITION})
    # The four verb +buff actions have the same effect at every tier: a verb is
    # binary, so two or four stacks still just grant BREAK/FIX/DIG/REVEAL.
    FREE_USE_BUFF_ACTIONS: ClassVar[tuple[int, ...]] = (
        PLUS_BREAK, PLUS_FIX, PLUS_DIG, PLUS_REVEAL)
    # Actions whose golden/negative/diamond versions grant extra free uses
    # (costing no energy and not consuming the card) rather than changing their
    # effect (see Game._free_uses_left).
    FREE_USE_MODIFIER_ACTIONS: ClassVar[tuple[int, ...]] = (
        CLEANSWEEP, TOAD_JUICE, LACQUER) + FREE_USE_BUFF_ACTIONS
    # Actions whose golden/negative/diamond versions do something other than
    # change a magnitude (the free-use actions above, and DeepSeek, whose
    # discount is a cost rather than an ordinary magnitude).
    SPECIAL_KEYWORD_ACTIONS: ClassVar[tuple[int, ...]] = (
        FREE_USE_MODIFIER_ACTIONS + (DEEPSEEK,))
    # Short flavor lines, one per action.
    COMMENTS: ClassVar[dict[int, str]] = {
        DEATH: "All things must end.",
        RECOGNITION: "A nod to the familiar.",
        DEJA_VU: "Haven't we been here before?",
        ANOINTMENT: "Blessed with power.",
        STRENGTH: "Swing harder.",
        SPIRIT: "It lingers on.",
        CLEANSWEEP: "The house takes the rest.",
        EXPANSION: "Room to grow.",
        BRAINSTORM: "Fresh ideas on demand.",
        MASS_PRODUCTION: "Make more of less.",
        GRACE: "This one's on the house.",
        INACTION: "Doing nothing, deliberately.",
        FORESIGHT: "See what is coming.",
        LANTERN: "Light the way.",
        EYEBALL: "I've got my eye on you.",
        DEEP_POCKETS: "There's more where that came from.",
        NASTY_COCKTAIL: "Shaken, not stirred.",
        REROLL: "Roll the bones.",
        DYNAMITE: "Fire in the hole.",
        HORSESHOE: "Lucky for some.",
        RECYCLING: "Reduce, reuse, redraw.",
        STORMCLOUD: "Thunder and lightning.",
        FLOOR_PLANS: "Something to build from.",
        TOAD_JUICE: "Down the hatch.",
        LACQUER: "One coat lasts.",
        JUG_OF_INFINITE_LIQUIDS: "Dirty party trick invented by Mark Rober.",
        MULTICARD: "takes 1 more AP than you.",
        LIGHTNING_IN_A_BOTTLE: "Makes your hair stand up when you hold it.",
        DEEPSEEK: "Gives Sam Altman some competition.",
        PLUS_CHIPS: "A little extra on the side.",
        PLUS_MULT: "Times it by a little more.",
        PLUS_BREAK: "A crack in everything.",
        PLUS_FIX: "A lick of glue.",
        PLUS_DIG: "Something buried here.",
        PLUS_REVEAL: "Let there be light.",
        PLUS_XMULT: "Twice as much, more than twice as good.",
        PLUS_REROLL: "Another go, every single level.",
        PLUS_CASH: "Money for nothing.",
    }
    # Actions are cheap one-use power-ups: their prices were halved (48 -> 24,
    # 56 -> 28), so a run can afford one almost any time. Deja Vu costs a little
    # more than the other two: it is worth about one cash trigger-limit
    # upgrade, and its v2 converts a block into a near-inexhaustible scorer.
    # The three later actions are stronger, so they sit a tier above. Cleansweep
    # sits at the top of that tier: its own price is small next to the purse it
    # sweeps away, and what it buys is up to five cards.
    PRICES: ClassVar[dict[int, int]] = {DEATH: 24, RECOGNITION: 24, DEJA_VU: 28,
                                        ANOINTMENT: 32, STRENGTH: 28, SPIRIT: 36,
                                        CLEANSWEEP: 70, EXPANSION: 25, BRAINSTORM: 25,
                                        MASS_PRODUCTION: 36, GRACE: 25,
                                        # Inaction is priced like the cheap
                                        # actions even though two of them buy
                                        # a point of run energy (two at $24 is
                                        # $48 an energy). Foresight is the
                                        # dearest action in the catalogue by a
                                        # mile: it widens every run's hand, for
                                        # good.
                                        INACTION: 24, FORESIGHT: 90,
                                        # The Lantern buys cards off the top of
                                        # the deck, so it is priced with the
                                        # cheap actions.
                                        LANTERN: 26,
                                        # Eyeball is the Lantern's better half:
                                        # it lets the player PICK which card
                                        # comes out of the deck, so it costs a
                                        # little more. Deep Pockets hands over a
                                        # whole random pack and charges a
                                        # structure for it, which is worth more
                                        # than any other action on the shelf,
                                        # and the Nasty Cocktail does nothing at
                                        # all until it has been modified.
                                        EYEBALL: 28, DEEP_POCKETS: 40,
                                        NASTY_COCKTAIL: 20,
                                        # The Reroll is a level's furniture in
                                        # another shape plus a card, so it sits
                                        # with the cheap actions.
                                        REROLL: 26,
                                        # Dynamite buys ten board squares in one
                                        # go (or opens a structure), which is
                                        # worth more than any other action that
                                        # does one thing.
                                        DYNAMITE: 38,
                                        # The Horseshoe is a hand refresh plus
                                        # three items, so it is priced with the
                                        # deck's own cards: Eyeball draws one
                                        # card of the player's choice for $28,
                                        # and this draws three nobody chose.
                                        HORSESHOE: 36,
                                        # Recycling costs nothing to use but
                                        # the card itself, and it draws two
                                        # without losing anything (the item it
                                        # recycles goes back in the deck), so
                                        # it is priced as a Rare.
                                        RECYCLING: 42,
                                        # The Stormcloud opens a structure and
                                        # then tears another one down without
                                        # opening it, so it buys a reward with a
                                        # structure the player loses: priced
                                        # with the cheap actions.
                                        STORMCLOUD: 34,
                                        # The Floor plans deals five blocks, and
                                        # blocks are what a run is BUILT from,
                                        # so it is the dearest of the actions
                                        # that reach into the deck.
                                        FLOOR_PLANS: 46,
                                        # The Toad juice takes an item away for
                                        # good. What the player is buying is the
                                        # REASON to destroy — clearing a card,
                                        # feeding a discard — so it is priced
                                        # with the level's own removals
                                        # (Stormcloud) rather than with the
                                        # actions that make something.
                                        TOAD_JUICE: 34,
                                        # The Lacquer turns a one-shot into an
                                        # engine, which is worth more than any
                                        # single use of a card, so it is priced
                                        # a tier above the cheap actions.
                                        LACQUER: 44,
                                        # The Jug of Infinite Liquids is a
                                        # hand-wide mulligan that draws TWICE
                                        # what it throws back, and it can do it
                                        # twice before it is gone (see
                                        # Action.EXHAUST): the dearest action
                                        # on the shelf, and Legendary by its
                                        # price band.
                                        JUG_OF_INFINITE_LIQUIDS: 52,
                                        # The Multicard never leaves the hand
                                        # (see Action.REUSABLE), so what the
                                        # player buys is a permanent cycling
                                        # engine that grows a verb every so
                                        # often: priced in the Epic band.
                                        MULTICARD: 45,
                                        # Lightning in a Bottle opens a door and
                                        # leaves the run with one more energy and
                                        # four cards, so it is priced with the
                                        # best actions there are: Epic.
                                        LIGHTNING_IN_A_BOTTLE: 47,
                                        # DeepSeek buys a card a permanent
                                        # discount of one energy a use, which is
                                        # worth more than most one-shots but is
                                        # only as good as the card it lands on:
                                        # priced as the dearer Unusual actions.
                                        DEEPSEEK: 34,
                                        # The six +buff cards are the cheapest
                                        # actions there are: a small permanent
                                        # gift to one item, priced in the Common
                                        # band. A VERB is dearer than a payoff
                                        # because it opens a door's whole reward.
                                        PLUS_CHIPS: 26, PLUS_MULT: 26,
                                        PLUS_BREAK: 28, PLUS_FIX: 28,
                                                                        PLUS_DIG: 28, PLUS_REVEAL: 28,
                                                                        # The three that finish the family are
                                                                        # worth more than a flat payoff, and each
                                                                        # is priced in the band its rarity wants
                                                                        # (see Rarity.BANDS): cash is the smallest
                                                                        # (Unusual), a reroll every run is Rare,
                                                                        # and a permanent slice of the multiplier
                                                                        # is the dearest of the nine (Epic).
                                                                        PLUS_CASH: 32, PLUS_REROLL: 42,
                                                                        PLUS_XMULT: 46}
    # Face colors and center glyphs for the mini-action look (one per action).
    COLORS: ClassVar[dict[int, tuple]] = {
        DEATH: (120, 45, 45),        # deathly red
        RECOGNITION: (60, 100, 180), # recognition blue
        DEJA_VU: (105, 65, 150),     # dizzy violet
        ANOINTMENT: (35, 125, 95),   # blessed emerald
        STRENGTH: (175, 85, 35),     # brawny amber
        SPIRIT: (140, 140, 160),     # spectral grey
        CLEANSWEEP: (40, 140, 160),  # sweeping teal
        EXPANSION: (110, 150, 55),   # survey green
        BRAINSTORM: (205, 165, 45),  # idea gold
        MASS_PRODUCTION: (170, 60, 130),  # industry magenta
        GRACE: (150, 200, 225),      # halo sky
        INACTION: (135, 140, 150),   # empty grey
        FORESIGHT: (85, 75, 165),    # vision indigo
        LANTERN: (210, 175, 80),     # lamplight
        EYEBALL: (196, 168, 160),    # an eyeball's white
        DEEP_POCKETS: (130, 96, 62), # a deep coat's brown
        NASTY_COCKTAIL: (205, 90, 155),  # a bright, doubtful drink
        REROLL: (90, 160, 110),      # a fresh green roll
        DYNAMITE: (196, 72, 58),     # a warning red
        HORSESHOE: (168, 124, 52),   # lucky brass
        RECYCLING: (58, 132, 92),    # recycled green
        STORMCLOUD: (74, 84, 112),   # a storm's slate
        FLOOR_PLANS: (38, 92, 124), # drafting blue
        TOAD_JUICE: (94, 122, 62),   # a toad's mossy green
        LACQUER: (176, 138, 84),     # a varnish's amber
        JUG_OF_INFINITE_LIQUIDS: (52, 118, 148),  # a jug's deep water blue
        MULTICARD: (168, 92, 118),   # a rose card, the deck's cycling engine
        LIGHTNING_IN_A_BOTTLE: (126, 118, 62),  # a stoppered bottle's stormy
                                                # amber-shot grey-green
        DEEPSEEK: (72, 116, 186),    # a searching blue
        PLUS_CHIPS: (188, 168, 62),   # chips: a warm brass
        PLUS_MULT: (96, 128, 196),    # mult: a steady blue
        PLUS_BREAK: (168, 84, 72),    # break: a struck red
        PLUS_FIX: (74, 148, 124),     # fix: a mended green
        PLUS_DIG: (150, 116, 74),     # dig: an earth brown
        PLUS_REVEAL: (188, 172, 96),  # reveal: a lantern's yellow
        PLUS_XMULT: (152, 96, 208),   # xMult: a deeper violet than +Mult's blue
        PLUS_REROLL: (86, 170, 142),  # reroll: a fresh green, cooler than Reroll
        PLUS_CASH: (110, 168, 72),    # cash: money green
    }
    GLYPHS: ClassVar[dict[int, str]] = {
        DEATH: "D", RECOGNITION: "R", DEJA_VU: "V",
        ANOINTMENT: "A", STRENGTH: "S", SPIRIT: "P",
        CLEANSWEEP: "C", EXPANSION: "E", BRAINSTORM: "B",
        MASS_PRODUCTION: "M", GRACE: "G",
        INACTION: "?", FORESIGHT: "F",
        LANTERN: "N",
        EYEBALL: "Y", DEEP_POCKETS: "K", NASTY_COCKTAIL: "X",
        REROLL: "\u21bb", DYNAMITE: "Z",
        HORSESHOE: "U",
        RECYCLING: "O",
        STORMCLOUD: "W",
        FLOOR_PLANS: "Q",
        TOAD_JUICE: "J",
        LACQUER: "V",
        JUG_OF_INFINITE_LIQUIDS: "Q",
        MULTICARD: "+",
        LIGHTNING_IN_A_BOTTLE: "I",
        DEEPSEEK: "T",
        PLUS_CHIPS: "c",
        PLUS_MULT: "m",
        PLUS_BREAK: "b",
        PLUS_FIX: "f",
        PLUS_DIG: "d",
        PLUS_REVEAL: "r",
        PLUS_XMULT: "x",
        PLUS_REROLL: "\u21ba",
        PLUS_CASH: "$",
    }
    ORDER: ClassVar[list[int]] = [DEATH, RECOGNITION, DEJA_VU, ANOINTMENT,
                                  STRENGTH, SPIRIT, CLEANSWEEP, EXPANSION,
                                  BRAINSTORM, MASS_PRODUCTION, GRACE,
                                  INACTION, FORESIGHT, LANTERN,
                                  EYEBALL, DEEP_POCKETS, NASTY_COCKTAIL,
                                  REROLL, DYNAMITE, HORSESHOE, RECYCLING,
                                  STORMCLOUD, FLOOR_PLANS, TOAD_JUICE,
                                  LACQUER, JUG_OF_INFINITE_LIQUIDS,
                                  MULTICARD, LIGHTNING_IN_A_BOTTLE, DEEPSEEK,
                                  PLUS_CHIPS, PLUS_MULT, PLUS_BREAK, PLUS_FIX,
                                  PLUS_DIG, PLUS_REVEAL,
                                  PLUS_XMULT, PLUS_REROLL, PLUS_CASH]
    # Actions that act on the game itself rather than on a chosen block or card:
    # they need no subject, so selecting one and pressing S uses it straight
    # away (see Game._apply_action). Eyeball takes its subject from the DECK
    # overlay (see Game._pick_deck_card), Deep Pockets and the Nasty Cocktail
    # act on the game at once.
    NO_TARGET: ClassVar[tuple[int, ...]] = (CLEANSWEEP, EXPANSION, BRAINSTORM,
                                            MASS_PRODUCTION, GRACE, INACTION,
                                            FORESIGHT, LANTERN, EYEBALL,
                                            DEEP_POCKETS, NASTY_COCKTAIL,
                                            HORSESHOE, FLOOR_PLANS,
                                            JUG_OF_INFINITE_LIQUIDS)
    # How much MORE a particular action's v2 costs than the ordinary
    # ACTION_UPGRADE_COST, as a multiplier. The Expansion's v2 opens the WHOLE
    # board rather than four squares, so its upgrade is twenty times the price
    # (user request: "make upgrading to the v2 version of the 'expansion' action
    # cost 20x more"). Every action not named here upgrades at the base price.
    UPGRADE_COST_MULTIPLIER: ClassVar[dict[int, int]] = {EXPANSION: 20}
    # The actions aimed at a STRUCTURE instead of at a block or a card (see
    # Game.is_action_target): a reroll is pointed at the level's own furniture,
    # and Dynamite into a structure to dig or reveal it. Every other action
    # still refuses a structure, which is why the target kind is a table rather
    # than a widening of what an action may be aimed at.
    STRUCTURE_TARGET: ClassVar[tuple[int, ...]] = (REROLL, DYNAMITE,
                                                   STORMCLOUD,
                                                   LIGHTNING_IN_A_BOTTLE)
    # The actions that take a structure if there is one, and act on the game
    # itself if there is not (user request: Dynamite unlocks squares "when used
    # with no items selected. or, dig or reveal"). Such an action accepts no
    # target or exactly one; its own handler decides what either means. The
    # Reroll card joined them (user request: "make the item 'reroll' also able to
    # be used to refresh the shop and packs for free, but destroy the item"): on
    # a structure it turns it into another one, and with nothing selected it
    # refreshes whatever the player has open (see Game._action_reroll).
    OPTIONAL_TARGET: ClassVar[tuple[int, ...]] = (DYNAMITE, REROLL)
    # The actions that may be aimed at ANY of the player's items rather than at a
    # block, a card or a part (see Game.is_action_target): the Recycling takes
    # whatever the player wants to put back in the deck — a tool, a passive, a
    # whole card, a component — and the Toad juice whatever they want destroyed.
    # An action is never a target, here or anywhere.
    ANY_TARGET: ClassVar[tuple[int, ...]] = (RECYCLING, TOAD_JUICE, MULTICARD,
                                             RECOGNITION)
    # The cards that take ANY of the player's items AND an action: the six +buff
    # cards (see BUFFS), because half of them teach a CARD a verb and a card is
    # the thing an action is never otherwise aimed at. Every other action refuses
    # an action outright (see Game.is_action_target).
    BUFF_TARGET: ClassVar[tuple[int, ...]] = (PLUS_CHIPS, PLUS_MULT,
                                              PLUS_BREAK, PLUS_FIX, PLUS_DIG,
                                              PLUS_REVEAL, PLUS_XMULT,
                                              PLUS_REROLL, PLUS_CASH)
    # The action aimed at a CARD or a STRUCTURE, whichever the player points it
    # at. It is no longer a table of its own: ANY action that CARRIES a verb is
    # aimed at a structure as well as at whatever its own handler takes (see
    # Game.is_action_target / Action.carried_verbs), which is what makes a
    # verb-buffed card able to open a door — the Multicard and the six +verb
    # cards alike.
    # The action aimed at something the player USES UP ? an action or a tool,
    # never a block or a whole card (a whole card is never played, so there is
    # nothing to make reusable). It is its own table because every other action
    # refuses an action as a target outright (see Game.is_action_target).
    USED_TARGET: ClassVar[tuple[int, ...]] = (LACQUER, DEEPSEEK)
    # The actions that OPEN a structure, and the verbs each one brings (see
    # Game._action_dynamite / _action_stormcloud). A table rather than a tuple
    # in each handler, so the structure's own "Opened by" row is built from the
    # same words the handlers use and can never leave a way in out. It is bound
    # under the class once the Verb table exists (Verb is declared below).
    OPENS: ClassVar[dict[int, tuple]] = {}
    # What using an action costs from the run's ENERGY budget (see
    # Game._apply_action). Actions are one-shot items, so most cost nothing —
    # an action that is still in the table asks for energy on top of itself,
    # and that is the only place the number lives.
    ENERGY: ClassVar[dict[int, int]] = {
        EYEBALL: 1,
        DEEP_POCKETS: 1,
        NASTY_COCKTAIL: 0,   # costs nothing to pour, and gives energy back
        REROLL: 0,           # user request: "(0 energy)"
        DYNAMITE: 2,         # user request: "costs 2 energy"
        HORSESHOE: 1,        # user request: "costs 1 energy"
        RECYCLING: 0,        # user request: "for 0 energy"
        STORMCLOUD: 1,       # user request: "costs 1 energy"
        FLOOR_PLANS: 1,      # user request: "costs 1 energy"
        TOAD_JUICE: 1,       # user request: "costs 1 energy"
        LACQUER: 1,
        JUG_OF_INFINITE_LIQUIDS: 1,   # user request: "1 energy"
        MULTICARD: 1,                 # user request: "costs 1 energy"
        LIGHTNING_IN_A_BOTTLE: 3,     # user request: "3 energy"
        DEEPSEEK: 0,                  # user request: "0 energy"
    }
    # The actions that can be used a LIMITED number of times WITHOUT being
    # discarded: "exhaust N". An ActionItem starts holding N as the
    # Modifier.EXHAUST stacks (see items.ActionItem), each use spends one (see
    # Game._spend_exhaust_use), and the next use after all N are spent discards
    # the card back into the deck.
    EXHAUST: ClassVar[dict[int, int]] = {JUG_OF_INFINITE_LIQUIDS: 2}
    # The cards that are REUSABLE out of the box: their use does not throw them
    # away, so they start holding the Modifier.REUSABLE (see items.ActionItem)
    # and the ordinary fate rule keeps them where they are (see
    # Keyword.survives). User request: "'Multicard' ... (1 target, costs 1
    # energy. reusable)".
    REUSABLE: ClassVar[tuple[int, ...]] = (MULTICARD,)
    # The actions whose text states their own MAGNITUDE, as a template for
    # Action.description: the number comes from the item (a merged Lantern
    # describes itself as drawing four), never from this table.
    MAGNITUDE_TEXT: ClassVar[dict[int, str]] = {
        DEATH: "Sells a chosen block or card for {amount}x its price (v2: 6x).",
        RECOGNITION: "Duplicates any item you own for {amount}x its price.",
        DEJA_VU: "Gives a chosen block +{amount} trigger{s} (v2: +100 triggers).",
        ANOINTMENT: "Gives a chosen block {amount} random effect{s} (v2: gives every block you own one).",
        STRENGTH: "Multiplies every magnitude a chosen item has by {amount}x.",
        SPIRIT: "Destroys a chosen block and applies its scorer at the start of "
                "the next {amount} level{s} (v2: permanently).",
        EXPANSION: "Gives {amount} Board Unit{s} — each opens one locked board "
                   "square you pick (v2: unlocks the whole board instead).",
        BRAINSTORM: "Creates {amount} Reroll card{s}.",
        MASS_PRODUCTION: "Multiplies the resource points this level earns by "
                         "{amount}x (v2: doubles them for the rest of the game).",
        GRACE: "Adds +{amount} xMult to this level (v2: this level's required score "
               "drops to 0).",
        INACTION: "...does nothing? Adds +{amount} max energy per level, for good "
                  "(v2: buys it on the spot).",
        FORESIGHT: "Draws {amount} extra item{s} every roll, for good.",
        DEEPSEEK: "Makes the selected tool cost {amount} less energy "
                  "a use, for good.",
        LANTERN: "Draws {amount} item{s} from the deck, then discards this card.",
        EYEBALL: ("Draws {amount} card{s} of your choice from the deck "
                  "({energy} energy)."),
        DEEP_POCKETS: ("Creates {amount} random pack{s} and destroys {amount} "
                       "random structure{s} ({energy} energy)."),
        NASTY_COCKTAIL: ("Gains {amount} energy for each modifier on this "
                         "card ({energy} energy)."),
        REROLL: ("Rerolls a structure (draw {amount} card{s}), or the open shop "
                 "or pack for free; destroys this card ({energy} energy)."),
        DYNAMITE: ("With nothing selected, opens {amount} random board squares. "
                   "Or digs or reveals a structure ({energy} energy)."),
        HORSESHOE: ("Discards every item you own on the board back into the "
                    "deck, then draws that many plus {amount} "
                    "({energy} energy)."),
        RECYCLING: ("Discards the selected item back into the deck, then draws "
                    "{amount} item{s} ({energy} energy)."),
        STORMCLOUD: ("Breaks, fixes, digs or reveals the selected structure, and "
                     "destroys {amount} other random structure{s} "
                     "({energy} energy)."),
        FLOOR_PLANS: ("Draws {amount} block{s} out of the deck "
                      "({energy} energy)."),
        JUG_OF_INFINITE_LIQUIDS: (
            "Discards every item on the board, including blocks, then draws "
            "{amount} item{s} for each one ({energy} energy)."),
        # Lightning in a Bottle states its own number twice over — the energy it
        # gives and the cards it draws are the same figure (see
        # MAGNITUDES.LIGHTNING_ENERGY).
        LIGHTNING_IN_A_BOTTLE: ("Breaks or digs the selected structure, then "
                                "gains {amount} energy and draws {amount} "
                                "card{s} ({energy} energy)."),
        # The six +buff cards: two payoffs and four verbs, each poured onto the
        # chosen item and kept there (see Action.BUFFS). Their magnitude is the
        # stacks they pour, so a golem-folded one grafts two.
        PLUS_CHIPS: ("Gives the chosen item +" f"{MAGNITUDES.BUFF_CHIPS:g} chips "
                    "at the start of every level, per stack ({amount} stack{s}, "
                    "{energy} energy)."),
        PLUS_MULT: ("Gives the chosen item +" f"{MAGNITUDES.BUFF_MULT:g} mult "
                    "at the start of every level, per stack ({amount} stack{s}, "
                    "{energy} energy)."),
        PLUS_BREAK: ("Teaches the chosen item BREAK: it can be used on a "
                     "structure to break it open ({amount} verb{s}, "
                     "{energy} energy)."),
        PLUS_FIX: ("Teaches the chosen item FIX: it can be used on a structure "
                   "to mend it ({amount} verb{s}, {energy} energy)."),
        PLUS_DIG: ("Teaches the chosen item DIG: it can be used on a structure "
                   "to dig it up ({amount} verb{s}, {energy} energy)."),
        PLUS_REVEAL: ("Teaches the chosen item REVEAL: it can be used on a "
                      "structure to show what is inside ({amount} verb{s}, "
                      "{energy} energy)."),
        # The three that finish the family: same line, one per unit. A Reroll
        # card and a dollar figure are singular figures rather than a per-stack
        # multiple, so their lines say "per stack" and leave the count to the
        # stacks (see MAGNITUDES.BUFF_REROLL / BUFF_CASH).
        PLUS_XMULT: ("Gives the chosen item +"
                     f"{MAGNITUDES.BUFF_XMULT:g} xMult at the start of every "
                     "level, per stack ({amount} stack{s}, {energy} energy)."),
        PLUS_REROLL: ("Gives the chosen item a Reroll card at the start of "
                      "every level, per stack ({amount} stack{s}, "
                      "{energy} energy)."),
        PLUS_CASH: ("Gives the chosen item +$"
                    f"{MAGNITUDES.BUFF_CASH:g} at the end of every level, per "
                    "stack ({amount} stack{s}, {energy} energy)."),
        # The Toad juice states no MAGNITUDE, but its line is a template for the
        # same reason the others are: the energy figure comes from
        # Action.ENERGY, so the number is typed once (and a v2 Toad juice still
        # describes itself, since a template answers both versions).
        TOAD_JUICE: "Destroys a chosen item you own, for good ({energy} energy).",
        LACQUER: ("Makes a chosen tool reusable, for good "
                  "({energy} energy)."),
    }

    @classmethod
    def name(cls, action):
        return cls.NAMES.get(action, "Unknown")

    @classmethod
    def description(cls, action, version=1, amount=None):
        """The action's effect text for the given version (v2 is stronger).

        ``amount`` is the action's own magnitude when it carries one (see
        MAGNITUDES.ACTIONS): the Lantern reads the number IT will draw, so a
        Lantern a golem doubled says four rather than the catalogue's two. An
        action with no magnitude, or none given, describes its catalogue entry.

        Whichever table the line comes from — a v2's own wording, a MAGNITUDE_TEXT
        template or a plain catalogue entry — it is written ONCE and filled from
        the action's own numbers, so a template can live in any of them (the
        Stormcloud's v2 states the energy it costs without typing it twice).
        """
        text = cls.MAGNITUDE_TEXT.get(action)
        if version >= 2:
            text = cls.V2_DESCRIPTIONS.get(action, text)
        if text is not None:
            if not amount:
                amount = cls.MAGNITUDE.get(action, 0)
                if version >= 2:
                    amount = cls.upgraded_amount(action, amount)
            return text.format(amount=f"{amount:g}",
                               s="" if amount == 1 else "s",
                               energy=cls.energy(action))
        if version >= 2:
            return cls.V2_DESCRIPTIONS.get(action, "Unknown action.")
        return cls.DESCRIPTIONS.get(action, "Unknown action.")

    @classmethod
    def upgraded_amount(cls, action, amount):
        """The magnitude this action's v2 would hold.

        An upgrade raises the number an action carries (a Lantern drawing two
        draws four — see Game._upgrade_action). An action whose v2 has its own
        numeric rule scales by V2_MAGNITUDE_RATIO; one whose v2 only changes the
        RULE (a Spirit that becomes permanent, an Expansion that opens the whole
        board) keeps the number it has; an INVERSE magnitude (Recognition's
        price factor) is halved instead of doubled. One answer, read by the
        upgrade and by the info box's Upgrade row alike (see upgrade_text).
        """
        amount = amount or 0
        if not amount:
            return amount
        if action in cls.V2_MAGNITUDE_RATIO:
            return scale_magnitude(amount, cls.V2_MAGNITUDE_RATIO[action])
        if action in cls.V2_DESCRIPTIONS:
            return amount
        if action in cls.INVERSE_MAGNITUDES:
            return scale_magnitude(amount, 0.5)
        return scale_magnitude(amount, 2.0)

    @classmethod
    def upgrade_text(cls, action, amount=0):
        """What this action's v2 does, or None when it has no v2 to buy.

        User request: "if an action has a v2 upgrade, say what that upgraded
        version does in its info pop-up." The answer is the v2 description, so
        there is one place it is written (see V2_DESCRIPTIONS / MAGNITUDE_TEXT)
        and the info box reads it here rather than restating it.

        ``amount`` is the action's own magnitude, quoted at what the upgrade
        would LEAVE it (see upgraded_amount): a Lantern holding two would draw
        four, while a Stormcloud's v2 states a rule instead of a number. An
        action with no v2 at all (see can_upgrade) answers None.
        """
        if not cls.can_upgrade(action):
            return None
        return cls.description(action, 2, cls.upgraded_amount(action, amount))

    @classmethod
    def states_magnitude(cls, action, version=1):
        """True when the action's own line for this version PRINTS its number.

        Every action that carries a magnitude prints it in its own text, so the
        info box's Magnitude row repeats what the card already says. The one
        exception is a v2 whose wording replaces the number with a rule of its own
        (the Stormcloud that destroys nothing): there is no number to read out, so
        the row goes with it.
        """
        if version < 2 or action not in cls.V2_DESCRIPTIONS:
            return True
        return "{amount}" in cls.V2_DESCRIPTIONS[action]

    @classmethod
    def comment(cls, action):
        return cls.COMMENTS.get(action, "")

    @classmethod
    def needs_target(cls, action):
        """True when the action must be given a block/card before it fires.

        A target-free action (see NO_TARGET) affects the player rather than one
        of their pieces, so it can be used the moment it is selected.
        """
        return action not in cls.NO_TARGET

    @classmethod
    def targets_structures(cls, action):
        """True when the action is aimed at a structure (see STRUCTURE_TARGET).

        Everything else is aimed at a block or a card: the target KIND is what
        Game.is_action_target asks about, so an action can never be pointed at
        something its handler would refuse.
        """
        return action in cls.STRUCTURE_TARGET

    @classmethod
    def optional_target(cls, action):
        """True when the action takes a structure OR nothing (see OPTIONAL_TARGET).

        Such an action is used bare to act on the board and pointed at a
        structure to act on that instead, so Game._apply_action accepts no
        target or exactly one — never two.
        """
        return action in cls.OPTIONAL_TARGET

    @classmethod
    def targets_used(cls, action):
        """True when the action is aimed at one of the player's used-up items.

        That is an ACTION or a TOOL (see USED_TARGET): the two kinds whose use
        spends them, and therefore the two a keyword like REUSABLE can change.
        """
        return action in cls.USED_TARGET

    @classmethod
    def grants_a_buff(cls, action):
        """True when the action POURS a buff onto one of the player's items.

        The six +buff cards (see BUFFS) take any of the player's items, an
        ACTION included — teaching a card a verb is half of what they are for —
        so Game.is_action_target asks this before it refuses an action.
        """
        return action in cls.BUFF_TARGET

    @classmethod
    def targets_anything(cls, action):
        """True when the action takes ANY item as its target (see ANY_TARGET).

        Every other action is aimed at one kind of thing — a structure, a block,
        a card, a part — so its handler can name what it refuses. An action that
        acts on an item for its own sake (the Recycling) takes whatever the
        player points at, and Game.is_action_target asks this instead.
        """
        return action in cls.ANY_TARGET

    @classmethod
    def opens_with(cls, action):
        """The verbs an action opens a structure with (see OPENS).

        The empty tuple for an action that opens nothing, so a caller can ask
        without knowing which actions the table covers.
        """
        return cls.OPENS.get(action, ())

    @classmethod
    def carried_verbs(cls, item):
        """The verbs an action ITEM opens a structure with, in Verb.ORDER.

        The catalogue's own (see OPENS) plus the ones it has LEARNED from the
        cards it ate (see Modifier.GAINED_VERB and Game._action_multicard), which
        is what turns the Multicard into a tool: it starts with none and grows
        the verbs of the tools it cycles. Verb is declared after this class, so
        it is looked up when the question is asked rather than when the class is
        written.
        """
        verbs = set(cls.opens_with(getattr(item, "value", None)))
        verbs.update(Modifier.verbs(item))
        return [verb for verb in Verb.ORDER if verb in verbs]

    @classmethod
    def energy(cls, action):
        """What USING this action costs from the run's energy (0 for most).

        Energy is the run's budget (see MAX_ENERGY): the four tools spend it to
        open structures, and the newer actions ask for it too (see
        Game._apply_action). An action missing from the table costs nothing,
        which is every action before them — and a free action is the one that
        is spent by being used (see consumes).
        """
        return cls.ENERGY.get(action, 0)

    @classmethod
    def consumes(cls, action):
        """True when the action is DESTROYED by being used — and it always is.

        User request: "items that are not reusable should be discarded after use.
        this is what the 'reusable' keyword does: items with this keyword are not
        discarded after use." So EVERY action is a one-shot: the energy it charges
        buys the use, not a second one, and the Reusable modifier is the only
        thing that keeps a card in hand (see Keyword.survives). This is the
        MECHANIC; whether a tile PRINTS the word is states_fate's question.
        """
        return True

    @classmethod
    def states_fate(cls, action, energy=None):
        """True when the action's tile prints "consume" (see Keyword.of).

        User request: "the ONLY cards that should have this keyword are cards
        that were originally actions, and tools that cost 0 energy." So a FREE
        action says "consume" — using it costs the run nothing and spends the card
        — and an action that charges energy says nothing about its fate: its
        energy already says what a use costs. The fate itself is the Reusable
        rule, which every used action obeys (see consumes).

        The keyword follows the action's CATALOGUE price, not a DeepSeek
        discount: an item DeepSeek made cost 0 energy does not gain "consume"
        (user request: "when deepseek makes an item cost 0 energy, don't give
        the 'consume' keyword to it"). ``energy`` is the catalogue price when
        given; Keyword.of passes no discount.
        """
        cost = cls.energy(action) if energy is None else energy
        return cost == 0

    @classmethod
    def can_upgrade(cls, action):
        """True when v2 means something for this action.

        User request: "only show the 'v1' UI on a card if that card can be
        upgraded." An upgrade either swaps in a stronger v2 (V2_DESCRIPTIONS) or
        DOUBLES the action's own MAGNITUDE (a Horseshoe drawing six instead of
        three — see Game._upgrade_action), so an action with neither has nothing
        to sell the player: it is played at the only version it has, and the card
        never wears a version tag nor offers the upgrade. This is the question
        about the CARD TYPE; whether a particular tile may be upgraded right now
        (owned, and not yet at v2) is Game.can_buy_action_upgrade, which the
        UPGRADE tile and the purchase both ask.
        """
        return action in cls.V2_DESCRIPTIONS or bool(cls.MAGNITUDE.get(action))

    @classmethod
    def upgrade_cost_multiplier(cls, action):
        """How many times the base upgrade price taking this action to v2 costs.

        One for every action but the ones written down in
        UPGRADE_COST_MULTIPLIER (the Expansion's whole-board v2 is twenty times
        the ordinary price — user request: "make upgrading to the v2 version of
        the 'expansion' action cost 20x more"). The mirror of that is an action
        the shop rolls already upgraded: the saving it hands over is its own
        upgrade's price (see Game._v2_shelf_note), so this is the one number
        every reader of the price asks.
        """
        return cls.UPGRADE_COST_MULTIPLIER.get(action, 1)

    @classmethod
    def cycle(cls, action):
        idx = cls.ORDER.index(action) if action in cls.ORDER else 0
        return cls.ORDER[(idx + 1) % len(cls.ORDER)]


# Bind the action magnitudes back onto the class, exactly as the effect and
# scorer tables are bound above: an action's number is the ONE place its
# strength lives, so an upgrade or a golem changes the number and nothing else
# has to know what it means. The Lantern's catalogue line is generated from it
# too, so the number is typed once (MAGNITUDES.LANTERN_DRAWS). The three
# energy-costing actions' lines are generated the same way, from the number of
# cards/packs/energy they carry and from Action.ENERGY.
Action.MAGNITUDE = {
    Action.DEATH: MAGNITUDES.DEATH_SELL_MULTIPLIER,
    Action.RECOGNITION: MAGNITUDES.RECOGNITION_PRICE_FACTOR,
    Action.DEJA_VU: MAGNITUDES.DEJA_VU_TRIGGERS,
    Action.ANOINTMENT: MAGNITUDES.ANOINTMENT_EFFECTS,
    Action.STRENGTH: MAGNITUDES.STRENGTH_FACTOR,
    Action.SPIRIT: MAGNITUDES.SPIRIT_RUNS,
    Action.EXPANSION: MAGNITUDES.EXPANSION_BOARD_UNITS,
    Action.BRAINSTORM: MAGNITUDES.BRAINSTORM_REROLLS,
    Action.MASS_PRODUCTION: MAGNITUDES.MASS_PRODUCTION_FACTOR,
    Action.GRACE: MAGNITUDES.GRACE_XMULT,
    Action.INACTION: MAGNITUDES.INACTION_ENERGY,
    Action.FORESIGHT: MAGNITUDES.FORESIGHT_DRAWS,
    Action.LANTERN: MAGNITUDES.LANTERN_DRAWS,
    Action.EYEBALL: MAGNITUDES.EYEBALL_DRAWS,
    Action.DEEP_POCKETS: MAGNITUDES.DEEP_POCKETS_PACKS,
    Action.NASTY_COCKTAIL: MAGNITUDES.COCKTAIL_ENERGY_PER_MODIFIER,
    Action.REROLL: MAGNITUDES.REROLL_DRAWS,
    Action.DYNAMITE: MAGNITUDES.DYNAMITE_SQUARES,
    Action.HORSESHOE: MAGNITUDES.HORSESHOE_EXTRA_DRAWS,
    Action.RECYCLING: MAGNITUDES.RECYCLING_DRAWS,
    Action.STORMCLOUD: MAGNITUDES.STORMCLOUD_DESTROYS,
    Action.FLOOR_PLANS: MAGNITUDES.FLOOR_PLANS_BLOCKS,
    Action.JUG_OF_INFINITE_LIQUIDS: MAGNITUDES.JUG_DRAWS_PER_DISCARD,
    Action.LIGHTNING_IN_A_BOTTLE: MAGNITUDES.LIGHTNING_ENERGY,
    # The six +buff cards: the STACKS one use pours (see Action.BUFFS).
    Action.PLUS_CHIPS: MAGNITUDES.BUFF_STACKS,
    Action.PLUS_MULT: MAGNITUDES.BUFF_STACKS,
    Action.PLUS_BREAK: MAGNITUDES.BUFF_STACKS,
    Action.PLUS_FIX: MAGNITUDES.BUFF_STACKS,
    Action.PLUS_DIG: MAGNITUDES.BUFF_STACKS,
    Action.PLUS_REVEAL: MAGNITUDES.BUFF_STACKS,
    Action.PLUS_XMULT: MAGNITUDES.BUFF_STACKS,
    Action.PLUS_REROLL: MAGNITUDES.BUFF_STACKS,
    Action.PLUS_CASH: MAGNITUDES.BUFF_STACKS,
    Action.DEEPSEEK: MAGNITUDES.DEEPSEEK_DISCOUNT,
}
Action.DESCRIPTIONS[Action.DEATH] = Action.description(Action.DEATH)
Action.DESCRIPTIONS[Action.RECOGNITION] = Action.description(Action.RECOGNITION)
Action.DESCRIPTIONS[Action.DEJA_VU] = Action.description(Action.DEJA_VU)
Action.DESCRIPTIONS[Action.ANOINTMENT] = Action.description(Action.ANOINTMENT)
Action.DESCRIPTIONS[Action.STRENGTH] = Action.description(Action.STRENGTH)
Action.DESCRIPTIONS[Action.SPIRIT] = Action.description(Action.SPIRIT)
Action.DESCRIPTIONS[Action.EXPANSION] = Action.description(Action.EXPANSION)
Action.DESCRIPTIONS[Action.BRAINSTORM] = Action.description(Action.BRAINSTORM)
Action.DESCRIPTIONS[Action.MASS_PRODUCTION] = Action.description(
    Action.MASS_PRODUCTION)
Action.DESCRIPTIONS[Action.GRACE] = Action.description(Action.GRACE)
Action.DESCRIPTIONS[Action.INACTION] = Action.description(Action.INACTION)
Action.DESCRIPTIONS[Action.FORESIGHT] = Action.description(Action.FORESIGHT)
Action.DESCRIPTIONS[Action.DEEPSEEK] = Action.description(Action.DEEPSEEK)
Action.DESCRIPTIONS[Action.LANTERN] = Action.description(Action.LANTERN)
Action.DESCRIPTIONS[Action.EYEBALL] = Action.description(Action.EYEBALL)
Action.DESCRIPTIONS[Action.DEEP_POCKETS] = Action.description(Action.DEEP_POCKETS)
Action.DESCRIPTIONS[Action.NASTY_COCKTAIL] = Action.description(
    Action.NASTY_COCKTAIL)
Action.DESCRIPTIONS[Action.REROLL] = Action.description(Action.REROLL)
Action.DESCRIPTIONS[Action.DYNAMITE] = Action.description(Action.DYNAMITE)
Action.DESCRIPTIONS[Action.HORSESHOE] = Action.description(Action.HORSESHOE)
Action.DESCRIPTIONS[Action.RECYCLING] = Action.description(Action.RECYCLING)
Action.DESCRIPTIONS[Action.STORMCLOUD] = Action.description(Action.STORMCLOUD)
Action.DESCRIPTIONS[Action.FLOOR_PLANS] = Action.description(Action.FLOOR_PLANS)
Action.DESCRIPTIONS[Action.TOAD_JUICE] = Action.description(Action.TOAD_JUICE)
Action.DESCRIPTIONS[Action.LACQUER] = Action.description(Action.LACQUER)
Action.DESCRIPTIONS[Action.JUG_OF_INFINITE_LIQUIDS] = Action.description(
    Action.JUG_OF_INFINITE_LIQUIDS)
Action.DESCRIPTIONS[Action.LIGHTNING_IN_A_BOTTLE] = Action.description(
    Action.LIGHTNING_IN_A_BOTTLE)
for _buff_value in (Action.PLUS_CHIPS, Action.PLUS_MULT,
                    Action.PLUS_BREAK, Action.PLUS_FIX,
                    Action.PLUS_DIG, Action.PLUS_REVEAL,
                    Action.PLUS_XMULT, Action.PLUS_REROLL,
                    Action.PLUS_CASH):
    Action.DESCRIPTIONS[_buff_value] = Action.description(_buff_value)
# The Multicard names three figures of its own, so its line is built from them
# (and from the energy it charges) instead of typing any of them twice. It is
# also written to FIT the codex box (see ui.COLLECTION_DESC_LINES), which is why
# the four verbs share one slash-separated word.
Action.DESCRIPTIONS[Action.MULTICARD] = (
    f"Puts a card back in the deck, draws {MAGNITUDES.MULTICARD_DRAWS}, gains "
    f"{MAGNITUDES.MULTICARD_ENERGY} energy. Steals each break/fix/dig/reveal "
    f"it had, {MAGNITUDES.MULTICARD_VERB_CHANCE:g} each "
    f"({Action.energy(Action.MULTICARD)} energy).")
# Tesseract's line states its own number too, so it is built from MAGNITUDES
# instead of typing the same figure in two places.
Card.DESCRIPTIONS[Card.TESSERACT] = (
    f"Every Reroll card you use permanently adds "
    f"+{MAGNITUDES.TESSERACT_REROLL_XMULT:g} xMult, applied at the end of "
    "each level")


# The rate a resource pack pays an option at: twice what a trigger of the
# scorer would bank, so a Picky option at its default magnitude (0.5 of a
# point) is worth one whole structure point.
RESOURCE_PACK_FACTOR = 2.0


class Pack:
    """An item pack: a bundle of offers the player buys and keeps part of.

    A pack is a shelf offer like a component or a card, except that what it
    hands over is a CHOICE: buying one opens it, the player is shown the
    options its size deals out (see SIZE_OPTIONS), and keeps SIZE_KEEP of them.
    A pack's TYPE says what its options are — an effect pack offers effects,
    a card pack offers cards, a part pack offers any component part (an effect
    or a scorer, the pieces a block is assembled from — a block rolls its own
    shape, so no pack deals shapes), and a RANDOM pack offers anything any other
    pack might, mixed.

    Two rules cut across the types:
    * an ACTION gained from anywhere — the SHOP counter, or a structure that
      hands one over — joins the ACTION AREA like one bought anywhere else: it is
      a card in hand to be used when the player wants it, and it takes an action
      slot (user request: "make action packs not need their actions to be used
      on the spot"). A full action area refuses the pick and the option is kept;
    * a RESOURCE pack offers resource points rather than items, each worth
      RESOURCE_PACK_FACTOR times what a trigger of that scorer banks, rolled at
      that scorer's own magnitude — so a Picky option at its default magnitude
      is worth 2 x 0.5 = 1 structure point.
    """
    SHAPE = 0
    EFFECT = 1
    SCORER = 2
    PART = 3
    BLOCK = 4
    CARD = 5
    # (6 was the ACTION pack: the drawer of actions the CABINET structure
    # opened. Both went (user request: "remove the cabinet structure and
    # action pack"), so the number is never handed to a pack again. A loose
    # tool is a KIND of loose goods, not a pack: see TOOL_KIND.)
    RESOURCE = 7
    RANDOM = 8
    # The one-shot tools and the passive items (user request: the brick, the
    # match and concrete): a pack is where they are found, so a level's
    # structures can hand over something to use up.
    TOOL = 9
    # COMMENTED OUT with the modifier pack (user request: "remove modifier pack
    # and reliquary"): its modifier items were converted into tools (see
    # Tool.GOLDEN and the other modifier tools), so the pack type is gone and
    # the number 10 is never handed to a pack again.
    # MODIFIER = 10

    # A loose TOOL for sale on the SHOP counter (see SHELF_KINDS) and a kind a
    # RANDOM pack may deal: a string, because it is not a pack type. It was the
    # Action Pack's before the pack went, and it now draws from the COMBINED
    # family — an old action or an old tool (user request: "make sure all items
    # that give "actions" instead give tools (which is the combined group of the
    # old actions, plus the old tools)"; see components.tool_grant_pool).
    TOOL_KIND: ClassVar[str] = "tool"

    NAMES: ClassVar[dict[int, str]] = {
        SHAPE: "Shape Pack",
        EFFECT: "Effect Pack",
        SCORER: "Scorer Pack",
        PART: "Part Pack",
        BLOCK: "Block Pack",
        CARD: "Card Pack",
        RESOURCE: "Resource Pack",
        RANDOM: "Random Pack",
        TOOL: "Tool Pack",
        # MODIFIER: "Modifier Pack",
    }
    # What a pack of this type offers. Shown in the sidebar and in the codex.
    DESCRIPTIONS: ClassVar[dict[int, str]] = {
        SHAPE: "A choice of shapes to assemble into blocks.",
        EFFECT: "A choice of effects, each at its own rolled strength.",
        SCORER: "A choice of scorers, each at its own rolled amount.",
        PART: "A choice of parts: effects and scorers mixed.",
        BLOCK: "A choice of ready-made blocks.",
        CARD: "A choice of cards.",
        RESOURCE: f"A choice of resource points: each option is worth "
                  f"{RESOURCE_PACK_FACTOR:g}x what a trigger of that scorer "
                  f"banks.",
        RANDOM: "A choice of anything another pack might hold, mixed.",
        TOOL: "A choice of tools and passive items.",
        # MODIFIER: ("A choice of modifiers: keep one and pour it onto an item of "
        #            "your own to change it for good."),
    }
    # The five sizes, as (options dealt, options kept). A bigger pack deals out
    # more options, and mega and giga let the player keep a second one.
    NORMAL = 0
    BIG = 1
    JUMBO = 2
    MEGA = 3
    GIGA = 4

    SIZE_NAMES: ClassVar[dict[int, str]] = {
        NORMAL: "Normal", BIG: "Big", JUMBO: "Jumbo", MEGA: "Mega", GIGA: "Giga",
    }
    SIZE_OPTIONS: ClassVar[dict[int, int]] = {
        NORMAL: 3, BIG: 4, JUMBO: 5, MEGA: 5, GIGA: 6,
    }
    SIZE_KEEP: ClassVar[dict[int, int]] = {
        NORMAL: 1, BIG: 1, JUMBO: 1, MEGA: 2, GIGA: 2,
    }
    SIZE_ORDER: ClassVar[list[int]] = [NORMAL, BIG, JUMBO, MEGA, GIGA]
    # What a size multiplies the pack's price by (see main.pack_price). The
    # baseline is one option's own value, and the multiplier is where the
    # CHOICE lives: a normal pack charges for one option while handing out the
    # best of three, and each size up charges a little more for a better pick
    # (and, from mega on, for a second one) without ever reaching what that
    # many loose purchases would cost.
    SIZE_PRICE_FACTORS: ClassVar[dict[int, float]] = {
        NORMAL: 1.0, BIG: 1.35, JUMBO: 1.7, MEGA: 2.5, GIGA: 3.1,
    }
    # Face colours and fallback glyphs for the pack tiles (one per type).
    COLORS: ClassVar[dict[int, tuple]] = {
        SHAPE: (90, 140, 200),    # blueprint blue
        EFFECT: (160, 90, 190),   # effect violet
        SCORER: (200, 140, 60),   # scoring amber
        PART: (110, 170, 120),    # assembly green
        BLOCK: (150, 110, 90),    # built-block brown
        CARD: (190, 70, 110),     # card magenta
        RESOURCE: (170, 170, 70),  # resource ochre
        RANDOM: (120, 120, 130),  # anything grey
        TOOL: (140, 156, 172),    # a working tool's steel
        # MODIFIER: (146, 122, 176),  # a graft's violet
    }
    GLYPHS: ClassVar[dict[int, str]] = {
        SHAPE: "S", EFFECT: "E", SCORER: "C", PART: "P", BLOCK: "B",
        CARD: "D", RESOURCE: "R", RANDOM: "?", TOOL: "T",
        # MODIFIER: "+",
    }
    ORDER: ClassVar[list[int]] = [SHAPE, EFFECT, SCORER, PART, BLOCK, CARD,
                                  RESOURCE, RANDOM, TOOL]
    # The types a RANDOM PACK TYPE draw may yield — the counter's packs and a
    # random-pack action's pack both draw from here. The SHAPE pack is left out
    # (user request: "make shapes not obtainable through structures"): a block
    # rolls its own shape when it is created (see rolling.roll_shape), so a
    # shape component is not something the game deals to a player any more. The
    # type itself stays in ORDER so a save that already holds a Shape Pack can
    # still open it, and the collection still lists it.
    DEALABLE: ClassVar[tuple] = (EFFECT, SCORER, PART, BLOCK, CARD,
                                 RESOURCE, RANDOM, TOOL)
    # How rare each pack type is (see Rarity). The tier follows what the type
    # hands over, not the price (which moves with the pack's SIZE): the packs of
    # loose PARTS and points are the ordinary goods, the ones that deal finished
    # items are dearer, and the random pack — which can hold anything any other
    # pack can — is the one Epic.
    RARITIES: ClassVar[dict[int, int]] = {
        SHAPE: Rarity.COMMON, PART: Rarity.COMMON, RESOURCE: Rarity.COMMON,
        EFFECT: Rarity.UNUSUAL, SCORER: Rarity.UNUSUAL, BLOCK: Rarity.UNUSUAL,
        TOOL: Rarity.UNUSUAL,
        CARD: Rarity.RARE,
        # MODIFIER: Rarity.RARE,
        RANDOM: Rarity.EPIC,
    }
    # The types a RANDOM pack draws from, and the ones a PART pack draws from.
    # A random pack offers anything another pack might, so it includes the
    # resource points; the two "meta" types (part and random) are never an
    # option's own type. Neither pool holds a SHAPE pack any more (user request:
    # "make shapes not obtainable through structures"): a block rolls its own
    # shape when it is created (see rolling.roll_shape), so a shape component is
    # not something a structure can hand out. The SHAPE pack itself stays in the
    # catalogue so a save that already holds one still opens.
    # A loose TOOL is in the mix too, as the kind the counter deals (see
    # TOOL_KIND): a random pack may still hand one over — an old action or an
    # old tool, whichever the combined family draws (see tool_grant_pool) — even
    # though no pack is made of actions any more.
    RANDOM_SOURCES: ClassVar[tuple] = (EFFECT, SCORER, BLOCK, CARD,
                                       TOOL_KIND, RESOURCE, TOOL)
    PART_SOURCES: ClassVar[tuple] = (EFFECT, SCORER)

    @classmethod
    def name(cls, pack_type):
        return cls.NAMES.get(pack_type, "Unknown Pack")

    @classmethod
    def description(cls, pack_type):
        return cls.DESCRIPTIONS.get(pack_type, "Unknown pack.")

    @classmethod
    def size_name(cls, size):
        return cls.SIZE_NAMES.get(size, "Normal")

    @classmethod
    def options(cls, size):
        """How many options a pack of this size deals out."""
        return cls.SIZE_OPTIONS.get(size, 3)

    @classmethod
    def keep(cls, size):
        """How many of them the player keeps."""
        return cls.SIZE_KEEP.get(size, 1)

    @classmethod
    def size_description(cls, size):
        """The one-line rule of a size, e.g. "keep 2 of 5"."""
        return f"keep {cls.keep(size)} of {cls.options(size)}"

    @classmethod
    def next_size(cls, size):
        """The size one step up the ladder, or None at the top (see GIGA).

        What a paid size upgrade buys (user request: "the player can upgrade any
        pack's size for a certain price"): see Game.pack_upgrade_cost /
        _upgrade_pack_size.
        """
        try:
            index = cls.SIZE_ORDER.index(size)
        except ValueError:
            return None
        if index + 1 >= len(cls.SIZE_ORDER):
            return None
        return cls.SIZE_ORDER[index + 1]

    # --- What the SHOP structure's counter deals -----------------------------
    # The KINDS a loose offer (not a pack) can be, on the shelf the game had
    # before the level took the structures over (user request: "the original shop
    # from before the game restructure"). Which kind comes up is decided by its
    # RARITY, like everything else that is drawn: the kinds are this counter's
    # pool and each is weighted by its own tier (see Rarity.of_kind -> Pack.rarity
    # and main.rarity_weighted_choice), so the plain blocks and effects the
    # player can always use come up most and the rare cards least (user request:
    # "make the frequency of everything in the collection change based on its
    # rarity, including in the shop"). A SHAPE is not one of them any more: a
    # block rolls its own shape when it is made, so the counter never sells a
    # shape component (user request: "make shapes not obtainable through
    # structures" — the counter is opened through the SHOP structure).
    #
    # A loose TOOL is the one kind here that is not a pack type: the ACTION
    # PACK was taken out (user request: "remove the cabinet structure and action
    # pack"), but the counter still sells one loose tool on its own now and then
    # — an old action or an old tool (see tool_grant_pool) — so its kind is
    # TOOL_KIND and it carries the tier the pack used to have (see kind_rarity).
    SHELF_KINDS: ClassVar[tuple] = (CARD, SCORER, BLOCK, TOOL_KIND, EFFECT)

    @classmethod
    def kind_rarity(cls, kind):
        """The tier a KIND of loose goods carries (see SHELF_KINDS).

        Every kind is a pack TYPE and reads Pack.RARITIES, but a loose TOOL is
        not a pack any more: it keeps the tier the Action Pack had, Rare, so the
        counter's mix and a random pack's are exactly what they were.
        """
        if kind == cls.TOOL_KIND:
            return Rarity.RARE
        return cls.rarity(kind)

    @classmethod
    def color(cls, pack_type):
        return cls.COLORS.get(pack_type, (120, 120, 130))

    @classmethod
    def rarity(cls, pack_type):
        """How rare a pack of this type is (see RARITIES); Common if no row.

        A pack is priced by its SIZE (see SIZE_PRICE_FACTORS), so its tier is
        not its price's: it follows what the type HANDS OVER, the same way a
        structure's does.
        """
        return cls.RARITIES.get(pack_type, Rarity.COMMON)

    @classmethod
    def glyph(cls, pack_type):
        return cls.GLYPHS.get(pack_type, "?")


# The marker pack_type of the SHAPE pop-up S opens with nothing selected (see
# items.shape_pick_pack / Game._open_shape_pick): a pack whose options are the
# shapes a plain block can be built with. It is a string marker, never a
# components.Pack constant, exactly like a ball or a marble pack — nothing that
# asks "what kind of pack is this?" mistakes it for a shelf pack.
SHAPE_PICK_PACK = "shape"


# --- Magnitudes -------------------------------------------------------------
# Every scalable value in the game (a scorer's amount, a piston's launch speed)
# is a MAGNITUDE rolled around its average when the item is created. One STEP is
# 10% of the average, so a magnitude always moves in proportion to itself, and
# the deviation x from the average is CONTINUOUS — any real number of steps, not
# a whole one — with probability falling off as 1/(x^2 + MAGNITUDE_SPREAD). The
# shape is a Cauchy distribution (whose scale is the SQUARE ROOT of the spread),
# which is sampled exactly rather than by rejection: the scaled tangent of a
# uniform angle IS that distribution's inverse (see main.roll_magnitude).
#
# User request: "remove the cap on magnitudes and allow them to be negative."
# The draw is UNCAPPED: the angle runs all the way to +/- 90 degrees and the
# tangent to the whole real line, so a magnitude can land below its average by
# more than the whole of it — about 2.1% of rolls come out NEGATIVE — and there
# is no floor to catch them (see rolling.roll_magnitude).
MAGNITUDE_STEP_FRACTION = 0.1
MAGNITUDE_STEP_DIVISOR = 10  # 1 / MAGNITUDE_STEP_FRACTION, as a whole number
                             # for exact step arithmetic (average / 10)
# The "spread" in the deviation's 1/(x^2 + spread) falloff, and the Cauchy
# scale it implies (the scale is its square root). User request: "make the
# cauchy distribution 3x as strict (closer to average)." The old scale of 2 is
# now 2/3, so the squared spread is 4/9 and rolls cluster three times closer to
# the average.
MAGNITUDE_SPREAD = 4 / 9
MAGNITUDE_SCALE = math.sqrt(MAGNITUDE_SPREAD)
# The widest deviation a PRICE rolls to, in steps (see rolling.roll_price): a
# price is not a magnitude — nothing in the run is built from it — so it keeps
# the old +/- 80% cap while every magnitude rolls free. Public so the sampler
# (main.py) and the distribution's tests share one definition of the range.
MAGNITUDE_MAX_STEPS = 8
# That same cap as an ANGLE: drawing one uniformly in +/- this and taking the
# scaled tangent lands a deviation on the 1/(x^2 + MAGNITUDE_SPREAD) curve
# above, truncated and renormalised to the cap.
MAGNITUDE_ATAN_LIMIT = math.atan(MAGNITUDE_MAX_STEPS / MAGNITUDE_SCALE)

# --- The NEGATIVE modifier ---------------------------------------------------
# User request: "make all items have a 3% chance to have the "negative"
# modifier: all of that item's magnitudes are multiplied by -2, unless it would
# break that item (ex. don't multiply the "lucky" scorer's probability of giving
# +20 mult by -2 because that would make no sense, and don't multiply the
# "satoru gojo"s magnitude of 2x every marble obtained by -2 because
# multiplying every marble by -4 makes no sense, instead just multiply it by 2).
# The idea of this is that if the player has both negative chips and mult, they
# will multiply to a positive number and the game will still function, creating
# tension because the player needs either both or neither of them to be
# negative."
#
# Every item is BORN negative NEGATIVE_CHANCE of the time (see
# rolling.roll_negative_modifier). What that does to a magnitude depends on what
# the number MEANS: a score payoff is paid the other way (NEGATIVE_FACTOR), and
# anything else — a chance, a count, a factor, a speed — is doubled instead
# (NEGATIVE_DOUBLE_FACTOR), because a coin that comes up heads -66% of the time,
# or a block that hands over -4 cards, is not an item any more (see
# magnitude_is_signed, which draws that line).
#
# NEGATIVE_FACTOR is -6 for balance (user request: "set NEGATIVE_FACTOR to -6,
# keep NEGATIVE_DOUBLE_FACTOR the same"). The run's score is the PRODUCT of its
# chips and its mult; a negative product keeps its sign and raises its
# magnitude to the score exponent (-|chips * mult|^exponent, since a negative
# number cannot be raised to a fractional power — see Game._compute_total_score),
# so a pivot to two negatives is all-or-nothing: one axis negative sinks the
# run, and the pivot only beats playing the same items positive once the flipped
# magnitudes have cancelled the base (30 chips / 4 mult) with something left
# over. That break-even is n = 2/(|f| - 1) negative items per axis — 6× needs
# one per axis to already pay (30*6 - 30 = 150 chips, 4*6 - 4 = 20 mult, 3000
# against the 480 two positive blocks pay), which is what makes a negative
# payoff worth committing to at the 3% it is dealt at. The doubling for the
# numbers that cannot be flipped is unchanged.
NEGATIVE_CHANCE = 0.1
NEGATIVE_FACTOR = -6.0
NEGATIVE_DOUBLE_FACTOR = 2.0
# Packs and structures carry no magnitude of their own, so they roll their own
# born modifiers (see rolling.roll_pack_structure_modifiers): a 3% chance of
# NEGATIVE, a 3% chance of GOLDEN and a 1% chance of DIAMOND. Golden and diamond
# are mutually exclusive, while NEGATIVE can ride on either.
PACK_STRUCTURE_NEGATIVE_CHANCE = 0.03
PACK_STRUCTURE_GOLDEN_CHANCE = 0.03
PACK_STRUCTURE_DIAMOND_CHANCE = 0.01


def magnitude_step(average):
    """The size of one deviation step for a value whose average is `average`.

    Exactly a tenth of the average, NEVER rounded: a +Chips scorer averages 30
    chips and steps by 3, an xMult averages 1.5 and steps by 0.15, and a +Mult
    scorer averages 4 and steps by 0.4 — rounding that to a whole 1 would
    stretch the whole distribution (the widest +Mult roll would be 12 instead
    of 7.2, i.e. a 25% step rather than the 10% every other magnitude uses).
    The division keeps the step exact for a whole average (30 / 10 is exactly
    3, where 30 * 0.1 is not). A value with no average (a scorer whose amount
    is unused, such as Start or Lucky) has no step and is never rolled.
    """
    if not average:
        return 0
    return average / MAGNITUDE_STEP_DIVISOR


def magnitude_precision(average):
    """The decimals a rolled value of this average is written with.

    A magnitude's deviation moves in a tenth of a step (1% of the average), so
    two significant digits past the average's own scale are all a roll can
    mean. Rounding there is SCALE-FREE — it keeps 0.0137 for a 0.01-average
    Voyager exactly as it keeps 36.6 for a 30-chip scorer — and it strips the
    float dust of the (10 + x)/10 arithmetic, so a rolled value prints, prices
    and saves as the clean number it is meant to be rather than as
    36.60000000000001.
    """
    if not average:
        return 0
    return max(0, 3 - math.floor(math.log10(abs(average))))


def magnitude_deviation(average, magnitude, precision=None):
    """The "(+2)" / "(-1)" / "(0)" a magnitude is described with, or "".

    Written RIGHT AFTER the magnitude it belongs to ("Adds +6 mult (+2) when
    touched") instead of at the end of the sentence, and the sidebar colours it
    (green above average, red below, grey for exactly average — see
    ui.draw_item_info). It is rounded to the same precision the number it sits
    next to is written with — a magnitude's own (see magnitude_precision), or
    the ``precision`` a caller passes for a number it formats itself (a
    resource-point count prints three decimals, see points_text) — so the token
    always adds up with the value beside it. A value with no average has no
    deviation to show.
    """
    if not average or magnitude is None:
        return ""
    if precision is None:
        precision = magnitude_precision(average)
    diff = round(magnitude - average, precision)
    if not diff:
        return " (0)"
    # Written out at the precision the number beside it is written at, not with
    # "%g": that keeps six significant digits and no more, which was enough
    # while a roll stayed inside +/- 80% of its average and is not once a
    # magnitude may roll anywhere at all (user request: "remove the cap on
    # magnitudes and allow them to be negative"). Trailing zeros are trimmed so
    # a whole deviation still reads "(+2)".
    text = f"{diff:+.{precision}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return f" ({text})"


def points_text(points):
    """A resource-point count as a decimal, rounded to three places.

    The count lands on the step of a rolled magnitude, so it is not on any
    small fraction's grid: a Rubble trigger banks 1 point at the average
    (1 x 1), 1.1 one step up, 1.4 four steps up — and a Picky roll of 1.1
    banks 0.55, half a step above its own average. A fraction with a small
    denominator states those dishonestly (limit_denominator(6) reads 1.1/3 as
    "1 1/6"), and the deviation printed next to the count has to add up with
    it. Three places is finer than the smallest step (a tenth of a point) and
    absorbs float noise from a bank that has been added up over many triggers.
    """
    return f"{round(points, 3):g}"


def resource_points_for(scorer, amount):
    """The resource points ONE trigger of a scorer banks, at its own magnitude.

    A trigger banks its magnitude times its scorer's rate — a point a unit
    for Shreds and Rubble, half a point a unit for Picky (see
    Scorer.RESOURCE_RATE) — and one whole point converts into that scorer's
    reward (see RESOURCE_THRESHOLD). So an average Rubble block banks a point a
    trigger and a rolled 1.4 banks 1.4.
    """
    return (amount or 0) * Scorer.RESOURCE_RATE.get(scorer, 0.0)


def resource_bank_note(scorer):
    """The clause a resource scorer's description ends with: when it banks.

    User request: "in each one's info pop-up, say that its points are banked
    each level, not each roll." Shreds, Rubble and Picky bank POINTS and Parts
    banks whole COMPONENTS (see Scorer.RESOURCE_RATE), and in both cases the
    bank is only emptied when the level is continued: a level's gains are
    committed once, at Game._continue_run, never per roll (see
    Game._commit_resource_points and the Parts loop in _continue_run). The
    clause names no noun of its own so it is true of both, and fits the codex's
    five-line box whatever it follows.

    Returns "" for every other scorer — nothing else banks anything.
    """
    if scorer in (Scorer.SHREDS, Scorer.RUBBLE, Scorer.PICKY, Scorer.PARTS):
        return "Banked each level, not each roll"
    return ""


def resource_points_deviation(scorer, amount=None):
    """The "(+0.2)" token for a resource-point count, or "" when unrolled.

    A resource-point description states the deviation of the POINT count it
    shows, not of the scorer's own magnitude, so the token always adds up with
    the number it sits next to: a Rubble block rolled to 1.4 banks 0.7 points,
    which is (+0.2) over the 0.5 average, even though its magnitude is (+0.4)
    over 1. A missing amount (a catalogue description) states no token at all,
    exactly as a scorer's own average states "" from magnitude_deviation.
    """
    average = resource_points_for(scorer, Scorer.DEFAULT_AMOUNT.get(scorer, 0))
    if not average or not amount:
        return ""
    # The count is written with points_text's three decimals, so the token is
    # rounded to the same three: they have to add up on screen.
    return magnitude_deviation(average, resource_points_for(scorer, amount),
                               precision=3)


def scorer_magnitude_deviation(scorer, amount):
    """The deviation token for a scorer's own amount ("" when unrolled)."""
    return magnitude_deviation(Scorer.DEFAULT_AMOUNT.get(scorer, 0), amount)


def scorer_magnitude_step(scorer):
    """One deviation step for a scorer's amount (0 when it has no magnitude)."""
    return magnitude_step(Scorer.DEFAULT_AMOUNT.get(scorer, 0))


def scorer_magnitude_scale(scorer, amount):
    """A scorer's magnitude relative to its average (1.0 when unrolled).

    A composed card scales its payoff by this factor, exactly as a block's
    payoff follows its own amount: a +Chips half rolled to 45 pays 1.5x the
    average card. A scorer with no average (Lucky, Quick, ...) is never
    scaled, so it always comes back as 1.0.
    """
    average = Scorer.DEFAULT_AMOUNT.get(scorer, 0)
    if not average or not amount:
        return 1.0
    return amount / average


def effect_magnitude_step(effect):
    """One deviation step for a scalable effect (0 for an on/off effect)."""
    return magnitude_step(Effect.MAGNITUDE.get(effect, 0))


def effect_magnitude_deviation(effect, magnitude):
    """The deviation token for a scalable effect's own magnitude ("" if none)."""
    return magnitude_deviation(Effect.MAGNITUDE.get(effect, 0), magnitude)


def _plural(amount):
    """A plural "s" for a whole-number magnitude (1 -> "", 2 -> "s").

    Named _plural rather than _s because the condition-price table below uses
    _s as its shape loop variable.
    """
    return "" if amount == 1 else "s"


# ---------------------------------------------------------------------------
# ITEM MAGNITUDES: the numbers an ITEM carries, and the one way to read them
# ---------------------------------------------------------------------------
class ItemMagnitude:
    """One named number an item carries: a key, a label, a base and a unit.

    User request: "Give all cards and scorers a magnitude. All quantities of a
    card/scorer that can be changed without affecting the functionality of that
    item should be converted into a magnitude. The item can have multiple
    numbers that are magnitudes." So a magnitude is a number the item PAYS WITH
    — +4 mult, the One Die's "lose 2", a Shopkeeper's two extra offers — rather
    than a rule it obeys (its energy cost, its target count, its uses). Changing
    a magnitude makes the item stronger or weaker without changing what it does,
    which is exactly what the magnifier cards scale (see
    Game.scale_item_magnitudes).

    ``key``      the slot's name in the item's own bag (items.Modifiable), so
                 two copies of one card can carry different numbers.
    ``label``    what the info box calls it ("Mult", "Rerolls lost").
    ``base``     the catalogue's value, read from MAGNITUDES so a number is
                 never typed twice (see Card.MAGNITUDES / Action.MAGNITUDES).
    ``unit``     how the value is written: "count", "mult", "xmult", "chips",
                 "cash", "energy", "percent" (see ItemMagnitude.text).
    ``inverse``  True for a magnitude whose SMALLER value is the better card —
                 the fractions that must stay above nothing and stop helping
                 as they grow: Watch's time-penalty multiplier, Blunt
                 Instrument's share lost, Infinity's curve anchor, Factory's
                 conversion points and Challenger's trial fee. A magnitude
                 modifier that improves a normal slot (Strength, golden,
                 diamond, a fold) DIVIDES an inverse slot by its factor
                 instead of multiplying it, so raising the item can never make
                 it cross the threshold where the number stops helping (user
                 request: "for items with magnitudes restricted to be above 0
                 such as watch, blunt instrument, and infinity, make magnitude
                 modifiers improve the magnitude without making it cross the
                 threshold: ... 0.2/1.5 = 0.1333 ... 0.75/1.5 = 0.5").
    ``positive``  True for a magnitude that must stay above zero. Every inverse
                 magnitude is positive, and a multiplier such as Mineshaft's
                 price factor can be positive without being inverted. The
                 keyword of the same name is printed for it (see Keyword.of).

    The stage a card's numbers are declared on is the CATALOGUE (the entry every
    copy is born from); what a copy currently carries lives on the item itself
    (see components.item_magnitude), which is what makes one copy of the One Die
    stronger than another.
    """
    __slots__ = ("base", "inverse", "positive", "signed", "key", "label",
                 "unit")

    def __init__(self, key, label, base, unit="count", inverse=False,
                 positive=False, signed=False):
        self.key = key
        self.label = label
        self.base = base
        self.unit = unit
        self.inverse = inverse
        # An inverse magnitude is a fraction that must stay above nothing, and
        # a slot may be positive without being inverse (Mineshaft's price
        # factor). Either way the value can never be zero or negative.
        self.positive = bool(positive or inverse)
        # A signed slot flips under NEGATIVE even when its unit would normally
        # double; Shrinking's size factor is one (it may be negative).
        self.signed = bool(signed)

    def text(self, value=None):
        """The value written the way its unit is written: "4", "x1.5", "0.5".

        Fractions are written as DECIMALS in an info box (user request: "convert
        all fractions (ex factory's 50%) into decimals in their info boxes"):
        a "percent" slot already stores a fraction (0.5 is "0.5"), while a "%"
        slot stores whole percent points (Bouncy's 100) and is written as the
        fraction it means (1).
        """
        value = self.base if value is None else value
        if self.unit == "percent":
            return f"{value:g}"
        if self.unit == "%":
            return f"{value / 100:g}"
        if self.unit == "ratio":
            # A measured card pays a RATIO of its unit base (see
            # magnitude_payoff), so it is read as a multiplier of its own.
            return f"x{value:g}"
        return f"{value:g}"

    def deviation(self, value):
        """The "(+2)" token a value rolled away from the catalogue's base wears.

        A "%" slot's deviation is written as the fraction it belongs to too
        (100 -> 1, a +10 roll -> (+0.1)).
        """
        if self.unit == "%":
            return magnitude_deviation(self.base / 100, value / 100)
        return magnitude_deviation(self.base, value)

    def __repr__(self):  # pragma: no cover - debugging aid
        return f"ItemMagnitude({self.key!r}, base={self.base!r})"


def _slot(key, label, base, unit="count", inverse=False, positive=False,
          signed=False):
    """Shorthand for the catalogue tables below (see ItemMagnitude)."""
    return ItemMagnitude(key, label, base, unit, inverse=inverse,
                         positive=positive, signed=signed)


def _effect_slot(key, label, effect, base, unit="count"):
    """The magnitude slot for one effect (its keyword flags included)."""
    return _slot(key, label, base, unit,
                 positive=effect in Effect.POSITIVE_MAGNITUDES,
                 signed=effect in Effect.SIGNED_MAGNITUDES)


def effect_time_key(effect):
    """The magnitude slot an effect's DURATION lives in (see Effect.MAGNITUDES).

    User request: "add an effect, "yeetus": when touched, moves towards the
    marble that touched it at 200 px/s for 0.5 seconds, where 200 and 0.5 are
    its magnitudes." The speed is the effect's own magnitude (the
    ``effect:<id>`` slot every scaleable effect has); the clock is a SECOND
    slot, so the two can be written and scaled apart. The effect's id is in the
    key because one block wears several effects at once.
    """
    return f"effect_time:{effect}"


def effect_eject_key(effect):
    """The magnitude slot an effect's EJECT SPEED lives in (see Effect.MAGNITUDES).

    User request: "make the 'sticky' effect hold the marble for a certain amount
    of time (as it already does), and then eject the marble at a certain fraction
    of its entering velocity in the direction that it came in from, where the
    marble ejection speed is its second magnitude apart from the amount of time
    the marble is held." A Sticky block's hold time is its own magnitude (the
    ``effect:<id>`` slot it has always had); the fraction of its entering speed
    it throws the marble back at is a SECOND slot, so the two can be written and
    scaled apart (see Block.effect_eject_fraction). The effect's id is in the
    key because one block wears several effects at once — and because
    ``effect:<id>`` is already the hold time.
    """
    return f"effect_eject:{effect}"


def item_magnitude_slots(item):
    """The magnitude slots an ITEM declares, in the order its box lists them.

    Every item that pays a number with something has at least one: a whole card
    its own slots (Card.MAGNITUDES), an action its own (Action.MAGNITUDES), a
    block its scorer and each scalable effect it carries, and a component, a
    passive or a tool its single AMOUNT (which every item already carried — see
    Game._item_magnitudes). Something that pays nothing — a shape, a structure, a
    pack — declares none, and the magnifier cards refuse it.
    """
    kind = getattr(item, "kind", None)
    if kind == "card":
        slots = tuple(Card.MAGNITUDES.get(getattr(item, "value", None), ()))
        if slots:
            return slots
        meta = match_group_card_meta(getattr(item, "value", None))
        if meta is not None:
            scorer = meta[1]
            base = Scorer.DEFAULT_AMOUNT.get(scorer, 0)
            if base:
                return (_slot("amount", "Magnitude", base,
                              match_group_magnitude_unit(scorer)),)
            if scorer in (Scorer.RANDOM, Scorer.LUCKY):
                return tuple(Scorer.MAGNITUDES.get(scorer, ()))
        return ()
    if kind == "action":
        return tuple(Action.MAGNITUDES.get(getattr(item, "value", None), ()))
    # A block standing on the board carries no kind of its own (see
    # Trigger.of), so its scorer and effects are the test.
    if kind == "block" or (hasattr(item, "scorer") and hasattr(item, "effects")):
        slots = []
        scorer = getattr(item, "scorer", Scorer.NONE)
        if scorer not in (Scorer.NONE, Scorer.START, Scorer.FINISH):
            slots.append(_slot("amount", "Scorer", item.scorer_amount))
        # ...and whatever odds the scorer rolls with besides its amount (see
        # Scorer.MAGNITUDES): a Sharp block's break chance, a Lucky block's two.
        slots.extend(Scorer.MAGNITUDES.get(scorer, ()))
        for effect in (getattr(item, "effects", ()) or ()):
            if Effect.MAGNITUDE.get(effect, 0):
                unit = Effect.MAGNITUDE_UNIT.get(effect, "count")
                slots.append(_effect_slot(
                    f"effect:{effect}", Effect.name(effect), effect,
                    Effect.MAGNITUDE.get(effect, 0), unit))
            # ...and the second magnitude an effect declares for itself: a
            # Yeetus block's chase clock (see Effect.MAGNITUDES, effect_time_key).
            slots.extend(Effect.MAGNITUDES.get(effect, ()))
        return tuple(slots)
    if kind in (Component.EFFECT, Component.SCORER) or kind in (
            "passive", "tool"):
        slots = []
        if kind == Component.SCORER:
            # A SCORER piece declares the scorer's OWN numbers beside its amount
            # (see Scorer.MAGNITUDES): the Lucky scorer's 0.33 chance of +20
            # mult and 0.11 chance of $40 are FOUR magnitudes, so the piece says
            # so — its box underlines all four, a Magnitudes row lists them when
            # they are raised, and Strength can raise them (user request: "make
            # sure that the 'lucky' scorer which has a 0.33 chance of +20 mult
            # and a 0.11 chance of +40$, has each number listed (0.33, 20, 0.11,
            # 40) counted as a magnitude"). Random's three rewards and Sharp's
            # break chance are declared the same way.
            slots.extend(Scorer.MAGNITUDES.get(getattr(item, "value", None), ()))
        amount = getattr(item, "amount", 0) or 0
        if amount or not slots:
            # A scorer that HAS an amount (a +30 chips piece, Sharp's x2) keeps
            # its Magnitude slot beside any numbers of its own; one with none —
            # Lucky's and Random's are 0 — declares only the numbers it really
            # pays, so a piece is never described by a meaningless 0.
            if kind == Component.EFFECT:
                effect = getattr(item, "value", None)
                unit = Effect.MAGNITUDE_UNIT.get(effect, "count")
                slots.insert(0, _effect_slot(
                    "amount", "Magnitude", effect, amount, unit))
            else:
                slots.insert(0, _slot("amount", "Magnitude", amount,
                                      "count"))
        return tuple(slots)
    return ()


def _slot_base(item, key):
    """The catalogue base of one of ``item``'s slots (0 when it has none)."""
    for slot in item_magnitude_slots(item):
        if slot.key == key:
            return slot.base
    return 0


def item_magnitude(item, key):
    """What ``item`` carries for one magnitude slot RIGHT NOW.

    The item's own value wins over the catalogue's base, which is what a golem-
    folded or magnified copy has (see items.Modifiable.set_magnitude). Three
    slots are the item's own fields rather than bag entries, because the rest of
    the game has always read them there and a second copy of the number would be
    a bug waiting to happen: "amount" (every item's primary magnitude — a
    Lantern's draws, a block's scorer, a passive's chips) and "effect:<n>" (a
    block's own strength for one of its effects).
    """
    if item is None:
        return 0
    if key == "amount":
        return getattr(item, "amount", 0) or 0
    if key.startswith("effect:"):
        effect = int(key.split(":", 1)[1])
        return item.effect_magnitude(effect)
    values = getattr(item, "magnitude_overrides", None)
    values = values() if callable(values) else getattr(item, "_magnitudes", None)
    if values and key in values:
        return values[key]
    return _slot_base(item, key)


def set_item_magnitude(item, key, value):
    """Write one magnitude onto ``item`` (see item_magnitude)."""
    if key == "amount":
        item.amount = value
        return item
    if key.startswith("effect:"):
        effect = int(key.split(":", 1)[1])
        amounts = dict(getattr(item, "effect_amounts", None) or {})
        amounts[effect] = value
        item.effect_amounts = amounts
        return item
    if getattr(item, "_magnitudes", None) is None:
        item._magnitudes = {}
    item._magnitudes[key] = value
    return item


def magnitude_base(item, slot):
    """The catalogue AVERAGE one of an item's magnitude slots is built from.

    User request: "randomize the magnitudes of all items using the same
    distribution as is already implemented." A roll is always made around the
    number a FRESH item comes with, never around what the item carries now: a
    re-roll of a lucky item may land low again, and the same seed rolls the same
    number for the same item twice (see rolling.roll_item_magnitudes).

    ``slot.base`` is the catalogue's own number for every slot a table declares:
    a card's ratio, a scorer's odds, an effect's clock, an action's draws. The
    one slot that is not is the primary AMOUNT of a block, a component, a tool
    and a passive, which is read from the item's own field — so the catalogue's
    average is looked up for it instead (see Scorer.DEFAULT_AMOUNT /
    Effect.MAGNITUDE / Tool.amount / Passive.amount).

    It is also the FIRST number of a magnitude's calculation: the number the
    roll moved away from, and the number every modifier then worked on (see
    magnitude_calculation).
    """
    if slot.key == "amount":
        kind = getattr(item, "kind", None)
        if kind == "action":
            base = slot.base
            if int(getattr(item, "version", 1) or 1) >= 2:
                return Action.upgraded_amount(getattr(item, "value", None), base)
            return base
        if kind == Component.EFFECT:
            return Effect.MAGNITUDE.get(item.value, 0)
        if kind == Component.SCORER:
            return Scorer.DEFAULT_AMOUNT.get(item.value, 0)
        if kind == "tool":
            return Tool.amount(item.value)
        if kind == "passive":
            return Passive.amount(item.value)
        # A block wears its scorer in ``scorer`` whether it is a toolbox item or
        # a block standing on the board (see Trigger.of).
        if hasattr(item, "scorer") and hasattr(item, "effects"):
            return Scorer.DEFAULT_AMOUNT.get(item.scorer, 0)
    if slot.key.startswith("effect:"):
        return Effect.MAGNITUDE.get(int(slot.key.split(":", 1)[1]), 0)
    return slot.base


def magnitude_chain_base(item, slot):
    """The FIRST number of a magnitude's calculation: the average, written the
    way the slot rolls and prints it (see magnitude_precision).

    The chain has to ADD UP (user report: "(30 + 6.6) * 1.5 is not 36.6"), so
    its first term is the number the roll's deviation is measured from, not the
    unrounded average: a Painting's ratio averages 0.023333333..., rolls at five
    places, and a chain that starts "0.023333333 -0.00296 rolled" would not add
    up. Rounded the same way, it reads "0.02333 -0.00296 rolled = 0.02037".
    """
    average = magnitude_base(item, slot)
    if not average:
        return average
    return round(average, magnitude_precision(average))


# --- HOW a magnitude got its number: its stages, in order --------------------
# User request: "in any item's info pop-up, show each stage of calculation for
# an item's magnitude: [base], +[rolled magnitude], *[modifiers ex
# golden/diamond, negative, strength, etc.] so that the process for how that
# item got the magnitude it has is perfectly clear."
#
# One STAGE is (op, operand, label) in the order it was applied to the slot:
#   MAGNITUDE_STAGE_ADD   — the roll's deviation from the base ("+6.6 rolled"),
#                           or the copy a fold swallowed ("+36.6 golden");
#   MAGNITUDE_STAGE_SCALE — a whole-number multiplier ("x1.5 Strength").
# The stages live on the ITEM, beside its magnitudes (see
# Modifiable._magnitude_steps), created on first use: an item nothing has
# happened to stores nothing at all, and a save that has none reads as a plain
# item (see save_system).
MAGNITUDE_STAGE_ADD = "+"
MAGNITUDE_STAGE_SCALE = "x"
# An INVERSE magnitude (see ItemMagnitude.inverse) is divided by an improving
# factor rather than multiplied by it, and its chain prints that division.
MAGNITUDE_STAGE_DIVIDE = "\u00f7"
MAGNITUDE_ROLL_LABEL = "rolled"
MAGNITUDE_NEGATIVE_LABEL = "negative"
# How many signs a rolled magnitude can show beside its option or calculation
# (see roll_signs_text): extreme Cauchy draws are uncapped, so the display
# groups anything past this many steps at the full run of signs.
MAGNITUDE_SIGN_LIMIT = 5


def roll_signs_text(steps):
    """The green "+" / red "-" run for a signed deviation in STEP units.

    One sign for any deviation within a step of the average, another for each
    whole further step (capped at MAGNITUDE_SIGN_LIMIT), so a roll that is far
    above normal reads "+++" while a small wobble reads "+".
    """
    if not steps or not math.isfinite(steps):
        return ""
    count = min(MAGNITUDE_SIGN_LIMIT, max(1, int(abs(steps) + 1e-9)))
    return ("+" if steps > 0 else "-") * count


def magnitude_roll_signs(average, deviation):
    """The sign run for one rolled magnitude, from its average and deviation."""
    step = magnitude_step(average)
    if not step or deviation is None:
        return ""
    return roll_signs_text(float(deviation) / step)


def item_roll_signs(item):
    """The combined roll sign run for an option's magnitudes (or "").

    Every rolled slot contributes its signed deviation in steps; the sum is
    what the option tile reads, so a card whose numbers all rolled high shows
    more plus signs than one that only edged above its average. An unrolled
    item, a structure or a pack has no roll stage and shows nothing.
    """
    if getattr(item, "kind", None) == "resource":
        average = Scorer.DEFAULT_AMOUNT.get(getattr(item, "scorer", None), 0)
        return magnitude_roll_signs(
            average, (getattr(item, "amount", 0) or 0) - average)
    steps = 0.0
    rolled = False
    for slot in item_magnitude_slots(item):
        average = magnitude_base(item, slot)
        step = magnitude_step(average)
        if not step:
            continue
        for op, value, label in magnitude_stages(item, slot.key):
            if op == MAGNITUDE_STAGE_ADD and label == MAGNITUDE_ROLL_LABEL:
                steps += float(value) / step
                rolled = True
    return roll_signs_text(steps) if rolled else ""
# What a scale with no name of its own is called: the magnifiers every caller
# names ("Strength"), and this for anything else (a test's bare scale).
MAGNITUDE_MODIFIER_LABEL = "modifier"


def magnitude_stages(item, key=None):
    """The stages ``item``'s magnitudes went through, in the order applied.

    Answers the whole {slot key: [stage, ...]} bag, or — with a ``key`` — just
    that slot's list (empty for a slot nothing has happened to).
    """
    stages = getattr(item, "_magnitude_steps", None) or {}
    if key is None:
        return stages
    return stages.get(key) or ()


def record_magnitude_stage(item, key, op, value, label):
    """Log one stage of a magnitude's calculation on ``item``."""
    stages = getattr(item, "_magnitude_steps", None)
    if stages is None:
        stages = {}
        item._magnitude_steps = stages
    stages.setdefault(key, []).append((op, value, label))
    return item


def clear_magnitude_stages(item, key=None):
    """Forget the stages of one slot — or of every slot (a re-roll starts over).

    A roll WRITES a slot's number from the catalogue average (see
    rolling.roll_item_magnitudes), so whatever chain the slot had before it is
    no longer the chain of the number it now carries.
    """
    if key is None:
        item._magnitude_steps = None
        return item
    stages = getattr(item, "_magnitude_steps", None)
    if stages:
        stages.pop(key, None)
    return item


def copy_magnitude_stages(target, source, into=None):
    """Give ``target`` a copy of ``source``'s stages.

    ``into`` renames the keys on the way: {source key: target key}. A block
    built from parts is where that matters — the piece's own "amount" is the
    assembled block's "amount" (a scorer) or its "effect:<id>" (an effect) — so
    the copy MERGES into what the target already has rather than replacing it.
    """
    stages = getattr(source, "_magnitude_steps", None)
    if not stages:
        return target
    target_stages = getattr(target, "_magnitude_steps", None)
    if target_stages is None:
        target_stages = {}
        target._magnitude_steps = target_stages
    for key, chain in stages.items():
        target_stages[(into or {}).get(key, key)] = list(chain)
    return target


def _stage_number(value):
    """A stage's number written plainly: "30", "-439.2", "0.0137"."""
    text = f"{round(float(value), MAGNITUDE_DUST):.{MAGNITUDE_DUST}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def ratio_display_magnitude(item, ratio):
    """The magnitude a measured card's line states for ``ratio``.

    A measured card's slot holds a RATIO of the standard unit base (+30 chips,
    +4 mult, +0.25 xMult); its description states the PAYOFF that ratio buys, so
    the calculation chain starts from that base magnitude rather than from the
    bare ratio (user request: "when showing magnitude calculations in an item's
    info box, make the starting number that item's base magnitude instead of
    just 1. Ex. instead of '1 + 0.02 rolled = 1.02' for a 'glitch' card, make it
    '24 * (1 + 0.02 rolled) = 24.48'"). For an xMult card this is the xMult the
    card adds (the factor minus 1), the number its own line states.
    """
    card = getattr(item, "value", None)
    meta = Card.NAMED.get(card)
    if meta is None:
        return ratio
    scorer = meta[1]
    units = MAGNITUDES.GLITCH_MAX_UNITS if card == Card.GLITCH else 1.0
    if scorer == Scorer.CHIPS_ADD:
        return MAGNITUDES.CHIPS_PER_UNIT * ratio * units
    if scorer == Scorer.MULT_ADD:
        return MAGNITUDES.MULT_PER_UNIT * ratio * units
    return MAGNITUDES.XMULT_PER_UNIT * ratio * units


def _ratio_magnitude_calculation(item, slot, stages):
    """The calculation of a measured card's RATIO, written in payoff units.

    The chain begins at the card's base magnitude (see ratio_display_magnitude)
    and a rolled deviation is written as the relative factor it makes — "24 ×
    (1 + 0.02 rolled) = 24.48" — so every printed term is the number the card
    actually shows. Later stages scale or add that payoff: a Strength is "×1.5
    Strength", a golden fold adds the payoff of the copy it swallowed.
    """
    raw = magnitude_chain_base(item, slot)
    base_display = ratio_display_magnitude(item, magnitude_base(item, slot))
    if not base_display:
        base_display = ratio_display_magnitude(item, raw)
    display = base_display
    parts = [_stage_number(display)]
    for op, value, label in stages:
        number = _stage_number(value)
        if op == MAGNITUDE_STAGE_ADD and label == MAGNITUDE_ROLL_LABEL:
            raw += value
            target = ratio_display_magnitude(item, raw)
            signs = magnitude_roll_signs(magnitude_base(item, slot), value)
            if display:
                relative = (target - display) / display
                sign = "+" if relative >= 0 else "-"
                rolled = f"rolled ({signs})" if signs else "rolled"
                parts.append(
                    f"\u00d7 (1 {sign} {_stage_number(abs(relative))} "
                    f"{rolled})")
            else:
                rolled = f"{label} ({signs})" if signs else label
                parts.append(
                    f"+{_stage_number(ratio_display_magnitude(item, value))} "
                    f"{rolled}")
            display = target
            continue
        if op == MAGNITUDE_STAGE_ADD:
            delta = ratio_display_magnitude(item, value)
            raw += value
            display += delta
            delta_text = _stage_number(delta)
            parts.append(f"{delta_text} {label}" if delta_text.startswith("-")
                         else f"+{delta_text} {label}")
            continue
        if op == MAGNITUDE_STAGE_DIVIDE:
            raw = raw * (1.0 / value) if value else raw
            display = display * (1.0 / value) if value else display
            parts.append(f"\u00f7{number} {label}")
            continue
        raw *= value
        display *= value
        parts.append(f"\u00d7{number} {label}")
    parts.append(f"= {_stage_number(display)}")
    return " ".join(parts)


def magnitude_calculation(item, slot):
    """The arithmetic that got one magnitude to the number it has, or None.

    Written as the chain itself — "[base] +[stage] x[stage] = [final]" (with a
    division stage for an inverse magnitude, "0.2 ÷1.5 Strength = 0.133333333")
    — so the player can read how an item got the number it is holding (user
    request: "in any item's info pop-up, show each stage of calculation for an
    item's magnitude ... so that the process for how that item got the magnitude
    it has is perfectly clear"). The base is the catalogue average the slot is
    built from (see magnitude_base), each stage is its own operand and name, and
    the final number is the value the item carries right now.

    A measured card's RATIO is written in its PAYOFF units instead (see
    _ratio_magnitude_calculation): its base is the magnitude its line states and
    its roll is a relative factor, "24 × (1 + 0.02 rolled) = 24.48".

    None for a slot nothing has happened to: it has no stages, and the item's
    own line already states the base it is holding.
    """
    stages = magnitude_stages(item, slot.key)
    if not stages:
        return None
    if slot.key == "ratio":
        return _ratio_magnitude_calculation(item, slot, stages)

    def _shown(value):
        # A "%" slot holds whole percent points (Bouncy's 100); the chain is
        # shown in the same decimal fraction the slot's own text uses.
        return value / 100.0 if getattr(slot, "unit", None) == "%" else value

    parts = [_stage_number(_shown(magnitude_chain_base(item, slot)))]
    for op, value, label in stages:
        if op == MAGNITUDE_STAGE_ADD:
            number = _stage_number(_shown(value))
        else:
            number = _stage_number(value)
        if op == MAGNITUDE_STAGE_DIVIDE:
            # ...an inverse magnitude's improving factor reads as a division:
            # "0.2 ÷1.5 Strength"
            parts.append(f"\u00f7{number} {label}")
            continue
        if op != MAGNITUDE_STAGE_ADD:
            # ...a multiplier keeps its own sign inside the factor: "x-6"
            parts.append(f"\u00d7{number} {label}")
            continue
        # ...and a sum keeps ONE sign ("-3.71 rolled", never "+-3.71").
        # A rolled stage also carries its compact grade: "(++)" green,
        # "(--)" red, more signs for a more extreme roll.
        signs = (magnitude_roll_signs(magnitude_base(item, slot), value)
                 if label == MAGNITUDE_ROLL_LABEL else "")
        rolled = f"{label} ({signs})" if signs else label
        parts.append(f"{number} {rolled}" if number.startswith("-")
                      else f"+{number} {rolled}")
    parts.append(f"= {_stage_number(_shown(item_magnitude(item, slot.key)))}")
    return " ".join(parts)


# The decimal places a magnitude's own arithmetic keeps (see scale_magnitude):
# enough that a magnitude's printed chain is the arithmetic a player can check
# on a calculator, and no more than that — beyond it is floating-point dust
# (0.1 + 0.2 = 0.30000000000000004). A roll keeps the coarser
# magnitude_precision of the average it drew from; a stage keeps this.
MAGNITUDE_DUST = 9


def positive_magnitude_floor(average=0):
    """The smallest value a POSITIVE magnitude (see ItemMagnitude.positive) may
    hold: one unit at the precision its rolls are written at.

    A roll of Watch's 0.2 averages carries four decimals, so the least positive
    number it can mean is 0.0001 — the same figure Infinity's anchor and
    Mineshaft's 0.6 use. A magnitude with no average (or an integer one) falls
    back to 1.
    """
    if not average:
        return 0.0001
    return 10 ** (-max(magnitude_precision(average), 0))


def scale_magnitude(value, factor):
    """``value`` times ``factor``, whole numbers staying whole (see Strength).

    A whole number is rounded half AWAY FROM ZERO, which matters now that a
    magnitude may be negative (user request: "remove the cap on magnitudes and
    allow them to be negative"): ``int(x + 0.5)`` would take -60.0 to -59.

    A FRACTION keeps the arithmetic it was given (MAGNITUDE_DUST places, only
    enough to strip the floating-point dust): a magnitude is printed as its own
    chain — "0.33 +0.072 rolled x1.5 Strength = 0.603" — and that chain has to
    ADD UP (user report: "(30 + 6.6) * 1.5 is not 36.6"). Rounding a stage to
    two places, as this used to, turned 0.402 x 1.5 into 0.6 and made every
    fractional chain a lie.
    """
    if value is None:
        return value
    raised = value * factor
    if isinstance(value, int):
        return int(raised + 0.5) if raised >= 0 else int(raised - 0.5)
    return round(raised, MAGNITUDE_DUST)


def scale_slot_magnitude(slot, value, factor):
    """(after, op) of scaling one magnitude ``slot`` by an IMPROVING ``factor``.

    A normal magnitude is multiplied by the factor ("x1.5 Strength"); an inverse
    magnitude (see ItemMagnitude.inverse) is DIVIDED by it ("÷1.5 Strength"),
    so a modifier that makes a normal card stronger makes Watch's penalty
    multiplier, Blunt Instrument's share lost or Infinity's anchor SMALLER
    instead of larger, and can never push it across the threshold where the
    number stops helping. Returns the stage operation to record.
    """
    if slot is not None and getattr(slot, "inverse", False) and factor > 0:
        after, op = scale_magnitude(value, 1.0 / factor), MAGNITUDE_STAGE_DIVIDE
    else:
        after, op = scale_magnitude(value, factor), MAGNITUDE_STAGE_SCALE
    if slot is not None and getattr(slot, "positive", False):
        after = max(after, positive_magnitude_floor(getattr(slot, "base", 0)))
    return after, op


def combine_slot_magnitude(slot, before, extra):
    """(after, op, operand) for adding a copy's worth ``extra`` to a slot.

    The ordinary rule is addition (a golden fold adds the item's own numbers
    back in). An INVERSE slot reads that same copy as the improvement factor
    the sum stands for — (before + extra) / before — and divides by it, so a
    golden Watch or Infinity gets better instead of crossing its threshold.
    """
    if (slot is not None and getattr(slot, "inverse", False) and before
            and (before + extra) / before > 0):
        factor = (before + extra) / before
        after, op = scale_slot_magnitude(slot, before, factor)
        return after, op, factor
    after = before + extra
    if slot is not None and getattr(slot, "positive", False):
        after = max(after, positive_magnitude_floor(getattr(slot, "base", 0)))
    return after, MAGNITUDE_STAGE_ADD, extra


def _scorer_of_item(item):
    """The scorer whose AMOUNT this item carries, or None (see magnitude_is_signed).

    A block and the block item behind it carry their scorer in ``scorer``; a
    SCORER part's is its own value; a card, an action, a tool, a passive and an
    effect part have no scorer at all (a card's scorer half is the card's own
    magnitude, see Card.MAGNITUDES).
    """
    if hasattr(item, "effects") and hasattr(item, "scorer"):
        return getattr(item, "scorer", None)
    if getattr(item, "kind", None) == Component.SCORER:
        return getattr(item, "value", None)
    return None


def magnitude_is_signed(item, slot):
    """True when the NEGATIVE modifier pays this magnitude the other way.

    User request: "all of that item's magnitudes are multiplied by -2, unless it
    would break that item ... instead just multiply it by 2". The line is whether
    the number is one the run's total is ADDED to or MULTIPLIED BY — a score
    payoff (see SIGNED_MAGNITUDE_UNITS) — or a number that only means something
    above nothing:

    * a scorer's own amount counts when the scorer PAYS score (see
      Scorer.NEGATIVE_SIGNED) — a −60 chip block and a −8 mult block are the
      tension the request asks for, while a −2 Parts block would hand out
      nothing at all;
    * an effect's strength is NEVER signed: a piston at −3000 px/s, a bouncy
      block at −200% or a portal good for −20 rows is not a weaker item, it is
      nonsense (the speed, the pull and the odds ARE the item);
    * a card whose number only reads like a payoff is not one (see
      Card.NEGATIVE_UNSIGNED: Satoru Gojo's marble multiplier, a price, an
      exponent);
    * everything else answers to its UNIT: chips, mult, xMult, cash and the
      "ratio" rates flip; counts, percentages, energy and seconds double.
    """
    if getattr(slot, "signed", False):
        return True
    key = slot.key
    if key.startswith("effect:"):
        return False
    kind = getattr(item, "kind", None)
    if key == "amount":
        scorer = _scorer_of_item(item)
        if scorer is not None:
            return scorer in Scorer.NEGATIVE_SIGNED
        if kind == "passive":
            # A passive's whole job is a score payoff — Concrete's 30 chips is
            # the one of them — so its amount is a payoff like any other.
            return True
    if (kind == "card"
            and (getattr(item, "value", None), key) in Card.NEGATIVE_UNSIGNED):
        return False
    return slot.unit in SIGNED_MAGNITUDE_UNITS


def negate_item_magnitudes(item):
    """Apply the NEGATIVE modifier to every magnitude an item declares.

    The one rule behind the modifier (see magnitude_is_signed): a score payoff is
    multiplied by NEGATIVE_FACTOR, and everything else by NEGATIVE_DOUBLE_FACTOR.
    An INVERSE slot (see ItemMagnitude.inverse) is divided by that factor
    instead, so the modifier improves it the way Strength does and never pushes
    it across the threshold. Every slot the item declares goes through the same
    door a Strength goes through (item_magnitude_slots / set_item_magnitude),
    whole numbers staying whole (see scale_magnitude), so a folded or magnified
    item keeps its numbers and simply has them rewritten. Returns the (slot,
    before, after) tuples it changed; an item with no magnitude at all (a shape,
    a structure, a pack) answers [] and is left alone.
    """
    changed = []
    for slot in item_magnitude_slots(item):
        before = item_magnitude(item, slot.key)
        factor = (NEGATIVE_FACTOR if magnitude_is_signed(item, slot)
                  else NEGATIVE_DOUBLE_FACTOR)
        after, op = scale_slot_magnitude(slot, before, factor)
        if after == before:
            continue
        set_item_magnitude(item, slot.key, after)
        record_magnitude_stage(item, slot.key, op, factor,
                               MAGNITUDE_NEGATIVE_LABEL)
        changed.append((slot, before, after))
    return changed


def magnitude_number_texts(item):
    """The numbers an item's magnitudes are WRITTEN as, for underlining them.

    User request: "in any item's info box, underline that item's magnitude
    number." A slot is written the way its unit is written — "4", "0.25", "x1.5"
    — and a measured card's RATIO is written as the payoff it buys, so a ratio of
    1 on a mult card is the "+4" its line states (see magnitude_payoff). The info
    box underlines any word in the box that matches one of these, which is why
    the set is built from the item's CURRENT values: a magnified card underlines
    the numbers it really pays now.
    """
    texts = set()
    for slot in item_magnitude_slots(item):
        value = item_magnitude(item, slot.key)
        if slot.key == "ratio":
            meta = Card.NAMED.get(getattr(item, "value", None))
            scorer = meta[1] if meta is not None else None
            if scorer == Scorer.CHIPS_ADD:
                paid = round(MAGNITUDES.CHIPS_PER_UNIT * value, 2)
                texts.add(f"{paid:g}")
                texts.add(f"{int(paid + 0.5)}")
            elif scorer == Scorer.MULT_ADD:
                units = (MAGNITUDES.GLITCH_MAX_UNITS
                         if getattr(item, "value", None) == Card.GLITCH
                         else 1.0)
                paid = MAGNITUDES.MULT_PER_UNIT * value * units
                texts.add(f"{paid:g}")
                texts.add(f"{int(paid + 0.5)}")
            elif scorer == Scorer.MULT_MUL:
                factor = 1 + MAGNITUDES.XMULT_PER_UNIT * value
                texts.add(f"{factor:g}")
                texts.add(f"{factor - 1:g}")
            continue
        if slot.unit == "percent":
            texts.add(f"{value:g}")
            continue
        if slot.unit == "%":
            texts.add(f"{value / 100:g}")
            continue
        texts.add(f"{value:g}")
    return frozenset(texts)



def _plural_points(points):
    """A plural "s" for a resource-point count (0.5 -> "", 1.5 -> "s")."""
    return "" if points <= 1 else "s"


def shape_description(shape):
    """A one-line description of what a shape does to the marble."""
    return {
        Shape.RECT: "Solid rectangle: a floor, wall, or platform.",
        Shape.SLOPE: "Slanted triangle: marbles roll downhill along it.",
        Shape.LINE: "Thin line, solid on both sides: marbles ride along it.",
        Shape.NONE: "No hitbox: an invisible field marbles pass straight through.",
        Shape.CIRCLE: "Solid circle: marbles roll around it.",
        Shape.CURVED_SLOPE: "Inward-curving slope: marbles roll down the concave arc.",
        Shape.PIPE: "A vertical pipe: two walls with a gap the marble can pass through.",
        Shape.DRAIN: "A square funnel: curved walls guide marbles down to a marble-wide drain.",
        Shape.PIPE_BEND: "A pipe bend: a marble-wide channel that turns from one side to an adjacent side.",
        Shape.CONVEX_SLOPE: "Outward-curving slope: marbles roll down the convex arc.",
        Shape.FLAT_LINE: "A thin flat line along the bottom: marbles roll along it like a floor.",
        Shape.CURVED_SLOPE_LINE: "The curved slope's arc with no sides: marbles ride the bare curve.",
        Shape.HALF_PIPE: "A half-pipe: a bottom-semicircle line, solid on both sides.",
        Shape.SPIKE: "An upward triangle: a marble landing on it is split left or right.",
        Shape.PLATFORM: "A thick shelf filling the bottom half of the unit: stairs, ledges, and floors.",
        Shape.CORNER: "An L bracket in the bottom-left: a wall and a floor, for pockets and steps.",
        Shape.PEG: "A small solid circle (5 px): a compact obstacle to bounce around.",
        Shape.SAWTOOTH: "A row of small teeth along the bottom: the marble tumbles unpredictably over them.",
        # COMMENTED OUT with the shape itself: Shape.CRADLE would describe a
        # V-shaped valley that catches a marble and settles it at the center.
        Shape.BUMP: "A solid dome along the bottom: the marble rolls up and over it.",
        Shape.KEY: "A pass-through key: a marble that passes through it opens the Lock "
                   "block with the same key number.",
        Shape.LOCK: "A solid locked door: it blocks marbles until one passes "
                    "through the matching Key block.",
    }.get(shape, "Unknown shape.")


def effect_number(item, effect, key, default):
    """One of an effect's OWN numbers (see Effect.MAGNITUDES) as ITEM holds it.

    The effect twin of scorer_number: a Sticky block carries the fraction of its
    entering speed it throws a marble back at as a slot of its own (see
    effect_eject_key), and the item being described states the number it really
    holds rather than the catalogue's. An item that does not declare the slot (a
    bare effect COMPONENT, which carries only the effect's own strength, or a
    description with no item at all) answers the catalogue's number.
    """
    if item is None:
        return default
    for slot in item_magnitude_slots(item):
        if slot.key == key:
            return item_magnitude(item, key)
    return default


def effect_description(effect, magnitude=None, item=None):
    """A one-line description of what an effect does to the marble.

    A scalable effect (Piston, Accelerator, Black Hole, ...) also states its own
    magnitude — the FINAL number the block gives, after the roll and every
    modifier (user request: "only show an item's FINAL magnitude that it actually
    gives when triggered, after all modifiers to the magnitude have been
    applied") — and the average itself is shown when no magnitude is given. How
    that number was arrived at is the info box's Magnitudes row (see
    components.magnitude_calculation). Wasteful and Mime are the effects that
    never touch the marble: they say what the PLAYER does with the block instead
    (see Game._use_wasteful and Game._use_mime).

    ``item`` is the item being described, when there is one: an effect whose
    SECOND magnitude the item carries (see Effect.MAGNITUDES) states the item's
    own, so a Sticky block reads the speed it really throws a marble back at
    rather than the catalogue's (user request: "the marble ejection speed is its
    second magnitude apart from the amount of time the marble is held").
    """
    average = Effect.MAGNITUDE.get(effect, 0)
    if not magnitude:
        magnitude = average
    eject = effect_number(item, Effect.STICKY,
                          effect_eject_key(Effect.STICKY),
                          MAGNITUDES.STICKY_EJECT_FRACTION)
    # The text states the number the item GIVES and nothing else: how far the
    # roll sat from the catalogue average is the calculation row's business
    # now (user request: "only show an item's FINAL magnitude that it
    # actually gives when triggered, after all modifiers to the magnitude
    # have been applied").
    text = {
        Effect.NONE: "No special effect.",
        # The scaleable effects state their own magnitude — the final number and
        # nothing else beside it.
        Effect.BOUNCY: f"Bounces marbles back at {magnitude / 100:g} of their impact speed",
        Effect.ACCELERATOR: f"Pushes marbles in the direction of its arrow at {magnitude:g} px/s^2",
        Effect.PISTON: f"Launches marbles at {magnitude:g} px/s along its surface",
        Effect.GRAVITY: (f"Redirects gravity to the direction of its arrow for "
                         f"{magnitude:g} second{_plural(magnitude)}."),
        Effect.BLACK_HOLE: f"Pulls marbles toward it with {magnitude:g} px/s^2 of gravity"
                           ", stronger up close",
        Effect.PORTAL: f"Teleports marbles to its matching numbered portal within "
                       f"{magnitude:g} rows, {PORTAL_MAX_ACTIVATIONS} times a "
                       f"roll; further apart it is inert",
        Effect.ROTATE: f"Rotates at {magnitude:g} deg/s and flings marbles along its spin",
        Effect.SLIPPERY: "Marbles slide over it and keep all their speed.",
        Effect.FRAGILE: "Shatters into a no-hitbox field after a marble touches it and leaves.",
        Effect.GROWING: f"Multiplies the marble's size by {magnitude:g} when touched.",
        Effect.SHRINKING: (f"Multiplies the marble's size by {magnitude:g} when touched; "
                           "a negative size inverts its colors and the magnitudes "
                           "of blocks it touches"),
        Effect.STICKY: (f"Holds marbles for {magnitude:g} s, then throws them back "
                        f"the way they came at {eject:g} of their entering "
                        f"speed"),
        Effect.REPULSOR: f"Pushes marbles away from it with {magnitude:g} px/s^2 of force"
                         ", harder the closer they get",
        Effect.CONVEYOR: f"Carries marbles along its surface in the direction of its arrow "
                         f"at a constant {magnitude:g} px/s",
        Effect.ZIPPER: "One-way gate: marbles pass through it moving with its arrow, "
                       "and collide with it moving against the arrow.",
        Effect.PHASE: f"Touching it lets the marble pass through every block for "
                      f"{magnitude:g} second{_plural(magnitude)}",
        Effect.SPLITTER: "Splits the marble in two when touched: the copy is flung back "
                         "the opposite way (reflected over the block's surface).",
        Effect.GONDOLA: f"Slides at {magnitude:g} px/s along its arrow (up/down or "
                        "left/right), turning back at anything solid.",
        Effect.YEETUS: (f"Chases the marble that touched it at {magnitude:g} px/s "
                        f"for {MAGNITUDES.YEETUS_TIME:g} second"
                        f"{_plural(MAGNITUDES.YEETUS_TIME)}, stopping at anything "
                        f"solid"),
        # Wasteful is the one effect that does nothing to the marble: it is an
        # ability the PLAYER uses while building (see Game._use_wasteful).
        Effect.WASTEFUL: "Select it and one other item, then press S to discard "
                         "both and draw a new item from the deck",
        # Mime copies a block on the collision and a tool on the use: the marble
        # hitting it deals a block, and S deals a tool for one energy and is
        # DISCARDED (user request: "When a block with the 'mime' effect is used to
        # draw a tool, discard that block"; see Game._mime_draw_block /
        # _use_mime).
        Effect.MIME: "When the marble hits it, draw a block from the deck; press "
                     "S to draw a tool from the deck, then this block is "
                     "discarded",
    }.get(effect, "Unknown effect.")
    return f"{text}." if text[-1] != "." else text


def signed_amount(amount):
    """``amount`` written with its own sign: "+8", "-8", "0".

    Every scorer line used to read "+{amount}", which said the right thing while
    a magnitude could only be positive. A magnitude may now be negative (user
    request: "remove the cap on magnitudes and allow them to be negative"), so
    the sign has to come from the number itself: "Adds +4 mult" at the average,
    "Adds -8 mult" on a negative block, never "Adds +-8 mult".
    """
    return f"{amount:+g}"


def scorer_number(item, scorer, key, default, magnitudes=None):
    """One of a scorer's own numbers (see Scorer.MAGNITUDES) as ITEM holds it.

    User request: "for negative items, show the final magnitude of the item in
    its info pop-up after the negative modifier's effects are applied." A scorer
    that carries more numbers than its amount — a Lucky's two payoffs and two
    chances, a Random's three rewards, a Sharp's break chance — states the ones
    the ITEM has, so a negative or strengthened block reads its real numbers
    instead of the catalogue's. With no item (a codex entry, a test asking about
    the scorer itself) the catalogue's stands; ``magnitudes`` can supply the
    item's values directly when the item itself is not at hand.
    """
    if magnitudes is not None and key in magnitudes:
        return magnitudes[key]
    if item is None:
        return default
    for slot in Scorer.MAGNITUDES.get(scorer, ()):
        if slot.key == key:
            return item_magnitude(item, key)
    return default


def scorer_description(scorer, amount=None, item=None):
    """A one-line description of what a scorer does to the score.

    ``amount`` is the scorer's OWN magnitude (the item's rolled amount); a
    missing or zero amount means the average. Every scaleable scorer states its
    magnitude — the FINAL number the item gives, after the roll and every
    modifier (user request: "only show an item's FINAL magnitude that it actually
    gives when triggered, after all modifiers to the magnitude have been
    applied") — and nothing beside it: how that number was arrived at is the info
    box's Magnitudes row (see magnitude_calculation). A resource-point scorer
    states the point count that number buys, for the same reason.

    ``item`` is the item being described, when there is one: a scorer whose
    extra numbers the item itself carries (see Scorer.MAGNITUDES and
    scorer_number) states the item's own, so a NEGATIVE block reads the numbers
    it really pays (user request: "for negative items, show the final magnitude
    of the item in its info pop-up after the negative modifier's effects are
    applied").
    """
    average = Scorer.DEFAULT_AMOUNT.get(scorer, 0)
    if not amount:
        amount = average
    bomb_radius = Scorer.blast_radius(amount)
    sharp_chance = scorer_number(item, Scorer.SHARP, "chance",
                                 MAGNITUDES.SHARP_BREAK_CHANCE)
    lucky_mult = scorer_number(item, Scorer.LUCKY, "mult",
                               MAGNITUDES.LUCKY_MULT)
    lucky_cash = scorer_number(item, Scorer.LUCKY, "cash",
                               MAGNITUDES.LUCKY_CASH)
    lucky_mult_chance = scorer_number(item, Scorer.LUCKY, "chance_mult",
                                      MAGNITUDES.LUCKY_MULT_CHANCE)
    lucky_cash_chance = scorer_number(item, Scorer.LUCKY, "chance_cash",
                                      MAGNITUDES.LUCKY_CASH_CHANCE)
    random_chips = scorer_number(item, Scorer.RANDOM, "chips",
                                 MAGNITUDES.RANDOM_CHIPS)
    random_mult = scorer_number(item, Scorer.RANDOM, "mult",
                                MAGNITUDES.RANDOM_MULT)
    random_xmult = scorer_number(item, Scorer.RANDOM, "xmult",
                                 MAGNITUDES.RANDOM_XMULT)
    description = {
        Scorer.NONE: "No scoring effect.",
        Scorer.CHIPS_ADD: f"Adds {amount:g} chips when touched",
        Scorer.MULT_ADD: f"Adds {signed_amount(amount)} mult when touched",
        Scorer.MULT_MUL: f"Multiplies the multiplier by {amount:g} when touched",
        Scorer.START: "Start point: marbles are released here.",
        Scorer.FINISH: "Goal: reaching it finishes a marble's roll.",
        Scorer.QUICK: f"Gives {signed_amount(amount)} mult for each px/s the marble is "
                      "traveling when it touches it",
        Scorer.CASH: f"Gives ${amount:.0f} when touched",
        Scorer.SHARP: f"Multiplies the multiplier by {amount:g} when touched. "
                      f"Has a {sharp_chance:g} chance to destroy "
                      "its block when moving on from a level.",
        Scorer.PARTS: f"Gives {amount:g} component{_plural(amount)} when touched, "
                      "handed over once the level is continued",
        Scorer.SHREDS: f"Gives {points_text(resource_points_for(Scorer.SHREDS, amount))} "
                       f"shred point{_plural_points(resource_points_for(Scorer.SHREDS, amount))}"
                       f". 1 point converts into a random card",
        Scorer.RUBBLE: f"Gives {points_text(resource_points_for(Scorer.RUBBLE, amount))} "
                       f"rubble point{_plural_points(resource_points_for(Scorer.RUBBLE, amount))}"
                       f". 1 point converts into a random block",
        Scorer.RANDOM: f"When touched, gives {signed_amount(random_chips)} chips, "
                       f"{signed_amount(random_mult)} mult, or "
                       f"{signed_amount(random_xmult)} xMult at random.",
        Scorer.EFFECTIVE: f"Gives {signed_amount(amount)} xMult for each effect its "
                          "block has",
        Scorer.FRESH: f"Gives {amount:g} Reroll card{_plural(amount)} when touched",
        Scorer.PICKY: f"Gives {points_text(resource_points_for(Scorer.PICKY, amount))} "
                      f"structure point{_plural_points(resource_points_for(Scorer.PICKY, amount))}"
                      f". 1 point adds a permanent structure to every level",
        Scorer.VOYAGER: f"Gives {signed_amount(amount)} mult for each pixel the marble traveled before touching it",
        Scorer.SATANIC: f"Multiplies the multiplier by {amount:g} when touched, then is "
                        "permanently destroyed once a marble leaves it.",
        Scorer.SUMMIT: f"Gives {signed_amount(amount)} mult for each row it sits above the lowest Start block",
        Scorer.AIRBALL: f"Gives {signed_amount(amount)} mult for each second the marble was airborne before touching it",
        Scorer.SEED: f"Gives {signed_amount(amount)} mult for each Seed block on the board when touched",
        Scorer.DRILL: f"When touched, gives {amount:g} Board Unit{_plural(amount)}"
                      f" after the level — each opens one locked square you pick",
        Scorer.PACKED: f"When touched, gives {amount:g} extra energy for "
                       f"the next roll",
        Scorer.LUCKY: f"When touched, has a {lucky_mult_chance:g} chance to "
                      f"give {signed_amount(lucky_mult)} mult and a "
                      f"{lucky_cash_chance:g} chance to give "
                      f"${lucky_cash:g} (both can land).",
        Scorer.ROOMY: f"Gives {signed_amount(amount)} chips for each unlocked board unit when touched",
        Scorer.RALLY: f"Gives {signed_amount(amount)} mult for each fresh block touch this level before it — re-touches count, its own touch doesn't",
        Scorer.ECHO: f"Re-fires the previous block's scorer, multiplied by {amount:g}",
        Scorer.POWERLINE: f"Gives {signed_amount(amount)} chips for each block in its row (including itself)",
        Scorer.FRONTIER: f"Gives {signed_amount(amount)} mult for each locked unit or board border adjacent to it (not diagonal)",
        Scorer.GILDED: f"Gives {amount:g} of your current chips as mult when touched.",
        Scorer.BOMB: f"When touched, immediately unlocks every board unit within {bomb_radius:g} cell{_plural(bomb_radius)}, diagonals included, then destroys itself.",
        Scorer.CLUSTER: f"Gives {signed_amount(amount)} mult for each block adjacent to it (up/down/left/right, not diagonally)",
        Scorer.COLOSSUS: f"Gives {signed_amount(amount)} xMult for each pixel the marble's radius is above its "
                         "base size (8 px) when touched",
        Scorer.UNDERTAKER: f"Gives {signed_amount(amount)} mult for each block destroyed this level before touching it",
        Scorer.DEBT: f"Gives {amount:.0f} chips when touched, but the level then pays no interest "
                     "($1 for every $10 you hold is lost after the level).",
        Scorer.WHISTLE: f"Gives {signed_amount(amount)} trigger{_plural(amount)} to each block adjacent "
                        "to it (up/down/left/right, not diagonally) when touched",
    }.get(scorer, "Unknown scorer.")
    note = resource_bank_note(scorer)
    if note:
        # A resource row says when its points reach the bank (user request: "in
        # each one's info pop-up, say that its points are banked each level, not
        # each roll").
        description = f"{description.rstrip('.')}. {note}."
    return description


def card_description(card, amount=None, magnitudes=None, item=None):
    """A one-line description of a card's score effect.

    A match-group card whose scorer carries a rolled magnitude describes THAT
    magnitude, with the deviation right after it ("Gives +45 chips (+15) when
    the marble collides with a Pipe block"); a whole card, or a match-group card
    with no rolled magnitude, describes the catalogue entry it has always had —
    unless ``magnitudes`` hands over the numbers the ITEM holds ({key: value},
    see item_magnitude_values): a whole card then states ITS own numbers, so a
    NEGATIVE one reads the numbers it really pays (user request: "for negative
    items, show the final magnitude of the item in its info pop-up after the
    negative modifier's effects are applied"; see card_text). A Random/Lucky
    match-group card's rewards and chances are its own slots, so they too read
    the numbers the item carries.
    """
    if magnitudes and card in Card.TEXT_TEMPLATES:
        return card_text(card, magnitudes)
    meta = match_group_card_meta(card)
    if meta is None:
        return Card.DESCRIPTIONS.get(card, "Unknown card.")
    group, scorer = meta
    if not amount and scorer not in (Scorer.RANDOM, Scorer.LUCKY):
        return Card.DESCRIPTIONS.get(card, "Unknown card.")
    text = _match_group_description(group, scorer, amount, item=item,
                                    magnitudes=magnitudes)
    return f"{text}."


class Verb:
    """What a TOOL does to a STRUCTURE (see Structure / Tool).

    A verb is a small, reusable word: a tool CARRIES one (a shovel digs), and a
    structure answers to the verbs it can be opened with. Nothing else in the
    game knows the words — the structure table (see Structure.RESULTS) is the
    one place a verb meets a result.
    """
    DIG = 0
    REVEAL = 1
    FIX = 2
    BREAK = 3

    NAMES: ClassVar[dict[int, str]] = {
        DIG: "dig", REVEAL: "reveal", FIX: "fix", BREAK: "break",
    }
    # The past tense a structure's message reads with ("the pit is dug").
    DONE: ClassVar[dict[int, str]] = {
        DIG: "dug", REVEAL: "revealed", FIX: "fixed", BREAK: "broken",
    }
    ORDER: ClassVar[list[int]] = [DIG, REVEAL, FIX, BREAK]

    @classmethod
    def name(cls, verb):
        return cls.NAMES.get(verb, "use")

    @classmethod
    def done(cls, verb):
        return cls.DONE.get(verb, "opened")

    @classmethod
    def of(cls, item):
        """The verbs an ITEM carries, in the order it tries them.

        A tool's own list first (see items.ToolItem.verbs): the catalogue's, less
        any a Multicard has since EATEN. A structure answers with the verbs it can
        be opened by (see Structure.verbs). Whatever the kind, the verbs BUFFS
        have taught the item are appended (see Modifier.verbs and
        Game._action_buff) — which is how a block, an action or a whole card can
        be aimed at a structure and open it, exactly as a tool does.
        """
        kind = getattr(item, "kind", None)
        if kind == "tool":
            verbs = list(getattr(item, "verbs", None) or ())
        elif kind == "structure":
            verbs = list(Structure.verbs(item.value))
        else:
            verbs = []
        for verb in Modifier.verbs(item):
            if verb not in verbs:
                verbs.append(verb)
        return verbs


# The actions that open a structure, bound here because the verbs they bring are
# the Verb table's (declared just above: the Action class is written before it).
# Both handlers read it (see Game._action_dynamite / _action_stormcloud) and so
# does a structure's "Opened by" row, so no card that can open a door is left
# out of the list a player reads.
Action.OPENS = {
    Action.DYNAMITE: (Verb.DIG, Verb.REVEAL),
    Action.STORMCLOUD: (Verb.BREAK, Verb.FIX, Verb.DIG, Verb.REVEAL),
    # User request: "break, dig" — the storm in a bottle opens the two doors a
    # blast opens, in the order its own line names them (see
    # Game._action_lightning_in_a_bottle).
    Action.LIGHTNING_IN_A_BOTTLE: (Verb.BREAK, Verb.DIG),
}


class Modifier:
    """A MODIFIER: something that has been DONE to an item, and its stacks.

    User request: "create a system of modifiers for items: 'golden', 'diamond'
    and 'forgotten' are all modifiers. tokens are just blocks with the 'token'
    modifier, where the number of stacks a block has is equal to the number of
    runs more that a block acts as a token. blocks with extra triggers have a
    certain number of the 'retriggerable' modifier equal to the number of times
    they can be retriggered. v2 actions have the 'v2' modifier."

    A modifier is not what an item DOES (that is Keyword) and not what it is made
    of (that is the tables above): it is the state riding ON TOP of the item, and
    every one of them is the same shape -- a kind and a number of stacks -- so one
    table, one drawer, one sidebar row and one save field serve them all. The
    state the game already kept in fields of its own lives here now (see
    Modifiable): `quality` is the golden/diamond pair, an action's `version` is
    V2, a block's `trigger_limit` is RETRIGGERABLE stacks + 1, a Spirit token's
    `runs_left` is its TOKEN stacks, and the Shuffled trial's face-down card is
    FLIPPED -- the "similar parts of the game" the request asked to fold in.
    """
    GOLDEN = 0        # a golem folded two items into it (see Quality)
    DIAMOND = 1       # two goldens folded together
    FORGOTTEN = 2     # cannot be drawn; loses a stack every run (vodka)
    TEMPORARY = 3     # destroyed at the end of the run it was made for (a spark),
    #                   and nothing takes its place (see Game._age_modifiers)
    TOKEN = 4         # a kept block that fires every run, for its stacks
    RETRIGGERABLE = 5  # extra triggers per run, one per stack
    V2 = 6            # the upgraded version of an action
    FLIPPED = 7       # face down for the run (the Shuffled trial)
    DISABLED = 8      # silenced for the run (the Card cutter trial)
    # Using the item does not throw it away: it stays in hand, ready to use
    # again (user request: "when a card is used, discard it unless it has the
    # keyword reusable"). The keyword of the same name is derived from this, so
    # anything that can carry a modifier can be made reusable (see
    # Game._discard_used_card).
    REUSABLE = 9
    # How many protected uses an EXHAUSTING card has LEFT (see Action.EXHAUST
    # and Keyword.exhaust_left). Once it reaches zero, the next use discards the
    # item back into the deck; the count rides through a save with the rest of
    # the modifiers.
    EXHAUST = 10
    # The verbs a card has LEARNED from another one (see Action.MULTICARD): one
    # kind per verb rather than a list on the item, because a learned verb IS
    # state riding on the item, so it prints as its keyword (see Keyword.of), it
    # saves with every other modifier (see Modifier.ORDER) and a card can only
    # ever learn a verb once. The verb each kind stands for is VERB_MODIFIERS.
    VERB_DIG = 11
    VERB_REVEAL = 12
    VERB_FIX = 13
    VERB_BREAK = 14
    # How much CHEAPER a use the item has become (see Game._action_deepseek and
    # components.item_energy_cost): one stack is one energy off a use, and the
    # cost never falls below 0. It is a modifier like any other, so a discounted
    # card saves with the rest of its state and two DeepSeek hits stack.
    DISCOUNT = 15
    # The two START-OF-RUN payoffs a BUFF card grafts onto an item (user request:
    # "'+mult': gives target block or card 'run start -> +4 mult'. '+chips':
    # gives target block or card 'run start -> +30 chips'"): one stack is one
    # +30 chips / +4 mult at the start of every run, for any item the player owns
    # (see Game._apply_item_buffs). A verb buff is not a new kind at all — it is
    # one of the VERB_* modifiers above, which is why "+Break" and a Multicard's
    # stolen break are the same state.
    BUFF_CHIPS = 16
    BUFF_MULT = 17
    # The three that finish the payoff family (user request: "finish the payoff
    # family. These are +xMult, +reroll, and +cash"): the multiplier itself, a
    # Reroll card at the start of every run, and cash at the end of one. Each is
    # one stack per graft, exactly like the two above, and each pays where its
    # unit belongs — see Game._apply_item_buffs (xMult and the reroll) and
    # Game._award_cash (the cash).
    BUFF_XMULT = 18
    BUFF_REROLL = 19
    BUFF_CASH = 20
    # The NEGATIVE modifier (user request: "make all items have a 3% chance to
    # have the 'negative' modifier: all of that item's magnitudes are multiplied
    # by -2, unless it would break that item"). It is the one modifier an item is
    # BORN with rather than one that is poured onto it (see
    # rolling.roll_negative_modifier), and it is a CURSE, not a graft: no pack
    # deals it (see PACKABLE). What it does is written on the item's own numbers
    # — see magnitude_is_signed for the ones that flip and the ones that simply
    # double.
    NEGATIVE = 21

    NAMES: ClassVar[dict[int, str]] = {
        GOLDEN: "golden", DIAMOND: "diamond", FORGOTTEN: "forgotten",
        TEMPORARY: "temporary", TOKEN: "token",
        RETRIGGERABLE: "retriggerable", V2: "v2", FLIPPED: "flipped",
        DISABLED: "disabled", REUSABLE: "reusable", EXHAUST: "exhaust",
        VERB_DIG: "dig", VERB_REVEAL: "reveal", VERB_FIX: "fix",
        VERB_BREAK: "break", DISCOUNT: "discount",
        BUFF_CHIPS: "chips buff", BUFF_MULT: "mult buff",
        BUFF_XMULT: "xMult buff", BUFF_REROLL: "reroll buff",
        BUFF_CASH: "cash buff",
        NEGATIVE: "negative",
    }
    DESCRIPTIONS: ClassVar[dict[int, str]] = {
        FORGOTTEN: "Cannot be drawn. It loses 1 stack a level, and each "
                   "forgotten stack in your deck pays a random item. Drawn "
                   "again once gone.",
        TEMPORARY: "Destroyed at the end of the level it was made for.",
        TOKEN: "It fires every roll, for as many levels as it has stacks left.",
        RETRIGGERABLE: "It can be triggered once more per stack, every level.",
        V2: "The upgraded version of a tool.",
        FLIPPED: "Face down: its text and its payoffs are turned over for the level.",
        DISABLED: "Silenced for the level: its score effect does nothing.",
        REUSABLE: "Using it does not discard or destroy it: it stays in your hand, ready "
                  "to be used again.",
        EXHAUST: ("It can be used this many times without being discarded; "
                  "using it again after that discards it back into the deck."),
        VERB_DIG: "This card can DIG: use it on a pit and something comes out.",
        VERB_REVEAL: ("This card can REVEAL: use it on a buried structure and "
                      "it shows itself."),
        VERB_FIX: "This card can FIX: use it on a broken structure to mend it.",
        VERB_BREAK: "This card can BREAK: use it on a structure to smash it open.",
        DISCOUNT: ("Using it costs this many less energy, and never less than "
                   "none."),
        BUFF_CHIPS: (f"Gives +{MAGNITUDES.BUFF_CHIPS:g} chips at the start of "
                     f"every level, for each stack."),
        BUFF_MULT: (f"Gives +{MAGNITUDES.BUFF_MULT:g} mult at the start of every "
                    f"level, for each stack."),
        BUFF_XMULT: (f"Gives +{MAGNITUDES.BUFF_XMULT:g} xMult at the start of "
                     f"every level, for each stack."),
        BUFF_REROLL: (f"Creates {MAGNITUDES.BUFF_REROLL:g} Reroll card at the "
                      f"start of every level, for each stack."),
        BUFF_CASH: (f"Gives +${MAGNITUDES.BUFF_CASH:g} at the end of every level, "
                    f"for each stack."),
        NEGATIVE: (f"Every magnitude is multiplied by {NEGATIVE_FACTOR:g}. A "
                   f"chance, a count or a factor is multiplied by "
                   f"{NEGATIVE_DOUBLE_FACTOR:g} instead."),
    }
    # The colour a mark on the tile wears (see ui._draw_modifier_marks). A
    # modifier that already has its own face in the UI (v2's gold frame, a
    # token's chip) carries none.
    COLORS: ClassVar[dict[int, tuple | None]] = {
        GOLDEN: (232, 190, 74),
        DIAMOND: (140, 222, 236),
        FORGOTTEN: (158, 140, 196),
        TEMPORARY: (206, 150, 112),
        TOKEN: (186, 158, 238),
        RETRIGGERABLE: (126, 200, 142),
        V2: None,
        FLIPPED: None,
        DISABLED: (120, 120, 120),
        # Reusable has no mark of its own: its whole point is that the item
        # stays, so a badge would only decorate a tile that never moves. Exhaust
        # has none either: the keyword line prints the uses left.
        REUSABLE: None,
        EXHAUST: None,
        # A learned verb has no mark: the keyword line already prints the word
        # itself, and four more dots on a tile would only crowd it.
        VERB_DIG: None,
        VERB_REVEAL: None,
        VERB_FIX: None,
        VERB_BREAK: None,
        # The discount has no mark either: the info box's energy badge prints the
        # price it left behind, which is the number that changed.
        DISCOUNT: None,
        # The two start payoffs wear a mark, because nothing else on a block's
        # tile would say it pays at the start of a run.
        BUFF_CHIPS: (208, 190, 96),
        BUFF_MULT: (120, 150, 214),
        # The three that finish the family wear marks for the same reason: a
        # tile would otherwise say nothing about the gift it carries. Each takes
        # its card's colour so the two read as one thing.
        BUFF_XMULT: (152, 96, 208),
        BUFF_REROLL: (86, 170, 142),
        BUFF_CASH: (110, 168, 72),
        # The negative modifier wears a bruise: it is a curse, not a gift (see
        # PACKABLE), and a tile has to look like something is wrong with it.
        NEGATIVE: (196, 72, 116),
    }
    # A modifier whose stacks are a COUNTDOWN: one is spent at the end of every
    # run (see Game._age_modifiers).
    AGES_PER_RUN: ClassVar[tuple] = (FORGOTTEN,)
    # The stacks a TOKEN carries when it never expires (a v2 token).
    PERMANENT: ClassVar[int] = -1
    # --- Modifiers as ITEMS (what a Modifier Pack deals) ---------------------
    # User request: "add 'modifier packs', which have modifiers in them." A
    # modifier pack hands over a GRAFT rather than a thing: the option is an item
    # whose whole text is one modifier, and using it on one of the player's own
    # items writes that modifier onto it for good (see items.ModifierItem and
    # Game._apply_modifier_item). The tables below are the three answers the pack
    # and the codex need: what each graft is worth, which ones can be dealt at
    # all, and what each one may be poured onto.
    #
    # WHAT a graft is worth, in cash. The tier follows it by the one rarity rule
    # (see Rarity.from_price), so a "Break" rune is an ordinary find and the
    # xMult graft is an Epic one — the same ladder the +BUFF cards are on, since
    # a graft and a card that pours the same gift are worth the same thing
    # (compare Action.PRICES). The kinds that are not sold at all — the states a
    # golem, a trial or a run leaves on an item — carry their tier's own number
    # so the codex can still stripe them.
    PRICES: ClassVar[dict[int, int]] = {
        # The six modifier items converted to tools keep their old bands; the
        # other modifier items are commented out (user request).
        REUSABLE: 30, V2: 44, GOLDEN: 44, TOKEN: 40, DIAMOND: 50,
        NEGATIVE: 24,
        # VERB_BREAK: 26, VERB_DIG: 26, VERB_FIX: 26, VERB_REVEAL: 26,
        # RETRIGGERABLE: 32, BUFF_CHIPS: 32, DISCOUNT: 34,
        # BUFF_MULT: 36, BUFF_REROLL: 40, BUFF_CASH: 42,
        # BUFF_XMULT: 46, EXHAUST: 30,
        # FORGOTTEN: 24, TEMPORARY: 24, FLIPPED: 24, DISABLED: 24,
    }
    # The grafts a MODIFIER PACK may deal, in table order. A pack hands over a
    # gift, so the four CURSES (forgotten, temporary, flipped, disabled) are not
    # in it, and neither are the two that are not gifts at all: the two TIERS are
    # earned at a golem or an anvil (see Quality.combines_into), where a fold pays
    # for them with an item, and a token is a block KEPT rather than a block
    # marked (see items.ScorerToken). Everything here is state the item did not
    # have, applied once and kept.
    #
    # User request: "if there is no difference between the dig gift, reveal gift,
    # fix gift, break gift, chips buff, +mult buff, xmult buff, reroll buff, cash
    # buff (which are all modifiers), and the +dig, +reveal, +fix, +break, +chips,
    # +mult, +xmult, +reroll, +cash (all tools), then remove the modifiers I
    # mentioned because they are duplicates." There was none: both poured the
    # same modifier, the same number of stacks, for no energy, and both were
    # spent by the use (compare Game._action_buff with Game._apply_modifier_item).
    # So those nine grafts are gone, the nine STATES stay (the +BUFF cards write
    # them), and what a pack has left to hand over is the kit: the five states no
    # card pours.
    # COMMENTED OUT with the modifier pack (user request: "remove modifier pack
    # and reliquary"). The other modifier items are commented out, leaving no
    # modifier item for a pack to deal.
    PACKABLE: ClassVar[tuple] = ()
    # PACKABLE: ClassVar[tuple] = (
    #     REUSABLE, RETRIGGERABLE, V2, EXHAUST, DISCOUNT,
    # )
    # What each graft may be POURED ONTO, as the item kinds that take it. A kind
    # with no row applies to anything the player owns, because a payoff is read
    # off the item however it is made (see Game._apply_item_buffs); the rows here
    # are the ones whose meaning only exists on one sort of item — a v2 is an
    # action's version, a trigger limit is a block's, an energy discount is a
    # cost, and a verb is something you AIM.
    APPLIES_TO: ClassVar[dict[int, frozenset]] = {
        V2: frozenset({"action", "tool"}),
        EXHAUST: frozenset({"action", "tool"}),
        DISCOUNT: frozenset({"action", "tool"}),
        REUSABLE: frozenset({"action", "tool"}),
        RETRIGGERABLE: frozenset({"block", "scorer"}),
        TOKEN: frozenset({"block"}),
        VERB_DIG: frozenset({"block", "action", "tool"}),
        VERB_REVEAL: frozenset({"block", "action", "tool"}),
        VERB_FIX: frozenset({"block", "action", "tool"}),
        VERB_BREAK: frozenset({"block", "action", "tool"}),
    }
    # The item kinds in the order an "Applies to" line names them.
    KIND_ORDER: ClassVar[tuple] = ("block", "action", "tool", "card", "passive")
    # What a modifier ITEM is CALLED (the tile's label, the message a use
    # prints, the codex entry). The modifier's own name is lowercase because it
    # is read inside a sentence about an item ("golden, forgotten x3"), and a
    # graft standing on its own needs a name of its own — the four verbs say
    # "gift" so a tile reading "Break" cannot be mistaken for a verb the item
    # already has.
    TITLES: ClassVar[dict[int, str]] = {
        GOLDEN: "Golden", DIAMOND: "Diamond",
        TOKEN: "Token", V2: "Version 2", REUSABLE: "Reusable",
        NEGATIVE: "Negative",
        # COMMENTED OUT with the other modifier items (user request: "convert
        # golden, diamond, negative, version 2, reusable, token into tools and
        # comment out all other modifier items").
        # FORGOTTEN: "Forgetting", TEMPORARY: "Tempers",
        # RETRIGGERABLE: "Retrigger", FLIPPED: "Flipping",
        # DISABLED: "Silence", EXHAUST: "Extra Use", DISCOUNT: "Discount",
        # VERB_DIG: "Dig Gift", VERB_REVEAL: "Reveal Gift",
        # VERB_FIX: "Fix Gift", VERB_BREAK: "Break Gift",
        # BUFF_CHIPS: "Chips Buff", BUFF_MULT: "Mult Buff",
        # BUFF_XMULT: "xMult Buff", BUFF_REROLL: "Reroll Buff",
        # BUFF_CASH: "Cash Buff",
    }
    # The mark a modifier ITEM wears on its own tile, and the face colour behind
    # it. They are separate from COLORS above: that table is about the small
    # badge an item carrying a modifier wears, and these are about a tile whose
    # WHOLE subject is the modifier (a few of those kinds have no badge at all).
    GLYPHS: ClassVar[dict[int, str]] = {
        GOLDEN: "\u2605", DIAMOND: "\u25c6", TOKEN: "\u25cb",
        V2: "2", REUSABLE: "\u221e", NEGATIVE: "\u2212",
        # The verb marks stay: the structure badge reads their colour and glyph.
        VERB_DIG: "d", VERB_REVEAL: "r", VERB_FIX: "f", VERB_BREAK: "b",
        # COMMENTED OUT with the other modifier items: FORGOTTEN: "?",
        # TEMPORARY: "T", RETRIGGERABLE: "\u21bb", FLIPPED: "\u25e7",
        # DISABLED: "\u2715", EXHAUST: "E", DISCOUNT: "\u2193",
        # BUFF_CHIPS: "c", BUFF_MULT: "m", BUFF_XMULT: "x",
        # BUFF_REROLL: "\u21ba", BUFF_CASH: "$",
    }
    TILE_COLORS: ClassVar[dict[int, tuple]] = {
        GOLDEN: (142, 116, 46), DIAMOND: (62, 116, 126),
        TOKEN: (100, 86, 134), V2: (112, 94, 48),
        REUSABLE: (66, 108, 118), NEGATIVE: (104, 54, 72),
        # The verb marks stay: the structure badge reads their colour and glyph.
        VERB_DIG: (92, 80, 60), VERB_REVEAL: (78, 90, 116),
        VERB_FIX: (78, 108, 84), VERB_BREAK: (118, 72, 72),
        # COMMENTED OUT with the other modifier items:
        # FORGOTTEN: (84, 74, 106), TEMPORARY: (110, 82, 62),
        # RETRIGGERABLE: (66, 116, 78), FLIPPED: (78, 78, 78),
        # DISABLED: (62, 62, 62), EXHAUST: (116, 86, 70),
        # DISCOUNT: (74, 108, 86),
        # BUFF_CHIPS: (112, 100, 50), BUFF_MULT: (58, 74, 112),
        # BUFF_XMULT: (82, 52, 112), BUFF_REROLL: (46, 88, 74),
        # BUFF_CASH: (62, 92, 42),
    }
    ORDER: ClassVar[list[int]] = [GOLDEN, DIAMOND, FORGOTTEN, TEMPORARY,
                                  TOKEN, RETRIGGERABLE, V2, FLIPPED, DISABLED,
                                  REUSABLE, EXHAUST,
                                  VERB_DIG, VERB_REVEAL, VERB_FIX, VERB_BREAK,
                                  DISCOUNT, BUFF_CHIPS, BUFF_MULT,
                                  BUFF_XMULT, BUFF_REROLL, BUFF_CASH, NEGATIVE]
    # The modifier a VERB is, so a card's learned verbs can be read as verbs and
    # written as modifiers without a second mapping (see verbs / Verb.of).
    VERB_MODIFIERS: ClassVar[dict[int, int]] = {
        Verb.DIG: VERB_DIG, Verb.REVEAL: VERB_REVEAL,
        Verb.FIX: VERB_FIX, Verb.BREAK: VERB_BREAK,
    }
    # The modifiers that ride from an ITEM onto the BLOCK a placement builds from
    # it (see Game._place_block_at). A placed block and the item behind it are
    # ONE existence (see Game._set_quality), so a graft written on the item has to
    # be worn by the block too — a buffed block is aimable at a door (see
    # Verb.of) and its tile shows the gift (see ui._draw_modifier_marks). What is
    # NOT here is state that only an ITEM can be: a block cannot be forgotten,
    # flipped or disabled, an action's version and uses are not a block's, and a
    # TOKEN is a block KEPT rather than a mark a block wears.
    BLOCK_TRANSFER: ClassVar[tuple] = (
        GOLDEN, DIAMOND, RETRIGGERABLE,
        VERB_DIG, VERB_REVEAL, VERB_FIX, VERB_BREAK,
        BUFF_CHIPS, BUFF_MULT, BUFF_XMULT, BUFF_REROLL, BUFF_CASH,
        # A negative ITEM's block wears the same bruise: the block's numbers are
        # the item's numbers (see Game._place_block_at), so its tile has to say
        # why they are written with a minus in front of them.
        NEGATIVE,
    )

    @classmethod
    def name(cls, modifier):
        return cls.NAMES.get(modifier, "")

    @classmethod
    def color(cls, modifier):
        return cls.COLORS.get(modifier)

    @classmethod
    def description(cls, modifier):
        """One line: what this modifier does to the item carrying it.

        The two TIERS answer with the Quality text, because that is where the
        ladder (and what it is worth) is explained; every other modifier answers
        with its own row.
        """
        if modifier == cls.GOLDEN:
            return Quality.description(Quality.GOLDEN)
        if modifier == cls.DIAMOND:
            return Quality.description(Quality.DIAMOND)
        return cls.DESCRIPTIONS.get(modifier, "")

    @classmethod
    def stacks(cls, item, modifier):
        """How many stacks of ``modifier`` the item carries (0 for none)."""
        getter = getattr(item, "modifier_stacks", None)
        if getter is None:
            return 0
        return getter(modifier)

    @classmethod
    def has(cls, item, modifier):
        return cls.stacks(item, modifier) != 0

    @classmethod
    def set_stacks(cls, item, modifier, stacks):
        """Give the item exactly this many stacks (0 removes the modifier)."""
        setter = getattr(item, "set_modifier_stacks", None)
        if setter is not None:
            setter(modifier, stacks)
        return item

    @classmethod
    def add(cls, item, modifier, stacks=1):
        if (modifier == cls.EXHAUST and item is not None
                and getattr(item, "kind", None) in ("action", "tool")):
            value = getattr(item, "value", None)
            modifiers = getattr(item, "_modifiers", None) or {}
            if value not in Action.EXHAUST and cls.EXHAUST not in modifiers:
                stacks += 1
        return cls.set_stacks(item, modifier, cls.stacks(item, modifier) + stacks)

    @classmethod
    def of(cls, item):
        """Every modifier on the item, as (modifier, stacks) in table order."""
        return [(modifier, cls.stacks(item, modifier)) for modifier in cls.ORDER
                if cls.stacks(item, modifier)]

    @classmethod
    def verbs(cls, item):
        """The verbs an item has LEARNED, in Verb.ORDER (see VERB_MODIFIERS).

        The other half of Verb.of: that one asks what an item's own table CARRIES,
        this one what the item has picked up along the way (see
        Action.MULTICARD). A card with no learned verbs answers [].
        """
        return [verb for verb in Verb.ORDER
                if cls.stacks(item, cls.VERB_MODIFIERS[verb])]

    @classmethod
    def line(cls, item):
        """What the sidebar prints: "golden, forgotten x3" ("" for none)."""
        words = []
        for modifier, stacks in cls.of(item):
            name = cls.name(modifier)
            if modifier == cls.TOKEN:
                words.append(f"{name} ({stacks if stacks >= 0 else 'permanent'})")
            elif stacks != 1:
                words.append(f"{name} x{stacks}")
            else:
                words.append(name)
        return ", ".join(words)

    # --- modifiers as ITEMS (see PACKABLE / PRICES) --------------------------
    @classmethod
    def title(cls, modifier):
        """What a modifier ITEM of this kind is called (see TITLES)."""
        return cls.TITLES.get(modifier) or cls.name(modifier).capitalize()

    @classmethod
    def rarity(cls, modifier):
        """How rare a modifier is: its graft's price's tier (see Rarity.BANDS).

        The one rarity rule, as everywhere else that sells one thing at a time:
        a Reusable graft is Common and a Version 2 is Rare (see PRICES). A
        modifier pack draws its options by exactly this (see
        Shop._roll_modifier_option), so an ordinary graft comes up most often.
        """
        return Rarity.from_price(cls.PRICES.get(modifier, 0))

    @classmethod
    def glyph(cls, modifier):
        """The mark a modifier ITEM's tile wears (see ui.draw_modifier)."""
        return cls.GLYPHS.get(modifier, "+")

    @classmethod
    def tile_color(cls, modifier):
        """The face colour of a modifier ITEM's tile."""
        return cls.TILE_COLORS.get(modifier, (96, 96, 108))

    @classmethod
    def is_packable(cls, modifier):
        """True when a Modifier Pack may deal this modifier (see PACKABLE)."""
        return modifier in cls.PACKABLE

    @classmethod
    def applies_to(cls, modifier):
        """The item kinds this modifier can be poured onto (None = any)."""
        return cls.APPLIES_TO.get(modifier)

    @classmethod
    def applies_to_text(cls, modifier):
        """What a modifier item's "Applies to" row says."""
        kinds = cls.applies_to(modifier)
        if kinds is None:
            return "Any item you own"
        ordered = []
        for kind in list(cls.KIND_ORDER) + sorted(kinds):
            if kind not in kinds:
                continue
            word = "tool" if kind in ("action", "tool") else kind
            if word not in ordered:
                ordered.append(word)
        if len(ordered) == 1:
            return f"A {ordered[0]}, and nothing else"
        return "A " + ", ".join(ordered[:-1]) + f" or {ordered[-1]}"

    @classmethod
    def can_apply(cls, modifier, item):
        """True when this modifier may land on ``item`` and would DO something.

        Two questions, and both must be answered yes. The first is the KIND (see
        APPLIES_TO): a v2 is an action's version and a discount is a cost, so
        neither has any meaning on a block. The second is whether the pour would
        change anything at all, because a pick spent on a no-op is a pick wasted:
        a verb the item already knows, a v2 it already is, one tier too many (see
        Quality.combines_into, the same ladder a golem fold climbs), and the
        STATES (reusable, extra use) are refused when already carried. The
        payoffs are numbers, so they always have room for one more stack.
        """
        if item is None:
            return False
        kind = getattr(item, "kind", None)
        if kind is None and hasattr(item, "shape"):
            kind = "block"      # a block standing on the board carries no kind
        allowed = cls.applies_to(modifier)
        if allowed is not None and kind not in allowed:
            return False
        if modifier in cls.VERB_MODIFIERS.values():
            return not cls.has(item, modifier)
        if modifier == cls.V2:
            return (kind == "action"
                    and Action.can_upgrade(getattr(item, "value", None))
                    and not cls.has(item, cls.V2))
        if modifier in (cls.GOLDEN, cls.DIAMOND):
            if not can_take_quality_or_curse(item):
                return False
            wanted = (Quality.GOLDEN if modifier == cls.GOLDEN
                      else Quality.DIAMOND)
            return Quality.combines_into(Quality.of(item)) == wanted
        if modifier == cls.NEGATIVE:
            return (not cls.has(item, cls.NEGATIVE)
                    and can_take_quality_or_curse(item))
        if modifier == cls.EXHAUST:
            # Any tool (an action or a tool) can carry an extra use; an
            # action/tool with no catalogue exhaust row gets its base one use
            # when the graft is poured (see Modifier.add).
            return kind in ("action", "tool")
        if modifier == cls.REUSABLE:
            # A FREE item can never be made reusable (user request: "make all
            # current items not able to make 0-energy items reusable"): its use
            # costs the run nothing, so a reusable one would be an engine that
            # never stops — the pour is refused like any other no-op, and the
            # graft is kept (see Game._apply_modifier_item).
            return not cls.has(item, modifier) and can_be_reusable(item)
        if modifier in (cls.TOKEN, cls.FLIPPED, cls.DISABLED,
                        cls.FORGOTTEN, cls.TEMPORARY):
            return not cls.has(item, modifier)
        return True

    @classmethod
    def graft_text(cls, modifier, stacks=1):
        """What pouring ``stacks`` of a modifier onto an item does, in a clause.

        The ONE sentence for a graft, so the pack's message, the item's own
        "(use -> ...)" pair and the info box cannot disagree (see Trigger.effect
        and Game._apply_modifier_item). The payoffs read buff_payoff_text, which
        is where their per-stack figure lives; the rest say what they change.
        """
        payoff = buff_payoff_text(modifier, stacks)
        if payoff:
            return payoff
        verb = next((verb for verb, kind in cls.VERB_MODIFIERS.items()
                     if kind == modifier), None)
        if verb is not None:
            return f"it can {Verb.name(verb)}"
        return {
            cls.REUSABLE: "using it does not discard or destroy it",
            cls.RETRIGGERABLE: ("it triggers once more per level, per stack"),
            cls.V2: "it becomes the v2 version",
            cls.EXHAUST: "it has one more use",
            cls.DISCOUNT: "every use costs 1 less energy, per stack",
            cls.GOLDEN: "it rises a tier, doubling its magnitudes",
            cls.DIAMOND: "it rises a tier, doubling its magnitudes",
            cls.TOKEN: "it is kept, firing every roll",
        }.get(modifier, cls.description(modifier))


class Modifiable:
    """The ITEM side of the modifier system: a {modifier: stacks} bag.

    Mixed into every item class (and into a Block), so the state a modifier
    describes is one dictionary on the item rather than a field per feature. The
    properties the rest of the game already reads and writes -- an item's
    ``quality``, an action's ``version``, a block's ``trigger_limit``, a card's
    ``flipped`` -- are views over it, which is why the golem, the sidebar, the
    save file and the trials all work unchanged while the truth lives here.
    """
    # Created on first use, so an item class needs no constructor changes and a
    # hand-built item (a test's, a save's) still has a home for its modifiers.
    _modifiers = None

    def modifier_stacks(self, modifier):
        """How many stacks of ``modifier`` this item carries (0 for none)."""
        return (self._modifiers or {}).get(modifier, 0)

    def set_modifier_stacks(self, modifier, stacks):
        """Give this item exactly this many stacks (0 removes the modifier)."""
        if self._modifiers is None:
            self._modifiers = {}
        stacks = int(stacks)
        if stacks and modifier in (Modifier.GOLDEN, Modifier.DIAMOND):
            other = (Modifier.DIAMOND if modifier == Modifier.GOLDEN
                     else Modifier.GOLDEN)
            self._modifiers.pop(other, None)
        if stacks or modifier == Modifier.EXHAUST:
            # An exhausted item keeps a zero EXHAUST stack so the game still
            # knows its next use must discard it back into the deck (an item
            # with no exhaust row, like a tool given Extra Use, has no other
            # record that it is exhausting).
            self._modifiers[modifier] = stacks
        else:
            self._modifiers.pop(modifier, None)
        return self

    def add_modifier(self, modifier, stacks=1):
        """Add stacks to this item's modifier (see Modifier.add)."""
        return self.set_modifier_stacks(
            modifier, self.modifier_stacks(modifier) + stacks)

    def modifiers(self):
        """Every modifier on this item, as (modifier, stacks) in table order."""
        return Modifier.of(self)

    # --- the item's own magnitudes (see ItemMagnitude) ----------------------
    # Created on first use, exactly like _modifiers, so an item class needs no
    # constructor change and a hand-built item (a test's, a save's) still has a
    # home for numbers it carries of its own. A slot that is not here reads its
    # catalogue base instead (see components.item_magnitude), so an untouched
    # item stores nothing at all.
    _magnitudes = None

    # ...and, beside it, HOW those numbers got to where they are: a {slot key:
    # [(op, operand, label), ...]} bag in the order the stages were applied
    # (see components.magnitude_stages). Created on first use like the
    # magnitudes themselves, so an untouched item stores nothing at all.
    _magnitude_steps = None

    def magnitude_step_log(self):
        """The stages this item's magnitudes went through."""
        return magnitude_stages(self)

    def magnitude_overrides(self):
        """This item's own magnitude values, keyed by slot (never the bases)."""
        return self._magnitudes or {}

    def magnitude(self, key):
        """What this item carries for one magnitude slot right now."""
        return item_magnitude(self, key)

    def set_magnitude(self, key, value):
        """Write one magnitude onto this item (see components.set_item_magnitude)."""
        return set_item_magnitude(self, key, value)

    def magnitude_slots(self):
        """Every magnitude this item declares, in the order its box lists them."""
        return item_magnitude_slots(self)

    @property
    def quality(self):
        """The golem TIER of this item, read from its golden/diamond stacks."""
        if self.modifier_stacks(Modifier.DIAMOND):
            return Quality.DIAMOND
        if self.modifier_stacks(Modifier.GOLDEN):
            return Quality.GOLDEN
        return Quality.NORMAL

    @quality.setter
    def quality(self, quality):
        self.set_modifier_stacks(Modifier.GOLDEN,
                                 1 if quality == Quality.GOLDEN else 0)
        self.set_modifier_stacks(Modifier.DIAMOND,
                                 1 if quality == Quality.DIAMOND else 0)

    @property
    def trigger_limit(self):
        """Triggered times per run: 1 plus its RETRIGGERABLE stacks."""
        return 1 + self.modifier_stacks(Modifier.RETRIGGERABLE)

    @trigger_limit.setter
    def trigger_limit(self, limit):
        self.set_modifier_stacks(Modifier.RETRIGGERABLE, max(0, int(limit) - 1))

    @property
    def version(self):
        """An action's version: 2 while it carries the V2 modifier."""
        return 2 if self.modifier_stacks(Modifier.V2) else 1

    @version.setter
    def version(self, version):
        self.set_modifier_stacks(Modifier.V2, 1 if int(version) >= 2 else 0)

    @property
    def flipped(self):
        """True while the item is face down (the Shuffled trial's FLIPPED)."""
        return bool(self.modifier_stacks(Modifier.FLIPPED))

    @flipped.setter
    def flipped(self, flipped):
        self.set_modifier_stacks(Modifier.FLIPPED, 1 if flipped else 0)


class Quality:
    """What an item has BECOME: the tier a golem leaves it at (see Structure).

    User request: "make items combined by the golem 'golden', and show that in
    their name and appearance. make the player able to combine two golden items
    into a diamond item, with 4x the magnitude of the original item." A golem
    folds two of the same item into one, so the item it makes is GOLDEN, and two
    golden items fold into a DIAMOND.

    The tiers are one small table rather than a flag on each item, because every
    word about them comes from the same row: the word a name is prefixed with,
    the multiplier the tier is worth, the colour a tile wears, and what the tier
    combines INTO. One golem always doubles, so GOLDEN is 2x the plain item and
    DIAMOND (two goldens) 4x — and DIAMOND has no COMBINES_INTO entry, which is
    what makes it the last tier.
    """
    NORMAL = 0
    GOLDEN = 1
    DIAMOND = 2

    # The word an item's name is prefixed with ("" for an untouched item).
    NAMES: ClassVar[dict[int, str]] = {
        NORMAL: "", GOLDEN: "Golden", DIAMOND: "Diamond",
    }
    # What a tier is worth against the PLAIN item it was combined from.
    MULTIPLIERS: ClassVar[dict[int, int]] = {
        NORMAL: 1, GOLDEN: 2, DIAMOND: 4,
    }
    # The tier a golem makes of two items of this one; a missing entry is final,
    # so a diamond is never combined again.
    COMBINES_INTO: ClassVar[dict[int, int]] = {
        NORMAL: GOLDEN, GOLDEN: DIAMOND,
    }
    # The colour a combined item wears, on its frame and its gem (None: plain).
    COLORS: ClassVar[dict[int, tuple]] = {
        NORMAL: None,
        GOLDEN: (232, 190, 74),      # gold
        DIAMOND: (140, 222, 236),    # pale diamond blue
    }
    ORDER: ClassVar[list[int]] = [NORMAL, GOLDEN, DIAMOND]

    @classmethod
    def name(cls, quality):
        return cls.NAMES.get(quality, "")

    @classmethod
    def of(cls, item):
        """An item's tier (NORMAL for anything a golem never touched)."""
        return getattr(item, "quality", cls.NORMAL)

    @classmethod
    def title(cls, item):
        """The word an item's name is prefixed with: "Golden Lantern", ..."""
        name = cls.name(cls.of(item))
        return f"{name} " if name else ""

    @classmethod
    def multiplier(cls, quality):
        return cls.MULTIPLIERS.get(quality, 1)

    @classmethod
    def combines_into(cls, quality):
        """The tier two items of this one make, or None when they make nothing."""
        return cls.COMBINES_INTO.get(quality)

    @classmethod
    def color(cls, quality):
        return cls.COLORS.get(quality)

    @classmethod
    def description(cls, quality):
        """One line: what the tier is worth, and what it can still become."""
        made = cls.combines_into(quality)
        words = (f"A golem's work: {cls.multiplier(quality)}x what the plain "
                 f"item was.")
        if made is None:
            return words + " Nothing combines it further."
        return (words + f" Two {cls.name(quality).lower()} items make a "
                        f"{cls.name(made).lower()} "
                        f"({cls.multiplier(made)}x).")


class Ability:
    """What an ITEM can be used for: the one contract the S key dispatches.

    An ability is the reusable half of an item's behaviour -- WHICH targets it
    needs, HOW pressing S uses it, and which Game method carries it out. The
    item's KIND only decides how often it may fire and what pays for it (a tool
    is reusable and spends energy, an action is spent when it fires, a block's
    own ability fires from the block), so a new capability is one row here plus
    one handler, and nothing else: no new key, no new refusal wording, no new
    sidebar branch (see Game._use_ability and Game._describe_item).

    The TARGET GRAMMAR is deliberately tiny, because the player only has to
    learn it once: an ability needs nothing, one structure, one other item, or
    whatever number of targets the item itself asks for (an action's own
    required_targets). What it needs is NEEDS, what pressing S does is USAGE, and
    the numbers are the info box's own corner boxes (see ui.info_target_count /
    ui.info_energy_cost) rather than a sentence, so nothing states a target count
    or a price twice (user request: "remove redundant parts of the info pop-up
    about the item's energy or targets").
    """

    OPEN = 0        # a tool's verb, applied to one structure
    APPLY = 1       # an action, applied to the targets it asks for
    OPEN_PACK = 2   # a pack: deal its options and keep part of them
    DISCARD = 3     # throw this item away with one other item, then draw
    MODIFY = 4      # a tool that pours MODIFIERS onto a card or one of your items
    DRAW_TOOL = 5   # a Mime block: draw a tool out of the deck, for one energy
    # A MODIFIER item: pour the graft it carries onto ONE of the player's own
    # items, for good (see items.ModifierItem / Game._apply_modifier_item). It is
    # the item that a Modifier Pack deals, and it is the one ability whose actor
    # is spent by being used rather than thrown back in the deck.
    ENCHANT = 6

    NAMES: ClassVar[dict[int, str]] = {
        OPEN: "Open", APPLY: "Apply", OPEN_PACK: "Open", DISCARD: "Discard",
        MODIFY: "Modify", DRAW_TOOL: "Draw", ENCHANT: "Enchant",
    }
    # The target grammar: what an ability needs, and how many. "target" means
    # the item itself decides (an action's own required_targets).
    NEEDS: ClassVar[dict[int, tuple[str, int]]] = {
        OPEN: ("structure", 1),
        APPLY: ("target", 0),
        OPEN_PACK: ("nothing", 0),
        DISCARD: ("item", 1),
        MODIFY: ("item", 1),
        DRAW_TOOL: ("nothing", 0),
        ENCHANT: ("item", 1),
    }
    # What firing it spends is NOT in this table any more: neither currency has
    # a second home. A used card is destroyed by the Reusable rule (see
    # Keyword.survives), and the energy is the info box's own corner box (see
    # ui.info_energy_cost) — which is why the numbers are not spelled out in the
    # item's rows at all.
    # What pressing S DOES with this ability, in words and with no numbers: the
    # count and the cost are the info box's corner boxes and the item's own
    # keywords (user request: "remove redundant parts of the info pop-up about
    # the item's energy or targets"), so the row says the one thing neither of
    # them can — what the key is for.
    USAGE: ClassVar[dict[int, str]] = {
        OPEN: "Use it on a structure with S",
        APPLY: "Use it on its target with S",
        OPEN_PACK: "Open it with S",
        DISCARD: "Discard it along with another item, with S",
        MODIFY: "Pour it onto a card with S",
        DRAW_TOOL: "Use it to draw a tool out of the deck with S, which discards "
                   "the block",
        ENCHANT: "Pour it onto one of your own items with S",
    }
    # The one Game method that carries each ability out, kept beside the row so
    # an ability cannot exist without a handler (see Game._use_ability).
    HANDLERS: ClassVar[dict[int, str]] = {
        OPEN: "_apply_tool",
        APPLY: "_apply_action",
        OPEN_PACK: "_open_owned_pack",
        DISCARD: "_use_wasteful",
        MODIFY: "_apply_modifier_tool",
        DRAW_TOOL: "_use_mime",
        ENCHANT: "_apply_modifier_item",
    }
    # What one use of the ability spends of the run's ENERGY. A tool's and an
    # action's own price stays where it is (Tool.ENERGY / Action.ENERGY, read by
    # ui.info_energy_cost); this is the only home for an ability whose item kind
    # does not normally pay for a use at all — a BLOCK that asks for energy, like
    # a Mime's S (user request: "on use, draw a tool (0 targets, 1 energy)").
    ENERGY: ClassVar[dict[int, int]] = {DRAW_TOOL: 1}
    ORDER: ClassVar[list[int]] = [OPEN, APPLY, OPEN_PACK, DISCARD, MODIFY,
                                  DRAW_TOOL, ENCHANT]

    @classmethod
    def name(cls, ability):
        return cls.NAMES.get(ability, "Use")

    @classmethod
    def of(cls, item):
        """The ability ``item`` fires with S, or None when it has none.

        The item's KIND decides, except for a block, whose abilities come from
        its own effects: Wasteful and Mime are the block abilities, and every
        future one is a single line here -- which is what keeps the S key from
        growing another branch for each of them.
        """
        if item is None:
            return None
        kind = getattr(item, "kind", None)
        if kind == "tool":
            # A tool OPENS a structure -- unless its table says it pours a
            # modifier onto a card instead (a vodka), or that it has no verbs at
            # all (a lump of dirt, which cannot be used). The verbs are the
            # ITEM's own, so a card that ate the last one off a brick leaves it
            # as unusable as the dirt it now reads like (see Verb.of).
            if Tool.modifies(item.value):
                return cls.MODIFY
            return cls.OPEN if Verb.of(item) else None
        if kind == "action":
            return cls.APPLY
        if kind == "modifier":
            # A modifier ITEM is a graft waiting to be poured: the one ability
            # whose actor is spent by being used (see Game._apply_modifier_item).
            return cls.ENCHANT
        if kind == "pack":
            return cls.OPEN_PACK
        if Verb.of(item):
            # A BLOCK (or any other kind) that a BUFF taught a verb opens a
            # structure exactly as a tool does (user request: a buffed block
            # "becomes aimable at structures and opens them" — see
            # Game._action_buff). It is used with S like any other ability.
            return cls.OPEN
        if Effect.MIME in (getattr(item, "effects", None) or ()):
            # A Mime block is used with nothing selected: S draws a tool out of
            # the deck for one energy (see Game._use_mime).
            return cls.DRAW_TOOL
        if Effect.WASTEFUL in (getattr(item, "effects", None) or ()):
            return cls.DISCARD
        return None

    @classmethod
    def usage(cls, ability, item=None):
        """What pressing S does with this ability, in words and no numbers.

        User request: "remove redundant parts of the info pop-up about the item's
        energy or targets" — those two numbers are the info box's corner boxes
        (see ui.info_badges) and what the use spends of the ITEM is the item's
        keyword (see components.Keyword), so the row only has to say what the key
        is for.
        """
        if (ability == cls.MODIFY and item is not None
                and getattr(item, "kind", None) == "tool"
                and Tool.modify_target(getattr(item, "value", None)) == "item"):
            return "Pour it onto one of your own items with S"
        return cls.USAGE.get(ability, "Press S to use it")

    @classmethod
    def handler(cls, ability):
        """The Game method that carries the ability out (or None)."""
        return cls.HANDLERS.get(ability)

    @classmethod
    def energy(cls, ability):
        """The energy one use of this ability costs (0 when it is free).

        Only an item whose KIND does not already price its use reads this (see
        the ENERGY table): a tool's and an action's own energy is their table's,
        so this never states a second price for them.
        """
        return cls.ENERGY.get(ability, 0)


class Structure:
    """A thing on the board the player OPENS with a tool to get something out.

    Structures are what the shelf sells now (user request: "replace shop items
    with 'structures'"): a bought structure is an item lying on the board, and
    it stays one until the player uses the right tool on it — select the tool,
    select the structure, press S. What comes out is either a finished ITEM
    (an action) or a PACK (a bundle to choose from), and the structure is spent
    when it opens.

    The table is deliberately small and explicit: a structure answers to the
    verbs it is built for and to nothing else, so a pit can be dug but not
    broken, and a mirror can be fixed or broken but not dug. The board says so
    without a hover: each door wears a chip per verb in its top-left corner (see
    ui.draw_structure_verbs, which reads Structure.verbs), in the same letter and
    colour the +dig/+reveal/+fix/+break card for that verb wears.

    ONE STRUCTURE PER PACK. Every item in the game is obtainable through a
    structure (user request: "make all items in the game obtainable through
    structures. For example, add a new 'tool pack' that gives tools. for each
    pack, create a new structure."), so each pack type has a structure of its
    own: QUARRY digs out blocks, SHRINE effects, VAULT scorers, WORKBENCH parts,
    LIBRARY cards, MINT resource points, RIFT anything at all, and SHED the
    actions, tools and passive items. The three first structures and the golem
    keep their own rewards, so there are several ways to the same shelf of goods.
    The ACTION pack and the CABINET were taken out of the game (user request:
    "remove the cabinet structure and action pack"), and the DEPOT block door
    with them (user request: "remove the "depot" structure").

    SHAPES ARE NOT ONE OF THEM (user request: "make shapes not obtainable
    through structures"): a block rolls its own shape when it is created (see
    rolling.roll_shape), so no structure hands a shape component over, no pack
    that a structure can yield deals one (see Pack.PART_SOURCES /
    Pack.RANDOM_SOURCES) and the shop counter does not sell one (see
    Pack.SHELF_KINDS).
    """
    PIT = 0
    # (1 was the CRYSTAL_POOL: a still pool that opened for the Cleansing
    # action — "remove the "crystal pool" structure and the "cleansing" tool"
    # — so the number is never handed to a structure again. The MIRROR is the
    # one door left that hands over an action.)
    MIRROR = 2
    # The golem is the one structure that asks something of the player instead
    # of handing a fixed reward over: bring it two of the same item and it makes
    # them one, with both their magnitudes (user request: "combine 2 of the same
    # items to create 1 new item with double the magnitude"). It answers to any
    # tool because it is a workbench rather than a lock.
    GOLEM = 3
    # --- One per PACK (see Pack): every kind of item has a way out. ----------
    # A quarry cuts fresh BLOCKS out of the rock (see the "shapes are not
    # obtainable through structures" note above): every block rolls its own
    # shape when it is made, so what a door hands over is a block, never a part.
    QUARRY = 4       # Pack.BLOCK    -- a cut face in the rock
    SHRINE = 5       # Pack.EFFECT   -- something glimmers on the altar
    VAULT = 6        # Pack.SCORER   -- a strongbox of scorers
    WORKBENCH = 7    # Pack.PART     -- parts laid out to take
    # (8 was the DEPOT: a second block door beside the QUARRY. It was taken out
    # of the game — user request: "remove the "depot" structure" — so the number
    # is never handed to a structure again, and the Quarry is the one door that
    # digs blocks out of the rock.)
    LIBRARY = 9      # Pack.CARD     -- shelves of cards
    # (10 was the CABINET: the drawers of actions the ACTION pack came out of.
    # Both are gone now — user request: "remove the cabinet structure and action
    # pack" — so the number is never handed to a structure again.)
    MINT = 11        # Pack.RESOURCE -- stamped resource points
    RIFT = 12        # Pack.RANDOM   -- anything at all
    SHED = 13        # Pack.TOOL     -- actions, tools and passive items
    # The shop counter (user request: "add a new structure, the 'shop'. when the
    # right tool is used on it, it shows a pop-up with the original shop from
    # before the game restructure: 10 items plus a reroll button"). It hands no
    # pack over: opening it puts the COUNTER up, and the player spends cash on
    # what it deals (see Game.open_shop).
    SHOP = 14

    # --- The doors that pay in something other than an item ------------------
    # User request (the structure design pass): "all of these ideas are
    # interesting, so add all of them. Make dice tower give 3-4 rerolls and
    # survey stone give 5-10 board units." Each one exists because the game had
    # a reward with no door: a MARBLE (no pack a structure can yield holds one),
    # a REROLL card, cash, board squares — and because no door had ever asked the
    # player for anything, or cared WHICH tool opened it, or needed the marble.
    # A SPRING bubbles up a ball pack: the run's supply of marbles (user request:
    # "make 'spring' give a ball pack").
    SPRING = 15
    # A DICE TOWER pays Reroll cards — the currency the shop and The One Die
    # run on, which only an action (Brainstorm) used to hand over.
    DICE_TOWER = 16
    # A CHEST is simply money: cash had no door at all, so the board could never
    # pay for the SHOP standing next to it.
    CHEST = 17
    # A SURVEY STONE opens squares of the board itself on the spot: revealing
    # it unlocks random locked squares off the frontier (user request: "Make the
    # 'survey stone' structure unlock random board squares off the frontier, on
    # the spot").
    SURVEY_STONE = 18
    # A WISHING WELL is the first door that asks for something: drop the cash in
    # (Structure.COSTS) and dig out a GIGA random pack (Structure.PACK_SIZES).
    WISHING_WELL = 19
    # A SINKHOLE takes one of the player's own items (a "trade" result) and pays
    # a random pack for it: the deck-thinning door the golem's pairing hinted at.
    SINKHOLE = 20
    # An ORACLE pays differently by VERB: revealing it is a Card pack, breaking
    # it is two Scorer packs and one of your own blocks shattered
    # (Structure.PACK_COUNTS / SHATTERS). Only the pit and the mirror ever
    # offered a real choice of verb before.
    ORACLE = 21
    # An ANVIL raises a chosen item a QUALITY tier (a "gild" result), doubling
    # its magnitudes exactly as a golem fold does — the second way up the golden
    # and diamond ladder, and the first one that does not need a matching pair.
    ANVIL = 22
    # A BELLOWS is opened by the MARBLE, not by a tool: three blows in one roll
    # (Structure.MARBLE_OPENS, which a new roll starts over) and a random pack
    # comes out. It is the one piece of level furniture that belongs to the
    # physics loop rather than the build phase, which is why it answers no verb
    # at all.
    BELLOWS = 23
    # COMMENTED OUT with the reliquary (user request: "remove modifier pack and
    # reliquary"): the door and its modifier pack are gone, and the number 24 is
    # never handed to a structure again.
    # RELIQUARY = 24

    NAMES: ClassVar[dict[int, str]] = {
        PIT: "Pit",
        MIRROR: "Mirror",
        GOLEM: "Golem",
        QUARRY: "Quarry",
        SHRINE: "Shrine",
        VAULT: "Vault",
        WORKBENCH: "Workbench",
        LIBRARY: "Library",
        MINT: "Mint",
        RIFT: "Rift",
        SHED: "Shed",
        SHOP: "Shop",
        SPRING: "Spring",
        DICE_TOWER: "Dice Tower",
        CHEST: "Chest",
        SURVEY_STONE: "Survey Stone",
        WISHING_WELL: "Wishing Well",
        SINKHOLE: "Sinkhole",
        ORACLE: "Oracle",
        ANVIL: "Anvil",
        BELLOWS: "Bellows",
        # RELIQUARY: "Reliquary",
    }
    # What each structure holds, keyed by the verb that opens it. The result is
    # (kind, value): "pack" names a components.Pack TYPE, "action" a
    # components.Action value. Reading it the other way round is Structure.result.
    RESULTS: ClassVar[dict[int, dict[int, tuple[str, int]]]] = {
        # A pit is a hole to dig in: dig it and what you get out is parts.
        # Shine a light in first and you see what else fell in there: a TOOL
        # pack, which is where the one-shot tools and the passive items come
        # from (user request: the brick, the match and concrete).
        PIT: {Verb.DIG: ("pack", Pack.PART),
              Verb.REVEAL: ("pack", Pack.TOOL)},
        # (The CRYSTAL_POOL was the door that handed over the Cleansing action;
        # both are gone — user request: "remove the "crystal pool" structure
        # and the "cleansing" tool".)
        # A mirror shows you yourself: fix it and it Recognises, break it and
        # it is Strength. The two verbs give the two very different halves.
        MIRROR: {Verb.FIX: ("action", Action.RECOGNITION),
                 Verb.BREAK: ("action", Action.STRENGTH)},
        # A golem is a workbench: any tool wakes it, and what it makes is the
        # two items the player brought. The "merge" row's value is how many of
        # them an opening takes, so the number a golem asks for is data too.
        GOLEM: {verb: ("merge", 2) for verb in Verb.ORDER},
        # --- One structure per PACK: nothing in the game is out of reach. -----
        # Each opens with a single verb, so a level's board asks for a
        # particular tool; the rift is the exception, and any tool wakes it.
        QUARRY: {Verb.DIG: ("pack", Pack.BLOCK)},
        SHRINE: {Verb.FIX: ("pack", Pack.EFFECT)},
        VAULT: {Verb.BREAK: ("pack", Pack.SCORER)},
        WORKBENCH: {Verb.FIX: ("pack", Pack.PART)},
        LIBRARY: {Verb.REVEAL: ("pack", Pack.CARD)},
        MINT: {Verb.DIG: ("pack", Pack.RESOURCE)},
        RIFT: {verb: ("pack", Pack.RANDOM) for verb in Verb.ORDER},
        SHED: {Verb.REVEAL: ("pack", Pack.TOOL)},
        # A shop is lit up rather than broken into: revealing it opens its
        # counter (see Game.open_shop), which is not a pack at all.
        SHOP: {Verb.REVEAL: ("shop", 0)},
        # --- The doors that pay in something other than an item --------------
        # A spring is dug open and a ball pack comes up (user request: "make
        # 'spring' give a ball pack").
        SPRING: {Verb.DIG: ("ball", 0)},
        # A dice tower is lit up and its dice rattle out as Reroll cards
        # (MAGNITUDES.DICE_TOWER_REROLLS_MIN..MAX of them).
        DICE_TOWER: {Verb.REVEAL: ("rerolls", 0)},
        # A chest is broken open for cash (MAGNITUDES.CHEST_CASH_MIN..MAX).
        CHEST: {Verb.BREAK: ("cash", 0)},
        # A survey stone is revealed and the board itself opens up
        # (MAGNITUDES.SURVEY_STONE_SQUARES_MIN..MAX random locked squares off the
        # frontier, unlocked on the spot) — user request: "Make the 'survey
        # stone' structure unlock random board squares off the frontier, on the
        # spot."
        SURVEY_STONE: {Verb.REVEAL: ("squares", 0)},
        # A wishing well asks for its price first (Structure.COSTS) and pays a
        # pack of a FIXED size (Structure.PACK_SIZES: the biggest).
        WISHING_WELL: {Verb.DIG: ("pack", Pack.RANDOM)},
        # A sinkhole swallows one of the player's own items for a random pack: a
        # "trade" result takes its subject from the selection, like a golem's
        # merge (see Game._structure_subject).
        SINKHOLE: {Verb.DIG: ("trade", Pack.RANDOM)},
        # An oracle answers both verbs with a pack, and differently: revealing it
        # is a Card pack, breaking it is two Scorer packs and one of the player's
        # own blocks shattered (Structure.PACK_COUNTS / SHATTERS).
        ORACLE: {Verb.REVEAL: ("pack", Pack.CARD),
                 Verb.BREAK: ("pack", Pack.SCORER)},
        # An anvil raises a chosen item one QUALITY tier, doubling its
        # magnitudes exactly as a golem fold does (a "gild" result).
        ANVIL: {Verb.FIX: ("gild", 0)},
        # A bellows answers NO verb (see Structure.MARBLE_OPENS): the marble
        # opens it, so a tool is always refused.
        BELLOWS: {},
        # RELIQUARY: {Verb.REVEAL: ("pack", Pack.MODIFIER)},
    }
    COMMENTS: ClassVar[dict[int, str]] = {
        PIT: "Something is down there.",
        MIRROR: "Who is that?",
        GOLEM: "Two of a kind, made one.",
        QUARRY: "Fresh-cut blocks.",
        SHRINE: "Something glimmers.",
        VAULT: "Locked for a reason.",
        WORKBENCH: "Bits and pieces, laid out.",
        LIBRARY: "Every card wants a level.",
        MINT: "Stamped and counted.",
        RIFT: "Anything could come out.",
        SHED: "Someone left their kit behind.",
        SHOP: "Open for business.",
        SPRING: "Something bubbles up.",
        DICE_TOWER: "Roll with it.",
        CHEST: "Locked, but not for long.",
        SURVEY_STONE: "Room to grow.",
        WISHING_WELL: "It only answers to silver.",
        SINKHOLE: "Everything goes somewhere.",
        ORACLE: "Ask nicely, or don't ask at all.",
        ANVIL: "Strike while it is hot.",
        BELLOWS: "Give it some wind.",
        # RELIQUARY: "Something was written down in there.",
    }
    # The SHORT line the collection prints for a structure whose sidebar
    # description is too long for the codex's five-line box (see
    # codex_description). The golem explains a ladder, and the doors that ask the
    # player for something need the cost said in fewer words than the sidebar.
    CODEX: ClassVar[dict[int, str]] = {
        GOLEM: ("Use any tool with 2 of the same item: they become 1 golden "
                "item, then a diamond."),
        WISHING_WELL: (f"Dig it for a Giga Random pack — it asks for "
                       f"${MAGNITUDES.WISHING_WELL_COST} first."),
        SINKHOLE: ("Dig it with 1 of your own items selected: it is destroyed "
                   "and a Random pack comes out. The item must be worth "
                   "selling."),
        ORACLE: ("Reveal it: a Card pack. Break it: 2 Scorer packs and one of "
                 "your blocks shatters."),
        ANVIL: ("Fix it with 1 of your own items selected: it rises a quality "
                "tier, doubling its magnitudes."),
        BELLOWS: (f"Strike it with a marble {MAGNITUDES.BELLOWS_STRIKES} times on "
                  f"one roll: a Random pack comes out."),
    }
    # How rare each structure is (see Rarity). A structure is FREE, so its tier
    # cannot be its price the way an action's or a part's is: it follows what the
    # structure HANDS OVER instead. The plainest doors — the pit, the pool, the
    # workbench of loose parts and the shop's counter — are Common; a mirror and
    # the single-pack doors that hand over a finished thing are dearer; and the
    # rift, which can deal anything any other door can, is the one Epic. A
    # structure's tier IS how often one is dealt (user request: "make the
    # frequency of everything in the collection change based on its rarity"):
    # every random draw over Structure.ORDER weighs by it (see
    # main.rarity_weighted_choice), so pits come up most and the rift least, with
    # no separate odds table to keep in step.
    RARITIES: ClassVar[dict[int, int]] = {
        PIT: Rarity.COMMON,
        QUARRY: Rarity.COMMON, WORKBENCH: Rarity.COMMON, MINT: Rarity.COMMON,
        # The SHOP's counter is put up as often as the plainest doors (user
        # request: "make shops have the rarity common"): a door that sells the
        # goods the other doors hand over is the ordinary way to spend cash, not
        # a rare find.
        SHOP: Rarity.COMMON,
        MIRROR: Rarity.UNUSUAL, SHRINE: Rarity.UNUSUAL, VAULT: Rarity.UNUSUAL,
        LIBRARY: Rarity.COMMON, SHED: Rarity.RARE,
        GOLEM: Rarity.RARE,
        RIFT: Rarity.EPIC,
        # The new doors follow what they HAND OVER: cash and Board Units are
        # ordinary, a marble or a fistful of rerolls is worth a Rare door, and
        # the two that can be pushed up (a well's fixed Giga pack, the anvil's
        # tier ladder) are the dearest of them.
        CHEST: Rarity.COMMON, SURVEY_STONE: Rarity.UNUSUAL,
        DICE_TOWER: Rarity.UNUSUAL,
        SPRING: Rarity.UNUSUAL, ORACLE: Rarity.UNUSUAL,
        BELLOWS: Rarity.UNUSUAL,
        # RELIQUARY: Rarity.RARE,
        SINKHOLE: Rarity.RARE, WISHING_WELL: Rarity.RARE,
        ANVIL: Rarity.EPIC,
    }
    # How many times as often a structure comes up as its tier alone says (user
    # requests: "make the 'library' structure 3x more common", "make the 'shop'
    # structure 2x more common" and "make the "quarry" structure occur 50% more
    # frequently"). Every draw over Structure.ORDER weighs by the tier TIMES
    # this factor (see rolling.rarity_weighted_choice, which takes
    # Structure.frequency as its frequency_of), so the Library is dealt three
    # times as often as another Rare door, the Shop twice as often as another
    # Common one and the Quarry half again as often. A structure with no row is
    # dealt at its tier's plain odds (1x).
    FREQUENCY: ClassVar[dict[int, float]] = {
        LIBRARY: 3.0,
        SHOP: 2.0,
        # The Quarry is dealt half again as often as another Common door (user
        # request: "make the "quarry" structure occur 50% more frequently"): with
        # the Depot gone it is the one door blocks come out of.
        QUARRY: 1.5,
    }
    # Structures are FREE (user request: "make all structures free (no need to
    # buy them for them to be used)"): a shelf slot hands one over as scenery the
    # player's tools open, so there is nothing to pay and nothing to unlock. The
    # table stays the one place a structure's price would live, and it is built
    # from ORDER below (a door added to the roster is never left unpriced).
    COLORS: ClassVar[dict[int, tuple]] = {
        PIT: (60, 52, 44),             # dug earth
        MIRROR: (150, 160, 178),       # silvered glass
        GOLEM: (140, 128, 112),        # river clay
        QUARRY: (118, 124, 132),       # cut stone
        SHRINE: (150, 110, 190),       # a glimmer of violet
        VAULT: (196, 150, 70),         # brass and amber
        WORKBENCH: (108, 168, 118),    # the assembly green of a part pack
        LIBRARY: (182, 84, 120),       # card magenta
        MINT: (176, 168, 74),          # resource ochre
        RIFT: (128, 128, 138),         # anything grey
        SHED: (140, 156, 172),         # steel
        SHOP: (168, 120, 84),          # awning canvas
        SPRING: (58, 132, 168),        # welling water
        DICE_TOWER: (128, 104, 168),   # a tower of dice: violet
        CHEST: (150, 104, 62),         # banded wood
        SURVEY_STONE: (108, 140, 108),  # lichened stone
        WISHING_WELL: (86, 122, 96),   # mossy brick
        SINKHOLE: (74, 66, 60),        # swallowed earth
        ORACLE: (150, 128, 190),       # a seer's violet
        ANVIL: (96, 100, 110),         # cold iron
        BELLOWS: (142, 106, 78),       # leather and wood
        # RELIQUARY: (126, 110, 146),    # a graft's violet, in stone
    }
    GLYPHS: ClassVar[dict[int, str]] = {
        PIT: "\u25bc",
        MIRROR: "\u25a7", GOLEM: "\u25b2",
        QUARRY: "\u25ae", SHRINE: "\u2726", VAULT: "\u25a3",
        WORKBENCH: "\u2b22", LIBRARY: "\u25a5",
        MINT: "\u25c9", RIFT: "\u2737",
        SHED: "\u2692", SHOP: "$",
        SPRING: "\u25cb", DICE_TOWER: "\u2685", CHEST: "\u25ad",
        SURVEY_STONE: "\u25b1", WISHING_WELL: "\u25ce", SINKHOLE: "\u25bd",
        ORACLE: "\u2739", ANVIL: "\u25eb", BELLOWS: "\u25b6",
        # RELIQUARY: "\u25c8",
    }
    ORDER: ClassVar[list[int]] = [
        PIT, MIRROR, GOLEM,
        QUARRY, SHRINE, VAULT, WORKBENCH, LIBRARY, MINT,
        RIFT, SHED, SHOP,
        SPRING, DICE_TOWER, CHEST, SURVEY_STONE, WISHING_WELL, SINKHOLE,
        ORACLE, ANVIL, BELLOWS,
    ]
    # Structures are FREE: a shelf slot hands one over as scenery the player's
    # tools open, so there is nothing to pay and nothing to unlock. The table
    # stays the one place a structure's price would live, and it is built from
    # the roster so a new door is never left unpriced. A door that asks for
    # something asks for it on its OPENING (see COSTS), not for the tile.
    PRICES: ClassVar[dict[int, int]] = {structure: 0 for structure in ORDER}
    # What one opening ASKS FOR before it pays, in cash (see Game._apply_tool:
    # a door's price is charged with the tool's energy, and a player who cannot
    # pay is refused before anything is spent). Structures themselves stay free
    # (PRICES): a door that wants silver wants it for its own opening.
    COSTS: ClassVar[dict[int, int]] = {
        WISHING_WELL: MAGNITUDES.WISHING_WELL_COST,
    }
    # The pack SIZE a door always deals, keyed by the (structure, verb) opening
    # that does. Everything else rolls its size like a shelf pack (see
    # Game._structure_rewards); a well's promise is worth a known size.
    PACK_SIZES: ClassVar[dict[tuple[int, int], int]] = {
        (WISHING_WELL, Verb.DIG): Pack.GIGA,
    }
    # How many packs a door deals for one opening, keyed the same way (default
    # 1). The oracle's broken half pays twice.
    PACK_COUNTS: ClassVar[dict[tuple[int, int], int]] = {
        (ORACLE, Verb.BREAK): 2,
    }
    # How many of the player's own blocks an opening brings down, keyed by the
    # (structure, verb) that is that expensive. One that would break the player
    # costs nothing to break FOR them: the blocks are chosen at random from what
    # actually stands on the board.
    SHATTERS: ClassVar[dict[tuple[int, int], int]] = {
        (ORACLE, Verb.BREAK): 1,
    }
    # The doors the MARBLE opens instead of a tool: how many strikes they take
    # ON ONE ROLL (a new roll starts the count over — see Game.
    # _refill_marble_strikes) and what comes out when the last one lands. A
    # marble-opened door answers no VERB, so a tool is always refused — this is
    # the one piece of furniture the physics loop owns (see Game.
    # _update_marble_structures).
    MARBLE_OPENS: ClassVar[dict[int, tuple[int, str, int]]] = {
        BELLOWS: (MAGNITUDES.BELLOWS_STRIKES, "pack", Pack.RANDOM),
    }

    @classmethod
    def name(cls, structure):
        return cls.NAMES.get(structure, "Unknown structure")

    @classmethod
    def comment(cls, structure):
        return cls.COMMENTS.get(structure, "")

    @classmethod
    def result(cls, structure, verb):
        """What opening ``structure`` with ``verb`` gives, or None.

        None means the structure does not answer to that verb at all: a pit
        cannot be broken, so breaking one does nothing and spends nothing.
        """
        return cls.RESULTS.get(structure, {}).get(verb)

    @classmethod
    def verbs(cls, structure):
        """The verbs this structure answers to, in Verb.ORDER.

        A door the MARBLE opens (see MARBLE_OPENS) answers none at all: it is
        not the build phase's to open, so no tool — and no verb-carrying card —
        can touch it.
        """
        openers = cls.RESULTS.get(structure, {})
        return [verb for verb in Verb.ORDER if verb in openers]

    @classmethod
    def cost(cls, structure):
        """The cash one opening asks for (0 for every door that is free)."""
        return cls.COSTS.get(structure, 0)

    # --- what a door is WORTH ----------------------------------------------
    # User request: "treat structures as if the player owns them, with no
    # exceptions. The player should be able to discard structures, destroy
    # structures, and sell structures." A structure is FREE (PRICES), so it has
    # no purchase price to sell half of: what it is worth is what its OPENING
    # hands over, priced the way the shop prices that thing. The best opening a
    # door answers with is its worth (a mirror is worth its Strength half, not
    # its cheaper Recognition one), and the doors that only rearrange what the
    # player already has — a golem's merge, an anvil's gild, the shop counter —
    # are worth what they hand over: nothing, or the tier the anvil grants.
    @classmethod
    def worth(cls, structure):
        """What one opening of a door is worth in cash (see SELL_WORTH)."""
        best = 0
        for verb in cls.verbs(structure):
            kind, value = cls.result(structure, verb)
            best = max(best, cls.result_worth(kind, value, structure, verb))
        opened = cls.marble_result(structure)
        if opened is not None:
            kind, value = opened
            best = max(best, cls.result_worth(kind, value, structure, None))
        return int(best)

    @classmethod
    def result_worth(cls, kind, value, structure=None, verb=None):
        """What one kind of REWARD is worth, in cash.

        Every number here is one the game already uses to price that thing: a
        pack is `pack_price` at the size the door deals (or the plainest size
        when it rolls one, which is what an opening is worth on average), an
        action is its catalogue price, a fistful of Rerolls is that many Reroll
        cards, a chest's cash is its own draw, and a survey stone's squares are
        Board Units. ``kind`` values with nothing to price come back 0: a merge
        only combines what the player already has, and the shop's counter hands
        over nothing at all.
        """
        if kind == "pack":
            size = (cls.pack_size(structure, verb)
                    if structure is not None and verb is not None
                    else None)
            if size is None:
                size = Pack.SIZE_ORDER[0]
            count = (cls.pack_count(structure, verb)
                     if structure is not None and verb is not None else 1)
            return pack_price(value, size) * max(1, count)
        if kind == "action":
            return Action.PRICES.get(value, 24)
        if kind in ("ball", "marble"):
            return MAGNITUDES.MARBLE_PACK_WORTH
        if kind == "rerolls":
            count = (MAGNITUDES.DICE_TOWER_REROLLS_MIN
                     + MAGNITUDES.DICE_TOWER_REROLLS_MAX) / 2
            return int(count * Action.PRICES.get(Action.REROLL, 26))
        if kind == "cash":
            return (MAGNITUDES.CHEST_CASH_MIN + MAGNITUDES.CHEST_CASH_MAX) // 2
        if kind == "squares":
            count = (MAGNITUDES.SURVEY_STONE_SQUARES_MIN
                     + MAGNITUDES.SURVEY_STONE_SQUARES_MAX) / 2
            return int(count * MAGNITUDES.BOARD_UNIT_WORTH)
        if kind == "trade":
            return pack_price(value, Pack.SIZE_ORDER[0])
        if kind == "gild":
            return Modifier.PRICES.get(Modifier.GOLDEN, 44)
        return 0

    @classmethod
    def pack_size(cls, structure, verb):
        """The fixed size of the pack a door deals, or None to roll one."""
        return cls.PACK_SIZES.get((structure, verb))

    @classmethod
    def pack_count(cls, structure, verb):
        """How many packs one opening deals (1 unless the door says otherwise)."""
        return cls.PACK_COUNTS.get((structure, verb), 1)

    @classmethod
    def shatters(cls, structure, verb):
        """How many of the player's own blocks this opening brings down (0 usually)."""
        return cls.SHATTERS.get((structure, verb), 0)

    @classmethod
    def marble_strikes(cls, structure):
        """How many marble strikes on ONE ROLL open this door (0 when none can).

        The count is the roll's, not the level's: a new roll starts it over (see
        Game._refill_marble_strikes), so the blows have to land inside one roll.
        """
        entered = cls.MARBLE_OPENS.get(structure)
        return entered[0] if entered else 0

    @classmethod
    def marble_result(cls, structure):
        """The (kind, value) a marble-opened door pays, or None."""
        entered = cls.MARBLE_OPENS.get(structure)
        return (entered[1], entered[2]) if entered else None

    @classmethod
    def takes_an_item(cls, structure):
        """True when opening this door takes one of the player's own items.

        The golem's MERGE asks for two of them and the sinkhole's TRADE and the
        anvil's GILD for one, so the selection a player brings is part of the
        opening rather than scenery (see Game._structure_subject).
        """
        if cls.merges(structure):
            return True
        for verb in cls.verbs(structure):
            kind, _value = cls.result(structure, verb)
            if kind in ("trade", "gild"):
                return True
        return False

    @classmethod
    def reward_name(cls, kind, value):
        """What a reward KIND and value are called in a line or a message."""
        if kind == "pack":
            return Pack.name(value)
        if kind == "action":
            return Action.name(value)
        if kind == "ball":
            return "a ball pack"
        if kind == "marble":
            return "a marble pack"
        if kind == "rerolls":
            return "Reroll cards"
        if kind == "cash":
            return "cash"
        if kind == "squares":
            return "board squares"
        if kind == "trade":
            return (f"a {Pack.name(value)} for destroying one of your items "
                    "(worth selling)")
        if kind == "gild":
            return "a quality tier"
        if kind == "shop":
            return "its counter (buy and reroll)"
        if kind == "merge":
            return "one combined item"
        return "nothing"

    @classmethod
    def merges(cls, structure):
        """True when opening this structure COMBINES items instead of paying one out."""
        for verb in cls.verbs(structure):
            kind, _value = cls.result(structure, verb)
            if kind == "merge":
                return True
        return False

    @classmethod
    def merge_count(cls, structure):
        """How many of the player's items an opening takes (0 when it takes none)."""
        for verb in cls.verbs(structure):
            kind, value = cls.result(structure, verb)
            if kind == "merge":
                return value
        return 0

    @classmethod
    def description(cls, structure):
        """One line: what opens it, and what comes out."""
        strikes = cls.marble_strikes(structure)
        if strikes:
            kind, value = cls.marble_result(structure)
            made = cls.reward_name(kind, value)
            return (f"Strike it with a marble {strikes} times on one roll: "
                    f"{made} comes out.")
        if cls.merges(structure):
            count = cls.merge_count(structure)
            golden = Quality.name(Quality.GOLDEN).lower()
            diamond = Quality.name(Quality.DIAMOND).lower()
            return (f"Use any tool on it with {count} of the same item selected: "
                    f"they become 1 {golden} item, with both their magnitudes. "
                    f"Two {golden} items make a {diamond} one.")
        parts = []
        for verb in cls.verbs(structure):
            kind, value = cls.result(structure, verb)
            made = cls.reward_name(kind, value)
            count = cls.pack_count(structure, verb)
            if count > 1:
                made = f"{count}x {made}"
            shattered = cls.shatters(structure, verb)
            if shattered:
                made += (f" and {shattered} of your blocks shatter"
                         if shattered > 1 else " and one of your blocks shatters")
            parts.append(f"{Verb.name(verb)} \u2192 {made}")
        if not parts:
            return "Nothing opens it."
        cost = cls.cost(structure)
        price = f" (and ${cost} in cash)" if cost else ""
        # A structure that answers to every verb with the SAME thing (the rift,
        # which is a way to a Random Pack however it is opened) says so once
        # instead of listing the same reward four times.
        made_values = {cls.result(structure, verb) for verb in cls.verbs(structure)}
        if len(cls.verbs(structure)) > 1 and len(made_values) == 1:
            kind, value = made_values.pop()
            return (f"Use any tool on it: {cls.reward_name(kind, value)}"
                    f"{price}.")
        return f"Use a tool on it{price}: {', '.join(parts)}."

    @classmethod
    def codex_description(cls, structure):
        """What the collection prints for a structure: a line that FITS.

        The codex box holds five short lines (see ui.COLLECTION_DESC_LINES), and
        a structure's full description is written for the sidebar's wider column
        -- the golem's, in particular, explains the whole tier ladder. This is
        the same rule stated for that box, so no entry is ever cut off.
        """
        return cls.CODEX.get(structure) or cls.description(structure)

    @classmethod
    def rarity(cls, structure):
        """How rare this structure is (see RARITIES); Common if it has no row.

        A structure is free, so its tier is the one thing about it the price
        cannot answer (see Rarity). It is also the structure's frequency: every
        random draw weighs by this tier.
        """
        return cls.RARITIES.get(structure, Rarity.COMMON)

    @classmethod
    def frequency(cls, structure):
        """How many times as often this structure comes up as its tier says.

        See FREQUENCY: the Library is dealt 3x as often as another Rare door, the
        Shop 2x as often as another Common one and the Quarry 1.5x; every other
        structure is dealt at its tier's plain odds (1.0). Every draw over
        Structure.ORDER passes this as ``frequency_of`` (see
        rolling.rarity_weighted_choice).
        """
        return cls.FREQUENCY.get(structure, 1.0)


class Tool:
    """A verb, carried by an item: what a structure is opened WITH (see Structure).

    The four the player starts with (user request: "make the player start with
    these 4 items") each carry one verb. Using one is exactly like using an
    action: select the tool, select the structure, press S (see Game._apply_tool),
    and an OPENING spends the tool's own ENERGY, which is 1 for the four and
    whatever the table says for the rest.

    A tool is an ITEM, though, and USING one DISCARDS it — whatever energy it
    charged (user request: "when tools are used, they should be DISCARDED, not
    destroyed. discarded means they go back into the deck and can be used again
    from there"). So a tool buys one opening and then returns to the deck, where
    the next hand can deal it again; the only thing that keeps one IN HAND is the
    Reusable modifier — what the Lacquer action pours, and what a tool's own tile
    then says. Their whole text is the vocabulary in Keyword, so an item's
    keywords ARE its rules:

        Brick     -- break, dig, consume (0 energy)
        Shovel    -- dig (1 energy)
        Match     -- reveal, draw 1 (1 energy)
        Dirt      -- unplayable (it cannot be used at all)

    The word "consume" is on the FREE tools only (user request: "the ONLY cards
    that should have this keyword are cards that were originally actions, and
    tools that cost 0 energy") — see states_fate; the fate itself is the Reusable
    rule, which every used tool obeys.

    A tool carrying the Reusable modifier reads "reusable" instead of "consume".
    A tool that carries several verbs uses the first one its structure answers
    to, so a brick digs a pit and breaks a mirror.
    """
    SHOVEL = 0
    FLASHLIGHT = 1
    SCREWDRIVER = 2
    HAMMER = 3
    BRICK = 4
    MATCH = 5
    GLOWSTICK = 6
    PRY_BAR = 7
    CHISEL = 8
    GILDING_CLOTH = 9
    WRECKING_BAR = 10
    MULTI_TOOL = 11
    DIRT = 12
    DRILL = 13
    PICKAXE = 14
    SPARK = 15
    VODKA = 16
    # User request: "add a tool, 'sheer luck' (epic). break or fix for 0 energy".
    SHEER_LUCK = 17
    # The six former modifier items that are tools now (user request: "convert
    # golden, diamond, negative, version 2, reusable, token into tools and
    # comment out all other modifier items"). Each pours its modifier onto one
    # of the player's own items, exactly as the old graft did.
    GOLDEN = 18
    DIAMOND = 19
    NEGATIVE = 20
    VERSION_2 = 21
    V2 = VERSION_2
    REUSABLE = 22
    TOKEN = 23

    NAMES: ClassVar[dict[int, str]] = {
        SHOVEL: "Shovel", FLASHLIGHT: "Flashlight",
        SCREWDRIVER: "Screwdriver", HAMMER: "Hammer",
        BRICK: "Brick", MATCH: "Match",
        GLOWSTICK: "Glowstick", PRY_BAR: "Pry Bar", CHISEL: "Chisel",
        GILDING_CLOTH: "Gilding Cloth", WRECKING_BAR: "Wrecking Bar",
        MULTI_TOOL: "Multi-Tool",
        DIRT: "Dirt", DRILL: "Excavator", PICKAXE: "Pickaxe", SPARK: "Spark",
        VODKA: "Vodka", SHEER_LUCK: "Sheer Luck",
        GOLDEN: "Golden", DIAMOND: "Diamond", NEGATIVE: "Negative",
        VERSION_2: "Version 2", REUSABLE: "Reusable", TOKEN: "Token",
    }
    # The verbs each tool applies, in the order it tries them. The four starters
    # carry one each; a brick carries two and uses whichever its structure
    # answers to (so it digs a pit and breaks a mirror).
    VERBS: ClassVar[dict[int, tuple]] = {
        SHOVEL: (Verb.DIG,), FLASHLIGHT: (Verb.REVEAL,),
        SCREWDRIVER: (Verb.FIX,), HAMMER: (Verb.BREAK,),
        BRICK: (Verb.BREAK, Verb.DIG), MATCH: (Verb.REVEAL,),
        # A glowstick is the free way into the REVEAL half (the free one-shot
        # for the other two verbs), a pry bar is the permanent tool with two
        # verbs, and a multi-tool answers every door there is -- once a run.
        GLOWSTICK: (Verb.REVEAL,), PRY_BAR: (Verb.DIG, Verb.BREAK),
        CHISEL: (Verb.FIX,), GILDING_CLOTH: (Verb.FIX, Verb.REVEAL),
        WRECKING_BAR: (Verb.BREAK,),
        MULTI_TOOL: (Verb.DIG, Verb.REVEAL, Verb.FIX, Verb.BREAK),
        # A drill answers every door and pays in deck space (see MAKES); dirt
        # has no verb at all, which is what "does nothing" means here.
        DRILL: (Verb.BREAK, Verb.FIX, Verb.DIG, Verb.REVEAL),
        DIRT: (),
        PICKAXE: (Verb.DIG,),
        SPARK: (Verb.REVEAL,),
        VODKA: (),
        # Sheer luck answers the two verbs the free tools leave out, and charges
        # nothing for either (user request: "break or fix for 0 energy").
        SHEER_LUCK: (Verb.BREAK, Verb.FIX),
        # The six modifier tools pour a modifier rather than opening a door.
        GOLDEN: (), DIAMOND: (), NEGATIVE: (),
        VERSION_2: (), REUSABLE: (), TOKEN: (),
    }
    # What one use spends of the run's energy (see MAX_ENERGY). The four starters
    # cost 1; a brick is free, which is what makes a 0-energy opening possible.
    ENERGY: ClassVar[dict[int, int]] = {
        SHOVEL: 1, FLASHLIGHT: 1, SCREWDRIVER: 1, HAMMER: 1,
        BRICK: 0, MATCH: 1,
        # Breadth is what some of the bigger numbers buy: a tool with two verbs
        # costs 2 of a run's 3. The multi-tool answers every door there is for
        # one (user request: "make multitool cost 1 energy") -- what it charges
        # for is the breadth it picks its ONE opening from.
        GLOWSTICK: 0, PRY_BAR: 2, CHISEL: 1, GILDING_CLOTH: 2,
        WRECKING_BAR: 1, MULTI_TOOL: 1,
        DIRT: 0, DRILL: 0, PICKAXE: 1, SPARK: 0, VODKA: 1,
        # A free opening of a break or a fix door: what it costs is the luck of
        # finding an Epic one, which is its price and not its energy.
        SHEER_LUCK: 0,
        # The six modifier tools each cost 1 energy per pour, like Vodka.
        GOLDEN: 1, DIAMOND: 1, NEGATIVE: 1, VERSION_2: 1, REUSABLE: 1,
        TOKEN: 1,
    }
    # Every tool is DESTROYED by using it: the rule behind the "consume" word
    # (and the word itself is printed only by the free ones — see states_fate).
    #
    # User request: "items that are not reusable should be discarded after use.
    # this is what the 'reusable' keyword does: items with this keyword are not
    # discarded after use." So a tool buys ONE opening whatever energy it
    # charges — paying buys the opening, not the tool — and the one thing that
    # keeps a tool is the Reusable modifier (see Keyword.survives, and the Lacquer
    # action that pours it). The tool this never reaches is a lump of DIRT: it
    # reads "unplayable" because it cannot be used at all.
    # ...and how many items one use draws for the player (0 for a tool that
    # draws nothing): the match's "draw 1". A tool that is spent draws on its way
    # out (the square it gave up takes the item); one made reusable still draws,
    # because the word is about USING it, not about being destroyed (see
    # Game._use_up_tool).
    DRAWS: ClassVar[dict[int, int]] = {MATCH: 1}
    # The AMOUNT each tool carries (its magnitude, see items.ToolItem.amount and
    # Game._item_magnitudes). A tool that only opens the door holds no number of
    # its own (0); these two shape the REWARD, and their amount is how many
    # steps of that shaping one use makes -- which is also what a golem folds
    # when it combines two of them (see AMOUNT_EFFECT).
    AMOUNTS: ClassVar[dict[int, float]] = {CHISEL: 1, GILDING_CLOTH: 1}
    # What a tool's amount DOES to the opening it makes: the chisel pushes the
    # reward's pack one SIZE up the ladder, the gilding cloth one QUALITY tier
    # up. A tool with no entry only opens the door.
    AMOUNT_EFFECT: ClassVar[dict[int, str]] = {
        CHISEL: "pack_size", GILDING_CLOTH: "quality",
    }
    # The words the sidebar prints for what an amount means (see the Magnitude
    # row in Game._describe_item): "1 pack size bigger a use". A door that holds
    # a single item instead of a pack gets a COPY per step (see
    # Game._structure_rewards), so the chisel's label says both.
    AMOUNT_LABELS: ClassVar[dict[int, str]] = {
        CHISEL: "pack size bigger (or a copy more) a use",
        GILDING_CLOTH: "quality tier higher a use",
    }
    # The tools that take every structure standing NEXT TO the one they are used
    # on with them: one swing, every neighbour that answers the verb.
    SWEEPS: ClassVar[tuple] = (WRECKING_BAR,)
    # What a tool LEAVES BEHIND for the player when it is used: the item it
    # hands over ((kind, value), how many). A pickaxe digs and strikes a Spark,
    # and a drill answers every door for no energy and pays in deck space.
    #
    # A by-product lands on the BOARD so it can be used at once (user request:
    # "when a card creates another item, that item should be on the board unless
    # stated otherwise. For example, when I use the 'pickaxe' card on a
    # structure, it should create a spark on the board that I can use
    # immediately."). The one exception is the item that can never be used at
    # all: a lump of Dirt does not waste a board square, it is deck space, which
    # is exactly what the drill's own line says it is (see Game._make_tool_leftovers).
    MAKES: ClassVar[dict[int, tuple]] = {
        DRILL: (("tool", DIRT), 1),
        PICKAXE: (("tool", SPARK), 1),
    }
    # The modifiers an item of this kind is BORN with (see components.Modifier).
    # A spark is TEMPORARY however it arrives -- struck by a pickaxe or dealt by
    # a Tool Pack -- so the keyword on its tile is always true.
    BORN_WITH: ClassVar[dict[int, tuple]] = {
        SPARK: ((Modifier.TEMPORARY, 1),),
    }
    # Tools that pour a modifier rather than open a structure (see Ability.MODIFY
    # / Game._apply_modifier_tool). The six former modifier items join Vodka; the
    # other modifier items are commented out (user request).
    MODIFIES: ClassVar[dict[int, tuple]] = {
        VODKA: (Modifier.FORGOTTEN, MAGNITUDES.VODKA_FORGOTTEN),
        GOLDEN: (Modifier.GOLDEN, 1),
        DIAMOND: (Modifier.DIAMOND, 1),
        NEGATIVE: (Modifier.NEGATIVE, 1),
        VERSION_2: (Modifier.V2, 1),
        REUSABLE: (Modifier.REUSABLE, 1),
        TOKEN: (Modifier.TOKEN, 1),
        # RETRIGGERABLE: (Modifier.RETRIGGERABLE, 1),
        # EXHAUST: (Modifier.EXHAUST, 1),
        # DISCOUNT: (Modifier.DISCOUNT, 1),
    }
    # What a MODIFY tool's target is: "card" for Vodka and "item" for the six
    # converted modifier tools, which can be poured onto any item the player owns.
    MODIFY_TARGETS: ClassVar[dict[int, str]] = {
        VODKA: "card",
        GOLDEN: "item", DIAMOND: "item", NEGATIVE: "item",
        VERSION_2: "item", REUSABLE: "item", TOKEN: "item",
    }
    # The tools that are by-products rather than finds: they come out of another
    # tool's MAKES, so a Tool Pack never deals them (dirt is junk).
    BY_PRODUCTS: ClassVar[tuple] = (DIRT,)
    DESCRIPTIONS: ClassVar[dict[int, str]] = {
        SHOVEL: "Digs: use it on a structure to open it up.",
        FLASHLIGHT: "Reveals: use it on a structure to show what it holds.",
        SCREWDRIVER: "Fixes: use it on a structure to put it in order.",
        HAMMER: "Breaks: use it on a structure to smash it open.",
        BRICK: "Breaks or digs a structure for no energy, then it is destroyed.",
        MATCH: "Reveals a structure and draws an item. It costs 1 energy, then it is discarded back into the deck.",
        GLOWSTICK: "Reveals a structure for no energy, then it is destroyed.",
        PRY_BAR: "Digs or breaks a structure. It costs 2 energy, then it is discarded back into the deck.",
        CHISEL: "Fixes a structure and grows its reward: a bigger pack, or an extra copy.",
        GILDING_CLOTH: "Fixes or reveals a structure; the reward arrives a quality tier higher.",
        WRECKING_BAR: "Breaks a structure and every structure next to it.",
        MULTI_TOOL: "Answers every verb, so it opens any structure -- for 1 energy.",
        DIRT: "Does nothing at all: a lump of dirt taking up room in your deck.",
        DRILL: "Opens any structure for no energy, but packs a lump of Dirt into your deck.",
        PICKAXE: "Digs a structure open and strikes a Spark onto your board.",
        SPARK: "Reveals a structure for no energy, then it is destroyed. It is Temporary: destroyed after this level.",
        VODKA: "Pours 3 stacks of forgotten into a card. It costs 1 energy. "
               "Each forgotten stack pays a random item a level.",
        SHEER_LUCK: "Breaks or fixes a structure for no energy, then it is discarded back into the deck.",
        GOLDEN: "Pours golden onto one of your own items: its magnitudes double "
                "and it becomes golden.",
        DIAMOND: "Pours diamond onto one of your own golden items: its "
                 "magnitudes double again.",
        NEGATIVE: "Makes one of your own items negative, turning its magnitudes "
                  "against you.",
        VERSION_2: "Upgrades one of your own upgradeable tool cards to its v2 "
                   "version.",
        REUSABLE: "Makes one of your own tools reusable: using it no longer "
                  "discards it.",
        TOKEN: "Turns one of your own blocks into a token that fires every roll "
               "for 1 level.",
    }
    COMMENTS: ClassVar[dict[int, str]] = {
        SHOVEL: "Down we go.",
        FLASHLIGHT: "A little light.",
        SCREWDRIVER: "Tighten it up.",
        HAMMER: "Everything looks like a nail.",
        BRICK: "Good for one thing.",
        MATCH: "Strike, and strike again.",
        GLOWSTICK: "Snap and shine.",
        PRY_BAR: "Leverage.",
        CHISEL: "A little off the top.",
        GILDING_CLOTH: "Make it shine.",
        WRECKING_BAR: "Take the wall with it.",
        MULTI_TOOL: "Everything, once.",
        DIRT: "Just dirt.",
        DRILL: "Loud, and it leaves a mess.",
        PICKAXE: "Strike while the vein is open.",
        SPARK: "One bright moment.",
        VODKA: "You will not remember this.",
        SHEER_LUCK: "What are the odds?",
        GOLDEN: "A coat of gold.",
        DIAMOND: "Harder than gold.",
        NEGATIVE: "Everything turns against you.",
        VERSION_2: "Try it again, better.",
        REUSABLE: "Back in hand again.",
        TOKEN: "Kept, and still scoring.",
    }
    COLORS: ClassVar[dict[int, tuple]] = {
        SHOVEL: (120, 95, 60),
        FLASHLIGHT: (195, 180, 70),
        SCREWDRIVER: (80, 120, 150),
        HAMMER: (120, 80, 80),
        BRICK: (150, 85, 65),
        MATCH: (200, 120, 60),
        GLOWSTICK: (150, 205, 120),
        PRY_BAR: (140, 140, 160),
        CHISEL: (110, 150, 150),
        GILDING_CLOTH: (200, 170, 90),
        WRECKING_BAR: (170, 90, 110),
        MULTI_TOOL: (95, 115, 150),
        DIRT: (110, 90, 70),
        DRILL: (170, 140, 60),
        PICKAXE: (120, 130, 145),
        SPARK: (230, 210, 90),
        VODKA: (150, 190, 210),
        SHEER_LUCK: (200, 130, 200),   # a lucky charm's violet
        # The six former modifier items keep their old tile faces.
        GOLDEN: (142, 116, 46),
        DIAMOND: (62, 116, 126),
        NEGATIVE: (104, 54, 72),
        VERSION_2: (112, 94, 48),
        REUSABLE: (66, 108, 118),
        TOKEN: (100, 86, 134),
    }
    GLYPHS: ClassVar[dict[int, str]] = {
        SHOVEL: "d", FLASHLIGHT: "r", SCREWDRIVER: "f", HAMMER: "b",
        BRICK: "k", MATCH: "m",
        GLOWSTICK: "g", PRY_BAR: "p", CHISEL: "c", GILDING_CLOTH: "l",
        WRECKING_BAR: "w", MULTI_TOOL: "t",
        DIRT: ".", DRILL: "E", PICKAXE: "i", SPARK: "*", VODKA: "v",
        SHEER_LUCK: "?",
        GOLDEN: "\u2605", DIAMOND: "\u25c6", NEGATIVE: "\u2212",
        VERSION_2: "2", REUSABLE: "\u221e", TOKEN: "\u25cb",
    }
    # What a tool is worth if it is sold, and what a TOOL pack prices its options
    # at (see components.pack_base_price). A spent tool is cheap because it is
    # good for one opening; one that survives costs what its permanence is worth.
    PRICES: ClassVar[dict[int, int]] = {
        SHOVEL: 0, FLASHLIGHT: 0, SCREWDRIVER: 0, HAMMER: 0, BRICK: 12,
        MATCH: 14,
        # What a Tool Pack prices these at: breadth and permanence cost.
        GLOWSTICK: 10, PRY_BAR: 40, CHISEL: 24, GILDING_CLOTH: 34,
        WRECKING_BAR: 22, MULTI_TOOL: 60,
        # Dirt is junk and worth nothing; a spark is a free opening, so it is
        # cheap; the two permanent tools cost what their breadth is worth.
        DIRT: 0, DRILL: 36, PICKAXE: 28, SPARK: 8, VODKA: 26,
        # EPIC (see Rarity.BANDS: $45-$47): two verbs for no energy is a find.
        SHEER_LUCK: 46,
        # The six former modifier items keep their graft prices.
        GOLDEN: 44, DIAMOND: 50, NEGATIVE: 24,
        VERSION_2: 44, REUSABLE: 30, TOKEN: 40,
    }
    # The tools the player STARTS with. The rest are not starting kit: they come
    # out of TOOL packs.
    STARTERS: ClassVar[tuple] = (SHOVEL, FLASHLIGHT, SCREWDRIVER, HAMMER)
    # The catalogue, in reading order: the four starters (one verb each), then
    # the tools that are spent by using them, then the two the golem can fold
    # (the amount tools).
    ORDER: ClassVar[list[int]] = [
        SHOVEL, FLASHLIGHT, SCREWDRIVER, HAMMER,
        BRICK, MATCH, GLOWSTICK, WRECKING_BAR,
        CHISEL, GILDING_CLOTH, PRY_BAR, MULTI_TOOL,
        DRILL, PICKAXE, SPARK, VODKA, SHEER_LUCK,
        GOLDEN, DIAMOND, NEGATIVE, VERSION_2, REUSABLE, TOKEN, DIRT,
    ]
    # What a TOOL pack deals (see components.tool_pack_options): everything but
    # the four starters, so every tool in the game is obtainable from one.
    PACK_ORDER: ClassVar[tuple] = (BRICK, MATCH, GLOWSTICK, WRECKING_BAR,
                                   CHISEL, GILDING_CLOTH, PRY_BAR,
                                   MULTI_TOOL, DRILL, PICKAXE, SPARK, VODKA,
                                   SHEER_LUCK, GOLDEN, DIAMOND, NEGATIVE,
                                   VERSION_2, REUSABLE, TOKEN)

    @classmethod
    def name(cls, tool):
        return cls.NAMES.get(tool, "Unknown tool")

    @classmethod
    def verbs(cls, tool):
        """Every Verb this tool applies, in the order it tries them."""
        return tuple(cls.VERBS.get(tool, (Verb.DIG,)))

    @classmethod
    def verb(cls, tool):
        """The first Verb this tool applies, or None for one that has none.

        A dirt has no verb at all (it "does nothing"), and a vodka does not OPEN
        anything either -- it pours modifiers onto a card (see MODIFIES) -- so
        neither has a first verb to name.
        """
        verbs = cls.verbs(tool)
        return verbs[0] if verbs else None

    @classmethod
    def energy(cls, tool):
        """What one use of the tool spends of the run's energy."""
        return cls.ENERGY.get(tool, 1)

    @classmethod
    def consumes(cls, tool):
        """True when using the tool spends it — and it always does.

        User request: "when tools are used, they should be DISCARDED, not
        destroyed. discarded means they go back into the deck and can be used
        again from there." So EVERY tool leaves the board when it is used,
        whatever energy it charged, and returns to the deck (see
        Game._use_up_tool / _to_deck); the Reusable modifier is the only thing
        that keeps one in hand (see Keyword.survives), which is what the Lacquer
        action is for. This is the MECHANIC; whether a tile PRINTS the word is
        states_fate's question.
        """
        return True

    @classmethod
    def draws(cls, tool):
        """How many items one use draws for the player afterwards (0 for none)."""
        return cls.DRAWS.get(tool, 0)

    # The tools whose tile says nothing about their fate even though they are
    # free. The EXCAVATOR is one: its own line already says what a use costs
    # it — it packs a lump of Dirt into the deck — so it does not also claim
    # "consume" (user request: "exclude excavator"). SHEER LUCK is the other
    # (user request: "remove the 'consume' keyword from the sheer luck card"):
    # its own line already says where a use leaves it ("then it goes back in the
    # deck"), and a tool is only ever DISCARDED, never consumed, so the word
    # said nothing the player could act on.
    QUIET_FATE: ClassVar[tuple] = (DRILL, SHEER_LUCK)

    @classmethod
    def states_fate(cls, tool, energy=None):
        """True when the tool's tile prints "consume" (see keywords).

        User request: "the ONLY cards that should have this keyword are cards
        that were originally actions, and tools that cost 0 energy." So the word
        marks a tool that costs the run NOTHING to use — a free opening spends
        the tool and nothing else — and a tool that charges energy says nothing
        about its fate. The MECHANIC is untouched and asked separately: every tool
        is spent by its opening (see consumes), whatever it charged, and only the
        Reusable modifier keeps one (see Keyword.survives). The excavator is the
        one free tool that stays quiet about it (see QUIET_FATE), and a tool with
        nothing to open — a lump of Dirt — writes "unplayable" instead, because
        nothing a use does could consume it.

        The keyword follows the tool's CATALOGUE price, not a DeepSeek discount:
        a priced tool DeepSeek made cost 0 energy does not gain "consume" (user
        request: "when deepseek makes an item cost 0 energy, don't give the
        'consume' keyword to it"). ``energy`` is the catalogue price when given;
        Keyword.of passes no discount.
        """
        if not cls.verbs(tool) and cls.modifies(tool) is None:
            return False
        cost = cls.energy(tool) if energy is None else energy
        return cost == 0 and tool not in cls.QUIET_FATE

    @classmethod
    def keywords(cls, tool, verbs=None, energy=None):
        """The tool's text, as keywords (see Keyword).

        A free tool reads "consume" (see states_fate) — a use spends it and
        nothing else — and a tool carrying the Reusable modifier reads "reusable"
        instead, which is the one word that changes the fate (see Keyword.of /
        Keyword.survives). A tool that charges energy writes neither: it buys its
        use with the energy, so the tile says what it DOES and not what its use
        costs it. A tool that also draws adds "draw N" (the match). A tool with no
        verbs and nothing to modify -- a lump of DIRT -- reads "unplayable",
        because that is exactly what it does: nothing.

        ``verbs`` overrides the verbs the catalogue gives the tool, which is how
        an ITEM that had one taken off it reads (see items.ToolItem.verbs and
        Game._action_multicard): it says only what it can still do, and a brick
        with nothing left reads "unplayable" like the dirt it has become.
        ``energy`` overrides the catalogue price when a caller explicitly asks.
        """
        verbs = cls.verbs(tool) if verbs is None else tuple(verbs)
        words = [Keyword.for_verb(verb) for verb in verbs]
        if not words and cls.modifies(tool) is None:
            return (Keyword.UNPLAYABLE,)
        if cls.states_fate(tool, energy):
            words.append(Keyword.CONSUME)
        if cls.draws(tool):
            words.append(Keyword.DRAW)
        return tuple(words)

    @classmethod
    def description(cls, tool):
        return cls.DESCRIPTIONS.get(tool, "A tool.")

    @classmethod
    def comment(cls, tool):
        return cls.COMMENTS.get(tool, "")

    @classmethod
    def amount(cls, tool):
        """The AMOUNT (magnitude) a tool carries: how many steps its reward is
        shaped by (see AMOUNT_EFFECT), 0 for a tool that only opens the door."""
        return cls.AMOUNTS.get(tool, 0)

    @classmethod
    def amount_effect(cls, tool):
        """What the tool's amount does to its reward ("pack_size"/"quality")."""
        return cls.AMOUNT_EFFECT.get(tool)

    @classmethod
    def amount_label(cls, tool):
        """What the number means, in the sidebar's words (0 has no label)."""
        return cls.AMOUNT_LABELS.get(tool, "")

    @classmethod
    def sweeps(cls, tool):
        """True when one use of the tool opens the structures NEXT to its target."""
        return tool in cls.SWEEPS

    @classmethod
    def makes(cls, tool):
        """What the tool leaves in the deck: ((kind, value), count), or None."""
        return cls.MAKES.get(tool)

    @classmethod
    def born_with(cls, tool):
        """The modifiers an item of this tool is made with (see BORN_WITH)."""
        return cls.BORN_WITH.get(tool, ())

    @classmethod
    def modifies(cls, tool):
        """The (modifier, stacks) this tool pours, or None."""
        return cls.MODIFIES.get(tool)

    @classmethod
    def modify_target(cls, tool):
        """What a modifier tool is poured onto: "card" or "item"."""
        return cls.MODIFY_TARGETS.get(tool, "item")

    @classmethod
    def opens_structures(cls, tool):
        """True when the tool is used on a STRUCTURE (every tool but dirt/vodka)."""
        return bool(cls.verbs(tool))

    @classmethod
    def bigger_pack_size(cls, size, steps):
        """A pack size ``steps`` rungs up the ladder, never past the biggest.

        The chisel's payoff on a door that rolls its pack at random (see
        Game._structure_rewards) comes out one size bigger per point of amount,
        and a Normal pack pushed three rungs is a Mega one. A door that holds a
        single item instead of a pack has no size to push, so the same steps come
        out as that many extra copies of it.
        """
        order = list(Pack.SIZE_ORDER)
        index = order.index(size) if size in order else 0
        return order[max(0, min(len(order) - 1, index + int(steps)))]

    @classmethod
    def better_quality(cls, quality, steps):
        """A tier ``steps`` rungs up the ladder, never past DIAMOND."""
        for _ in range(max(0, int(steps))):
            made = Quality.combines_into(quality)
            if made is None:
                break
            quality = made
        return quality

    @classmethod
    def for_verb(cls, verb):
        """The STARTER tool that applies ``verb`` (one per verb, see VERBS)."""
        for tool in cls.STARTERS:
            if verb in cls.verbs(tool):
                return tool
        return None

class Passive:
    """An UNPLAYABLE item: it is never used, it just lies in the hand and pays.

    User request: "add an item, 'concrete', that gives +30 chips at the start of
    the run, and is passive." A passive has no ability at all (see
    Game._use_ability), which is exactly what its one keyword says, and its
    payoff is read once at the start of every run (see Game._apply_passive_items),
    at the same moment the cards' start effects fire.
    """
    CONCRETE = 0

    NAMES: ClassVar[dict[int, str]] = {CONCRETE: "Concrete"}
    # The text is a template: a passive carries its own AMOUNT (see the amount
    # classmethod below and items.PassiveItem.amount), so a Concrete a golem
    # folded with another one really says "Adds 60 chips".
    DESCRIPTIONS: ClassVar[dict[int, str]] = {
        CONCRETE: ("Adds {amount:g} chips at the start of "
                   "every level. It cannot be used."),
    }
    # The payoff each passive pays at the start of a run: (scorer, magnitude), in
    # the same shape a whole card's row uses (see MAGNITUDES.CARD_RATIOS).
    PAYOFFS: ClassVar[dict[int, tuple[int, float]]] = {
        CONCRETE: (Scorer.CHIPS_ADD, MAGNITUDES.CONCRETE_CHIPS),
    }
    COMMENTS: ClassVar[dict[int, str]] = {CONCRETE: "Set in stone."}
    PRICES: ClassVar[dict[int, int]] = {CONCRETE: 16}
    COLORS: ClassVar[dict[int, tuple]] = {CONCRETE: (150, 150, 145)}
    GLYPHS: ClassVar[dict[int, str]] = {CONCRETE: "c"}
    ORDER: ClassVar[list[int]] = [CONCRETE]

    @classmethod
    def name(cls, passive):
        return cls.NAMES.get(passive, "Unknown item")

    @classmethod
    def description(cls, passive, amount=None):
        """What the passive does, at the magnitude it actually carries.

        A passive has an amount like every other item (Concrete's 30 chips), so
        a combined one describes the number it really pays rather than the
        table's average.
        """
        if amount is None:
            amount = cls.amount(passive)
        return cls.DESCRIPTIONS.get(passive, "An item.").format(amount=amount)

    @classmethod
    def comment(cls, passive):
        return cls.COMMENTS.get(passive, "")

    @classmethod
    def payoff(cls, passive):
        """The (scorer, magnitude) a passive pays at the start of every run."""
        return cls.PAYOFFS.get(passive, (Scorer.NONE, 0))

    @classmethod
    def amount(cls, passive):
        """The AMOUNT (magnitude) a passive carries: its payoff's number.

        Every item in the game carries one (see items.PassiveItem.amount), so
        Concrete's is MAGNITUDES.CONCRETE_CHIPS -- 30 chips -- and a golem that
        folds two of them together leaves a Concrete of 60.
        """
        return cls.PAYOFFS.get(passive, (Scorer.NONE, 0))[1]

    @classmethod
    def keywords(cls, passive):
        """A passive item's whole text is one word: it cannot be used."""
        return (Keyword.UNPLAYABLE,)


def tool_pack_options():
    """The (kind, value) items a TOOL pack offers: actions, tools and passives."""
    return ([("tool", value) for value in Tool.PACK_ORDER]
            + [("action", value) for value in Action.ORDER]
            + [("passive", value) for value in Passive.ORDER])


def tool_grant_pool():
    """The (kind, value) items a random TOOL grant may hand over: the whole group.

    User request: "make sure all items that give "actions" instead give tools
    (which is the combined group of the old actions, plus the old tools)". The
    family is Group.TOOLS — the old ACTIONS and the old TOOLS together — so a
    grant that used to draw from Action.ORDER now draws from both, each by its
    own tier (see Rarity.of_kind). The passives a TOOL PACK also deals are NOT
    here: a passive is its own group (Group.PASSIVE), not a tool. The four
    STARTER tools are not either — the player is given one of each before a
    single roll (and they are free, see Tool.PRICES), so a grant handing one
    over would be handing over nothing.
    """
    return ([("action", value) for value in Action.ORDER]
            + [("tool", value) for value in Tool.ORDER
               if value not in Tool.STARTERS])


# What each of the six "+BUFF" cards pours onto its target, as the MODIFIER kind
# it becomes (see Game._action_buff). The two payoffs are modifiers of their own
# (Modifier.BUFF_CHIPS / BUFF_MULT, paid by Game._apply_item_buffs); the four
# verbs are the same VERB_* kinds a Multicard steals, which is why a buffed
# block, card or tool really can open a door afterwards (see Verb.of). Bound
# here because the Modifier class is declared after the Action tables.
Action.BUFFS = {
    Action.PLUS_CHIPS: Modifier.BUFF_CHIPS,
    Action.PLUS_MULT: Modifier.BUFF_MULT,
    Action.PLUS_BREAK: Modifier.VERB_BREAK,
    Action.PLUS_FIX: Modifier.VERB_FIX,
    Action.PLUS_DIG: Modifier.VERB_DIG,
    Action.PLUS_REVEAL: Modifier.VERB_REVEAL,
    Action.PLUS_XMULT: Modifier.BUFF_XMULT,
    Action.PLUS_REROLL: Modifier.BUFF_REROLL,
    Action.PLUS_CASH: Modifier.BUFF_CASH,
}

# What ONE stack of each PAYOFF buff is worth (a verb is not a number, so it has
# no row): the figure a card's own text, a tile's information box and the message
# a use prints all read the gift from (see buff_payoff_text). Bound here for the
# same reason BUFFS is — the Modifier class is declared after the Action tables.
Modifier.BUFF_AMOUNTS = {
    Modifier.BUFF_CHIPS: MAGNITUDES.BUFF_CHIPS,
    Modifier.BUFF_MULT: MAGNITUDES.BUFF_MULT,
    Modifier.BUFF_XMULT: MAGNITUDES.BUFF_XMULT,
    Modifier.BUFF_REROLL: MAGNITUDES.BUFF_REROLL,
    Modifier.BUFF_CASH: MAGNITUDES.BUFF_CASH,
}

# The nine GIFT STATES a "+BUFF" card pours (see Action.BUFFS): the five payoffs
# in BUFF_AMOUNTS and the four verbs in VERB_MODIFIERS. Their graft ITEMS are
# gone — the card that pours the state is the one way to write it (user
# request: "if there is no difference between the dig gift, reveal gift, fix
# gift, break gift, chips buff, +mult buff, xmult buff, reroll buff, cash buff
# (which are all modifiers), and the +dig, +reveal, +fix, +break, +chips, +mult,
# +xmult, +reroll, +cash (all tools), then remove the modifiers I mentioned
# because they are duplicates") — and they are not codex entries of their own
# either (user request: "In the collection, remove the duplicate modifiers I
# mentioned earlier (fi/break/dig/reveal gift, chips/mult/xmult/reroll/cash
# buff)"). The STATES stay: a card still writes them onto an item and the item's
# own box still prints them (see Game._apply_item_buffs / Verb.of).
Modifier.CARD_GIFTS = (tuple(Modifier.BUFF_AMOUNTS)
                       + tuple(Modifier.VERB_MODIFIERS.values()))
# COMMENTED OUT with the modifier items: the collection no longer has a Modifier
# group. The six kept modifier items are Tools now (see Tool.ORDER), and all
# other modifier items are commented out (user request). The modifier STATES
# above remain because cards, trials and the converted tools still write them.
# Modifier.CODEX = tuple(modifier for modifier in Modifier.ORDER
#                        if modifier not in Modifier.CARD_GIFTS)
Modifier.CODEX = ()


def buff_payoff_text(modifier, stacks=1):
    """What ``stacks`` of a payoff buff give their item, as one clause.

    The ONE sentence for a grafted payoff, so the card that pours it, the tile
    that carries it and the message a use prints cannot disagree: "+30 chips at
    the start of every run", "+0.5 xMult at the start of every run", "2 Reroll
    cards at the start of every run", "+$4 at the end of every run". A verb, and
    anything with no per-stack figure, answers "" (the caller says what a verb
    does in words of its own — see Game._action_buff).
    """
    amount = Modifier.BUFF_AMOUNTS.get(modifier)
    if not amount:
        return ""
    total = amount * max(0, int(stacks))
    if modifier == Modifier.BUFF_CASH:
        return f"+${total:g} at the end of every level"
    if modifier == Modifier.BUFF_REROLL:
        plural = "" if total == 1 else "s"
        return f"{total:g} Reroll card{plural} at the start of every level"
    word = {Modifier.BUFF_CHIPS: "chips",
            Modifier.BUFF_MULT: "mult",
            Modifier.BUFF_XMULT: "xMult"}[modifier]
    return f"+{total:g} {word} at the start of every level"


Action.buff_payoff_text = staticmethod(buff_payoff_text)


class Keyword:
    """The single words an item's text is made of.

    User request: "add terminology for items. just include a single word that
    means something more specific." Every word is one rule, so an item's keywords
    ARE what it does and the player only has to learn a handful of them:

        dig, reveal, fix, break  -- which verb opens a structure (see Verb)
        consume                  -- it leaves your hand when it is used
        reusable                 -- using it does NOT discard it (see below)
        persistent               -- not discarded after each ROLL (see below)
        draw N                   -- using it draws N items
        unplayable               -- it cannot be used: it acts on its own
        immobile                 -- the player cannot move it (see below)
        unique                   -- only one copy of it can be owned (see below)
        inverted                 -- a magnitude that would be increased by a
                                    factor is decreased by it instead
        positive                 -- its magnitude must stay above zero
        nonnegative              -- when negative, its magnitude is multiplied
                                    by 2 instead of -6
        adventurous              -- only obtainable in Adventure mode

    IMMOBILE is a promise about the PLAYER's hands (user request: "add a keyword,
    'immobile': cannot be moved by the player"): a block wearing it refuses to be
    picked up and put down somewhere else. The START block wears it — a run
    releases its marble from that square, so the level's opening point is the
    level's to decide (see Level.start_offset) — and so does every level PROP
    (user request: "give all props the 'immobile' keyword"): a wall, a bouncer or
    an accelerator is the level's furniture, and it was never pickable.

    UNIQUE is a promise about the COLLECTION (user request: "add a keyword,
    'unique': the player can only obtain one copy of this item"): a shop offer, a
    pack option and a copy a card tries to make of it are all refused while the
    player already owns one. The START and FINISH blocks wear it (user request:
    "Give the start block both keywords" and "give the finish block the 'unique'
    keyword"), and so does a START/FINISH scorer component, which could be
    assembled into a second role block.

    ADVENTUROUS is a promise about ACQUISITION (user request: "add a keyword,
    'adventurous': only obtainable in adventure mode. add this keyword to the
    appropriate items (ex. bounty)"): the card belongs to Adventure's enemies,
    and an ENDLESS save has no enemies to fight, so its card pools leave it out
    (see Card.ADVENTUROUS / Card.obtainable). Bounty, Blunt Instrument and
    Anchor are the cards that reach the fight and wear it.

    Every CARD is written with these words now (user request: "make all cards
    homogenous, and treat them the same way"). The three kinds of card in the
    Cards family — a whole card, an action and a tool — differ in which words
    they carry, not in what the words mean (user request: "there should be no
    functional differences between these groups"):

    * a WHOLE CARD is unplayable: it is never used, it pays on its own (Joker,
      Explorer, Inferno, ... just as a passive item does);
    * a FREE ACTION and a FREE TOOL say "consume" (see Action.states_fate /
      Tool.states_fate): using one costs the run nothing and spends the item, so
      the tile says what that use costs. A card that charges energy writes no fate
      word at all (user request: "the ONLY cards that should have this keyword are
      cards that were originally actions, and tools that cost 0 energy"). The FATE
      itself is not the word: every used card leaves the hand, whatever its word —
      a used ACTION is thrown away, a used TOOL goes back into the deck (user
      request: "when tools are used, they should be DISCARDED, not destroyed.
      discarded means they go back into the deck and can be used again from
      there") — and the Reusable modifier is the one thing that keeps it;
    * an item carrying the REUSABLE modifier is NOT discarded by being used, and
      says "reusable" instead — that is the whole of what the word means (user
      request: "items that are not reusable should be discarded after use. this
      is what the 'reusable' keyword does: items with this keyword are not
      discarded after use").

    The word and the rule are two facts, not one: Keyword.survives answers "does
    it stay in hand when used?" from the item's own state (the modifier), and
    Keyword.of prints "reusable" for exactly the items that stay — so a tile can
    never promise something the game does not do. "consume" is the LABEL a free
    card wears for the same fact, so a card that keeps neither word still leaves
    the hand (see Keyword.survives).

    PERSISTENT is the same kind of promise about the other boundary. A ROLL ends
    with the hand re-dealt (see Game._cycle_hand_between_rolls): everything the
    hand held goes back into the deck — except what is PERSISTENT, which stays
    exactly where it is. Every BLOCK carries it, because that is how a build
    survives from roll to roll (user request: "add a keyword, 'persistent': not
    discarded after each roll. give all blocks this keyword, because that is how
    they behave"), and so does every STRUCTURE, which the player owns as part of
    their deck and which is TEMPORARY as well: it is destroyed when the level is
    left (user request: "make structures also a kind of item that the player owns
    as part of their deck, but with the keywords 'persistent', and 'temporary':
    destroyed after moving on to the next level"). Every CARD carries it too
    (user request: "make all cards with the unplayable keyword also have the
    persistent keyword"), so a card the draw has dealt is in play for the whole
    level rather than for one roll.

    Items never spell these rules out a second time: a tool's, a structure's, a
    passive item's, a whole card's and an action's keywords all come from here
    (see Keyword.of), which is the one place the vocabulary lives.
    """
    # The four verbs share the Verb table's own words, so a verb and its keyword
    # can never drift apart.
    DIG = 0
    REVEAL = 1
    FIX = 2
    BREAK = 3
    CONSUME = 4
    DRAW = 5
    UNPLAYABLE = 6
    TEMPORARY = 7
    REUSABLE = 8
    EXHAUST = 9
    PERSISTENT = 10
    IMMOBILE = 11
    UNIQUE = 12
    UNSIZED = 13
    SPECIAL = 14
    INVERTED = 15
    POSITIVE = 16
    NONNEGATIVE = 17
    ADVENTUROUS = 18

    NAMES: ClassVar[dict[int, str]] = {
        DIG: "dig", REVEAL: "reveal", FIX: "fix", BREAK: "break",
        CONSUME: "consume", DRAW: "draw", UNPLAYABLE: "unplayable",
        TEMPORARY: "temporary", REUSABLE: "reusable", EXHAUST: "exhaust",
        PERSISTENT: "persistent", IMMOBILE: "immobile", UNIQUE: "unique",
        UNSIZED: "unsized", SPECIAL: "special", INVERTED: "inverted",
        POSITIVE: "positive", NONNEGATIVE: "nonnegative",
        ADVENTUROUS: "adventurous",
    }
    DESCRIPTIONS: ClassVar[dict[int, str]] = {
        DIG: "Opens a structure by digging it up",
        REVEAL: "Opens a structure by showing what is inside it",
        FIX: "Opens a structure by putting it in order",
        BREAK: "Opens a structure by smashing it open",
        CONSUME: ("Leaves your hand when it is used — it is destroyed, no "
                  "matter what kind of item it is"),
        DRAW: "Using it draws this many items",
        UNPLAYABLE: ("Cannot be used: it acts on its own, without being played "
                     "(a whole card, or a passive item)"),
        TEMPORARY: ("Destroyed when its time is up: an item is destroyed at the "
                    "end of the level it was made for, and a structure when the "
                    "level is left"),
        REUSABLE: "Using it does not discard or destroy it: it stays in your hand",
        EXHAUST: ("It can be used this many times without being discarded; "
                  "the next use after that discards it back into the deck"),
        PERSISTENT: ("Not discarded after each roll: it stays where it is while "
                     "the hand is re-dealt"),
        IMMOBILE: ("Cannot be moved by the player: it stands where it was put, "
                   "and stays there"),
        UNIQUE: ("Only one copy can be owned: the shop, packs and cards refuse "
                 "another while you have one"),
        UNSIZED: ("Does not have a magnitude, and therefore cannot be negative, "
                  "golden, or diamond"),
        SPECIAL: ("Has a special rule when it is golden, negative, or diamond "
                  "instead of simply changing a magnitude"),
        INVERTED: ("When its magnitude is supposed to be increased by a factor, "
                   "it is decreased by that factor instead"),
        POSITIVE: "Its magnitude must be positive",
        NONNEGATIVE: ("When it is negative, its magnitude is multiplied by 2 "
                      "instead of -6"),
        ADVENTUROUS: ("Only obtainable in Adventure mode: never offered, "
                      "dealt or granted in an Endless save"),
    }
    # The keyword each Verb is written with.
    VERB_KEYWORDS: ClassVar[dict[int, int]] = {
        Verb.DIG: DIG, Verb.REVEAL: REVEAL, Verb.FIX: FIX, Verb.BREAK: BREAK,
    }
    ORDER: ClassVar[list[int]] = [DIG, REVEAL, FIX, BREAK, CONSUME, DRAW,
                                  UNPLAYABLE, PERSISTENT, IMMOBILE, UNIQUE,
                                  TEMPORARY, REUSABLE, EXHAUST, UNSIZED, SPECIAL,
                                  INVERTED, POSITIVE, NONNEGATIVE, ADVENTUROUS]

    @classmethod
    def for_verb(cls, verb):
        """The keyword a Verb is written with."""
        return cls.VERB_KEYWORDS.get(verb, cls.DIG)

    @classmethod
    def name(cls, keyword):
        return cls.NAMES.get(keyword, "")

    @classmethod
    def description(cls, keyword):
        return cls.DESCRIPTIONS.get(keyword, "")

    @classmethod
    def text(cls, keywords, counts=None):
        """The keywords as one line: "break, dig, consume" (or "" for none).

        ``counts`` fills in the number a counted keyword needs, so a match reads
        "reveal, consume, draw 1" and a Jug "exhaust 2".
        """
        counts = counts or {}
        words = []
        for keyword in keywords:
            name = cls.name(keyword)
            if keyword in (cls.DRAW, cls.EXHAUST) and counts.get(keyword):
                name = f"{name} {counts[keyword]:g}"
            if name:
                words.append(name)
        return ", ".join(words)

    @classmethod
    def tokens(cls, item):
        """An item's keywords as (keyword, word) pairs, in Keyword.ORDER.

        The one place the WORDS are built, so the chips the info box draws and
        the one line an item's tile prints can never drift apart: ``word`` is the
        keyword's name, with the item's own number after a counted one ("draw 1",
        "exhaust 2" — the uses it has LEFT, see exhaust_left).
        """
        counts = {}
        if getattr(item, "kind", None) == "tool" and Tool.draws(item.value):
            counts[cls.DRAW] = Tool.draws(item.value)
        left = cls.exhaust_left(item)
        if left is not None:
            counts[cls.EXHAUST] = left
        pairs = []
        for keyword in cls.of(item):
            name = cls.name(keyword)
            if keyword in (cls.DRAW, cls.EXHAUST) and counts.get(keyword):
                name = f"{name} {counts[keyword]:g}"
            if name:
                pairs.append((keyword, name))
        return tuple(pairs)

    @classmethod
    def line(cls, item):
        """An item's keywords as the one line the sidebar shows.

        The words come from Keyword.tokens and the numbers from the item itself,
        so a brick reads "break, dig, consume", a match "reveal, draw 1" (it
        charges energy, so it prints no fate) and a shovel "dig": the same rules,
        in the same words, wherever they are shown.
        """
        return ", ".join(word for _keyword, word in cls.tokens(item))

    @classmethod
    def of(cls, item):
        """The keywords an item is described with, in Keyword.ORDER.

        A tool reads its verbs, "consume" when it is FREE (see
        Tool.states_fate) and what it draws; a passive item reads "unplayable"
        (it is never used: it pays on its own), and a WHOLE CARD reads
        "unplayable" AND PERSISTENT (it pays on its own and a roll leaves it
        standing — see below); a FREE action
        reads "consume" and one that charges energy reads no fate word (see
        Action.states_fate); a structure reads the verbs it answers to, then
        PERSISTENT and TEMPORARY (it is the player's item for the level's
        lifetime and no longer, see below), and a block reads its verbs then
        PERSISTENT. User
        request: "the ONLY cards that should have this keyword are cards that were
        originally actions, and tools that cost 0 energy." The word is therefore a
        LABEL on the cards a use simply throws away for nothing; what actually
        happens to a used card is the Reusable rule (see survives), which every
        action and tool obeys.
        """
        kind = getattr(item, "kind", None)
        if kind == "trial":
            return ()
        if kind == "tool":
            # Catalogue energy, not the discounted cost: a DeepSeek discount
            # does not add the "consume" keyword.
            words = list(Tool.keywords(item.value, Verb.of(item)))
        elif kind == "passive":
            words = list(Passive.keywords(item.value))
        elif kind == "structure":
            # A structure is the player's item like any other (user request:
            # "make structures also a kind of item that the player owns as part
            # of their deck, but with the keywords 'persistent', and
            # 'temporary'"): the verbs that open it, PERSISTENT because a roll
            # does not take it away (see Game._return_hand_cards_to_deck), and
            # TEMPORARY because the next level takes it for good (see
            # Game._cycle_deck).
            words = [cls.for_verb(verb) for verb in Structure.verbs(item.value)]
            words += [cls.PERSISTENT, cls.TEMPORARY]
        elif kind == "card":
            # A whole card is never played: it pays at the start or the end of a
            # run (or when its trigger happens) simply by being owned, exactly
            # as a passive item does. Every card is PERSISTENT as well (user
            # request: "make all cards with the unplayable keyword also have the
            # persistent keyword"): a roll re-deals the hand and leaves the card
            # standing on its square, so a card the draw has dealt stays in play
            # for the rest of the level instead of going back into the deck (see
            # Game._return_hand_cards_to_deck).
            words = [cls.UNPLAYABLE, cls.PERSISTENT]
        elif kind == "block" or (kind is None and hasattr(item, "shape")):
            # A block is not played either — but a BUFF can teach it a verb, and
            # then the tile says which door it opens (see Game._action_buff /
            # Ability.of, which give it the use to match). Every block is
            # PERSISTENT: a roll re-deals the hand and leaves the build standing
            # (user request: "add a keyword, 'persistent': not discarded after
            # each roll. give all blocks this keyword, because that is how they
            # behave").
            words = [cls.for_verb(verb) for verb in Modifier.verbs(item)]
            words.append(cls.PERSISTENT)
        elif kind == "action":
            # A FREE action is the one that says "consume" (see
            # Action.states_fate): using it costs the run nothing and spends the
            # card, which is exactly what the word tells the player. An action
            # that charges energy says nothing about its fate. Either way the card
            # IS destroyed by being used unless the Reusable modifier keeps it —
            # the word is a label, and Keyword.survives is the rule.
            #
            # The verbs come FIRST, exactly as they do on a tool, because they
            # are what the card can now DO: a Multicard that ate a brick reads
            # "break, dig, reusable" (see Modifier.verbs / Action.MULTICARD).
            words = [cls.for_verb(verb) for verb in Modifier.verbs(item)]
            # Catalogue energy, not the discounted cost: a DeepSeek discount
            # does not add the "consume" keyword.
            if Action.states_fate(item.value):
                words.append(cls.CONSUME)
        else:
            words = []
        # A modifier can ALSO be a word on the tile: TEMPORARY is one (user
        # request: "the keyword 'temporary' means it will be destroyed next
        # round"), and so is REUSABLE -- an item marked reusable says so
        # wherever it is shown (see Modifier.REUSABLE). The words keep the
        # order the item's own table gave them (a brick reads "break, dig").
        # "Reusable" is printed only for an item that MAY be reusable (see
        # can_be_reusable): a FREE item is never kept by a use, so its tile must
        # not promise that it is (user request: "make all current items not able
        # to make 0-energy items reusable").
        if Modifier.has(item, Modifier.TEMPORARY) and cls.TEMPORARY not in words:
            words.append(cls.TEMPORARY)
        if (Modifier.has(item, Modifier.REUSABLE) and can_be_reusable(item)
                and cls.REUSABLE not in words):
            words.append(cls.REUSABLE)
        # ...and an EXHAUSTING card says how many protected uses it has left,
        # wherever it is shown (see exhaust_left). It is a word only while the
        # card HAS one: once they are spent its next use discards it, so
        # "exhaust 0" is not printed.
        left = cls.exhaust_left(item)
        if left and cls.EXHAUST not in words:
            words.append(cls.EXHAUST)
        # ...and the two rules about the item's PLACE in the world: a block the
        # player cannot move says "immobile" (user request: "add a keyword,
        # 'immobile': cannot be moved by the player"), and one they may only own
        # once says "unique" (user request: "add a keyword, 'unique': the player
        # can only obtain one copy of this item").
        if cls.immobile(item) and cls.IMMOBILE not in words:
            words.append(cls.IMMOBILE)
        if cls.unique(item) and cls.UNIQUE not in words:
            words.append(cls.UNIQUE)
        # ...and the two words about an item's MAGNITUDE: one without a
        # magnitude that cannot be modified says "unsized", while one that has a
        # special golden/negative/diamond behaviour says "special".
        if cls.unsized(item) and cls.UNSIZED not in words:
            words.append(cls.UNSIZED)
        if cls.special(item) and cls.SPECIAL not in words:
            words.append(cls.SPECIAL)
        # ...and the two words about HOW a magnitude may be changed: one whose
        # magnitude is inverted says "inverted", and one whose magnitude must
        # stay above zero says "positive" (see Keyword.inverted / positive).
        if cls.inverted(item) and cls.INVERTED not in words:
            words.append(cls.INVERTED)
        if cls.positive(item) and cls.POSITIVE not in words:
            words.append(cls.POSITIVE)
        # ...and one whose magnitudes never flip negative under the NEGATIVE
        # modifier says "nonnegative" (see Keyword.nonnegative).
        if cls.nonnegative(item) and cls.NONNEGATIVE not in words:
            words.append(cls.NONNEGATIVE)
        # ...and one only obtainable in Adventure mode says "adventurous" (see
        # Keyword.adventurous / Card.obtainable).
        if cls.adventurous(item) and cls.ADVENTUROUS not in words:
            words.append(cls.ADVENTUROUS)
        # ...and the two are opposites: an item that is not thrown away when it
        # is used says "reusable", not "consume", whatever its table says.
        if cls.REUSABLE in words and cls.CONSUME in words:
            words = [word for word in words if word != cls.CONSUME]
        return tuple(words)

    @classmethod
    def immobile(cls, item):
        """True when the PLAYER may not move the item (see keyword IMMOBILE).

        Two things are fixed: a level PROP (user request: "give all props the
        'immobile' keyword") — a wall, a bouncer or an accelerator is the level's
        furniture and was never pickable — and the START block (user request:
        "Give the start block both keywords"), because a run is released from the
        square the level chose (see Level.start_offset) and the height rule
        measures every other block against that row (see Game.height_factor).

        The ALL FINISHES trial's finish blocks are the level's furniture too, even
        though they are not props (user request: "convert a random 1/4 of locked
        board squares on the frontier into finish blocks that have the 'immobile'
        keyword"), so they are named here rather than left to their flag.
        """
        if getattr(item, "is_level_prop", False):
            return True
        return getattr(item, "scorer", None) == Scorer.START

    @classmethod
    def unique(cls, item):
        """True when the player may own only ONE copy of the item (keyword UNIQUE).

        User request: "add a keyword, 'unique': the player can only obtain one
        copy of this item." The START and FINISH role blocks are the items that
        state it (user requests: "Give the start block both keywords" and "give
        the finish block the 'unique' keyword"), and so is a START/FINISH SCORER
        component: it is the same role taken apart, and it could be assembled
        into a second block (see Game._role_blocks_owned, which counts both).

        A finish block the ALL FINISHES trial stands on the wall is not the
        player's at all, so it is not a copy of their Finish block and says
        nothing about how many they may own.
        # """
        # if getattr(item, "trial_finish", False):
        #     return False
        # if getattr(item, "scorer", None) in (Scorer.START, Scorer.FINISH):
        #     return True
        # return (getattr(item, "kind", None) == Component.SCORER
        #         and getattr(item, "value", None) in (Scorer.START, Scorer.FINISH))
        return False  # TEMPORARY: the ALL FINISHES trial's finish blocks are not the player's, so they are not a copy of their Finish block and say nothing about how many they may own.

    @classmethod
    def unique_key(cls, item):
        """The role a UNIQUE item stands for (its scorer), or None.

        Two copies of one role are the same unique thing however they are held —
        a ready-made block, a placed block, the scorer component — so the KEY is
        the scorer and the count is Game._role_blocks_owned.
        """
        if not cls.unique(item):
            return None
        if getattr(item, "kind", None) == Component.SCORER:
            return item.value
        return getattr(item, "scorer", None)

    @classmethod
    def inverted(cls, item):
        """True when ``item`` carries an INVERTED magnitude (see the keyword).

        The word follows the same rule the magnitude system already obeys: any
        slot marked ``inverse`` (see ItemMagnitude.inverse) is divided by an
        improving factor instead of multiplied by it. Watch and Infinity are
        the examples; Blunt Instrument, Factory, Challenger, Mineshaft and
        Recognition's price factor are the rest.
        """
        return any(getattr(slot, "inverse", False)
                   for slot in item_magnitude_slots(item))

    @classmethod
    def positive(cls, item):
        """True when ``item``'s magnitude must stay above zero.

        Every inverse magnitude is positive (a shrinking fraction can never
        reach zero or cross negative), and a multiplier such as Mineshaft's
        price factor is positive without being inverted. A roll or a factor can
        therefore never take one of these magnitudes to nothing.
        """
        return any(getattr(slot, "positive", False)
                   for slot in item_magnitude_slots(item))

    @classmethod
    def nonnegative(cls, item):
        """True when NEGATIVE scales every magnitude by 2 instead of flipping it.

        User request: "add a keyword, 'nonnegative': when it is negative, its
        magnitude is multiplied by 2 instead of -6. give this keyword to all
        appropriate items." An item qualifies when it has a magnitude and none
        of its slots is a signed score payoff (see magnitude_is_signed): a
        count, chance, percentage, energy/seconds, effect strength or other
        nonnegative number is multiplied by NEGATIVE_DOUBLE_FACTOR rather than
        NEGATIVE_FACTOR, and an inverse slot is divided by that factor.
        """
        if not has_magnitude(item):
            return False
        slots = item_magnitude_slots(item)
        return bool(slots) and all(
            not magnitude_is_signed(item, slot) for slot in slots)

    @classmethod
    def adventurous(cls, item):
        """True when ``item`` is only obtainable in Adventure mode.

        The keyword names the items whose rules reach Adventure's fight —
        Bounty, Blunt Instrument and Anchor (see Card.ADVENTUROUS) — and an
        ENDLESS save's card pools leave them out (see Card.obtainable).
        """
        return (getattr(item, "kind", None) == "card"
                and Card.adventurous(item.value))

    @classmethod
    def special(cls, item):
        """True for an item whose tier/curse does something other than scale it.

        User request: "keyword: 'special': does not have a magnitude, but does
        something other than get a different magnitude when it is golden,
        negative, or diamond (ex. laquer, deepseek, toad juice)." Packs and
        structures qualify too: their modifiers pass onto what they open rather
        than changing a magnitude. The verb +tools join them because a verb is
        binary, so their golden/negative/diamond versions use the same free-use
        rule as the other special actions.
        """
        if item is None:
            return False
        if (getattr(item, "kind", None) == "action"
                and getattr(item, "value", None) in Action.SPECIAL_KEYWORD_ACTIONS):
            return True
        return not has_magnitude(item) and can_take_quality_or_curse(item)

    @classmethod
    def special_rule(cls, item):
        """What a SPECIAL item's golden/negative/diamond versions do, or None.

        Every SPECIAL item states this rule in its info box so the player can
        see what a modifier would change before applying one.
        """
        if not cls.special(item):
            return None
        kind = getattr(item, "kind", None)
        if kind == "pack":
            return ("Golden: every option becomes golden. "
                    "Diamond: every option becomes diamond. "
                    "Negative: every option becomes negative.")
        if kind == "structure":
            return ("Golden: its reward becomes golden. "
                    "Diamond: its reward becomes diamond. "
                    "Negative: its reward becomes negative (or uses its "
                    "negative payout).")
        if kind == "action":
            value = getattr(item, "value", None)
            if value in Action.FREE_USE_MODIFIER_ACTIONS:
                return ("Golden: 1 extra free use. "
                        "Negative: 1 extra free use. "
                        "Diamond: 3 extra free uses (a free use costs no "
                        "energy and does not consume it).")
            if value == Action.DEEPSEEK:
                return ("Golden: the discount is doubled. "
                        "Negative: the discount is doubled. "
                        "Diamond: the discount is quadrupled.")
        return ("Golden: raises its tier. Diamond: raises its tier further. "
                "Negative: marks it negative, without changing its effect.")

    @classmethod
    def unsized(cls, item):
        """True for an item with no magnitude that cannot be modified.

        User request: "keyword: 'unsized': does not have a magnitude and
        therefore cannot be negative, golden, or diamond."
        """
        return (item is not None and not cls.special(item)
                and not has_magnitude(item))

    @classmethod
    def has(cls, item, keyword):
        """True when ``item`` carries ``keyword`` (see Keyword.of).

        This asks what the item's TEXT says. The one rule a word decides — "does
        it stay in hand when it is used?" — is asked with Keyword.survives
        instead, which reads the item's own state rather than its words.
        """
        return keyword in cls.of(item)

    @classmethod
    def exhaust_left(cls, item):
        """The uses an EXHAUSTING card has left, or None when it cannot exhaust.

        "Exhaust N" means the card can be used N times WITHOUT being discarded;
        using it again after those N uses discards it back into the deck. The
        LIMIT is the card's own catalogue row (see Action.EXHAUST) and what is
        left is the Modifier.EXHAUST stacks, which every use spends (see
        Game._spend_exhaust_use). An item whose card has no row answers None —
        the modifier alone never makes a card exhaust, so nothing can carry a
        stray count and be treated as one.
        """
        if getattr(item, "kind", None) not in ("action", "tool"):
            return None
        modifiers = getattr(item, "_modifiers", None) or {}
        if (getattr(item, "value", None) not in Action.EXHAUST
                and Modifier.EXHAUST not in modifiers):
            return None
        return max(0, Modifier.stacks(item, Modifier.EXHAUST))

    @classmethod
    def survives(cls, item):
        """True when USING ``item`` does not discard it.

        User request: "items that are not reusable should be discarded after use.
        this is what the 'reusable' keyword does: items with this keyword are
        not discarded after use." So the answer is the item's own state, not its
        words: every used item — an action or a tool — leaves the hand unless it
        carries Modifier.REUSABLE (an action is thrown away, a tool goes back into
        the deck — see Game._use_up_tool).

        An item that costs NO energy never survives, however it came by the
        modifier: a free item that is reusable would be a free engine, so nothing
        in the game may make one (user request: "make all current items not able
        to make 0-energy items reusable"; see can_be_reusable, which Keyword.of
        asks too, so the tile never claims a word the rule refuses).

        An EXHAUSTING card is the second thing that keeps one: it stays in hand
        while it has protected uses LEFT (see exhaust_left), and the next use
        after those discards it back into the deck — whatever else it carries.
        This is the question Game._discard_used_card, _consume_action and
        _use_up_tool all ask.
        """
        left = cls.exhaust_left(item)
        if left is not None:
            return left > 0
        return can_be_reusable(item) and Modifier.has(item, Modifier.REUSABLE)


# The label the info box gives an item's keyword row. Its words are drawn as
# CHIPS that the player hovers for each rule (see ui.draw_item_info), so the
# label is spelled once here and both the describing and the drawing read it.
KEYWORD_ROW_LABEL = "Keywords"



class Component(Modifiable):
    """A purchasable building piece: a shape, an effect, a scorer, or a condition.

    ``value`` is the component's ID number (a ``Shape``, ``Effect``, ``Scorer``,
    or ``Condition`` constant).

    It is a Modifiable like every other item, so the state that rides ON a
    piece — a golem's tier, and the NEGATIVE modifier a piece can be born with
    (see rolling.roll_negative_modifier) — is held where every other item holds
    it, and saves with the rest of its modifiers (see save_system). A piece
    with no home for a modifier would be paid the wrong way round with nothing
    on it to say so.
    """
    SHAPE = "shape"
    EFFECT = "effect"
    SCORER = "scorer"
    # COMMENTED OUT with the conditions: the condition was the trigger half of
    # a split card. Cards now pair a match group with a scorer instead, and a
    # group is not a purchasable component (see the MATCH GROUPS section).
    # CONDITION = "condition"

    def __init__(self, kind, value, amount=0, price=0, name="", col=0, row=0,
                 quality=Quality.NORMAL):
        self.kind = kind
        self.value = value
        self.amount = amount
        self.price = price
        self.name = name
        self.col = col  # the SHOP cell the offer is drawn in (never a board cell)
        self.row = row
        self.board_cell = None  # the board square the owned component lies on
        # The tier a golem left it at (see Quality): a component a golem has
        # combined wears its word in its name and its colour on its tile.
        self.quality = quality

    @property
    def version(self):
        """A scorer piece's VERSION is its trigger limit (v2, v3, ...).

        Blocks call the same state their trigger limit (see
        Modifiable.trigger_limit); a scorer piece carries that tier so a block
        assembled from it gets the same version. Other components keep the
        action-style V2 version property.
        """
        if self.kind == self.SCORER:
            return self.trigger_limit
        return 2 if self.modifier_stacks(Modifier.V2) else 1

    @version.setter
    def version(self, version):
        if self.kind == self.SCORER:
            self.trigger_limit = max(1, int(version))
        else:
            self.set_modifier_stacks(Modifier.V2, 1 if int(version) >= 2 else 0)

    @property
    def shape(self):
        return self.value if self.kind == self.SHAPE else Shape.RECT

    @property
    def effect(self):
        return self.value if self.kind == self.EFFECT else Effect.NONE

    @property
    def scorer(self):
        return self.value if self.kind == self.SCORER else Scorer.NONE

    @property
    def scorer_amount(self):
        return self.amount if self.kind == self.SCORER else 0

    @property
    def effect_magnitude(self):
        """An effect piece's own strength (0 for shapes, scorers, conditions).

        A piece that was never rolled (an old save, a piece built by hand
        without a magnitude) reads the effect's average rather than 0: no
        scaleable effect has a zero strength, so the sidebar can never report
        a zero-strength repulsor.
        """
        if self.kind != self.EFFECT:
            return 0
        return self.amount or Effect.MAGNITUDE.get(self.value, 0)

    @classmethod
    def shape_component(cls, value, price=None, name="", col=0, row=0,
                        quality=Quality.NORMAL):
        if price is None:
            price = COMPONENT_PRICES.get((cls.SHAPE, value), 0)
        return cls(cls.SHAPE, value, price=price, name=name or Shape.name(value),
                   col=col, row=row, quality=quality)

    @classmethod
    def effect_component(cls, value, price=None, name="", col=0, row=0, magnitude=None,
                         quality=Quality.NORMAL):
        """An effect piece. ``magnitude`` is its own rolled strength, which the
        piece CARRIES (its payoff and its description) but never pays for: the
        piece costs the catalog price however strongly it rolled."""
        if price is None:
            price = effect_component_price(value)
        return cls(cls.EFFECT, value, amount=magnitude or 0, price=price,
                   name=name or Effect.name(value), col=col, row=row,
                   quality=quality)

    @classmethod
    def scorer_component(cls, value, amount=0, price=None, name="", col=0, row=0,
                         quality=Quality.NORMAL, trigger_limit=1, version=None):
        """A scorer piece. ``amount`` is its own rolled magnitude: it sets the
        piece's payoff, but never its price (see scorer_component_price).

        ``trigger_limit`` (or ``version``) is the piece's tier — v1 by default,
        v2/v3/... as the deal rolled it (see random_scorer_extra_triggers) —
        and becomes the trigger limit of the block it is assembled into.
        """
        if version is not None:
            trigger_limit = max(1, int(version))
        if price is None:
            price = scorer_component_price(value)
        item = cls(cls.SCORER, value, amount=amount, price=price,
                   name=name or Scorer.name(value), col=col, row=row,
                   quality=quality)
        if int(trigger_limit) > 1:
            item.trigger_limit = int(trigger_limit)
        return item

    # COMMENTED OUT with the conditions: the condition component (the trigger
    # half a player bought and paired with a scorer in the card builder).
    #
    # @classmethod
    # def condition_component(cls, value, price=None, name="", col=0, row=0):
    #     if price is None:
    #         price = COMPONENT_PRICES.get((cls.CONDITION, value), 0)
    #     return cls(cls.CONDITION, value, price=price, name=name or condition_name(value), col=col, row=row)


class Group:
    """The FAMILY an item belongs to, and what that family is for.

    User request: "sort all items into groups, and show it in their description
    what group they are in." Every item the game can show belongs to exactly one
    group, DERIVED from what it is (Group.of — the same rule Keyword.of and
    Quality.of use), so an item can never be made in a group nobody can read,
    and its description says in one line what the group is for.

    User request: "join together cards, tools, and actions into one group called
    'cards'." A card, an action and a tool were ONE family (CARDS) from then —
    and are two now (user request: "merge actions and tools into one group,
    called tools"): CARDS is the cards, and TOOLS is the actions and the tools,
    which are both a one-use thing pointed at a target — an action fires on
    what it is aimed at and a tool opens a structure. The three kinds are still
    one AREA of the codex and one LOOK wherever they are shown (user request:
    "move the combined group into the same area of the collection, and give them
    all the same ui style"): Game._collection_entries lists the three kinds one
    after another, and ui._draw_card_frame is the face they all wear — the
    tools' row simply names their own family.

    The group also sorts items: Group.ORDER is the reading order the deck's
    overlay lists a collection in (see Game.deck_overlay_items), so the deck
    reads by family — the block parts first, because they are what a hand is
    built from — rather than in the order things were bought.

    The kinds that are not the player's have groups of their own: a level's FOE
    and its PROPs (the sidebar describes them too, and what they are is the most
    useful thing to say about them) and a TRIAL, which is a way to play a run
    rather than an item — its group is what the collection's cells print on those
    entries, so every cell of the codex says what it is looking at.
    """
    BLOCK = 0
    PART = 1
    CARDS = 2
    STRUCTURE = 3
    PACK = 4
    PASSIVE = 5
    TOKEN = 6
    RESOURCE = 7
    FOE = 8
    PROP = 9
    TRIAL = 10
    # A MODIFIER item: the graft a Modifier Pack deals, waiting to be poured onto
    # one of the player's own items (user request: "add 'modifier packs'").
    MODIFIER = 11
    # A MARBLE: a ball a run is rolled with (user request: "In the collection,
    # marbles are labelled as packs, so fix this"). It was folded into PACK —
    # a marble IS what a marble pack hands over — but a marble is a thing of its
    # own, so the codex names its family Marble.
    MARBLE = 12
    # TOOLS: the ACTIONS and the TOOLS (user request: "merge actions and tools
    # into one group, called tools"). They were part of CARDS with the whole
    # cards until then; a card is a thing that pays by being owned, while an
    # action and a tool are both one-use things you point at something, so they
    # are one family of their own.
    TOOLS = 13

    NAMES: ClassVar[dict[int, str]] = {
        BLOCK: "Block", PART: "Part", CARDS: "Cards", TOOLS: "Tools",
        STRUCTURE: "Structure", PACK: "Pack",
        PASSIVE: "Passive", TOKEN: "Token", RESOURCE: "Resource",
        FOE: "Foe", PROP: "Prop", TRIAL: "Trial", MODIFIER: "Modifier",
        MARBLE: "Marble",
    }
    # What each family is, in the one line its items' descriptions print.
    DESCRIPTIONS: ClassVar[dict[int, str]] = {
        BLOCK: ("A square of board the marble bounces off and scores on: one "
                "shape, its effects and its scorer."),
        PART: ("A piece of a block — a shape, an effect or a scorer — laid out "
               "with the others and assembled into a block with S."),
        CARDS: ("Something you keep and it pays on its own: a whole card "
                "simply being owned (the keywords say what it does)."),
        TOOLS: ("Something you use once and it is spent: a tool fires on "
                "what you aim it at or opens a structure it is pointed at "
                "(the keywords say which)."),
        STRUCTURE: ("Scenery a tool opens into a card or a pack. It costs "
                    "nothing and is spent when it opens."),
        PACK: ("A bundle of offers: press S to deal its options and keep the "
               "ones you choose."),
        PASSIVE: ("Unplayable: it pays at the start of a level simply by being "
                  "owned."),
        TOKEN: ("A kept block: its scorer fires every roll on its own, without a "
                "marble ever touching it."),
        RESOURCE: ("Points of one scorer, banked at once instead of kept as an "
                   "item."),
        FOE: ("The level's enemy: it fights back instead of scoring, and a "
              "marble's hit deals its chips x mult as damage."),
        PROP: ("The level's own furniture: it is part of the course and can "
               "never be taken up, sold or upgraded."),
        TRIAL: ("A way to play a level: it changes the rules for the level you "
                "play under it, and is beaten by finishing one."),
        MODIFIER: ("A graft: keep it, then pour it onto one of your own items "
                   "and the change is permanent."),
        MARBLE: ("A ball a roll is rolled with: it waits in the column until "
                 "it is rolled, and plays by its own rule."),
    }
    # Which item KIND makes up each group (see Component.SHAPE / _item_name). A
    # board block has no `kind` of its own; Group.of reads it as a "block".
    KINDS: ClassVar[dict[int, tuple]] = {
        BLOCK: ("block",),
        PART: (Component.SHAPE, Component.EFFECT, Component.SCORER),
        CARDS: ("card",),
        TOOLS: ("action", "tool"),
        STRUCTURE: ("structure",),
        PACK: ("pack",),
        MARBLE: ("marble",),
        PASSIVE: ("passive",),
        TOKEN: ("token",),
        RESOURCE: ("resource",),
        TRIAL: ("trial",),
        MODIFIER: ("modifier",),
    }
    # The colour a group's badge wears in an item's description (see
    # ui._draw_group_badge): one hue per family, so the group is recognisable
    # before a word of it is read.
    COLORS: ClassVar[dict[int, tuple]] = {
        BLOCK: (124, 172, 232),      # board blue
        PART: (146, 200, 116),       # the pieces a block is built from
        CARDS: (214, 138, 208),      # a card you keep and it pays
        TOOLS: (86, 190, 172),       # a thing in hand you use once
        STRUCTURE: (170, 148, 126),  # scenery and clay
        PACK: (198, 198, 118),       # a bundle
        PASSIVE: (152, 152, 152),    # it just lies there
        TOKEN: (186, 158, 238),      # a kept block
        RESOURCE: (118, 190, 220),   # banked points
        FOE: (224, 96, 96),          # the level's enemy
        PROP: (146, 134, 122),       # the level's furniture
        TRIAL: (238, 168, 96),       # a way to play a run
        MODIFIER: (168, 138, 196),   # a graft
        MARBLE: (150, 205, 255),     # the marble column's own blue
    }
    ORDER: ClassVar[list[int]] = [BLOCK, PART, CARDS, TOOLS, STRUCTURE, PACK,
                                  MARBLE, PASSIVE, TOKEN, RESOURCE, MODIFIER,
                                  FOE, PROP, TRIAL]

    @classmethod
    def name(cls, group):
        return cls.NAMES.get(group, "Item")

    @classmethod
    def description(cls, group):
        return cls.DESCRIPTIONS.get(group, "")

    @classmethod
    def color(cls, group):
        """The colour this group's badge wears (see ui._draw_group_badge)."""
        return cls.COLORS.get(group, (200, 200, 200))

    @classmethod
    def of_kind(cls, kind):
        """The group a bare item KIND belongs to, or None (see Group.KINDS)."""
        for group, kinds in cls.KINDS.items():
            if kind in kinds:
                return group
        return None

    @classmethod
    def of(cls, item):
        """The group an item is in, or None for something that is not an item.

        The level's own things say so first (an enemy is a Foe and its furniture
        a Prop, whatever they are built from), then the item's own kind decides.
        A Block standing on the board carries no kind, so it reads as a block;
        the top bar's readouts (Cash, Energy) are not items at all and have no
        group.
        """
        if item is None:
            return None
        if getattr(item, "is_enemy", False):
            return cls.FOE
        if getattr(item, "is_level_prop", False):
            return cls.PROP
        kind = getattr(item, "kind", None)
        if kind is None and hasattr(item, "rect"):
            kind = "block"
        return cls.of_kind(kind)

    @classmethod
    def rank(cls, group):
        """Where a group sorts (the index of its row in Group.ORDER)."""
        try:
            return cls.ORDER.index(group)
        except ValueError:
            return len(cls.ORDER)


# Fixed price for every component type. A block's price is 90% of the sum of
# the prices of the components it is made from.
COMPONENT_PRICES = {
    # Every price below is already 20% lower than the original (rounded down).
    (Component.SHAPE, Shape.RECT): 6,
    (Component.SHAPE, Shape.SLOPE): 11,
    (Component.SHAPE, Shape.LINE): 12,
    (Component.SHAPE, Shape.NONE): 10,
    (Component.SHAPE, Shape.CIRCLE): 8,
    (Component.SHAPE, Shape.CURVED_SLOPE): 12,
    (Component.SHAPE, Shape.PIPE): 9,
    (Component.SHAPE, Shape.DRAIN): 10,
    (Component.SHAPE, Shape.PIPE_BEND): 12,
    (Component.SHAPE, Shape.CONVEX_SLOPE): 8,
    (Component.SHAPE, Shape.FLAT_LINE): 12,
    (Component.SHAPE, Shape.CURVED_SLOPE_LINE): 12,
    (Component.SHAPE, Shape.HALF_PIPE): 12,
    (Component.SHAPE, Shape.SPIKE): 10,
    (Component.SHAPE, Shape.PLATFORM): 8,
    (Component.SHAPE, Shape.CORNER): 9,
    (Component.SHAPE, Shape.PEG): 7,
    (Component.SHAPE, Shape.SAWTOOTH): 11,
    # COMMENTED OUT with the shape itself: (Component.SHAPE, Shape.CRADLE): 11,
    (Component.SHAPE, Shape.BUMP): 9,
    # A Key/Lock pair is bought as one offer that hands over both halves (see
    # Game._buy_shop_item / _keep_pack_block), so its shape price is what the
    # pair costs: 6x the old $8/$10 (user request: "make locks and keys each
    # cost 6x more"). A block is priced at 75% of its parts, so a bare Key block
    # goes $10 -> $40 and a bare Lock block $12 -> $49.
    (Component.SHAPE, Shape.KEY): 48,
    (Component.SHAPE, Shape.LOCK): 60,
    (Component.EFFECT, Effect.NONE): 6,
    (Component.EFFECT, Effect.BOUNCY): 28,
    (Component.EFFECT, Effect.ACCELERATOR): 25,
    (Component.EFFECT, Effect.PISTON): 36,
    (Component.EFFECT, Effect.GRAVITY): 20,
    (Component.EFFECT, Effect.BLACK_HOLE): 23,
    # A portal is a PAIRED effect: one purchase hands over two blocks that
    # teleport marbles to each other, so it is priced into the Rare band (see
    # Rarity.BANDS) and comes up less often than the single-block effects (user
    # request: "Make portals have the 'rare' rarity").
    (Component.EFFECT, Effect.PORTAL): 42,
    (Component.EFFECT, Effect.ROTATE): 16,
    (Component.EFFECT, Effect.SLIPPERY): 12,
    (Component.EFFECT, Effect.FRAGILE): 20,
    (Component.EFFECT, Effect.GROWING): 24,
    (Component.EFFECT, Effect.SHRINKING): 24,
    (Component.EFFECT, Effect.STICKY): 22,
    (Component.EFFECT, Effect.REPULSOR): 23,
    (Component.EFFECT, Effect.CONVEYOR): 20,
    (Component.EFFECT, Effect.ZIPPER): 22,
    (Component.EFFECT, Effect.PHASE): 26,
    (Component.EFFECT, Effect.SPLITTER): 124,
    # The gondola is a moving platform: dearer than a static wall effect (it
    # patrols a whole lane and can carry a marble with it), but nowhere near
    # the splitter's "another marble" price.
    (Component.EFFECT, Effect.GONDOLA): 46,
    # Wasteful does nothing to the marble: it is a build-phase ability, worth
    # about an ordinary wall effect.
    (Component.EFFECT, Effect.WASTEFUL): 30,
    # Mime copies a block on the collision AND a tool on the use, so it does two
    # things rather than one and costs a little more than Wasteful: $42 puts it in
    # the Rare band (see Rarity.BANDS) and makes it come up less often than the
    # common effects.
    (Component.EFFECT, Effect.MIME): 42,
    # Yeetus is the second moving block (user request: "add an effect, "yeetus":
    # when touched, moves towards the marble that touched it at 200 px/s for 0.5
    # seconds, where 200 and 0.5 are its magnitudes"): it leaves its own square
    # to chase, which is worth the Rare band (see Rarity.BANDS) — just under the
    # gondola, which moves for the whole run rather than half a second.
    (Component.EFFECT, Effect.YEETUS): 44,
    (Component.SCORER, Scorer.NONE): 6,
    (Component.SCORER, Scorer.CHIPS_ADD): 12,
    (Component.SCORER, Scorer.MULT_ADD): 17,
    (Component.SCORER, Scorer.MULT_MUL): 25,
    # The run roles are real goods: the shop sells each as a plain Rect block,
    # so these prices set that block's price (75% of shape + effects + scorer)
    # and its tier: a Start block costs $109 and a Finish
    # block $53, and both are Legendary, so they come up least of any part.
    (Component.SCORER, Scorer.START): 140,
    (Component.SCORER, Scorer.FINISH): 65,
    (Component.SCORER, Scorer.QUICK): 16,
    (Component.SCORER, Scorer.CASH): 14,
    (Component.SCORER, Scorer.SHARP): 24,
    (Component.SCORER, Scorer.PARTS): 11,
    (Component.SCORER, Scorer.SHREDS): 16,
    (Component.SCORER, Scorer.RUBBLE): 12,
    (Component.SCORER, Scorer.RANDOM): 20,
    # Effective is EPIC (user request: "make the "effective" scorer have the
    # "epic" rarity"): a scorer's tier is its price's tier (see Rarity.BANDS /
    # from_price), so the price is lifted into the Epic band — it multiplies the
    # multiplier once per effect a block carries, which is the strongest xMult a
    # built block can hold.
    (Component.SCORER, Scorer.EFFECTIVE): 46,
    (Component.SCORER, Scorer.FRESH): 14,
    (Component.SCORER, Scorer.PICKY): 17,
    (Component.SCORER, Scorer.VOYAGER): 24,
    (Component.SCORER, Scorer.SATANIC): 32,
    (Component.SCORER, Scorer.SUMMIT): 24,
    (Component.SCORER, Scorer.AIRBALL): 24,
    (Component.SCORER, Scorer.SEED): 22,
    (Component.SCORER, Scorer.DRILL): 24,
    (Component.SCORER, Scorer.LUCKY): 24,
    (Component.SCORER, Scorer.ROOMY): 24,
    (Component.SCORER, Scorer.RALLY): 24,
    (Component.SCORER, Scorer.ECHO): 34,
    (Component.SCORER, Scorer.POWERLINE): 22,
    (Component.SCORER, Scorer.FRONTIER): 22,
    (Component.SCORER, Scorer.GILDED): 30,
    (Component.SCORER, Scorer.BOMB): 30,
    (Component.SCORER, Scorer.CLUSTER): 24,
    (Component.SCORER, Scorer.COLOSSUS): 26,
    (Component.SCORER, Scorer.UNDERTAKER): 26,
    (Component.SCORER, Scorer.DEBT): 24,
    (Component.SCORER, Scorer.PACKED): 24,
    # The whistle is a support scorer: it pays nothing itself, it hands its
    # neighbours triggers. $40 puts it in the Rare band (see Rarity.BANDS), so
    # it comes up less often than the common parts.
    (Component.SCORER, Scorer.WHISTLE): 40,
    # COMMENTED OUT with the conditions: the condition component prices, which
    # were also the collision conditions' rarity axis. A match group is not a
    # component and is priced by match_group_price instead.
    # (Component.CONDITION, Condition.START): 14,
    # (Component.CONDITION, Condition.DISTANCE): 16,
    # (Component.CONDITION, Condition.BLACK_HOLE): 17,
    # (Component.CONDITION, Condition.AIR_TIME): 16,
    # (Component.CONDITION, Condition.FULLEST_COLUMN): 16,
    # (Component.CONDITION, Condition.CASH_HELD): 14,
    # (Component.CONDITION, Condition.FRAGILE_BREAKS): 17,
    # (Component.CONDITION, Condition.SLIPPERY): 16,
    # (Component.CONDITION, Condition.RANDOM): 12,
    # (Component.CONDITION, Condition.FEW_BLOCKS): 12,
    # (Component.CONDITION, Condition.COZY): 17,
    # (Component.CONDITION, Condition.PAINTING): 15,
    # (Component.CONDITION, Condition.SYNTHESIZER): 15,
    # (Component.CONDITION, Condition.ISLAND): 16,
}
# A shape/effect collision condition is priced INVERSELY to the shape/effect it
# matches: a condition about a cheap, common block (a plain Rect, an effect-less
# block) is pricey to find, while one about a rare, expensive component (a
# Splitter, a Portal) is cheap. The two ways to use a component therefore cost
# about the same overall — buy it as a component and build with it, or pay for
# the condition that rewards hitting it — and no condition is ever free. The
# pool keeps every condition in the same price band as the named conditions.
CONDITION_PRICE_POOL = 160
CONDITION_PRICE_FLOOR = 3


def _condition_price_for(component_price):
    """The price of a collision condition matching a component of this price.

    Inverse to the component: cheap components get expensive conditions, dear
    ones get cheap conditions (never below CONDITION_PRICE_FLOOR).
    """
    return max(CONDITION_PRICE_FLOOR,
               round(CONDITION_PRICE_POOL / max(component_price, 1)))


# COMMENTED OUT with the conditions: the two loops that priced every
# shape/effect collision condition from the component it matched (inverse to
# the component's price). That formula survives as _condition_price_for, which
# match_group_price still uses for the shape groups and effect groups.
#
# for _i, _s in enumerate(Shape.ORDER):
#     COMPONENT_PRICES[(Component.CONDITION, Condition.SHAPE_BASE + _i)] = \
#         _condition_price_for(COMPONENT_PRICES.get((Component.SHAPE, _s), 8))
# for _i, _e in enumerate(Effect.ORDER):
#     COMPONENT_PRICES[(Component.CONDITION, Condition.EFFECT_BASE + _i)] = \
#         _condition_price_for(COMPONENT_PRICES.get((Component.EFFECT, _e), 8))


def scorer_component_price(scorer):
    """A scorer piece's price. A rolled amount NEVER changes it.

    The price is the catalog row for that scorer at its AVERAGE magnitude, and
    it stays there however the piece rolled: a +Chips piece costs the same $12
    whether it rolled 6 chips or 54. So a good roll is a straight upgrade worth
    hunting for in the shop rather than a bigger bill (the same reason the
    rarity weights are built from this table — see main.component_weight). A
    scorer with no magnitude at all (Start, Lucky, ...) has nothing to roll and
    is priced by the table like everything else.
    """
    return COMPONENT_PRICES.get((Component.SCORER, scorer), 0)


def effect_component_price(effect):
    """An effect piece's price. A rolled strength NEVER changes it.

    Like a scorer: a piston that rolled 1800 px/s costs exactly what one at the
    1500 px/s average costs, so the roll is upside rather than a premium.
    """
    return COMPONENT_PRICES.get((Component.EFFECT, effect), 0)


def block_price_for(shape, effects, scorer):
    """A block's price is 75% of the sum of its parts' CATALOG prices.

    Deliberately blind to the rolled magnitudes: two blocks built from the same
    shape, effects and scorer cost the same whether the scorer rolled 6 chips
    or 54 and the piston 900 px/s or 1800, so buying is about WHICH parts to
    buy and the roll on the shelf is free upside (see scorer_component_price).
    A plain shape/scorer lookup still prices the bare block, and the free
    defaults (Rect shape, no effect, no scorer) add nothing.
    """
    total = (COMPONENT_PRICES.get((Component.SHAPE, shape), 0)
             + sum(effect_component_price(e) for e in effects)
             + scorer_component_price(scorer))
    return int(total * 0.75)


# --- Item packs: what one option is worth ------------------------------------
# A pack's price is the average value of ONE of its options times a size
# factor (see Pack.SIZE_PRICE_FACTORS), so the two helpers below answer "what
# is one option of this type worth?" from the catalogue itself rather than from
# a hand-written table: rebalancing a component, a card or an action re-prices
# every pack that deals it, and no pack can drift out of step with the shop it
# sits in.
#
# "Worth" means what a DRAW from that pool is worth, not the plain average: an
# option is weighted by its tier's rarity (see main.rarity_weighted_choice), so a
# $60 Legendary counts 0.2 against a $12 Common's 1.0 and an expensive outlier
# takes up far less of the pool than it would by count. A ready-made BLOCK is the
# same: its shape, its scorer and its effects are each drawn by tier too (see
# main.component_weight / effect_sample), so every part of it is priced the same
# way the draw hands it over.
def _drawn_average(prices):
    """The average price of an item a pack deals (see above)."""
    prices = [price for price in prices if price > 0]
    if not prices:
        return 0.0
    weights = [Rarity.weight(Rarity.from_price(price)) for price in prices]
    return (sum(price * weight for price, weight in zip(prices, weights))
            / sum(weights))


def _flat_average(prices):
    """The plain average price of a pool drawn evenly (actions, cards a tier)."""
    prices = [price for price in prices if price > 0]
    return sum(prices) / len(prices) if prices else 0.0


# The average number of effects a randomly built block carries, from
# main.random_effect_count, and the two chances that produce it: no effect
# RANDOM_BLOCK_PLAIN_CHANCE of the time (a plain wall — 1/4 of blocks), and
# after that a geometric count (an effect, then another at
# RANDOM_BLOCK_EXTRA_EFFECT_CHANCE each time), which averages
# (1 - 0.25) / (1 - 1/6) = 0.9. That is 60% of the 1.5 a random block used to
# roll (user request: "make blocks from block packs have 60% as many effects on
# average").
RANDOM_BLOCK_PLAIN_CHANCE = 0.25
RANDOM_BLOCK_EXTRA_EFFECT_CHANCE = 1 / 6
AVERAGE_BLOCK_EFFECTS = 0.9

# How often a randomly built block arrives already RETRIGGERABLE — its "v2",
# because a block's VERSION IS its trigger limit (see Modifiable.trigger_limit:
# 1 plus its RETRIGGERABLE stacks). A random block is v1, v2
# RANDOM_BLOCK_V2_CHANCE of the time (0.2), and every further trigger is
# RANDOM_BLOCK_V2_CHANCE times as rare as the one before it: v3 comes up 0.04 of
# the time, v4 0.008, and so on (user request: "the chance that a random block
# is v2 [is] 0.2 ... the chance that a block is v3 should be 0.2x that of v2, or
# 0.04, and so on, with each extra trigger being 0.2x less common than before").
# See rolling.random_block_extra_triggers, the one roll behind it.
RANDOM_BLOCK_V2_CHANCE = 0.2
# The most EXTRA triggers that roll can deal (its geometric tail stops here), so
# the roll is always bounded: at 0.2 a block reaching the cap is a one-in-ten-
# million draw, and a stubbed random.random() that never returns >= 0.2 can
# never spin the loop for ever (the suite hangs in many places on a stubbed
# random — see test_packs.PackRollTests and random_effect_count, which is capped
# the same way at the number of real effects).
RANDOM_BLOCK_MAX_EXTRA_TRIGGERS = 10


def shape_pool_prices():
    """Every shape the shop sells, as a price (Rect is never sold loose)."""
    return [COMPONENT_PRICES.get((Component.SHAPE, shape), 0)
            for shape in Shape.ORDER if shape != Shape.RECT]


def effect_pool_prices():
    """Every effect the shop sells, as a price."""
    return [effect_component_price(effect) for effect in Effect.REAL_ORDER]


def scorer_pool_prices():
    """Every scorer the shop sells, as a price (None is never sold)."""
    return [scorer_component_price(scorer) for scorer in Scorer.SHOP_ORDER
            if scorer != Scorer.NONE]


def card_pool_prices():
    """(price, rarity) for every card the shop can offer.

    The whole cards carry their own tier and price; every match-group card is
    Common (see Rarity) and priced by its group (see match_group_price), so one
    entry per group stands for all the group's cards — the shop draws the group
    and rolls the scorer's magnitude, which never changes the price.
    """
    entries = [(Card.PRICES.get(value, 20), Card.rarity(value))
               for value in Card.ORDER]
    entries += [(match_group_price(group), Rarity.COMMON)
                for group in MATCH_GROUPS]
    return entries


def average_card_price():
    """What one packed card is worth, rarity weights and all.

    A pack weights every card by its OWN tier (see main.rarity_weighted_choice),
    so the expected price is the weighted mean over the pool's entries — one term
    per entry, each carrying its tier's weight — rather than the plain average
    over every card, which would count the 26 Common match groups 26 times over
    at full price.
    """
    entries = card_pool_prices()
    if not entries:
        return 0.0
    total_weight = sum(Rarity.weight(rarity) for _price, rarity in entries) or 1.0
    total = sum(Rarity.weight(rarity) * price
                for price, rarity in entries if price > 0)
    return total / total_weight


def pack_base_price(pack_type):
    """The average value of ONE option of a pack of this type.

    * a shape/effect/scorer pack deals that pool, weighted by rarity;
    * a PART pack draws its kind evenly, so it is worth the mean of the three;
    * a BLOCK pack deals ready-made blocks, whose price is 75% of the sum of
      their parts (see block_price_for): one shape, one scorer and the average
      1.5 effects a random block rolls (see main.random_effect_count) — and every
      part is drawn by RARITY, so each is priced at the tier-weighted average
      (see _drawn_average);
    * a CARD pack deals cards, weighted by rarity (see average_card_price);
    * a TOOL pack deals actions, tools and passives weighted by rarity;
    * a RESOURCE pack deals resource points, each worth RESOURCE_PACK_FACTOR
      times what a trigger banks: the average option is worth that many points
      times the price of ONE conversion (a card, a block or an action — the
      three things a point buys; a permanent shop slot is a fourth reward and
      is left out of this average, so the points are priced a little shy of
      what they can be worth);
    * a RANDOM pack deals any of the above evenly.
    """
    if pack_type == Pack.SHAPE:
        return _drawn_average(shape_pool_prices())
    if pack_type == Pack.EFFECT:
        return _drawn_average(effect_pool_prices())
    if pack_type == Pack.SCORER:
        return _drawn_average(scorer_pool_prices())
    if pack_type == Pack.PART:
        return _flat_average([pack_base_price(kind)
                              for kind in Pack.PART_SOURCES])
    if pack_type == Pack.BLOCK:
        return 0.75 * (_drawn_average(shape_pool_prices())
                       + _drawn_average(effect_pool_prices()) * AVERAGE_BLOCK_EFFECTS
                       + _drawn_average(scorer_pool_prices()))
    if pack_type == Pack.CARD:
        return average_card_price()
    if pack_type == Pack.TOOL:
        return _drawn_average([Tool.PRICES[value] for value in Tool.PACK_ORDER]
                              + [Action.PRICES[value] for value in Action.ORDER]
                              + [Passive.PRICES[value]
                                 for value in Passive.ORDER])
    # COMMENTED OUT with the modifier pack (user request: "remove modifier pack
    # and reliquary").
    # if pack_type == Pack.MODIFIER:
    #     # A modifier pack deals the grafts a pack may hand over, each weighted by
    #     # its rarity (see Modifier.PRICES / PACKABLE) exactly as they are drawn.
    #     return _drawn_average([Modifier.PRICES[modifier]
    #                            for modifier in Modifier.PACKABLE])
    if pack_type == Pack.RESOURCE:
        scorers = list(Scorer.RESOURCE_RATE)
        points = _drawn_average([RESOURCE_PACK_FACTOR
                                 * resource_points_for(scorer,
                                                       Scorer.DEFAULT_AMOUNT.get(scorer, 0))
                                 for scorer in scorers])
        # The three things a point buys: a card, a block, or an action (the
        # Action Pack is gone — user request: "remove the cabinet structure
        # and action pack" — but an action is still one of the three).
        conversion = _flat_average([pack_base_price(Pack.CARD),
                                    pack_base_price(Pack.BLOCK),
                                    _drawn_average(list(Action.PRICES.values()))])
        return points * conversion
    if pack_type == Pack.RANDOM:
        return _flat_average([pack_base_price(kind)
                              for kind in Pack.RANDOM_SOURCES])
    return 0.0


# What a pack of any type OTHER than a shape pack multiplies its price by: the
# shape pack is the one type sold at what its options are worth (see pack_price).
NON_SHAPE_PACK_PRICE_FACTOR = 0.5


def pack_price(pack_type, size):
    """A pack's price: one option's value x the size's multiplier (see Pack).

    Rounded down to a whole dollar and never free, and blind to the options the
    pack actually rolled: two jumbo shape packs cost the same however well or
    badly their five shapes landed, exactly as a component's own roll never
    changes its price (see scorer_component_price).

    A SHAPE pack is the one type sold at par; every other pack goes for
    NON_SHAPE_PACK_PRICE_FACTOR of what its options are worth.
    """
    base = pack_base_price(pack_type) * Pack.SIZE_PRICE_FACTORS.get(size, 1.0)
    if pack_type != Pack.SHAPE:
        base *= NON_SHAPE_PACK_PRICE_FACTOR
    return max(1, int(base))


# --- Whole cards ---
# A card is either one of the indivisible cards in the Card class above (ERR
# 404 / Blueprint / Showman / Garden / Rigged Casino / Conquistador / ...) or a
# MATCH GROUP card (see the MATCH GROUPS section at the end of this file): a
# group of shapes, or one effect, paired with one scorer, fired when the marble
# collides with a block the group matches. Nothing splits and nothing is
# assembled any more — the condition system that did both is commented out
# below.

# ---------------------------------------------------------------------------
# COMMENTED OUT with the conditions (user request: "comment out all the code
# for conditions"): the condition constants, their shape/effect aliases, the
# catalogue order, and every helper that read a condition (its shape/effect
# payload, its name, glyph, colour, trigger prose, phase and block match).
# Kept verbatim inside the string literal so it can be restored by deleting the
# two wrapper lines; nothing in the game reads it.
# ---------------------------------------------------------------------------
_COMMENTED_OUT_CONDITIONS = r'''
# --- Conditions: the trigger half of split cards (see class Condition) ---
# Named-condition constants are in the class; collision conditions (one per
# shape and per effect) are generated here with ids in Condition.SHAPE_BASE..
# ranges. A shape/effect payload is recovered from a condition id by
# condition_shape / condition_effect.

# Convenience aliases, e.g. Condition.SHAPE_PIPE, Condition.EFFECT_BOUNCY.
for _i, _s in enumerate(Shape.ORDER):
    setattr(Condition, f"SHAPE_{Shape.name(_s).upper().replace(' ', '_')}",
            Condition.SHAPE_BASE + _i)
for _i, _e in enumerate(Effect.ORDER):
    setattr(Condition, f"EFFECT_{Effect.name(_e).upper().replace(' ', '_')}",
            Condition.EFFECT_BASE + _i)

# Every condition, in a stable order (named triggers, then shapes, then
# effects). Used by the collection and the shop's random condition offers.
CONDITION_ORDER = ([Condition.START, Condition.DISTANCE, Condition.BLACK_HOLE,
                    Condition.AIR_TIME, Condition.FULLEST_COLUMN,
                    Condition.CASH_HELD, Condition.FRAGILE_BREAKS,
                    Condition.SLIPPERY, Condition.RANDOM, Condition.FEW_BLOCKS,
                    Condition.COZY, Condition.PAINTING, Condition.SYNTHESIZER,
                    Condition.ISLAND]
                   + [Condition.SHAPE_BASE + _i for _i in range(len(Shape.ORDER))]
                   + [Condition.EFFECT_BASE + _i for _i in range(len(Effect.ORDER))])


def condition_shape(condition):
    """The shape a shape-collision condition triggers on, or None."""
    if Condition.SHAPE_BASE <= condition < Condition.EFFECT_BASE:
        index = condition - Condition.SHAPE_BASE
        if 0 <= index < len(Shape.ORDER):
            return Shape.ORDER[index]
    return None


def condition_effect(condition):
    """The effect an effect-collision condition triggers on, or None."""
    if condition >= Condition.EFFECT_BASE:
        index = condition - Condition.EFFECT_BASE
        if 0 <= index < len(Effect.ORDER):
            return Effect.ORDER[index]
    return None


def condition_name(condition):
    """A condition's short display name (its shape/effect for collision)."""
    shape = condition_shape(condition)
    if shape is not None:
        return Shape.name(shape)
    effect = condition_effect(condition)
    if effect is not None:
        return Effect.name(effect)
    return Condition.NAMES.get(condition, "Unknown")


def condition_glyph(condition):
    """A condition's center glyph (first letter of the shape/effect or a
    named symbol)."""
    shape = condition_shape(condition)
    if shape is not None:
        return Shape.name(shape)[0].upper()
    effect = condition_effect(condition)
    if effect is not None:
        return Effect.name(effect)[0].upper()
    return Condition.GLYPHS.get(condition, "?")


def condition_color(condition):
    """A condition's face color: every condition tile shares the same white
    face — the center icon (a mini shape/effect or a letter glyph) carries the
    condition's identity."""
    return WHITE


def condition_description(condition):
    """The trigger phrase describing when a condition fires.

    This is the MAGNITUDE phrasing: it names the measure a unit-scorer card
    scales by ("for each second the marble is in the air"), which is what such a
    card actually does. Use condition_flat_description for a flat card.
    """
    shape = condition_shape(condition)
    if shape is not None:
        return f"when the marble collides with a {Shape.name(shape)} block"
    effect = condition_effect(condition)
    if effect is not None:
        return f"when the marble collides with a {Effect.name(effect)} block"
    return Condition.TRIGGERS.get(condition, "Unknown condition.")


def condition_flat_description(condition):
    """The trigger phrase for a FLAT card: the gate, with no per-unit measure.

    A flat card pays one block-style trigger rather than scaling with the
    condition's measured units, so claiming "for each second the marble is in
    the air" or "scaled up to 4x base by the distance the marble travels" would
    be a lie; it says only what has to be true for the card to fire at all
    ("once the marble has been in the air"). Collision conditions read the same
    either way, and conditions that are already pure gates fall back to their
    shared trigger phrase.
    """
    shape = condition_shape(condition)
    if shape is not None:
        return f"when the marble collides with a {Shape.name(shape)} block"
    effect = condition_effect(condition)
    if effect is not None:
        return f"when the marble collides with a {Effect.name(effect)} block"
    if condition in Condition.FLAT_TRIGGERS:
        return Condition.FLAT_TRIGGERS[condition]
    return Condition.TRIGGERS.get(condition, "Unknown condition.")


def condition_phase(condition):
    """When a condition's card fires: 'start', 'end', 'fragile', or 'collision'.

    Collision conditions fire once per fresh marble collision with a matching
    block; start-phase conditions fire once at the start of a run; end-phase
    conditions fire once at the end; Fragile Breaks fires once per fragile
    block that shatters.
    """
    if condition_shape(condition) is not None or condition_effect(condition) is not None:
        return "collision"
    if condition in (Condition.START, Condition.FULLEST_COLUMN, Condition.CASH_HELD,
                     Condition.RANDOM, Condition.FEW_BLOCKS, Condition.COZY,
                     Condition.PAINTING, Condition.SYNTHESIZER, Condition.ISLAND):
        return "start"
    if condition in (Condition.DISTANCE, Condition.BLACK_HOLE,
                     Condition.AIR_TIME, Condition.SLIPPERY):
        return "end"
    return "fragile"  # Condition.FRAGILE_BREAKS


def condition_matches_block(condition, block):
    """True when a collision condition's card fires for the given block."""
    shape = condition_shape(condition)
    if shape is not None:
        return block.shape == shape
    effect = condition_effect(condition)
    if effect is not None:
        return effect in block.effects
    return False
'''
# --- end of the commented-out condition catalogue ----------------------------


# --- The card scorers a card can pay with (shared with block assembly) ------
# EVERY block payoff scorer is a card scorer: the three unit scorers (+Chips,
# +Mult, xMult) pay one standard unit per trigger, and every other scorer pays
# one block-style trigger. The only exclusions are NONE (no payoff at all) and
# START/FINISH (run roles, not payoffs — a card can't release or finish a
# marble).
#
# A card has no position, board context or marble of its own, so the payoffs
# that read one take them from the block that fired the card: the block the
# marble collided with (every card is collision-triggered now, see
# match_group_matches_block). That is what makes Powerline's row, Frontier's
# border, Cluster's neighbours, Echo's copied scorer, Bomb's blast and Colossus'
# marble expressible on a card.
_ROLE_OR_NONE = (Scorer.NONE, Scorer.START, Scorer.FINISH)
CARD_SCORERS = tuple(s for s in Scorer.ORDER if s not in _ROLE_OR_NONE)
# The flat scorers (everything that is not a unit scorer) build generic cards.
UNIT_CARD_SCORERS = (Scorer.CHIPS_ADD, Scorer.MULT_ADD, Scorer.MULT_MUL)
FLAT_CARD_SCORERS = tuple(s for s in CARD_SCORERS if s not in UNIT_CARD_SCORERS)
# The three unit scorers' display suffix for magnitude card names (a
# splittable card's face color is its scorer's own color, Scorer.color).
_UNIT_SCORER_META = {
    Scorer.CHIPS_ADD: "+Chips",
    Scorer.MULT_ADD: "+Mult",
    Scorer.MULT_MUL: "xMult",
}

# ---------------------------------------------------------------------------
# COMMENTED OUT with the conditions: the named-condition magnitude model (the
# ratio table that let one trigger pay every scorer proportionally). A match
# group's cards pay one standard unit per matching hit instead, so there is no
# ratio left to look up (see _match_group_description).
# ---------------------------------------------------------------------------
_COMMENTED_OUT_NAMED_CONDITION_RATIO = r'''
# --- Named-condition magnitude model ---
# A named condition fires once per run (or per fragile break) with a per-run
# measure in "units". The standard per-unit bases are +30 chips, +4 mult, and
# +0.25 xMult. Each condition is worth a fixed fraction of those bases (its
# "ratio"), so EVERY scorer stays proportional to the base: a condition with
# ratio 0.5 (Plane) gives +15 chips, +2 mult, and +0.125 xMult per unit — half
# of +30/+4/+0.25. The canonical (condition, scorer) pair reproduces the
# original card the condition is named after exactly; the ratio lets every
# OTHER scorer scale the same trigger.
NAMED_CONDITION_RATIO = {
    Condition.START: 1.0,
    Condition.DISTANCE: 1.0,
    Condition.BLACK_HOLE: 1.0,
    Condition.AIR_TIME: 0.5,
    Condition.FULLEST_COLUMN: 0.25,
    Condition.CASH_HELD: 1.0 / 30,
    Condition.FRAGILE_BREAKS: 0.75,
    Condition.SLIPPERY: 0.8,
    Condition.RANDOM: 1.0,
    Condition.FEW_BLOCKS: 4.0,
    Condition.COZY: 3.0,
    Condition.PAINTING: 0.1,
    # Synthesizer is 3/4 of the base per card owned, so the +Mult scorer pays
    # exactly +3 mult for each card in the card area (+chips pays 22, xMult
    # multiplies by 1.1875 per card).
    Condition.SYNTHESIZER: 0.75,
    # Island is 2x the base, so its canonical xMult pairing multiplies by 1.5
    # per island — "+0.5 xMult for each unconnected group of unlocked board
    # units" (+Chips pays 60 a group, +Mult 8). The count is of GROUPS, not
    # units, so it is the same 1 on the starter board as on a board that
    # has been unlocked into one big continent: what it rewards is a board left
    # broken into separate islands.
    Condition.ISLAND: 2.0,
}
# The named conditions, in a stable display order (collision conditions follow
# them in CONDITION_ORDER).
NAMED_CONDITION_ORDER = [Condition.START, Condition.DISTANCE,
                         Condition.BLACK_HOLE, Condition.AIR_TIME,
                         Condition.FULLEST_COLUMN, Condition.CASH_HELD,
                         Condition.FRAGILE_BREAKS, Condition.SLIPPERY,
                         Condition.RANDOM, Condition.FEW_BLOCKS, Condition.COZY,
                         Condition.PAINTING, Condition.SYNTHESIZER,
                         Condition.ISLAND]


def condition_ratio(condition):
    """A condition's payoff fraction of the +30/+4/+0.25 bases.

    Collision conditions fire a standard unit per matching hit (ratio 1); a
    named condition's ratio scales every scorer so rewards stay proportional to
    the base (see NAMED_CONDITION_RATIO).
    """
    return NAMED_CONDITION_RATIO.get(condition, 1.0)
'''
# --- end of the commented-out named-condition model --------------------------


def magnitude_payoff(scorer, ratio, units, scale=1.0):
    """The payoff for (scorer x ratio x units): (chips_add, mult_add, factor).

    +Chips adds chips at the card's own RATE times the units, with the total
    rounded to the chip (a whole-chip rate stays whole: 20 a discard is 20 a
    discard, and a fractional one is not flattened to 1 a dollar — Painting pays
    0.7 chips a dollar of board and the Banker 0.3 a dollar held, see
    MAGNITUDES.PAINTING_CHIPS / BANKER_CHIPS); +Mult adds a scaled amount;
    xMult MULTIPLIES the multiplier by 1 + 0.25*ratio*units — the +0.25 xMult
    per unit is an ADD, so it never compounds into repeated x1.25s.

    ``scale`` is the card's own scorer magnitude relative to the average (a
    card printed with a 45-chip +Chips half pays 1.5x the average payoff), so
    a composed card pays for the magnitude it carries.
    """
    if scorer == Scorer.CHIPS_ADD:
        return (round(MAGNITUDES.CHIPS_PER_UNIT * scale * ratio * units, 2),
                0, 1.0)
    if scorer == Scorer.MULT_ADD:
        return (0, MAGNITUDES.MULT_PER_UNIT * scale * ratio * units, 1.0)
    return (0, 0, 1 + MAGNITUDES.XMULT_PER_UNIT * scale * ratio * units)


def payoff_text(chips, mult, factor):
    """A payoff tuple (see magnitude_payoff) as text: "+80 chips", "+12 mult",
    "x5 mult" — or "nothing" when the measure came to nothing at all (a card
    whose gate is shut pays no units, so it pays nothing).

    A NEGATIVE payoff keeps its own sign: "-82.48 mult", never "+-82.48"
    (user request: "for negative items, show the final magnitude of the item in
    its info pop-up after the negative modifier's effects are applied").
    """
    if chips:
        return f"{signed_amount(chips)} chip{_plural(chips)}"
    if mult:
        return f"{signed_amount(mult)} mult"
    if factor == 1:
        return "nothing"
    return f"x{factor:g} mult"


def _format_amount(scorer, ratio, scale=1.0, dev=""):
    """A short per-unit payoff phrase for a unit scorer at a condition's ratio.

    e.g. (+Chips, 0.5) -> "+15 chips"; (xMult, 0.75) -> "x1.19 mult". ``scale``
    is the card's own scorer magnitude relative to the average. ``dev`` is the
    "(+2)" roll-deviation token the phrase used to wear after the number; nothing
    writes one any more (user request: "only show an item's FINAL magnitude that
    it actually gives when triggered, after all modifiers to the magnitude have
    been applied" — the info box's Magnitudes row carries the calculation now),
    so it is always empty.
    """
    if scorer == Scorer.CHIPS_ADD:
        raw = MAGNITUDES.CHIPS_PER_UNIT * scale * ratio
        n = int(raw + 0.5) if raw >= 0 else int(raw - 0.5)
        if n < 0:
            return f"{n} chip{dev}" if n == -1 else f"{n} chips{dev}"
        return f"+{n} chips{dev}" if n != 1 else f"+1 chip{dev}"
    if scorer == Scorer.MULT_ADD:
        n = MAGNITUDES.MULT_PER_UNIT * scale * ratio
        s = f"{n:.3f}".rstrip("0").rstrip(".")
        return f"{s} mult{dev}" if n < 0 else f"+{s} mult{dev}"
    factor = 1 + MAGNITUDES.XMULT_PER_UNIT * scale * ratio
    s = f"{factor:.3f}".rstrip("0").rstrip(".")
    return f"x{s} mult{dev}"


# ---------------------------------------------------------------------------
# COMMENTED OUT with the conditions: the magnitude-card catalogue (the ids for
# every (condition x unit scorer) card) and the prose helper that named the
# block a condition handed the card. A match-group card names the collided
# block instead — see COLLISION_REFERENCE and _match_group_description.
# ---------------------------------------------------------------------------
_COMMENTED_OUT_MAGNITUDE_CARDS = r'''
# --- Magnitude cards ---
# Every condition (the named triggers and the collision conditions) pairs with
# every unit scorer to build a "magnitude" card: the scorer's base (+30 chips /
# +4 mult / +0.25 xMult) scaled by the condition's ratio and unit count (see
# NAMED_CONDITION_RATIO / magnitude_payoff). Collision conditions fire one unit
# per matching hit (ratio 1); named conditions fire once at their phase. These
# ids sit far past every whole card and are not in Card.ORDER — they are
# composed (built by the player or offered pre-built), never a fixed catalog
# entry. Each card's runtime is derived from its (trigger, scorer, condition)
# in cards.py.
#
# A composed card ALSO carries its scorer half's own magnitude (a +Chips half
# rolled to 45 pays 45 chips per unit instead of 30), so the text below is
# generated per card from that magnitude: the catalog entries are simply the
# average-magnitude text (amount None), and _card_payoff_text regenerates them
# for a card that rolled something else.
CONDITION_CARD_OFFSET = 1000
_NEW_COMBO_CARDS = {}    # (condition, scorer) -> card id
# value -> (trigger, scorer, condition); trigger is start/end/fragile/collision
_NEW_COMBO_META = {}


def _reference_block_phrase(condition):
    """The block a card's payoff refers to, in prose.

    A card has no position of its own, so every block-relative payoff reads
    "the block the condition hands the card": the block the marble collided
    with (collision conditions), the run's first block (start conditions), the
    run's last block (end conditions), or the block that shattered (Fragile
    Breaks). See cards.py for the runtime half of the same rule.
    """
    phase = condition_phase(condition)
    if phase == "collision":
        return "the collided block"
    if phase == "start":
        return "the first block the marble hits this run"
    if phase == "end":
        return "the last block the marble hits this run"
    return "the shattered block"
'''
# --- end of the commented-out magnitude-card catalogue -----------------------


def _generic_effect_phrase(scorer, amount=None, dev="", block_phrase=None,
                           item=None, magnitudes=None):
    """A flat scorer card's short payoff phrase, at its own magnitude.

    The phrases are the average-magnitude text; a card carrying a rolled
    magnitude substitutes its own amount ("$22" for a Cash half rolled up from
    $15), so the description always matches what the card actually pays — and
    states that FINAL number alone (user request: "only show an item's FINAL
    magnitude that it actually gives when triggered, after all modifiers to the
    magnitude have been applied"): ``dev``, the "(+2)" token the phrase used to
    wear after the number, is empty everywhere now, and the info box's
    Magnitudes row carries the calculation instead. A block-relative scorer names
    ``block_phrase`` in its text — a match-group card passes
    COLLISION_REFERENCE, because it fires on the block the marble collided with
    — and falls back to "its block" when the caller names none. The
    fixed-payoff scorers (Quick, Random, Echo, Lucky) have no amount and
    keep their catalog phrase — unless ``item`` is handed in: a Lucky, Random or
    Sharp block states the numbers the ITEM carries, so a NEGATIVE one reads the
    numbers it really pays (see scorer_number).
    """
    if not amount:
        amount = Scorer.DEFAULT_AMOUNT.get(scorer, 0)
    # A resource-point phrase states the deviation of the POINT count it shows
    # (see resource_points_deviation), and states one only when the caller
    # supplied a magnitude — which is exactly what a non-empty dev means (see
    # _card_payoff_text).
    pdev = resource_points_deviation(scorer, amount) if dev else ""
    block = block_phrase or "its block"
    if scorer == Scorer.CASH:
        return f"${int(amount)}{dev}"
    if scorer == Scorer.SHARP:
        return f"{amount:g}x mult{dev}"
    if scorer == Scorer.PARTS:
        return (f"{amount:g} component{_plural(amount)}{dev} handed over once "
                "the level is continued")
    if scorer == Scorer.SHREDS:
        return (f"{points_text(resource_points_for(Scorer.SHREDS, amount))} shred "
                f"point{_plural_points(resource_points_for(Scorer.SHREDS, amount))}{pdev}")
    if scorer == Scorer.RUBBLE:
        return (f"{points_text(resource_points_for(Scorer.RUBBLE, amount))} rubble "
                f"point{_plural_points(resource_points_for(Scorer.RUBBLE, amount))}{pdev}")
    if scorer == Scorer.PICKY:
        return (f"{points_text(resource_points_for(Scorer.PICKY, amount))} structure "
                f"point{_plural_points(resource_points_for(Scorer.PICKY, amount))}{pdev}")
    if scorer == Scorer.FRESH:
        return f"{amount:g} Reroll card{_plural(amount)}{dev}"
    if scorer == Scorer.SATANIC:
        return f"x{amount:g} mult{dev}"
    if scorer == Scorer.GILDED:
        # Gilded's magnitude is the rate it converts chips at (user request:
        # "make 'gilded''s proportion of converting 1/6 of chips into mult 0.2
        # instead, and make 0.2 its magnitude").
        return f"{amount:g} of your current chips as mult{dev}"
    if scorer == Scorer.SUMMIT:
        return f"{amount:g} mult{dev} for each row above the lowest Start block"
    if scorer == Scorer.AIRBALL:
        return f"{amount:g} mult{dev} for each second airborne before the touch"
    if scorer == Scorer.QUICK:
        # Quick's magnitude is the mult it pays per px/s the marble is moving at
        # the block it hits next (user request: "make the 'quick' scorer pay mult
        # instead of chips, proportional to the speed ... Make that proportion
        # (ex. 0.01) that block's magnitude").
        return (f"{amount:g} mult{dev} for each px/s the marble is traveling "
                "at the hit")
    if scorer == Scorer.EFFECTIVE:
        return (f"{signed_amount(amount)} xMult{dev} for each effect {block} has")
    # The board/run/marble scorers, which a card pays from the same state a
    # block does (see cards.py).
    if scorer == Scorer.SEED:
        return f"{amount:g} mult{dev} for each Seed block on the board"
    if scorer == Scorer.ROOMY:
        return f"{amount:g} chips{dev} for each unlocked board unit"
    if scorer == Scorer.RALLY:
        return f"{amount:g} mult{dev} for each fresh block touch this level before it"
    if scorer == Scorer.VOYAGER:
        return (f"{amount:g} mult{dev} for each pixel the level's marbles have "
                "traveled so far")
    if scorer == Scorer.DRILL:
        return (f"{amount:g} Board Unit{_plural(amount)}{dev} after the level, each "
                "opening a locked square you pick")
    if scorer == Scorer.PACKED:
        return (f"{amount:g} inventory slot{_plural(amount)}{dev} when touched, "
                "kept for good")
    if scorer == Scorer.UNDERTAKER:
        return f"{amount:g} mult{dev} for each block destroyed this level"
    if scorer == Scorer.DEBT:
        return (f"{amount:.0f} chips{dev}, and the level then pays no interest "
                "afterwards")
    if scorer == Scorer.POWERLINE:
        return f"{amount:g} chips{dev} for each block in the same row as {block}"
    if scorer == Scorer.FRONTIER:
        return (f"{amount:g} mult{dev} for each locked unit or board border "
                f"next to {block}")
    if scorer == Scorer.CLUSTER:
        return f"{amount:g} mult{dev} for each block adjacent to {block}"
    if scorer == Scorer.WHISTLE:
        return (f"{amount:g} extra trigger{_plural(amount)}{dev} to each block "
                f"next to {block}")
    if scorer == Scorer.COLOSSUS:
        return (f"{amount:g} xMult{dev} for each pixel the marble's radius is "
                "above its base size (8 px)")
    if scorer == Scorer.ECHO:
        # The pair says what the copy is paid at, because the echo's magnitude is
        # the FACTOR on the copied payoff (user request: "for echo blocks, make
        # their magnitude affect how much the magnitude the scorer they are
        # copying is multiplied by").
        return (f"the previous block's scorer, multiplied by {amount:g}{dev}")
    # COMMENTED OUT with the conditions: an end-phase Quick card measured the
    # run's LAST block, because there is no next block after a run. Every card
    # is collision-triggered now, so Quick always means "the next block hit"
    # (see _GENERIC_SCORER_EFFECT).
    # if scorer == Scorer.QUICK and condition_phase(condition) == "end":
    #     return f"chips from the speed of the last block hit{dev}"
    if scorer == Scorer.BOMB:
        radius = Scorer.blast_radius(amount)
        return (f"a bomb on {block}, unlocking every unit within "
                f"{radius:g} cell{_plural(radius)}{dev} after a level")
    if scorer == Scorer.RANDOM:
        return _random_effect_text(item, magnitudes)
    if scorer == Scorer.LUCKY:
        return _lucky_effect_text(item, magnitudes)
    return _GENERIC_SCORER_EFFECT.get(scorer, "")


def _random_effect_text(item=None, magnitudes=None):
    """A Random scorer's three rewards, at the numbers the ITEM holds.

    User request: "for negative items, show the final magnitude of the item in
    its info pop-up after the negative modifier's effects are applied." A
    negative Random block pays its three rewards the other way (see
    Scorer.MAGNITUDES), so its text names the numbers it really pays; with no
    item the catalogue's stand.
    """
    chips = scorer_number(item, Scorer.RANDOM, "chips",
                          MAGNITUDES.RANDOM_CHIPS, magnitudes)
    mult = scorer_number(item, Scorer.RANDOM, "mult",
                         MAGNITUDES.RANDOM_MULT, magnitudes)
    xmult = scorer_number(item, Scorer.RANDOM, "xmult",
                          MAGNITUDES.RANDOM_XMULT, magnitudes)
    return (f"{signed_amount(chips)} chips, {signed_amount(mult)} mult, or "
            f"{signed_amount(xmult)} xMult at random")


def _lucky_effect_text(item=None, magnitudes=None):
    """A Lucky scorer's two rolls, at the chances and payoffs the ITEM holds.

    A negative Lucky block rolls its two CHANCES higher and pays both its
    rewards the other way (user request: "don't multiply the "lucky" scorer's
    probability of giving +20 mult by -2 ... instead just multiply it by 2"),
    so its text states the four numbers it really rolls with (see
    scorer_number).
    """
    mult_chance = scorer_number(item, Scorer.LUCKY, "chance_mult",
                                MAGNITUDES.LUCKY_MULT_CHANCE, magnitudes)
    mult = scorer_number(item, Scorer.LUCKY, "mult",
                         MAGNITUDES.LUCKY_MULT, magnitudes)
    cash_chance = scorer_number(item, Scorer.LUCKY, "chance_cash",
                                MAGNITUDES.LUCKY_CASH_CHANCE, magnitudes)
    cash = scorer_number(item, Scorer.LUCKY, "cash",
                         MAGNITUDES.LUCKY_CASH, magnitudes)
    return (f"a {mult_chance:g} chance of {signed_amount(mult)} mult and a "
            f"{cash_chance:g} chance of ${cash:g}")


def _trigger_suffix(trigger):
    """The separator plus trigger clause that ends a flat card's description.

    A "when …" / "each time …" trigger reads as part of the sentence ("Gives 25
    chips for each block in the same row as the collided block when the marble
    collides with a Pipe block"), while a time adverbial needs its own comma
    ("… in the same row as the first block the marble hits this run, at the
    start of the run, if the board has any blocks").
    """
    if trigger.startswith(("at the ", "once ")):
        return f", {trigger}"
    return f" {trigger}"


# ---------------------------------------------------------------------------
# COMMENTED OUT with the conditions: the composed-card text builder and the
# loop that catalogued every (condition x unit scorer) pair as a card. A
# match-group card's text comes from _match_group_description instead.
# ---------------------------------------------------------------------------
_COMMENTED_OUT_CARD_PAYOFF_TEXT = r'''
def _card_payoff_text(condition, scorer, amount=None):
    """The body text of a composed card's description, at its own magnitude.

    A unit scorer (a magnitude card) scales per unit, so its text keeps the
    condition's MAGNITUDE phrasing ("for each second the marble is in the
    air"); every flat scorer pays one block-style trigger instead and reads the
    condition's gate (see condition_flat_description).
    """
    dev = scorer_magnitude_deviation(scorer, amount) if amount else ""
    if scorer in UNIT_CARD_SCORERS:
        scale = scorer_magnitude_scale(scorer, amount)
        return (f"Gives {_format_amount(scorer, condition_ratio(condition), scale, dev)} "
                f"{condition_description(condition)}")
    if scorer == Scorer.SUMMIT:
        return _summit_card_description(condition, amount, dev)
    if scorer == Scorer.SATANIC:
        return _satanic_card_description(condition, amount, dev)
    if scorer == Scorer.BOMB:
        return _bomb_card_description(condition, amount, dev)
    return (f"Gives {_generic_effect_phrase(scorer, amount, dev, condition)}"
            f"{_trigger_suffix(condition_flat_description(condition))}")


_MI = 0
for _cond in CONDITION_ORDER:
    for _scorer in UNIT_CARD_SCORERS:
        _value = CONDITION_CARD_OFFSET + _MI
        _MI += 1
        _NEW_COMBO_CARDS[(_cond, _scorer)] = _value
        _NEW_COMBO_META[_value] = (condition_phase(_cond), _scorer, _cond)
        _suffix = _UNIT_SCORER_META[_scorer]
        _name = f"{condition_name(_cond)} {_suffix}"
        Card.NAMES[_value] = _name
        Card.COMMENTS[_value] = "Assembled or found pre-built."
        Card.DESCRIPTIONS[_value] = _card_payoff_text(_cond, _scorer)
        Card.PRICES[_value] = (COMPONENT_PRICES.get((Component.CONDITION, _cond), 20)
                               + COMPONENT_PRICES.get((Component.SCORER, _scorer), 20))
        # A splittable card's face is its scorer's color and its icon is its
        # condition's (rendered by ui._draw_card_icon).
        Card.COLORS[_value] = Scorer.color(_scorer)
        Card.GLYPHS[_value] = condition_glyph(_cond)
'''
# --- end of the commented-out magnitude-card catalogue -----------------------


# --- Generic flat-scorer cards ---
# Every other block scorer (Cash, Sharp, Quick, Parts/Shreds/Rubble) is a
# card scorer too, and each pairs with every match group to build a card (see
# the MATCH GROUPS section at the end of this file) — one block-style trigger
# per matching collision.
#
# COMMENTED OUT with the conditions: the generic-card id range and the two maps
# that recorded which (condition, scorer) pair each generic card stood for.
# GENERIC_CARD_OFFSET = 2000
# _GENERIC_CARD_CARDS = {}   # (condition, scorer) -> card id
# _GENERIC_CARD_META = {}    # card id -> (condition, scorer)
# A short phrase for each flat scorer's payoff, used in card descriptions for
# The scorers whose payoff is fixed (no magnitude): Random and Lucky. Bomb and
# every score with an amount build their phrase in _generic_effect_phrase
# instead — Bomb's magnitude is its blast radius.
_GENERIC_SCORER_EFFECT = {
    Scorer.RANDOM: _random_effect_text(),
    Scorer.LUCKY: _lucky_effect_text(),
}

# ---------------------------------------------------------------------------
# COMMENTED OUT with the conditions: the three condition-specific card texts
# (Summit naming the block a condition handed it, Satanic and Bomb describing
# their one-run deal) and the loop that catalogued every (condition x flat
# scorer) pair. _match_group_description writes the same three texts for a
# match-group card.
# ---------------------------------------------------------------------------
_COMMENTED_OUT_GENERIC_CARD_TEXT = r'''
def _summit_card_description(condition, amount=None, dev=""):
    """A generic Summit card's description: mult per row above the bottom.

    Summit cards add their own amount (0.75 mult at the average) for each row
    above the bottom row of the block the card's condition hands them — the
    block the marble collided with (a collision card), the run's first block
    (a start card), the run's last block (an end card), or the block that
    shattered (Fragile Breaks). A block on the bottom row grants nothing.
    """
    if not amount:
        amount = Scorer.DEFAULT_AMOUNT.get(Scorer.SUMMIT, 0.75)
    # Summit is a flat scorer, so the card states the condition's gate only.
    trigger = condition_flat_description(condition)
    phase = condition_phase(condition)
    if phase == "collision":
        measured = "that the collided block sits on"
    elif phase == "start":
        measured = "that the first block the marble hits this run sits on"
    elif phase == "end":
        measured = "that the last block the marble hits this run sits on"
    else:  # Condition.FRAGILE_BREAKS
        measured = "that the shattered block sat on"
    return (f"Gives {amount:g} mult{dev} for each row above the bottom row "
            f"{measured}, {trigger}")


def _satanic_card_description(condition, amount=None, dev=""):
    """A generic Satanic card's description: xMult, then destroyed.

    A Satanic card multiplies the multiplier by its own amount (6.66 at the
    average) when its condition fires, then is permanently destroyed after one
    run — however many times it fired in that run.
    """
    return (f"Gives {_generic_effect_phrase(Scorer.SATANIC, amount, dev)}"
            f"{_trigger_suffix(condition_flat_description(condition))}, then is "
            "permanently destroyed after one run")


def _bomb_card_description(condition, amount=None, dev=""):
    """A generic Bomb card's description: primes a bomb, then is destroyed.

    A Bomb card plants a bomb on the cell of the block its condition hands it
    (the collided, first, last or shattered block), so the units around that
    block unlock after the run — exactly like a Bomb block. The card itself is
    permanently destroyed after that run.
    """
    return (f"Gives {_generic_effect_phrase(Scorer.BOMB, amount, dev, condition)}"
            f"{_trigger_suffix(condition_flat_description(condition))}, then is "
            "permanently destroyed after one run")


_gi = 0
for _scorer in FLAT_CARD_SCORERS:
    for _cond in CONDITION_ORDER:
        _value = GENERIC_CARD_OFFSET + _gi
        _gi += 1
        _GENERIC_CARD_CARDS[(_cond, _scorer)] = _value
        _GENERIC_CARD_META[_value] = (_cond, _scorer)
        Card.NAMES[_value] = f"{condition_name(_cond)} card ({Scorer.name(_scorer)})"
        Card.COMMENTS[_value] = "Assembled or found pre-built."
        if _scorer == Scorer.SUMMIT:
            # A Summit card measures the row of the block its condition hands
            # it, so its description names that block (see
            # _summit_card_description).
            Card.DESCRIPTIONS[_value] = _summit_card_description(_cond)
        elif _scorer == Scorer.SATANIC:
            # A Satanic card is a one-run deal: it is destroyed after a run, so
            # its description says so (see _satanic_card_description).
            Card.DESCRIPTIONS[_value] = _satanic_card_description(_cond)
        elif _scorer == Scorer.BOMB:
            # A Bomb card primes a bomb on its reference block's cell and is
            # then destroyed with it (see _bomb_card_description).
            Card.DESCRIPTIONS[_value] = _bomb_card_description(_cond)
        else:
            Card.DESCRIPTIONS[_value] = _card_payoff_text(_cond, _scorer)
        _cond_price = COMPONENT_PRICES.get((Component.CONDITION, _cond), 20)
        _scorer_price = COMPONENT_PRICES.get((Component.SCORER, _scorer), 20)
        Card.PRICES[_value] = _cond_price + _scorer_price
        # Face = the scorer's color, icon = the condition's (see ui.py).
        Card.COLORS[_value] = Scorer.color(_scorer)
        Card.GLYPHS[_value] = condition_glyph(_cond)
'''
# --- end of the commented-out generic-card catalogue -------------------------


# ---------------------------------------------------------------------------
# COMMENTED OUT with the conditions: the condition card lookups (the pair to
# card id mapping, its reverse, and the "is this card splittable" tests) plus
# the old card_scorer / card_price_for, which read the scorer and the condition
# out of a card's condition half. Every card is unsplittable now, and a
# match-group card's scorer and price come from _MATCH_GROUP_META and
# Card.PRICES: see the MATCH GROUPS section below.
# ---------------------------------------------------------------------------
_COMMENTED_OUT_CONDITION_CARD_LOOKUPS = r'''
def condition_scorer_card(condition, scorer):
    """The card id produced by building (condition, scorer), or None if the
    pair does not describe a card.

    Every condition (named trigger or collision) pairs with every card scorer:
    a unit scorer builds a magnitude card scaled by the condition's ratio and
    units (e.g. Pipe + +Mult -> a "Pipe +Mult" card that adds +4 mult per Pipe
    hit; Start + +Mult -> a "Joker +Mult" card that adds +4 mult at the start),
    and a flat scorer builds a generic card. The only exclusions are the run
    roles: Start and Finish release and finish the marble rather than paying
    anything, and there is no such thing as a card worth zero.
    """
    value = _NEW_COMBO_CARDS.get((condition, scorer))
    if value is not None:
        return value
    return _GENERIC_CARD_CARDS.get((condition, scorer))


def condition_card_meta(value):
    """(trigger, scorer, condition) for a magnitude card, or None for the whole
    cards / generic cards (whose effects live in cards.py)."""
    return _NEW_COMBO_META.get(value)


def generic_card_meta(value):
    """(condition, scorer) for a generic flat-scorer card, or None for whole
    /magnitude cards (whose effects live in cards.py)."""
    return _GENERIC_CARD_META.get(value)


def is_splittable_card(value):
    """True when a card can be rebuilt from a condition + scorer (any card
    except the indivisible whole cards, the Card.ORDER catalog)."""
    return value not in Card.ORDER


def splittable_card_condition_scorer(value):
    """The (condition, scorer) a splittable card splits into, or None.

    Reverses condition_scorer_card: every composed card (a magnitude card or a
    generic flat-scorer card) has exactly one (condition, scorer)
    decomposition. Only the indivisible whole cards (the Card.ORDER catalog)
    return None.
    """
    if value in Card.ORDER:
        return None
    meta = _NEW_COMBO_META.get(value)
    if meta is not None:
        _trigger, scorer, condition = meta
        return (condition, scorer)
    gmeta = _GENERIC_CARD_META.get(value)
    if gmeta is not None:
        return gmeta
    return None


def card_scorer(value):
    """The scorer half of a composed card, or None for a whole card.

    Composed cards (magnitude cards and generic flat-scorer cards) carry their
    scorer's own magnitude and pay/price/describe themselves with it; the
    indivisible whole cards (Coupon, Showman, Garden, ...) have no scorer half
    at all, so there is nothing to roll and nothing to scale.
    """
    parts = splittable_card_condition_scorer(value)
    return parts[1] if parts is not None else None


def card_price_for(card):
    """A composed card's price: its condition's plus its scorer half's.

    The scorer half's rolled magnitude is NOT part of the price, exactly as it
    is not for a bought scorer piece or a block: a +Chips card costs what it
    costs however well that half rolled (see scorer_component_price). A whole
    card, and a card whose scorer half has no magnitude (Lucky, Quick, ...),
    keeps its catalog price.
    """
    base = Card.PRICES.get(card, 20)
    parts = splittable_card_condition_scorer(card)
    if parts is None:
        return base
    condition, scorer = parts
    return max(1, COMPONENT_PRICES.get((Component.CONDITION, condition), 0)
               + scorer_component_price(scorer))
'''
# --- end of the commented-out condition card lookups -------------------------


# =============================================================================
# MATCH GROUPS: the collision a card triggers on
# =============================================================================
# (User request: "create an unsplittable card for each combination of (a group
# of shapes plus each effect that is not the none effect) and all scorers ...
# for each combination, the card makes all blocks that have a shape in the
# given group, or have the given effect, act as if the block also has the given
# scorer. do not give the block a scorer, only trigger the scorer when the
# marble collides with the block. the rarity of these cards should be based
# only on the shape group or effect.")
#
# A MATCH GROUP is either a group of SHAPES — colliding with a block of any
# shape in it fires the card — or one EFFECT — colliding with any block that
# carries it fires the card. Every (group x card scorer) pair is ONE
# UNSPlITTABLE card: there is nothing to split it into, and nothing to combine,
# because the group and the scorer are baked in. A card never changes a block:
# it only fires its scorer when the marble collides with a block the group
# matches, so a block's own scorer (or lack of one) is untouched.
#
# Rect is deliberately in no group (a plain rect wall with no effects is the
# game's inert block) and so is Effect.NONE, so such a block matches nothing at
# all. The nine shape groups cover every other shape — the commented-out cradle
# is in none of them. NONE is a group of its own, for blocks built with the
# no-hitbox Shape.NONE field: the marble passes straight THROUGH such a block,
# but physics still registers a field contact for as long as the marble is
# inside its cell (see physics._collect_field_contacts), so these cards fire on
# a pass-through exactly as every other group's cards fire on a hit.
#
# Every card built here is COMMON (see Rarity and Card.RARITIES): the tier of a
# match-group card belongs to the group, and all 26 groups are common — the
# tiers above Common are the whole cards. A pack weights every entry by its own
# tier (Common weighs 1 against a Legendary's 0.2 — see Rarity.WEIGHTS), so all
# 26 groups carry the SAME weight as one of the cheap whole cards rather than
# each adding a rarer slice of its own.
# The pipe group, by name: the shapes the Fountain whole card watches (it
# counts the blocks of a marble's contacts that are in it — see Game's pipe
# streak counters) and the first group of SHAPE_GROUPS below, so the card and
# the match-group catalogue can never disagree about what a pipe is.
PIPE_GROUP_SHAPES = (Shape.PIPE, Shape.DRAIN, Shape.PIPE_BEND)
SHAPE_GROUPS = (
    PIPE_GROUP_SHAPES,
    (Shape.PLATFORM, Shape.CORNER),
    (Shape.KEY, Shape.LOCK),
    (Shape.BUMP, Shape.CIRCLE),
    (Shape.CURVED_SLOPE, Shape.CONVEX_SLOPE),
    (Shape.PEG, Shape.SPIKE, Shape.SAWTOOTH),
    (Shape.SLOPE, Shape.LINE),
    (Shape.NONE,),
    (Shape.FLAT_LINE, Shape.CURVED_SLOPE_LINE, Shape.HALF_PIPE),
)
# Every group, as (kind, values): "shape" carries a tuple of shapes, "effect" a
# one-effect tuple. The ORDER here is the display order (the collection, and the
# shop's card offers, which draw one entry of this list at random).
MATCH_GROUPS = (tuple(("shape", _group) for _group in SHAPE_GROUPS)
                + tuple(("effect", (_effect,)) for _effect in Effect.REAL_ORDER))
# A card's text says which block its payoff reads. Every card is triggered by a
# collision, so it is always the block that was hit.
COLLISION_REFERENCE = "the collided block"


def match_group_label(group):
    """A match group's short display name (used in card names and the codex)."""
    kind, values = group
    if kind == "effect":
        return Effect.name(values[0])
    if values == (Shape.NONE,):
        return "No Shape"
    return "/".join(Shape.name(shape) for shape in values)


def match_group_trigger(group):
    """The "when the marble collides with ..." clause a card's text ends with."""
    kind, values = group
    if kind == "effect":
        return f"when the marble collides with a {Effect.name(values[0])} block"
    if values == (Shape.NONE,):
        return "when the marble collides with a block with no shape"
    names = [Shape.name(shape) for shape in values]
    if len(names) == 1:
        return f"when the marble collides with a {names[0]} block"
    return (f"when the marble collides with a {', '.join(names[:-1])} "
            f"or {names[-1]} block")


def match_group_glyph(group):
    """A match group's fallback letter (its icon art is the real marker)."""
    label = match_group_label(group)
    return label[0].upper() if label else "?"


def match_group_for_shape(shape):
    """The shape group that contains ``shape``, or None.

    Rect is in no group at all, so a plain rect wall returns None; every other
    shape (the commented-out cradle excepted) is in exactly one group.
    """
    for group in MATCH_GROUPS:
        if group[0] == "shape" and shape in group[1]:
            return group
    return None


def match_group_for_effect(effect):
    """The effect group for ``effect``, or None (Effect.NONE has no group)."""
    for group in MATCH_GROUPS:
        if group[0] == "effect" and group[1] == (effect,):
            return group
    return None


def match_group_matches_block(group, block):
    """True when the collided block is one this group's cards trigger on.

    A shape group matches the block's SHAPE; an effect group matches any of the
    block's EFFECTS (a block with two effects is matched by both effect groups).
    """
    kind, values = group
    if kind == "effect":
        return any(effect in block.effects for effect in values)
    return block.shape in values


def match_group_price(group):
    """A match group's price — the group half of its cards' price.

    Priced inversely to what it matches, exactly as the collision conditions
    were (see _condition_price_for): a group of cheap, common shapes is a dear
    card, while a rare component's effect is cheap. A shape group is priced off
    its CHEAPEST member, so the commonest shape in the group decides the
    price. The card's rarity does not read this: every group is Common, so they
    all carry one and the same weight in the offer pool (see
    main.random_card_option_value).
    """
    kind, values = group
    if kind == "effect":
        component_price = COMPONENT_PRICES.get((Component.EFFECT, values[0]), 8)
    else:
        component_price = min(COMPONENT_PRICES.get((Component.SHAPE, shape), 8)
                              for shape in values)
    return _condition_price_for(component_price)


def _match_group_description(group, scorer, amount=None, item=None,
                             magnitudes=None):
    """The description text for one (match group x scorer) card.

    Built from the same phrase helpers every other card uses, so a Cash card
    states its own rolled dollars, a Summit card measures how far above the
    Start block the collided block stands, and so on; the trigger clause is the
    group's (see match_group_trigger). Every number is the FINAL one the card
    gives — no roll-deviation token beside it (user request: "only show an
    item's FINAL magnitude that it actually gives when triggered, after all
    modifiers to the magnitude have been applied"; the calculation is the
    Magnitudes row's job).
    """
    trigger = match_group_trigger(group)
    if scorer in UNIT_CARD_SCORERS:
        # A unit scorer pays ONE standard unit per matching hit: +chips /
        # +mult / xMult, scaled by the card's own rolled magnitude.
        scale = scorer_magnitude_scale(scorer, amount)
        return f"Gives {_format_amount(scorer, 1.0, scale)} {trigger}"
    if scorer == Scorer.SUMMIT:
        # Summit measures how far the collided block stands above the Start.
        gain = amount or Scorer.DEFAULT_AMOUNT.get(Scorer.SUMMIT, 0)
        return (f"Gives {gain:g} mult for each row {COLLISION_REFERENCE} "
                f"sits above the lowest Start block, {trigger}")
    if scorer == Scorer.SATANIC:
        return (f"Gives {_generic_effect_phrase(scorer, amount, item=item, magnitudes=magnitudes)}"
                f"{_trigger_suffix(trigger)}, then is permanently destroyed "
                "after one level")
    if scorer == Scorer.BOMB:
        return (f"Gives {_generic_effect_phrase(scorer, amount, block_phrase=COLLISION_REFERENCE, item=item, magnitudes=magnitudes)}"
                f"{_trigger_suffix(trigger)}, then is permanently destroyed "
                "after one level")
    text = (f"Gives {_generic_effect_phrase(scorer, amount, block_phrase=COLLISION_REFERENCE, item=item, magnitudes=magnitudes)}"
            f"{_trigger_suffix(trigger)}")
    note = resource_bank_note(scorer)
    if note:
        # A card whose scorer banks something says when it banks it too (user
        # request: "in each one's info pop-up, say that its points are banked
        # each level, not each roll"). No full stop here: card_description puts
        # one on, and the catalogue entry ends the way every other card's does.
        text = f"{text}. {note}"
    return text


# The card ids for (match group x scorer). Like the old composed-card ids these
# sit far past every whole card, so they can never collide with a Card.ORDER id,
# and they are NOT in Card.ORDER: Card.ORDER stays the catalogue of the cards
# that are not built on a match group (Coupon, Showman, Tesseract, ...), which
# is the "original cards" pool the shop draws from alongside the groups.
MATCH_GROUP_CARD_OFFSET = 3000
_MATCH_GROUP_CARDS = {}   # (group, scorer) -> card id
_MATCH_GROUP_META = {}    # card id -> (group, scorer)

for _group in MATCH_GROUPS:
    for _scorer in CARD_SCORERS:
        _value = (MATCH_GROUP_CARD_OFFSET + MATCH_GROUPS.index(_group) * len(CARD_SCORERS)
                  + CARD_SCORERS.index(_scorer))
        _MATCH_GROUP_CARDS[(_group, _scorer)] = _value
        _MATCH_GROUP_META[_value] = (_group, _scorer)
        Card.NAMES[_value] = f"{match_group_label(_group)} card ({Scorer.name(_scorer)})"
        Card.COMMENTS[_value] = ("Bound to the effect it matches."
                                 if _group[0] == "effect"
                                 else "Bound to the shapes it matches.")
        Card.DESCRIPTIONS[_value] = _match_group_description(_group, _scorer)
        Card.PRICES[_value] = match_group_price(_group) + scorer_component_price(_scorer)
        # The face is its scorer's colour and the icon is its group's (see
        # ui._draw_card_icon), exactly as a composed card used to be drawn.
        Card.COLORS[_value] = Scorer.color(_scorer)
        Card.GLYPHS[_value] = match_group_glyph(_group)
        # Every match-group card is Common: the tier belongs to the GROUP the
        # card is built on, and the design puts all of them in the common tier.
        Card.RARITIES[_value] = Rarity.COMMON


def match_group_card(group, scorer):
    """The card id for (match group, scorer), or None when there is no card."""
    return _MATCH_GROUP_CARDS.get((group, scorer))


def match_group_card_meta(value):
    """(group, scorer) for a card built on a match group, or None.

    None means the card is not collision-triggered at all: it is one of the
    Card.ORDER cards, whose effect lives in cards.py or in the code that owns
    the mechanic (Tesseract's reroll bonus, Coupon's discount, ...).
    """
    return _MATCH_GROUP_META.get(value)


def match_group_card_values():
    """Every match-group card id, in catalogue order."""
    return list(_MATCH_GROUP_META)


def card_scorer(value):
    """The scorer a card pays with, or None for a card that has no scorer.

    A match-group card carries its scorer's own rolled magnitude, which is why
    the shop rolls one when it builds the offer (see main.make_card_item): the
    card pays, prices and describes itself at the strength it actually has. The
    Card.ORDER cards (Coupon, Showman, Garden, ...) have no scorer at all, so
    there is nothing to roll and nothing to scale.
    """
    meta = match_group_card_meta(value)
    return meta[1] if meta is not None else None


def card_price_for(card):
    """A card's price: its catalog price, which is all it has.

    A match-group card's price is its group's plus its scorer half's, and a
    Card.ORDER card's is its own; both are written into Card.PRICES when the
    catalogue is built, so there is nothing left to compute here. A rolled
    magnitude never changes a price (see scorer_component_price).
    """
    return Card.PRICES.get(card, 20)

# =============================================================================
# LEVELS
#
# A game is 8 rounds of 3 runs (24 RUNS), and every run is one LEVEL (user
# request: "instead of having a score requirement, create levels where each
# level has a different set of structures and enemies, and different parts of
# the board are unlocked"). A level is WON when every enemy in it is defeated
# and every marble has reached the Finish; the player may give up on a level at
# any time with Y, which counts it as lost (three lost levels end the game).
# =============================================================================


class EnemyType:
    """The enemy ROSTER: each type is a way of combining a shape, effects and an
    enemy scorer (user request: "different types of enemies are embodied by
    different ways they are combined with shapes and effects").

    An enemy is not a thing of its own any more — it is a BLOCK whose scorer is
    one of ``Scorer.ENEMY_SCORERS`` (see ENEMY_PARTS below). That is what makes
    the behaviours divisible in the right way: the ones a player must not be able
    to strip off to cheese a hard enemy (eating marbles, shrugging off hits,
    running away) live in the SCORER, while movement that the board can supply —
    a drifter's sliding — is the ordinary GONDOLA effect, so a drifter is
    literally "rect + gondola + the plain foe scorer".
    """

    SLIME = 0    # a sitting target: rect, no effects, the plain foe scorer
    DRIFTER = 1  # slides along its lane: rect + gondola + the plain foe scorer
    COWARD = 2   # backs away from the marble: the coward scorer
    BEETLE = 3   # only a few hits land: the armoured scorer
    MAW = 4      # eats the marble that touches it: the muncher scorer

    ORDER = (SLIME, DRIFTER, COWARD, BEETLE, MAW)


# What each enemy type is MADE of: the same shape/effects/scorer every other
# block in the game is built from (see Block), plus the name and the line the
# info box reads out. A level's enemy spawns name a type; the game builds the
# block from these parts (see Game._place_level_enemies).
ENEMY_PARTS = {
    EnemyType.SLIME: {
        "shape": Shape.RECT, "effects": (), "scorer": Scorer.ENEMY,
        "name": "Slime",
        "description": "Sits still and takes whatever the marble deals it",
    },
    EnemyType.DRIFTER: {
        "shape": Shape.RECT, "effects": (Effect.GONDOLA,), "scorer": Scorer.ENEMY,
        "angle": 90,   # a lane along its row, like the cable car it is built from
        "name": "Drifter",
        "description": "Slides back and forth along its row",
    },
    EnemyType.COWARD: {
        "shape": Shape.RECT, "effects": (), "scorer": Scorer.COWARD,
        "name": "Coward",
        "description": "Flees from the nearest marble",
    },
    EnemyType.BEETLE: {
        "shape": Shape.RECT, "effects": (), "scorer": Scorer.ARMOURED,
        "name": "Beetle",
        "description": "Only a few hits land on it, so each one must count",
    },
    EnemyType.MAW: {
        "shape": Shape.RECT, "effects": (), "scorer": Scorer.MUNCHER,
        "name": "Maw",
        "description": "Swallows the marble that touches it",
    },
}


def enemy_parts(enemy_type):
    """The parts an enemy type is built from (see ENEMY_PARTS)."""
    return ENEMY_PARTS.get(enemy_type, ENEMY_PARTS[EnemyType.SLIME])


def enemy_scorer(enemy_type):
    """The enemy SCORER a type wears — the thing that makes it an enemy."""
    return enemy_parts(enemy_type)["scorer"]


def enemy_type_for(shape, effects, scorer):
    """The roster entry a set of parts IS, or the closest one.

    An enemy the PLAYER builds (a disassembled one put back together — see
    Game._place_block_at) comes back from its parts, so its type is whichever
    roster entry wears exactly those; a mixed-up build falls back to the entry
    that wears its scorer, which is what actually makes it an enemy.
    """
    effects = tuple(e for e in (effects or ()) if e != Effect.NONE)
    for enemy_type in EnemyType.ORDER:
        parts = enemy_parts(enemy_type)
        if (parts["scorer"] == scorer and parts["shape"] == shape
                and tuple(parts["effects"]) == effects):
            return enemy_type
    for enemy_type in EnemyType.ORDER:
        if enemy_parts(enemy_type)["scorer"] == scorer:
            return enemy_type
    return EnemyType.SLIME


ENEMY_NAMES = {enemy_type: parts["name"]
               for enemy_type, parts in ENEMY_PARTS.items()}

ENEMY_DESCRIPTIONS = {enemy_type: parts["description"]
                      for enemy_type, parts in ENEMY_PARTS.items()}

# How much of a LEVEL's health budget one enemy is worth, relative to the
# others, keyed by its SCORER: the scorer is what an enemy IS (see
# Scorer.ENEMY_SCORERS), so the plain foe — a Slime and a Drifter alike — soaks
# one share, and the behaviours that make an enemy harder to finish are worth
# more. A level's TOTAL health is what its run used to ask for as a score (see
# Level.enemy_health and Game._level_health_budget), so these shares only decide
# how that total is split between the enemies standing in it, whatever level
# they are on.
ENEMY_HP_SHARE = {
    Scorer.ENEMY: 250,
    Scorer.COWARD: 380,
    Scorer.ARMOURED: 240,
    Scorer.MUNCHER: 520,
}


def split_enemy_health(scorers, budget):
    """Split a level's health budget between its enemies: whole numbers, exact.

    ``scorers`` are the enemies' enemy SCORERS and ``budget`` is the damage the
    level asks for in total -- the score its run used to require before levels
    replaced the score target (user request: "make the sum of all enemies'
    health equal to the total required score that was originally there"). The
    split follows ENEMY_HP_SHARE, and the LAST hit of the share-out is what keeps
    the promise: the remainders are handed out one point at a time, largest
    remainder first, so the enemies always add up to the budget exactly rather
    than to "about" it. Every enemy gets at least 1 point, so a run whose target
    is 0 still puts a real (if feeble) obstacle on the board.
    """
    scorers = tuple(scorers)
    if not scorers:
        return ()
    budget = max(int(budget), len(scorers))
    weights = [ENEMY_HP_SHARE.get(scorer, ENEMY_HP_SHARE[Scorer.ENEMY])
               for scorer in scorers]
    total = sum(weights)
    health = [budget * weight // total for weight in weights]
    # Hand the rounding remainder to the enemies with the most left over, so no
    # point of the budget is lost to the floor division above.
    remainders = sorted(range(len(scorers)),
                        key=lambda index: (-(budget * weights[index] % total),
                                           index))
    for index in remainders[:budget - sum(health)]:
        health[index] += 1
    return tuple(health)

# How many hits an ARMOURED enemy can take at all (damage past the last one is
# ignored, so a huge single hit cannot carry through). It is part of the
# ARMOURED scorer: a player cannot take the limit off the enemy by disassembling
# it, because the limit IS the scorer (user request: "behaviors that are
# integral to an enemy's behavior ... should be incorporated into the enemy
# scorer").
ARMOURED_HITS = 3

# The colour each enemy type's tile is drawn in (see ui._draw_enemy). One per
# TYPE rather than per scorer, so a Slime and a Drifter read apart on the board
# even though they share the plain foe scorer.
ENEMY_COLORS = {
    EnemyType.SLIME: Scorer.COLORS[Scorer.ENEMY],
    EnemyType.DRIFTER: (188, 132, 72),
    EnemyType.COWARD: Scorer.COLORS[Scorer.COWARD],
    EnemyType.BEETLE: Scorer.COLORS[Scorer.ARMOURED],
    EnemyType.MAW: Scorer.COLORS[Scorer.MUNCHER],
}

# What each ENEMY scorer does to the marble that fights it. These are the rules
# that live in the SCORER rather than riding on the block as an effect, so no
# player can take them off a hard enemy (user request: "behaviors that are
# integral to an enemy's behavior ... should be incorporated into the enemy
# scorer"); the info box reads one out beside the enemy's health and its damage.
Scorer.ENEMY_RULES = {
    Scorer.ENEMY: "it is a plain foe: destroy it",
    Scorer.COWARD: "it backs away from the nearest marble",
    Scorer.ARMOURED: f"only {ARMOURED_HITS} hits land on it at all",
    Scorer.MUNCHER: "it eats the marble that touches it",
}



# The blocks a level may place as its own furniture, keyed by the marker a
# level's props use. A marker says only WHICH prop stands on a square; the shape,
# effect and angle are the same data every other block is built from (see
# Game._place_level_props). Accelerator angles follow Block's own convention:
# 0 pushes up, 90 right, 180 down, 270 left (the direction its arrow points).
PROP_PARTS = {
    "w": {"shape": Shape.RECT},                                    # plain wall
    "o": {"shape": Shape.RECT, "effects": (Effect.BOUNCY,)},        # bouncy
    "x": {"shape": Shape.RECT, "effects": (Effect.PHASE,)},         # phase
    "t": {"shape": Shape.RECT, "effects": (Effect.PISTON,)},        # piston
    "~": {"shape": Shape.RECT, "effects": (Effect.SLIPPERY,)},      # ice
    "g": {"shape": Shape.RECT, "effects": (Effect.GONDOLA,)},       # cable car
    "^": {"shape": Shape.RECT, "effects": (Effect.ACCELERATOR,), "angle": 0},
    ">": {"shape": Shape.RECT, "effects": (Effect.ACCELERATOR,), "angle": 90},
    "v": {"shape": Shape.RECT, "effects": (Effect.ACCELERATOR,), "angle": 180},
    "<": {"shape": Shape.RECT, "effects": (Effect.ACCELERATOR,), "angle": 270},
    "/": {"shape": Shape.SLOPE, "angle": 0},                        # ramp up-right
    "\\": {"shape": Shape.SLOPE, "angle": 90},                       # ramp up-left
    "-": {"shape": Shape.FLAT_LINE},                                # shelf
    "k": {"shape": Shape.KEY, "key_number": 1},                     # key
    "l": {"shape": Shape.LOCK, "key_number": 1},                    # its lock
}


# How many structures a level puts out every run (user request: "have 4
# structures each run instead of 1"). A level authors the KINDS that suit it and
# Level._plan_structures repeats them up to this many, so the board always holds
# four things worth a tool -- one more than the three energy a run is given,
# which is the choice the structures are there to pose.
STRUCTURES_PER_RUN = 4

# How many ENEMIES an ENDLESS wave rolls (see components.Mode / EndlessLevel):
# the least and the most a run can deal. Adventure levels author their own cast;
# an endless save has no level to author one, so the count is rolled between
# these bounds and every enemy's TYPE and SQUARE are rolled too. The wave gives
# up LEVEL_ENEMY_CUT of them like every authored level does (see _level_enemies).
#
# NOT USED FOR NOW: an endless wave deals no foes (user request: "in endless
# mode, remove enemies for now and just add up the score when all marbles reach
# the finish"), so nothing reads these bounds. They are kept, with the roll that
# uses them, for when the foes come back.
ENDLESS_ENEMY_COUNT = (2, 4)

# How many foes a level's cast gives up before a run is dealt it (user request:
# "remove 1 enemy from each level for both adventure and endless"). A level
# keeps at least one enemy, so the cut never leaves a run with nothing to fight;
# the author's list stays the design and this is the difficulty dial over it.
LEVEL_ENEMY_CUT = 1


def _level_enemies(enemies, cells=()):
    """A level's cast minus LEVEL_ENEMY_CUT foes, and never fewer than one.

    The cut takes the LAST foe standing on one of the level's own opened squares,
    so a foe the level BURIES in its wall — an enemy the player has to buy a
    Board Unit (or phase) to reach, which is a piece of the level's design, not
    filler — always survives it. A cast that is all buried (nothing opens around
    its foes) simply gives up its last one instead.
    """
    if LEVEL_ENEMY_CUT <= 0 or len(enemies) <= 1:
        return tuple(enemies)
    opened = set(cells)
    on_the_board = [index for index in reversed(range(len(enemies)))
                    if (enemies[index][1], enemies[index][2]) in opened]
    buried = [index for index in reversed(range(len(enemies)))
              if index not in on_the_board]
    # Never the last foe standing: a run needs something to fight.
    dropped = set((on_the_board + buried)[:min(LEVEL_ENEMY_CUT, len(enemies) - 1)])
    return tuple(foe for index, foe in enumerate(enemies) if index not in dropped)


class Level:
    """One level: its squares, the props on them, its enemies and structures.

    ``parts`` builds the level's own set of pre-unlocked board squares from
    (kind, dx, dy, width, height) rectangles offset from the CENTRE square of the
    board: "rect" adds squares, "hole" takes them away again. Every level opens
    about the same NUMBER of squares but in a different SHAPE -- a wide arena, a
    hole-punched field, two tiers joined by a neck, an hourglass shaft, a tower, a
    cross, two rooms and a corridor, a ring, corner rooms joined by thin
    corridors, detached islands -- so the board itself is what makes a level feel
    different.

    ``props`` are the blocks the level places for the player, ("^", dx, dy) etc
    (see PROP_PARTS): walls to bounce off, bouncers, accelerators to climb with,
    phase blocks, slopes, shelves, a key and its lock.

    ``enemies`` are (type, dx, dy) placements, where the type names one of the
    entries in ENEMY_PARTS: an enemy is a BLOCK built from that entry's shape,
    effects and enemy scorer (user request: "make enemies a scorer"). An enemy
    placed on a square the level does NOT open is BURIED: it is drawn inside the
    wall and can only be reached once the player buys that square (or phases into
    it), which is what makes those levels a decision about Board Units. Enemies
    placed at opposite ends of the board force the marble to be driven upwards
    with pistons and accelerators. What an enemy is WORTH in health is not stored
    here: a level's total health is the score its run used to require (see
    enemy_health), split between its enemies by the scorer each one wears.

    ``structures`` are the structure kinds the level puts out, and every level
    offers STRUCTURES_PER_RUN of them: the list repeats until it is four long, so
    a level that authors one pit hands out four pits and a level that authors
    pit/pool/mirror hands out those three plus a second pit.
    """

    # An authored level is never an endless one (see EndlessLevel below): the
    # game asks this rather than isinstance, so a save's mode is the only thing
    # that decides how a run is laid out.
    is_endless = False

    # The part of its own map each level fixes its START block in (user request:
    # "In adventure, make the start block be fixed in a different part of the
    # level map for each level"): a unit offset per axis, where -1 is the low
    # edge, 0 the middle and 1 the high edge of the level's footprint. The level
    # NUMBER picks the row, so consecutive levels really do begin in a different
    # corner, edge or middle (see Game._level_start_cell, which snaps the anchor
    # to the nearest square of the level's own map).
    START_ANCHORS: ClassVar[tuple] = (
        (-1, -1), (1, -1), (-1, 1), (1, 1),
        (0, -1), (0, 1), (-1, 0), (1, 0),
    )

    @property
    def start_offset(self):
        """Where this level fixes its START block (see START_ANCHORS)."""
        return self.START_ANCHORS[self.number % len(self.START_ANCHORS)]

    def __init__(self, number, name, parts, props, enemies, structures):
        self.number = number
        self.name = name
        self.parts = parts
        self.props = props
        # The structures this level puts on its own squares (user request: "add
        # structures as part of the level"): the shop deals nothing any more, so
        # a pit, a crystal pool or a mirror is a piece of the LEVEL, standing on
        # one of the squares the level opens and opened with a tool like any
        # other structure.
        self.authored_structures = tuple(structures)
        self.structures = self._plan_structures(structures)
        self.cells = self._cells(parts)
        # The cast as the level AUTHORED it, kept beside the one a run is dealt
        # (one foe fewer, see _level_enemies), so the difference is readable.
        self.authored_enemies = tuple(enemies)
        enemies = _level_enemies(enemies, self.cells)
        self.enemy_spawns = tuple(enemies)
        self.enemies = tuple(enemy_type for enemy_type, _, _ in enemies)
        self.structure_spawns = self._structure_spawns()

    @staticmethod
    def _plan_structures(values):
        """The structures a run of this level actually lays out.

        Every run gets STRUCTURES_PER_RUN of them (user request: "have 4
        structures each run instead of 1"), so the level's own kinds repeat until
        the board holds four: a pit level hands out four pits, a level that
        authored pit/pool/mirror hands out those three and a pit again.
        """
        values = tuple(values)
        if not values:
            return ()
        return tuple(values[index % len(values)]
                     for index in range(STRUCTURES_PER_RUN))

    @staticmethod
    def _cells(parts):
        """The squares a level's rectangles add and its holes take away."""
        cells = set()
        for kind, dx, dy, width, height in parts:
            for x in range(dx, dx + width):
                for y in range(dy, dy + height):
                    if kind == "rect":
                        cells.add((x, y))
                    else:
                        cells.discard((x, y))
        return frozenset(cells)

    @property
    def enemy_count(self):
        return len(self.enemies)

    def enemy_health(self, budget, scorers=None):
        """How much health each enemy of this level gets out of ``budget``.

        ``budget`` is the damage the whole level asks for -- the score its run
        used to require before levels replaced the score target -- so the
        enemies' health always adds up to it (see split_enemy_health). ``scorers``
        are the enemy scorers of the enemies actually placed, defaulting to the
        level's own cast: the split is by SCORER (see ENEMY_HP_SHARE), and the
        game passes what it placed, which is how a level whose square was already
        taken still spends its whole budget on the enemies that did make it onto
        the board.
        """
        if scorers is None:
            scorers = tuple(enemy_scorer(enemy_type)
                            for enemy_type in self.enemies)
        return split_enemy_health(scorers, budget)

    def _structure_spawns(self):
        """Where this level's structures stand: the squares nearest its START.

        User request: "Make structures that spawn in also centered around the
        start block." The level's free squares are read in RINGS around the
        square its Start block stands on (``_start_cell``) — nearest first,
        reading order only inside one ring — and each structure takes the next
        one, so four of them gather around the Start where the marble is
        released. (The plan used to SLICE the level's squares, which put one
        structure at the far end and spread the rest between, the way "spread
        through the level" asked before this.) The Start's own square is never a
        structure's: the block stands there. A square the level already uses for
        a prop or an enemy is passed over too: a structure must neither stand on
        the level's own furniture nor take an enemy's square (it is the LEVEL's
        thing, and the level's shape is what decides where its cast and its
        scenery go).
        """
        values = getattr(self, "structures", ())
        start_cell = self._start_cell()
        if start_cell is None or not values:
            return ()
        ax, ay = start_cell
        # A ring is the CHEBYSHEV distance, exactly as the seating the game does
        # at run time counts it (see Game._free_board_cell), so the squares fill
        # out as a solid block around the Start rather than a diamond.
        order = sorted(((cell for cell in self._free_plan_cells()
                        if cell != start_cell)),
                       key=lambda cell: (max(abs(cell[0] - ax),
                                             abs(cell[1] - ay)),
                                         cell[1], cell[0]))
        if not order:
            return ()
        return tuple((value, *order[index % len(order)])
                     for index, value in enumerate(values))

    def _free_plan_cells(self):
        """The level's own squares that are not its props' or its cast's."""
        cells = sorted(self.cells, key=lambda cell: (cell[1], cell[0]))
        busy = {(dx, dy) for _, dx, dy in self.enemy_spawns}
        busy |= {(dx, dy) for _, dx, dy in self.props}
        return [cell for cell in cells if cell not in busy] or cells

    def _start_cell(self):
        """The square of the level's own map its START block stands on.

        The nearest free square to ``_start_anchor`` by the MANHATTAN measure
        Game._level_start_cell uses (a square the level uses for a prop or an
        enemy is passed over). The plan keeps it clear so the block the marble is
        released from never has to move for a structure, and so the structures
        can gather in the rings around it (see _structure_spawns).
        """
        cells = self._free_plan_cells()
        if not cells:
            return None
        ax, ay = self._start_anchor()
        return min(cells, key=lambda cell: (abs(cell[0] - ax) + abs(cell[1] - ay),
                                            cell[1], cell[0]))

    def _start_anchor(self):
        """The point of the level's own footprint its Start block stands nearest.

        A level names an ANCHOR as a fraction of its footprint (see
        ``start_offset`` and START_ANCHORS); Game._level_start_cell puts the
        Start block on the nearest square of the level's map to it. The plan
        measures its structures from the same point, so they gather around the
        block the marble is released from — and this is one formula, read by
        both, rather than two that could drift apart.
        """
        xs = [x for x, _ in self.cells]
        ys = [y for _, y in self.cells]
        ux, uy = self.start_offset
        return (min(xs) + (max(xs) - min(xs)) * (ux + 1) / 2,
                min(ys) + (max(ys) - min(ys)) * (uy + 1) / 2)

    def is_buried(self, dx, dy):
        """True when the square is one the level does NOT open (an enemy in a wall)."""
        return (dx, dy) not in self.cells

    @property
    def size(self):
        """The level's footprint in squares (its bounding box)."""
        xs = [x for x, _ in self.cells]
        ys = [y for _, y in self.cells]
        return (max(xs) - min(xs) + 1, max(ys) - min(ys) + 1)

    def __repr__(self):  # pragma: no cover - debugging aid
        return f"Level({self.number}, {self.name!r})"


class EndlessLevel(Level):
    """One run of an ENDLESS save: no level, just a random wave on the board.

    User request: "Endless mode has no levels: unlocked board squares are the
    same and conserved across runs. all structures are random, and all enemies
    are random." So this level-shaped object carries none of adventure's authored
    furniture:

    * ``cells`` are the squares the player has ALREADY unlocked, as offsets from
      the board's centre. Laying the wave out therefore opens nothing new (see
      Game._open_level_region) and the board is exactly what it was last run —
      conserved, and growing only when the player buys a Board Unit;
    * ``props`` are empty: there is no level to bring walls, bouncers or a
      key/lock;
    * ``structure_spawns`` and ``enemy_spawns`` are ROLLED per run (see
      Game._roll_endless_plan): random kinds on random free squares of the
      unlocked board, four structures as STRUCTURES_PER_RUN says. ``enemy_spawns``
      is empty for now (user request: "in endless mode, remove enemies for now
      and just add up the score when all marbles reach the finish"), so an
      endless run is passed on its SCORE rather than by clearing a cast.

    Everything downstream — the tools that open a structure, the debt of
    enemies owed (zero, with no foe in the wave), the layout that keeps a
    reroll — reads this exactly as it reads an authored Level, which is why
    endless needs no second copy of any of it.
    """

    is_endless = True

    def __init__(self, number, cells, structures, enemies):
        self.number = number
        self.name = "Endless"
        self.parts = ()
        self.props = ()
        self.authored_structures = tuple(value for value, _, _ in structures)
        self.structures = self.authored_structures
        self.cells = frozenset(cells)
        # The wave's own plan: (value, dx, dy) per structure, (type, dx, dy) per
        # enemy, already placed by Game._roll_endless_plan. An endless wave deals
        # no foes for now (its plan's enemy list is empty), so this is normally
        # an empty tuple; the cast a wave does deal still goes through the same
        # LEVEL_ENEMY_CUT every authored level's does.
        self.structure_spawns = tuple(structures)
        enemies = _level_enemies(enemies, self.cells)
        self.enemy_spawns = tuple(enemies)
        self.enemies = tuple(enemy_type for enemy_type, _, _ in enemies)

    def __repr__(self):  # pragma: no cover - debugging aid
        return f"EndlessLevel(run {self.number})"


LEVELS = (
    # --- Slime Garden: the plain shapes -------------------------------------
    Level(1, "Slime Garden",
          (("rect", -4, -3, 9, 6),),
          (),
          ((EnemyType.SLIME, 0, 0),),
          (Structure.PIT, Structure.SPRING)),
    Level(2, "Slime Garden",
          (("rect", -5, -3, 10, 6), ("hole", -1, -1, 2, 2)),
          (("w", 0, -3), ("w", 0, 2)),
          ((EnemyType.DRIFTER, -3, 0), (EnemyType.SLIME, 2, 1)),
          (Structure.PIT, Structure.SHED, Structure.DICE_TOWER)),
    Level(3, "Slime Garden",
          (("rect", -4, -3, 8, 7),),
          (("o", -3, 2), ("o", 3, 2), ("o", 0, -3)),
          ((EnemyType.SLIME, 0, -2), (EnemyType.DRIFTER, 0, 2)),
          (Structure.PIT, Structure.CHEST)),
    # --- Crystal Shore: things separated ------------------------------------
    Level(4, "Crystal Shore",
          (("rect", -5, -4, 9, 3), ("rect", -4, 1, 9, 3), ("rect", -1, -1, 2, 1)),
          (("/", 0, -1), ("<", -4, 2), ("-", -4, -4), ("-", 3, -4)),
          ((EnemyType.DRIFTER, -2, -3), (EnemyType.SLIME, 1, 2)),
          (Structure.QUARRY, Structure.SURVEY_STONE)),
    Level(5, "Crystal Shore",
          (("rect", -5, -4, 10, 2), ("rect", -5, 2, 10, 2), ("rect", -1, -2, 2, 4)),
          (("o", -4, -4), ("o", 3, -4), ("o", -4, 3), ("o", 3, 3)),
          ((EnemyType.COWARD, 0, -4), (EnemyType.DRIFTER, 0, 3)),
          (Structure.SHRINE, Structure.WISHING_WELL)),
    Level(6, "Crystal Shore",
          (("rect", -4, -2, 9, 5), ("rect", 0, 4, 2, 2)),
          (("x", 0, 2),),
          ((EnemyType.SLIME, 0, 0), (EnemyType.SLIME, 0, 4)),
          (Structure.MIRROR, Structure.GOLEM, Structure.ORACLE)),
    # --- Mirror Halls: vertical play ---------------------------------------
    Level(7, "Mirror Halls",
          (("rect", -4, -4, 8, 3), ("rect", -4, 1, 8, 3),
           ("rect", -4, -1, 1, 2), ("rect", 3, -1, 1, 2)),
          (("^", -4, 2), ("^", 3, 2), ("g", -4, 0), ("-", -4, -4), ("-", 3, -4)),
          ((EnemyType.SLIME, 0, -3), (EnemyType.SLIME, -3, 2)),
          (Structure.MIRROR, Structure.VAULT, Structure.ANVIL)),
    Level(8, "Mirror Halls",
          (("rect", -2, -4, 4, 9), ("rect", -5, -1, 10, 3)),
          (("o", -5, 0), ("o", 4, 0)),
          ((EnemyType.SLIME, 0, -4), (EnemyType.DRIFTER, -4, 0),
           (EnemyType.BEETLE, 0, 4)),
          (Structure.MIRROR, Structure.LIBRARY, Structure.CHEST)),
    Level(9, "Mirror Halls",
          (("rect", -5, -2, 4, 5), ("rect", -1, -1, 4, 2), ("rect", 3, -2, 4, 5)),
          (("x", 0, -1), ("/", -5, -2), ("/", 6, -2)),
          ((EnemyType.COWARD, -4, 0), (EnemyType.BEETLE, 0, 0),
           (EnemyType.SLIME, 4, 0)),
          (Structure.MIRROR, Structure.PIT, Structure.GOLEM,
           Structure.BELLOWS)),
    # --- Deep Pits: holes and buried things --------------------------------
    Level(10, "Deep Pits",
          (("rect", -5, -3, 10, 6), ("hole", -3, -1, 2, 2), ("hole", 1, -1, 2, 2)),
          (("o", -5, 2), ("o", 4, 2)),
          ((EnemyType.DRIFTER, 0, -3), (EnemyType.SLIME, 5, -3)),
          (Structure.PIT, Structure.MINT, Structure.SPRING)),
    Level(11, "Deep Pits",
          (("rect", -5, -4, 2, 9), ("rect", -3, -1, 7, 2), ("rect", 3, -4, 2, 9)),
          (("\\", -5, 0), ("/", 4, 0)),
          ((EnemyType.SLIME, -5, -4), (EnemyType.MAW, 0, 0),
           (EnemyType.SLIME, 4, 4)),
          (Structure.PIT, Structure.QUARRY, Structure.SINKHOLE)),
    Level(12, "Deep Pits",
          (("rect", -5, -2, 5, 5), ("rect", 1, -2, 5, 5)),
          (("-", -4, 2), ("-", 4, 2)),
          ((EnemyType.MAW, 0, 0), (EnemyType.SLIME, -3, 0),
           (EnemyType.BEETLE, 3, 0), (EnemyType.MAW, 5, 3)),
          (Structure.PIT, Structure.GOLEM, Structure.DICE_TOWER)),
    # --- The Cold Field: ice, shelves, stairs -------------------------------
    Level(13, "The Cold Field",
          (("rect", -5, -2, 11, 5), ("hole", -4, -2, 2, 2), ("hole", 2, 1, 2, 2)),
          (("~", -3, 2), ("~", -2, 2), ("~", -1, 2), ("~", 1, 2),
           ("-", -5, 0), ("-", 5, 0)),
          ((EnemyType.COWARD, -4, 0), (EnemyType.BEETLE, 0, 0),
           (EnemyType.SLIME, 4, 2)),
          (Structure.MIRROR, Structure.SURVEY_STONE)),
    Level(14, "The Cold Field",
          (("rect", -5, 2, 10, 2), ("rect", -5, 0, 4, 2), ("rect", -2, -2, 4, 2),
           ("rect", 1, -4, 4, 2), ("rect", 4, -2, 2, 4)),
          (("/", -5, 0), ("/", -2, -2), ("/", 1, -4), ("~", 1, 2), ("~", 3, 2)),
          ((EnemyType.SLIME, 3, -4), (EnemyType.DRIFTER, -3, 2)),
          (Structure.WORKBENCH, Structure.BELLOWS)),
    Level(15, "The Cold Field",
          (("rect", -5, -4, 10, 8), ("hole", -3, -2, 6, 4)),
          (("~", -2, -4), ("~", 2, -4), ("~", -2, 3), ("~", 2, 3)),
          ((EnemyType.DRIFTER, -4, 0), (EnemyType.BEETLE, 0, -4),
           (EnemyType.COWARD, 4, 0)),
          (Structure.MIRROR, Structure.RIFT, Structure.WISHING_WELL)),
    # --- Hollow Spire: tall things -----------------------------------------
    Level(16, "Hollow Spire",
          (("rect", -2, -5, 5, 11),),
          (("-", -2, -3), ("-", 2, -1), ("-", -2, 1), ("-", 2, 3), ("^", 0, 4)),
          ((EnemyType.SLIME, 0, -5), (EnemyType.BEETLE, 0, 0),
           (EnemyType.MAW, 0, 5)),
          (Structure.PIT, Structure.MIRROR, Structure.GOLEM,
           Structure.ANVIL)),
    Level(17, "Hollow Spire",
          (("rect", -5, -4, 3, 3), ("rect", 3, -4, 3, 3),
           ("rect", -5, 2, 3, 3), ("rect", 3, 2, 3, 3),
           ("rect", 0, -3, 1, 1), ("rect", -2, -3, 5, 1), ("rect", 0, 3, 1, 1),
           ("rect", -2, 3, 5, 1), ("rect", 0, 0, 1, 1)),
          (("o", -4, -2), ("o", 4, -2), ("o", -4, 2), ("o", 4, 2)),
          ((EnemyType.BEETLE, -4, -4), (EnemyType.DRIFTER, 4, -4),
           (EnemyType.COWARD, -4, 3), (EnemyType.SLIME, 4, 3),
           (EnemyType.MAW, 0, 0)),
          (Structure.PIT, Structure.SHED, Structure.SHOP)),
    Level(18, "Hollow Spire",
          (("rect", -4, -3, 9, 6), ("hole", -2, -1, 2, 2)),
          (("k", -4, -3), ("l", 0, 1)),
          ((EnemyType.MAW, 0, 2), (EnemyType.DRIFTER, -3, 0)),
          (Structure.PIT, Structure.MIRROR, Structure.GOLEM, Structure.QUARRY)),
    # --- Glass Cathedral: naves, columns, rings ----------------------------
    Level(19, "Glass Cathedral",
          (("rect", -5, 1, 10, 3), ("rect", -5, -4, 10, 2),
           ("rect", -4, -2, 1, 3), ("rect", 3, -2, 1, 3)),
          (("o", -5, -4), ("o", 4, -4), ("^", -4, 2), ("^", 3, 2)),
          ((EnemyType.BEETLE, -4, -4), (EnemyType.DRIFTER, 0, 1),
           (EnemyType.SLIME, 4, 2)),
          (Structure.MIRROR, Structure.CHEST, Structure.SINKHOLE)),
    Level(20, "Glass Cathedral",
          (("rect", -5, -2, 5, 5), ("rect", 1, -3, 3, 3), ("rect", 0, 3, 3, 3),
           ("rect", 4, 1, 2, 2)),
          (("x", -3, 0), ("x", 2, -3), ("x", 1, 3), ("v", 4, 1)),
          ((EnemyType.SLIME, -4, 0), (EnemyType.BEETLE, 2, -2),
           (EnemyType.COWARD, 1, 4)),
          (Structure.MIRROR, Structure.SHRINE, Structure.VAULT,
           Structure.ORACLE)),
    Level(21, "Glass Cathedral",
          (("rect", -5, -4, 10, 2), ("rect", -5, -2, 2, 6), ("rect", 3, -2, 2, 6),
           ("rect", -1, 4, 4, 1)),
          (("^", -4, -1), ("^", 4, 2)),
          ((EnemyType.SLIME, 0, -4), (EnemyType.DRIFTER, -4, 0),
           (EnemyType.COWARD, 4, 1), (EnemyType.BEETLE, 0, 4)),
          (Structure.PIT, Structure.MIRROR, Structure.GOLEM,
           Structure.BELLOWS)),
    # --- The Last Marble: the big finishes ---------------------------------
    Level(22, "The Last Marble",
          (("rect", -5, -2, 11, 5),),
          (("w", -3, -2), ("w", 3, -2), ("w", -3, 2), ("w", 3, 2),
           ("o", -5, 0), ("o", 5, 0)),
          ((EnemyType.BEETLE, -4, 0), (EnemyType.COWARD, 4, 0),
           (EnemyType.DRIFTER, 0, -2), (EnemyType.SLIME, 0, 2),
           (EnemyType.MAW, 0, 0)),
          (Structure.PIT, Structure.MIRROR, Structure.GOLEM)),
    Level(23, "The Last Marble",
          (("rect", -4, -4, 8, 3), ("rect", -4, 2, 8, 3), ("rect", -1, -1, 2, 3)),
          (("^", -3, 2), ("^", 2, 2), (">", -4, 3), ("t", 0, 1)),
          ((EnemyType.BEETLE, -3, -3), (EnemyType.DRIFTER, 2, -3),
           (EnemyType.MAW, 0, 3)),
          (Structure.MIRROR, Structure.GOLEM, Structure.LIBRARY)),
    Level(24, "The Last Marble",
          (("rect", -5, -2, 10, 5), ("rect", -2, -5, 2, 2), ("rect", 2, 4, 2, 2)),
          (("o", -5, -2), ("o", 4, 1), ("^", 0, 2), ("x", -5, 2)),
          ((EnemyType.MAW, 0, 0), (EnemyType.BEETLE, -4, -2),
           (EnemyType.BEETLE, 4, 2), (EnemyType.COWARD, -4, 2),
           (EnemyType.COWARD, 4, -2), (EnemyType.SLIME, -2, -5),
           (EnemyType.SLIME, 2, 4), (EnemyType.DRIFTER, 0, -2)),
          (Structure.PIT, Structure.MIRROR,
           Structure.GOLEM, Structure.QUARRY, Structure.SHRINE,
           Structure.VAULT, Structure.WORKBENCH,
           Structure.LIBRARY, Structure.MINT,
           Structure.RIFT, Structure.SHED, Structure.SHOP,
           Structure.SPRING, Structure.DICE_TOWER, Structure.CHEST,
           Structure.SURVEY_STONE, Structure.WISHING_WELL,
           Structure.SINKHOLE, Structure.ORACLE, Structure.ANVIL,
           Structure.BELLOWS)),
)


def level_for(run_number):
    """The Level a run of the game plays (run 0 is level 1; the last level repeats)."""
    index = min(max(int(run_number), 0), len(LEVELS) - 1)
    return LEVELS[index]


# --- WHEN an item's behaviour fires ------------------------------------------
# User request: "organize an item's functionality by when it triggers: blocks are
# triggered on 'collision', actions and tools are triggered on 'use', etc. in each
# item's info box, format them in the following way: ([trigger] -> [effect]). for
# example, flashlight would be (use -> reveal). concrete would be (start -> +30
# chips)."
#
# So every item's functionality is read as a PAIR: the trigger says WHEN, and the
# effect says WHAT. The trigger is a property of the KIND (a block can only fire
# when something touches it, a tool can only fire when it is used), which is what
# makes the scheme the same everywhere; the effect is the item's own short rule,
# built from its own tables — a tool's verbs, a passive's payoff, a card's text
# without its timing clause — so the pair can never say something the item does
# not do (see Trigger.effect).
TRIGGER_ROW_LABEL = "Triggers"


class Trigger:
    """WHEN an item acts, and WHAT it does when it does — one pair per item.

    The five triggers, and which kinds wear them:

    * COLLISION — a block, a loose part and a MARBLE: the marble touching the
      block is the only thing that can make one pay (see Game._score_off);
    * USE — an action, a tool, a PACK and a STRUCTURE: nothing happens until the
      player presses S on it (a structure is the thing a use opens);
    * START — a passive item (the Concrete) and a whole card whose row says
      "start": it pays when a run begins (see Game._apply_passive_items);
    * END — a whole card whose row says "end", and a Spirit token that settles
      with the run's xMult: it pays when a run ends;
    * BREAK — a whole card that pays on a fragile block of yours shattering;
    * DRAWN — a whole card that pays the moment a draw deals it (see
      Card.DRAWN): Compulsive Gambler, which hands over its Reroll cards there
      and then;
    * STRUCK — a structure the MARBLE opens rather than a tool (see
      Structure.MARBLE_OPENS): the bellows, which takes three blows of a marble;
    * ALWAYS — any other whole card: it is on the whole time you own it.

    The pair is printed as "(trigger -> effect)" — a flashlight is "(use ->
    reveal)", a Concrete "(start -> +30 chips)" — and the info box leads with it
    (see Game._describe_item). The words are lowercase like the keyword
    vocabulary they sit next to (see Keyword).
    """
    START = 0
    COLLISION = 1
    USE = 2
    END = 3
    BREAK = 4
    ALWAYS = 5
    DRAWN = 6
    # A door the MARBLE opens (see Structure.MARBLE_OPENS): the one trigger that
    # is neither a use nor a collision, because the thing struck is furniture
    # rather than a block. Nothing else wears it.
    STRUCK = 7

    NAMES: ClassVar[dict[int, str]] = {
        START: "start", COLLISION: "collision", USE: "use",
        END: "end", BREAK: "break", ALWAYS: "always", DRAWN: "drawn",
        STRUCK: "struck",
    }
    DESCRIPTIONS: ClassVar[dict[int, str]] = {
        START: "Fires when a level starts",
        COLLISION: "Fires when the marble collides with the block",
        USE: "Fires when the item is used (S)",
        END: "Fires when a level ends",
        BREAK: "Fires when one of your fragile blocks breaks",
        ALWAYS: "Always on while you own it",
        DRAWN: "Fires when a draw deals the card",
        STRUCK: "Fires when the marble strikes the structure",
    }
    ORDER: ClassVar[list[int]] = [START, COLLISION, USE, END, BREAK, DRAWN,
                                  ALWAYS, STRUCK]

    @classmethod
    def name(cls, trigger):
        return cls.NAMES.get(trigger, "use")

    @classmethod
    def description(cls, trigger):
        return cls.DESCRIPTIONS.get(trigger, "")

    @classmethod
    def of(cls, item):
        """Which trigger an ITEM wears, or None for something that is not one.

        Read from the item's KIND first — a block cannot fire on use and a tool
        cannot fire on collision — and from the card's own row when the kind
        allows several (a whole card is START, END, BREAK, DRAWN or ALWAYS, see
        Card.NAMED, Card.DRAWN and match_group_trigger). A resource option, a
        readout and an enemy are not the player's items and have no pair.
        """
        if item is None:
            return None
        kind = getattr(item, "kind", None)
        if kind is None and hasattr(item, "rect") and hasattr(item, "shape"):
            kind = "block"      # a block standing on the board carries no kind
        if (kind == "block" or kind == "marble"
                or kind in (Component.SHAPE, Component.EFFECT, Component.SCORER)):
            # A block's one trigger is the marble touching it (see
            # Game._score_off). The exception is the START block, which is where
            # the marble is released FROM: its own trigger is the run starting,
            # and no collision ever makes it pay.
            if getattr(item, "scorer", None) == Scorer.START:
                return cls.START
            return cls.COLLISION
        if kind in ("action", "tool", "pack", "structure"):
            if kind == "structure" and Structure.marble_strikes(
                    getattr(item, "value", None)):
                # A door the marble opens is STRUCK rather than used: it is the
                # one pair in the game whose trigger is the physics loop (see
                # Structure.MARBLE_OPENS).
                return cls.STRUCK
            return cls.USE
        if kind == "passive":
            return cls.START
        if kind == "modifier":
            # A graft is USED, like the tool it behaves as: nothing happens until
            # the player presses S on it with a target (see Ability.ENCHANT).
            return cls.USE
        if kind == "token":
            return cls.END if getattr(item, "fires_at_end", False) else cls.START
        if kind == "card":
            value = getattr(item, "value", None)
            if value in Card.DRAWN:
                return cls.DRAWN
            phase = (Card.NAMED.get(value) or (None,))[0]
            if phase == "start":
                return cls.START
            if phase == "end":
                return cls.END
            if phase is not None:
                return cls.BREAK
            if match_group_card_meta(value) is not None:
                return cls.COLLISION
            return cls.ALWAYS
        return None

    @classmethod
    def effect(cls, item):
        """WHAT the item does when it fires, as one short clause.

        Built from the item's own tables, never written twice: a tool says its
        verbs ("reveal"), a passive says the payoff its row pays ("+30 chips"),
        a block says what its scorer pays and which effects it carries, a whole
        card says its own text without the timing clause (that half is the
        trigger), and a structure says what it hands over.
        """
        kind = getattr(item, "kind", None)
        if kind is None and hasattr(item, "rect") and hasattr(item, "shape"):
            kind = "block"
        if kind in ("block", Component.SHAPE, Component.EFFECT, Component.SCORER):
            return _block_effect(item, kind)
        if kind == "marble":
            return MarbleType.effect(item.value)
        if kind == "action":
            # The pair states what THIS copy does, so it reads the version and
            # the magnitude the item is holding: a v2 Death sells for 6x, and a
            # golem-folded Lantern draws as many items as it really draws (see
            # Action.description).
            return _sentence_case(
                _without_version_clause(Action.description(
                    item.value, getattr(item, "version", 1),
                    getattr(item, "amount", 0))))
        if kind == "tool":
            return _tool_effect(item)
        if kind == "passive":
            return _passive_effect(item)
        if kind == "modifier":
            # "(use -> +30 chips at the start of every run)": the pair reads the
            # graft itself, at the stacks this one pours (see Modifier.graft_text).
            return _sentence_case(
                Modifier.graft_text(item.value,
                                    max(1, int(getattr(item, "amount", 1) or 1))))
        if kind == "token":
            block = item.block
            return _scorer_effect(block.scorer, block.scorer_amount, item=block)
        if kind == "structure":
            return _structure_effect(item.value)
        if kind == "pack":
            return (f"{Pack.options(item.size)} options, "
                    f"keep {Pack.keep(item.size)}")
        if kind == "card":
            return _card_effect(item)
        return ""

    @classmethod
    def line(cls, item):
        """The item's pair, as the info box prints it: "(use -> reveal)".

        None for something that is not an item (a readout, a resource option) —
        the box then shows no pair at all.
        """
        trigger = cls.of(item)
        effect = cls.effect(item)
        if trigger is None or not effect:
            return None
        return f"({cls.name(trigger)} -> {effect})"


def _sentence_case(text):
    """Drop the capital off a sentence that now sits inside "(use -> ...)".

    The pair reads as one phrase, so the effect half is lowercase unless its
    first word is a NAME: "Triples the resource points" becomes "triples the
    resource points", "A marble's blow" becomes "a marble's blow", while a first
    word with inner capitals (or none at all) is left alone.
    """
    match = re.match(r"[A-Za-z][A-Za-z'-]*", text)
    if match is None:
        return text
    word = match.group(0)
    if word[0].isupper() and (not word[1:] or word[1:].islower()):
        return text[0].lower() + text[1:]
    return text


def _without_version_clause(text, keep_period=False):
    """An action's text without its "(v2: ...)" tail — the rule it always has.

    The pair states what the item DOES, once, and the box's own Version row says
    which version the copy in hand is (see Game._describe_item_parts), so the
    pair must not read as two rules at once. ``keep_period`` leaves the sentence
    its own full stop, which the info box's own line wants and the pair inside
    "(use -> ...)" does not.
    """
    marker = text.find(" (v2:")
    if marker != -1:
        end = text.find(")", marker)
        if end != -1:
            text = text[:marker] + text[end + 1:]
    return text.rstrip(" ") if keep_period else text.rstrip(". ")


def _scorer_effect(scorer, amount=0, item=None):
    """What one scoring touch of this scorer pays: "+30 chips", "x2 mult", ...

    ``item`` is the block (or part) being described, when there is one: a scorer
    that carries more numbers than its amount reads the ITEM's (see
    scorer_number), so a negative block's (collision -> ...) pair states the
    numbers it really pays.
    """
    if scorer in (None, Scorer.NONE):
        return ""
    if scorer == Scorer.START:
        return "launches the marble"
    if scorer == Scorer.FINISH:
        return "finishes the roll"
    if scorer == Scorer.CHIPS_ADD:
        return f"{signed_amount(amount)} chips"
    if scorer == Scorer.MULT_ADD:
        return f"{signed_amount(amount)} mult"
    if scorer == Scorer.MULT_MUL:
        return f"x{amount:g} mult"
    return _generic_effect_phrase(scorer, amount, item=item)


# The effects whose half of the (trigger -> effect) pair is a VERB rather than
# their own name: a Mime block says what it copies, because "(collision -> mime)"
# tells the player nothing (see Trigger.effect).
_EFFECT_PAIR_PHRASES = {Effect.MIME: "draws a block",
                        Effect.YEETUS: "chases the marble"}


def _block_effect(item, kind):
    """A block's (or a loose part's) effect: its scorer, then its effects."""
    if kind in (Component.SHAPE, Component.EFFECT, Component.SCORER):
        # A LOOSE part is not a block yet: it says what it adds to one.
        value = getattr(item, "value", None)
        if kind == Component.EFFECT:
            phrase = _EFFECT_PAIR_PHRASES.get(value)
            return phrase or Effect.name(value).lower()
        if kind == Component.SCORER:
            return _scorer_effect(value, getattr(item, "amount", 0),
                                  item=item) or Scorer.name(value)
        return f"{Shape.name(value)} shape"
    parts = []
    scorer = getattr(item, "scorer", None)
    amount = getattr(item, "scorer_amount",
                     getattr(item, "amount", 0))
    phrase = _scorer_effect(scorer, amount, item=item)
    if phrase:
        parts.append(phrase)
    for effect in getattr(item, "effects", None) or ():
        name = Effect.name(effect)
        if name and effect != Effect.NONE:
            parts.append(_EFFECT_PAIR_PHRASES.get(effect, name.lower()))
    return ", ".join(parts) or "nothing"


def _tool_effect(item):
    """A tool's effect: the verbs it opens with, or what it pours."""
    verbs = Tool.verbs(item.value)
    if verbs:
        return ", ".join(Verb.name(verb) for verb in verbs)
    pour = Tool.modifies(item.value)
    if pour is not None:
        modifier, stacks = pour
        target = ("a card" if Tool.modify_target(item.value) == "card"
                  else "one of your own items")
        return f"{stacks:g} {Modifier.name(modifier)} on {target}"
    return "nothing"


def _passive_effect(item):
    """A passive's effect: the payoff its row pays, at the amount it carries."""
    payoff = Passive.PAYOFFS.get(item.value)
    if payoff is None:
        return ""
    scorer, _magnitude = payoff
    amount = getattr(item, "amount", Passive.amount(item.value))
    return _scorer_effect(scorer, amount)


def _structure_effect(value):
    """A structure's effect: what opening it hands over, per verb.

    A door the MARBLE opens says so in its own words (it answers no verb), and
    every other one is read from ``Structure.reward_name`` so a reward that is
    not an item — cash, Board Units, a marble pack — reads as what it is rather
    than as the number the table stores.
    """
    strikes = Structure.marble_strikes(value)
    if strikes:
        kind, result_value = Structure.marble_result(value)
        return (f"{Structure.reward_name(kind, result_value)} in "
                f"{strikes} marble strikes on one roll")
    handed = []
    for verb in Structure.verbs(value):
        result = Structure.result(value, verb)
        if result is None:
            continue
        kind, result_value = result
        if kind == "merge":
            text = f"combine {Structure.merge_count(value)} of an item"
        elif kind == "trade":
            text = f"a {Pack.name(result_value)} for one of yours"
        elif kind == "gild":
            text = "a tier up"
        else:
            text = Structure.reward_name(kind, result_value)
        if text not in handed:
            handed.append(text)
    return " or ".join(handed) or "nothing"


_NEXT_ITEM_UID = 1


def item_uid(item):
    """A unique id for ONE COPY of an item, made the first time it is asked for.

    Needed wherever a card has to remember another by IDENTITY rather than by
    kind: the DeepSeek may only make the same card cheaper once, however many
    times it is reused, while three DeepSeek cards may each do it once (user
    request: "a single DeepSeek card can only be used once on the same target
    card, but multiple copies of this card can be used on the same target
    card"). Two DeepSeeks and two Jokers are equal by kind and different by copy,
    which is exactly what an id is for. It rides through a save with the item (see
    save_system._serialize_item / claim_item_uid), so a loaded game keeps the
    links it had. A COPY of an item starts with no id of its own (see
    items.owned_copy).
    """
    global _NEXT_ITEM_UID
    uid = getattr(item, "uid", None)
    if uid is None:
        uid = _NEXT_ITEM_UID
        _NEXT_ITEM_UID += 1
        item.uid = uid
    return uid


def claim_item_uid(item, uid):
    """Give a restored item back the id it was saved with.

    The counter is moved past it, so no item made later in this session can ever
    be handed a number another item in the save is already using.
    """
    global _NEXT_ITEM_UID
    item.uid = int(uid)
    if item.uid >= _NEXT_ITEM_UID:
        _NEXT_ITEM_UID = item.uid + 1
    return item.uid


def can_be_reusable(item):
    """True when ``item`` is allowed to carry the Reusable modifier.

    User request: "make all current items not able to make 0-energy items
    reusable." A FREE action or tool that could be reused would cost the run
    nothing at all — use it for ever, free — so nothing in the game may put
    Modifier.REUSABLE on one: the Lacquer refuses it (see
    Game._action_lacquer), the Reusable graft refuses it (see
    Modifier.can_apply), and this is also the rule Keyword.survives and
    Keyword.of ask, so an item that somehow carries the modifier anyway (a save
    written before this rule, a hand-built item) neither survives its use nor
    claims the word.

    "Free" is what a USE really costs, discounts included (see
    item_energy_cost): an item DeepSeek has made free is free. An item with no
    price at all — a whole card, a passive item, a block that is not used — is
    not something the modifier can be poured onto in the first place (see
    Modifier.APPLIES_TO), so only a priced action or tool answers True.
    """
    return item_energy_cost(item) > 0


def has_magnitude(item):
    """True when ``item`` carries a nonzero magnitude that modifiers can move.

    User request: "Make items without a magnitude unable to be golden, diamond,
    or negative unless otherwise specified." A shape, a plain pack, a structure
    or a card that pays nothing has no number to double or turn round, so the
    tier and curse doors refuse it. A resource option is included because its
    rolled amount and points are what it pays with.
    """
    if item is None:
        return False
    kind = getattr(item, "kind", None)
    if kind in ("resource", "marble", "modifier"):
        return bool(getattr(item, "amount", 0) or getattr(item, "points", 0))
    for slot in item_magnitude_slots(item):
        if item_magnitude(item, slot.key):
            return True
    return bool(getattr(item, "amount", 0) or getattr(item, "points", 0))


def can_take_quality_or_curse(item):
    """True when a golden/diamond/negative modifier may mark ``item``.

    Packs and structures are the one broad exception (user request: "make packs
    and structures able to be negative, golden, and diamond"), and Cleansweep,
    Toad juice and Lacquer are the other (user request: their golden, negative
    and diamond versions carry extra free uses). Everything else needs a
    magnitude of its own.
    """
    if item is None:
        return False
    kind = getattr(item, "kind", None)
    if kind in ("pack", "structure"):
        return True
    if kind == "action" and getattr(item, "value", None) in (
            Action.FREE_USE_MODIFIER_ACTIONS):
        return True
    return has_magnitude(item)


def rolls_negative_without_magnitude(item):
    """True for the actions whose NEGATIVE version is a special free use."""
    return (getattr(item, "kind", None) == "action"
            and getattr(item, "value", None) in Action.FREE_USE_MODIFIER_ACTIONS)


def can_be_used(item):
    """True when the player can ever use ``item`` (it is not `unplayable`).

    User request: "when a card creates another item, that item should be on the
    board unless stated otherwise. For example, when I use the 'pickaxe' card on
    a structure, it should create a spark on the board that I can use
    immediately." So an item another card MAKES for the player lands on the
    board (see Game._make_tool_leftovers), where it is a click and an S away —
    except the by-product that can NEVER be used, a lump of Dirt, which would
    only take a board square away from something real. The word is the item's
    own (`Keyword.UNPLAYABLE`), the same one its tile shows, so nothing falls out
    of step with what the sidebar says.
    """
    return Keyword.UNPLAYABLE not in Keyword.of(item)


# The items whose own use destroys ANOTHER item for good: Toad juice swallows
# whatever it is aimed at, a Stormcloud tears random structures down (its v2
# tears nothing), and a block wearing WASTEFUL throws the item selected beside
# it away. DESTROYING is neither SELLING (see Game._sell_selected_item, which
# pays cash) nor being spent (a tool goes back to the deck), which is why it is
# the one fate the game used to pay nothing for — now what is destroyed leaves a
# random pack behind, centred on the Start block (see
# Game._pack_from_destruction), and every one of these says so in its info box
# (user request: "If an item is destroyed (which is different from being sold)
# then create a pack, centered around the start block like drawn items and
# structures" and "for all items that can destroy other items, add this to their
# info pop-ups").
DESTROYING_ACTIONS: frozenset = frozenset({Action.TOAD_JUICE, Action.STORMCLOUD})
DESTROYING_EFFECTS: frozenset = frozenset({Effect.WASTEFUL})


def destroys_other_items(item):
    """True when USING ``item`` destroys another item of the player's for good.

    Read by the one door that pays for a destruction (see
    Game._pack_from_destruction) and by the info box that promises it (see
    Game._destroy_rows), so a tile can never say it destroys something and then
    quietly pay nothing. ``item`` is one of the player's own: the two actions
    that name a victim (DESTROYING_ACTIONS) or a block wearing one of the
    DESTROYING_EFFECTS. A loose effect COMPONENT is neither — it is a part
    waiting to be assembled, and it destroys nothing on its own.
    """
    kind = getattr(item, "kind", None)
    if kind == "action":
        value = getattr(item, "value", None)
        if value not in DESTROYING_ACTIONS:
            return False
        # The Stormcloud's v2 is the one version that destroys nothing (user
        # request: "for the v2 upgrade of the action 'stormcloud', make it
        # instead not destroy a structure when used"), so its box must not
        # promise a pack for a structure it leaves standing either.
        return not (value == Action.STORMCLOUD and int(getattr(item, "version", 1) or 1) >= 2)
    return any(effect in DESTROYING_EFFECTS
               for effect in (getattr(item, "effects", None) or ()))


def item_energy_cost(item):
    """What one USE of ``item`` costs from the run's energy, discounts included.

    The one place a catalogue price (Action.ENERGY / Tool.ENERGY /
    Ability.ENERGY) meets the DISCOUNT the item carries (see Modifier.DISCOUNT
    and Game._action_deepseek), so the info box's energy badge, the "out of
    energy" refusal and the spend that follows it can never disagree — user
    request: "make target card cost 1 less energy". Nothing ever costs less than
    nothing, so a discount deeper than the price makes a card FREE rather than
    paying the player.

    An item with no price at all (a whole card, a block that is not used with S,
    a part) answers 0.
    """
    kind = getattr(item, "kind", None)
    if kind == "action":
        cost = Action.energy(getattr(item, "value", None))
    elif kind == "tool":
        cost = Tool.energy(getattr(item, "value", None))
    elif kind == "block":
        cost = Ability.energy(Ability.of(item))
    else:
        cost = 0
    return max(0, cost - Modifier.stacks(item, Modifier.DISCOUNT))


def _card_effect(item):
    """A whole card's effect: its own text with the timing clause taken out.

    The timing is the first half of the pair (see Trigger.of), so the pair says
    each half once: a Joker's "Adds 4 mult at the start of the run" reads "(start
    -> Adds 4 mult)", and a match-group card's "... when the marble collides
    with a Pipe block" reads "(collision -> Gives +45 chips)". The text comes
    from the same door the card's own row uses (card_description), so the two can
    never drift apart.
    """
    value = getattr(item, "value", None)
    text = card_description(value, getattr(item, "amount", 0),
                            magnitudes=item_magnitude_values(item),
                            item=item)
    meta = match_group_card_meta(value)
    if meta is not None:
        trigger = match_group_trigger(meta[0])
        text = text.replace(f", {trigger}", "").replace(f" {trigger}", "")
    else:
        for clause in (" at the start of the level", " at the end of the level",
                       " at the start of every level",
                       " at the end of every level",
                       " when this card is drawn"):
            # The clause can sit mid-sentence with its own commas ("Adds, at the
            # end of the run, 0.5 mult") or at the end ("Adds 4 mult at the start
            # of the run."), so both shapes are taken out.
            text = text.replace("," + clause + ",", " ")
            text = text.removesuffix(clause + ".")
            text = text.replace(clause + ",", ",").replace(clause, "")
        text = text.replace(", ,", ",").replace(",,", ",").replace("  ", " ")
    return _sentence_case(text.rstrip(". "))


# ---------------------------------------------------------------------------
# ITEM MAGNITUDE TABLES
# ---------------------------------------------------------------------------
# User request: "Give all cards and scorers a magnitude. All quantities of a
# card/scorer that can be changed without affecting the functionality of that
# item should be converted into a magnitude. The item can have multiple numbers
# that are magnitudes. Make the 'strength' and 'cleansing' cards affect these
# magnitudes. The magnitudes of effects should also be affected by strength and
# cleansing."
#
# So every WHOLE CARD declares the numbers it pays with, here, once, reading
# them from MAGNITUDES (never typed twice). A copy carries its own values (see
# items.Modifiable._magnitudes) so two copies can differ, and the magnifier
# cards scale every slot an item declares (see Game.scale_item_magnitudes).
#
# A slot is NOT a rule. What a card costs, what it targets and how many uses it
# has are structure, not magnitude: a Strength that made a card cheaper would
# change what the card IS. What it PAYS — chips, mult, xMult, cash, draws,
# energy, a cap, a count — is magnitude.
Card.MAGNITUDES = {}

# The measured whole cards: one RATIO, the number magnitude_payoff scales (see
# MAGNITUDES.CARD_RATIOS). A Joker's ratio of 1.0 is +4 mult; strengthened to
# 1.5 it is +6. One entry per card, so a measured card can never be missing
# from the table.
for _card_value in Card.NAMED:
    Card.MAGNITUDES[_card_value] = (
        _slot("ratio", "Payoff", MAGNITUDES.CARD_RATIOS[_card_value], "ratio"),)

# The utility whole cards: every number their rule reads, in the order their
# line states them.
Card.MAGNITUDES.update({
    # Joker is the one whole card whose number is a RULE the board reads: the
    # extra height bonus every block gets per row above the Start (see
    # Game.height_factor).
    Card.JOKER: (_slot("bonus", "Height bonus",
                       MAGNITUDES.JOKER_HEIGHT_BONUS),),
    Card.SMELLY_SOCKS: (_slot("chips", "Chips", MAGNITUDES.SMELLY_SOCKS_CHIPS,
                              "chips"),
                        _slot("mult", "Mult", MAGNITUDES.SMELLY_SOCKS_MULT,
                              "mult")),
    Card.BOUNTY: (_slot("cash", "Cash", MAGNITUDES.BOUNTY_CASH, "cash"),),
    Card.BATTERY: (_slot("energy", "Energy", MAGNITUDES.BATTERY_ENERGY,
                         "energy"),),
    Card.BULK_ORDER: (_slot("keep", "Pack picks", MAGNITUDES.BULK_ORDER_KEEP),),
    Card.PROSPECTOR: (_slot("size", "Pack size", MAGNITUDES.PROSPECTOR_SIZE_BONUS),),
    Card.DEALER: (_slot("draws", "Draws", MAGNITUDES.DEALER_DRAWS),),
    Card.CONTRACTOR: (_slot("structures", "Structures",
                            MAGNITUDES.CONTRACTOR_STRUCTURES),),
    Card.MARBLE_BAG: (_slot("copies", "Marbles", MAGNITUDES.MARBLE_BAG_COPIES),),
    Card.TINKERER: (_slot("uses", "Free uses", MAGNITUDES.TINKERER_FREE_USES),),
    Card.WHOLESALER: (_slot("discount", "Discount",
                            MAGNITUDES.WHOLESALER_DISCOUNT, "percent"),),
    Card.SHOPKEEPER: (_slot("offers", "Offers",
                            MAGNITUDES.SHOPKEEPER_OFFERS),
                      _slot("rerolls", "Free rerolls",
                            MAGNITUDES.SHOPKEEPER_REROLLS)),
    Card.SATORU_GOJO: (_slot("multiplier", "Marble multiplier",
                             MAGNITUDES.GOJO_MARBLE_MULTIPLIER, "mult"),),
    Card.TESSERACT: (_slot("xmult", "xMult", MAGNITUDES.TESSERACT_REROLL_XMULT,
                           "xmult"),),
    Card.GATE: (_slot("chips", "Chips", MAGNITUDES.GATE_PASS_CHIPS, "chips"),),
    Card.ESSENCE: (_slot("cash", "Cash", MAGNITUDES.ESSENCE_RUN_CASH, "cash"),
                   _slot("tokens", "Spirit tokens", 2)),
    Card.CONQUISTADOR: (_slot("units", "Board units",
                              MAGNITUDES.BOARD_UNITS_PER_CONQUISTADOR),),
    Card.INFERNO: (_slot("exponent", "Time exponent",
                         MAGNITUDES.INFERNO_EXPONENT_BONUS, "xmult"),),
    Card.ODYSSEY: (_slot("multiplier", "Sell price multiplier",
                         MAGNITUDES.ODYSSEY_SELL_MULTIPLIER),),
    # The One Die: the card the user named, with every number it states.
    Card.THE_ONE_DIE: (_slot("gain_cost", "Rerolls taken on a gain",
                             MAGNITUDES.ONE_DIE_GAIN_COST),
                       _slot("loss_gain", "Rerolls given on a loss",
                             MAGNITUDES.ONE_DIE_LOSS_GAIN),
                       _slot("cap", "Rerolls the loss rule covers",
                             MAGNITUDES.ONE_DIE_REROLL_CAP),
                       _slot("mult", "Mult per reroll",
                             MAGNITUDES.ONE_DIE_MULT_PER_REROLL, "mult")),
    # The utility cards whose number is a rule the game reads directly. Bigger
    # is always better FOR THE PLAYER here (a cheaper board unit, a bigger
    # refund, a likelier random action), which is what makes them magnitudes a
    # magnifier can safely raise.
    Card.MINESHAFT: (_slot("price", "Board unit price",
                           MAGNITUDES.MINESHAFT_PRICE_FACTOR, inverse=True),),
    Card.MARKET: (_slot("fraction", "Sale refund",
                        MAGNITUDES.MARKET_SELL_FRACTION, "percent"),),
    Card.CHALLENGER: (_slot("factor", "Trial fee",
                            MAGNITUDES.CHALLENGER_FACTOR, "percent",
                            inverse=True),),
    Card.DOPPELGANGER: (_slot("marbles", "Extra marbles",
                              MAGNITUDES.DOPPELGANGER_MARBLES),),
    Card.CONCERT: (_slot("triggers", "Extra score",
                         MAGNITUDES.CONCERT_TRIGGERS),),
    Card.HOARD: (_slot("offers", "Hoarded items", MAGNITUDES.HOARD_OFFERS),),
    Card.THOUSAND_HANDED: (_slot("actions", "Actions per level",
                                 MAGNITUDES.THOUSAND_HANDED_ACTIONS),),
    Card.PEDESTAL: (_slot("blocks", "Blocks retriggered",
                          MAGNITUDES.PEDESTAL_BLOCKS),),
    Card.GARDEN: (_slot("multiplier", "Seed payout",
                        MAGNITUDES.GARDEN_SEED_MULTIPLIER, "mult"),),
    Card.RIGGED_CASINO: (_slot("odds", "Odds multiplier",
                               MAGNITUDES.RIGGED_CASINO_ODDS),),
    Card.COMPOUND_INTEREST: (_slot("multiplier", "Interest multiplier",
                                   MAGNITUDES.COMPOUND_CASH, "mult"),),
    Card.COUPON: (_slot("multiplier", "Trigger-limit cost",
                        MAGNITUDES.COUPON_MULTIPLIER, inverse=True),),
    Card.FACTORY: (_slot("factor", "Conversion points",
                         MAGNITUDES.FACTORY_FACTOR, "percent",
                         inverse=True),),
    Card.BRAIN_LOOP: (_slot("chance", "Action chance",
                            MAGNITUDES.BRAIN_LOOP_CHANCE),),
    Card.SWASHBUCKLER: (_slot("fraction", "Sell value",
                              MAGNITUDES.SWASHBUCKLER_FRACTION),),
    Card.EARTHQUAKE: (_slot("bonus", "Pack roll bonus",
                            MAGNITUDES.EARTHQUAKE_BONUS, "percent"),),
    # The cards whose numbers are magnitudes too (user requests: "make 0.2 the
    # 'explorer' card's magnitude", "make 0.1 showman's magnitude", "make
    # procrastination's magnitude 1", "make compulsive gambler give 1 reroll
    # per point of energy you have, where 1 is its magnitude", "make blunt
    # instrument lose 0.1x of each, where 0.1 is its magnitude", "make watch's
    # magnitude 0.2", "make infinity's magnitude 0.75"). The last three are
    # INVERSE — smaller is better — together with Factory and Challenger below.
    Card.EXPLORER: (_slot("mult", "Mult", MAGNITUDES.EXPLORER_MULT, "mult"),),
    Card.ASTRONAUT: (_slot("mult", "Mult", MAGNITUDES.ASTRONAUT_MULT, "mult"),),
    Card.SHOWMAN: (_slot("chance", "Replacement chance",
                         MAGNITUDES.SHOWMAN_CHANCE),),
    Card.PROCRASTINATION: (_slot("seconds", "Rewind",
                                 MAGNITUDES.PROCRASTINATION_REWIND_SECONDS),),
    Card.DIRECTORS_CUT: (_slot("seconds", "Teleport delay",
                               MAGNITUDES.DIRECTORS_CUT_SECONDS, positive=True),),
    Card.COMPULSIVE_GAMBLER: (_slot("rerolls", "Rerolls per energy",
                                    MAGNITUDES.COMPULSIVE_GAMBLER_REROLLS),),
    Card.BLUNT_INSTRUMENT: (_slot("loss", "Value lost",
                                  MAGNITUDES.BLUNT_INSTRUMENT_LOSS,
                                  inverse=True),),
    Card.WATCH: (_slot("penalty", "Time penalty",
                       MAGNITUDES.WATCH_TIME_PENALTY, inverse=True),),
    Card.INFINITY: (_slot("anchor", "Curve anchor",
                          MAGNITUDES.INFINITY_ANCHOR, inverse=True),),
    # Intangible's locked-unit rate is its own magnitude, apart from the block
    # rate its ratio buys: 0.5 mult a second inside a locked board unit.
    Card.INTANGIBLE: (
        _slot("ratio", "Payoff",
              MAGNITUDES.CARD_RATIOS[Card.INTANGIBLE], "ratio"),
        _slot("locked", "Locked-unit mult",
              MAGNITUDES.INTANGIBLE_LOCKED_MULT, "mult"),
    ),
})

# --- The numbers a whole card's own text writes ------------------------------
# User request: "for negative items, show the final magnitude of the item in
# its info pop-up after the negative modifier's effects are applied." A whole
# card's catalogue text STATES its numbers ("Gives $12 for every foe your marble
# destroys", "Gives +1 energy each run"), so a copy that rolled, was strengthened
# or was born NEGATIVE has to say the numbers IT holds — a negative Bounty reads
# "Gives $-111.12 for every foe ..." rather than the catalogue's $12.
#
# Each template is the catalogue sentence with its numbers left as {placeholders}
# (see card_text_values for what fills them). The catalogue text in
# Card.DESCRIPTIONS is the template filled at the slots' own bases, so the two
# can never drift apart. A whole card whose sentence states no number at all
# (Anchor, ERR 404, Blueprint, Time Machine) has no entry and keeps its
# catalogue text.
Card.TEXT_TEMPLATES = {
    # The measured (ratio) cards: {ratio} is the payoff the ratio buys.
    Card.ASTRONAUT: (f"Adds {{mult}} mult if, in the last "
                     f"{MAGNITUDES.ASTRONAUT_CHECK_INTERVAL:g}s, any marble was pulled by a "
                     f"black hole (checks every {MAGNITUDES.ASTRONAUT_CHECK_INTERVAL:g}s)"),
    Card.PLANE: "Adds {ratio} chips at the end of the level for each second the marble was in the air",
    Card.PILLAR: "Adds {ratio} mult at the start of the level for each block in the fullest column of the board",
    Card.BANKER: "Adds {ratio} chips at the start of the level for every $1 you hold",
    Card.WRECKING_BALL: "Adds {ratio} mult for each fragile block that breaks, permanently (the gains are kept only if the level is continued)",
    Card.SKATER: "Multiplies the multiplier by {ratio_factor} at the end of the level for each slippery block you own",
    Card.GLITCH: "Adds a random 0 to {ratio} mult at the start of the level",
    Card.RIPPED_CARD: "Adds {ratio} chips at the start of the level while you have 5 blocks or fewer on the board",
    Card.COZY: (f"Adds {{ratio}} chips at the start of the level while "
                f"{COZY_BOARD_UNIT_LIMIT} or fewer board units are unlocked"),
    Card.PAINTING: "Adds {ratio} chips at the start of the level for each $1 of the total sell price of the blocks on your board",
    Card.SYNTHESIZER: "Adds {ratio} mult at the start of the level for each card on your board",
    Card.ISLAND: "Adds {ratio} xMult at the end of the level for each unconnected group of unlocked board units",
    Card.FOUNTAIN: "Adds {ratio} xMult at the end of the level for every 3 Pipe, Drain or Pipe Bend blocks the marble touches in a row",
    Card.INTANGIBLE: "Adds, at the end of the level, {ratio} mult a second inside a block and {locked} a second inside a locked board unit",
    Card.STENCIL: "Gives {ratio_signed} xMult at the end of the level for each of the 5 card slots no other card fills, counting its own",
    Card.CLAUSTROPHOBIA: "Adds {ratio} mult at the start of the level for each plain Rect block on your board",
    Card.MATRIX: "Adds {ratio} chips at the end of the level for each second a marble is inside a locked board unit, not phasing",
    Card.TRASH_CAN: "Adds {ratio} chips at the end of the level for each item you discarded this level",
    Card.ATTRITION: "Adds {ratio} mult at the end of the level for each marble the level has spent",
    Card.CONNOISSEUR: "Adds {ratio} xMult at the end of the level for each different marble rarity you own ({ratio} per copy)",
    # ...and the cards whose own sentence states each of its numbers.
    Card.JOKER: "Blocks get {bonus} more per row above the Start block",
    Card.SMELLY_SOCKS: "Adds {chips} chips and {mult} mult at the start of the level, but a random card drawn with it is discarded back into the deck (unplayable)",
    Card.BOUNTY: "Gives ${cash} for every foe your marble destroys",
    Card.BATTERY: "Gives {energy_signed} energy each level ({energy} per copy)",
    Card.BULK_ORDER: "Packs you open keep {keep} more option{keep_s} ({keep} per copy)",
    Card.DEALER: "Draws {draws} more item{draws_s} each roll",
    Card.CONTRACTOR: "Every level lays out {structures} more structure{structures_s}",
    Card.MARBLE_BAG: "Start each level with {copies} extra marbles of the rarest type you own",
    Card.WHOLESALER: "Upgrading a pack's size costs {discount} less",
    Card.SHOPKEEPER: "The shop counter deals {offers} more offers, and its first reroll each level is free — {rerolls} free reroll{rerolls_s}",
    Card.SATORU_GOJO: "You can hold any number of marbles (the column is never full), and every marble you obtain is multiplied by {multiplier}",
    Card.TESSERACT: "Every Reroll card you use permanently adds {xmult_signed} xMult, applied at the end of each level",
    Card.GATE: "Adds {chips} chips each time a marble that collected a key passes through its opened lock",
    Card.ESSENCE: "Gives ${cash} at the end of every level, and selling it leaves {tokens} random permanent Spirit token{tokens_s}",
    Card.CONQUISTADOR: "After each level, gives {units} Board Units — each one opens a locked board square you pick",
    Card.INFERNO: "Adds {exponent} to the exponent the total score is raised to",
    Card.THE_ONE_DIE: "Gain a reroll: lose {gain_cost}. Lose one while holding {cap} or fewer: gain {loss_gain}. Level start: {mult_signed} mult per reroll you have",
    Card.MINESHAFT: "Board units cost {price} of their original price",
    Card.MARKET: "Selling a card, block, or tool refunds {fraction} of its price instead of 0.5",
    Card.DOPPELGANGER: "Each Start block releases {marbles} extra marble{marbles_s}",
    Card.CONCERT: "Every block that is not a plain rect and has both an effect and a scorer can score {triggers} more time{triggers_s} per level",
    Card.PEDESTAL: "Retriggers the scorer of the first {blocks} blocks the marble touches in a level",
    Card.RIGGED_CASINO: "Random blocks give +xMult {odds}x more often and +chips {odds}x less often",
    Card.COUPON: "Raising a block's trigger limit costs {multiplier}x as much",
    Card.BRAIN_LOOP: "Gives a {chance} chance of a random tool each time a marble collides with a sticky block",
    Card.SWASHBUCKLER: "Adds mult at the start of the level equal to {fraction} of the total sell price of your cards",
    Card.EARTHQUAKE: "Everything a pack deals rolls {bonus} higher: every magnitude it rolls, and the points a resource option pays",
    # ...and the cards whose magnitudes are read live: Explorer's per-cell
    # mult, Showman's replacement chance, Watch's time-penalty factor,
    # Infinity's curve anchor, Procrastination's rewind, Compulsive Gambler's
    # rerolls per energy, Blunt Instrument's share lost, and Factory's and
    # Challenger's inverse factors.
    Card.EXPLORER: "Adds {mult} mult each time any marble enters a board unit no marble has been in yet this roll",
    Card.SHOWMAN: "{chance} shop or pack options are replaced with a copy of a random item you own",
    Card.WATCH: "The level's time penalties are multiplied by {penalty}",
    Card.INFINITY: "Distance and uniqueness rise in straight lines instead of levelling off, meeting the usual curve at {anchor}",
    Card.PROCRASTINATION: "Rewinds the roll {seconds} second{seconds_s} each time it finishes, refilling every trigger — one rewind per copy",
    Card.DIRECTORS_CUT: "Teleports all marbles to the nearest finish {seconds} second{seconds_s} after starting the roll",
    Card.COMPULSIVE_GAMBLER: "Creates {rerolls} Reroll card{rerolls_s} for each point of energy you have when this card is drawn",
    Card.BLUNT_INSTRUMENT: "A marble's blow on a foe makes it lose {loss}x of its chips and mult instead of being halved",
    Card.FACTORY: "Resource conversions need {factor} as many points (rounded up)",
    Card.CHALLENGER: "Changing or disabling this level's trial costs {factor} as much",
    # ...and the word-written cards: Garden's seed payout, Compound Interest's
    # multiplier, 1000-handed's tools, Hoard's held structures, Odyssey's sell
    # multiplier, Prospector's pack size and Tinkerer's free uses.
    Card.GARDEN: "Seed blocks give {seed_paid} mult per seed on the board instead of {seed_base} — x{multiplier} seed payout",
    Card.COMPOUND_INTEREST: "Multiplies the interest on your cash by {multiplier}: ${multiplier} for every $10 you hold at the end of a level",
    Card.THOUSAND_HANDED: "Creates {actions} random tool{actions_s} after every level",
    Card.HOARD: "Middle-click one of your items to hoard it for the level: it cannot be destroyed or discarded — {offers} per copy",
    Card.ODYSSEY: "Press G to put a selected item away for a level; it returns with x{multiplier} its sell price in cash (one per copy)",
    Card.PROSPECTOR: "The ball pack a level deals is {size_word} size{size_s} bigger — {size} size{size_s}",
    Card.TINKERER: "The first {uses_prefix}tool use{uses_s} of each level cost{uses_cost} no energy — {uses} free use{uses_s}",
}


def card_text_values(card, magnitudes=None):
    """What a whole card's description template writes in its {placeholders}.

    ``magnitudes`` is the item's own slots ({key: value}); a key it does not
    carry (or None, for the catalogue's own text) reads the slot's base. Every
    number is written the way that card's own sentence writes it: a measured
    card's ratio as the PAYOFF it buys (a 5x Pillar is "10 mult", an Island's
    0.5 is the "0.125 xMult" it adds), a percent as a decimal ("0.75"), and
    everything else as its unit prints it (see ItemMagnitude.text; fractions
    are decimals in the box, so 0.75 rather than "75%"). A
    "{key}_s" entry is the plural "s" of a count, so a doubled Dealer reads
    "Draws 2 more items each run".
    """
    values = {}
    meta = Card.NAMED.get(card)
    scorer = meta[1] if meta is not None else None
    for slot in Card.MAGNITUDES.get(card, ()):
        value = (slot.base if magnitudes is None
                 else magnitudes.get(slot.key, slot.base))
        if slot.key == "ratio":
            units = (MAGNITUDES.GLITCH_MAX_UNITS if card == Card.GLITCH
                     else 1.0)
            chips, mult, factor = magnitude_payoff(scorer, value * units, 1)
            if scorer == Scorer.CHIPS_ADD:
                values["ratio"] = f"{chips:g}"
                values["ratio_signed"] = signed_amount(chips)
            elif scorer == Scorer.MULT_ADD:
                values["ratio"] = f"{mult:g}"
                values["ratio_signed"] = signed_amount(mult)
            else:
                values["ratio"] = f"{factor - 1:g}"
                values["ratio_signed"] = signed_amount(factor - 1)
                values["ratio_factor"] = f"{factor:g}"
            continue
        values[slot.key] = slot.text(value)
        values[slot.key + "_s"] = _plural(value)
        values[slot.key + "_signed"] = signed_amount(value)
        if card == Card.GARDEN and slot.key == "multiplier":
            # The Seed scorer's per-seed mult is the rate Garden scales: state
            # the final payout beside the multiplier that produced it.
            seed_base = MAGNITUDES.SCORERS[Scorer.SEED]
            values["seed_base"] = signed_amount(seed_base)
            values["seed_paid"] = signed_amount(seed_base * value)
        elif card == Card.PROSPECTOR and slot.key == "size":
            values["size_word"] = _number_word(value)
        elif card == Card.TINKERER and slot.key == "uses":
            values["uses_prefix"] = "" if value == 1 else f"{value:g} "
            values["uses_cost"] = "s" if value == 1 else ""
    return values


def card_text(card, magnitudes=None):
    """A whole card's own sentence, at the numbers the ITEM carries.

    User request: "for negative items, show the final magnitude of the item in
    its info pop-up after the negative modifier's effects are applied." The
    catalogue text is this same sentence at the slots' bases (see
    Card.TEXT_TEMPLATES), so an untouched card reads exactly as it always has
    and a negative one reads the numbers it really pays. A card with no
    template states no number in its sentence and answers its catalogue text.
    """
    template = Card.TEXT_TEMPLATES.get(card)
    if template is None:
        return Card.DESCRIPTIONS.get(card, "Unknown card.")
    return template.format(**card_text_values(card, magnitudes))


def item_magnitude_values(item):
    """{slot.key: value} for every magnitude ``item`` declares right now."""
    return {slot.key: item_magnitude(item, slot.key)
            for slot in item_magnitude_slots(item)}


# Every ACTION carries its own magnitude already (Action.MAGNITUDE, rolled per
# copy); the table states it so an action is scaled by the same door as a card.
Action.MAGNITUDES = {}
for _action_value, _action_base in Action.MAGNITUDE.items():
    Action.MAGNITUDES[_action_value] = (
        _slot("amount", "Magnitude", _action_base,
              inverse=_action_value in Action.INVERSE_MAGNITUDES),)
# The actions that pay TWO numbers state both: Multicard's draw and the chance
# its verb roll lands, and Lightning in a Bottle, whose one magnitude is both
# the energy it gives and the cards it draws.
Action.MAGNITUDES[Action.MULTICARD] = (
    _slot("amount", "Cards drawn", MAGNITUDES.MULTICARD_DRAWS),
    _slot("chance", "Verb chance", MAGNITUDES.MULTICARD_VERB_CHANCE),)
Action.MAGNITUDES[Action.LIGHTNING_IN_A_BOTTLE] = (
    _slot("amount", "Energy and cards", MAGNITUDES.LIGHTNING_ENERGY),)

# The SECOND magnitude an EFFECT carries besides its own strength — the clock a
# timed effect runs on. User request: "add an effect, "yeetus": when touched,
# moves towards the marble that touched it at 200 px/s for 0.5 seconds, where
# 200 and 0.5 are its magnitudes": the 200 px/s is the effect's ordinary
# magnitude (Effect.MAGNITUDE, rolled per block), and the 0.5 s is this slot, so
# a Strength aimed at the block moves the chase's clock with its speed (see
# Block.effective_effect_time). Declared beside Scorer.MAGNITUDES because it is
# the same kind of row: a number an item carries that its own line does not.
Effect.MAGNITUDES = {
    Effect.YEETUS: (_slot(effect_time_key(Effect.YEETUS), "Chase time",
                          MAGNITUDES.YEETUS_TIME),),
    # Sticky's hold time is the effect's own magnitude (Effect.MAGNITUDE), so
    # the second slot is the speed it throws the marble back at — a FRACTION of
    # the speed the marble arrived with (user request: "the marble ejection
    # speed is its second magnitude apart from the amount of time the marble is
    # held"). The unit is "percent" because that is how the block reads it out:
    # 0.5 is "0.5".
    Effect.STICKY: (_slot(effect_eject_key(Effect.STICKY), "Eject speed",
                          MAGNITUDES.STICKY_EJECT_FRACTION, "percent"),),
}

# The odds a SCORER rolls with besides its amount — the chance its own rule
# fires (user request: "for all fractions that an item contains (ex.
# swashbuckler converts 1/5 of the sum of cards' sell values into mult),
# convert that fraction into a decimal and make that decimal a magnitude"): a
# Sharp block breaks at 0.25 and a Lucky block rolls 0.33 and 0.11. A BLOCK
# carries them (see item_magnitude_slots) beside its "amount", so a Strength
# aimed at the block moves the odds it rolls with the rest of its numbers.
# A Random or Lucky match-group card carries these slots too (unlike a Sharp
# match-group card, whose single amount is its whole magnitude); see
# item_magnitude_slots.
Scorer.MAGNITUDES = {
    Scorer.SHARP: (_slot("chance", "Break chance",
                         MAGNITUDES.SHARP_BREAK_CHANCE),),
    # Lucky's four numbers — the reward each of its two rolls pays and the chance
    # each of them lands (user request: "make the scorer, 'lucky', give 20 mult
    # instead of 130 chips. make its 20 mult, 40 cash, and its 0.33/0.11 chance
    # of each, respectively, all part of that scorer's magnitude") — so a
    # Strength on the block raises the mult, the cash and both odds together.
    Scorer.LUCKY: (_slot("mult", "Mult", MAGNITUDES.LUCKY_MULT, "mult"),
                   _slot("cash", "Cash", MAGNITUDES.LUCKY_CASH, "cash"),
                   _slot("chance_mult", "Mult chance",
                         MAGNITUDES.LUCKY_MULT_CHANCE),
                   _slot("chance_cash", "Cash chance",
                         MAGNITUDES.LUCKY_CASH_CHANCE)),
    # Random's three rewards are magnitudes too (user request: "make the
    # "random" scorer's +35 chips, 5 mult or +0.3 xmult all magnitudes of that
    # scorer"), so the one it lands pays what the block carries rather than a
    # fixed number.
    Scorer.RANDOM: (_slot("chips", "Chips", MAGNITUDES.RANDOM_CHIPS, "chips"),
                    _slot("mult", "Mult", MAGNITUDES.RANDOM_MULT, "mult"),
                    _slot("xmult", "xMult", MAGNITUDES.RANDOM_XMULT, "xmult")),
}

# --- What the NEGATIVE modifier can pay backwards (see magnitude_is_signed) ---
# User request: "all of that item's magnitudes are multiplied by -2, unless it
# would break that item (ex. don't multiply the "lucky" scorer's probability of
# giving +20 mult by -2 because that would make no sense, and don't multiply the
# "satoru gojo"s magnitude of 2x every marble obtained by -2 because multiplying
# every marble by -4 makes no sense, instead just multiply it by 2)."
#
# A SCORE PAYOFF is the run's own arithmetic — chips, mult, xMult, cash and the
# RATES a card pays them at (a slot whose unit is "ratio"): a negative one simply
# subtracts what a positive one adds, which is the whole point of the modifier —
# a negative +Chips block and a negative +Mult block multiply back to a positive
# number, while one of them alone drives the score under water (see
# Game._compute_total_score, which keeps a negative product negative as
# -|chips * mult|^exponent).
SIGNED_MAGNITUDE_UNITS = frozenset({"chips", "mult", "xmult", "cash", "ratio"})

# The SCORERS whose own amount is a score payoff (see Scorer.DEFAULT_AMOUNT and
# the units above). Every other scorer's amount is a COUNT or nothing at all —
# components (Parts), a Reroll card (Fresh), Board Units (Drill), energy
# (Packed), triggers (Whistle), resource points (Shreds, Rubble, Picky) — and
# those are doubled instead: a block that hands over -4 cards is not an item.
Scorer.NEGATIVE_SIGNED = frozenset({
    Scorer.CHIPS_ADD, Scorer.MULT_ADD, Scorer.MULT_MUL, Scorer.QUICK,
    Scorer.CASH, Scorer.SHARP, Scorer.EFFECTIVE, Scorer.VOYAGER,
    Scorer.SATANIC, Scorer.SUMMIT, Scorer.AIRBALL, Scorer.SEED,
    Scorer.ROOMY, Scorer.RALLY, Scorer.ECHO, Scorer.POWERLINE,
    Scorer.FRONTIER, Scorer.GILDED, Scorer.CLUSTER, Scorer.COLOSSUS,
    Scorer.UNDERTAKER, Scorer.DEBT,
})


def match_group_magnitude_unit(scorer):
    """The unit a match-group card's scorer-half magnitude carries.

    The unit decides how the number is written and whether NEGATIVE flips it as
    a score payoff (see magnitude_is_signed): a +Chips/+Mult/xMult/Cash half
    is a payoff, while a count (Parts, Fresh, Drill, ...) is doubled.
    """
    if scorer == Scorer.CHIPS_ADD:
        return "chips"
    if scorer == Scorer.MULT_ADD:
        return "mult"
    if scorer in (Scorer.MULT_MUL, Scorer.EFFECTIVE):
        return "xmult"
    if scorer == Scorer.CASH:
        return "cash"
    if scorer in Scorer.NEGATIVE_SIGNED:
        return "chips"
    return "count"


# The CARD magnitudes whose unit reads like a payoff but is not one: a multiplier
# on something that is not the score (Satoru Gojo doubles the MARBLES you obtain,
# Garden doubles what the Seed scorer pays, Compound Interest doubles the interest
# on your cash), a PRICE (Mineshaft's board units) and the total-score EXPONENT
# (Inferno). The NEGATIVE modifier doubles each of these rather than paying it
# backwards — the request's own example is the first of them.
Card.NEGATIVE_UNSIGNED = frozenset({
    (Card.SATORU_GOJO, "multiplier"),
    (Card.GARDEN, "multiplier"),
    (Card.COMPOUND_INTEREST, "multiplier"),
    (Card.MINESHAFT, "price"),
    (Card.INFERNO, "exponent"),
})
