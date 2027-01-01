"""Paying a run's score: xMult, the random outputs an item rolled, the
Procrastination rewind, the Deal breaker and Watch blocks, and block scoring."""


import numpy as np

import cards
import components
import sounds
from components import (
    MAGNITUDES,
    Card,
    Effect,
    Modifier,
    Passive,
    Scorer,
    Trial,
    _plural,
    card_scorer,
    points_text,
    resource_points_for,
    signed_amount,
)
from config import *
from rolling import *


class PayoffsMixin:
    """Paying a run's score: xMult, the random outputs an item rolled,
    Procrastination, Deal breaker, Watch and the block payoffs."""


    def _apply_passive_items(self):
        """Pay every UNPLAYABLE item the player owns ON THE BOARD, at the start
        of the run.

        User request: "add an item, 'concrete', that gives +30 chips at the start
        of the run, and is passive." A passive is read exactly where a card's
        start effect fires (see cards.apply_cards): its payoff is one scorer and
        one magnitude (components.Passive.PAYOFFS), so chips add to the run's
        chips, mult to its mult, and an xMult factor multiplies the multiplier.

        An unplayable item only acts while it IS on the board (user request:
        "make the effects of unplayable cards only apply when they are on the
        board"): a passive waiting in the deck is the player's, but it is not in
        play, so it pays nothing (see Game._card_live for the same rule on whole
        cards).

        The magnitude paid is the ITEM's own amount, not the table's: every item
        carries one, so a Concrete the golem folded together with another really
        adds 60 (see Game._item_magnitudes).
        """
        for item in self.owned_items():
            if getattr(item, "kind", None) != "passive":
                continue
            if self.item_cell(item) is None:
                # In the deck, not on the board: not in play.
                continue
            scorer, table_amount = Passive.payoff(item.value)
            amount = item.amount if item.amount else table_amount
            if scorer == Scorer.CHIPS_ADD:
                self.score_chips += amount
            elif scorer == Scorer.MULT_ADD:
                self.score_mult += amount
            elif scorer == Scorer.MULT_MUL:
                self._apply_xmult(amount)

    def _buff_carriers(self):
        """Every object a start-of-run graft can ride on, ONCE each.

        A graft is written on the item the player OWNS and on the block that
        stands for it (see Game._add_item_modifier), so walking both would pay it
        twice: the ITEM is what pays, and a block only pays for ITSELF when no
        owned item stands behind it — a block an effect put down (a Mime's copy)
        or an orphan whose item the player has since lost (see
        Game._release_block_item). User report: "the action '+mult' doesn't work.
        I tried using it on a pipe splitter +mult block and it had no effect on
        that block" — the graft reached the block and nothing was reading it.

        An UNPLAYABLE item — a whole card or a passive — carries it only while it
        is on the board (user request: "make the effects of unplayable cards only
        apply when they are on the board"): a graft is that item's effect, so one
        waiting in the deck pays nothing, exactly as the card's own effect does
        (see Game._card_live).
        """
        carriers = []
        for item in self.owned_items():
            kind = getattr(item, "kind", None)
            if kind in ("card", "passive") and self.item_cell(item) is None:
                continue
            carriers.append(item)
        for block in self.board_blocks():
            source = getattr(block, "source_item", None)
            if source is None or not self.owns_item(source):
                carriers.append(block)
        return carriers

    def _apply_item_buffs(self):
        """Pay every start-of-run BUFF the player owns, at the start of the run.

        User request: "'+mult': gives target block or card 'run start -> +4
        mult'. '+chips': gives target block or card 'run start -> +30 chips'".
        A buff is a modifier (see Modifier.BUFF_CHIPS / BUFF_MULT), so ANY item
        can carry one — a block in the deck, a card, a tool — and it pays for as
        many stacks as it holds, at the same moment a passive item's payoff and a
        card's start effect fire (see _apply_passive_items / cards.apply_cards).

        The two payoffs that complete the family pay here too, because a run
        START is when both of them are worth having (user request: "finish the
        payoff family. These are +xMult, +reroll, and +cash"): an xMult graft
        BANKS its factor (see _apply_xmult, so it lands with every other start
        multiplier at the run's end) and a Reroll graft really deals the Reroll
        card, through the one door every reroll mechanic uses (see
        _spawn_reroll_cards). The cash graft is the odd one out: money is counted
        when a run SETTLES, so it pays in _award_cash instead.

        What is walked is _buff_carriers — the items the player owns plus the
        blocks that are their own item — so a graft on a BUILT block pays without
        a block and its item ever paying twice.
        """
        rerolls = 0
        for item in self._buff_carriers():
            # A graft's magnitude rides the item, and an item that stands for a
            # BLOCK is worth it at that block's height (user request: "multiply
            # all of its magnitudes (this includes its effect and scorer
            # magnitudes, along with its modifiers' magnitudes)"; see
            # height_factor_for).
            factor = self.height_factor_for(item)
            chips = Modifier.stacks(item, Modifier.BUFF_CHIPS)
            if chips:
                self.score_chips += MAGNITUDES.BUFF_CHIPS * chips * factor
            mult = Modifier.stacks(item, Modifier.BUFF_MULT)
            if mult:
                self.score_mult += MAGNITUDES.BUFF_MULT * mult * factor
            xmult = Modifier.stacks(item, Modifier.BUFF_XMULT)
            if xmult:
                # One graft is ×(1 + 0.25), so two on different items compound
                # exactly as two xMult cards do, and two stacks on one item read
                # as one ×1.5 graft.
                self._apply_xmult(1.0 + MAGNITUDES.BUFF_XMULT * xmult * factor)
            rerolls += int(MAGNITUDES.BUFF_REROLL
                           * Modifier.stacks(item, Modifier.BUFF_REROLL))
        if rerolls:
            # Run-granted, like a Fresh hit's cards: a roll reset
            # gives them back rather than keeping them (see
            # _take_back_run_rerolls), and the next run's start deals them again.
            self._spawn_reroll_cards(rerolls, run_granted=True)

    def _apply_xmult(self, factor):
        """Bank a run-END xMult reward: the multiplier is multiplied by it later.

        Only the payoffs that belong to the run's END bank here — the xMult
        CARDS (Explorer, Skater, Fountain, Island, Stencil and the other
        measured cards, a Colossus or match-group xMult card, the Grace card's
        bonus, the Wrecking Ball's permanent bonus) and an xMult Spirit token.
        They record their factor here instead of touching the multiplier where
        they fired, and the whole product lands when the run ends (see
        _flush_run_xmult).

        A SCORER never banks: a block's own xMult payoff lands with the
        collision that fired it, because a scorer pays out when the marble
        touches it (see _apply_xmult_now).

        Every banking call multiplies into the same pending product, so
        repeated triggers still compound exponentially (two different cards'
        factors stack), and the particle still pops where it fired so the
        player sees it register. Returns the factor, which is the figure that
        particle shows.
        """
        self.run_xmult_pending *= factor
        return factor

    def _flush_run_xmult(self):
        """Apply the run's banked xMult product, once, as the run settles.

        Called by the run's finish path after the end-of-run cards have paid, so
        every xMult the run BANKED (the xMult and token cards alike, see
        _apply_xmult) lands in the same place: the multiplier is multiplied
        ONCE by the pending product before the total score is computed. Nothing
        banked (the common case, a product of exactly 1.0) pops nothing.
        """
        factor = self.run_xmult_pending
        self.run_xmult_pending = 1.0
        if factor == 1.0:
            return
        self._apply_xmult_now(factor)
        fx, fy = cards.run_finish_pos(self)
        self._spawn_score_particle(fx, fy, self._particle_amount_text(factor), RED)

    def _apply_xmult_now(self, factor):
        """Multiply the multiplier by ``factor`` this instant.

        This is how a SCORER pays: its multiplier lands where it fires — the
        collision that set it off (see _apply_block_score_effect), the Echo
        block re-firing it, or the token firing it — so the multiplier readout
        moves while the run plays, exactly as the scorer's own description
        ("Multiplies the multiplier by 3 when touched") says.

        The run-END settlements also come through here: the banked product the
        cards left (_flush_run_xmult) and the permanent bonuses the Wrecking
        Ball and Tesseract cards carry into a run.
        """
        self.score_mult *= factor
        return factor

    def _roll_random_output(self, scorer, item=None):
        """Pre-roll the result of a random-output scorer for this run.

        Lucky makes two independent rolls (a 0.33 chance of +20 mult and a
        separate 0.11 chance of $40 — it can win both, either, or neither);
        Random picks one of three rewards (+35 chips, +5 mult, +0.3 xMult),
        with the Rigged Casino card shifting the odds to chips:mult:xMult =
        1:3:9 instead of even thirds.

        Lucky's two chances are the scorer's own magnitudes (see
        Scorer.MAGNITUDES), read off the block that rolls them — user request:
        "for all fractions that an item contains ..., convert that fraction
        into a decimal and make that decimal a magnitude"; they were 1/3 and
        1/9. A composed Lucky card carries those slots too (see
        item_magnitude_slots), so it rolls the chances it carries. The block's
        HEIGHT multiplies them like every other magnitude it carries (see
        _scorer_slot_amount), so a Lucky block up high rolls its two chances
        more often.

        The dice are the RUN's own (Game.run_rng, seeded from ``run_seed`` and
        re-seeded whenever the run is laid out again) — user request: "make sure
        that the randomized rolls of the 'lucky' and 'random' scorers stay the
        same for each roll". That is the rule every other random output follows
        (the trial's picks, Glitch's units, the 8 ball's retrigger, Brain Loop's
        roll): a roll that is replayed rolls the same luck it had the first
        time, instead of drawing a fresh one off the global stream.
        """
        if scorer == Scorer.LUCKY:
            scale = getattr(item, "height_factor", 1.0)
            mult_chance = ((components.item_magnitude(item, "chance_mult")
                            or MAGNITUDES.LUCKY_MULT_CHANCE) * scale)
            cash_chance = ((components.item_magnitude(item, "chance_cash")
                            or MAGNITUDES.LUCKY_CASH_CHANCE) * scale)
            return {"mult": self.run_rng.random() < mult_chance,
                    "cash": self.run_rng.random() < cash_chance}
        roll = self.run_rng.random()
        # The odds multiplier: each step up the ladder (chips -> mult -> xMult)
        # is this much likelier than the one below, and the shares are
        # normalised. Even thirds without the card (odds 1), then 1:3:9.
        odds = self.card_magnitude(Card.RIGGED_CASINO, "odds") or 1.0
        total = 1 + odds + odds * odds
        reward = 0 if roll < 1 / total else (1 if roll < (1 + odds) / total else 2)
        return {"reward": reward}

    def _run_random_result(self, item, scorer):
        """This run's pre-rolled result for a random-output scorer item.

        The result is chosen when the run is set up (see
        _roll_run_random_outputs) and kept on the item, tagged with the run it
        belongs to, so a scorer that triggers several times repeats the same
        result and REPLAYING the run — rushing R or pressing T — replays it
        exactly instead of rerolling it. An item that
        entered play after the opening roll (a block placed or a card bought
        mid-run) rolls on its first trigger instead. The roll travels with the
        block the player BUILT (see _place_block_at / _refund_block), so moving
        a Random block on the board — or erasing it and putting it down again —
        keeps the reward it already had rather than drawing a new one.
        """
        rolls = getattr(item, "random_rolls", None)
        if (rolls is None or rolls.get("scorer") != scorer
                or rolls.get("run") not in (self.run_number, KEPT_ROLL_RUN)):
            rolls = self._set_run_random_result(item, scorer)
        return rolls

    def _roll_kept_reward(self, block):
        """Decide a sacrificed Random/Lucky block's reward, once and for good.

        A Spirit token keeps a whole block, and a Random/Lucky block's reward is
        part of what the player built: the token pays the SAME outcome for every
        run it covers, so replaying the run it was won in — or loading a save —
        can never reroll what the token gives. The roll is tagged KEPT_ROLL_RUN
        rather than a run number, which is what makes it never stale (see
        _run_random_result).
        """
        if block.scorer in (Scorer.LUCKY, Scorer.RANDOM):
            self._set_run_random_result(block, block.scorer, run=KEPT_ROLL_RUN)
        return block

    def _set_run_random_result(self, item, scorer, run=None):
        """Draw a fresh result for an item, replacing any earlier roll.

        ``run`` tags the roll with the run it belongs to (the default: this
        run), or with KEPT_ROLL_RUN for a Spirit token's block, whose reward is
        decided when the block is sacrificed and then stands for every run (see
        _roll_kept_reward).
        """
        rolls = self._roll_random_output(scorer, item)
        rolls["scorer"] = scorer
        # The run the roll was made for: a roll from an earlier run is stale and
        # is redrawn, but a roll made for THIS run survives every replay of it —
        # and a KEPT roll is never stale at all.
        rolls["run"] = self.run_number if run is None else run
        item.random_rolls = rolls
        return rolls

    def _roll_run_random_outputs(self):
        """Choose every random-output scorer's result before the run starts.

        Lucky and Random blocks on the board, and Lucky/Random cards in the card
        area, all get their result for the coming run up front, so nothing about
        their outcome depends on when they happen to trigger. An item that
        ALREADY carries this run's result keeps it: these rolls are decided once
        per run (run_seed / _run_random_result), and replaying the run — R or T
        — is not a chance to roll them again.
        """
        for block in self.board_blocks():
            if (block.scorer in (Scorer.LUCKY, Scorer.RANDOM)
                    and getattr(block, "random_rolls", {}).get("run") != self.run_number):
                self._set_run_random_result(block, block.scorer)
        for card in self.cards:
            card_scorer_value = card_scorer(card.value)
            if (card_scorer_value in (Scorer.RANDOM, Scorer.LUCKY)
                    and getattr(card, "random_rolls", {}).get("run") != self.run_number):
                self._set_run_random_result(card, card_scorer_value)

    def _procrastination_history_frames(self):
        """Frames of motion history each marble keeps for Procrastination.

        Its magnitude is the seconds a rewind reaches back (1.0 by default), so
        every activation that applies right now is read and the marble's
        history is sized for the longest (see Marble.set_history_frames). A run
        with no Procrastination keeps the catalogue's one second.
        """
        step = self._roll_dt()
        frames = max(1, round(PROCRASTINATION_REWIND_SECONDS / step))
        for index in self._card_activations(Card.PROCRASTINATION):
            source = cards._card_effect_source(self, index)
            seconds = (components.item_magnitude(source, "seconds")
                       if source is not None
                       else MAGNITUDES.PROCRASTINATION_REWIND_SECONDS)
            if seconds > 0:
                frames = max(frames, round(seconds / step))
        return frames

    def _procrastination_rewind(self):
        """Procrastination: hand the run back its last second (once per copy).

        Called when every marble has just finished. Instead of ending, the run
        rewinds: each marble returns to the motion state it had one second ago
        and flies again, and every block gets its full trigger count back, so
        the second that just ended is played again with the blocks able to
        score. The score, the measurements (distance travelled, air time) and
        the run clock keep their values: the run is simply one second longer.

        How far back a rewind reaches is the paying card's own magnitude
        (MAGNITUDES.PROCRASTINATION_REWIND_SECONDS, 1 — user request: "make
        procrastination's magnitude 1 (for 1 second rewinded)"), and the
        marble's history is sized for it when the marble is made (see
        _procrastination_history_frames / Marble.set_history_frames).

        EVERY copy of the card rewinds once, because a card activates once per
        copy the player owns: a second Procrastination, or a Blueprint that
        copies the first (see _card_activations), hands the run a second extra
        second — the run finishes again, and rewinds again, until the copies run
        out. Without that cap a rewound run could never end — the marbles would
        reach the finish again about a second later and rewind forever — so a
        copy the Card cutter has cut takes its rewind with it. A marble that
        finished further back than the rewind reaches was already resting on
        its finish back then, so it starts the replay there and finishes again
        immediately; the marble that ended the run replays its whole approach.

        Portal travel budgets (Effect.PORTAL's per-run activations) are not
        trigger counts and are left as they are; destroyed blocks stay
        destroyed — only trigger counts and the marbles' motion come back.

        The particle pops on the copy that PAYS, so a second copy is visibly the
        one paying for the second rewind. Returns True when the run was rewound
        (and is therefore still going).
        """
        payers = self._card_activations(Card.PROCRASTINATION)
        if self.procrastination_rewinds >= len(payers):
            return False
        index = payers[self.procrastination_rewinds]
        source = cards._card_effect_source(self, index)
        seconds = (components.item_magnitude(source, "seconds")
                   if source is not None
                   else MAGNITUDES.PROCRASTINATION_REWIND_SECONDS)
        seconds = max(0.0, float(seconds))
        self.procrastination_rewinds += 1
        frames = max(1, round(seconds / self._roll_dt()))
        # Every block can score its trigger limit again — the Concert card's
        # bonus and the Hands tied trial's cap included, exactly as a fresh run
        # would set it (see _trigger_limit).
        for block in self.board_blocks():
            block.triggers_left = self._trigger_limit(block)
        for marble in self.marbles:
            if marble.history:
                snapshot = marble.history[
                    max(0, len(marble.history) - 1 - frames)]
                marble.restore_motion_state(snapshot)
            # The stretch just rewound never happened, so its snapshots go too
            # (they are the future now) — and the marbles are flying again, so
            # the run is not over.
            marble.history.clear()
            marble.finished = False
        # With more than one copy to spend, the message says how many rewinds
        # are left, so a second copy reads as a second chance rather than a
        # repeat of the first.
        spent = ""
        if len(payers) > 1:
            spent = f" ({self.procrastination_rewinds} of {len(payers)})"
        self._set_shop_message(
            f"Procrastination{spent}: rewound {seconds:g} second{_plural(seconds)}"
            " — every block's triggers are back")
        self._spawn_card_particle(self.cards[index], f"-{seconds:g}s", BLUE)
        return True

    def _deal_breaker_gags(self):
        """True while the Deal breaker trial is stopping every block scoring.

        The trial's rule is "blocks never score until you sell a card": with it
        active and no sale yet, EVERY block scorer pays nothing. The trigger is
        still spent, so the block shows its used-up red state and a run cannot
        bank triggers.

        Selling any card frees the board — the sale is registered in
        _card_sold_message, the one place a card leaves by sale — and the
        freedom is PERMANENT: it is recorded on the game and saved with it,
        so a later Deal breaker run (or a reload) starts already free rather
        than gagged again.
        """
        return (self._has_trial(Trial.DEAL_BREAKER)
                and not self.card_sold)

    def _watch_blocks_out_of_play(self, block):
        """True when the Watch card stops this block from contributing score.

        Watch lets only the first WATCH_BLOCK_LIMIT distinct blocks the marble
        touches contribute score; every later block's scorer pays nothing (its
        trigger is still spent, like any block whose reward comes out zero).
        Watch gates BLOCK scorers only — collision cards still fire on the
        touch, so a Watch run stays a card-driven build.
        """
        if not self._has_card(Card.WATCH):
            return False
        # A Spirit token is a start-of-run card-like payoff, not a block the
        # marble touched, so Watch never gates it.
        if getattr(block, "is_token", False):
            return False
        return block not in self.run_first_blocks

    # ---- The units a state-dependent scorer pays for ------------------------
    # A scorer that pays per SOMETHING (a board unit, a Seed block, a
    # neighbouring block) reads its count from these, so the count the payoff
    # uses and the count the sidebar reports for it can never drift apart (see
    # _live_payoff_row). Each one takes the block the way the payoff branch
    # does; the position-free ones ignore it.

    def _roomy_units(self):
        """The unlocked board units a Roomy trigger pays for."""
        return len(self.unlocked_cells)

    def _seed_units(self):
        """The Seed blocks on the board a Seed trigger pays for (itself too)."""
        return sum(1 for b in self.board_blocks() if b.scorer == Scorer.SEED)

    def _summit_reference_row(self):
        """The row a Summit measures UP from: the bottommost START block's.

        User request: "Make the 'summit' scorer give some amount of mult
        proportional to how many rows higher that it is located than the
        bottommost start block, not the 'bottom row'." A run begins at the
        player's Start block (see Scorer.START), so THAT is the floor a mountain
        is measured from — put the Start high on the board and a Summit has to
        stand higher still before it pays anything.

        The LOWEST Start block wins when the board holds more than one (nothing
        stops a player building a second), so the reference is always the lowest
        floor the run could start from. A board with no Start block at all — the
        build phase of a first run, a bare test board — has nothing to measure
        from yet, and the board's bottom row is what this scorer meant before the
        rule changed: it is the one row every board has.
        """
        rows = [block.y for block in self.board_blocks()
                if block.scorer == Scorer.START]
        return max(rows) if rows else GRID_HEIGHT - 1

    def _summit_units(self, block):
        """The rows above the bottommost START block a Summit block pays for.

        The one measure behind both halves of the scorer: a Summit BLOCK pays it
        for its own square (see _apply_block_score_effect) and a Summit CARD
        pays it for the block its trigger handed it (see cards._fire_summit).
        """
        return max(0, self._summit_reference_row() - block.y)

    def _effective_units(self, block):
        """The (real) effects an Effective trigger pays for — one per effect.

        A block carries Effect.NONE when it has no effect at all (see Block), so
        a plain wall measures 0 and pays nothing. The count is read HERE so the
        payoff, the info box's live row and an Effective CARD all pay for the
        same number of effects (user request: "make the 'effective' scorer give
        +0.4 xmult for each effect its block has").
        """
        return sum(1 for effect in block.effects if effect != Effect.NONE)

    def _powerline_units(self, block):
        """The blocks in its row (itself included) a Powerline trigger pays for."""
        return sum(1 for b in self.board_blocks() if b.y == block.y)

    def _frontier_units(self, block):
        """The locked neighbours a Frontier trigger pays for.

        An unlocked (already settled) neighbour pays nothing. The board is
        infinite, so there is no "edge of the board" to pay for any more: every
        neighbour that is not unlocked is a locked square (the squares outside
        the window are locked too, which is why a block on the window's edge
        still pays one for the space beyond it).
        """
        units = 0
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if (block.x + dx, block.y + dy) not in self.unlocked_cells:
                units += 1
        return units

    def _cluster_units(self, block):
        """The orthogonally adjacent blocks (up/down/left/right) a Cluster
        trigger pays for — diagonals and its own cell do not count.

        Only BLOCKS are neighbours: a component lying on a square is part of the
        workbench, not part of the cluster (see Game.ensure_board_cells)."""
        neighbours = {(near.x, near.y) for near in self.board_blocks()}
        return sum(1 for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                   if (block.x + dx, block.y + dy) in neighbours)

    def _effect_resonance(self, block):
        """Rule 1: how much the block's OWN effects strengthen its scorer.

        User request: "make effects scale the scorers of the block they are on
        based on their magnitude" — one conversion, and it lives here::

            factor = 1 + RESONANCE_SHARE * sum(rolled / average - 1)

        summed over the block's SCALABLE effects (the ones with a magnitude in
        components.Effect.MAGNITUDE — a piston's launch, a black hole's pull, a
        conveyor's belt, a rotate's spin, ...). An effect rolled at its average
        contributes exactly 0, so a block built with plain parts pays precisely
        what its scorer says; a strong roll pays more, a weak one less, and
        several strong effects add up (see config.RESONANCE_SHARE / MIN). An
        ON/OFF effect (Fragile, Slippery, Zipper, Splitter) has no magnitude to
        compare, so it neither helps nor hurts — which is what keeps every
        block's payout finite and honest. A Portal's magnitude is the rows apart
        its pair still reaches, a Gravity's is its redirect time and a
        Growing/Shrinking's is its size factor, so they resonate like any other
        number the block carries.

        The floor is RESONANCE_MIN: a pile of weak effects makes a block WEAK,
        never silent or negative.
        """
        deviation = 0.0
        for effect in dict.fromkeys(block.effects):
            average = Effect.MAGNITUDE.get(effect, 0)
            if not average:
                continue
            deviation += block.effect_magnitude(effect) / average - 1
        if not deviation:
            return 1.0
        return max(RESONANCE_MIN, 1 + RESONANCE_SHARE * deviation)

    def _resonant_amount(self, block):
        """The scorer magnitude one trigger actually pays (see _effect_resonance).

        Every branch that pays the block's MAGNITUDE (chips, mult, xMult, cash,
        resource points, and the per-unit payoffs built on the same number) reads
        this instead of ``block.scorer_amount``, so the resonance reaches the
        payoff exactly once per trigger. The branches that pay a COUNT instead —
        one Reroll card, one component, a board unit, a permanent slot — keep
        reading the raw amount: a count is not a magnitude and cannot be scaled
        without rounding it into a lie.

        The block's HEIGHT bonus multiplies the magnitude too (user request: "If
        a block is located 'n' units above the start block ... multiply all of
        its magnitudes (this includes its effect and scorer magnitudes ...)"; see
        Game.height_factor).
        """
        return (block.scorer_amount * self._effect_resonance(block)
                * getattr(block, "height_factor", 1.0))

    def _scorer_slot_amount(self, block, key, fallback, magnitude=1.0):
        """One of a scorer's OWN numbers (see Scorer.MAGNITUDES), as it is paid.

        Lucky's +20 mult, $40 cash and 0.33/0.11 chances (and Random's three
        rewards) are magnitudes the scorer declares instead of an ``amount``
        (user request: "make sure that the 'lucky' scorer which has a 0.33
        chance of +20 mult and a 0.11 chance of $40$, has each number listed
        (0.33, 20, 0.11, 40) counted as a magnitude"), so they are read the way
        every other magnitude on the block is: what the block CARRIES (a
        Strength-scaled or golem-folded copy carries its own numbers, see
        components.item_magnitude) times the block's HEIGHT, exactly as
        _resonant_amount multiplies the scorer's amount (user request: "If a
        block is located 'n' units above the start block ... multiply all of its
        magnitudes").

        Resonance does NOT reach these: Scorer.RESONANT leaves these scorers out
        (their numbers are a set of fixed rewards rather than one magnitude a
        block's own effects scale), so an effect rolled strong does not move
        them. ``magnitude`` is the factor an Echo pays its copy at, exactly as it
        is for _resonant_amount.
        """
        value = components.item_magnitude(block, key) or fallback
        scale = getattr(block, "height_factor", 1.0) * magnitude
        if scale == 1.0:
            return value
        return value * scale

    def _apply_block_score_effect(self, marble, block, magnitude=1.0):
        """Apply a block's scoring effect once; returns True if it scored.

        A no-scoring block still counts as "scored" (so it shows its used red
        state) but grants nothing; portals are exempt from the trigger
        behavior. The 8 ball calls this a second time to retrigger a block's
        scoring effect on collision. A MIME block is the one block that pays
        without a scorer, so it is not short-circuited here (see the draw below).

        ``magnitude`` scales the block's MAGNITUDE for this one application, and
        is how an ECHO pays the block before it at the echo's own factor (see the
        Echo branch): a +4 mult block echoed at x1.5 pays 6. It scales the
        MAGNITUDES only — a branch that pays a COUNT (one component, one Reroll
        card, a board unit, a slot) keeps reading the block's raw amount, because
        a count is not a magnitude.
        """
        self.blocks_triggered = getattr(self, "blocks_triggered", 0) + 1
        if (block.scorer == Scorer.NONE and not block.has_effect(Effect.PORTAL)
                and not block.has_effect(Effect.MIME)):
            return True
        # Every payoff below moves THE SCORING MARBLE's chips and mult, never
        # another marble's: this is what makes the pair on the marble that just
        # touched the block the only one this scorer can reach.
        self._score_marble = marble
        # Mime copies a block: the collision draws one out of the deck (user
        # request: "add an item, 'Mime': on collision, draw a block"). The draw
        # is a PAYOFF, so it fires once per trigger like everything else here — a
        # retrigger draws a second time — and it is not a SCORE, so the trials
        # and cards that silence scoring below leave it alone.
        if block.has_effect(Effect.MIME):
            self._mime_draw_block(block)
            if (block.scorer == Scorer.NONE
                    and not block.has_effect(Effect.PORTAL)):
                # A Mime is the one thing that pays without a scorer: with the
                # draw made there is nothing left to score, and the trigger is
                # still spent (a portal keeps its own trigger rules).
                return True
        # Deal breaker: while the board is gagged nothing scores (see
        # _deal_breaker_gags). The trigger is still spent, so the block still
        # shows its used-up red state.
        if self._deal_breaker_gags():
            return True
        # Watch: only the run's opening blocks may score (see
        # _watch_blocks_out_of_play). The trigger is still spent, so the block
        # still shows its used-up red state.
        if self._watch_blocks_out_of_play(block):
            return True
        if block.scorer not in (Scorer.NONE, Scorer.START, Scorer.FINISH):
            # Every real scorer rings its own sound as it triggers (the 8 ball's
            # retrigger rings it a second time; the Start/Finish roles pay
            # nothing, so they stay silent).
            sounds.play_scorer(block.scorer)
        # RULE 1: the block's own effects decide how much its scorer pays (see
        # _effect_resonance). Read ONCE per trigger, so every branch below pays
        # the same resonant magnitude -- and a retrigger (the 8 ball, an Echo)
        # reads it again for the block that is actually paying. ``magnitude`` is
        # what an ECHO passes down: the factor its magnitude puts on the copy.
        # A negative-size marble multiplies every magnitude of a block it
        # touches by -1, so the scorer pays the other way.
        sign = getattr(marble, "magnitude_sign", 1.0)
        amount = self._resonant_amount(block) * magnitude * sign
        if block.scorer == Scorer.CHIPS_ADD:
            self.score_chips += amount
            self._spawn_block_particle(
                block, self._particle_amount_text(amount), GREEN)
            return True
        if block.scorer == Scorer.MULT_ADD:
            self.score_mult += amount
            self._spawn_block_particle(
                block, self._particle_amount_text(amount), BLUE)
            return True
        if block.scorer == Scorer.SUMMIT:
            # Summit adds +0.75 mult for each unit (row) the block stands above
            # the bottommost START block (see _summit_reference_row): a block on
            # the Start's own row adds 0, and every row further up adds 0.75.
            rows_above = self._summit_units(block)
            gained = amount * rows_above
            if gained != 0:
                self.score_mult += gained
                self._spawn_block_particle(
                    block, self._particle_amount_text(gained), BLUE)
            return True
        if block.scorer == Scorer.AIRBALL:
            # Airball rewards the touching marble's airborne streak: +8 mult
            # (block.scorer_amount) per second the marble had NOT touched any
            # block (including Shape.None / pipes / portals) before this touch.
            # The streak is this marble's continuous air time ending now; a
            # marble that just touched something else has 0 air and grants
            # nothing (the trigger is still spent).
            gained = amount * getattr(marble, "air_streak", 0.0)
            if gained != 0:
                self.score_mult += gained
                self._spawn_block_particle(
                    block, self._particle_amount_text(gained), BLUE)
            return True
        if block.scorer == Scorer.MULT_MUL:
            # xMult: a scorer pays its multiplier the instant it fires, so this
            # touch multiplies the multiplier on the spot — and every further
            # trigger multiplies it again (see _apply_xmult_now). The factor is
            # the block's RESONANT magnitude when it is a multiplier (see
            # _resonant_amount), so a well-built block multiplies harder.
            applied = self._apply_xmult_now(amount)
            self._spawn_block_particle(
                block, self._particle_amount_text(applied), RED)
            return True
        if block.scorer == Scorer.QUICK:
            # Quick blocks reward the marble's speed at impact with MULT, at the
            # block's own rate of mult per px/s (user request: "make the 'quick'
            # scorer pay mult instead of chips, proportional to the speed of the
            # marble when it hits the block (ex. +0.01 mult per px/s the marble
            # is travelling when the marble hits it). Make that proportion (ex.
            # 0.01) that block's magnitude"): a 0.01 Quick block and a marble
            # moving at 400 px/s pay +4 mult. Use the marble's recent peak speed
            # as a floor, so effects that hold or pin the marble (rotate,
            # gravity, accelerator, black hole, slippery, fragile) don't read as
            # zero at the exact moment of scoring.
            speed = max(np.linalg.norm(marble.velocity),
                        getattr(marble, "recent_speed", 0.0))
            # A block with no amount to read (a hand-built or older one) pays the
            # catalogue rate, exactly as an unrolled effect pays its average.
            gained = speed * (amount or Scorer.DEFAULT_AMOUNT.get(Scorer.QUICK, 0))
            if gained != 0:
                self.score_mult += gained
                self._spawn_block_particle(
                    block, self._particle_amount_text(gained), BLUE)
            return True
        if block.scorer == Scorer.CASH:
            # Cash blocks pay out money instead of score. The rolled magnitude
            # is fractional (a Cash block averages $120 and can now come out at
            # $132.4), so it is paid as the whole dollar its description states
            # rather than truncated to $132.
            gained = round(amount)
            self.cash += gained
            self.run_cash_gained += gained
            self._spawn_block_particle(block, f"${gained}", YELLOW)
            return True
        if block.scorer == Scorer.SHARP:
            # Sharp blocks multiply the multiplier by their own factor (and may
            # be destroyed later). The payoff lands with the touch, and repeated
            # triggers multiply again, so they compound (see _apply_xmult_now).
            applied = self._apply_xmult_now(amount)
            self._spawn_block_particle(
                block, self._particle_amount_text(applied), RED)
            return True
        if block.scorer == Scorer.SATANIC:
            # Satanic blocks multiply the multiplier by 6.66 the moment they
            # are touched, and are permanently destroyed once a marble touches
            # them and leaves.
            applied = self._apply_xmult_now(amount)
            self._spawn_block_particle(
                block, self._particle_amount_text(applied), RED)
            return True
        if block.scorer in (Scorer.SHREDS, Scorer.RUBBLE, Scorer.PICKY):
            # Point scorers bank a fraction of a point per trigger
            # (auto-converted into a reward after a run).
            points = resource_points_for(block.scorer, amount)
            self._spawn_block_particle(block, points_text(points), ORANGE)
            self._add_resource_points(block.scorer, points)
            return True
        if block.scorer == Scorer.PARTS:
            # Parts banks one component per trigger. The component itself is
            # NOT handed over now: the run's bank is granted only when the
            # player continues the run (see _continue_run), so a replayed
            # run cannot walk off with free parts.
            self.parts_run_gain += -1 if sign < 0 else 1
            self._spawn_block_particle(
                block, "-Component" if sign < 0 else "Component", ORANGE)
            return True
        if block.scorer == Scorer.FRESH:
            # Fresh deals Reroll cards onto the board (user request: "make all
            # reroll mechanics spawn this card on the board when triggered")
            # instead of banking a free shop reroll, which nothing spends any
            # more. What it dealt is remembered, so a roll reset deals it back
            # with the run (see Game._take_back_run_rerolls).
            self._spawn_reroll_cards(block.scorer_amount * sign, run_granted=True)
            self._spawn_block_particle(block, "Reroll", ORANGE)
            return True
        if block.scorer == Scorer.VOYAGER:
            # Voyager adds its own rate for every PIXEL the touching marble had
            # already traveled this run before touching this block: the rolled
            # magnitude IS the mult per pixel (0.01 at the average), so 55 px of
            # travel at 0.01 pays +0.55 mult, kept as a float.
            gained = amount * getattr(marble, "distance", 0.0)
            if gained != 0:
                self.score_mult += gained
                self._spawn_block_particle(
                    block, self._particle_amount_text(gained), BLUE)
            return True
        if block.scorer == Scorer.RANDOM:
            # Random blocks grant one of three fixed rewards — +35 chips, +5
            # mult or +0.3 xMult, and all three are the block's OWN magnitudes
            # now (user request: "make the "random" scorer's +35 chips, 5 mult
            # or +0.3 xmult all magnitudes of that scorer"), so a strengthened
            # block pays more of whichever one it landed. The reward is chosen
            # BEFORE the run (see _roll_run_random_outputs), so every trigger of
            # this block gives the same one and a replay plays it again. The
            # Rigged Casino card rigs the odds of that pre-roll
            # (chips:mult:xMult = 1:3:9, instead of the even thirds).
            reward = self._run_random_result(block, Scorer.RANDOM)["reward"]
            slot_scale = magnitude * sign
            if reward == 0:
                chips = self._scorer_slot_amount(
                    block, "chips", MAGNITUDES.RANDOM_CHIPS, slot_scale)
                self.score_chips += chips
                self._spawn_block_particle(
                    block, self._particle_amount_text(chips), GREEN)
            elif reward == 1:
                mult = self._scorer_slot_amount(
                    block, "mult", MAGNITUDES.RANDOM_MULT, slot_scale)
                self.score_mult += mult
                self._spawn_block_particle(
                    block, self._particle_amount_text(mult), BLUE)
            else:
                xmult = self._scorer_slot_amount(
                    block, "xmult", MAGNITUDES.RANDOM_XMULT, slot_scale)
                factor = 1 + xmult
                gained = self._apply_xmult_now(factor)
                self._spawn_block_particle(
                    block, self._particle_amount_text(gained), RED)
            return True
        if block.scorer == Scorer.SEED:
            # Seed: +scorer_amount mult for each Seed block on the board (the
            # touched block counts itself). The Garden card doubles the
            # per-seed mult (+3 -> +6).
            seed_count = self._seed_units()
            per_seed = amount * (self.card_magnitude(Card.GARDEN,
                                                     "multiplier") or 1)
            gained = per_seed * seed_count
            if gained != 0:
                self.score_mult += gained
                self._spawn_block_particle(
                    block, self._particle_amount_text(gained), BLUE)
            return True
        if block.scorer == Scorer.DRILL:
            # Drill: marks locked board squares to unlock after the run. They
            # are granted after a run only, matching
            # the cash/resource reward rule. The magnitude rolls in tenths, so
            # the SQUARE COUNT is rounded to a whole square — never 0 — because
            # the run-end grant slices along a list of candidates.
            units = max(1, round(block.scorer_amount))
            if sign < 0:
                units = -units
            self.drill_run_units += units
            self._spawn_block_particle(
                block, self._particle_amount_text(units), ORANGE)
            return True
        if block.scorer == Scorer.PACKED:
            # Packed: the NEXT roll's build phase gets extra energy (user
            # request: "make the 'packed' scorer give the player 1 extra energy
            # on the next roll"). Energy is spent in the build phases between
            # rolls, never while a marble is flying, so the amount is BANKED on
            # the touch and paid into the bar when this roll ends (see
            # Game._end_roll / _pay_next_roll_energy): the default magnitude is
            # 1, and a taller one buys more, rounded and never 0 (the magnitude
            # rolls in tenths).
            extra = max(1, round(block.scorer_amount))
            if sign < 0:
                extra = -extra
            self.next_roll_energy += extra
            self._spawn_block_particle(
                block, f"{signed_amount(extra)}", ORANGE)
            return True
        if block.scorer == Scorer.LUCKY:
            # Lucky makes two INDEPENDENT rolls: a 0.33 chance to add 20 mult and
            # a separate 0.11 chance to add $40 — it can win both, either, or
            # neither. Both rewards and both chances are the block's own
            # magnitudes (user request: "make the scorer, 'lucky', give 20 mult
            # instead of 130 chips. make its 20 mult, 40 cash, and its
            # 0.33/0.11 chance of each, respectively, all part of that scorer's
            # magnitude"), so a strengthened block wins more. Both rolls are
            # chosen BEFORE the run (see _roll_run_random_outputs), so a replay
            # plays the same outcome.
            result = self._run_random_result(block, Scorer.LUCKY)
            slot_scale = magnitude * sign
            if result["mult"]:
                mult = self._scorer_slot_amount(
                    block, "mult", MAGNITUDES.LUCKY_MULT, slot_scale)
                self.score_mult += mult
                self._spawn_block_particle(
                    block, self._particle_amount_text(mult), BLUE)
            if result["cash"]:
                cash = round(self._scorer_slot_amount(
                    block, "cash", MAGNITUDES.LUCKY_CASH, slot_scale))
                self.cash += cash
                self.run_cash_gained += cash
                self._spawn_block_particle(block, f"${cash}", YELLOW)
            return True
        if block.scorer == Scorer.ROOMY:
            # Roomy: +scorer_amount chips for each currently-unlocked board
            # unit (the bigger the unlocked region, the more the marble earns).
            gained = amount * self._roomy_units()
            if gained != 0:
                self.score_chips += gained
                self._spawn_block_particle(
                    block, self._particle_amount_text(gained), GREEN)
            return True
        if block.scorer == Scorer.RALLY:
            # Rally: +scorer_amount mult for each fresh block contact this run
            # before this one. Re-touches count; this block's own touch is
            # already in run_fresh_touches, so subtract it.
            gained = amount * max(0, self.run_fresh_touches - 1)
            if gained != 0:
                self.score_mult += gained
                self._spawn_block_particle(
                    block, self._particle_amount_text(gained), BLUE)
            return True
        if block.scorer == Scorer.ECHO:
            # Echo re-fires the scoring effect of the block the marble touched
            # immediately before this one (its own trigger is still consumed,
            # but the copied block's is not). Roles, None, and other Echo
            # blocks are skipped so copies can't chain.
            prev = getattr(self, "_prev_contact_block", None)
            if (prev is not None and prev is not block
                    and prev.scorer not in (Scorer.NONE, Scorer.START,
                                            Scorer.FINISH, Scorer.ECHO)):
                # The echo's OWN magnitude is the FACTOR the copy is paid at
                # (user request: "for echo blocks, make their magnitude affect
                # how much the magnitude the scorer they are copying is
                # multiplied by. For example, if I use strength on an echo block
                # and it copies a +mult block that gives 4 mult, the echo block
                # should give 1.5 x 4 = 6 mult"), so a plain echo pays the block's
                # own payoff and a strengthened one pays more. A block written
                # before echoes carried a factor (a save, a hand-built block) has
                # no amount to read and echoes at 1.
                self._apply_block_score_effect(
                    marble, prev, magnitude=block.scorer_amount or 1)
            return True
        if block.scorer == Scorer.POWERLINE:
            # Powerline: +scorer_amount chips for each block in its row
            # (including itself).
            row_count = self._powerline_units(block)
            gained = amount * row_count
            if gained != 0:
                self.score_chips += gained
                self._spawn_block_particle(
                    block, self._particle_amount_text(gained), GREEN)
            return True
        if block.scorer == Scorer.FRONTIER:
            # Frontier: +scorer_amount mult for each ORTHOGONAL neighbour that
            # is still a locked board unit, or that is the outer board border —
            # the unexplored territory the block faces. An unlocked (already
            # settled) neighbour pays nothing, so on a fully unlocked board a
            # block pays only for the outer borders it touches (a corner
            # touches two).
            units = self._frontier_units(block)
            gained = amount * units
            if gained != 0:
                self.score_mult += gained
                self._spawn_block_particle(
                    block, self._particle_amount_text(gained), BLUE)
            return True
        if block.scorer == Scorer.CLUSTER:
            # Cluster: +scorer_amount mult for each block ORTHOGONALLY adjacent
            # to it (up/down/left/right; diagonals don't count, and its own
            # cell is not a neighbour). A wall or a pillar pays well.
            adjacent = self._cluster_units(block)
            gained = amount * adjacent
            if gained != 0:
                self.score_mult += gained
                self._spawn_block_particle(
                    block, self._particle_amount_text(gained), BLUE)
            return True
        if block.scorer == Scorer.COLOSSUS:
            # Colossus rewards a marble that has grown past its base size:
            # +scorer_amount (0.1) xMult for each pixel of radius above the base
            # MARBLE_RADIUS, so a marble doubled twice by Growing blocks (radius
            # 32) turns +0.1 into +2.4 xMult. A marble at (or below) its base
            # size gains nothing, but its trigger is still spent.
            gained = max(0.0, marble.radius - MARBLE_RADIUS) * amount
            if gained != 0:
                applied = self._apply_xmult_now(1 + gained)
                self._spawn_block_particle(
                    block, self._particle_amount_text(applied), RED)
            return True
        if block.scorer == Scorer.UNDERTAKER:
            # Undertaker: +scorer_amount (15) mult for each block destroyed
            # during this run before the touch — a fragile block breaking, or a
            # Satanic block dying (see run_blocks_destroyed).
            gained = amount * self.run_blocks_destroyed
            if gained != 0:
                self.score_mult += gained
                self._spawn_block_particle(
                    block, self._particle_amount_text(gained), BLUE)
            return True
        if block.scorer == Scorer.DEBT:
            # Debt pays chips up front and takes the run's interest: the
            # $1-per-$10 end-of-run award is cancelled (see _award_cash).
            # Later triggers of the same block still pay their chips.
            gained = int(amount)
            self.score_chips += gained
            self.debt_run_triggered = True
            self._spawn_block_particle(block, self._particle_amount_text(gained), GREEN)
            return True
        if block.scorer == Scorer.GILDED:
            # Gilded: converts its own magnitude (0.2 at the average) of the
            # current chips into mult (user request: "make 'gilded''s proportion
            # of converting 1/6 of chips into mult 0.2 instead, and make 0.2 its
            # magnitude"). ``amount`` carries the block's roll, its effects'
            # resonance and its height bonus (see _resonant_amount).
            gained = self.score_chips * amount
            if gained != 0:
                self.score_mult += gained
                self._spawn_block_particle(
                    block, self._particle_amount_text(gained), BLUE)
            return True
        if block.scorer == Scorer.BOMB:
            # Bomb: it goes off the instant the marble touches it (user
            # request: "make the 'bomb' scorer detonate immediately when the
            # marble touches it"). Its magnitude is the Chebyshev blast radius
            # (1 at the catalogue average): the blast (diagonals included) opens
            # every unit within that radius and the bomb destroys itself there
            # and then, mid-roll — the player rolls on through the squares it
            # opened (see Game._blast_bomb).
            self._spawn_block_particle(block, "Bomb", ORANGE)
            # The blast takes the bomb and the item it was built from with it, so
            # the roll's ledger is told first: R puts both back and locks the
            # squares the bang opened (see _undo_roll_changes).
            self._note_roll_undone_block(block)
            self._blast_bomb(block.x, block.y, radius=amount)
            return True
        if block.scorer == Scorer.EFFECTIVE:
            # Effective pays +0.4 xMult (its own magnitude) for EACH real effect
            # its block carries (user request: "make the 'effective' scorer give
            # +0.4 xmult for each effect its block has"): a one-effect block
            # multiplies by 1.4, a two-effect one by 1.8, a four-effect one by
            # 2.6 — so the scorer rewards a BUILT block, and building it higher
            # keeps paying. A plain wall (no real effects) pays nothing; the
            # trigger is still spent.
            units = self._effective_units(block)
            if units:
                applied = self._apply_xmult_now(1 + amount * units)
                self._spawn_block_particle(
                    block, self._particle_amount_text(applied), RED)
            return True
        if block.scorer == Scorer.WHISTLE:
            # Whistle: the collision hands each ORTHOGONALLY adjacent block an
            # extra trigger to SPEND (up/down/left/right; diagonals and its own
            # cell do not count, exactly like Cluster's neighbours). The extra
            # triggers belong to THIS run, so the block's own limit — what the
            # next run refills to — is left alone: a whistle can be parked next
            # to the same blocks every run, and a limit raised here would grow
            # without bound (a permanent upgrade is what Deja Vu and the paid
            # trigger upgrade are for). Roles and a bare block are skipped:
            # neither has a payoff to trigger again.
            gained = max(1, round(block.scorer_amount))
            if sign < 0:
                gained = -gained
            given = self._whistle_neighbours(block)
            for other in given:
                other.triggers_left += gained
            if given:
                self._spawn_block_particle(
                    block, f"{signed_amount(gained)} trigger{_plural(gained)}",
                    ORANGE)
            return True
        return False

    def _whistle_neighbours(self, block):
        """The orthogonally adjacent blocks a Whistle trigger hands triggers to.

        Only BLOCKS with a payoff of their own are neighbours: a component lying
        on a square is part of the workbench (see Game.ensure_board_cells), and a
        run role or a bare block has nothing to trigger, so an extra trigger on
        one would be silently wasted (the same refusal Deja Vu makes). An ENEMY
        is never a neighbour either: an enemy scorer pays the player nothing.
        """
        neighbours = {(near.x, near.y): near for near in self.board_blocks()}
        given = []
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            other = neighbours.get((block.x + dx, block.y + dy))
            if other is None or other is block:
                continue
            if other.scorer in (Scorer.NONE, Scorer.START, Scorer.FINISH):
                continue
            if Scorer.is_enemy(other.scorer):
                continue
            given.append(other)
        return given

    def _mime_draw_block(self, block):
        """Mime: a block the marble hits draws a block out of the deck.

        User request: "add an item, 'Mime': on collision, draw a block." The
        draw goes through the ordinary door — _draw_one_item with the deck's
        BLOCKS as its pool, exactly as Floor plans draws them — so the block is
        dealt a free square of its own and a deck with no block left simply
        deals nothing (the trigger is spent either way: it is the collision, not
        the draw, that pays). Called once per trigger of the Mime block, from
        _apply_block_score_effect.
        """
        if not self.deck_blocks():
            self._spawn_block_particle(block, "No block", ORANGE)
            return None
        drawn = self._draw_one_item(pool=self.deck_blocks())
        if drawn is None:
            return None
        self._spawn_block_particle(block, self._item_name(drawn), ORANGE)
        self._set_shop_message(
            f"Mime drew {self._item_name(drawn)} out of the deck")
        sounds.play_mech()
        return drawn
