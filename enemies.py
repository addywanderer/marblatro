"""Level enemies: the things a marble has to kill to clear a level.

An enemy is not a thing of its own — it is a BLOCK (user request: "make enemies
a scorer"). Its scorer is one of ``components.Scorer.ENEMY_SCORERS``, and that
is what marks it: the level owns it, it must be destroyed for the level to pass,
it never pays the player anything, and nothing that destroys the player's own
items may remove it.

What KIND of enemy it is comes from the parts it is built from (see
components.ENEMY_PARTS): a plain foe is a rect, a drifter is the same foe wearing
a gondola (which slides it along its lane and turns it round at the walls), a
coward/beetle/maw is a rect wearing the scorer that carries its behaviour. The
behaviours that would make a hard enemy easy if a player could take them off —
eating the marble, shrugging off every hit past the third — live in the SCORER,
so there is nothing to take off.

When a marble touches one the marble DEALS ITS SCORE as damage — ``chips * mult``
at that moment — and both its chips and its mult are then HALVED (user request:
"make the score halve chips and halve score on collision with an enemy instead of
setting both to 0"), so the marble keeps half of what it built but its next blow
lands for a quarter of this one. An enemy whose HP reaches zero is defeated and
leaves the board; the level is won when no enemies are left and every marble has
reached the Finish (see Game._handle_block_contacts).

The numbers and the roster live with every other table in components.py
(EnemyType, ENEMY_PARTS, ENEMY_HP_SHARE, ...); this module is only the combat
state and the one behaviour a block has to move itself for (the coward's flight
— a drifter's slide is the ordinary gondola effect, see Game._update_gondolas).
"""

import math

from components import (
    ARMOURED_HITS,
    ENEMY_COLORS,
    ENEMY_DESCRIPTIONS,
    ENEMY_HP_SHARE,
    ENEMY_NAMES,
    Effect,
    EnemyType,
    Scorer,
    enemy_parts,
)
from config import *  # noqa: F401,F403
from blocks import Block

FLEE_SPEED = 60.0       # px/s


class Enemy(Block):
    """A Block the marble fights instead of scoring, built from an enemy type.

    The parts are the ordinary ones — shape, effects, scorer (user request:
    "different types of enemies are embodied by different ways they are combined
    with shapes and effects") — so every collision, culling, drawing and layout
    path treats an enemy like any other block. What makes the game fight it
    instead of scoring it is its SCORER (see Block.is_enemy); this class adds
    only the state a fight needs: its health, whether it still stands, and where
    it began.
    """

    def __init__(self, x, y, enemy_type=EnemyType.SLIME, hp=None):
        parts = enemy_parts(enemy_type)
        super().__init__(x, y,
                         shape=parts["shape"],
                         effect=Effect.NONE,
                         scorer=parts["scorer"],
                         effects=list(parts["effects"]),
                         angle=parts.get("angle", 0))
        self.enemy_type = enemy_type
        # Which entry of the LEVEL's cast this is (see Level.enemy_spawns). An
        # enemy the PLAYER builds has none: it is theirs, not the level's, and
        # the layout pass identifies a level's cast by this index so it never
        # re-deals one the player has disassembled (see Game.spent_enemies).
        self.plan_index = None
        # A level splits its health budget between its enemies and hands each
        # one its share (see components.split_enemy_health); an enemy made
        # without one wears its scorer's share as its health.
        self.max_hp = (ENEMY_HP_SHARE.get(self.scorer,
                                         ENEMY_HP_SHARE[Scorer.ENEMY])
                       if hp is None else hp)
        self.hp = self.max_hp
        self.alive = True
        # Where the enemy floats: a float copy of the rect's position, so a
        # moving enemy can travel in sub-pixel steps.
        self.float_x = float(self.rect.x)
        self.float_y = float(self.rect.y)
        # Where it started, so a fresh run can put it back on its own cell.
        self.home_x = self.rect.x
        self.home_y = self.rect.y
        # How many hits land at all: part of the ARMOURED scorer, never a part
        # a player can strip off the block.
        self.hits_left = (ARMOURED_HITS if Scorer.is_armoured(self.scorer)
                          else None)
        # Hit feedback: flares for a moment when the marble lands a blow.
        self.hit_flash = 0.0

    # --- state ----------------------------------------------------------

    @property
    def name(self):
        return ENEMY_NAMES[self.enemy_type]

    @property
    def description(self):
        return ENEMY_DESCRIPTIONS[self.enemy_type]

    @property
    def color(self):
        return ENEMY_COLORS[self.enemy_type]

    def can_be_hit(self):
        """True while the enemy can still take damage.

        An ARMOURED enemy stops taking damage once its hits are used up: the
        limit belongs to the scorer, so it is read from the scorer here rather
        than from anything riding on the block.
        """
        if not self.alive:
            return False
        if self.hits_left is not None and self.hits_left <= 0:
            return False
        return True

    # --- behaviour ------------------------------------------------------

    def cell_at(self, x, y):
        """The board square a position of the enemy's top-left corner sits on."""
        return (int((x - MARBLE_BOX_COORDS[0]) // GRID_SIZE),
                int((y - MARBLE_BOX_COORDS[1]) // GRID_SIZE))

    def can_stand(self, x, y, unlocked):
        """True when the enemy may stand with its corner at (x, y).

        ``unlocked`` is the game's set of unlocked board squares (or None to
        allow anywhere, which is what a test that only measures movement
        passes): a moving enemy keeps to the part of the board the player can
        reach, and turns round at the edge of its room rather than sliding over
        locked ground.
        """
        if not unlocked:
            return True
        return self.cell_at(x, y) in unlocked

    def step(self, dt, marbles, unlocked=None):
        """Advance the movement the enemy's own SCORER gives it for one frame.

        Only the coward moves itself: it backs away from the nearest marble. A
        drifter is not here at all — its gondola effect is slid by the game's own
        cable-car pass (see Game._update_gondolas), which is what makes its
        movement ordinary scenery rather than enemy behaviour.
        """
        if not self.alive or dt <= 0:
            return
        self.hit_flash = max(0.0, self.hit_flash - dt)
        if not (Scorer.is_coward(self.scorer) and marbles):
            return
        left = MARBLE_BOX_COORDS[0]
        right = MARBLE_BOX_COORDS[0] + GRID_SIZE * GRID_WIDTH - self.rect.width
        top = MARBLE_BOX_COORDS[1]
        bottom = MARBLE_BOX_COORDS[1] + GRID_SIZE * GRID_HEIGHT - self.rect.height
        marble = min(
            marbles,
            key=lambda m: math.hypot(m.position[0] - self.rect.centerx,
                                     m.position[1] - self.rect.centery))
        dx = self.rect.centerx - float(marble.position[0])
        dy = self.rect.centery - float(marble.position[1])
        away = math.hypot(dx, dy)
        if away <= 1.0:
            return
        step = FLEE_SPEED * dt
        # The two axes are tried separately, so a coward cornered against a
        # locked edge still slides along it instead of freezing.
        for move_x, move_y in ((dx / away * step, dy / away * step),
                               (dx / away * step, 0.0),
                               (0.0, dy / away * step)):
            tx = min(max(self.float_x + move_x, left), right)
            ty = min(max(self.float_y + move_y, top), bottom)
            if self.can_stand(tx, ty, unlocked):
                self.float_x, self.float_y = tx, ty
                break
        self.rect.x = int(round(self.float_x))
        self.rect.y = int(round(self.float_y))

    def reset(self):
        """Put the enemy back on its own cell at full health (a fresh run)."""
        self.hp = self.max_hp
        self.alive = True
        self.rect.x = self.home_x
        self.rect.y = self.home_y
        self.float_x = float(self.home_x)
        self.float_y = float(self.home_y)
        self.hit_flash = 0.0
        self.hits_left = (ARMOURED_HITS if Scorer.is_armoured(self.scorer)
                          else None)
