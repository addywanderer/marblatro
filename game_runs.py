"""A run: starting one, the trial it plays under, its score, the marble-box fire
and the gondolas that slide across the board."""

import copy as _copy
import math
import random

import numpy as np
import pygame

import cards
import fire
import juice
import metagame
import rolling
import sounds
import tutorial
import ui
from blocks import Block
from components import (
    PROP_PARTS,
    STRUCTURES_PER_RUN,
    Card,
    Difficulty,
    Effect,
    EndlessLevel,
    MarbleType,
    Mode,
    Modifier,
    Quality,
    Rarity,
    Scorer,
    Shape,
    Structure,
    Trial,
    enemy_scorer,
    level_for,
    marble_rarity,
    split_enemy_health,
)
from config import *
from enemies import Enemy
from items import (
    StructureItem,
    roll_ball_pack,
)
from marble import MarbleColumn
from rolling import *
from ui import ScoreParticle

# Everything a ROLL can change about the run, by attribute name: R resets a
# roll to exactly this (see Game._roll_snapshot / _restore_roll). The board
# itself is captured separately (its blocks come back, a destroyed one included),
# and `armed_quick` is copied shallowly — it holds the player's own card ITEMS,
# whose identity must survive a reset.
#
# ``cash`` is deliberately NOT here (user report: "after I opened a chest, I
# gained $20. then, after moving on to a different roll, my cash reset from $80
# back to $60, which was what I started with"): a snapshot that carried the whole
# WALLET handed back money the discarded roll never earned — a chest opened
# between two rolls, a shop purchase made in the build phase — while the door it
# opened stayed open. What the roll itself paid is its ``run_cash_gained``, and
# _restore_roll takes exactly that back out of the wallet.
#
# The MARBLES are deliberately NOT here: the tray, the front slot and what a run has
# spent are kept in one place, by Game.start_roll / _spend_roll_marble, and a
# reset hands the roll's marble back through that same place (see
# Game.reset_roll). A snapshot that also carried them made the bookkeeping
# count the same marble twice — the front slot got it back AND the spent list kept it
# — which is what let a reset mint marbles.
ROLL_STATE_FIELDS = (
    "run_cash_gained", "score_total", "score_banked", "run_time",
    "directors_cut_timer", "directors_cut_fired",
    "astronaut_timer", "astronaut_pulled",
    "inside_block_time", "inside_locked_time",
    "inside_locked_no_phase_time", "pipe_streak_run_units", "run_fresh_touches",
    "card_cash_run_gain", "parts_run_gain", "shred_run_gain", "rubble_run_gain",
    "option_run_gain", "free_rerolls", "free_rerolls_run_gain",
    "next_roll_energy", "roll_energy_paid", "drill_run_units",
    "wrecking_run_gain", "spent_enemies", "enemies_defeated", "bomb_cells",
    "bomb_radii",
    "fire_intensity", "run_xmult_bonus", "run_xmult_pending", "visited_cells",
    # The board itself: a square a BOMB opened mid-roll is not the player's to
    # keep once the roll is undone (user request: "when a bomb has gone off and
    # the player presses r, undo the board squares it unlocked").
    "unlocked_cells",
    "armed_quick",
    "touched_shapes", "touched_effects", "touched_scorers",
    "touch_shape_counts", "touch_effect_counts", "touch_scorer_counts",
)

# WHERE a block stands, kept apart from the rest of a block's state: a rewind
# puts every block back on the pixel it stood on, and these are the fields that
# say where that is. A cable car's travel IS its position (see Effect.GONDOLA),
# a Yeetus block's chase is the float pair it travels by (see Effect.YEETUS),
# and a Coward's own movement reads its own float pair rather than the rect. An
# ENEMY goes back with everything else, so R undoes the ground a roll gave away
# as well as its damage (user request: "when the player presses r, reset the
# positions of all enemies").
ROLL_PLACE_FIELDS = ("rect", "float_x", "float_y", "gondola_travel",
                     "gondola_dir", "yeetus_timer", "yeetus_dx", "yeetus_dy")


class RunsMixin:
    """A run: starting one, the trial it plays under, its score, the
    marble-box fire and the gondolas on the board."""


    def reset_run(self, choose_trial=True, marble=None):
        """Lay a run out from the top. ``marble`` is the marble its first roll uses.

        The run is stopped at the game-over/after-run states and needs a START
        block to release from. ``marble`` is handed in by start_roll (which took
        it out of the tray) and is recorded as SPENT here, so the run knows what a
        roll reset owes back; a run begun any other way (a reset_run, a test)
        passes
        none, rolls the save's own marble type and spends nothing. Nothing else
        touches the tray: the marbles are start_roll's alone (see
        _spend_roll_marble).

        Laying a run out always hands its ENERGY back: a run that begins or is
        laid out again is a whole bar (see _refill_energy — a LEVEL change, just
        as a roll boundary is). A BOARD EDIT no longer comes through here at all —
        an edit resets the ROLL it invalidated and nothing else (see
        _reset_roll_for_edit), which keeps a placement from minting energy (user
        report: "when I fixed a structure using a screwdriver, it consumed 1
        energy like it is supposed to. then I placed down the screwdriver and
        gained 1 energy somehow").
        """
        if self.game_over or self.awaiting_after_run:
            return False
        starts = [block for block in self.board_blocks()
                  if block.scorer == Scorer.START]
        if not starts:
            # A run has nothing to release its marble from, and silence here is
            # what made T look broken on a brand-new save (user report: "when I
            # first create a new save and try to press t to start a roll, nothing
            # happens"). A new save now opens with its Start block built (see
            # _stand_role_blocks), so this only ever answers a player who took
            # theirs up.
            self._set_shop_message(
                "A run needs a Start block — select the Start Block item, place "
                "it on the board, then press T")
            return False

        # A fresh run leaves a fresh trail (old dots are discarded).
        self.trail_particles = []
        self.run_active = True
        self.run_complete = False
        self.run_cleared = False
        # A fresh run has banked no roll yet, and a run is rolled once per
        # MARBLE now: its score is what its rolls add up to (see _end_roll /
        # _compute_total_score). The run has also not started until its first
        # roll does (see Game.start_roll), and there is nothing to rewind.
        self.score_banked = 0.0
        self.run_started = False
        self._roll_undo = None
        self._roll_undo_done = False
        self.roll_undo_blocked = None
        self.roll_undone = []
        # A run laid out from the top has nothing in the player's hand: a drag
        # that was under way is over (see Game.begin_marble_drag).
        self.marble_drag_slot = None
        self.marble_drag_from = None
        # The marbles this run rolls are spent for good once it counts; a roll
        # that is reset hands its own marble back (see reset_roll).
        self.roll_marbles_spent = []
        # A run that starts is no place to still be choosing cards from the
        # deck: an Eyeball pick armed before it is dropped with its overlay (the
        # ACTION is untouched — nothing was spent on a pick that never drew).
        self.deck_pick_action = None
        self.deck_pick_left = 0
        self.deck_shown = False
        # The run's BASE score (chips x mult): every marble this run releases is
        # seeded from it, and a payoff paid while no marble exists (a card that
        # fires at the start of the run) moves it. The live score lives on the
        # marbles themselves (see the score_chips / score_mult properties).
        base_chips = RUN_BASE_CHIPS
        base_mult = RUN_BASE_MULT
        # Permanent metagame upgrades (bought with dice on the title screen's
        # UPGRADES tab) apply at the start of every run: +chips, +mult, and an
        # xMult multiplier. A save can turn these off on the marble-selection
        # screen (upgrades_enabled), defaulting to on.
        if self.upgrades_enabled:
            base_chips += metagame.chip_bonus()
            base_mult += metagame.mult_bonus()
            xmult = metagame.xmult_bonus()
            if xmult != 1.0:
                base_mult = base_mult * xmult
        self._score_marble = None
        self._base_chips = base_chips
        self._base_mult = base_mult
        # Any marble left over from the previous run is cleared BEFORE the
        # start-of-run payoffs below, so those payoffs move the base score
        # rather than a stale marble's.
        self.marbles = []
        # The run's own dice are reset here, so replaying the run (R, T, a
        # load) rolls the same luck it had the first time round instead of a
        # fresh set (see run_rng / _choose_trial). This has to happen BEFORE the
        # trial and the random-output rolls below, which draw on it.
        self.run_rng.seed(self.run_seed)
        # The trial is chosen BEFORE the run starts (see _choose_trial, called
        # at game start and after each run); starting the run applies its
        # effects to the current board. Restarts, board edits, and loads keep
        # the already-applied trial — and its decided random picks — so neither
        # the trial nor what it debuffs can be rerolled by replaying the run.
        if choose_trial and self.trials_enabled:
            self._apply_trial()
        # A fresh run starts with no armed Quick cards, no pending Cash-card
        # cash and no banked Parts components; cards that fire at the start of
        # the run (below) arm/earn right after this.
        self.armed_quick.clear()
        self.card_cash_run_gain = 0
        self.parts_run_gain = 0
        # A fresh run starts with no cash earned by Cash/Lucky scorer blocks
        # yet (it accumulates as the run's blocks trigger) — but this run
        # already PAID that cash into the wallet as it triggered, so the money
        # comes back out along with the counter. Resetting the roll (R),
        # starting a fresh run (T), a board edit and a load all discard the
        # run's accumulated gain, so none of them may leave behind what the
        # discarded roll was paid. Money already spent is not clawed back: the
        # wallet never goes below $0 (the same rule the Fresh rerolls follow).
        self.cash = max(0, self.cash - self.run_cash_gained)
        self.run_cash_gained = 0
        # Fresh run: no resource points earned yet (Shreds/Rubble/Picky only
        # become banked rewards after a run; see _continue_run). Cleared BEFORE
        # the start-of-run cards fire below.
        self.shred_run_gain = 0
        self.rubble_run_gain = 0
        self.option_run_gain = 0
        # Fresh run: it has not granted any free rerolls yet — and the rerolls
        # THIS run's Fresh hits already banked come back off the bank, for the
        # same reason the scorer cash above does: the discarded run did not
        # earn them. A reroll already spent is not un-spent (the bank simply
        # can't go below zero), and a run that was COMMITTED has its counter
        # cleared by _continue_run, so this rollback
        # only ever touches a run that is being replayed.
        self.free_rerolls = max(0, self.free_rerolls - self.free_rerolls_run_gain)
        self.free_rerolls_run_gain = 0
        # The Reroll cards that run dealt come off the board for the same
        # reason (see _spawn_reroll_cards): the discarded run did not earn them.
        self._take_back_run_rerolls()
        # The energy this run's Packed blocks banked for a next roll that will
        # not come (user request: "make the 'packed' scorer give the player 1
        # extra energy on the next roll"): a run laid out from the top banks
        # nothing, and its bar is handed back whole a few lines below anyway.
        self.next_roll_energy = 0
        self.roll_energy_paid = 0
        # Fresh run: no xMult banked yet. This bank holds what the xMult CARDS
        # and multiplier tokens leave behind (a scorer pays its xMult with the
        # touch that fires it and never banks, see _apply_xmult_now), and the
        # finish path multiplies the multiplier by it once, as the run settles
        # (see _apply_xmult / _flush_run_xmult). Grace's v1 bonus is part of the
        # run's bank from the first frame (see run_xmult_bonus), so a run
        # started after the action carries it too.
        #
        # This has to be set BEFORE the start-of-run cards below: a card that
        # pays xMult at the start of a run (Stencil) banks it into this product,
        # and a later assignment would silently drop everything the cards paid.
        self.run_xmult_pending = 1.0 + self.run_xmult_bonus
        # Cards grant their score effects at the start of each run (e.g. Joker
        # gives +4 mult), so they apply right after the mult resets to 1. A
        # card disabled by the Card cutter trial is skipped. Every random
        # OUTPUT scorer (Lucky, Random) also picks its result for this run
        # here, before anything can trigger, so replaying the run rolls the
        # same outcome (see _roll_run_random_outputs). Resetting to build state
        # after a board edit or a load (choose_trial False) keeps the run's
        # already-chosen results.
        if choose_trial:
            self._roll_run_random_outputs()
        self._apply_cards()
        # ...and every UNPLAYABLE item the player owns pays its start-of-run
        # payoff at the same moment (user request: the passive Concrete).
        self._apply_passive_items()
        # ...and the start-of-run BUFFS grafted onto any item the player owns
        # (see Game._apply_item_buffs): "+chips" and "+mult" pay here too.
        self._apply_item_buffs()
        self.run_time = 0.0
        # Fresh roll: Director's Cut starts its delay clock over.
        self.directors_cut_timer = 0.0
        self.directors_cut_fired = False
        # Fresh run: astronaut's 0.1s check window has not started yet, and no
        # marble has been pulled by a black hole in it.
        self.astronaut_timer = 0.0
        self.astronaut_pulled = False
        # Fresh run: no time inside blocks or inside locked board units has
        # accumulated yet (intangible), and none inside a locked unit with the
        # phase effect off either (matrix).
        self.inside_block_time = 0.0
        self.inside_locked_time = 0.0
        self.inside_locked_no_phase_time = 0.0
        # Fresh run: no Fragile Breaks (Wrecking Ball) gains earned yet. They
        # only become permanent after a run.
        self._reset_wrecking_run_gain()
        # Fresh run: no air time has accumulated yet (plane).
        self.air_time = 0.0
        # Fresh roll: no board unit has been visited yet this roll (Explorer).
        # The marble records the unit it is in every frame (see
        # _note_visited_cell), and each unit the roll reaches for the first time
        # pays the card's mult — so the map is the ROLL's and starts over here.
        self._forget_visited_cells()
        # Fresh run: no Drill-scorer locked squares earned yet.
        self.drill_run_units = 0
        # The TOOLS are back to full energy: laying a run out is a LEVEL change,
        # and the bar is set to the player's max at every roll AND every level
        # (user request: "When the roll or level changes, set the player's
        # current energy to its 'max energy', which starts at 3 in the game").
        # Every use of a tool spends one (see _apply_tool), so a whole bar is what
        # a build phase is planned with.
        #
        # A BOARD EDIT does not come through here at all: it resets the ROLL it
        # invalidated, never the run (see _reset_roll_for_edit), so nudging an
        # item cannot top the bar back up.
        self._refill_energy()
        # The TINKERER card's free tool use is part of the same bar: a level that
        # gets its energy back is a level that gets its free use back, and an edit
        # must not hand it out again any more than it hands back the energy. It is
        # a LEVEL's gift, unlike the bar itself — a roll boundary leaves it spent
        # (see _refill_energy).
        self.tinkerer_used = False
        # Fresh run: no blocks destroyed yet (Undertaker) and no Debt block has
        # cancelled the run's interest yet.
        self.run_blocks_destroyed = 0
        self.debt_run_triggered = False
        # Fresh run: nothing has been discarded yet, so the Trash Can card
        # starts the run paying nothing (see _discard_to_deck).
        self.discarded_items_run = 0
        # Fresh run: the Procrastination rewinds have not been spent yet. The
        # marbles below are newly built, so their motion-history deques start
        # empty too — a new run can never rewind into the last one's past.
        self.procrastination_rewinds = 0
        # Fresh run: no Rally touches, no previous-contact block for Echo, no
        # primed Bomb blocks yet, and no opening blocks remembered for
        # Pedestal/Watch.
        self.run_fresh_touches = 0
        self.run_first_blocks = []
        self._prev_contact_block = None
        self.bomb_cells = set()
        self.bomb_radii = {}
        # Fresh run: no pipe streak in progress and no completed streaks yet.
        # A streak is the run of FRESH contacts that are PIPE-GROUP blocks (see
        # _count_pipe_streak): its completed groups of three are what the
        # Fountain whole card pays +0.25 xMult for.
        self.pipe_streak_blocks = []
        self.pipe_streak_run_units = 0
        # Fresh run: the type bonus counts only the types touched THIS run.
        self.touched_shapes = set()
        self.touched_effects = set()
        self.touched_scorers = set()
        # Fresh run: per-type counts of distinct touch events, used only by the
        # repeats-only trial (a type contributes to uniqueness once touched
        # twice). Incremented on fresh contacts in _handle_block_contacts.
        self.touch_shape_counts = {}
        self.touch_effect_counts = {}
        self.touch_scorer_counts = {}
        # Fresh run: no block has been contacted yet (Effective Start/End
        # condition cards inspect the run's first/last contacted block).
        self._first_contact_block = None
        self._last_contact_block = None
        self._last_contact_air = 0.0
        # The speed of the marble at that last fresh contact, so an
        # end-condition Quick card can measure the run's final block hit (there
        # is no NEXT block after the run for the usual Quick payoff to arm on).
        self._last_contact_speed = 0.0
        # Fresh run: every scoring block gets its triggers back — its own limit
        # plus the Concert card's bonus, or one fewer for the blocks Hands tied
        # debuffed (see _trigger_limit) — rotating blocks
        # return to their base angle (continuous spin reset to 0), and fragile
        # blocks that shattered are rebuilt to their original shape.
        self._refill_block_triggers()
        # ...and every portal pair gets its travels back: the level's first ROLL
        # is a fresh roll, so it begins with the whole budget (user request:
        # "portals should be able to teleport a marble 100 times per roll, not
        # per level" — see _refill_portal_uses, which every roll start calls).
        self._refill_portal_uses()
        # ...and the marble-opened doors start their strike count over, so the
        # three blows a bellows takes must all fall inside one roll (see
        # _refill_marble_strikes).
        self._refill_marble_strikes()
        for block in self.board_blocks():
            # A cable car starts every run back on its own cell, facing the way
            # its arrow points (see _reset_gondola).
            if block.has_effect(Effect.GONDOLA):
                self._reset_gondola(block)
            # ...and so does a Yeetus block: whatever it chased last run is
            # over, so it waits on its own square to be touched again (see
            # _reset_yeetus).
            if block.has_effect(Effect.YEETUS):
                self._reset_yeetus(block)
            if block.has_effect(Effect.ROTATE):
                block.spin = 0.0
                block._refresh_geometry()
            if block._fragile_shape is not None:
                block.shape = block._fragile_shape
                block._fragile_shape = None
            # Every Lock closes again at the start of each run, so the marble
            # must reach its Key again this run (see _unlock_matching_locks).
            block.locked = block.shape == Shape.LOCK
        # Picky's permanent structures are rolled fresh for this run (user
        # request: "a permanent new random structure generated every run"), so
        # each run is offered a different one. It has to happen BEFORE the level
        # is laid out below, which is what puts them on the board.
        self._reroll_bonus_structures()
        # The foes the old attempt KILLED are owed again: a reset is a do-over of
        # the level, so the layout below deals its whole cast and the debt goes
        # back to what the level laid out (user request: "enemies should reappear
        # when the run is reset"). An enemy the player took APART stays in their
        # hands — see _restore_enemy_cast.
        self._restore_enemy_cast()
        # The level is put back BEFORE the marble exists (user request: "load the
        # level beforehand"), so the run starts on the board the player has been
        # building on: its squares are opened, its props are rebuilt on their own
        # cells, its enemies come back to theirs at full health and its
        # structures stay where they stand (see _begin_level — a level is planned
        # once, when it becomes current, and never re-decided here). A level is
        # won by clearing its enemies while getting every marble to the Finish —
        # there is no score target any more.
        self._begin_level()
        # (self.marbles was already cleared at the top of the run, before the
        # start-of-run payoffs, so they landed on the base score.) The marble is
        # released HERE, which is what starting a run means (user request:
        # "create a marble only when the player presses t to start the run").
        #
        # WHICH marble is the one the roll is using (see Game.start_roll): a run
        # is rolled once per MARBLE (user request: "players can drag marbles into
        # a hole, then press t to start the 'roll' with the marble that is in the
        # hole"). `start_roll` passes it in and it is recorded as SPENT before the
        # snapshot, so R can hand it back. A caller
        # that begins a run without one — a reset_run, a test — rolls
        # the save's own marble type and spends nothing at all.
        self._spend_roll_marble(marble)
        for start_block in starts:
            self._release_start_marble(start_block)
            # The Doppelganger whole card releases extra marbles from every
            # Start block, one per point of its magnitude. Every one of them
            # must reach the FINISH before the run ends.
            self._release_doppelganger_marbles(start_block)
        # Spirit tokens fire once at the start of each run they still cover,
        # after the marbles exist (the scorer path reads the run's marble).
        self._apply_tokens()
        # The run is under way: its later rolls keep all of this (the trial, the
        # per-run counters, the layout) and only launch another marble (see
        # Game.start_roll), and R rewinds the last ROLL rather than the run.
        self.run_started = True
        self._roll_undo = self._roll_snapshot()
        self._roll_undo_done = False
        return True

    def current_roll_number(self):
        """Which roll of the run the player is on (1-based).

        A roll's marble is recorded in ``roll_marbles_spent`` when it starts
        and stays there across the build phase that follows: an active roll or
        a finished one is that marble's own number, while a build phase with a
        marble ready in front is the NEXT roll's number. A reset roll keeps its
        number (its marble came back out of the list; _roll_undo_done says so).
        """
        spent = len(getattr(self, "roll_marbles_spent", ()) or ())
        if getattr(self, "run_active", False):
            return max(1, spent)
        if (getattr(self, "run_complete", False)
                or getattr(self, "awaiting_after_run", False)):
            return max(1, spent)
        if (getattr(self, "_roll_undo_done", False)
                and getattr(self, "hole_marble", None) is not None):
            return max(1, spent + 1)
        if getattr(self, "hole_marble", None) is None:
            return max(1, spent)
        return max(1, spent + 1)

    def _spend_roll_marble(self, marble):
        """Record that this roll is using ``marble``: it is OUT of the tray.

        User request: "players can drag marbles into a hole, then press t to start
        the 'roll' with the marble that is in the hole. once the roll ends, the
        marble is consumed." The marble leaves the column's front slot here and
        is listed in ``roll_marbles_spent`` for the rest of the run, which is the
        one record of what the run has burned: the list is cleared when the run
        is COMMITTED (see _continue_run) and R takes this roll's marble out of it
        again (see Game.reset_roll). Nothing else may add to or clear the list.

        ``marble`` is None when the run is begun by something other than T (a
        reset_run, a test): it then rolls the save's own marble type and
        spends nothing, which is how the tray can never be charged twice for one
        roll.
        """
        self.roll_marble = marble
        if marble is not None:
            self.roll_marbles_spent.append(marble)

    def start_roll(self):
        """T: launch the marble at the FRONT of the column.

        User request: "players can drag marbles into a hole, then press t to
        start the 'roll' with the marble that is in the hole." The RUN begins on
        its first roll (which is where the trial, the per-run counters and the
        level layout happen — see reset_run) and each later roll in the same run
        only launches another marble, so the damage every earlier roll did to the
        level's enemies is still there (user request: "you roll again with
        another marble (damage to enemies persists) until the level is cleared").

        This is the ONLY door a marble leaves the tray by, and a roll that cannot
        start hands its marble straight back: the count the player sees is the
        count they have. The marble is the column's front one, already loaded
        for the player (user request: "the bottom one is used for the run and the
        other marbles drop to fill its space") — nothing has to be carried
        anywhere, and the marble behind it slides up as soon as the roll
        spends it (see sync_marble_column).
        """
        if self.game_over or self.awaiting_after_run or self.run_complete:
            # A finished run has no marble to release: T says so rather than
            # answering with silence. The level's own result is on the score
            # panel (CLEARED, or the foes it still wants) and in the cash the
            # run earned; Y is what moves the game on (see _continue_run).
            if self.run_complete and not self.game_over:
                self._set_shop_message(
                    "The run is over — press Y to move on")
            return False
        if self.run_active:
            self._set_shop_message("The marble is still rolling")
            return False
        if self.hole_marble is None:
            self._set_shop_message(
                "The marble column is empty — there is nothing left to roll")
            return False
        marble = self.hole_marble
        self.hole_marble = None
        # The roll takes the queue: a marble still held from a drag stays where
        # the drag put it (a reorder only ever permutes), but it is not held any
        # more, and the mouse's release has nothing left to commit.
        self.marble_drag_slot = None
        self.marble_drag_from = None
        first_roll = not self.run_started or bool(self.marbles)
        if first_roll:
            # The run's own setup: it lays the level out, rolls the trial and
            # records ``marble`` as the roll's own (see _spend_roll_marble).
            if not self.reset_run(marble=marble):
                # Nothing was rolled, so the marble was never spent.
                self.hole_marble = marble
                return False
        else:
            # A later roll of a run already under way: no layout, no trial, no
            # counter rollback — just another marble from the front slot.
            starts = [block for block in self.board_blocks()
                      if block.scorer == Scorer.START]
            if not starts:
                self.hole_marble = marble
                self._set_shop_message(
                    "A run needs a Start block — select the Start Block item, "
                    "place it on the board, then press T")
                return False
            self.marbles = []
            # This is a NEW ROLL, so the portal pairs get their travels back: a
            # portal's 100 travels belong to the roll, not to the level (user
            # request: "portals should be able to teleport a marble 100 times per
            # roll, not per level"). Inside the pair physics keeps the two halves
            # in step; across rolls each starts whole again.
            self._refill_portal_uses()
            # ...and the marble-opened doors start their strike count over: the
            # three blows a bellows takes are the ROLL's (user request: "make the
            # 'bellows' structure only give its reward when the marble touches it
            # 3 times on the same roll").
            self._refill_marble_strikes()
            # ...and this roll has not visited a single board unit yet: the
            # Explorer card pays for the units the ROLL reaches (see
            # _forget_visited_cells).
            self._forget_visited_cells()
            # The run's banked xMult (Grace's v1 bonus above all — see
            # run_xmult_bonus) is the RUN's, not the first roll's, so every roll
            # this run takes starts from it. Set before the snapshot below, so a
            # rewind hands the same bank back.
            self.run_xmult_pending = 1.0 + self.run_xmult_bonus
            # A new roll starts Director's Cut's delay clock over. Set before
            # the snapshot below, so R hands the replayed roll a full delay.
            self.directors_cut_timer = 0.0
            self.directors_cut_fired = False
            self._spend_roll_marble(marble)
            self._roll_undo = self._roll_snapshot()
            self._roll_undo_done = False
            self.run_active = True
            self.armed_quick.clear()
            for start_block in starts:
                self._release_start_marble(start_block)
                self._release_doppelganger_marbles(start_block)
            self._apply_tokens()
        return True

    def _rolls_left(self):
        """Whether the player has a marble left to roll (see Game._end_roll).

        A run's moves are its marbles: one loop of the board burns one, and the
        column loads the next into the spent one's place by itself (see
        sync_marble_column), so a run with an empty column has nothing left to
        clear its level's enemies with (user request: "until the level is cleared
        or you run out of marbles").
        """
        return bool(self.marbles_owned) or self.hole_marble is not None

    def _note_settled_roll(self):
        """Record a settled roll's own score and the marble it spent."""
        roll_score = max(0.0, float(self.score_total)
                         - float(getattr(self, "score_banked", 0.0) or 0.0))
        if roll_score > getattr(self, "max_roll_score", 0.0):
            self.max_roll_score = roll_score
        if getattr(self, "roll_marbles_spent", None):
            self.total_marbles_spent = getattr(
                self, "total_marbles_spent", 0) + 1

    def _end_roll(self):
        """The roll in flight is over: spend its marble, keep the level going.

        User request: "once the roll ends, the marble is consumed." The LEVEL is
        NOT over — it is more than one roll (user request: "Define a 'level' to be
        separated by when the player presses y ... Define a 'roll' to be separated
        by each marble rolled") — so its enemies keep the damage this roll did,
        its score is banked, the BUILD stays standing exactly as the roll left it,
        and the player can press T again (or end the level with Y). The level is
        cleared by the roll that finishes its last enemy, and that is the roll
        that ends the level (see _handle_block_contacts).

        The marble the roll spent leaves the column's front slot empty, and the
        marbles behind it SLIDE up into that space on the next frame (user request:
        "the other marbles drop to fill its space" — see sync_marble_column), so
        T is ready for the next roll without the player doing anything.

        The roll boundary is also where the HAND is re-dealt (user request:
        "Between each roll, discard all items except for blocks and draw new ones
        equal to hand size"): the hand's cards, actions, tools and parts go back
        into the deck and a fresh hand is drawn, while the blocks keep their
        squares AND their spent triggers — nothing about the build is reset here,
        because a roll is not a level (see _cycle_hand_between_rolls).
        """
        self._note_settled_roll()
        tutorial.ensure_reached("tools")
        self._sync_tutorial_message()
        # The roll's own payoff joins the run's: each roll scores on its own
        # (its marble starts at the run's base pair again), so the run's total is
        # what its rolls added up to (see _compute_total_score).
        self.score_banked = float(self.score_total)
        self.marbles = []
        self.run_active = False
        self.roll_marble = None
        self.armed_quick.clear()
        self.sync_marble_column()
        # The next roll's hand, dealt now so the player can use it before T.
        self._cycle_hand_between_rolls()
        # ...and the build phase it opens runs on a WHOLE bar: the ROLL changed,
        # so the player's energy is set back to their max (user request: "When
        # the roll or level changes, set the player's current energy to its 'max
        # energy', which starts at 3 in the game"). The bar is set BEFORE the
        # bank below is paid, because what GRANTS energy is applied on top of it
        # (user request: "items that give the player extra energy (such as the
        # Packed scorer) should be applied after the player's current energy is
        # set to its max energy") — which is also how the bar can read more than
        # the player's max.
        #
        # What this roll paid starts again here too: the record R takes back off
        # the bar (see _restore_roll) belongs to the roll being replayed, and an
        # earlier roll's payment was already spent or wiped by this refill.
        self.roll_energy_paid = 0
        self._refill_energy()
        # ...and the energy Packed banked belongs to THIS build phase, which is
        # the next roll's: it is paid into the bar now, once, before the player
        # can spend it (see _pay_next_roll_energy).
        banked = self._pay_next_roll_energy()
        extra = (f" Packed banked +{banked} energy for the next roll."
                 if banked else "")
        if self.hole_marble is None:
            self._set_shop_message(
                "The roll is over and the marble is spent — out of marbles. "
                f"Press Y to give up on this level{extra}")
        else:
            self._set_shop_message(
                "The roll is over — a new hand was drawn, and the next marble "
                f"slid into place. Press T to roll it, or Y to give up on this "
                f"level{extra}")

    def _pay_next_roll_energy(self):
        """Hand the bar the energy Packed banked during the roll that just ended.

        User request: "make the 'packed' scorer give the player 1 extra energy on
        the next roll." A Packed touch happens mid-roll, when there is nothing to
        spend energy on, so it banks the amount in ``next_roll_energy``
        (see _apply_block_score_effect / cards' flat-card firing) and this —
        called from _end_roll, the moment the roll is over and the build phase
        begins — pays it into the bar. It lands ON TOP of the whole bar the roll
        boundary hands back (_refill_energy runs first, user request: "items that
        give the player extra energy (such as the Packed scorer) should be
        applied after the player's current energy is set to its max energy"), so
        the bar reads one past the budget and that extra point is the player's to
        spend. A run that ends instead of rolling again never reaches here, and
        reset_run clears the bank: energy that no next roll can use is not owed to
        anybody.

        What this roll PAID is remembered in ``roll_energy_paid`` so that
        resetting the roll (R, a board edit) can take it back off the bar before
        the roll is replayed — the bank itself is part of the roll's snapshot
        (see ROLL_STATE_FIELDS), and a roll reset for free would mint energy.

        Returns the amount paid (0 when nothing was banked).
        """
        extra = int(getattr(self, "next_roll_energy", 0))
        self.next_roll_energy = 0
        if extra <= 0:
            return 0
        self.energy += extra
        self.roll_energy_paid += extra
        return extra

    def reset_roll(self):
        """R: put the board back to how it was when the last roll started.

        User request: "the only thing r should do is restart the roll." So R is a
        do-over of the ROLL in flight (or of the one that just ended), never of
        the run: the damage it did is undone, its marble is handed back to the
        FRONT SLOT (user request: "when either the run or roll is reset, keep the
        marble that was used for that roll in the hole"),
        and the trial, the level's other rolls and the player's build all stay
        exactly as they are. The board goes back whole, the FOES included: a
        drifter returns up its lane and a Coward back to the spot it fled from,
        so R hands back the roll's damage, its score AND the ground it gave away
        (user request: "when the player presses r, reset the positions of all
        enemies"; see ROLL_PLACE_FIELDS). A foe the PLAYER moved is a board edit
        rather than a roll, so it stays where they put it.

        A run that has not rolled yet has nothing to reset, and nothing here may
        undo a finished run either: once a run has settled, the next T is the
        next run's, so R has nothing left to put back (user request: "Currently
        the player has some ways to restart the level, for example by pressing y
        once and then r in endless mode. Remove these mechanics").

        This is the one place the marbles a reset hands back are accounted for:
        the roll's marble comes out of `roll_marbles_spent` and back into the
        front slot, and whatever was standing there (the marble the column had
        already queued behind it) goes back to the tray. The snapshot does not carry the marbles at
        all, so nothing here can be counted twice — and a roll that has already
        been reset is not reset again, so holding R cannot mint marbles either.

        A reset is also a FRESH START for the build: every block comes out of it
        with its full trigger count (user request: "on restarting a roll by
        pressing r, refill all block triggers"), which the snapshot alone would
        not give — its counts are the triggers the roll began with, and the rolls
        before this one may already have spent them (see _refill_block_triggers).

        A roll is only the roll's to put back: once the player has changed
        something the marble cannot undo — a pack opened, a tool or an action
        used, a purchase or an upgrade made (see _block_roll_undo) — R refuses,
        because rewinding the roll would hand back a board the player has since
        spent its winnings on (user request: "when anything that the marble
        cannot affect is changed (ex opening a pack, using a tool), then don't
        allow the player to reset the roll").

        That refusal is for a roll that has ALREADY ENDED. While the marble is
        still rolling R never refuses (user request: "the player should always be
        able to reset when the marble is still rolling"): anything the player
        changes in that state resets the roll before the change lands, so there
        is never a change left standing over an un-rewound roll (see
        _player_changed).
        """
        if self.awaiting_after_run:
            # The run is over and its result is COMMITTED (see _continue_run):
            # there is no roll left to replay, and R must not be a way back into
            # a level the player has already finished.
            self._set_shop_message(
                "Nothing to reset — the run is over: press Y to move on")
            return False
        snapshot = getattr(self, "_roll_undo", None)
        if snapshot is None:
            # Nothing has been rolled since the board was last laid out, so
            # there is no roll to put back: the run, the build phase and the
            # marble in the front slot are all left exactly as they are.
            self._set_shop_message(
                "Nothing to reset — no roll has started yet")
            return False
        blocked = getattr(self, "roll_undo_blocked", None)
        if blocked and not self.run_active:
            # Something the marble cannot undo has changed since this roll
            # ended, so there is nothing left for R to put back (see
            # _block_roll_undo). While the marble is STILL ROLLING this never
            # refuses: the roll is always the player's to reset (user request:
            # "the player should always be able to reset when the marble is
            # still rolling") — a change made in that state already reset the
            # roll before it landed (see _player_changed).
            self._set_shop_message(
                f"Nothing to reset — {blocked}: the marble cannot undo that")
            return False
        if getattr(self, "_roll_undo_done", False):
            self._set_shop_message(
                "This roll is already back at its start — press T to roll it "
                "again")
            return True
        rolled = snapshot.get("roll_marble")
        waiting = self.hole_marble
        self._restore_roll(snapshot)
        # A restart is a fresh start: every block gets its full trigger count
        # back, including the triggers EARLIER rolls of this run had already
        # spent (user request: "on restarting a roll by pressing r, refill all
        # block triggers"). The snapshot's own counts are the roll's starting
        # ones, so this is the one thing R does not simply put back.
        self._refill_block_triggers()
        # ...and the portal pairs get their travels back too: the budget is the
        # ROLL's, and this is the same roll starting again (user request:
        # "portals should be able to teleport a marble 100 times per roll, not
        # per level").
        self._refill_portal_uses()
        # ...and the marble-opened doors lose the strikes this attempt landed, so
        # the replay has to land three fresh blows (user request: "make the
        # 'bellows' structure only give its reward when the marble touches it 3
        # times on the same roll").
        self._refill_marble_strikes()
        # ...and the roll's visited map goes back with it: the units this
        # attempt reached were never reached by the roll that starts over (see
        # _forget_visited_cells — the snapshot would put its own empty map back,
        # and this says so as plainly as the refills above).
        self._forget_visited_cells()
        # The marble the roll used was never spent, and the one that had already
        # slid into the front slot was never needed: both go back where the
        # player can see them, the roll's own onto the front slot so the same
        # roll can be played again, and the one that was waiting to the FRONT of
        # the tray, where it stood.
        if waiting is not None:
            self.marbles_owned.insert(0, waiting)
        self.hole_marble = rolled
        if rolled is not None and rolled in self.roll_marbles_spent:
            self.roll_marbles_spent.remove(rolled)
        self._roll_undo_done = True
        self.run_started = True
        self.sync_marble_column()
        self._set_shop_message(
            "Roll reset — every block has its triggers back, the marble is at "
            "the front of the column and the roll's damage is undone")
        return True

    def _reset_roll_for_edit(self):
        """A board edit makes the roll in flight invalid, so the ROLL is reset.

        User requests: "make moving a block reset the roll" and "when the player
        assembles or disassembles a block or sells anything, reset the roll."
        Placing, moving, assembling or disassembling a block, and selling
        anything at all, changes the board the marble was rolling over, so
        the roll it played is taken back — its damage, its score and its marble,
        which returns to the front slot (see reset_roll) — while the RUN, its trial,
        its earlier rolls and the energy the build phase has already spent all
        stay. It is called BEFORE the edit lands (see _place_block_at,
        _assemble_block, _disassemble_block, _sell_selected_item,
        _sell_selected_action, _action_death), so the
        edit is applied to the board the reset handed back instead of being
        undone with the roll.

        Only a roll that is still IN FLIGHT is reset. Once the marble has reached
        the finish the roll is over — its marble is spent and its damage and
        score stand — and the build phase that follows is exactly when the player
        rearranges the board, so an edit there is just an edit (user request:
        "When I press 't' and the marble reaches the finish, and then I move an
        item, do not reset the roll"). A build phase with nothing rolled has
        nothing to reset either, so this is a quiet no-op there — nothing here may
        ever throw the run away, and an edit must never do that by accident. R is
        still what takes back a roll that has already ended (see reset_roll).
        """
        if not self.run_active:
            return False
        if getattr(self, "_roll_undo", None) is None:
            return False
        if not self.reset_roll():
            return False
        self._set_shop_message(
            "Board edited — the roll was reset and its marble is back at the "
            "front of the column: press T to roll it again")
        return True

    def _refill_block_triggers(self):
        """Hand every block on the board its full trigger count back.

        The count is `Game._trigger_limit` — the block's own limit plus the
        Concert card's bonus, or one fewer for the blocks Hands tied debuffed —
        so a refill is the same number a fresh run deals. Both boundaries that
        start a board over use it: the RUN (see reset_run) and the ROLL (see
        reset_roll — user request: "on restarting a roll by pressing r, refill
        all block triggers").
        """
        for block in self.board_blocks():
            block.triggers_left = self._trigger_limit(block)

    def _refill_portal_uses(self):
        """Hand every portal pair its travel budget back (see PORTAL_MAX_ACTIVATIONS).

        User request: "portals should be able to teleport a marble 100 times per
        roll, not per level." A portal's 100 travels are the ROLL's, so the budget
        is handed back wherever a roll begins — the level's own first roll (see
        reset_run), every later marble of that level (see start_roll) and the
        restart of a roll (see reset_roll) — rather than only when a level is laid
        out. Both halves of a pair are set here, and physics keeps them in step
        from then on (see _sync_portal_pair_triggers).
        """
        for block in self.board_blocks():
            if block.has_effect(Effect.PORTAL):
                block.portal_uses_left = PORTAL_MAX_ACTIVATIONS

    def _refill_marble_strikes(self):
        """Start every marble-opened door's strike count over (see the bellows).

        User request: "make the 'bellows' structure only give its reward when the
        marble touches it 3 times on the same roll." A bellows still takes
        `MAGNITUDES.BELLOWS_STRIKES` blows in all (see Structure.MARBLE_OPENS),
        but the blows have to fall inside ONE roll, so the count is forgotten
        wherever a roll begins — the level's first roll (see reset_run), every
        later marble of that level (see start_roll) and the restart of a roll
        (see reset_roll, which hands back everything else the roll did too).
        """
        for item in self.shop.items:
            if getattr(item, "kind", None) != "structure":
                continue
            if not Structure.marble_strikes(getattr(item, "value", None)):
                continue                # only the doors the marble opens count
            item.strikes = 0

    def _forget_visited_cells(self):
        """Start the board's visited map over: it belongs to the ROLL.

        User request: "Make the 'explorer' card give +0.2 mult when any marble
        visits a board unit that no marble has been in for that roll, where 0.2
        is a magnitude." The set is what that card pays for — one payment per
        unit — so it is cleared wherever a roll begins: the level's first roll
        (see reset_run), every later marble of it (see start_roll) and an R
        restart (see reset_roll, whose snapshot carries the roll's own empty
        map). Those are the same three boundaries the portal budget, the block
        triggers and the bellows' strikes are handed back on.

        It is also what ui.draw_board paints while the card is owned, so the
        trail on the board is this roll's coverage rather than the level's.
        """
        self.visited_cells = set()

    def _load_hole_marble(self, index=0):
        """Move one marble from the tray onto the column's FRONT slot.

        The front of the column is the marble the next T rolls (user request:
        "the bottom one is used for the run and the other marbles drop to fill
        its space"), so this is the one door a marble is loaded by: the column's
        own sync fills the front slot from the tray (see sync_marble_column),
        and a rewind or a load may put a particular marble there instead. The
        slot holds one marble at a time, so loading another one hands the first
        back to the tray — at its FRONT, where it stood.

        ``index`` is a position in the TRAY (0 is the marble standing directly on
        the front slot).
        """
        if not self.marbles_owned:
            return False
        index = max(0, min(int(index), len(self.marbles_owned) - 1))
        marble = self.marbles_owned.pop(index)
        if self.hole_marble is not None:
            self.marbles_owned.insert(0, self.hole_marble)
        self.hole_marble = marble
        return True

    def begin_marble_drag(self, pos):
        """Pick up the marble under the cursor, to change the column's ORDER.

        User request: "make the player able to change the order that the marbles
        fall." The column is a queue, so the ORDER is the whole of a build phase
        once a marble has been chosen: a drag picks a marble up where it stands
        and drag_marble_to moves it as the cursor travels along the row, so the
        queue the player sees is the queue they will roll (see end_marble_drag).

        Nothing is picked up during a roll or after the run has finished: the
        marbles a roll is between are the ones it will spend, and a run waiting
        for CONTINUE has already spent its marbles for good. A press on
        an EMPTY socket picks nothing up (there is no marble there).
        """
        if self.game_over or self.awaiting_after_run or self.run_active:
            return False
        index = self.marble_column.slot_at(pos)
        if index is None:
            return False
        self.marble_drag_slot = index
        self.marble_drag_from = index
        return True

    def drag_marble_to(self, pos):
        """Move the marble being dragged to the slot under the cursor, live.

        The record is reordered as the cursor moves, not on release (see
        _move_column_marble), so the column always shows the order the player is
        building: a marble dragged past three others shuffles each of them back
        a slot on the way. A cursor that has left the column moves nothing --
        the marble waits where it last was until the mouse comes back or the
        drag is cancelled.
        """
        index = getattr(self, "marble_drag_slot", None)
        if index is None:
            return False
        target = self.marble_column.slot_index_at(pos)
        if target is None or target == index:
            return False
        if not self._move_column_marble(index, target):
            return False
        self.marble_drag_slot = target
        return True

    def end_marble_drag(self, pos=None):
        """Let the dragged marble go where it was last dropped.

        A release INSIDE the column keeps the order the drag built, and a
        release anywhere else is a cancel: the marble goes back to the slot it
        was picked up from, so a drag that goes wrong costs nothing. Either way
        `marble_drag_slot` is cleared, and the column goes on being a view of
        the record it was reordered through.
        """
        index = getattr(self, "marble_drag_slot", None)
        if index is None:
            return False
        self.marble_drag_slot = None
        origin = getattr(self, "marble_drag_from", index)
        self.marble_drag_from = None
        inside = (pos is not None
                  and self.marble_column.rect.collidepoint(pos))
        # A run that finished under the drag has already spent its marbles, so
        # it is a cancel like a release outside the column.
        if not inside or self.game_over or self.awaiting_after_run:
            if origin != index:
                self._move_column_marble(index, origin)
            self._set_shop_message(
                "Marble put back where it was — drag it along the column "
                "to change the order the marbles fall")
            return False
        if index == 0:
            where = "the next marble T rolls"
        elif index == 1:
            where = "one marble from the front"
        else:
            where = f"{index} marbles from the front"
        self._set_shop_message(
            f"Marble moved — it is now {where}. Press T to roll the front one")
        return True

    def _move_column_marble(self, from_index, to_index):
        """Move one marble to another slot, keeping record and view in step.

        The column is a VIEW (see sync_marble_column), so the ORDER lives in the
        record: `column_marbles()` front-first is rewritten and split back into
        the front slot (`hole_marble`) and the marbles behind it
        (`marbles_owned`). A reorder only permutes, so no marble is created or
        lost — the count the player sees is the count they have.
        """
        order = self.column_marbles()
        if not order:
            return False
        from_index = max(0, min(int(from_index), len(order) - 1))
        to_index = max(0, min(int(to_index), len(order) - 1))
        if from_index == to_index:
            return False
        order.insert(to_index, order.pop(from_index))
        self.hole_marble = order[0]
        self.marbles_owned = order[1:]
        self.sync_marble_column()
        return True

    def sync_marble_column(self):
        """Keep the column matching the tray (it is a view, not the record).

        Called after anything that changes `marbles_owned` (a pack's copies, R
        handing a marble back) and once a frame. The column's FRONT slot is
        the marble the next roll uses (user request: "the bottom one is used for
        the run and the other marbles drop to fill its space"), so an empty
        front slot is filled from the tray here: that is what makes the marbles
        behind SLIDE up into the place of the one a roll spent, and what keeps T
        ready for the next roll without the player carrying anything anywhere.

        It is also the moment the codex learns of a marble (see
        _discover_tray_marbles), which makes this the one door every arrival — a
        marble pack, the Marble Bag, a loaded save — already walks through.
        """
        column = getattr(self, "marble_column", None)
        if column is None:
            self.marble_column = MarbleColumn(MARBLE_COLUMN_RECT)
            column = self.marble_column
        if self.hole_marble is None and self.marbles_owned:
            self.hole_marble = self.marbles_owned.pop(0)
        column.sync(self.column_marbles())
        self._discover_tray_marbles()

    def column_marbles(self):
        """The marbles the column shows, FRONT FIRST (slot 0 is the run's)."""
        marbles = list(self.marbles_owned)
        if self.hole_marble is not None:
            marbles.insert(0, self.hole_marble)
        return marbles

    def has_infinite_marbles(self):
        """True when Satoru Gojo lifts the column's capacity.

        User request: "add a card, 'Satoru Gojo' (legendary): you can have
        infinite marbles. Double quantity of all marbles obtained." The card
        reaches the one marble rule nothing else touched (see
        marble_column_free): the column never fills while it is held, so a grant
        is never withheld and no pick is ever refused for want of room. The strip
        still SHOWS MARBLE_COLUMN_CAPACITY slots — it is the top bar's width, not
        the tray's limit — and the marbles behind them slide up as the run spends
        them.
        """
        return self._has_card(Card.SATORU_GOJO)

    def marble_grant_count(self, copies):
        """How many marbles a grant of ``copies`` really hands over.

        Satoru Gojo: "Double quantity of all marbles obtained." The multiplier is
        read here so EVERY door that hands marbles over doubles with it — a
        marble pack's pick (see _receive_pack_item) and the Marble Bag's copies
        (see _deal_marble_bag) — and no door can be left out of the rule.
        """
        copies = max(0, int(copies))
        if not copies or not self._has_card(Card.SATORU_GOJO):
            return copies
        return copies * self.card_magnitude(Card.SATORU_GOJO, "multiplier")

    def marble_pack_grant(self, copies):
        """How many marbles a MARBLE PACK's pick of ``copies`` hands over.

        User request: "In endless mode, make marble packs give half as many
        marbles, rounded up." An endless run is fed by the run's own marbles
        rather than by a level's worth of them, so a pack is worth half what it
        is in an adventure — and rounding UP keeps the rarest pack (one copy)
        worth a marble rather than nothing: 5->3, 4->2, 3->2, 2->1, 1->1.

        One door, read by the pick itself (see _receive_pack_item) and by every
        place that STATES the number — the pack's rule line, its Copies row, the
        marble's own Copies row and the overlay's lost-marble warning — so the
        figure the player is shown is the figure the pick hands over. What it
        halves is the copies a pick is worth, not how many picks a pack keeps.
        """
        copies = max(0, int(copies))
        if not self.is_endless():
            return copies
        return (copies + 1) // 2

    def marble_column_free(self):
        """How many more marbles the column can take (see MARBLE_COLUMN_CAPACITY).

        The column is 15 marbles high, "which is its capacity" (user request), and
        a grant that would overflow it is WITHHELD: everything that hands marbles
        over asks this first (see _receive_pack_item / _deal_marble_bag), and a
        marble pack's overlay warns how many a pick would lose (see
        ui.draw_pack_overlay).

        Satoru Gojo answers MARBLE_COLUMN_UNLIMITED instead (user request: "you
        can have infinite marbles"), which is a cap no grant can overrun — so the
        withholding, the refusal and the warning all stop at once.
        """
        if self.has_infinite_marbles():
            return MARBLE_COLUMN_UNLIMITED
        return max(0, MARBLE_COLUMN_CAPACITY - len(self.column_marbles()))

    def marble_at(self, pos):
        """The marble TYPE standing under ``pos``, or None (see MarbleColumn)."""
        index = self.marble_column.slot_at(pos)
        return self.marble_column.type_at(index)

    def _take_roll_marble_state(self):
        """The per-block state a roll can change, for the rewind (see below)."""
        state = {}
        for cell, block in self.grid.items():
            entry = {
                "triggers_left": getattr(block, "triggers_left", None),
                "scorer_amount": getattr(block, "scorer_amount", None),
                "effect_amounts": _copy.deepcopy(
                    getattr(block, "effect_amounts", None) or {}),
                "_magnitudes": _copy.deepcopy(
                    getattr(block, "_magnitudes", None)),
                "_magnitude_steps": _copy.deepcopy(
                    getattr(block, "_magnitude_steps", None)),
                "quality": Quality.of(block),
                "midas_golden": bool(getattr(block, "midas_golden", False)),
                "_midas_golden_state": _copy.deepcopy(
                    getattr(block, "_midas_golden_state", None)),
                "x": getattr(block, "x", None),
                "y": getattr(block, "y", None),
                "hp": getattr(block, "hp", None),
                "max_hp": getattr(block, "max_hp", None),
                "alive": getattr(block, "alive", None),
                "hits_left": getattr(block, "hits_left", None),
                "hit_flash": getattr(block, "hit_flash", None),
                "random_rolls": dict(getattr(block, "random_rolls", None) or {}),
                # The SHAPE the block stands in, and the shape a fragile one
                # shattered FROM: a marble that rolls over a fragile block
                # turns it into a pass-through field (see physics), and a
                # marble that passes its Key opens every Lock that answers to
                # it (see _unlock_matching_locks). Both are the marble's doing,
                # so both come back when the roll does (user request: "When the
                # player resets the run, make sure to reset EVERYTHING that the
                # marble affected. fragile blocks broken by the marble should
                # revert to their unbroken state").
                "shape": getattr(block, "shape", None),
                "_fragile_shape": getattr(block, "_fragile_shape", None),
                "locked": getattr(block, "locked", None),
                # The ROTATE effect's own turning is the ROLL's doing: a block
                # it spun has to go back to the angle the roll found it on (user
                # request: "on resetting a roll, reset all blocks' angles after
                # they have been rotated by the 'rotate' effect"). The spin is
                # the spin — the block's base angle is the player's, and an A-key
                # rotation is a board edit rather than something the marble did.
                "spin": getattr(block, "spin", None),
                # WHERE the block stands, not just which cell it belongs to: a
                # drifter is a foe wearing a cable car (see Effect.GONDOLA), and
                # the car's travel IS its position, so the rewind has to know it.
                # It is restored for EVERY block, an enemy included — R puts the
                # foes back where the roll found them (see _restore_roll). The
                # float copy is kept too, because that is what an enemy's own
                # movement (a Coward's flee) reads instead of the rect.
                "rect": (pygame.Rect(block.rect)
                         if getattr(block, "rect", None) is not None else None),
            }
            for name in ("gondola_travel", "gondola_dir", "float_x", "float_y",
                         "yeetus_timer", "yeetus_dx", "yeetus_dy"):
                if hasattr(block, name):
                    entry[name] = getattr(block, name)
            state[cell] = entry
        return state

    def _roll_snapshot(self):
        """Everything a roll can change, captured when it starts (for R).

        A roll is a simulation: it damages enemies, spends triggers, breaks
        fragile blocks, slides the drifters along their lanes, banks cash and
        moves the score. R restores exactly this — the board as it stood (a block
        the roll destroyed comes back), every block's own counters AND the pixel it
        stood on, and the run's scalar bookkeeping — and hands the marble back, so
        the roll can be played again from the same board.
        """
        fields = {}
        # A snapshot is a roll beginning, so it begins with an empty ledger of
        # what the roll destroyed or handed over (see roll_undone), and the
        # rewind it offers is whole again: what the PREVIOUS roll could no
        # longer undo says nothing about this one (see _block_roll_undo).
        self.roll_undone = []
        self.roll_undo_blocked = None
        for name in ROLL_STATE_FIELDS:
            if not hasattr(self, name):
                continue
            value = getattr(self, name)
            # `armed_quick` holds the player's own card ITEMS: a deep copy would
            # hand the rewind a set of copies that own nothing (see
            # Game.armed_quick), so it is copied shallowly like every other set.
            fields[name] = (set(value) if isinstance(value, set)
                            else _copy.deepcopy(value))
        return {
            "grid": dict(self.grid),
            "blocks": self._take_roll_marble_state(),
            "fields": fields,
            "roll_marble": self.roll_marble,
            # The HAND the roll was played with: every item the player owned and
            # the square it lay on, plus the draw that dealt them (see
            # _restore_hand). The roll boundary re-deals the hand when the roll
            # ends (see _end_roll / _cycle_hand_between_rolls), and R is meant to
            # take the player back to the roll they are undoing — the same items,
            # not the fresh ones (user request: "when the player presses r, undo
            # the items that were discarded and redrawn: the player should have
            # the same items as in the previous roll, instead of new ones").
            "hand": [(item, self.item_cell(item)) for item in self.owned_items()],
            "drawn": list(getattr(self, "deck_drawn", ())),
        }

    def _player_changed(self, what):
        """The player is changing something the marble cannot undo.

        User request: "the player should always be able to reset when the marble
        is still rolling. if the marble is rolling and the player does anything at
        all to modify the board, then reset the run."

        While the marble is STILL ROLLING the roll is what gives way: it is reset
        HERE, BEFORE the change lands, so the change is applied to the board the
        reset handed back instead of being undone with it (see
        _reset_roll_for_edit) — the same shape every board edit already has. R is
        never refused in that state, because the roll is already back at its
        start (see reset_roll).

        Once the roll is OVER there is nothing in flight to give way, so the
        change only closes the door on R (see _block_roll_undo): a roll already
        banked is not the player's to take back after they have spent its
        winnings.

        ``what`` is the phrase R refuses with when the roll has ended. Returns
        True when a roll in flight was reset.
        """
        if self.run_active:
            return self._reset_roll_for_edit()
        self._block_roll_undo(what)
        return False

    def _block_roll_undo(self, what):
        """Something the marble cannot undo has changed: R can no longer rewind.

        User request: "when anything that the marble cannot affect is changed (ex
        opening a pack, using a tool), then don't allow the player to reset the
        roll." The snapshot puts the BOARD back, and a roll that is replayed
        has to be the last thing that happened to the run for that to mean
        anything: a pack the player opened, a tool or an action they used, a
        purchase, an upgrade or a reroll they paid for all change the player's
        own things — items, packs, the shop, the wallet — which no snapshot
        carries, so R would hand the roll back while keeping them (and, worse,
        would take back the cash the roll won after it had been spent).

        This is the ENDED-roll half of the rule only: a change made while the
        marble is still rolling resets the roll instead of closing it (see
        _player_changed, user request: "the player should always be able to reset
        when the marble is still rolling").

        ``what`` says which change it was, and it is the phrase R refuses with
        (see reset_roll). The first change is kept: it is what closed the door.

        A BOARD EDIT is not one of these — moving, assembling or selling
        something already resets the roll in flight and is put back by the
        rewind itself (see _reset_roll_for_edit) — and neither is a square the
        player BOUGHT with a Board Unit, which is folded into the snapshot (see
        _keep_open_cell).
        """
        if getattr(self, "_roll_undo", None) is None:
            return
        if getattr(self, "_roll_undo_done", False):
            # This roll is already back at its start (a change made it give way,
            # or R was pressed), so there is no rewind left for a change to
            # close: R keeps saying the roll is already back where it started.
            return
        if getattr(self, "roll_undo_blocked", None):
            return
        self.roll_undo_blocked = what

    def _keep_open_cell(self, cell):
        """Fold a square the player BOUGHT into the roll R goes back to.

        R undoes the squares a roll opened (a Bomb's blast, Dynamite, the Survey
        Stone — see ROLL_STATE_FIELDS), because those were the roll's payoff. A
        square opened with a Board Unit the player was HOLDING is not: it was
        paid for, and the unit is not in the snapshot to be handed back, so the
        rewind would take the square and keep the price. Adding it to the live
        snapshot makes it part of the board the roll started on.
        """
        snapshot = getattr(self, "_roll_undo", None)
        if snapshot is None:
            return
        opened = snapshot.get("fields", {}).get("unlocked_cells")
        if opened is not None:
            opened.add(cell)

    def _restore_hand(self, snapshot):
        """Put the ROLL's hand back: the same items on the same squares.

        User request: "when the player presses r, undo the items that were
        discarded and redrawn: the player should have the same items as in the
        previous roll, instead of new ones." A roll ending re-deals the hand (see
        _cycle_hand_between_rolls), so undoing that roll has to re-deal the hand
        it had: every item the snapshot lists is put back on the square it lay
        on, and the DRAW is put back too (the DECK button and drawn_items read
        it).

        Only items the player still OWNS are restored: a tool used up, a card
        thrown away or an item destroyed since the snapshot had already left the
        game, and the rewind is not a resurrection. An item GAINED during the
        roll keeps the square it was given (it is not in the snapshot at all),
        and any square two of them now claim is settled by ensure_board_cells,
        which steps one aside rather than dropping it into the deck.
        """
        for item, cell in snapshot.get("hand", ()):
            if not self.owns_item(item):
                continue
            self.set_item_cell(item, cell)
        self.deck_drawn = [item for item in snapshot.get("drawn", ())
                           if self.owns_item(item)]
        self.ensure_board_cells()

    # -----------------------------------------------------------------------
    # What the roll destroyed for good, so R can hand it back
    # -----------------------------------------------------------------------
    def _note_roll_undone_block(self, block):
        """Remember a block the roll is about to destroy, for the rewind.

        User request: "When the player resets the run, make sure to reset
        EVERYTHING that the marble affected. fragile blocks broken by the marble
        should revert to their unbroken state, the 'gallows' structure that was
        unlocked by the marble and turned into a random pack should turn back
        into its structure, etc."

        A BOMB goes off the instant the marble touches it and a SATANIC block
        dies once the marble leaves it, and both take the item they were built
        from with them (see Game._blast_bomb / _release_block_item). The board
        comes back from the snapshot on its own, but a DESTROYED item does not:
        it has left the inventory, and the rewind is not a resurrection (see
        _restore_hand), so it is written down HERE, before it goes, and
        _undo_roll_changes hands it back.
        """
        if getattr(self, "_roll_undo", None) is None:
            return
        self.roll_undone.append({
            "kind": "block",
            "block": block,
            "item": getattr(block, "source_item", None),
            "cell": (getattr(block, "x", None), getattr(block, "y", None)),
        })

    def _note_roll_undone_structure(self, structure):
        """Remember a structure the marble is about to open (see _undo_roll_changes).

        A door the MARBLE opens (the bellows, Structure.MARBLE_OPENS) answers no
        tool verb, so it can only ever be the roll's doing: opening it spends
        the structure for the level visit (see _consume_structure) and deals its
        reward. Everything the rewind has to be able to put back is recorded
        here — which list it lived in, the shelf slot it held, the record that
        keeps the layout pass from dealing it again — because all of that is
        gone the moment the door opens.
        """
        if getattr(self, "_roll_undo", None) is None:
            return
        cell = self.item_cell(structure)
        slot = self.hold_key(structure)
        locked = (self.shop.locked.index(slot)
                  if slot is not None and slot in self.shop.locked else None)
        self.roll_undone.append({
            "kind": "structure",
            "item": structure,
            "cell": cell,
            "in_shop": structure in self.shop.items,
            "in_toolbox": self.toolbox.contains(structure),
            "slot": slot,
            "locked": locked,
            "spent": self._spent_structure_entry(structure, cell),
            "bonus": getattr(structure, "bonus_index", None),
        })

    def _note_roll_granted(self, item):
        """Remember an item the roll's own doing handed over, for the rewind.

        Two things hand an item over mid-roll: a door the marble opened pays its
        reward (see _pay_structure_reward), and a Fresh trigger deals Reroll
        cards (see _spawn_reroll_cards). Neither is the player's to keep once the
        roll that won them is undone, so each is logged here and taken back by
        _undo_roll_changes.
        """
        if getattr(self, "_roll_undo", None) is None or item is None:
            return
        self.roll_undone.append({"kind": "granted", "item": item})

    def _note_roll_undone_count(self):
        """Remember that the roll counted a block destroyed (see _on_fragile_broken).

        The Undertaker scorer and the Wrecking Ball card both read
        ``run_blocks_destroyed``, so a break the rewind UNDOES must not go on
        paying: the count comes back off with it (see _undo_roll_changes).
        """
        if getattr(self, "_roll_undo", None) is None:
            return
        self.roll_undone.append({"kind": "count"})

    def _undo_roll_changes(self):
        """Put back everything the discarded roll destroyed, and take back what
        it handed over for good.

        User request: "When the player resets the run, make sure to reset
        EVERYTHING that the marble affected." The snapshot covers what the roll
        did to the BOARD — its blocks, their counters and the shape they stood
        in — and the ledger here covers what it did to the player's ITEMS, which
        no snapshot can carry: an item that was destroyed is out of the inventory
        by the time R comes round, and an item the roll won was never in the
        snapshot at all.

        The entries are walked in REVERSE, because that is the order they
        happened in: what a door paid is taken back before the door itself is put
        back on its square. An item the player has already spent or opened is not
        there to take back or restore — spending is never un-spent, exactly as
        the rewind never resurrects (see _restore_hand).
        """
        entries = getattr(self, "roll_undone", None)
        self.roll_undone = []
        for entry in reversed(entries or ()):
            kind = entry.get("kind")
            if kind == "granted":
                self._take_back_granted_item(entry["item"])
            elif kind == "block":
                # The block came back with the board (see _restore_roll); the
                # item it was built from is what the destruction took.
                item = entry["item"]
                if item is None or self.owns_item(item):
                    continue
                self.toolbox.add(item)
                item.placed_cell = entry["cell"]
                entry["block"].source_item = item
            elif kind == "structure":
                structure = entry["item"]
                if entry["in_shop"]:
                    if structure not in self.shop.items:
                        self.shop.items.append(structure)
                elif entry["in_toolbox"] and not self.toolbox.contains(structure):
                    self.toolbox.add(structure)
                if entry["locked"] is not None:
                    held = min(entry["locked"], len(self.shop.locked))
                    self.shop.locked.insert(held, entry["slot"])
                self.spent_structures.discard(entry["spent"])
                if entry["bonus"] is not None:
                    self.spent_bonus_structures.discard(entry["bonus"])
                self.set_item_cell(structure, entry["cell"])
            elif kind == "count":
                self.run_blocks_destroyed = max(0, self.run_blocks_destroyed - 1)

    def _take_back_granted_item(self, item):
        """Take one item the roll handed over back out of the player's items.

        The mirror of _adopt_reward: whatever the marble's own doing gave the
        player belongs to the roll, so undoing that roll takes it away again —
        out of whichever list it joined, off the square it took, and out of the
        ledger of rerolls a run keeps (see _take_back_run_rerolls), so the replay
        counts the cards it deals once.
        """
        ledger = getattr(self, "reroll_cards_run_gain", None)
        if ledger is not None:
            ledger[:] = [seen for seen in ledger if seen is not item]
        if not self.owns_item(item):
            return
        self._forget_item(item)
        self.assigned_toolbox_indexes.pop(item, None)
        self.set_item_cell(item, None)
        for group in (self.cards, self.actions, self.tokens, self.shop.items):
            if item in group:
                group.remove(item)
        if self.toolbox.contains(item):
            self.toolbox.remove(item)

    def _restore_roll(self, snapshot):
        """Put the board and the run's bookkeeping back as the snapshot has it.

        The MARBLES are not part of this: they are handed back by the caller (see
        reset_roll), which is the only place the tray, the front slot and the spent
        list are written outside start_roll / _end_roll.

        The WALLET is not part of it either, only the money THIS ROLL paid (see
        ROLL_STATE_FIELDS): what the discarded roll's own counter gained since the
        snapshot comes back out, and everything the player did around it — a
        chest opened between two rolls, a purchase made in the build phase, a
        structure's opening cost — stays exactly as it was. Money already spent
        is never refunded, so the wallet does not go below $0.

        The BAR works the same way for Packed: an ended roll has already paid the
        energy it banked into the bar (see _pay_next_roll_energy), and the bank
        itself is restored below — so replaying that roll hands that energy back
        out of the bar first. A reset must never mint energy.
        """
        roll_paid = self.run_cash_gained - snapshot["fields"].get(
            "run_cash_gained", self.run_cash_gained)
        self.cash = max(0, self.cash - max(0, roll_paid))
        self.energy = max(0, self.energy - int(
            getattr(self, "roll_energy_paid", 0)))
        self.grid = dict(snapshot["grid"])
        for cell, state in snapshot["blocks"].items():
            block = self.grid.get(cell)
            if block is None:
                continue
            for name, value in state.items():
                if name == "random_rolls":
                    block.random_rolls = dict(value)
                elif name in ROLL_PLACE_FIELDS:
                    # Where it stood — an ENEMY included: a roll slides a
                    # drifter along its lane and sends a Coward running, and R
                    # puts every foe back on the pixel it held when the roll
                    # started, along with the damage and score the roll did
                    # (user request: "when the player presses r, reset the
                    # positions of all enemies").
                    if name == "rect":
                        # A moved block (a cable car slid along its lane) goes
                        # back on the pixel it stood on when the roll started; its
                        # geometry is built from the rect, so it is rebuilt to
                        # match.
                        if value is not None and block.rect != value:
                            block.rect = pygame.Rect(value)
                            block._refresh_geometry()
                    else:
                        setattr(block, name, value)
                elif name == "spin":
                    # A ROTATE block turned by the roll goes back to the angle
                    # the roll found it on, its geometry rebuilt with it: every
                    # cached point, hitbox and drawn shape is built from the
                    # effective angle (user request: "on resetting a roll, reset
                    # all blocks' angles after they have been rotated by the
                    # 'rotate' effect").
                    if value is not None and block.spin != value:
                        block.spin = float(value)
                        block._refresh_geometry()
                elif value is None and not hasattr(block, name):
                    # None means "this block has no such attribute" for the ones
                    # only some blocks carry (a plain block has no hp, no
                    # float_x, no gondola_dir): there is nothing to put back.
                    continue
                else:
                    setattr(block, name, value)
        for name, value in snapshot["fields"].items():
            setattr(self, name, set(value) if isinstance(value, set)
                    else _copy.deepcopy(value))
        # ...then what the roll DESTROYED or handed over for good (see
        # _undo_roll_changes): a bellows the marble opened is a bellows again
        # and the pack it dealt is gone. That happens BEFORE the hand is put
        # back, so an item the roll destroyed returns to the player and the
        # pass below seats it on the square it stood on.
        self._undo_roll_changes()
        # ...and the HAND the roll was played with (see _restore_hand): an ended
        # roll has already re-dealt it (see _end_roll), so undoing the roll puts
        # the items that were discarded and redrawn back where they were.
        self._restore_hand(snapshot)
        self.marbles = []
        self.run_active = False
        self.run_complete = False
        self.armed_quick.clear()
        self.roll_marble = None

    # --- levels ---------------------------------------------------------

    def current_level(self):
        """The Level this run plays (a run IS a level; see components.LEVELS).

        An ENDLESS save has no level to walk (see components.Mode): its run
        plays a random WAVE of structures and enemies on the board the player has
        already unlocked, rolled once for that run and kept in
        ``Game.endless_plan`` so a board edit, an R and a load all deal the
        same wave (see _endless_level).
        """
        if self.is_endless():
            return self._endless_level()
        return level_for(self.run_number)

    def is_endless(self):
        """True when this save plays ENDLESS mode (see components.Mode)."""
        return getattr(self, "mode", Mode.ADVENTURE) == Mode.ENDLESS

    def _endless_level(self):
        """This run's endless wave, laid out on the board the player owns.

        ``cells`` is the unlocked board as offsets from the board's centre, so a
        layout pass opens nothing new and the squares the player unlocked are the
        same squares every run (user request: "unlocked board squares are the
        same and conserved across runs").
        """
        plan = self._endless_plan_for_run()
        # Rebuilt only when the run or the board has changed: the drawing code
        # asks for the level every frame, and a wave of a few dozen squares does
        # not need rolling up 60 times a second.
        key = (plan.get("run"), len(self.unlocked_cells))
        cached = getattr(self, "_endless_level_cache", None)
        if cached is not None and cached[0] == key:
            return cached[1]
        cx, cy = GRID_WIDTH // 2, GRID_HEIGHT // 2
        cells = {(cell[0] - cx, cell[1] - cy) for cell in self.unlocked_cells}
        level = EndlessLevel(plan["run"], cells,
                             [(value, dx, dy)
                              for value, dx, dy in plan["structures"]],
                             [(enemy_type, dx, dy)
                              for enemy_type, dx, dy in plan["enemies"]])
        self._endless_level_cache = (key, level)
        return level

    def _endless_plan_for_run(self):
        """The wave this run of an endless save plays, rolled once.

        A run keeps the wave it was dealt: starting it, resetting the roll (R)
        and loading the save all deal the same squares (the plan is saved with
        the game), so the random layout can neither be rerolled by a reset nor
        turn into a different one behind the player's back. Only advancing to a
        new run rolls a new one (``run_number`` changes).

        A wave's foes are stripped on the way in (user request: "in endless mode,
        remove enemies for now"): a save written while waves still dealt a cast
        plays the same foe-free wave a new one does, and its structures are kept
        exactly as saved.
        """
        plan = getattr(self, "endless_plan", None)
        if plan is None or plan.get("run") != self.run_number:
            plan = self._roll_endless_plan()
            self.endless_plan = plan
            self._endless_level_cache = None
        elif plan.get("enemies"):
            plan["enemies"] = []
            self._endless_level_cache = None
        return plan

    def _roll_endless_plan(self):
        """Roll an endless wave: random structures and nothing else.

        User request: "in endless mode, remove enemies for now" — an endless
        wave deals only its structures. What an endless run asks for instead is
        a SCORE (see _handle_block_contacts): a wave with no foe in it can only
        be passed by beating the run's required score.

        User request: "all structures are random". The squares are the free ones
        NEAREST the wave's Start — the board's centre — so an endless wave's
        structures gather around the block its marble is released from, exactly
        as an adventure level's do (user request: "Make structures that spawn in
        also centered around the start block"); what is rolled is the KIND of
        each one. The squares avoid what the player has already built on (their
        blocks and their items' squares), so the wave lands on free ground
        rather than under the player's furniture; the spawns are stored as
        offsets from the board's centre, the way every level's own plan is (see
        components.Level). A run that rolls fewer free squares than it wants
        simply rolls fewer: the wave is as big as the board allows.
        """
        cx, cy = GRID_WIDTH // 2, GRID_HEIGHT // 2
        taken = set()
        for cell, block in self.grid.items():
            if (getattr(block, "is_level_prop", False)
                    or getattr(block, "is_enemy", False)):
                continue
            taken.add(cell)
        for item in self.owned_items():
            # What the LAST wave left standing is not the player's: the layout
            # pass in _begin_level is about to clear it, so a square it happens
            # to stand on is free ground for the new wave.
            if (getattr(item, "is_level_structure", False)
                    or getattr(item, "is_bonus_structure", False)):
                continue
            cell = self.item_cell(item)
            if cell is not None:
                taken.add(cell)
        free = [cell for cell in self.unlocked_cells
                if cell not in taken and cell != (cx, cy)]
        # Nearest the centre first, reading order only inside one ring (the
        # CHEBYSHEV ring, as the game's own seating counts it — see
        # Game._free_board_cell).
        free.sort(key=lambda cell: (max(abs(cell[0] - cx), abs(cell[1] - cy)),
                                    cell[1], cell[0]))
        # No enemies for now (ENDLESS_ENEMY_COUNT is kept for when they come
        # back); the wave's enemy list stays in the plan so a save written
        # either way reads the same shape.
        enemies = []
        # The plan rolls the LEVEL's full offer; the SLIM PICKINGS cut is applied
        # where the wave is laid out, so both modes lose their structure in the
        # same one place (see _place_level_structures).
        wanted_structures = STRUCTURES_PER_RUN
        structures = []
        for cell in free[:min(wanted_structures, len(free))]:
            structures.append([rarity_weighted_choice(Structure.ORDER,
                                                      Structure.rarity,
                                                      Structure.frequency),
                               cell[0] - cx, cell[1] - cy])
        return {"run": self.run_number, "structures": structures,
                "enemies": enemies}

    def live_enemies(self):
        """Every enemy still standing on the board."""
        return [block for block in self.board_blocks()
                if getattr(block, "is_enemy", False) and block.alive]

    def _begin_level(self, deal_pack=True):
        """Lay out the level this run plays: its squares, props, structures and cast.

        User request: "load the level beforehand instead of when the game
        updates so that the level does not appear to change randomly." A level is
        laid out when it becomes the current one — a brand-new game (see
        _reset_board_to_start) and the CONTINUE that advances to the next run
        (see _continue_run) — and starting a run only puts that same layout BACK:
        the props go on their own offsets, the enemies come back to their own
        squares at full health and the structures keep the squares they stand on
        (see _place_level_props / _place_level_enemies / _place_level_structures).
        Nothing here reads the board to decide where things go, so the level the
        player builds against is the level they play.
        """
        level = self.current_level()
        # A DIFFERENT level replaces everything the previous one laid out; the
        # SAME level (a run start, a load) keeps what is standing, so
        # nothing about it can move.
        same_level = getattr(self, "level_number", None) == level.number
        if not same_level:
            # Midas Ball's temporary golden blocks last only for the level they
            # were gilded in.
            self._end_midas_golden()
            # A level that is only now being laid out owes its full cast of
            # structures: the ones the last level spent were the last level's,
            # and so were the ones it rerolled into something else.
            self.spent_structures = set()
            self.spent_bonus_structures = set()
            self.structure_rerolls = {}
            # ...and its whole cast of enemies, minus the ones a marble defeated
            # before the layout (see Game.spent_enemies / enemies_owed), and none
            # of the old level's foes are "in the player's hands as parts" any
            # more.
            self.spent_enemies = set()
            self.stripped_enemies = set()
            self._pending_structure_modifiers = {}
            # A new level is owed its whole cast, so its kill count starts over.
            # Re-laying the SAME level (a load) keeps the count the save
            # restored: the kills this level has already seen are what makes a
            # disassembled enemy still owed (see enemies_owed).
            self.enemies_defeated = 0
        self.level_number = level.number
        # The big number starts a run at zero. A level is cleared by its SCORE
        # reaching the target (see score_beats_target), so a run must not open —
        # or be laid out for a new one — holding the last run's total, and the
        # readout above it belongs to the run being played.
        self.score_total = 0.0
        self._open_level_region(level.cells)
        self._place_level_props(level)
        self._place_level_structures(level, keep=same_level)
        self._place_level_enemies(level, keep=same_level)
        # The all-finishes trial's goals stand on the locked frontier, so they are
        # part of the layout — placed here, after the props that share the grid
        # with them, and before the Start block is fixed (which reads what is
        # already claimed).
        self._place_trial_finishes()
        if not same_level and not self.is_endless():
            # A NEW level begins somewhere else (user request: "In adventure,
            # make the start block be fixed in a different part of the level map
            # for each level"): the START block is taken up and put down on the
            # square this level fixes it on. An R and a load re-lay the
            # SAME level and leave it exactly where it stands.
            self._fix_start_block(level)
        # The board's heights are read against the START block, so every block's
        # factor is derived again once the layout (and the Start's square) is
        # settled (see height_factor / _refresh_height_factors).
        self._refresh_height_factors()
        if deal_pack and not same_level:
            # Every RUN deals a ball pack (user request: "each run, a 'ball pack'
            # appears on the board"): it is the run's supply of marble packs, and
            # a run that has just been laid out is the one that gets it. A LOAD is
            # not a run start, so it deals none (see save_system's _load_save_data
            # — the packs the save holds come back with its items).
            self._place_ball_pack()
            # The MARBLE BAG's marbles are handed over here too, for the same
            # reason: this block runs once per LEVEL VISIT, so a board
            # edit, an R and a load never deal the bag a second time.
            self._deal_marble_bag()

    def _place_ball_pack(self):
        """Put this run's BALL PACK on the board (see items.roll_ball_pack).

        User request: "make ball packs give marbles of any marble rarity as
        options, with marble rarities not affecting their frequency, instead of
        having marble packs as options. the ball pack should have a pack size of
        4, keep 1." It is the player's item, not the level's: it takes a free
        square the way any gained pack does, is opened with S like any pack, and
        its pick hands marble copies straight to the tray (see
        Game._receive_pack_item). From there on it is an ORDINARY item — one the
        player leaves a roll or a level without opening is discarded into the
        deck like anything else, rather than staying on the board beside the pack
        the next run is dealt (user request: "Currently, ball packs are never
        discarded. remove this mechanic."; see _stays_out_of_the_deck).

        The PROSPECTOR card deals it one rung up its ladder (user request:
        "prospector: the run's ball pack is dealt one size bigger"), so a
        Prospector run starts with a 5-option ball pack without paying for the
        upgrade, still keeping one marble.
        """
        size = None
        if self._has_card(Card.PROSPECTOR):
            size = min(BALL_PACK_MAX_SIZE,
                       BALL_PACK_BASE_SIZE
                       + int(self.card_magnitude(Card.PROSPECTOR, "size")))
        pack = roll_ball_pack(size=size)
        self._adopt_pack(pack)
        self._on_item_gained(pack)
        return pack

    def _deal_marble_bag(self):
        """Hand over the MARBLE BAG card's marbles for this run.

        User request: "marble bag: start each run with 2 extra marbles of the
        rarest type you own." The marbles go into the TRAY like any the player
        wins (see _receive_pack_item, the one place a pack grows the tray), so
        the column and the spent list stay consistent — the invariant that keeps
        the count from drifting.

        The column's CAPACITY holds: a bag that cannot fit every copy hands over
        only what fits (user request: the extra is withheld), and a full column
        hands over nothing.

        Called from _begin_level's once-per-level block, next to the ball pack: a
        board edit, an R and a load all leave the bag alone, so the card
        cannot mint marbles by being reset.
        """
        if not self._has_card(Card.MARBLE_BAG):
            return []
        kind = self._rarest_owned_marble()
        # Satoru Gojo doubles what any door hands over (see marble_grant_count),
        # and lifts the column's capacity whole (see marble_column_free), so the
        # bag's copies are the only thing left to withhold.
        copies = min(self.marble_grant_count(
                         int(self.card_magnitude(Card.MARBLE_BAG, "copies"))),
                     self.marble_column_free())
        if copies <= 0:
            return []
        self.marbles_owned.extend([kind] * copies)
        self.sync_marble_column()
        return [kind] * copies

    def _rarest_owned_marble(self):
        """The rarest marble type the player owns, or vanilla when they own none.

        "Rarest" is the marble rarity ladder's order (see components.marble_rarity
        and Rarity.ORDER): the top tier the column holds. Vanilla is the
        plain marble a save starts with, so the bag is never empty-handed.
        """
        kinds = list(self.marbles_owned)
        if self.hole_marble is not None:
            kinds.append(self.hole_marble)
        if not kinds:
            return MarbleType.VANILLA
        return max(kinds, key=lambda kind: Rarity.ORDER.index(marble_rarity(kind)))

    def _open_level_region(self, cells):
        """Unlock the board squares this level opens up.

        ``cells`` are the level's own squares, offset from the centre square of
        the board (see components.Level), so each level pre-unlocks a different
        SHAPE of board. A level only ever UNLOCKS squares: anything already
        unlocked (an earlier level's squares, a Board Unit the player bought)
        stays unlocked.
        """
        for dx, dy in cells:
            cell = (GRID_WIDTH // 2 + dx, GRID_HEIGHT // 2 + dy)
            if 0 <= cell[0] < GRID_WIDTH and 0 <= cell[1] < GRID_HEIGHT:
                self.unlocked_cells.add(cell)
        self._board_walls_dirty = True

    def _level_cell(self, dx, dy):
        """The board square a level's offset lands on."""
        return (GRID_WIDTH // 2 + dx, GRID_HEIGHT // 2 + dy)

    def _player_cells(self):
        """The squares the PLAYER's own things stand on — never the level's.

        A level lays itself out against this, so its furniture and its cast never
        land on something the player built, and the player's build never pushes
        them about: the level's plan is its own offsets, and it is only ever
        filled IN, never re-decided (user request: "load the level beforehand
        ... so that the level does not appear to change randomly"). Counting the
        level's own blocks here is what used to make the second layout move
        everything.
        """
        cells = set()
        for item in self.owned_items():
            cell = self.item_cell(item)
            if cell is not None:
                cells.add(cell)
        for cell, block in self.grid.items():
            # The level's own furniture and its own cast are not the player's;
            # an enemy the PLAYER rebuilt (no plan index) is (see is_level_enemy).
            if (getattr(block, "is_level_prop", False)
                    or self.is_level_enemy(block)):
                continue
            cells.add(cell)
        return cells

    def _player_block_cells(self):
        """The squares the player's own BLOCKS stand on (their items aside).

        A structure is placed on its level's own square whatever item happens to
        lie there — an item is scenery and takes another square on the next
        layout pass — but never on a block the player built, which is why this is
        the narrower question (see _place_level_structures).
        """
        return {cell for cell, block in self.grid.items()
                if not getattr(block, "is_level_prop", False)
                and not self.is_level_enemy(block)}

    def _claim_level_square(self, cell):
        """Give ``cell`` to the LEVEL, moving an ITEM lying there aside.

        The level's props, its cast and its structures stand on the squares the
        level planned for them (see components.Level), and an item lying on one
        of those squares is SCENERY: it steps aside to another free square rather
        than taking the level's own furniture's square away, exactly as an item
        already does for a structure (see _place_level_structures).

        A BLOCK is different: a square the player has built on is theirs, and the
        level never moves their build out of the way (a foe whose square has been
        built over is simply not dealt — see _place_level_enemies). True when the
        square is free for the level's thing.
        """
        if cell in self.grid:
            return False
        for item in list(self.owned_items()):
            if self.item_cell(item) == cell:
                self._seat_aside(item, cell)
        return cell not in self.grid and all(
            self.item_cell(other) != cell for other in self.owned_items())

    def _place_level_props(self, level):
        """Build the blocks the level places for the player.

        A level's props are its own furniture -- walls, bouncers, accelerators to
        climb with, phase blocks, slopes, shelves, a key and its lock. They are
        not the player's: they cannot be selected, taken up or sold (see
        _erase_block_at), and they are REBUILT on their own squares whenever the
        level is put back, so a broken or bombed one comes back exactly where it
        was. Their square is the level's own offset and never the board's state,
        so laying the level out twice cannot move it; only a square the PLAYER
        has built on is left to the player.
        """
        for cell in [cell for cell, block in self.grid.items()
                     if getattr(block, "is_level_prop", False)]:
            del self.grid[cell]
        taken = self._player_cells()
        for marker, dx, dy in level.props:
            cell = self._level_cell(dx, dy)
            if cell not in self.unlocked_cells:
                continue
            if cell in taken and not self._claim_level_square(cell):
                # A BLOCK of the player's stands there: the prop gives way, the
                # way it always has.
                continue
            parts = PROP_PARTS.get(marker)
            if parts is None:
                continue
            block = Block(cell[0], cell[1],
                          shape=parts.get("shape", Shape.RECT),
                          effects=parts.get("effects"),
                          angle=parts.get("angle", 0),
                          key_number=parts.get("key_number", 0))
            block.is_level_prop = True
            self.grid[cell] = block
            taken.add(cell)

    def _trial_finish_at(self, cell):
        """The trial's finish block standing on ``cell``, or None.

        The all-finishes trial turns some of the board's LOCKED edge squares into
        finish blocks (see _place_trial_finishes), and they are ordinary blocks
        in the grid — that is what `_board_wall_blocks` asks here, so the wall it
        would build on that square is left to the block the player can see.
        """
        block = self.grid.get(tuple(cell))
        if getattr(block, "trial_finish", False):
            return block
        return None

    def _clear_trial_finish(self, cell):
        """Take the finish block off ``cell``, if the trial put one there.

        Returns the block it removed (None when there was none): unlocking that
        square turns the wall back into floor (see _unlock_cell), and every
        layout pass clears the whole set (see _clear_trial_finishes).
        """
        block = self._trial_finish_at(cell)
        if block is not None:
            del self.grid[tuple(cell)]
        return block

    def _structures_taken_by_trial(self):
        """How many structures the run's trial takes off a level's plan.

        User request: "make the 'slim pickings' trial cause the game to give the
        player 1 less structure on that level." One under Slim pickings, none
        under any other trial (and none with the trial system switched off — see
        active_trial), read wherever a level's or a wave's structures are
        planned so the offer the player sees is the offer they get.
        """
        return 1 if self._has_trial(Trial.SLIM_PICKINGS) else 0

    def _trim_structures_for_trial(self):
        """Slim pickings: take a structure off the level already laid out.

        The plan is cut by one for a level laid out under the trial (see
        _place_level_structures), but a trial BOUGHT while the player is building
        has to bite the board on screen, exactly as it bites the shop (see
        _trim_shop_for_trial). The last structures the LEVEL put out go — never
        one Picky generated (see _place_bonus_structures) and never one the
        player has already opened.

        The count is measured against the level's own plan, so calling this again
        (the player switching away from the trial and back) can never whittle the
        level down further than one. Returns how many were removed.
        """
        taken = self._structures_taken_by_trial()
        if not taken:
            return 0
        level = self.current_level()
        wanted = max(0, len(getattr(level, "structure_spawns", ())) - taken)
        standing = [item for item in self.shop.items
                    if getattr(item, "is_level_structure", False)
                    and not getattr(item, "is_bonus_structure", False)]
        excess = len(standing) - wanted
        if excess <= 0:
            return 0
        victims = sorted(standing,
                         key=lambda item: getattr(item, "plan_index", -1))[-excess:]
        for victim in victims:
            self.shop.items.remove(victim)
            self.set_item_cell(victim, None)
            self._forget_item(victim)
        return len(victims)

    def _clear_trial_finishes(self):
        """Convert every finish block the trial put out back into a locked square.

        User request: "are converted back to locked board squares after the
        level." The squares were never unlocked — the blocks merely stood on the
        wall — so converting back is taking the blocks away: the wall cache is
        marked dirty, which puts the solid wall back where each one stood.
        Returns how many were removed.
        """
        cleared = 0
        for cell in [cell for cell, block in self.grid.items()
                     if getattr(block, "trial_finish", False)]:
            del self.grid[cell]
            cleared += 1
        if cleared:
            self._board_walls_dirty = True
        return cleared

    def _place_trial_finishes(self):
        """Stand the all-finishes trial's finish blocks on the locked frontier.

        User request: "make the 'all finishes' trial convert a random 1/4 of
        locked board squares on the frontier into finish blocks that have the
        'immobile' keyword, are not sellable or destroyable, and are converted
        back to locked board squares after the level."

        The squares are the board's FRONTIER — the locked squares that share an
        edge with an unlocked one (see Game._locked_adjacent_cells), which is the
        only locked ring a marble can reach — and a quarter of them are picked at
        random. The pick is part of the run's trial DECISION (see
        _roll_trial_decision), so replaying the run, restarting it or loading the
        save puts the same finish blocks back; only a new run, or buying a
        different trial, picks again.

        Each one is a FINISH-scorer block flagged `trial_finish`: it finishes the
        marble exactly as the player's own Finish block does, wears the
        `immobile` keyword, and is refused by every door that moves, sells or
        destroys (see Keyword.immobile / Game._unsellable). The wall that would
        otherwise stand on that square is skipped, so the block the player sees
        is the surface the marble meets (see Game._board_wall_blocks).
        """
        self._clear_trial_finishes()
        if not self._has_trial(Trial.ALL_FINISHES):
            return 0
        picks = self._trial_picks(Trial.ALL_FINISHES)
        if picks is None:
            self.trial_decision = self._roll_trial_decision()
            picks = self._trial_picks(Trial.ALL_FINISHES) or {}
        placed = 0
        for cell in sorted(picks.get("finish_cells", ())):
            if not self.is_cell_locked(*cell):
                # The player bought that square with a Board Unit: it is their
                # floor now, and a finish block standing on it would be a free
                # goal they paid themselves into.
                continue
            if self.item_at_cell(cell) is not None:
                continue
            origin = (MARBLE_BOX_COORDS[0], MARBLE_BOX_COORDS[1])
            block = Block(cell[0], cell[1], shape=Shape.RECT,
                          effect=Effect.NONE, scorer=Scorer.FINISH,
                          scorer_amount=0, origin=origin)
            block.trial_finish = True
            # The level's, not the player's: `is_level_prop` is what every
            # door that moves, sells or destroys the player's own blocks
            # already refuses, and what the build phase leaves alone.
            block.is_level_prop = True
            self.grid[cell] = block
            placed += 1
        if placed:
            self._board_walls_dirty = True
        return placed

    def _apply_structure_born_modifiers(self, item, key, value):
        """Give a recreated level/bonus structure the modifiers a save recorded.

        Level structures are not saved as items (see save_system._save_data):
        they are put back by laying the level out. Without this replay the deck
        dealt a perfectly normal structure would take a fresh roll on every
        load, so a save could reopen with it turned golden, diamond or
        negative (user report: "when I closed a save and then reopened it, one
        of the structures in the save turned from its normal version into its
        diamond version"). A key with no record (a new level, an old save) is
        dealt as before.
        """
        pending = getattr(self, "_pending_structure_modifiers", None) or {}
        record = pending.pop(key, None)
        if record is not None:
            saved_value = record.get("value")
            if saved_value is None or int(saved_value) == int(value):
                for modifier, stacks in record.get("modifiers") or ():
                    Modifier.set_stacks(item, int(modifier), int(stacks))
                if record.get("negative_rolled", False):
                    item.negative_rolled = True
                return
        rolling.roll_pack_structure_modifiers(item)

    def _place_level_structures(self, level, keep=True):
        """Put the level's structures on the board, where its plan puts them.

        A structure is part of the LEVEL now (user request: "add structures as
        part of the level"): a pit, a crystal pool or a mirror stands on one of
        the level's own squares, wears no padlock and costs nothing, and a tool
        opens it where it lies (see Game._apply_tool). Every run clears the
        previous level's structures and lays out this level's own.

        The level offers STRUCTURES_PER_RUN of them (user request: "have 4
        structures each run instead of 1"), so a square the player has already
        built on does not shrink the offer: the structure moves to the free
        square nearest the one the level picked. A structure the level ALREADY
        has keeps the square it stands on — the plan is filled in, never
        re-decided — so starting a run again cannot shuffle them.

        A structure the player REROLLED is the plan's own entry in another
        shape (see Game.structure_rerolls): the plan deals what the reroll made
        of it, so the reroll survives every later layout pass exactly as an
        opened structure's absence does.

        The SLIM PICKINGS trial takes one of them away (user request: "make the
        'slim pickings' trial cause the game to give the player 1 less structure
        on that level"): the plan is cut by one, so the level really offers
        fewer — the CONTRACTOR card's own extra is a purchase of the player's and
        is never what the trial takes.
        """
        rerolled = getattr(self, "structure_rerolls", None) or {}
        own = [(index, rerolled.get(index, value), dx, dy)
               for index, (value, dx, dy)
               in enumerate(level.structure_spawns)]
        # Slim pickings: the level hands out one fewer structure than it would
        # (see the note above). The trial takes an entry the level has NOT
        # already dealt, so a structure standing on the board is never the one it
        # takes away — a save/load lays the level out again, and the cut entry
        # used to be dropped on the way back in even though the player could see
        # it. With nothing standing (a level laid out afresh) that is its last
        # entry, exactly as before.
        cut = self._structures_taken_by_trial()
        planned = own
        if cut > 0 and own:
            standing = {getattr(item, "plan_index", None)
                        for item in self.shop.items
                        if getattr(item, "is_level_structure", False)}
            spare = [entry for entry in own if entry[0] not in standing]
            taken = (spare if len(spare) >= cut else own)[-cut:]
            gone = {entry[0] for entry in taken}
            planned = [entry for entry in own if entry[0] not in gone]
        # The CONTRACTOR card's extra structure is one more entry of the same
        # plan, keyed by the next free plan index so a reroll of it is its own
        # (see _contractor_spawn).
        extra = self._contractor_spawn(level)
        if extra is not None:
            index = len(level.structure_spawns)
            planned.append((index, rerolled.get(index, extra[0]), extra[1], extra[2]))
        still_needed = {}
        # A plan entry the player has already OPENED is no longer owed: it does
        # not count towards what the level still has to lay out, and the pass
        # below never deals it again (user report: "when I opened a chest and then
        # began a roll, the chest reappeared on the board"). The record names the
        # ENTRY, so this holds however far the structure was moved before it was
        # spent (see _spent_structure_entry).
        spent_entries = self._spent_structure_entries()
        for index, value, _dx, _dy in planned:
            if index in spent_entries:
                continue
            still_needed[value] = still_needed.get(value, 0) + 1
        # What the level already has stays, and takes one of its plan's entries;
        # anything over belongs to a level (or a run) that is over. A structure
        # Picky put out is not the level's to count: it has its own plan (see
        # _place_bonus_structures).
        kept = []
        for item in [item for item in self.shop.items
                     if getattr(item, "is_level_structure", False)
                     and not getattr(item, "is_bonus_structure", False)]:
            if keep and still_needed.get(item.value, 0) > 0:
                still_needed[item.value] -= 1
                kept.append(item)
                continue
            if item in self.shop.items:
                self.shop.items.remove(item)
            self.set_item_cell(item, None)
            self._forget_item(item)
        # The structures Picky generated for this run keep their squares too.
        bonus_cells = {self.item_cell(item) for item in self.shop.items
                       if getattr(item, "is_bonus_structure", False)}
        taken = (self._player_block_cells()
                 | {self.item_cell(item) for item in kept}
                 | {cell for cell in bonus_cells if cell is not None})
        for index, value, dx, dy in planned:
            if index in spent_entries:
                continue
            if still_needed.get(value, 0) <= 0:
                continue
            still_needed[value] -= 1
            cell = self._level_cell(dx, dy)
            # A structure the player has already OPENED this level visit stays
            # gone, wherever it stood: laying the level out again (a board edit,
            # an R, a T) must not hand out another pack (user report: moving the
            # tool used to put the structure back). The entries above are the
            # plan's own answer; this square check is what an OLD save's record
            # (value and square, no entry) still reads.
            if self._structure_is_spent(value, cell, index):
                continue
            if cell not in self.unlocked_cells or cell in taken:
                cell = self._free_level_cell(level, taken, dx, dy)
                if cell is None:
                    continue
                if self._structure_is_spent(value, cell, index):
                    continue
            # The structure's square is the level's, but the item standing on it
            # is the PLAYER's: it steps aside to another square rather than
            # being pushed into the deck, exactly like an item a block is built
            # or a structure is moved over (a tool that vanished into the deck
            # was a bug, not a layout).
            for other in self.owned_items():
                if self.item_cell(other) == cell:
                    self._seat_aside(other, cell)
            item = StructureItem(value, Structure.PRICES[value])
            self._apply_structure_born_modifiers(item, ("level", index), value)
            item.is_level_structure = True
            # Which entry of the level's plan this is: a reroll (see
            # Game._action_reroll) rewrites that entry rather than moving the
            # structure, so the layout pass below keeps dealing what the reroll
            # made of it.
            item.plan_index = index
            # The structure stands on the square its LEVEL picked (user request:
            # "make structures be placed in different areas of the level, instead
            # of always at the top"). It has to be the item's BOARD SQUARE, not
            # its shelf col/row: those are the shop's drawing cells, and an item
            # with no board square is laid out by the next ensure_board_cells in
            # rings around the START block -- which is the middle of the level,
            # not where its level wants it (see Game._free_board_cell).
            self.set_item_cell(item, cell)
            self.shop.items.append(item)
            taken.add(cell)
        # ...and Picky's permanent structures stand alongside the level's own.
        self._place_bonus_structures(level, taken)

    def _contractor_spawn(self, level):
        """The extra structure the CONTRACTOR card lays out, or None.

        User request: "contractor: every run lays out one more structure." It is
        one more entry of the level's OWN plan — the level's next authored kind,
        on the nearest of its squares the plan does not already use (the START's
        own square is not one of them; see Level._start_cell) — so it is
        DERIVED rather than rolled: an R, a board edit and a load all
        land the same structure on the same square, and nothing needs saving.
        """
        if not self._has_card(Card.CONTRACTOR):
            return None
        kinds = tuple(getattr(level, "authored_structures", ()) or (Structure.PIT,))
        value = kinds[level.number % len(kinds)]
        start_cell = level._start_cell()
        used = {(dx, dy) for _, dx, dy in level.structure_spawns}
        if start_cell is not None:
            used.add(start_cell)
        cells = [cell for cell in level.cells if cell not in used]
        if not cells:
            return None
        # The next square OUT from the START, in the same rings the level's own
        # four are laid on (see Level._structure_spawns), so the extra structure
        # joins them around the block the marble is released from.
        ax, ay = start_cell if start_cell is not None else (0, 0)
        return (value, *min(cells, key=lambda cell: (
            max(abs(cell[0] - ax), abs(cell[1] - ay)), cell[1], cell[0])))

    def _reroll_bonus_structures(self):
        """Roll this run's Picky structures: one random structure per point.

        User request: "make the 'picky' scorer reward a permanent new random
        structure generated every run instead of a new 'shop slot'." The COUNT
        (``bonus_structures``) is permanent — one per whole Picky point banked —
        while the structure itself is NEW every run, which is what the old bonus
        shop slot did with an offer. Called at the start of a run, before the
        level is laid out, so the roll lands on the board the player then builds
        against and nothing in the run can reshuffle it.
        """
        count = max(0, int(getattr(self, "bonus_structures", 0)))
        self.bonus_structure_values = [
            rarity_weighted_choice(Structure.ORDER, Structure.rarity,
                                   Structure.frequency)
            for _ in range(count)]

    def _refresh_bonus_structures(self):
        """Top this run's Picky structures up after another one is banked.

        A Picky point that converts mid-run (a resource pack can bank the last
        half of one — see Game._convert_banked_points) buys a structure for the
        run being played as well as for every run after it, so the plan grows by
        one value and the board is topped up at once. The full re-roll still
        happens at the start of the next run (see _reroll_bonus_structures).
        """
        while len(getattr(self, "bonus_structure_values", [])) < int(
                getattr(self, "bonus_structures", 0)):
            self.bonus_structure_values.append(
                rarity_weighted_choice(Structure.ORDER, Structure.rarity,
                                       Structure.frequency))
        taken = set(self._player_block_cells())
        for item in self.shop.items:
            cell = self.item_cell(item)
            if cell is not None and getattr(item, "is_level_structure", False):
                taken.add(cell)
        self._place_bonus_structures(self.current_level(), taken)

    def _place_bonus_structures(self, level, taken):
        """Put this run's Picky structures on the board, next to the level's own.

        They are the player's REWARD rather than the level's furniture, but they
        live in the same place (a free square of the level, standing free and
        opened with a card like any other structure — see Game._apply_tool), so
        they are marked ``is_level_structure`` too: nothing refunds them, nothing
        sells them, and the level's own layout passes leave them alone. What
        marks them apart is ``is_bonus_structure``, so the level's plan never
        counts them against its own four and a re-roll can replace them.

        One that already stands where its plan entry put it is KEPT, so an
        unlock, a board edit, an R or a load cannot move it: only the run's own
        re-roll (see _reroll_bonus_structures) changes what is standing. One the
        player has already OPENED this visit stays gone (see
        Game.spent_bonus_structures), exactly as an opened level structure does.
        """
        values = list(getattr(self, "bonus_structure_values", []))
        count = max(0, int(getattr(self, "bonus_structures", 0)))
        # The plan must be exactly as long as the permanent count: a save from
        # before this reward (or a test that set only the count) has no values,
        # and an old count may have left extras behind.
        while len(values) < count:
            values.append(rarity_weighted_choice(Structure.ORDER,
                                                 Structure.rarity,
                                                 Structure.frequency))
        del values[count:]
        self.bonus_structure_values = list(values)
        spent = getattr(self, "spent_bonus_structures", set())
        standing = [item for item in list(self.shop.items)
                    if getattr(item, "is_bonus_structure", False)]
        # Keep the ones that still match the plan, in order; everything else
        # (an extra from an old count, or one the re-roll replaced) goes.
        kept = []
        for index, value in enumerate(values):
            match = next((item for item in standing
                          if getattr(item, "bonus_index", None) == index
                          and item.value == value), None)
            if match is not None:
                kept.append(match)
                standing.remove(match)
                continue
        for item in standing:
            if item in self.shop.items:
                self.shop.items.remove(item)
            self.set_item_cell(item, None)
            self._forget_item(item)
        placed = {getattr(item, "bonus_index", None) for item in kept}
        # Picky's structures gather round the START as the level's own do (user
        # request: "Make structures that spawn in also centered around the start
        # block"): `_free_level_cell` measures from a plan OFFSET, so the block
        # the marble is released from is given as one.
        origin = self._layout_origin()
        offset = ((origin[0] - GRID_WIDTH // 2, origin[1] - GRID_HEIGHT // 2)
                  if origin is not None else (0, 0))
        for index, value in enumerate(values):
            if index in placed or index in spent:
                continue
            cell = self._free_level_cell(level, taken, *offset)
            if cell is None:
                # The level has no square left: the structure waits for a run
                # with room rather than being forced onto the player's build.
                continue
            for other in self.owned_items():
                if self.item_cell(other) == cell:
                    self._seat_aside(other, cell)
            item = StructureItem(value, Structure.PRICES[value])
            self._apply_structure_born_modifiers(item, ("bonus", index), value)
            item.is_level_structure = True
            item.is_bonus_structure = True
            item.bonus_index = index
            self.set_item_cell(item, cell)
            self.shop.items.append(item)
            taken.add(cell)

    def _structure_is_spent(self, value, cell, plan_index=None):
        """True when this structure was already opened on this level visit.

        The level visit's record of spents is `(value, plan entry, x, y)` (see
        Game.spent_structures / _spent_structure_entry): a structure is a thing
        the player OPENED, not a reward to be re-dealt by the next layout pass.

        The PLAN ENTRY is what decides it, not the square (user report: "when I
        opened a chest and then began a roll, the chest reappeared on the
        board"). A structure is the player's to MOVE before opening it, so the
        square it was opened on need not be the square its plan names — and the
        level's layout pass reads the plan, which would deal the same entry
        again. Matching the entry keeps a used structure gone wherever it was
        spent, whatever the entry had been rerolled into when it was opened.
        Entries written by an older save name no entry (-1), and a caller may
        only know the square; both fall back to matching the value and the
        square.
        """
        for entry in self.spent_structures:
            if len(entry) > 3:
                entry_value, entry_index, x, y = entry
            else:
                entry_value, x, y = entry
                entry_index = -1
            if plan_index is not None and entry_index == plan_index >= 0:
                return True
            if (entry_value == value and cell is not None
                    and (x, y) == (cell[0], cell[1])):
                return True
        return False

    def _spent_structure_entries(self):
        """The PLAN ENTRIES this level visit has already opened.

        The layout pass reads this to know which of the level's structures it no
        longer owes (see _place_level_structures): an entry the player opened is
        spent for the visit however far they moved it first. Entries written by
        an older save name no plan entry (-1), so they are not listed here and
        the square check in _structure_is_spent answers for them.
        """
        entries = set()
        for entry in getattr(self, "spent_structures", ()):
            if len(entry) > 3 and entry[1] >= 0:
                entries.add(entry[1])
        return entries

    def _spent_structure_entry(self, structure, cell):
        """The record an opened structure leaves for the level visit.

        ``(value, plan entry, x, y)``: the value is what the collection learns
        was opened, the ENTRY is what the plan must not deal again, and the
        square is where it stood (the player can see that much). An item with no
        plan entry of its own (one that is not the level's, or a caller that
        built it by hand) records -1, and one with no board square records
        (-1, -1) — the entry still keeps it out of the plan, which is the whole
        point of the record.
        """
        index = getattr(structure, "plan_index", None)
        if not isinstance(index, int):
            index = -1
        x, y = cell if cell is not None else (-1, -1)
        return (structure.value, index, x, y)

    def _free_level_cell(self, level, taken, dx, dy):
        """The free square of a level closest to (dx, dy), or None if it has none.

        Used when a structure's own square is already spoken for, so the run
        still gets the four structures it is owed. An enemy's square is never
        used either: a structure standing where its level's cast has to spawn
        would push an enemy -- and its share of the level's health -- off the
        board.
        """
        reserved = {(ex, ey) for _, ex, ey in level.enemy_spawns}
        best = None
        for level_cell in sorted(level.cells, key=lambda cell: (cell[1], cell[0])):
            if level_cell in reserved:
                continue
            cell = self._level_cell(*level_cell)
            if cell not in self.unlocked_cells or cell in taken:
                continue
            distance = abs(level_cell[0] - dx) + abs(level_cell[1] - dy)
            if best is None or distance < best[0]:
                best = (distance, cell)
        return None if best is None else best[1]

    def _free_endless_cell(self, cell):
        """The free unlocked square closest to ``cell``, for an endless wave.

        An endless wave is random by definition, so a foe whose rolled square is
        taken by something the player built steps to the nearest free square
        instead of being dropped (see _place_level_enemies): the run owes a kill
        for every foe the wave rolled, and a dropped one would make the run
        unwinnable. A square counts as taken when a block stands on it — a foe
        this pass already placed included — or when one of the player's own items
        lies on it (see _player_cells).
        """
        busy = set(self.grid) | self._player_cells()
        nearest = sorted(self.unlocked_cells,
                         key=lambda other: (abs(other[0] - cell[0])
                                            + abs(other[1] - cell[1]),
                                            other[1], other[0]))
        for other in nearest:
            if other not in busy:
                return other
        return None

    def _enemy_plan(self, level):
        """Every cast entry that lands on the board: ``(index, type, cell)``.

        The index is the plan entry (which is what `Enemy.plan_index` carries and
        what `Game.spent_enemies` / `stripped_enemies` are keyed by); entries whose
        square falls outside the grid never reach the board and so are never owed.
        """
        planned = []
        for index, (enemy_type, dx, dy) in enumerate(level.enemy_spawns):
            cell = self._level_cell(dx, dy)
            if not (0 <= cell[0] < GRID_WIDTH and 0 <= cell[1] < GRID_HEIGHT):
                continue
            planned.append((index, enemy_type, cell))
        return planned

    def _place_level_enemies(self, level, keep=True):
        """Put the level's enemies on their own squares, at full health.

        Each enemy has its own square, so a level can put one at the top of the
        board and another at the bottom, and every level's cast sits somewhere
        different. An enemy whose square the level does not open is BURIED in the
        wall (see components.Level): it is drawn there, and the marble can only
        reach it once the player buys that square or phases into it.

        An enemy already standing is RESET rather than rebuilt (see Enemy.reset),
        so laying the level out again — the start of a run, an R, a load —
        puts the same enemy back on the same square with its whole share of health
        instead of re-deciding where the cast goes. (A LOAD immediately puts the
        damage the run had already done back on top: see
        _restore_level_enemy_hp.) Its ``plan_index`` is what
        identifies it: the player may have MOVED it (enemies are selectable and
        movable like any block), so a layout pass never looks for one on a square
        — it keeps the one that belongs to the plan entry, wherever it stands.

        An entry the player has already settled is NOT dealt again
        (``Game.spent_enemies``): a defeated enemy stays defeated, and one the
        player DISASSEMBLED stays in their hands — the parts are the only way it
        can come back (user request: "disassembled enemies can only be
        reassembled for the player to be able to win the level"). A block of the
        PLAYER's with an enemy scorer (a rebuilt one) has no plan index and is
        never touched here.

        The level's health is the SCORE its run used to require -- the target the
        game asked for before levels replaced it (user request: "make the sum of
        all enemies' health equal to the total required score that was originally
        there"). That total is split between the enemies that actually reach the
        board by SCORER, so a level's enemies always add up to exactly the run's
        target however many of them there are.
        """
        planned = self._enemy_plan(level)
        wanted = {index for index, _type, _cell in planned}
        # An enemy that belongs to a plan entry stays standing (the player may
        # have moved it); anything else the LEVEL placed belongs to a level that
        # is over, and the player's own enemy blocks are left alone.
        standing = {}
        for cell, block in list(self.grid.items()):
            if not getattr(block, "is_enemy", False):
                continue
            index = getattr(block, "plan_index", None)
            if index is None:
                continue
            if not keep or index not in wanted:
                del self.grid[cell]
                self._forget_item(block)
                continue
            standing[index] = block
        spent = self.spent_enemies
        enemies = []
        for index, enemy_type, cell in planned:
            enemy = standing.get(index)
            if enemy is None:
                if index in spent:
                    continue        # a killed or disassembled one is settled
                if cell in self.grid or cell in self._player_cells():
                    # An authored level leaves a buried foe where it is, but an
                    # ENDLESS wave must deal its whole cast: the run is owed a
                    # kill for every foe the wave rolled, and a dropped one
                    # would leave the run unwinnable. It takes the nearest free
                    # square instead (see _free_endless_cell).
                    if not getattr(level, "is_endless", False):
                        # An ITEM lying on the foe's square steps aside to another
                        # one (see _claim_level_square); a BLOCK of the player's
                        # is theirs to keep, so the foe is not dealt there at all.
                        if not self._claim_level_square(cell):
                            continue
                    else:
                        cell = self._free_endless_cell(cell)
                        if cell is None:
                            continue
                enemy = Enemy(cell[0], cell[1], enemy_type)
                enemy.plan_index = index
                self.grid[cell] = enemy
            enemies.append(enemy)
        # What the level OWES is fixed here, when it is laid out: every enemy the
        # player must DESTROY with a marble (see Game.enemies_owed). Settling one
        # afterwards — by killing it or taking it apart — never lowers the debt.
        if not keep:
            self.level_enemies_required = len(enemies)
        health = level.enemy_health(self._level_health_budget(),
                                    [enemy.scorer for enemy in enemies])
        for enemy, hp in zip(enemies, health):
            enemy.max_hp = hp
            enemy.reset()

    def _level_enemy_hp(self):
        """The health left on each of the LEVEL's standing foes, by plan index.

        The level lays its cast out again on a load — and that pass resets every
        enemy to its whole share of health (see _place_level_enemies) — so a save
        taken between a run's rolls records the damage separately, or loading it
        would heal the level the run is halfway through
        (user report: "when the game autosaves, it resets the run").
        """
        return {block.plan_index: block.hp
                for block in self.grid.values()
                if getattr(block, "is_enemy", False)
                and getattr(block, "plan_index", None) is not None
                and getattr(block, "hp", None) is not None}

    def _restore_level_enemy_hp(self, saved):
        """Put a loaded save's damage back on the level's cast.

        ``saved`` is ``_level_enemy_hp`` as a save holds it: plan index -> health.
        A foe the save never damaged, one the run has since settled (a load deals
        only the entries the run still owes), or a plan entry this level does not
        have all simply go unfound, so the pass above's full health stands.
        """
        if not saved:
            return
        for block in self.grid.values():
            if not getattr(block, "is_enemy", False):
                continue
            index = getattr(block, "plan_index", None)
            if index is None:
                continue
            hp = saved.get(str(index))
            if hp is None:
                continue
            block.hp = max(0.0, min(float(hp), float(block.max_hp)))

    def _restore_enemy_cast(self):
        """Put every foe back the way the level dealt it, for a new attempt.

        User request: "enemies should reappear when the run is reset (when the
        player presses r)." A reset is a do-over of the level, so:

        * a plan entry a marble settled with a killing blow stops being settled
          and the debt goes back to what the level laid out (see enemies_owed).
          This is BOOKKEEPING only: the `_begin_level` that follows in
          `reset_run` puts the cast back on its squares at full health;
        * a foe the player REBUILT is healed and put back on its own square here,
          because the layout pass only deals the level's PLAN — a block the
          player made is not in it, so it used to keep the damage it took in the
          attempt being reset (user report: "foes that are disassembled and then
          reassembled are not reset when the run is reset").

        One foe is deliberately left settled: one the player TOOK APART. Its parts
        are in their hands (see _disassemble_block), so dealing the enemy as well
        would hand out its scorer twice — the plan entry of a stripped enemy
        therefore stays settled for the whole level visit
        (``stripped_enemies``), and only a rebuilt one can pay its kill.

        A kill of a foe the player REBUILT is not undone either, because there is
        nothing to put back: the parts it was built from went with it when the
        marble destroyed it. Its debt stays paid, which is the only way an R
        cannot strand a level that has no parts left to rebuild from.
        """
        # The foes the PLAYER built (no plan entry) are reset first: they are not
        # the level's to deal, so nothing below would touch them.
        for block in list(self.grid.values()):
            if (getattr(block, "is_enemy", False)
                    and getattr(block, "plan_index", None) is None):
                block.reset()
        plan = {index: cell for index, _type, cell in
                self._enemy_plan(self.current_level())}
        undone = set()
        for index in self.spent_enemies - self.stripped_enemies:
            cell = plan.get(index)
            if cell is None or cell in self.grid or cell in self._player_cells():
                # The square the foe came back to is gone or taken (the player
                # built over it): nothing to deal, so its kill stands rather than
                # the level owing a foe that is not on the board.
                continue
            undone.add(index)
        if not undone:
            return
        self.spent_enemies -= undone
        self.enemies_defeated = max(0, int(self.enemies_defeated) - len(undone))

    def enemies_owed(self):
        """How many of this level's enemies the player still owes a KILL.

        A level is cleared by DESTROYING its enemies (user request: "you can only
        win if the enemy is destroyed, not if it is disassembled. this can only
        happen when a marble deals damage to it"), so the debt is the cast the
        level laid out minus the ones a marble has defeated — never "the heads
        left on the board", which a player could empty by disassembling them.

        A kill belongs to the ATTEMPT, not to the level visit: resetting the run
        deals the killed cast again and takes the kills back (see
        _restore_enemy_cast). A foe the player took apart stays apart, and its
        kill still has to be paid.
        """
        return max(0, int(self.level_enemies_required) - int(self.enemies_defeated))

    def _enemy_health_for(self, scorer):
        """The health an enemy of this scorer is worth on this level.

        A disassembled enemy comes back when the player puts its parts together
        again (user request: "disassembled enemies can only be reassembled for the
        player to be able to win the level"), so a rebuilt one has to be the fight
        the level dealt: the share its SCORER gets out of this run's health
        budget, computed exactly as the level's own cast is (see
        _place_level_enemies).
        """
        level = self.current_level()
        scorers = [enemy_scorer(enemy_type) for enemy_type in level.enemies]
        if scorer in scorers:
            index = scorers.index(scorer)
            return level.enemy_health(self._level_health_budget(), scorers)[index]
        return split_enemy_health([scorer], self._level_health_budget())[0]

    def _level_health_budget(self):
        """The damage a level asks for in total: the run's required score.

        The score target is still computed and kept for every run (see
        _refresh_run_target): it is what the run's trial scales (Sky High
        doubles it, Grace v2 drops it to 0) and what the cash award measures the
        run's score against, so reading the level's health off it keeps the two
        in step -- a doubled target is a level with twice the health.
        """
        return max(0, int(getattr(self, "required_score", 0) or 0))

    def _update_marble_structures(self, dt=0.0):
        """Let the marble work on the structures only IT can open (the bellows).

        User request (the structure design pass): doors the marble opens rather
        than a tool. A bellows takes its three strikes in ONE ROLL — a new roll
        starts the count over (see _refill_marble_strikes) — and a strike is
        EDGE-triggered: the marble has to come into the square, so one pass over a
        bellows is one blow and a marble resting against it is not a drill. The
        whole thing lives here
        rather than in the block contacts because a structure is furniture, not a
        block: it has no hitbox for the physics to bounce off.

        The marble is tested by the PATH it took this frame, not by the point it
        ended on (user report: "bellows can't collide with the marble"): a fast
        marble covers up to MAX_MARBLE_SPEED / 60 = 100 px between two frames —
        two and a half squares — so a door it flew straight through took no blow
        at all. See _marble_enters_structure.

        The square is the BOARD's, in world pixels (see _board_cell_rect), just
        like the marble's own position: the rect an item is DRAWN in has the
        camera taken off, so testing against that one slid the door's square
        sideways whenever the player panned the board — a marble could cross the
        bellows it could see and take no blow (user report: "it still works
        inconsistently, not recognizing collision with the bellows every time").
        """
        # Where each marble stood at the end of the last frame: the entry test
        # needs the start of this frame's move. Read once for the whole pass, so
        # every door is judged against the same path.
        paths = {}
        for marble in self.marbles:
            paths[marble] = getattr(marble, "_structure_path", None)
            marble._structure_path = (float(marble.position[0]),
                                      float(marble.position[1]))
        for item in list(self.shop.items):
            if getattr(item, "kind", None) != "structure":
                continue
            needed = Structure.marble_strikes(item.value)
            if not needed:
                continue
            cell = self.item_cell(item)
            if cell is None:
                continue
            rect = self._board_cell_rect(*cell)
            for marble in self.marbles:
                if not self._marble_enters_structure(marble, rect,
                                                     paths.get(marble)):
                    continue
                if self._strike_marble_structure(item, needed):
                    break

    @staticmethod
    def _marble_enters_structure(marble, rect, previous=None):
        """True when the marble has just COME INTO the door's square this frame.

        Two things this has to get right:

        * the move from ``previous`` (where the marble stood at the end of last
          frame) to where it stands now is SWEPT, so a door the marble flew
          straight through between two frames still counts as entered. Testing
          the position alone missed exactly that, which is how a fast marble
          could pass through a bellows without a blow (user report: "bellows
          can't collide with the marble");
        * it is an ENTRY, not a presence: a marble that was already in the square
          last frame has not entered again, so one pass is one blow and a marble
          resting against the door is not a drill.

        The square is grown by the marble's RADIUS, so a marble whose body
        reaches into the door counts as being in it. ``rect`` is the square's
        WORLD rect (see _board_cell_rect): the marble's position is in world
        pixels too, so a camera that has been panned over the board cannot move
        the door's square out from under it.
        """
        here = (float(marble.position[0]), float(marble.position[1]))
        if previous is None:
            return RunsMixin._marble_reaches_square(marble, rect, here)
        if RunsMixin._marble_reaches_square(marble, rect, previous):
            return False                      # it was already in the square
        if RunsMixin._marble_reaches_square(marble, rect, here):
            return True
        # It crossed the square between the two frames: sweep the path through
        # the square grown by the marble's body.
        radius = int(max(0.0, float(getattr(marble, "radius", 0.0))) * 2)
        return bool(rect.inflate(radius, radius).clipline(previous, here))

    @staticmethod
    def _marble_reaches_square(marble, rect, point):
        """True when the marble's BODY at ``point`` reaches into ``rect``.

        The game's one definition of a marble being "inside" a board unit, which
        is what _marble_overlaps_cell applies to the cell the marble stands on:
        the point of the square closest to the marble's centre is within its
        radius. A marble sitting exactly a radius away touches the square, it is
        not in it.
        """
        x, y = point
        dx = max(rect.left - x, 0.0, x - rect.right)
        dy = max(rect.top - y, 0.0, y - rect.bottom)
        radius = max(0.0, float(getattr(marble, "radius", 0.0)))
        return dx * dx + dy * dy < radius * radius

    def _strike_marble_structure(self, structure, needed):
        """One marble blow on a marble-opened door; opens it on the last one.

        Returns True when the door OPENED (so the caller stops looking at it —
        it is off the board now).
        """
        strikes = int(getattr(structure, "strikes", 0)) + 1
        was = self._item_name(structure).lower()
        sounds.play_mech()
        if strikes < needed:
            structure.strikes = strikes
            self._set_shop_message(
                f"The {was} takes the blow — {strikes}/{needed} this roll")
            return False
        origin = self.item_cell(structure)
        # A door the marble opens is the ROLL's doing, so what it costs the
        # player and what it hands over are both written down before either
        # happens: R puts the door back and takes its reward away (user request:
        # "the 'gallows' structure that was unlocked by the marble and turned
        # into a random pack should turn back into its structure"; see
        # _undo_roll_changes).
        self._note_roll_undone_structure(structure)
        self._consume_structure(structure)
        made = self._pay_structure_reward(structure, None, None, origin)
        self._set_shop_message(f"The {was} is opened — {made}")
        return True

    def _update_enemies(self, dt):
        """Let every enemy on the board move for a frame.

        Enemies are handed the unlocked squares, so a moving enemy keeps to the
        board the player can actually reach: it turns round at the edge of its
        room instead of sliding over locked squares. The ANCHOR card pins every
        foe where it stands (user request: "anchor: enemies cannot move"), so a
        coward cannot back away from the marble either.
        """
        if self._has_card(Card.ANCHOR):
            return
        for block in self.board_blocks():
            if getattr(block, "is_enemy", False):
                block.step(dt, self.marbles, self.unlocked_cells)

    def _particle_amount_text(self, amount):
        """Format a scored amount for a popup: whole numbers plain, floats trimmed."""
        if float(amount).is_integer():
            return str(int(amount))
        return f"{amount:.2f}".rstrip("0").rstrip(".")

    def _spawn_score_particle(self, x, y, text, color):
        """Spawn a floating score popup at a screen position.

        Every scoring event in the game comes through here, so this is also
        where its JUICE is thrown: the popup itself (ScoreParticle), then the
        burst that belongs to the kind of number it is (see _emit_fx).
        """
        self.score_particles.append(
            ScoreParticle(x, y, text, color, self.font))
        self._emit_fx(self._score_fx_kind(color), x, y, color)

    @staticmethod
    def _score_fx_kind(color):
        """Which burst a score's colour stands for (see juice.BURSTS).

        The floating numbers have been colour-coded since long before the juice:
        green is chips, blue mult, red xMult (or a factor), yellow cash and
        orange anything else a block hands over (a component, a reroll, a
        bomb's own note). Reading the kind off that colour means every one of
        the hundreds of places that spawn a score particle throws the right
        burst without any of them being touched.
        """
        if color == YELLOW:
            return "cash"
        if color == GREEN:
            return "chips"
        if color == BLUE:
            return "mult"
        if color == RED:
            return "xmult"
        if color == ORANGE:
            return "points"
        return "generic"

    def _emit_fx(self, kind, x, y, color=None):
        """Throw the juice one event is worth at a world point (see juice.py).

        The burst goes on the board UNDER the marble (see
        ui._draw_world_contents) and the screen kick is bounded (see
        juice.SHAKE_KICK_MAX_PIXELS), so this never gets between the player and
        where the marble is going. Past juice.MAX_PARTICLES the oldest bursts
        are dropped: a board that fires a dozen things at once must not bury
        the frame.
        """
        self.fx_particles.extend(juice.burst(kind, x, y, color))
        overflow = len(self.fx_particles) - juice.MAX_PARTICLES
        if overflow > 0:
            del self.fx_particles[:overflow]
        self._shake_kick(juice.SHAKE_KICKS.get(kind, 0.0))

    def _shake_kick(self, pixels):
        """Throw the screen a little for a scoring hit (see juice.SHAKE_KICKS).

        A fourth of the fire's own throw at its very hardest and a sixth of a
        bomb's bang: the kick is a nudge that says "that one landed", not a
        shake that moves the board about. The hardest kick wins rather than the
        last one, so a run of small hits cannot stack into a rumble.
        """
        pixels = min(float(pixels), juice.SHAKE_KICK_MAX_PIXELS)
        if pixels <= 0.0:
            return
        current = ui.kick_amount(self.shake_kick_timer, self.shake_kick_pixels)
        if pixels < current:
            return
        self.shake_kick_pixels = pixels
        self.shake_kick_timer = juice.SHAKE_KICK_SECONDS

    def _spawn_block_particle(self, block, text, color):
        """Spawn a score popup jumping out of the middle of a block.

        The block it jumped out of also FLASHES (see ui._draw_block_flash), so
        the player can see WHICH block just fired even with a dozen of them on
        the board: the flash is an outline that fades in a quarter of a second
        and never covers the block's face.
        """
        block.trigger_flash = juice.BLOCK_FLASH_SECONDS
        self._spawn_score_particle(block.rect.centerx, block.rect.centery, text, color)

    def _spawn_card_particle(self, card, text, color, block=None):
        """Spawn a card's single score popup for one score-affecting event.

        Each card emits exactly one particle per event. When a card's modifier
        is tied to a block (the marble touching or near it), the popup appears
        near that block; otherwise it appears on the owned card itself, which
        lies on a board square (see Game.ensure_board_cells).
        """
        if block is not None:
            self._spawn_block_particle(block, text, color)
            return
        self.ensure_board_cells()
        cell = self.item_cell(card)
        if cell is None:
            self._spawn_score_particle(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2,
                                       text, color)
            return
        rect = self._board_item_rect(*cell)
        self._spawn_score_particle(rect.centerx, rect.centery, text, color)

    def _choose_trial(self, next_run=None):
        """Set the trial the given run is played under, before the run starts.

        ``next_run`` is the run being set up (the one after the finished run by
        default). The difficulty decides how many of a round's runs play a
        trial, and they are the round's LAST runs (see
        Difficulty.TRIALS_PER_ROUND): difficulties 1-2 give only a round's
        final run a trial, difficulty 3 its last two runs, and difficulty 4
        every run of the round (the game's original balance). The trial itself
        is drawn fresh per run, exactly as it always was. A run with no trial
        is played clean — the display reads NO TRIAL — though the player can
        still buy one onto it (see _click_trial_display). The shapes a trial
        carries are applied to the board when the run begins (see _apply_trial).

        The run being set up also gets its own random seed here (``run_seed``),
        which every run-scoped decision derives from — the trial's own picks and
        the run's in-play dice — so a run replays identically instead of
        rerolling its luck (see _roll_trial_decision and Game.run_rng). The seed
        belongs to the RUN, so pressing R/T and editing the
        board all keep it; only setting a run up afresh (this method) or buying
        a different trial re-seeds it.
        """
        if next_run is None:
            next_run = self.run_number + 1
        if next_run % RUNS_PER_ROUND < self.trials_without_trial_runs:
            self.current_trial = None
            self.second_trial = None
        else:
            self.current_trial = self._roll_trial()
            # Difficulty 5 plays TWO trials at once in every level (user
            # request: "add a difficulty, difficulty 5, which has 2 trials per
            # level"): a second, different trial is drawn beside the first (see
            # trials_per_run / _roll_second_trial).
            self.second_trial = (self._roll_second_trial()
                                 if self.trials_per_run > 1 else None)
        if getattr(self, "seed", None) is not None:
            self.run_seed = random.Random(
                f"{self.seed}:run:{next_run}").randrange(1 << 31)
        else:
            self.run_seed = random.randrange(1 << 31)
        self.run_rng = random.Random(self.run_seed)
        # The trials' own random picks belong to the trials that were just
        # chosen.
        self.trial_decision = None

    @property
    def trials_without_trial_runs(self):
        """How many of a round's runs are played with no trial (Difficulty).

        The trials land on the round's LAST runs, so a round with fewer trials
        than runs opens with this many clean (trial-free) runs.
        """
        return max(0, RUNS_PER_ROUND - self.trials_per_round)

    @property
    def trials_per_round(self):
        """How many of a round's last runs play a trial (Difficulty)."""
        return Difficulty.trials_per_round(self.difficulty)

    @property
    def trials_per_run(self):
        """How many trials a run plays AT ONCE (Difficulty; 2 at difficulty 5).

        User request: "add a difficulty, difficulty 5, which has 2 trials per
        level." Every other difficulty plays one trial a run (or none, on a
        clean run); difficulty 5 plays two different ones together — see
        Game.active_trials and _apply_trial.
        """
        return Difficulty.trials_per_run(self.difficulty)

    @property
    def score_growth(self):
        """The factor this save's required score grows by each run (Difficulty)."""
        return Difficulty.score_growth(self.difficulty)

    def trial_options_available(self):
        """True while the trial display's two purchase options can be used.

        A run's trial is fixed once its marbles are rolling, so the display can
        only be bought from while BUILDING the run. It is also unavailable
        during the post-run CONTINUE state, and when trials are switched
        off for the save entirely. (The 24th run used to show a final boss
        instead of a trial and lock this; it plays a normal trial now.)
        """
        return (self.trials_enabled
                and not self.game_over and not self.run_active
                and not self.run_complete and not self.awaiting_after_run)

    def _trial_half_at(self, pos):
        """Which half of the trial display a screen position is in.

        Returns "left" (buy a different random trial), "right" (buy no trial
        for this run), or None when the position is off the display.
        """
        if not TRIAL_BOX_RECT.collidepoint(pos):
            return None
        return "left" if pos[0] < TRIAL_BOX_RECT.centerx else "right"

    def _roll_trial(self):
        """Draw a run's trial, weighted by its RARITY (see Trial.RARITIES).

        User request: "give each trial a rarity. make the frequency of everything
        in the collection change based on its rarity ... in the same way that
        rarity affects frequency in packs today." So a mild trial (a longer run, a
        smaller shelf) comes up five times as often as the two that double the
        target or set the marble growing, item for item (see
        rolling.rarity_weighted_choice).
        """
        return rarity_weighted_choice(Trial.ORDER, Trial.rarity)

    def _roll_second_trial(self):
        """The run's SECOND trial: what a difficulty-5 run plays beside its first.

        User request: "add a difficulty, difficulty 5, which has 2 trials per
        level." Drawn by rarity exactly as the first one is (see _roll_trial),
        and never the same trial twice — a run cannot be dealt one rule twice.
        """
        choices = [t for t in Trial.ORDER if t != self.current_trial]
        return rarity_weighted_choice(choices or list(Trial.ORDER), Trial.rarity)

    def _random_other_trial(self):
        """A random trial that is different from the one running now, by rarity.

        With no trial running (the player bought it away) every trial is a
        candidate, so the left half also brings a trial back. The tier decides how
        often each comes up (see _roll_trial), so buying a different trial is
        still most likely to hand over a mild one.
        """
        choices = [t for t in Trial.ORDER if t != self.current_trial]
        return rarity_weighted_choice(choices or list(Trial.ORDER), Trial.rarity)

    def trial_change_cost(self):
        """Cash the trial display's CHANGE half charges (Challenger halves it).

        The Challenger whole card halves both fees (see _trial_cost_factor), and
        the display reads these rather than the constants so the price it shows
        is the price it charges.
        """
        return int(TRIAL_CHANGE_COST * self._trial_cost_factor())

    def trial_disable_cost(self):
        """Cash the trial display's DISABLE half charges (Challenger halves it)."""
        return int(TRIAL_DISABLE_COST * self._trial_cost_factor())

    def _trial_cost_factor(self):
        """The factor the two trial fees are charged at (see Card.CHALLENGER).

        Read through _has_card, so the Card cutter restores the full price like
        it restores every other card effect.
        """
        return self.card_magnitude(Card.CHALLENGER, "factor") or 1.0

    def _click_trial_display(self, pos):
        """Buy a new trial (left half) or no trial (right half) for cash.

        The left half pays trial_change_cost() for a DIFFERENT random trial;
        the right half pays trial_disable_cost() to run with no trial at all.
        Either way the trial's effects are rolled onto the current board
        immediately, so what the player sees while building is what the run will
        play. Returns True when a purchase went through.
        """
        half = self._trial_half_at(pos)
        if half is None:
            return False
        if not self.trial_options_available():
            self._set_shop_message("The trial can only be changed while building")
            return False
        change_cost = self.trial_change_cost()
        disable_cost = self.trial_disable_cost()
        if half == "left":
            if self.cash < change_cost:
                self._set_shop_message(
                    f"Need ${change_cost} to change the trial")
                return False
            self.cash -= change_cost
            self.current_trial = self._random_other_trial()
            if self.trials_per_run > 1:
                # Difficulty 5 buys a whole new PAIR of trials (see
                # active_trials): the second is drawn beside the new first.
                self.second_trial = self._roll_second_trial()
            self._apply_trial()
            # A bought Slim pickings bites the shop and the board already on
            # screen, exactly as a rerolled one would (see _trim_shop_for_trial
            # and _trim_structures_for_trial).
            self._trim_shop_for_trial()
            self._trim_structures_for_trial()
            self._set_shop_message(
                f"Trial changed: {self._trial_names()} (${change_cost})")
            sounds.play_coin()
            return True
        if not self.active_trials:
            self._set_shop_message("This run already has no trial")
            return False
        if self.cash < disable_cost:
            self._set_shop_message(
                f"Need ${disable_cost} to disable the trial")
            return False
        self.cash -= disable_cost
        self.current_trial = None
        self.second_trial = None
        self._apply_trial()
        self._set_shop_message(f"Trial disabled (${disable_cost})")
        sounds.play_coin()
        return True

    def _roll_trial_decision(self):
        """Decide every random pick this run's trials make, ONCE for the run.

        One decision per trial the run plays — the trial's own row in
        ``trial_decision``, which _apply_trial re-applies, and for a run
        playing TWO trials (difficulty 5 — see active_trials) the second one
        under the decision's ``second`` key. Each trial is decided by
        _roll_one_trial_decision: its picks are recorded as POSITIONS (board
        cells, card slots) so a replay, a restart or a load re-applies the
        same choices, and only a new run (or a bought trial) re-rolls them.
        """
        decision = self._roll_one_trial_decision(self.current_trial)
        if self.second_trial is not None:
            decision["second"] = self._roll_one_trial_decision(
                self.second_trial)
        return decision

    def _trial_picks(self, trial):
        """The decided picks for ``trial`` in this run, or None.

        The decision holds the run's FIRST trial at the top and — on a
        difficulty-5 run — the second under ``second`` (see
        _roll_trial_decision), so every reader asks for the trial it cares
        about through here.
        """
        decision = self.trial_decision
        if not isinstance(decision, dict):
            return None
        if decision.get("trial") == trial:
            return decision
        second = decision.get("second")
        if isinstance(second, dict) and second.get("trial") == trial:
            return second
        return None

    def _roll_one_trial_decision(self, trial):
        """Decide every random pick ONE trial makes, ONCE for the run.

        One dict per trial, stored in ``trial_decision`` and re-applied by
        _apply_trial (a run playing two trials keeps the second one under the
        decision's ``second`` key — see _roll_trial_decision). The picks are
        recorded as POSITIONS rather than objects
        wherever the board or card area can change under them — the chosen
        blocks are board CELLS and the cut card is an index into the card area —
        so re-applying the decision to a board the player has edited since still
        means "the blocks in these cells", and the same trial keeps cutting the
        same slot. A block the player MOVES takes its decided cell with it (see
        _carry_trial_mark), so the pick stays on the block it chose. That is what
        makes the decision stable: replaying the run replays it, and only a
        new run (or a bought trial) re-rolls it.

        The picks are: which cells Hands tied debuffs, which card slot Card
        cutter disables, the order Shuffled leaves the cards in, which cells
        Crumbling makes fragile, whether Marble weight is heavy or light, which
        way Vertigo's gravity pulls, and which locked edge squares All finishes
        turns into finish blocks. A trial that makes no random pick (the rest of
        them) returns just its own id.
        """
        decision = {"trial": trial}
        if trial == Trial.HANDS_TIED:
            # Only BLOCK squares are picked: a component laid out on the board is
            # not physical, so debuffing it would mean nothing (see
            # Game.ensure_board_cells).
            block_cells = sorted((block.x, block.y) for block in self.board_blocks())
            if block_cells:
                count = max(1, len(block_cells) // 4)
                decision["cells"] = set(random.sample(block_cells, count))
        elif trial == Trial.CARD_CUTTER:
            if self.cards:
                decision["card_index"] = random.randrange(len(self.cards))
        elif trial == Trial.SHUFFLED:
            # Flips and shuffles the player's cards (order matters for
            # Blueprint), so the decided order is a shuffle of the reversed
            # card area.
            if self.cards:
                order = list(self.cards)
                order.reverse()
                random.shuffle(order)
                decision["order"] = order
        elif trial == Trial.CRUMBLING:
            # Only real solid blocks can be picked, and the Start/Finish roles
            # are spared so the run can still be completed.
            cells = sorted(
                (block.x, block.y) for block in self.board_blocks()
                if block.shape != Shape.NONE
                and block.scorer != Scorer.START and block.scorer != Scorer.FINISH)
            if cells:
                count = max(1, len(cells) // 4)
                decision["cells"] = set(random.sample(cells, count))
        elif trial == Trial.MARBLE_WEIGHT:
            # Heavier (2x effect mass -> weaker pushes) or lighter (0.9x ->
            # stronger pushes) for the whole run. Only effect pushes change;
            # fall speed is untouched.
            decision["weight"] = random.choice((2.0, 0.9))
        elif trial == Trial.VERTIGO:
            # Which way gravity pulls for the whole run: an INDEX into
            # VERTIGO_DIRECTIONS (every direction but straight down), so the
            # pick rides through a save as a plain number.
            decision["gravity"] = random.randrange(len(VERTIGO_DIRECTIONS))
        elif trial == Trial.ALL_FINISHES:
            # A QUARTER of the board's locked frontier becomes finish blocks
            # (user request: "convert a random 1/4 of locked board squares on the
            # frontier into finish blocks"). The frontier is where a marble can
            # reach a locked square at all (see _locked_adjacent_cells), and the
            # cells are decided once so a replay, a restart or a load puts the
            # same goals back (see _place_trial_finishes).
            frontier = sorted(self._locked_adjacent_cells())
            if frontier:
                count = max(1, len(frontier) // 4)
                decision["finish_cells"] = set(random.sample(frontier, count))
        return decision

    def _apply_shuffled_order(self, order):
        """Put the card area into the order the Shuffled trial settled on.

        The trial's order is decided once per run, so re-applying it (an R, a
        load) must not shuffle the cards again — and it must survive a
        card being sold or bought afterwards, which is what the merge at the
        end is for: the decided cards keep their decided order and anything
        that came later follows them.
        """
        if not order:
            return
        cards = list(self.cards)
        decided = [card for card in order if card in cards]
        self.cards[:] = decided + [c for c in cards if c not in decided]

    def _apply_trial(self):
        """Apply the current trial to this run's blocks and cards.

        Every random choice a trial makes is decided ONCE for the run (see
        _roll_trial_decision) and only APPLIED here, so applying the trial again
        — which is what resetting the roll (R), starting the run anew (T) or
        loading the save does — re-applies the same choices instead of
        rolling new ones. A run therefore cannot be rerolled by replaying it;
        only a new run, or buying a different trial (which decides afresh),
        changes these picks.

        Hands tied debuffs a random 1/4 of the blocks in the marble box: each
        of them scores TRIAL_TRIGGER_PENALTY fewer times this run. Card cutter
        disables a random owned card, whose score effect is skipped for the run.
        Shuffled shuffles the card area into one decided order AND turns every
        owned card face over (see CardItem.flipped). Crumbling marks a random
        1/4 of the placed blocks as fragile (they shatter like real fragile
        blocks once a marble touches and leaves, then rebuild next run). Marble
        weight uses a decided heavier-or-lighter drive-push factor (read when
        each marble is released). Vertigo sets the direction the run's gravity
        pulls in. Deal breaker gags the board — no block scores until a card
        is sold (see _deal_breaker_gags) — and because that sale is recorded
        on the game and saved with it, applying the trial cannot re-gag a
        board the player has already freed: a later Deal breaker run simply
        starts free.

        Three trials have nothing to apply here: Slim pickings takes a structure
        off the level rather than acting on the board or the card area (see
        _place_level_structures / _trim_structures_for_trial), and Phantom and
        Elephant are applied to each marble as it is released (see
        _release_start_marble).

        Sky High is not applied to the board either — it acts on the RUN's
        required score, which _refresh_run_target re-derives here so that buying
        a different trial (or none) restores the target the run would otherwise
        have had (see _trial_score_factor).

        The trial state is cleared again when the run advances (see
        _continue_run), so the NEXT run decides its own picks.
        """
        decision = self.trial_decision
        if (decision is None
                or decision.get("trial") != self.current_trial
                or (decision.get("second") or {}).get("trial")
                != self.second_trial):
            # First application of these trials to this run (or the player
            # bought a different trial): decide their picks now, once.
            decision = self.trial_decision = self._roll_trial_decision()
        self.trial_debuffed_blocks = set()
        self.disabled_card = None
        # A non-MARBLE_WEIGHT trial keeps the normal 1.0 factor.
        self.trial_marble_weight = 1.0
        # Nothing of the trial's deal-breaker gag is reset here: the freedom a
        # sale wins is the player's for the rest of the game (see card_sold).
        # Only a Vertigo run redraws gravity (see _release_start_marble).
        self.trial_gravity_dir = None
        # Shuffled turns the player's cards face over for the run; every other
        # trial (and none at all) leaves them the right way up.
        for card in self.cards:
            card.flipped = False
        # Blocks chosen by an earlier crumbling run are un-marked first so the
        # fragility never lingers into a trial that isn't crumbling.
        for block in self.board_blocks():
            block.trial_fragile = False
        self.trial_fragile_blocks = set()
        # A difficulty-5 run plays TWO trials at once (user request: "add a
        # difficulty, difficulty 5, which has 2 trials per level"), so each of
        # them applies its own decided picks here, one after the other.
        self._apply_one_trial(self.current_trial, decision)
        second = decision.get("second")
        if self.second_trial is not None and second is not None:
            self._apply_one_trial(self.second_trial, second)
        # Sky High (and the trial changing at all) decides the run's target: a
        # bought trial change lands here too (see _click_trial_display), so the
        # target follows whatever trial the run ends up playing.
        self._refresh_run_target()
        # All finishes stands its finish blocks on the locked frontier — and
        # takes them back off it when the trial is bought away or disabled — so
        # the board always shows the goals this run really plays (see
        # _place_trial_finishes).
        self._place_trial_finishes()

    def _apply_one_trial(self, trial, decision):
        """Apply ONE trial's decided picks to this run (see _apply_trial).

        Hands tied debuffs the decided cells' blocks, Card cutter disables the
        decided card, Shuffled puts the cards in the decided order and flips
        them, Crumbling marks the decided cells' blocks fragile, Marble weight
        reads the decided drive-push factor and Vertigo the decided gravity
        direction. Everything an earlier trial set is cleared by _apply_trial
        before any trial is applied, so two trials (difficulty 5) simply each
        write their own flags into the same run.
        """
        if trial == Trial.HANDS_TIED:
            # The decided CELLS, not the block objects: a block the player has
            # since put in one of them is debuffed too, and a cell left empty
            # simply has nothing to debuff. Moving a chosen block moves the cell
            # with it (see _carry_trial_mark), so the debuff stays on the block
            # the trial picked.
            self.trial_debuffed_blocks = {
                self.grid[cell] for cell in decision.get("cells", ())
                if isinstance(self.grid.get(cell), Block)}
        elif trial == Trial.CARD_CUTTER:
            # The decided card SLOT (clamped, so the trial keeps cutting one
            # card even if the area has shrunk since).
            if self.cards:
                index = min(decision.get("card_index", 0), len(self.cards) - 1)
                self.disabled_card = self.cards[index]
        elif trial == Trial.SHUFFLED:
            self._apply_shuffled_order(decision.get("order"))
            # "Flips and shuffles your cards": the shuffle is the decided order
            # above, and the FLIP is a real one — every owned card is drawn face
            # over (upside down) for the run. It is a handicap, not a change to
            # what a card does: a flipped card still pays exactly what it paid.
            for card in self.cards:
                card.flipped = True
        elif trial == Trial.CRUMBLING:
            for cell in decision.get("cells", ()):
                block = self.grid.get(cell)
                if isinstance(block, Block):
                    block.trial_fragile = True
                    self.trial_fragile_blocks.add(block)
        elif trial == Trial.MARBLE_WEIGHT:
            self.trial_marble_weight = decision.get("weight", 1.0)
        elif trial == Trial.VERTIGO:
            index = min(int(decision.get("gravity", 0)),
                        len(VERTIGO_DIRECTIONS) - 1)
            self.trial_gravity_dir = VERTIGO_DIRECTIONS[index]

    def _apply_cards(self):
        """Apply the start-of-run card effects.

        The named cards that fire at the start of a run (Joker's +4 mult, the
        Pillar, the Banker, Glitch, Ripped Card, Cozy, Painting, Synthesizer,
        Island), plus Tesseract's saved reroll bonus and the Wrecking Ball's
        banked mult — see cards.apply_cards.
        """
        cards.apply_cards(self)

    def _apply_cards_on_finish(self):
        """Apply the cards that fire when the run ends (Plane's air-time chips,
        Skater's slippery xMult) — see cards.apply_cards_on_finish. Explorer is
        not here: it pays mid-roll, the moment a marble enters a unit the roll
        has not seen yet (see _note_visited_cell). Astronaut is not here either:
        it checks every 0.1s while a marble is pulled by a black hole (see
        _check_astronaut)."""
        cards.apply_cards_on_finish(self)

    def _apply_cards_on_collision(self, block, marble=None):
        """Apply owned cards whose match group covers the collided block.

        A card fires once per fresh collision: a unit scorer pays one standard
        unit and every other scorer fires its block-style payoff (see
        cards.apply_card_on_collision). ``marble`` is the touching marble (an
        Airball card rewards its airborne streak before the hit).
        """
        cards.apply_card_on_collision(self, block, marble)

    def _on_fragile_broken(self, block):
        """A fragile block broke.

        The shattering counts as a block destroyed this run (the Undertaker
        scorer pays for each of them) and fires the Wrecking Ball card, which
        banks +3 mult a break (see cards.on_fragile_broken). Both are the RUN's
        until it settles, so R un-counts the break it rebuilds (see
        _note_roll_undone_count / _undo_roll_changes).
        """
        self.run_blocks_destroyed += 1
        self._note_roll_undone_count()
        self._emit_fx("destroy", block.rect.centerx, block.rect.centery)
        cards.on_fragile_broken(self, block)

    def _unlock_matching_locks(self, key_block):
        """Open every Lock block paired with the given Key block.

        The two halves of a key/lock pair share a key number; passing through
        the Key opens the Lock — its solid door becomes a pass-through doorway
        for the rest of the run (it closes again at the start of the next one,
        see reset_run). A Key with no matching Lock on the board (a lone half,
        e.g. one granted at random) opens nothing.
        """
        number = getattr(key_block, "key_number", 0)
        if not number:
            return
        for block in self.board_blocks():
            if (block.shape == Shape.LOCK and getattr(block, "locked", True)
                    and getattr(block, "key_number", 0) == number):
                block.locked = False

    def _adopt_pairing_numbers(self):
        """Claim the pairing numbers the loaded state already uses.

        Called once a save has been loaded (see save_system._load_save_data):
        the pairing numbers are handed out by a counter that lives in this
        process while the numbers themselves come from the save, so the loaded
        board's numbers are claimed here before any new pair is built — and a
        board saved with two pairs sharing a number is re-paired on the way in
        (see adopt_pairing_numbers). A portal saved with NO number at all is
        given one back here too (see _pair_unnumbered_portals).
        """
        adopt_pairing_numbers(self.board_blocks()
                              + list(self.toolbox.items)
                              + list(self.shop.items))
        self._pair_unnumbered_portals()

    def _pair_unnumbered_portals(self):
        """Give portals that were saved without a pairing number one back.

        A portal's number is what links it to its partner: one whose number is 0
        can never teleport, so a marble falls straight through its cell — and
        through every other copy in the group, scoring each one on the way (user
        report: "I duplicated a portal twice. When the marble passes through one
        of them, the marble is not teleported, and the other two duplicates are
        triggered even though the marble didn't touch them"). A save written
        before the number was kept reads every portal back as 0, so the whole set
        is given ONE fresh number on the way in: they were copies of one another
        when they were made, and one number is what makes them doorways again
        (each teleports to the nearest of the others — see
        PhysicsEngine._paired_portal).

        Returns the number the loose portals were given, or None when every
        portal already had one.
        """
        loose = [block for block in self.board_blocks()
                 if block.has_effect(Effect.PORTAL)
                 and not getattr(block, "portal_number", 0)]
        loose_items = [item for item in self.toolbox.every_item()
                       if getattr(item, "kind", None) == "block"
                       and item.has_effect(Effect.PORTAL)
                       and not getattr(item, "portal_number", 0)]
        if not loose and not loose_items:
            return None
        number = next_portal_number()
        for thing in loose + loose_items:
            thing.portal_number = number
        return number

    def _sync_portal_pair_triggers(self, block, blocks, marble=None):
        """Share a portal's trigger count with the ONE partner it just used.

        Each portal spends its OWN trigger when the marble passes through it, so
        a copy the marble never touched keeps its trigger (user report: "I
        duplicated a portal twice. When the marble passes through one of them,
        the marble is not teleported, and the other two duplicates are triggered
        even though the marble didn't touch them"). The two halves of a pair are
        still one doorway, though, so the count is shared with the partner the
        marble actually travelled to — the one the physics recorded on the
        marble (`marble.last_portal_partner`, see PhysicsEngine._portal_teleport)
        — and with nobody else: a third copy of the same number is not dragged
        down by a travel it had nothing to do with.

        ``marble`` is None when a portal is being PUT DOWN (see _place_block_at):
        a new half then takes the count of the partner it will travel to, so a
        spent doorway hands its exhaustion on rather than opening again.
        """
        if not block.has_effect(Effect.PORTAL):
            return
        number = getattr(block, "portal_number", 0)
        if not number:
            return
        partners = [other for other in blocks
                    if other is not block and other.has_effect(Effect.PORTAL)
                    and getattr(other, "portal_number", 0) == number]
        if not partners:
            return
        if marble is not None:
            partner = getattr(marble, "last_portal_partner", None)
            if partner is None or partner is block or partner not in partners:
                return
        else:
            # The partner the teleport would pick: the nearest one, board order
            # breaking a tie.
            def distance(other):
                return (abs(int(getattr(block, "x", 0)) - int(getattr(other, "x", 0)))
                        + abs(int(getattr(block, "y", 0)) - int(getattr(other, "y", 0))),
                        int(getattr(other, "y", 0)), int(getattr(other, "x", 0)))

            partner = min(partners, key=distance)
        shared = min(block.triggers_left, partner.triggers_left)
        block.triggers_left = shared
        partner.triggers_left = shared

    def _score_factors(self):
        """The run's normalized score factors, each in 0..1 (1 = best).

        Returns (time_good, dist_good, uniq_good, unique_types). Time is full
        credit for anything at or under the ideal time (so a fast run, and a
        zero-length one, is best) and a quadratic penalty past it; distance and
        uniqueness grow with their value. The three are the whole of the total
        score's exponent (see _compute_total_score), so the cards that rewrite
        them are rewriting the run's final payoff: Watch multiplies time's
        penalty by its magnitude (MAGNITUDES.WATCH_TIME_PENALTY), Infinity
        un-caps distance and uniqueness at its anchor magnitude.
        """
        total_distance = sum(getattr(m, "distance", 0.0) for m in self.marbles)
        # The uniqueness score counts every distinct type touched — EXCEPT under
        # the repeats-only trial, where a shape/effect/scorer type only counts
        # once it has been freshly touched at least twice this run (each
        # qualifying type counts once toward UNIQUE_SCALE).
        if self._has_trial(Trial.REPEATS_ONLY):
            unique_types = (sum(1 for c in self.touch_shape_counts.values() if c >= 2)
                            + sum(1 for c in self.touch_effect_counts.values() if c >= 2)
                            + sum(1 for c in self.touch_scorer_counts.values() if c >= 2))
        else:
            unique_types = (len(self.touched_shapes) + len(self.touched_effects)
                            + len(self.touched_scorers))
        # The Long run trial doubles the ideal time, so longer runs still earn
        # the full time contribution; the Speedrun trial halves it, so only a
        # very fast run keeps full time contribution. A run playing BOTH (see
        # active_trials) gets both edits — they cancel out.
        ideal_time = TIME_IDEAL
        if self._has_trial(Trial.LONG_RUN):
            ideal_time *= 2
        if self._has_trial(Trial.SPEEDRUN):
            ideal_time /= 2
        # Time is the only factor the run itself can push NEGATIVE: anything at
        # or under the ideal time earns the whole contribution, and past it the
        # run pays a quadratic penalty (which a hopelessly slow run drives under
        # zero, taking the total score's exponent with it). TIME_PENALTY_SHARE is
        # the dial on that penalty: it pays half the curve's own overshoot (user
        # request: "halve the penalty for having time longer than the threshold").
        if 0 <= self.run_time <= ideal_time:
            time_good = TIME_GOOD_MAX
        else:
            penalty = (TIME_PENALTY_SHARE
                       * (self.run_time - ideal_time) ** 2 / TIME_SCALE)
            # The Watch whole card multiplies the time penalty by its own
            # magnitude (MAGNITUDES.WATCH_TIME_PENALTY, 0.2 by default — user
            # request: "make watch's magnitude 0.2 (that is, time penalties are
            # multiplied by 0.2)"), so a slow run still loses some score, just a
            # fifth as fast.
            if self._has_card(Card.WATCH):
                penalty *= self.card_magnitude(Card.WATCH, "penalty")
            time_good = TIME_GOOD_MAX - penalty
        # The Infinity whole card swaps the two saturating curves for straight
        # lines pinned to them at its own anchor magnitude (0.75 by default) —
        # traded for a slower start in exchange for never levelling off (see
        # infinity_factor).
        if self._has_card(Card.INFINITY):
            anchor = self.card_magnitude(Card.INFINITY, "anchor")
            dist_good = infinity_factor(total_distance, DISTANCE_SCALE, anchor)
            uniq_good = infinity_factor(unique_types, UNIQUE_SCALE, anchor)
        else:
            dist_good = np.atan(total_distance / DISTANCE_SCALE) * 2 / np.pi
            uniq_good = np.atan(unique_types / UNIQUE_SCALE) * 2 / np.pi
        return time_good, dist_good, uniq_good, unique_types

    def _compute_total_score(self):
        """Total score: (chips * mult) raised to a linear function of time,
        distance, and uniqueness.

        Each factor is 0..1 and the exponent is a flat 0.5 plus half their sum,
        so it runs from 0.5 (a slow, short, samey run) to 2 (a fast, long, varied
        one) — lower still if the time penalty has gone negative. Two cards
        rewrite it: the Inferno card raises it (see INFERNO_EXPONENT_BONUS) and
        Infinity lifts the 1-point ceiling off distance and uniqueness entirely.

        A negative chips x mult product cannot be raised to a fractional
        exponent directly; it keeps its sign and raises its magnitude instead:
        ``-|chips * mult| ** exponent`` (user request: "when chips * mult is
        negative ... the total score should be -|chips * mult|^(exponent)
        because you can't raise a negative number to a fractional power").
        """
        # The score is per MARBLE, so the run's payoff is what every marble on
        # the board is worth added up (a split therefore pays for both halves);
        # with no marble at all it is the run's base pair. The sum keeps each
        # marble's sign so a negative product is not flattened to nothing. Keep each marble's
        # sign: a negative product must stay negative instead of being floored.
        if self.marbles:
            worth = sum(marble.chips * marble.mult for marble in self.marbles)
        else:
            worth = self._base_chips * self._base_mult
        time_good, dist_good, uniq_good, _ = self._score_factors()
        exponent = 0.5 + (time_good + dist_good + uniq_good) * (1/2)
        # The Inferno whole card raises the exponent itself, so it multiplies
        # the whole run's score by the chips x mult base raised to 0.07.
        if self._has_card(Card.INFERNO):
            exponent += self.card_magnitude(Card.INFERNO, "exponent")
        if worth < 0:
            raised = -(abs(worth) ** exponent)
        else:
            raised = max(worth, 1) ** exponent
        # The total stays a float internally (chips and mult can be
        # fractional); the UI rounds it to a tenth for display. Coerce to a
        # PLAIN Python float: _score_factors() returns numpy scalars, and a
        # numpy ``worth ** exponent`` would leak a numpy float64 into
        # score_total, whose comparisons return numpy bools that later break
        # JSON saves (``run_results`` is persisted).
        total = float(raised) + float(getattr(self, "score_banked", 0.0) or 0.0)
        # The "|" whole card rewrites the finished total as |x| ^ 1.11. The
        # exponent is a rule constant, NOT a magnitude (see ABS_CARD_EXPONENT).
        if self._has_card(Card.ABS_CARD):
            total = float(abs(total) ** ABS_CARD_EXPONENT)
        return float(total)

    def score_beats_target(self):
        """True when the run's score has REACHED the level's required score.

        User request: "when the big number that shows the score the player has
        achieved on a level is greater than the required score, the level should
        be treated as cleared, and the run dot ui should show a green dot." So
        the big number is a second way to clear a level, beside clearing its
        enemies (see _handle_block_contacts): a score that passes the target
        stops the level there and counts the run as won.

        The comparison is the one the rest of the game already uses for the same
        number — an ENDLESS wave passes on ``score_total >= required_score`` (see
        components.Mode) and the marble-box fire lights on it (see _fire_target)
        — so a score that lights the fire is a score that clears the level.
        Returns a native bool (score_total is a float, and a numpy comparison
        would leak a numpy bool into the saved run_results).
        """
        target = float(getattr(self, "required_score", 0) or 0)
        return bool(float(self.score_total) >= target)

    def _fire_target(self):
        """How strong the marble-box fire should be right now (0..FIRE_MAX).

        The fire appears while a run is active and the score has passed the
        required score; it is larger the more the score beats the target (the
        excess as a fraction of the target, capped at FIRE_MAX_INTENSITY). It
        is zero once the run is over, so the fire dies down.

        A run whose required score is only beaten by a payoff that fires as the
        run SETTLES (the banked xMult, an end-of-run card's factor) never gets
        such a frame, so the finish path seeds the fire with this target while
        the run is still active (see _handle_block_contacts).
        """
        if not self.run_active or self.score_total < self.required_score:
            return 0.0
        excess = (self.score_total - self.required_score) / max(self.required_score, 1)
        return min(FIRE_MAX_INTENSITY, max(0.0, excess))

    def _shake_burst(self):
        """Throw the screen: a HIT's own shake, over and above the fire's.

        User request: "add screen shake when a bomb goes off." The fire's shake
        follows the SCORE (see _update_fire / ui.shake_amount), so it says
        nothing about a bomb going off mid-roll on a board that is not burning:
        this is the second source, a fixed burst that starts at
        SHAKE_BURST_PIXELS and dies away in SHAKE_BURST_SECONDS (see
        ui.shake_offset). Called by a bomb's blast (Game._blast_bomb); a second
        bang while one is still ringing simply restarts the burst.
        """
        self.shake_burst_timer = SHAKE_BURST_SECONDS

    def _update_shake(self, dt):
        """Let the screen's shakes die away (see _shake_burst, _shake_kick)."""
        self.shake_burst_timer = max(0.0, self.shake_burst_timer - dt)
        self.shake_kick_timer = max(0.0, self.shake_kick_timer - dt)

    def _update_fire(self, dt):
        """Move the marble-box fire toward its target, then let it die down.

        While a run is active and passed, the fire grows (larger the more the
        score beats the target). Once the run is over (or the score drops back
        below the requirement) it gradually decays to nothing — a run cleared
        only by an end-of-run payoff is seeded as it settles, so it burns from
        the finish onwards instead of never lighting (see _fire_target).
        """
        target = self._fire_target()
        if self.fire_intensity < target:
            self.fire_intensity = min(target, self.fire_intensity + FIRE_RISE_SPEED * dt)
        else:
            self.fire_intensity = max(0.0, self.fire_intensity - FIRE_DECAY_SPEED * dt)
        if self.fire_intensity < 0.01:
            self.fire_intensity = 0.0
        fire.update(self, dt)

    def _brain_loop_roll(self, block):
        """Brain Loop: a fresh touch of a Sticky block may hand over a tool.

        A BRAIN_LOOP_ACTION_CHANCE roll per fresh contact with a block carrying
        the Sticky effect, taken from the RUN's own RNG (Game.run_rng) so a
        replayed run makes the same rolls it made before — the rule every other
        random output follows (see Glitch, the 8 ball's retrigger). What it
        hands over is a TOOL from the combined family (see _grant_random_tool:
        the old actions and the old tools together, per the user request "make
        sure all items that give "actions" instead give tools"), drawn like any
        other grant, which also refuses it, with a message, when the action
        area is full — so a full area never silently swallows the roll. Read
        through _has_card, so the Card cutter silences the card like any other
        passive.
        """
        if not self._has_card(Card.BRAIN_LOOP):
            return
        if not block.has_effect(Effect.STICKY):
            return
        if self.run_rng.random() < self.card_magnitude(Card.BRAIN_LOOP,
                                                       "chance"):
            self._grant_random_tool()

    def _gondola_axis(self, block):
        """The (axis, sign) a cable car slides on, read from its arrow.

        The effect's whole rule is "up and down, or left to right, depending on
        the block's angle": the block's own arrow (the vector the Accelerator
        pushes along and the Gravity block pulls along, see
        Block._get_angle_vector, which includes a Rotate block's spin) decides
        which axis the car travels on — the longer of its two components — and
        which way it sets off first. "x" means left/right and "y" up/down.
        """
        vector = block._get_angle_vector()
        dx, dy = float(vector[0]), float(vector[1])
        if abs(dx) >= abs(dy):
            return "x", 1 if dx >= 0 else -1
        return "y", 1 if dy >= 0 else -1

    def _gondola_solids(self, block):
        """The blocks a cable car — or a chaser — must not slide into.

        Every placed block plus, while the board is locked, the solid walls
        covering the locked squares (see _simulation_blocks) — which is what
        makes a locked square turn a gondola around without any extra rule.
        Only the blocks that are physically THERE stop it: a Shape.NONE field
        and an opened Lock are pass-through for the marble, so the car sails
        through them too. OTHER MOVING BLOCKS ARE NOT SOLIDS: a car's lane, its
        turning points and its cables are about the board it was built on, so
        two cars sharing a lane cross straight through each other rather than
        turning around at one another — and a Yeetus block is a chaser, not a
        wall, so neither a car nor another chaser is stopped by it. The marbles
        still collide with all of them, since this list is only a moving
        effect's own geography.
        """
        solids = []
        for other in self._simulation_blocks():
            if other is block or other.shape == Shape.NONE:
                continue
            if other.shape == Shape.LOCK and not other.locked:
                continue
            if other.has_effect(Effect.GONDOLA) or other.has_effect(Effect.YEETUS):
                continue
            solids.append(other)
        return solids

    def _update_gondolas(self, dt):
        """Slide every cable car one frame along its lane (see Effect.GONDOLA).

        Called once a frame while a run is in play — not once per marble, which
        would make the cars faster the more marbles a run has — and before the
        frame's block list is built, so the marbles meet each car where it has
        just moved to. Their travel is per-run state, undone by _reset_gondola.
        The ANCHOR card stops the cars where they are (user request: "anchor:
        enemies cannot move at all").
        """
        if self._has_card(Card.ANCHOR):
            return
        gondolas = [block for block in self.board_blocks()
                    if block.has_effect(Effect.GONDOLA)]
        if not gondolas:
            return
        for block in gondolas:
            self._slide_gondola(block, dt)

    @staticmethod
    def _gondola_home_rect(block):
        """The rect a cable car sits on in its own cell, before it has moved.

        A car only ever leaves its cell for the length of a run: the cell — the
        key it is stored under, and where it is rebuilt from — is what its lane
        is measured from, exactly as _reset_gondola puts it back there.
        """
        return pygame.Rect(block.x * GRID_SIZE + MARBLE_BOX_COORDS[0],
                           block.y * GRID_SIZE + MARBLE_BOX_COORDS[1],
                           GRID_SIZE, GRID_SIZE)

    def _gondola_rect(self, block, travel):
        """The rect a cable car occupies after sliding ``travel`` px from its cell.

        The travel is measured along the car's own axis and is floored here into
        the whole pixels a rect holds. A SLOW car — the roll can land as low as a
        tenth of the average speed, a tenth of a pixel a frame — is why the
        travel is a float at all: flooring it once, on the way into the rect,
        keeps a tenth of a pixel from being thrown away on EVERY frame.
        """
        rect = self._gondola_home_rect(block)
        offset = math.floor(travel)
        axis, _sign = self._gondola_axis(block)
        if axis == "x":
            rect.x += offset
        else:
            rect.y += offset
        return rect

    def _gondola_lane(self, block):
        """How far a cable car may slide each way, as pixel travel from its cell.

        Returns ``(low, high)``: the most the car can slide backwards (negative
        or zero) and forwards (positive or zero) before its next step would put
        it into something solid — a block, a locked square's wall or the board's
        border (see _gondola_solids). It is the whole of the effect's geography:
        the car turns around at these two ends, and they are where the cables
        stop, so the drawn track spans exactly the ground the car can cover.
        Another cable car is not one of these ends, so a lane is the same shape
        whether or not other cars are sharing it.
        """
        axis, _sign = self._gondola_axis(block)
        home = self._gondola_home_rect(block)
        # The board is infinite, so the outer ends of a lane are the edges of the
        # UNLOCKED region — the playfield the marble itself is walled into.
        bounds = self.board_pixel_bounds()
        if axis == "x":
            low = bounds[0] - home.left
            high = bounds[0] + bounds[2] - home.right
        else:
            low = bounds[1] - home.top
            high = bounds[1] + bounds[3] - home.bottom
        for other in self._gondola_solids(block):
            rect = other.rect
            if axis == "x":
                if rect.bottom <= home.top or rect.top >= home.bottom:
                    continue
                if rect.right <= home.left:
                    low = max(low, rect.right - home.left)
                elif rect.left >= home.right:
                    high = min(high, rect.left - home.right)
                else:
                    # It covers the car's own cell already (a shape that reaches
                    # outside it): there is nowhere to go.
                    low = high = 0
                    break
            else:
                if rect.right <= home.left or rect.left >= home.right:
                    continue
                if rect.bottom <= home.top:
                    low = max(low, rect.bottom - home.top)
                elif rect.top >= home.bottom:
                    high = min(high, rect.top - home.bottom)
                else:
                    low = high = 0
                    break
        # Both ends always include the car's own cell: a car wedged where it
        # stands (or one on a board so small it has no room) still has a lane,
        # it is just a lane of no length.
        return min(low, 0), max(high, 0)

    def _slide_gondola(self, block, dt):
        """Move one cable car, turning it around at the end of its lane.

        The car slides along its own axis at its rolled speed until the next
        frame of travel would take it past the end of its lane — a block, a
        locked square's wall or the board's border (see _gondola_lane; another
        cable car is not one of them, so cars sharing a lane cross) — where it
        reverses and uses the rest of the frame on the way back, so a car parked
        against a wall is never stuck. The travel itself is kept as a
        float and only floored into the rect (see _gondola_rect): quantizing it
        into the rect every frame, which is what Rect.move does, throws away the
        fraction and leaves a slow car standing still forever. Only the rect
        moves: its cell — the key it is stored under, and where it is rebuilt
        from — never changes, exactly like a rotating block keeps its cell.
        """
        _axis, sign = self._gondola_axis(block)
        if block.gondola_dir is None:
            block.gondola_dir = sign
        speed = block.effect_magnitude(Effect.GONDOLA)
        low, high = self._gondola_lane(block)
        travel = block.gondola_travel + speed * dt * block.gondola_dir
        span = high - low
        if span <= 0:
            block.gondola_travel = low
        else:
            # Blocked: turn around and use the rest of the frame going back.
            # A fast car can cross a short lane more than once in a frame, so
            # fold the travel back into the lane by its full round trips.
            _cycles, remainder = divmod(travel - low, 2 * span)
            if remainder > span:
                block.gondola_dir = -block.gondola_dir
                remainder = 2 * span - remainder
            block.gondola_travel = low + remainder
        moved = self._gondola_rect(block, block.gondola_travel)
        if moved != block.rect:
            block.rect = moved
            # The block's geometry (its shape's cached points, walls, arcs) is
            # built from the rect, so it has to be rebuilt to move.
            block._refresh_geometry()

    @staticmethod
    def _reset_gondola(block):
        """Put one cable car back on its own cell, facing its arrow again.

        The build phase shows the board the player built, so a run's travel is
        undone with the rest of the run's state (triggers, locked doors, spin)
        — and the direction is forgotten rather than stored, so rotating a
        block between runs sends the car off along the new arrow the first time
        it moves (see _gondola_axis).
        """
        block.rect = RunsMixin._gondola_home_rect(block)
        block.gondola_travel = 0.0
        block.gondola_dir = None
        block._refresh_geometry()

    def _update_yeetus(self, dt):
        """Walk every armed Yeetus block one frame after the marble it touched.

        User request: "add an effect, "yeetus": when touched, moves towards the
        marble that touched it at 200 px/s for 0.5 seconds, where 200 and 0.5
        are its magnitudes." A fresh touch arms the block (see
        PhysicsEngine.update, which stores WHICH marble touched it and the clock
        it has to catch it), and this runs once a frame — not once per marble,
        which would make the chase faster the more marbles a run has — before the
        frame's block list is built, so the marble meets the chaser where it has
        just got to (see Game.update).
        """
        for block in self.board_blocks():
            if not block.has_effect(Effect.YEETUS):
                continue
            if getattr(block, "yeetus_timer", 0.0) <= 0.0:
                continue
            self._chase_marble(block, dt)

    def _chase_marble(self, block, dt):
        """Move one Yeetus block toward the marble it is chasing this frame.

        The chase is a straight line at the effect's own speed (the height bonus
        included: see Block.effective_effect_magnitude) for as long as the
        block's own clock allows (see Block.effective_effect_time), and it never
        overshoots the marble it is heading for. It stops early when the way is
        shut (see _yeetus_blocked) and when the marble it was after is gone — it
        came home, was eaten, or is out in the void past the board: a rolling
        marble is the only thing a chaser follows.
        """
        target = getattr(block, "yeetus_target", None)
        step = min(dt, block.yeetus_timer)
        # The clock is snapped to zero when it runs out rather than left as the
        # float's dust: a chase that is over is over, not a hair's breadth long.
        left = block.yeetus_timer - step
        block.yeetus_timer = left if left > 1e-9 else 0.0
        if (target is None or target not in self.marbles
                or getattr(target, "finished", False)):
            block.yeetus_timer = 0.0
            block.yeetus_target = None
            return
        offset = (np.asarray(target.position, dtype=float)
                  - np.array(block.rect.center, dtype=float))
        distance = float(np.linalg.norm(offset))
        if distance <= 1e-6:
            return
        speed = block.effective_effect_magnitude(
            Effect.YEETUS, sign=getattr(block, "yeetus_sign", 1.0))
        # Never fly PAST the marble it is after: the chase ends on its doorstep.
        travel = min(speed * step, distance)
        dx = block.yeetus_dx + offset[0] / distance * travel
        dy = block.yeetus_dy + offset[1] / distance * travel
        moved = self._yeetus_rect(block, dx, dy)
        if self._yeetus_blocked(block, moved):
            block.yeetus_timer = 0.0
            return
        block.yeetus_dx, block.yeetus_dy = dx, dy
        if moved != block.rect:
            block.rect = moved
            # The block's geometry is built from its rect, so it is rebuilt to
            # move — exactly as a cable car's is (see _slide_gondola).
            block._refresh_geometry()

    def _yeetus_rect(self, block, dx, dy):
        """The rect a Yeetus block holds after travelling (dx, dy) from its cell.

        The travel is measured from the block's own cell — its home, the square
        it is stored under — and floored here into the whole pixels a rect
        holds, exactly as a cable car's is (see _gondola_rect): a slow chase
        (the roll can land at a tenth of the average speed) must not have its
        fraction thrown away every frame.
        """
        rect = self._gondola_home_rect(block)
        rect.x += math.floor(dx)
        rect.y += math.floor(dy)
        return rect

    def _yeetus_blocked(self, block, rect):
        """True when a chaser's next step would shut it in.

        A chase stops at the geography a cable car's lane stops at (see
        _gondola_solids): a solid block, a locked square's wall, the edge of the
        unlocked board. It is the board it reads and never the MARBLE — the
        marble it is after is the one thing it is allowed to reach.
        """
        x, y, w, h = self.board_pixel_bounds()
        if not pygame.Rect(x, y, w, h).contains(rect):
            return True
        for other in self._gondola_solids(block):
            if rect.colliderect(other.rect):
                return True
        return False

    @staticmethod
    def _reset_yeetus(block):
        """Put a Yeetus block back on its own cell, at rest.

        A run's travel is undone with the rest of the run's state (triggers,
        locked doors, spin, a cable car's lane), so the build phase shows the
        board the player built and a block that dashed mid-run is home again for
        the next one.
        """
        block.rect = RunsMixin._gondola_home_rect(block)
        block.yeetus_timer = 0.0
        block.yeetus_target = None
        block.yeetus_dx = 0.0
        block.yeetus_dy = 0.0
        block._refresh_geometry()
