"""What a marble touching a block does: the counters, the key/lock gate, the
split a marble takes, and the contact that scores a block."""

import copy

import numpy as np

import components

import sounds
import tutorial
from components import (
    PIPE_GROUP_SHAPES,
    Card,
    Effect,
    Quality,
    Scorer,
    Shape,
    Trial,
)
from config import *
from marble import Marble
from rolling import *

# The scorers a marble's own free retrigger may fire again (see
# _apply_marble_touch and the retrigger in _handle_block_contacts): the ones that
# PAY — a chip, a mult, cash, a resource, a card's own payoff. Roles and the
# board's furniture (Start, Finish, an enemy's plain scorer, a Key/Lock) are not
# on the list: a retriggered Finish would finish twice and a retriggered Start
# would pay nothing, so neither is a "score" to repeat.
RETRIGGER_SCORERS = frozenset({
    Scorer.CHIPS_ADD, Scorer.MULT_ADD, Scorer.MULT_MUL, Scorer.QUICK,
    Scorer.CASH, Scorer.SHARP, Scorer.PARTS, Scorer.SHREDS, Scorer.RUBBLE,
    Scorer.RANDOM, Scorer.EFFECTIVE, Scorer.FRESH, Scorer.PICKY,
    Scorer.VOYAGER, Scorer.SATANIC, Scorer.SUMMIT, Scorer.AIRBALL, Scorer.SEED,
    Scorer.DRILL, Scorer.LUCKY, Scorer.ROOMY, Scorer.RALLY, Scorer.ECHO,
    Scorer.POWERLINE, Scorer.FRONTIER, Scorer.GILDED, Scorer.BOMB,
    Scorer.CLUSTER, Scorer.COLOSSUS, Scorer.UNDERTAKER, Scorer.DEBT,
})


class ContactMixin:
    """A marble meeting a block: the counters, the key/lock gate, the
    split a marble takes, and the contact that scores it."""


    def _count_fresh_touch(self, block):
        """Count one fresh touch of a block's types (for the repeats-only trial).

        A marble entering contact with a block counts one distinct touch of the
        block's shape (except the plain Rect wall), each of its real effects,
        and its scorer (except Start/Finish roles) — mirroring exactly which
        types the run's uniqueness ``touched_*`` sets record. The repeats-only
        trial turns a type's uniqueness on only after it has been touched twice.
        """
        if not self._has_trial(Trial.REPEATS_ONLY):
            return
        if block.shape != Shape.RECT:
            self.touch_shape_counts[block.shape] = self.touch_shape_counts.get(block.shape, 0) + 1
        for e in block.effects:
            if e != Effect.NONE:
                self.touch_effect_counts[e] = self.touch_effect_counts.get(e, 0) + 1
        if block.scorer != Scorer.START and block.scorer != Scorer.FINISH:
            self.touch_scorer_counts[block.scorer] = self.touch_scorer_counts.get(block.scorer, 0) + 1

    def _count_pipe_streak(self, block):
        """Count one fresh contact toward the run's PIPE STREAK (Fountain).

        A pipe streak is a run of FRESH contacts with PIPE-GROUP blocks (Pipe,
        Drain, Pipe Bend — see components.PIPE_GROUP_SHAPES): every
        FOUNTAIN_STREAK_LENGTH touches in a row complete a group, and the
        Fountain whole card pays +0.25 xMult for each completed group when the
        run ends (see cards._named_card_units). The touches need not be distinct
        blocks, and the window slides: touching 1, 2, 3, 4 pays for both
        (1, 2, 3) and (2, 3, 4) because the newest group keeps the last two
        touches as its start.

        Touching any block outside the group is what breaks the streak. The
        Start and Finish roles are not blocks hit (the same rule the run's
        first/last block follows, see _handle_block_contacts), so they never
        break a streak.

        Multi-marble runs share ONE streak: it follows the run's contact
        sequence, exactly like the previous-block trail Echo reads.
        """
        if block.shape not in PIPE_GROUP_SHAPES:
            self.pipe_streak_blocks = []
            return
        self.pipe_streak_blocks.append(block)
        if len(self.pipe_streak_blocks) >= FOUNTAIN_STREAK_LENGTH:
            # A group of three touches just completed. Keep the newest two so
            # the next pipe touch pays the overlapping group (1,2,3 -> 2,3,4).
            keep = max(0, FOUNTAIN_STREAK_LENGTH - 1)
            self.pipe_streak_blocks = (self.pipe_streak_blocks[-keep:]
                                       if keep else [])
            self.pipe_streak_run_units += 1

    def _marble_overlaps_cell(self, marble, gx, gy):
        """True when ANY point of the marble is inside the board unit (gx, gy).

        The game's one definition of a marble being "inside" a board unit: the
        marble's own BODY (its circle, at whatever radius it currently has)
        overlapping the unit's square at all — not the marble's centre sitting in
        the cell. A marble sitting on the boundary between two columns is inside
        BOTH, and one clipping the corner of a unit is inside it too, while a
        marble merely RESTING against a unit's edge (its centre exactly a radius
        away) is not: it touches, it does not overlap — the same test the
        physics resolves collisions with (PhysicsEngine._circle_vs_rect), on the
        same square.
        """
        left = MARBLE_BOX_COORDS[0] + gx * GRID_SIZE
        top = MARBLE_BOX_COORDS[1] + gy * GRID_SIZE
        x, y = marble.position[0], marble.position[1]
        # The unit's square is [left, left + GRID_SIZE] x [top, top + GRID_SIZE],
        # so the point of it closest to the marble's centre is found by clamping.
        dx = max(left - x, 0.0, x - (left + GRID_SIZE))
        dy = max(top - y, 0.0, y - (top + GRID_SIZE))
        return dx * dx + dy * dy < marble.radius ** 2

    def _overlapped_cells(self, marble):
        """The board units a marble's body is inside (see _marble_overlaps_cell).

        A circle can only reach the units its own bounding box covers, so at most
        four cells are ever tested — which is what keeps this affordable for
        every marble every frame. There is no outer clamp: the board is infinite,
        and a unit off the edge of the WINDOW is still a unit of the board (the
        marble is walled into the unlocked region, so it never sees one).
        """
        radius = marble.radius
        x0 = int((marble.position[0] - radius - MARBLE_BOX_COORDS[0]) // GRID_SIZE)
        x1 = int((marble.position[0] + radius - MARBLE_BOX_COORDS[0]) // GRID_SIZE)
        y0 = int((marble.position[1] - radius - MARBLE_BOX_COORDS[1]) // GRID_SIZE)
        y1 = int((marble.position[1] + radius - MARBLE_BOX_COORDS[1]) // GRID_SIZE)
        cells = []
        for gx in range(x0, x1 + 1):
            for gy in range(y0, y1 + 1):
                if self._marble_overlaps_cell(marble, gx, gy):
                    cells.append((gx, gy))
        return cells

    def _note_visited_cell(self, marble):
        """Record the board units a marble's body is in this frame (Explorer).

        The units are the board's own grid cells ANY PART of the marble is inside
        (see _marble_overlaps_cell / _overlapped_cells) — the same "inside a unit"
        definition the locked-unit measures use (the user's request: "fix the
        explorer card so that this definition of 'inside' applies to it too") —
        so a marble rolled along a cell boundary has been in both columns it
        straddles, not only the one its centre sits in. A marble outside the
        board counts only the units it still reaches into; one clear of the board
        counts none, since a unit outside the grid is not a board unit.

        The cells are added to visited_cells, a set, so a unit the marble sits in
        for many frames counts once, and two marbles in one unit do not double
        count — the set is the ROLL's, not a marble's ("a board unit that no
        marble has been in for that roll", user request: "Make the 'explorer'
        card give +0.2 mult when any marble visits a board unit that no marble
        has been in for that roll, where 0.2 is a magnitude"). It is cleared
        wherever a roll begins — a new marble, an R restart and a fresh level
        (see _forget_visited_cells) — and never saved: it is per-roll state like
        air_time.

        Every unit entered for the FIRST time this roll pays the Explorer card's
        mult (see _pay_explorer_visits).
        """
        fresh = [cell for cell in self._overlapped_cells(marble)
                 if cell not in self.visited_cells]
        for cell in fresh:
            self.visited_cells.add(cell)
        reference = self.height_reference_row()
        if reference is not None and fresh:
            reached = max(reference - cell[1] for cell in fresh)
            if reached > getattr(self, "highest_row_reached", 0):
                self.highest_row_reached = reached
        self._pay_explorer_visits(fresh)

    def _pay_explorer_visits(self, cells):
        """Explorer: +Mult per unit the roll has just reached, at its magnitude.

        User request: "Make the 'explorer' card give +0.2 mult when any marble
        visits a board unit that no marble has been in for that roll, where 0.2
        is a magnitude" — and now 0.2 is the card's own magnitude slot (see
        Card.MAGNITUDES), so a Strength or a second copy changes what each unit
        pays. The card is a LIVE payoff — the mult lands the moment the unit is
        entered, mid-roll, exactly as a MULT_ADD block's does (see
        Game._apply_block_score_effect) — because a run's score is the roll's: a
        roll is scored by the time it finishes, so a total paid at the run's end
        could never reach it.

        The work is done once per unit, not once per marble or per frame: what
        arrives here is the units _note_visited_cell has just added to
        visited_cells. A disabled card (the Card cutter) paints nothing and pays
        nothing, the same rule ui.draw_board follows when it decides whether to
        paint the trail.
        """
        if not cells:
            return
        amount = self.card_magnitude(Card.EXPLORER, "mult")
        if not amount:
            return
        sign = "+" if amount >= 0 else ""
        for cell in cells:
            self.score_mult += amount
            rect = self._board_item_rect(*cell)
            self._spawn_score_particle(
                rect.centerx, rect.centery,
                f"{sign}{self._particle_amount_text(amount)}", BLUE)

    def _check_astronaut(self, dt):
        """Astronaut: every 0.1s, pay its mult if a marble was pulled.

        User request: "make astronaut give +2 mult if, in the last 0.1s, any
        marble was pulled by a black hole (it checks every 0.1s)." The flag is
        set by every marble's own ``under_black_hole`` this frame, and cleared
        after each check, so a pull during a window is worth exactly one check.
        """
        interval = MAGNITUDES.ASTRONAUT_CHECK_INTERVAL
        self.astronaut_timer += dt
        if any(getattr(marble, "under_black_hole", False)
               for marble in self.marbles):
            self.astronaut_pulled = True
        while self.astronaut_timer >= interval:
            self.astronaut_timer -= interval
            pulled = self.astronaut_pulled
            self.astronaut_pulled = False
            if pulled:
                self._pay_astronaut()

    def _pay_astronaut(self):
        """Pay one Astronaut check's mult on the live card copies."""
        amount = self.card_magnitude(Card.ASTRONAUT, "mult")
        if not amount:
            return False
        self.score_mult += amount
        card = next((c for c in self.cards
                     if c.value == Card.ASTRONAUT and self._card_live(c)), None)
        if card is not None:
            sign = "+" if amount >= 0 else ""
            self._spawn_card_particle(
                card, f"{sign}{self._particle_amount_text(amount)}", BLUE)
        return True

    def _count_inside_time(self, marble, dt=None):
        """Accumulate the time a marble spends inside a block, and in a lock.

        The Intangible whole card's two measures (see
        cards._named_card_units). "Inside" is the strict, physical sense: any
        part of the marble overlaps the block's HITBOX (PhysicsEngine.
        overlaps_block) — the overlap the physics exists to push the marble out
        of — so the phrase means exactly "a position the marble could not be in
        without the phase effect on". A marble merely resting on a block, sitting
        in a pipe's cavity or a drain's funnel, or passing through a Shape.NONE
        field, a Key, an opened Lock or a portal overlaps no hitbox and banks
        nothing; a phasing marble buried in a block banks every frame it is in
        there, including any frames after its phase has run out (it is still
        physically inside until the physics has pushed it clear).

        "Inside a locked board unit" is the same rule against the unit's own
        solid — a locked square is a board wall (see _board_wall_blocks), and the
        only way into one is phasing through it too — and the two are counted
        apart: a placed block pays the block rate, a locked unit its own locked
        rate (see cards._apply_named_card).

        Both are banked for the marble that is there, so two marbles inside a
        block bank twice as fast, exactly as the plane card's air time
        accumulates (see update).
        """
        if dt is None:
            dt = DT
        for block in self.board_blocks():
            if marble.physics.overlaps_block(marble, block):
                self.inside_block_time += dt
                break
        if not self.board_locked():
            return
        for wall in self._board_wall_blocks():
            if marble.physics.overlaps_block(marble, wall):
                self.inside_locked_time += dt
                break

    def _count_locked_no_phase_time(self, marble, dt=None):
        """Accumulate the time a marble spends inside a locked unit unphased.

        The Matrix whole card's measure (see cards._named_card_units), which is
        Intangible's locked-unit clause with the opposite emphasis: +45 chips a
        second instead of +15 mult, and only while the marble is NOT phasing.

        "Inside a locked board unit" is the user's own definition — any point of
        the marble overlapping any point of the unit (see
        _marble_overlaps_cell) — which for a locked square is also exactly the
        test the square's board wall gives the physics, so the two locked-unit
        measures agree about where a marble is. What separates them is the phase
        effect: a locked square is SOLID, so the only way inside one is to phase
        through it (see _board_wall_blocks), and every frame the marble is
        banking here is a frame it is inside the wall with its phase already
        gone — the frames after a phase runs out, before the physics has pushed
        it clear, and any marble that tunnelled or was squeezed in and is being
        pushed back out. A phasing marble banks nothing: the card pays for being
        stuck in the wall, not for walking through it.

        Banked per marble per frame, once however many locked units the marble
        straddles ("a marble inside a locked board unit" is a yes or no for that
        marble), so two marbles inside walls bank twice as fast, exactly as the
        air time, the black-hole time and the inside-a-block time do.
        """
        if marble.phase_timer > 0:
            return
        if dt is None:
            dt = DT
        for gx, gy in self._overlapped_cells(marble):
            if self.is_cell_locked(gx, gy):
                self.inside_locked_no_phase_time += dt
                return

    def _gate_key_and_lock(self, marble, block):
        """The Gate whole card's two halves: collect a Key, pass through its Lock.

        Passing through a Key block (a pass-through pickup) remembers that key
        number on the MARBLE — the bookkeeping is kept whether or not the card is
        owned, like every other measure in the game — and passing through that
        key's opened Lock pays GATE_PASS_CHIPS. "Corresponding" is the pairing
        number the two halves share (see _unlock_matching_locks): a Lock is only
        ever opened by its own Key, and this looks at the marble that is moving,
        so a lock another marble's key opened pays this marble nothing.

        Every pass pays: the key is not used up, because the card reads "each
        time ... passes through its corresponding open lock". The block's own
        triggers are deliberately not consulted — Gate is about the key/lock
        mechanic, not about the Lock block's scorer half, and a Lock is a doorway
        the marble may cross as many times as it likes once it is open.
        """
        number = getattr(block, "key_number", 0)
        shape = block_shape(block)
        if shape == Shape.KEY:
            marble.collected_keys.add(number)
            return
        if shape != Shape.LOCK or getattr(block, "locked", True):
            return
        if number not in marble.collected_keys:
            return
        if not self._has_card(Card.GATE):
            return
        # The copy that PAYS is the one on the board (see Game._card_live): a
        # second copy waiting in the deck is not the one the particle stands for.
        card = next((c for c in self.cards
                     if c.value == Card.GATE and self._card_live(c)), None)
        chips = self.card_magnitude(Card.GATE, "chips")
        self.score_chips += chips
        self._spawn_card_particle(card,
                                  self._particle_amount_text(chips),
                                  GREEN, block=block)

    def _contact_normal(self, marble, block):
        """The unit collision normal of the marble's contact with a block.

        Physics records the normal it resolved against each block this frame
        (marble.contact_normals). When there is none — a pass-through field, or
        a contact resolved in an earlier frame — fall back to the direction
        from the block's center out to the marble.
        """
        normal = getattr(marble, "contact_normals", {}).get(block)
        if normal is None:
            offset = (np.array(block.rect.center, dtype=float)
                      - np.array(marble.position, dtype=float))
            length = float(np.linalg.norm(offset))
            normal = offset / length if length > 1e-9 else np.array([0.0, -1.0])
        normal = np.array(normal, dtype=float)
        length = float(np.linalg.norm(normal))
        return normal / length if length > 1e-9 else np.array([0.0, -1.0])

    def _split_marble(self, marble, block):
        """Splitter: spawn a copy of the marble travelling the other way.

        The copy's velocity is the velocity the marble ARRIVED at the block
        with, reflected over the collision normal from the block and then
        reversed, ``-reflect(v, n) = -v + 2 (v.n) n``, so the two halves leave
        the surface in opposite directions; the speed is unchanged. The copy is
        a full marble: it is simulated, it scores, it collides with the marble
        it came from (see PhysicsEngine.resolve_marble_collisions), and it must
        reach the finish like any other marble before the run can end.
        Splitting stops at MAX_MARBLES so the board can never grow an unbounded
        marble count.
        """
        if len(self.marbles) >= MAX_MARBLES:
            return None
        normal = self._contact_normal(marble, block)
        # The marble's velocity as it ARRIVED at the block: the collision
        # response has usually already removed the part heading into the
        # surface, so reflecting the post-impact velocity would fling the copy
        # at nearly nothing.
        incoming = np.array(
            getattr(marble, "contact_incoming", {}).get(block, marble.velocity),
            dtype=float)
        reflected = incoming - 2.0 * float(np.dot(incoming, normal)) * normal
        return self._spawn_marble_copy(marble, -reflected, particle="Split")

    def _apply_marble_touch(self, marble, block):
        """What the MARBLE itself does on a fresh contact (see MARBLE_STATS).

        The marble's type is its own little rulebook (components.MARBLE_STATS),
        and two of those rules fire here rather than in the scoring path, because
        they are about touching a block at all:

        * a GUM BALL sticks to the first block it lands on, holds for
          GUM_STICK_SECONDS and springs off at GUM_STICK_KEEP of its speed, its
          own hold-and-spring; a Sticky BLOCK's rule is its own too — it holds
          the marble for its first magnitude and then throws it back the way it
          came at its second (see PhysicsEngine.resolve_collision);
        * a SPLITTER BALL halves itself on the first block it hits, the same
          split the Splitter effect performs (see _split_marble), once per roll.
        """
        if getattr(marble, "gum", False) and not marble.gum_used:
            marble.gum_used = True
            keep = max(STICKY_MIN_KEEP,
                       1.0 / (1.0 + float(np.linalg.norm(marble.velocity))
                              / STICKY_SPEED_REF)) * GUM_STICK_KEEP
            marble.sticky_velocity = marble.velocity * keep
            marble.sticky_timer = GUM_STICK_SECONDS
        if getattr(marble, "splits_once", False) and not marble.split_done:
            marble.split_done = True
            self._split_marble(marble, block)
        gild_period = int(getattr(marble, "gild_period", 0) or 0)
        if (gild_period and block.scorer not in (Scorer.START, Scorer.FINISH)
                and not getattr(block, "is_enemy", False)):
            marble.gild_touches += 1
            if marble.gild_touches % gild_period == 0:
                self._gild_block_for_level(block)
        if (getattr(marble, "mimic", False)
                and not getattr(marble, "mimic_done", False)
                and block.scorer not in (Scorer.START, Scorer.FINISH)
                and not getattr(block, "is_enemy", False)):
            marble.mimic_done = True
            self._mimic_block_effects(marble, block)
        collision_cash = int(getattr(marble, "collision_cash", 0) or 0)
        if (collision_cash
                and block.scorer not in (Scorer.START, Scorer.FINISH)):
            self.cash += collision_cash
            self.run_cash_gained += collision_cash
            self._spawn_block_particle(
                block, f"${collision_cash:g}", YELLOW)
        hex_period = int(getattr(marble, "hex_period", 0) or 0)
        if (hex_period and block.scorer not in (Scorer.START, Scorer.FINISH)
                and not getattr(block, "is_enemy", False)):
            marble.hex_hits += 1
            if marble.hex_hits % hex_period == 0:
                self._hex_block_magnitudes(block)

    def _hex_block_magnitudes(self, block):
        """Hex Ball: multiply every magnitude on ``block`` by -1.5.

        All parts are scaled — the scorer's amount and extra scorer numbers, and
        each effect's strength (and any second effect magnitude) — as a plain
        raw multiply, so even a normally-positive magnitude turns negative.
        """
        for slot in components.item_magnitude_slots(block):
            before = components.item_magnitude(block, slot.key)
            after = components.scale_magnitude(before, -1.5)
            if after == before:
                continue
            components.set_item_magnitude(block, slot.key, after)
            components.record_magnitude_stage(
                block, slot.key, components.MAGNITUDE_STAGE_SCALE, -1.5, "hex")
        self._spawn_block_particle(block, "Hex", (170, 80, 220))
        return True

    def _mimic_block_effects(self, marble, block):
        """Mimic Ball: copy every effect of ``block`` for the rest of the roll.

        The copied effect ids live on the marble in ``mimic_effects`` (all of
        them, including the block-bound ones) and their rolled values in
        ``mimic_magnitudes``. The effects that read as marble STATE are applied
        immediately here — a Bouncy block makes the marble bouncy, a Phase block
        keeps it phasing for the rest of the roll, Gravity keeps its redirected
        gravity, a Piston/Sticky/Slippery/Rotate/Accelerator/Conveyor/Growing/
        Shrinking/Splitter effect changes how the marble behaves on every later
        contact — while the rest stay recorded as copied effects.
        """
        effects = [effect for effect in (getattr(block, "effects", ()) or ())
                   if effect != Effect.NONE]
        marble.mimic_effects = set(effects)
        marble.mimic_magnitudes = {}
        for effect in effects:
            if Effect.MAGNITUDE.get(effect, 0):
                marble.mimic_magnitudes[effect] = (
                    block.effective_effect_magnitude(effect))
        if Effect.BOUNCY in effects:
            marble.bouncy = True
            marble.mimic_bouncy = (
                block.effective_effect_magnitude(Effect.BOUNCY) / 100.0)
        if Effect.PHASE in effects:
            marble.phase_timer = float("inf")
            marble.phase_block = None
        if Effect.GRAVITY in effects:
            marble.gravity_dir_override = block.get_gravity_direction
            marble.gravity_timer = float("inf")
        if Effect.STICKY in effects:
            marble.mimic_sticky_eject = (
                block.effective_effect_eject_fraction(Effect.STICKY))
        if Effect.ACCELERATOR in effects:
            marble.mimic_acceleration = (
                block._get_angle_vector()
                * block.effective_effect_magnitude(Effect.ACCELERATOR))
        if Effect.CONVEYOR in effects:
            marble.mimic_belt = (
                block.get_belt_direction,
                block.effective_effect_magnitude(Effect.CONVEYOR))
        self._spawn_score_particle(marble.position[0], marble.position[1],
                                   "Mimic", ORANGE)
        return effects

    def _gild_block_for_level(self, block):
        """Midas Ball: make one block temporarily golden for this level.

        The block is doubled exactly as a golden item is (see
        Game._raise_item_quality / scale_item_magnitudes), and the effect is
        applied BEFORE this touch's scoring reads the block, so the fifth touch
        already pays golden. A block that is already golden, diamond, or already
        temporarily golden is left alone, and the temporary state is undone at
        the level boundary (see Game._end_midas_golden) or when the block is
        lifted off the board (see Game._refund_block).
        """
        if block is None or getattr(block, "midas_golden", False):
            return False
        if Quality.of(block) != Quality.NORMAL:
            return False
        block._midas_golden_state = {
            "scorer_amount": block.scorer_amount,
            "effect_amounts": dict(getattr(block, "effect_amounts", None) or {}),
            "_magnitudes": copy.deepcopy(getattr(block, "_magnitudes", None)),
            "_magnitude_steps": copy.deepcopy(
                getattr(block, "_magnitude_steps", None)),
            "quality": Quality.of(block),
        }
        self.scale_item_magnitudes(
            block, 2, label=Quality.name(Quality.GOLDEN).lower())
        block.quality = Quality.GOLDEN
        block.midas_golden = True
        self._spawn_block_particle(
            block, "Golden", Quality.color(Quality.GOLDEN) or YELLOW)
        return True

    def _restore_midas_golden_block(self, block):
        """Undo one block's temporary Midas gilding (see _gild_block_for_level)."""
        if not getattr(block, "midas_golden", False):
            return False
        state = getattr(block, "_midas_golden_state", None) or {}
        if "scorer_amount" in state:
            block.scorer_amount = state["scorer_amount"]
        block.effect_amounts = dict(state.get("effect_amounts") or {})
        block._magnitudes = copy.deepcopy(state.get("_magnitudes"))
        block._magnitude_steps = copy.deepcopy(state.get("_magnitude_steps"))
        block.quality = state.get("quality", Quality.NORMAL)
        block.midas_golden = False
        block._midas_golden_state = None
        return True

    def _end_midas_golden(self):
        """The LEVEL boundary ends every temporary Midas golden block."""
        for block in list(self.grid.values()):
            self._restore_midas_golden_block(block)

    def _spawn_marble_copy(self, marble, velocity, particle="Copy",
                           sound=True):
        """Add a full copy of ``marble`` flying at ``velocity``.

        Both the Splitter and bbaallll's timed duplicate build their copy
        through this one door, so the copy inherits the same look, type rules
        and score as its parent (see Game._split_marble).
        """
        if len(self.marbles) >= MAX_MARBLES:
            return None
        copy_marble = Marble(float(marble.position[0]),
                             float(marble.position[1]))
        copy_marble.set_history_frames(self._procrastination_history_frames())
        # The copy inherits the marble's look and behavior (type, colors, mass,
        # bounciness, radius, size changes) and this run's trial state, so the
        # two stay identical apart from their velocity.
        copy_marble.marble_type = marble.marble_type
        copy_marble.color, copy_marble.color2 = marble.base_colors()
        copy_marble.bouncy = marble.bouncy
        copy_marble.restitution = marble.restitution
        copy_marble.mass = marble.mass
        copy_marble.size = marble.size
        copy_marble.dead_zone = getattr(marble, "dead_zone", False)
        copy_marble.dead_zone_row = getattr(marble, "dead_zone_row", None)
        copy_marble.bouncy_castle = getattr(marble, "bouncy_castle", False)
        copy_marble.effect_mass_mult = getattr(marble, "effect_mass_mult", 1.0)
        copy_marble.start_block = getattr(marble, "start_block", None)
        copy_marble.retrigger_chance = getattr(marble, "retrigger_chance", 0.0)
        copy_marble.retrigger_period = getattr(marble, "retrigger_period", 0)
        copy_marble.retrigger_touches = 0
        copy_marble.duplicate_period = getattr(marble, "duplicate_period", 0.0)
        copy_marble.duplicate_timer = 0.0
        copy_marble.gild_period = getattr(marble, "gild_period", 0)
        copy_marble.gild_touches = 0
        copy_marble.mimic = getattr(marble, "mimic", False)
        copy_marble.mimic_done = getattr(marble, "mimic_done", False)
        copy_marble.mimic_effects = set(
            getattr(marble, "mimic_effects", ()) or ())
        copy_marble.mimic_magnitudes = dict(
            getattr(marble, "mimic_magnitudes", None) or {})
        copy_marble.mimic_sticky_eject = getattr(
            marble, "mimic_sticky_eject", 0.0)
        copy_marble.mimic_bouncy = getattr(marble, "mimic_bouncy", None)
        copy_marble.mimic_acceleration = getattr(
            marble, "mimic_acceleration", None)
        copy_marble.mimic_belt = getattr(marble, "mimic_belt", None)
        copy_marble.collision_cash = getattr(marble, "collision_cash", 0)
        copy_marble.hex_period = getattr(marble, "hex_period", 0)
        copy_marble.hex_hits = 0
        if Effect.PHASE in copy_marble.mimic_effects:
            copy_marble.phase_timer = float("inf")
        if Effect.GRAVITY in copy_marble.mimic_effects:
            copy_marble.gravity_dir_override = getattr(
                marble, "gravity_dir_override", None)
            copy_marble.gravity_timer = float("inf")
        # Both halves are worth what the whole marble was worth: a split copy
        # carries its parent's chips and mult and scores on from there.
        copy_marble.chips = marble.chips
        copy_marble.mult = marble.mult
        # The keys the half came from its parent carrying: a split copy is a full
        # marble, so a key one half collected still opens its lock for it (see
        # _gate_key_and_lock).
        copy_marble.collected_keys = set(marble.collected_keys)
        copy_marble.velocity = np.array(velocity, dtype=float)
        self.marbles.append(copy_marble)
        self._spawn_score_particle(marble.position[0], marble.position[1],
                                   particle, ORANGE)
        if sound:
            sounds.play_mech()
        return copy_marble

    def _update_marble_duplication(self, dt):
        """bbaallll: every rolling copy makes another copy every 3 seconds.

        Each marble's own clock is advanced; at the period it spawns a full copy
        (the new copy starts its own clock at zero) and carries the remainder.
        The board's MAX_MARBLES cap still applies.
        """
        for marble in list(self.marbles):
            period = float(getattr(marble, "duplicate_period", 0.0) or 0.0)
            if period <= 0 or getattr(marble, "finished", False):
                continue
            marble.duplicate_timer += max(0.0, float(dt))
            while marble.duplicate_timer + 1e-9 >= period:
                if len(self.marbles) >= MAX_MARBLES:
                    marble.duplicate_timer = period
                    break
                marble.duplicate_timer = max(0.0, marble.duplicate_timer - period)
                if self._spawn_marble_copy(
                        marble, marble.velocity, particle="Duplicate") is None:
                    break

    def _shatter_marble(self, marble):
        """A Glass Ball's one big blow is spent: it breaks and is gone.

        Removed the way a devourer's meal is (see _swallow_marble): the marble
        leaves the run for good, so a shattering marble is a real trade — one
        triple blow instead of a marble that keeps flying.
        """
        if marble not in self.marbles:
            return
        self.marbles.remove(marble)
        self._spawn_score_particle(marble.position[0], marble.position[1],
                                   "Shattered", (190, 245, 240))
        sounds.play_mech()

    def _damage_enemy(self, marble, enemy):
        """Deal this marble's score to an enemy, then HALVE what it is worth.

        The marble pays with everything it has built: ``chips * mult`` is the
        damage. A blow used to wipe the marble's chips and mult outright; it now
        HALVES both instead (user request: "make the score halve chips and halve
        score on collision with an enemy instead of setting both to 0"), so a
        marble keeps half of what it had built — and the next blow lands for a
        quarter of this one, since both factors are halved. The BLUNT INSTRUMENT
        whole card replaces that half with its own loss magnitude (0.1x of each
        by default: the marble keeps 90%), so the blow still counts for
        everything it was worth while costing the marble far less. An ARMOURED
        enemy ignores damage once its hits are used up, and a MUNCHER swallows
        the marble that touched it either way. Both of those are the enemy's
        SCORER (user request: "behaviors that are integral to an enemy's
        behavior ... should be incorporated into the enemy scorer"), so a player
        can never take them off the block by disassembling it.
        """
        damage = max(float(marble.chips) * float(marble.mult), 0.0)
        # The Glass Ball's ONE big blow: it pays GLASS_BALL_DAMAGE_FACTOR times
        # what it was worth, and then it breaks (see _shatter_marble below).
        glass_blow = (getattr(marble, "shatters", False)
                      and not getattr(marble, "shattered", False))
        if glass_blow:
            marble.shattered = True
            damage *= GLASS_BALL_DAMAGE_FACTOR
        # The blow costs the marble most of what it is worth — it HALVES its
        # chips and mult — unless Blunt Instrument is in the card area, which
        # makes it lose its own magnitude (0.1x of each: kept x0.9; user
        # request: "instead of blunt instrument making marbles keep all of their
        # chips and mult after collision, make it lose 0.1x of each (that is,
        # multiply each chips and mult by 0.9), where 0.1 is its magnitude"),
        # or the marble is itself a BLUNT BALL, which shaves only a tenth off
        # each (user request: "Make the 'blunt' marble multiply the chips and
        # mult by 0.9 instead of 1"). See Card.BLUNT_INSTRUMENT /
        # MARBLE_STATS "keeps".
        if self._has_card(Card.BLUNT_INSTRUMENT):
            loss = self.card_magnitude(Card.BLUNT_INSTRUMENT, "loss")
            keep = max(0.0, 1.0 - loss)
        elif getattr(marble, "keeps_value", False):
            keep = float(marble.keeps_value)     # the Blunt Ball: 0.9
        else:
            keep = 0.5                            # every other marble: half
        marble.chips = float(marble.chips) * keep
        marble.mult = float(marble.mult) * keep
        self._spawn_block_particle(
            enemy, self._particle_amount_text(damage), ORANGE)
        sounds.play_mech()
        if enemy.can_be_hit():
            enemy.hp -= damage
            enemy.hit_flash = 0.35
            if enemy.hits_left is not None:
                enemy.hits_left -= 1
            if enemy.hp <= 0:
                self._defeat_enemy(enemy)
        if Scorer.is_muncher(enemy.scorer):
            self._swallow_marble(marble)
        elif glass_blow:
            # Its one blow is spent, so the Glass Ball breaks (a muncher already
            # took it, which is why this is the other branch).
            self._shatter_marble(marble)
        if getattr(marble, "ghost", False) and marble in self.marbles:
            # A Ghost Ball slips back out of the world for a moment after every
            # blow it lands, so it can drift out of a corner it would otherwise
            # bounce around in (see MARBLE_STATS "ghost").
            marble.phase_timer = max(marble.phase_timer, GHOST_PHASE_AFTER_HIT)

    def _defeat_enemy(self, enemy):
        """Take a killed enemy off the board.

        This is the ONLY way an enemy is settled towards a level's win: a marble
        dealt it damage (user request: "you can only win if the enemy is destroyed
        ... this can only happen when a marble deals damage to it"). The plan
        entry it stood for is marked spent so a later layout pass cannot deal it
        while this attempt lasts — but a run RESET deals it again, because the
        kill belongs to the attempt and not to the level visit (user request:
        "enemies should reappear when the run is reset"; see
        Game._restore_enemy_cast). An enemy the PLAYER built (a disassembled one
        put back together) takes the block and the item it was built from with it.

        A kill also PAYS, if the player holds a BOUNTY card: every foe destroyed
        is worth MAGNITUDES.BOUNTY_CASH per copy (user request: a card that pays
        for the fight — the catalogue had nothing that reached an enemy at all).
        The cash goes through the run's own ledger, so resetting the roll takes
        it back with the rest of the run's winnings (see reset_run).
        """
        enemy.alive = False
        if self.grid.get((enemy.x, enemy.y)) is enemy:
            del self.grid[(enemy.x, enemy.y)]
        index = getattr(enemy, "plan_index", None)
        if index is not None:
            self.spent_enemies.add(index)
        if getattr(enemy, "source_item", None) is not None:
            self._forget_item(enemy)
            self._release_block_item(enemy)
        self.enemies_defeated += 1
        bounty = self.card_magnitude(Card.BOUNTY, "cash")
        if bounty > 0:
            self.cash += bounty
            self.run_cash_gained += bounty
            self._spawn_block_particle(enemy, f"${bounty:g}", YELLOW)
        sounds.play_mech()

    def _swallow_marble(self, marble):
        """A devourer eats the marble: it is gone from this run for good."""
        if marble in self.marbles:
            self.marbles.remove(marble)
        self._spawn_score_particle(marble.position[0], marble.position[1],
                                   "Eaten", RED)

    def _handle_block_contacts(self, blocks):
        if not self.run_active and not self.run_complete:
            return

        # Iterate over a snapshot: a splitter block adds a marble to
        # self.marbles while this loop runs (the copy is first simulated on the
        # next frame).
        for marble in list(self.marbles):
            # Whatever this marble touches pays into ITS chips and mult (see
            # Game.score_chips), so a card or token payoff fired from its
            # contacts lands on the same marble as the block scorers do.
            self._score_marble = marble
            # Locked-board walls are physical but never score: they are filtered
            # out here so they don't fire quick cards, count as touches, score,
            # or read as the first/last contacted block.
            contacts = [b for b in marble.collisions_this_tick
                        if not getattr(b, "is_board_wall", False)]
            last_contacts = list(marble.collisions_last_tick)
            # An ENEMY is fought, not scored: the marble deals its score to the
            # enemy as damage (chips x mult) and then has both HALVED (user
            # request: "make the score halve chips and halve score on collision
            # with an enemy instead of setting both to 0"), and the enemy is
            # dropped from this list so the scoring path below never sees it.
            enemies = [b for b in contacts if getattr(b, "is_enemy", False)]
            if enemies:
                for enemy in enemies:
                    self._damage_enemy(marble, enemy)
                contacts = [b for b in contacts
                            if not getattr(b, "is_enemy", False)]
                if not contacts:
                    continue
            # Quick cards armed by an earlier condition (their condition was
            # satisfied) pay now: the reward uses THIS (the next) block's hit
            # speed, exactly like a Quick block scorer — the card's own rate of
            # mult per px/s, paid into the MULT (user request: "make the 'quick'
            # scorer pay mult instead of chips, proportional to the speed of the
            # marble when it hits the block ... Make that proportion (ex. 0.01)
            # that block's magnitude").
            if self.armed_quick and any(b not in last_contacts for b in contacts):
                speed = max(np.linalg.norm(marble.velocity),
                            getattr(marble, "recent_speed", 0.0))
                for card in list(self.armed_quick):
                    self.armed_quick.discard(card)
                    rate = (getattr(card, "amount", 0)
                            or Scorer.DEFAULT_AMOUNT.get(Scorer.QUICK, 0))
                    gained = speed * rate
                    if gained <= 0:
                        continue
                    self.score_mult += gained
                    self._spawn_card_particle(
                        card, self._particle_amount_text(gained), BLUE)
            for block in contacts:
                # Every block the marble touches this run contributes its type
                # to the end-of-run cash award (unique shapes/effects/scorers).
                if block.shape != Shape.RECT:
                    self.touched_shapes.add(block.shape)
                for e in block.effects:
                    if e != Effect.NONE:
                        self.touched_effects.add(e)
                if block.scorer != Scorer.START and block.scorer != Scorer.FINISH:
                    self.touched_scorers.add(block.scorer)
                # Shape/effect cards: each fresh collision with a matching
                # block grants +4 mult (once per collision, not every frame).
                if block not in last_contacts:
                    # A Key opens its matching Locks: a marble passing through a
                    # key block opens every lock block sharing its key number
                    # for the rest of this run.
                    if block_shape(block) == Shape.KEY:
                        self._unlock_matching_locks(block)
                    # Gate: passing through a Key remembers it on the marble, and
                    # passing that key's opened Lock pays chips (see
                    # _gate_key_and_lock).
                    self._gate_key_and_lock(marble, block)
                    # Sound the impact: every real effect on the block rings its
                    # own sound (a plain effect-less block rings the neutral
                    # one), so the player hears what the marble just hit.
                    impacts = [e for e in block.effects if e != Effect.NONE]
                    if impacts:
                        for e in impacts:
                            sounds.play_effect(e)
                    else:
                        sounds.play_effect(Effect.NONE)
                    # The repeats-only trial counts DISTINCT fresh touches per
                    # type (a type qualifies once it's been touched twice).
                    self._count_fresh_touch(block)
                    # Brain Loop: a fresh touch of a Sticky block may hand over
                    # a random action (see _brain_loop_roll).
                    self._brain_loop_roll(block)
                    # The MARBLE's own rules: a Gum Ball sticks here, a Splitter
                    # Ball halves itself here (see _apply_marble_touch).
                    self._apply_marble_touch(marble, block)
                    # Track the run's first/last freshly-contacted blocks for
                    # Effective cards (Start cards check the first block after
                    # the start; End cards check the last block before the
                    # finish). Start/FINISH roles are not "blocks hit".
                    if (block.scorer != Scorer.START
                            and block.scorer != Scorer.FINISH):
                        if self._first_contact_block is None:
                            self._first_contact_block = block
                            # Nothing fires here any more: a start-condition card
                            # with a block-relative payoff (Effective, Summit,
                            # Airball) used to wait for the run's first block,
                            # and no card does — the named cards read the run's
                            # board, cash, cards and time, and every card that
                            # needs a block fires on a collision. The FIRST
                            # contact is still remembered (Effective Checks
                            # below read it).
                        # Echo reads the block touched just before this one, so
                        # remember the current last block before overwriting it;
                        # Rally counts every fresh touch this run.
                        self._prev_contact_block = self._last_contact_block
                        self._last_contact_block = block
                        self.run_fresh_touches += 1
                        # The Fountain card's pipe streak: this fresh contact
                        # either extends the run's run of pipe-group blocks or
                        # breaks it (see _count_pipe_streak).
                        self._count_pipe_streak(block)
                        # Remember the run's opening blocks (in touch order) for
                        # Pedestal (retrigger the first few) and Watch (only
                        # these may score). Distinct blocks only: with two
                        # marbles the same block can be freshly touched twice,
                        # and that must not use up two slots. The list is
                        # capped, so a long run never grows it.
                        if (len(self.run_first_blocks) < WATCH_BLOCK_LIMIT
                                and block not in self.run_first_blocks):
                            self.run_first_blocks.append(block)
                        # The touching marble's airborne streak at this fresh
                        # contact: Airball end-condition cards reward the streak
                        # before the run's last block was touched, and an
                        # Airball fragile card rewards the streak before the
                        # broken block itself was touched.
                        self._last_contact_air = marble.air_streak
                        self._last_contact_speed = max(
                            float(np.linalg.norm(marble.velocity)),
                            getattr(marble, "recent_speed", 0.0))
                        block.touch_air_streak = marble.air_streak
                    self._apply_cards_on_collision(block, marble)
                if block.scorer == Scorer.FINISH:
                    if not getattr(marble, "finished", False):
                        # The marble reached the finish: a gold burst where it
                        # landed, once per marble (see juice.BURSTS). It is
                        # drawn under the marble like every other burst, so the
                        # ball sitting on the finish stays readable.
                        self._emit_fx("finish", block.rect.centerx,
                                      block.rect.centery)
                    marble.finished = True
                    continue
                # Scoring fires on the edge of a touch (block not touched last
                # tick) and only while the block still has triggers left. Each
                # block can score at most its trigger limit (once) per run.
                if block in last_contacts:
                    continue
                if block.triggers_left <= 0:
                    continue
                if self._apply_block_score_effect(marble, block):
                    block.triggers_left = max(0, block.triggers_left - 1)
                    # A portal shares its count with the ONE partner the marble
                    # travelled to (and nobody else — see
                    # _sync_portal_pair_triggers).
                    self._sync_portal_pair_triggers(block, blocks, marble=marble)
                    # A splitter splits the marble once per trigger: the copy is
                    # flung out along -reflect(v, n) (see _split_marble).
                    if (block.has_effect(Effect.SPLITTER)
                            or Effect.SPLITTER in getattr(
                                marble, "mimic_effects", ())):
                        self._split_marble(marble, block)
                    # The Pedestal whole card retriggers the scorer of the first
                    # few blocks the marble touches each run: a free second
                    # score that does not consume another trigger (the same
                    # shape as the 8 ball's retrigger below).
                    if (self._has_card(Card.PEDESTAL)
                            and block in self.run_first_blocks[
                                :int(self.card_magnitude(Card.PEDESTAL, "blocks"))]):
                        self._apply_block_score_effect(marble, block)
                    # The 8 ball has a 1/4 chance to retrigger the block's
                    # scoring effect on collision — a free second score that
                    # does not consume another trigger. The roll comes from the
                    # RUN's own RNG (see run_rng), so replaying the run replays
                    # the same lucky retriggers rather than rerolling them. The
                    # chance is the marble type's own (components.MARBLE_STATS
                    # "retrigger": the 8 Ball rolls 0.25), so another marble can
                    # bring its own luck.
                    if (getattr(marble, "retrigger_chance", 0.0) > 0.0
                            and self.run_rng.random() < marble.retrigger_chance
                            and block.scorer in RETRIGGER_SCORERS):
                        self._apply_block_score_effect(marble, block)
                    # The Loaded Ball does the same by COUNT instead of by luck:
                    # every third block it scores off pays twice, which replays
                    # exactly like a coin flip does (see components.MARBLE_STATS
                    # "period").
                    period = getattr(marble, "retrigger_period", 0)
                    if period:
                        marble.retrigger_touches += 1
                        if (marble.retrigger_touches % period == 0
                                and block.scorer in RETRIGGER_SCORERS):
                            self._apply_block_score_effect(marble, block)

        self.score_total = self._compute_total_score()

        # A roll is over when every marble it released is home — or when there is
        # no marble left at all: a muncher ate the last one, or a Glass Ball broke
        # on its big blow (see _shatter_marble). Either way nothing more can
        # happen this roll, and without this an emptied board would leave the run
        # active with nothing flying in it.
        settled = (not self.marbles
                   or all(getattr(marble, "finished", False)
                          for marble in self.marbles))
        if self.run_active and settled:
            # Procrastination gets there late: the run's FIRST completion sends
            # it one second back in time, with every block trigger refilled, and
            # the marbles fly their last second again (see the method).
            if self._procrastination_rewind():
                return
            # The end-of-run steps settle the run before the total is worked
            # out: the Spirit tokens whose payoff is a MULTIPLIER fire first,
            # then the cards that read a finished run (Plane's air time,
            # Skater's slippery blocks, Fountain's pipe streaks, Island's
            # groups, Stencil's free slots, Connoisseur's rarities), and
            # finally the xMult those cards banked lands at once (see
            # _flush_run_xmult).
            self._apply_end_tokens()
            self._apply_cards_on_finish()
            self._flush_run_xmult()
            self.score_total = self._compute_total_score()
            # A run may only beat its required score once the xMult its cards
            # banked lands here (Stencil's x5 for the free card slots, an
            # end-of-run card's measured factor, a multiplier token, Tesseract's
            # saved reroll bonus): a
            # SCORER's xMult has already landed with the touch that fired it,
            # so the bank's cards are what this step settles. The run stops
            # being active below, so no frame of the run itself could have lit
            # the fire for a score that is only finished here. Seed the fire
            # with what that score deserves while the run still counts as
            # running, so a run cleared this way lights the board and then dies
            # down exactly like one that passed while playing (see _fire_target
            # / _update_fire).
            self.fire_intensity = max(self.fire_intensity, self._fire_target())
            # A roll that comes home without clearing the level ends that ROLL
            # and not the run (user request: "you roll again with another marble
            # (damage to enemies persists) until the level is cleared or you run
            # out of marbles"). The marble is spent, everything this roll did to
            # the board stands, and the marble above it drops into the bottom
            # slot so T releases it at once (user request: "when the marble
            # reaches the finish, the player should be able to press t to
            # release a new marble") — so the run does not settle, no cash is
            # awarded and the result screen waits. The roll that finishes the
            # level's last enemy is the one that ends the run. Running out of
            # marbles with enemies still owed is a LOST run: the level cannot be
            # cleared any more, so it falls through to the end-of-run path below.
            #
            # An ENDLESS wave owes no foes (see below), so its reason to roll
            # again is its SCORE: the wave's marbles are its moves, and the run
            # passes on what all of them added up to (user request: "just add up
            # the score when all marbles reach the finish") — so it keeps going
            # while the column still holds one, each roll's payoff added to the
            # ones before it (see _compute_total_score), and ends when the column
            # runs dry.
            #
            # An ADVENTURE level rolls again for as long as it OWES foes, the
            # same as an endless wave does for as long as it has marbles (user
            # report: "In endless mode, the player can repeatedly press t to
            # release marbles. In adventure mode, there is no way to release
            # multiple marbles and have multiple rolls in one level"). It used to
            # stop rolling the moment its SCORE had cleared it, which — with the
            # run's base pair already past the first level's target — ended every
            # level on its first marble. The score a roll passes is not the
            # level's END: it is the RESULT the level is recorded with when it
            # does end (see `cleared` below), while the foes it still owes are
            # what the player rolls the next marble at.
            score_cleared = self.score_beats_target()
            still_rolling = (self._rolls_left()
                             and (self.is_endless()
                                  or self.enemies_owed() > 0))
            if still_rolling:
                self._end_roll()
                return
            self._note_settled_roll()
            self.armed_quick.clear()
            self.run_active = False
            self.run_complete = True
            tutorial.ensure_reached("level")
            self._sync_tutorial_message()
            # ``bool(...)`` keeps the result a native Python bool (a numpy
            # comparison would store a numpy.bool_ that breaks JSON saves).
            # An ENDLESS run has no foes to clear any more (user request: "in
            # endless mode, remove enemies for now and just add up the score
            # when all marbles reach the finish: the player passes if that score
            # exceeds the requirement"), so its marbles settling IS the run's
            # end — reached once the column has no marble left to release (see
            # still_rolling above) — and the run passes on the SCORE the settled
            # marbles added up to (see _compute_total_score, which already sums
            # every marble's chips x mult) against the run's own required score.
            #
            # An ADVENTURE level is WON by clearing its enemies — or by its SCORE
            # reaching the target (user request: "when the big number that shows
            # the score the player has achieved on a level is greater than the
            # required score, the level should be treated as cleared, and the run
            # dot ui should show a green dot"): either one clears the level, and
            # the dot the run leaves behind is green. That score is the level's
            # RESULT, though, not its length: the level rolls on for as long as it
            # owes a foe (see still_rolling above), so a score that passed on the
            # first marble makes the level a win, never a one-roll level. An
            # enemy is defeated only by a marble's
            # damage (user request: "you can only win if the enemy is destroyed,
            # not if it is disassembled. this can only happen when a marble deals
            # damage to it"), so the debt is counted in KILLS — see
            # Game.enemies_owed — not in heads left on the board, which
            # disassembling could empty. A debt still owed with the score short
            # means the level is not won: the foe is either still standing (kill
            # it) or in the player's hands as parts (rebuild it and kill that —
            # see _disassemble_block), and the player who does not want to pay it
            # presses Y, which counts the level as lost — or, once its score has
            # cleared it, moves on with the WIN (see Game._give_up_level).
            if self.is_endless():
                cleared = score_cleared
            else:
                cleared = self.enemies_owed() <= 0 or score_cleared
            self.run_cleared = cleared
            self.run_results.append(cleared)
            self._award_cash()
            if cleared:
                self.runs_cleared += 1
                # Beating a run with a trial reveals it in the collection (both
                # of them, on a difficulty-5 run — see active_trials).
                for trial in self.active_trials:
                    self._discover_trial(trial)
            else:
                self.failed_runs += 1
            # The run is done but progression is deferred: the player presses Y
            # (or clicks CONTINUE) to move on to the next run.
            self.awaiting_after_run = True
