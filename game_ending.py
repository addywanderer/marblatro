"""Finishing a run: the cash award, continuing to the next run, the end of the
profile, and the main loop."""

import random

import numpy as np
import pygame

import collection
import components
import crt
import metagame
import save_system
import ui
from components import (
    CARD_SCORERS,
    COMPONENT_PRICES,
    MAGNITUDES,
    MATCH_GROUPS,
    Action,
    Card,
    Component,
    Difficulty,
    Effect,
    MarbleType,
    Modifier,
    Pack,
    Passive,
    Scorer,
    Shape,
    Structure,
    Tool,
    Trial,
    card_description,
    card_scorer,
    effect_description,
    item_magnitude_values,
    marble_pack_copies,
    marble_rarity,
    match_group_card,
    match_group_label,
    match_group_trigger,
    negate_item_magnitudes,
    pack_price,
    scorer_description,
    shape_description,
)
from config import *
from items import (
    ActionItem,
    CardItem,
    ItemPack,
    MarbleItem,
    ModifierItem,
    PassiveItem,
    StructureItem,
    ToolItem,
)
from marble import display_marble
from rolling import *


class EndingMixin:
    """Finishing a run: the cash award, continuing to the next run, the end
    of the profile, and the main loop."""


    def _award_cash(self):
        """Award cash at the end of a run based on how much the player beat the required score."""
        # Guard against log(0) / log(1): a score of 0 or a required score of 1
        # must not produce -inf or a divide-by-zero.
        score = max(self.score_total, 1)
        required = max(self.required_score, 2)
        # The Empty pockets trial skips ONLY the score-based part of the award
        # (the log-ratio gain): the flat $20, the interest on cash held, and
        # any Cash-card payouts still land.
        if self._has_trial(Trial.EMPTY_POCKETS):
            score_gain = 0
        else:
            score_gain = max(0, int(CASH_SCALE * (np.log(score) - np.log(required))))
        # Every part of the award is kept separately so the cash readout can
        # show where the run's money came from (see _cash_breakdown_rows).
        base_cash = 20
        # A Debt block that triggered this run cancels the interest entirely:
        # the run pays nothing for the cash the player holds. The Compound
        # Interest whole card doubles what is left.
        interest = (0 if self.debt_run_triggered
                    else self.cash // MAGNITUDES.INTEREST_PER)
        # The Compound Interest whole card multiplies what is left (that is its
        # magnitude: x2 at the catalogue's $2 per $10).
        interest *= self.card_magnitude(Card.COMPOUND_INTEREST, "multiplier") or 1
        # Cash earned by Cash-scorer cards this run is paid out here, folded
        # into the run's end-of-run award.
        card_cash = self.card_cash_run_gain
        self.card_cash_run_gain = 0
        # Cash the Cash and Lucky scorer BLOCKS paid out directly during the
        # run was already added to the player's cash as it triggered; it is
        # part of the run's earnings but not of this award.
        scorer_cash = self.run_cash_gained
        self.run_cash_gained = 0
        # The Essence whole card pays a flat sum at the end of every run (it is
        # part of the award).
        essence_cash = self.card_magnitude(Card.ESSENCE, "cash")
        # The +Cash buff pays here rather than at the run's start (user request:
        # "finish the payoff family. These are +xMult, +reroll, and +cash"): one
        # graft is MAGNITUDES.BUFF_CASH dollars at the END of every run, for
        # every stack on any item the player owns — or on a block that is its own
        # item (see _buff_carriers).
        buff_cash = int(sum(Modifier.stacks(item, Modifier.BUFF_CASH)
                            for item in self._buff_carriers())
                        * MAGNITUDES.BUFF_CASH)
        award = (score_gain + base_cash + interest + card_cash + essence_cash
                 + buff_cash)
        self.cash += award
        # The run's "cash gained" covers every dollar the run earned: the whole
        # award PLUS the scorer cash already paid out mid-run, so the display
        # covers every dollar earned. It goes through note_last_run_cash so the
        # bar's LAST RUN box keeps the save's own record of it (see
        # Game.max_last_run_cash_gained).
        self.note_last_run_cash(award + scorer_cash)
        self.last_run_cash_breakdown = {
            "base": base_cash,
            "interest": interest,
            "score": score_gain,
            "cards": card_cash,
            "scorers": scorer_cash,
            "essence": essence_cash,
            "buff": buff_cash,
            # True when a Debt block cancelled this run's interest, so the
            # breakdown can say why it is $0.
            "debt": bool(self.debt_run_triggered),
        }

    def _reset_wrecking_run_gain(self):
        """Start a fresh run with no Fragile Breaks (Wrecking Ball) gains."""
        self.wrecking_run_gain = {Scorer.CHIPS_ADD: 0, Scorer.MULT_ADD: 0,
                                  Scorer.MULT_MUL: 1.0}

    def _commit_wrecking_run_gain(self):
        """Fold a finished run's Fragile Breaks gains into the permanent bonus.

        Called after a run: the per-run gains (chips
        and mult added, xMult multiplied) become part of the saved permanent
        wrecking_bonus, which applies at the start of every future run.
        """
        run_gain = self.wrecking_run_gain
        bonus = self.wrecking_bonus
        bonus[Scorer.CHIPS_ADD] += run_gain[Scorer.CHIPS_ADD]
        bonus[Scorer.MULT_ADD] += run_gain[Scorer.MULT_ADD]
        bonus[Scorer.MULT_MUL] *= run_gain[Scorer.MULT_MUL]
        self._reset_wrecking_run_gain()

    def _give_up_level(self):
        """Y during a level: abandon it — or move on with the win its score won.

        User request: "the player can't technically lose a level ... at any time
        the player can move on to the next level by pressing Y, but then the
        level will count as lost. 3 lost levels means the player loses the game"
        — a level is never lost by PLAY, so the player moves on by pressing Y and
        the level is recorded as a loss, exactly like a run that finished without
        clearing its enemies.

        "Any time" includes BETWEEN a run's rolls: while no marble is in flight
        the level is still the level, so the give-up has to answer there too
        rather than only while a marble is flying (user report: "I can't press y
        to continue to the next run" — the build phase after a roll had nothing
        for Y to do). Only a run that is already awaiting its CONTINUE
        choice, or a game that is over, has nothing to give up.

        A level its SCORE has already cleared is never given up as a loss (user
        request: "when the big number that shows the score the player has
        achieved on a level is greater than the required score, the level should
        be treated as cleared"): a marble still in flight is refused, because it
        is about to bring the run home as a win by itself, and BETWEEN rolls —
        the state only an ENDLESS wave reaches, since an ADVENTURE level ends the
        moment its score clears it — Y moves on and records the level as CLEARED,
        with the run's cash award, its green dot and its trial, exactly as the
        wave's own last marble would have (user report: "I released a marble and
        it scored 608 points on that roll. the required score was 200, but the
        game showed that I did not pass that level": the score had cleared the
        level and Y still counted it lost).
        """
        if self.awaiting_after_run or self.game_over:
            return False
        cleared = self.score_beats_target()
        if self.run_active and cleared:
            self._set_shop_message(
                "This level's score already clears it — let the marble finish")
            return False
        self.marbles = []
        self.run_active = False
        self.run_complete = True
        # ``bool(...)`` keeps the result a native Python bool (see
        # score_beats_target), because run_results is saved.
        cleared = bool(cleared)
        self.run_cleared = cleared
        self.run_results.append(cleared)
        if cleared:
            self.runs_cleared += 1
            # A run passed by its score is a run WON, so it is rewarded like any
            # cleared run: the cash award and the trial it revealed (see
            # _handle_block_contacts). A give-up that did NOT clear the level
            # pays nothing, as it always has.
            self._award_cash()
            for trial in self.active_trials:
                self._discover_trial(trial)
            self._set_shop_message(
                "The level's score clears it — moving on")
        else:
            self.failed_runs += 1
        self.armed_quick.clear()
        self.awaiting_after_run = True
        return True

    def _continue_run(self):
        """Move on to the next run after the player clicks CONTINUE.

        Only advances when a finished run is awaiting the CONTINUE choice, so
        pressing Y mid-run (or during the build phase) can't skip ahead.
        """
        if not (self.run_complete and self.awaiting_after_run):
            return
        # Whether the just-finished run was cleared, captured before it is
        # reset below (the boss-run branch below needs it).
        cleared_this_run = self.run_cleared
        # Wrecking Ball (Fragile Breaks): the gains earned during the finished
        # run become permanent after the run.
        self._commit_wrecking_run_gain()
        # Cards owned DURING the finished run are destroyed when the player
        # moves on, BEFORE any reward grants below (so a card that the continue
        # itself grants is not instantly destroyed by it).
        # Sharp-scorer blocks in the marble box have a 0.25 chance to be
        # destroyed when the player moves on from a run — the scorer's own
        # chance magnitude (see Scorer.MAGNITUDES), so a Strength on the block
        # raises the odds it breaks at.
        for block in self.board_blocks():
            if (block.scorer == Scorer.SHARP
                    and random.random() < components.item_magnitude(block, "chance")):
                self.grid.pop((block.x, block.y), None)
                # The block is gone, so its switch goes off with it (and only
                # its own: every other item keeps the state the player left it),
                # and the item it was built from is destroyed with it — a block
                # that outlived its item would be a second copy of a block the
                # player no longer owns (see _release_block_item).
                self._forget_item(block)
                self._release_block_item(block)
        # Sharp-scorer cards (a generic card whose scorer half is Sharp) also
        # have the catalogue 0.25 chance to be destroyed after each run: a
        # composed card carries no chance slot of its own.
        if self.cards:
            kept_cards = []
            destroyed = []
            for card in self.cards:
                if card_scorer(card.value) == Scorer.SHARP \
                        and random.random() < MAGNITUDES.SHARP_BREAK_CHANCE:
                    destroyed.append(card)
                    continue
                kept_cards.append(card)
            if len(kept_cards) != len(self.cards):
                self.cards[:] = kept_cards
                for card in destroyed:
                    self._forget_item(card)
        # Satanic and Bomb cards are a one-run deal: they are destroyed after a
        # run for good, whether or not they fired. A Bomb
        # card primes the cell of the block it collided with, exactly like a
        # Bomb block, and goes off with it.
        if self.cards:
            kept_cards = []
            destroyed = []
            for card in self.cards:
                if card_scorer(card.value) in (Scorer.SATANIC, Scorer.BOMB):
                    destroyed.append(card)
                    continue
                kept_cards.append(card)
            if len(kept_cards) != len(self.cards):
                self.cards[:] = kept_cards
                for card in destroyed:
                    self._forget_item(card)
        # Cards destroyed by the run above stop applying (see _card_live), so the
        # rules the board's own numbers are derived from are read again without
        # them (the Joker's height bonus, see height_factor).
        self._refresh_height_factors()
        # Resource points earned by Shreds/Rubble/Ideas/Picky scorers during
        # the finished run move into the bank (and convert into rewards) after
        # a run only. These grants run
        # AFTER the card destruction above, so a freshly granted card survives.
        self._commit_resource_points()
        # Parts components banked during the finished run are handed over here,
        # one per Parts trigger (a Parts CARD banks its own magnitude). Nothing
        # was granted while the run played, so this is the only moment a Parts
        # reward ever reaches the toolbox.
        pending_parts = self.parts_run_gain
        self.parts_run_gain = 0
        for _ in range(pending_parts):
            if not self._grant_random_component():
                # A full inventory withholds the rest, exactly as the instant
                # Parts grant used to.
                break
        # Bomb blocks touched this run detonate after a run: each unlocks its
        # 1-cell radius (diagonals included) and destroys itself. The blast goes
        # FIRST so its message is not lost behind the Board Unit report below;
        # and a bomb is one of the few things that still opens squares itself,
        # because that is what it says it does (see _grant_board_units).
        blasted = self._detonate_bombs(announce=False)
        # Drill-scorer blocks touched this run hand over their Board Units after
        # a run — user request: "make the
        # drill scorer give 2x board square", i.e. units the player spends on
        # the squares they choose — and the Conquistador card hands over 4 more
        # after every run ("make conquistador give 4x board square"). The units
        # only land after a run, so they can't be farmed mid-run.
        drilled = 0
        if self.drill_run_units:
            drilled = self._grant_board_units(self.drill_run_units,
                                              announce=False)
            self.drill_run_units = 0
        conquered = self._grant_board_units(
            self.card_magnitude(Card.CONQUISTADOR, "units"), announce=False)
        self._announce_board_expansion(blasted, drilled, conquered)
        # 1000-handed: after every run, its thousand hands fetch one random
        # TOOL — an action or a tool, drawn from the combined family (user
        # request: "make sure all items that give "actions" instead give
        # tools"); the action area holds any number of them, so the gift always
        # lands (see Game.max_actions / _grant_random_tool).
        if (self._has_card(Card.THOUSAND_HANDED)
                and self.card_magnitude(Card.THOUSAND_HANDED, "actions")):
            granted = self._grant_random_tool()
            if granted is not None:
                self._set_shop_message(
                    f"1000-handed grants {self._item_name(granted)}")
        # Odyssey: every item the card put away for the finished run comes back
        # into the inventory here, and pays a fraction of its sell price. It is
        # part of committing the run (see _return_inaccessible), and the
        # board-expansion messages
        # above are already out of the way.
        self._return_inaccessible()
        # Spirit tokens spend a run of coverage; Satanic and Sharp tokens obey
        # their scorer's own destruction rules (see _advance_tokens).
        self._advance_tokens()
        # ...and the modifiers on a clock tick over: a forgotten stack wears
        # off, and a TEMPORARY item is destroyed now that its run is over (see
        # _age_modifiers).
        self._age_modifiers()
        self.awaiting_after_run = False
        self.run_complete = False
        self.run_cleared = False
        # The LEVEL that just finished has had its rolls. The next one has rolled
        # NOTHING yet, and saying so is what makes its first T a first roll: that
        # is the door the level's own reset comes through (see reset_run) — the
        # energy back to full, the per-level counters at zero, the level laid out
        # and every standing block's triggers handed back. Left set, the second
        # level onwards would skip all of it and play on the last level's numbers
        # (user request: "Define a 'level' to be separated by when the player
        # presses y").
        self.run_started = False
        # The finished run is COMMITTED, so the marbles it rolled are spent for
        # good and its last roll is no longer a do-over: the run's own two
        # ledgers go with it — the snapshot R restores (which the board-edit
        # reset also reads) and the list of what the run burned (Attrition's
        # count). Left behind, they let the
        # NEXT run refund a marble the finished one already used, which is the
        # user report: "when I finish a run, then press y, then press r, the
        # marble I used is refunded even though I used it on the last run".
        self._roll_undo = None
        self._roll_undo_done = False
        self.roll_undo_blocked = None
        # The ledger of what the run's rolls destroyed or handed over is the
        # run's own and has nothing left to undo once it is committed.
        self.roll_undone = []
        self.roll_marbles_spent = []
        # The finished run is COMMITTED now, so the free rerolls its Fresh hits
        # banked are the player's to keep: clearing the per-run counter here
        # (rather than leaving reset_run to do it) keeps that rollback from
        # taking a committed run's rerolls back when the next run is built,
        # started and restarted.
        self.free_rerolls_run_gain = 0
        # The Reroll cards the finished run dealt are the player's now, so the
        # ledger is cleared without taking them back (see
        # _take_back_run_rerolls).
        self.reroll_cards_run_gain = []
        # The energy this run's Packed blocks banked for a next roll is not
        # carried into the next run: a fresh run starts on a full bar (see
        # reset_run), so nothing is owed across the boundary.
        self.next_roll_energy = 0
        # A continued run leaves the board's items where the player laid them
        # out: nothing about a discard survives — the panel it acted on is gone.
        # Choose the next run's trial now, before the run starts, so the info
        # box shows it during setup (a new round draws its own trials here, see
        # _choose_trial). The 24th run is no exception any more: it used to be a
        # boss run, and that run now plays a normal, drawn trial like the rest.
        self._choose_trial(self.run_number + 1)
        # The just-finished run's trial effects are spent: clear the state so
        # the next run's trial (chosen above, which also re-seeded the run and
        # dropped its decided picks) re-applies fresh when it starts.
        self.trial_debuffed_blocks = set()
        self.disabled_card = None
        self.trial_fragile_blocks = set()
        for block in self.board_blocks():
            block.trial_fragile = False
        self.trial_marble_weight = 1.0
        # ...and nothing of the new trials is left either: no gravity pulled
        # sideways and no card left face over. The deal-breaker gag needs no
        # clearing — a sale frees the board for good (see card_sold), so the
        # next run reads its own state from that record rather than from here.
        self.trial_gravity_dir = None
        for card in self.cards:
            card.flipped = False
        self.trial_decision = None
        # Grace's xMult belonged to the run that just finished (its bank has
        # already been flushed), so the next run starts without it.
        self.run_xmult_bonus = 0.0
        self.shop.refresh()
        # Slim pickings removes two random shop options for this run. The level
        # being laid out below is dealt one structure fewer by its own plan (see
        # _place_level_structures), so nothing here touches the board.
        self._trim_shop_for_trial()
        # The LEVEL is over, so the board is cleared and a fresh hand drawn: every
        # item the player owns — the hand's non-blocks AND the blocks they built —
        # goes back into the deck, and a new hand of Game.hand_size items is
        # dealt (user request: "Reset everything on the board, excluding the
        # start and finish blocks, each level." and "After each level, discard all
        # items INCLUDING blocks and draw new ones equal to hand size").
        #
        # A level change also hands the bar back whole (user request: "When the
        # roll or level changes, set the player's current energy to its 'max
        # energy', which starts at 3 in the game"), so the new level is built with
        # a full bar before its first T — the roll boundary refills it too (see
        # _end_roll).
        self._refill_energy()
        self._cycle_deck()
        self.run_number += 1
        # Once the player has clicked CONTINUE on a game-over screen, the
        # overlay never shows again for this save: those runs just advance
        # normally (the else below), so the game keeps going endless.
        if not self.continue_past_game_over and self.failed_runs >= FAILURES_ALLOWED:
            # Defeat: three lost runs ends the game immediately with a game
            # over screen (once a third loss is confirmed the game is over).
            self.game_over = True
            self.game_won = False
            self.game_perfect = False
            self._award_defeat_dice()
        elif not self.continue_past_game_over and self.run_number >= TOTAL_RUNS:
            # The last run (24) must be CLEARED to win. Clearing it wins (a
            # perfect win if every run was cleared); failing it is a loss, and a
            # player reaching run 24 has at most 2 prior losses (3 losses ends
            # the game earlier), so failing it ends in defeat.
            self.game_over = True
            if cleared_this_run and self.runs_cleared >= REQUIRED_RUNS_TO_WIN:
                self.game_won = True
                self.game_perfect = self.runs_cleared == TOTAL_RUNS
            else:
                self.game_won = False
                self.game_perfect = False
                self._award_defeat_dice()
        else:
            # Advance to the next run with its (round-based) score target,
            # grown by the save's own difficulty (1.6x on difficulty 1, 2x on
            # the rest — see Difficulty.SCORE_GROWTH) and scaled by the trial
            # that run has been given (Sky High doubles it — see
            # _refresh_run_target).
            self.round_index = self.run_number // RUNS_PER_ROUND
            self.run_in_round = self.run_number % RUNS_PER_ROUND
            # Grace v2's "this run needs a score of 0" belonged to the run that
            # just finished, so it no longer owns the next run's target.
            self.target_forced = False
            self._refresh_run_target()
            # The next run is a new LEVEL: open its squares and lay out its props
            # and enemies now, in the build phase, so the player can plan around
            # them (see _begin_level). Starting the run only puts that same
            # layout back — it never re-decides it (user request: "load the level
            # beforehand ... so that the level does not appear to change
            # randomly").
            self._begin_level()

    def gameover_keep_limit(self):
        """How many items the player may keep for the next game.

        One by default, plus one for every Time Machine card owned (user request:
        "at game over, allow the player to keep 1 item for next game of that same
        save slot that they are in by selecting one from their deck. ... add a
        card, 'time machine' (rare): keep another item for the next game.").
        """
        extras = sum(1 for card in self.cards
                     if getattr(card, "value", None) == Card.TIME_MACHINE)
        return 1 + extras

    def _is_free_start_block(self, item):
        """True for the free Start block every new game is given."""
        return (getattr(item, "kind", None) == "block"
                and getattr(item, "scorer", None) == Scorer.START)

    def keepable_for_next_game(self, item):
        """True when an owned item may be kept at game over."""
        if item is None or not self.owns_item(item):
            return False
        if self._is_free_start_block(item):
            return False
        # Structures are temporary level furniture, not persistent deck items.
        return not getattr(item, "is_level_structure", False)

    def gameover_keep_picking(self):
        """True while the game-over deck overlay is open as a keep picker."""
        return bool(getattr(self, "deck_keep_picking", False))

    def open_gameover_keep_picker(self):
        """Open the deck overlay at game over to pick items to carry forward."""
        if not self.game_over:
            return False
        self.deck_pick_action = None
        self.deck_pick_left = 0
        self.deck_keep_picking = True
        self.deck_shown = True
        limit = self.gameover_keep_limit()
        self._set_shop_message(
            f"Choose up to {limit} item{'' if limit == 1 else 's'} to keep "
            f"for the next game")
        return True

    def close_gameover_keep_picker(self):
        """Close the game-over keep picker; the chosen items stay chosen."""
        self.deck_keep_picking = False
        self.deck_shown = False

    def toggle_kept_item(self, item):
        """Select or deselect one item to keep for the next game."""
        if not self.keepable_for_next_game(item):
            if item is not None:
                self._set_shop_message(
                    "The free Start block can't be kept — pick another item"
                    if self._is_free_start_block(item)
                    else "That item can't be kept for the next game")
            return False
        kept = list(getattr(self, "kept_for_next_game", []) or [])
        if any(chosen is item for chosen in kept):
            self.kept_for_next_game = [
                chosen for chosen in kept if chosen is not item]
            self._set_shop_message(f"{self._item_name(item)} will not be kept")
            return False
        limit = self.gameover_keep_limit()
        if len(kept) >= limit:
            self._set_shop_message(
                f"Only {limit} item{'' if limit == 1 else 's'} can be kept — "
                f"click a chosen item to unkeep it")
            return False
        kept.append(item)
        self.kept_for_next_game = kept
        self._set_shop_message(
            f"{self._item_name(item)} will be kept ({len(kept)}/{limit})")
        return True

    def _click_deck_keep(self, pos):
        """Handle a click in the game-over deck overlay's keep picker."""
        item = self.deck_item_at(pos)
        if item is None:
            self.close_gameover_keep_picker()
            return False
        return self.toggle_kept_item(item)

    def _prepare_kept_items(self, kept):
        """Detach kept items from the finished game before it is reset."""
        for item in kept:
            placed = getattr(item, "placed_cell", None)
            if placed is not None:
                block = self.grid.get(tuple(placed))
                if (block is not None
                        and getattr(block, "source_item", None) is item):
                    self._restore_item_from_block(block, item)
            if hasattr(item, "board_cell"):
                item.board_cell = None
            if hasattr(item, "placed_cell"):
                item.placed_cell = None

    def _restore_kept_items(self, kept):
        """Add the items kept from the last game to the brand-new game."""
        for item in kept:
            if item is None or self.owns_item(item):
                continue
            kind = getattr(item, "kind", None)
            if kind == "card":
                self.cards.append(item)
            elif kind == "action":
                self.actions.append(item)
            elif kind == "token":
                self.tokens.append(item)
            elif not self.toolbox.contains(item):
                self.toolbox.items.append(item)
        self.kept_for_next_game = []

    def _begin_endless_play(self):
        """Keep playing after the game-over screen: set the next run up.

        The run that ended on the game-over screen never took _continue_run's
        normal advance path (the defeat win/loss branch stopped before it), so
        the next run's target, round and run-in-round are computed here. The
        screen itself never shows again for this save (see
        continue_past_game_over).
        """
        self.game_over = False
        self.game_won = False
        self.game_perfect = False
        self.continue_past_game_over = True
        self.kept_for_next_game = []
        self.deck_keep_picking = False
        self.deck_shown = False
        self.round_index = self.run_number // RUNS_PER_ROUND
        self.run_in_round = self.run_number % RUNS_PER_ROUND
        self.target_forced = False
        self._refresh_run_target()
        # The level about to be played has rolled nothing, exactly as the next
        # level after a CONTINUE has not (see _continue_run): its first T is what
        # lays it out from the top and hands back the energy, the per-level
        # counters and the blocks' triggers (see reset_run).
        self.run_started = False
        # The deck was already cycled by the _continue_run that ended the game
        # (it does that before it decides win or loss), so the hand this run was
        # built from is the one that is on the board: cycling again here would
        # throw it away and deal a different one behind the player's back.
        #
        # The level is laid out NOW, in the build phase, like every other level
        # (see _begin_level): the player plans around the board they are given
        # and starting the run only puts that same board back.
        self._begin_level()

    def _refresh_run_target(self):
        """Re-derive this run's required score: the schedule's number, scaled by
        the run's trial.

        Called wherever a run's target is set (_continue_run,
        _begin_endless_play) and wherever its trial changes — applying a trial
        (see _apply_trial), or buying a different one or no trial at all (see
        _click_trial_display) — because a trial's modifier belongs to the TRIAL
        and not to the run: Sky High doubles the target, and every other trial
        (and none) leaves it at 1x, so the recompute from the run's own
        scheduled number lands on the right answer however the trial got there.

        A target an ACTION has taken over is left alone: Grace v2 sets this
        run's target to 0 to make it unfailable (see _action_grace), and
        re-deriving it would quietly make the run failable again.
        """
        if self.target_forced:
            return
        self.required_score = int(get_next_required_score(self.run_number,
                                                          self.score_growth)
                                  * self._trial_score_factor())

    def _trial_score_factor(self):
        """The factor this run's trial puts on its required score (Sky High: 2).

        Read through _has_trial, so a run with trials switched off (or one
        whose trial was bought away) is 1x whatever id the game is holding, and
        a difficulty-5 run plays whichever of its two trials asks for it.
        """
        if self._has_trial(Trial.SKY_HIGH):
            return SKY_HIGH_SCORE_FACTOR
        return 1.0

    def _award_defeat_dice(self):
        """Award metagame dice for a defeat: (run number - 3) squared.

        Run #1 is the first run; ``self.run_number`` was already advanced to
        the just-completed run when the defeat triggered, so this is the run
        the player was on at the game over.
        """
        gained = (self.run_number - 3) ** 2
        gained = max(0, gained)
        self.game_over_dice_gained = gained
        metagame.add_dice(gained)

    def _return_to_main_menu(self):
        """Leave the finished game and go back to the title screen."""
        # Autosave the current game to its slot before leaving, so loading the
        # slot resumes where the player left off (mirrors the QUIT autosave).
        if self.save_slot is not None:
            self._settle_finished_run()
            save_system.save_game(self)
        self.reset_game()
        self.game_over = False
        self.title_screen = True
        self.achievements_open = False
        self.marble_selecting = False
        self.upgrades_open = False
        self.collection_open = False
        self.save_slot = None

    def _buy_metagame_upgrade(self, upgrade_id):
        """Spend dice on a permanent upgrade from the UPGRADES tab."""
        if metagame.buy_upgrade(upgrade_id):
            self._set_shop_message("Upgrade purchased")
        else:
            self._set_shop_message("Not enough dice")

    def _settle_finished_run(self):
        """Commit a finished run that is still waiting for the player's Y.

        The save (P), quit, MAIN MENU and AUTOSAVE paths call this before they
        write the game out. A finished run is never left lying in a save any
        more: the player can no longer rewind one (user request: "the only
        thing r should do is restart the roll, and the only thing y should do is
        move on to the next level"), so this does exactly what Y does — it moves
        the game on (see _continue_run).

        With no run awaiting its result there is nothing to settle, and the call
        does NOTHING. That matters now that a run is rolled more than once (see
        Game.start_roll): the phase between its rolls is the build phase, so
        advancing here would take the run's banked score, its damaged enemies,
        its spent marbles and its resource gains away in the middle of a
        perfectly good run.
        """
        if self.awaiting_after_run:
            self._continue_run()

    def upgrade_card_rect(self, index):
        """The screen rect for an upgrade card (index 0..2) on the UPGRADES tab."""
        card_w, card_h = 360, 200
        gap = 28
        x0 = (SCREEN_WIDTH - (3 * card_w + 2 * gap)) // 2
        return pygame.Rect(x0 + index * (card_w + gap), 250, card_w, card_h)

    def _difficulty_at(self, pos):
        """The difficulty level of the new-save screen's button at a position.

        Returns a Difficulty id, or None when the position is off the picker.
        """
        for i, level in enumerate(Difficulty.ORDER):
            if self.difficulty_button_rect(i).collidepoint(pos):
                return level
        return None

    def difficulty_button_rect(self, index):
        """The screen rect for a difficulty button (index into Difficulty.ORDER)
        on the new-save screen.

        The picker is a centred row of five levels under the mode picker, with
        the chosen level's description underneath.
        """
        button_w, button_h, gap = 200, 44, 20
        count = len(Difficulty.ORDER)
        total_w = count * button_w + (count - 1) * gap
        x0 = (SCREEN_WIDTH - total_w) // 2
        return pygame.Rect(x0 + index * (button_w + gap), 344,
                           button_w, button_h)

    def _marble_preview(self, marble_type):
        """The on-show marble for a type, placed by the caller.

        It is the type's shared display body (see marble.display_marble): one
        fixed colour per type, turning slowly, so a displayed marble does not
        change colour from frame to frame (user request: "when marbles are
        displayed, they flicker because their color changes each frame. instead,
        make them rotate slowly when displayed, with a fixed color"). The caller
        sets its position, and its radius if the place it is drawn wants one of
        its own.
        """
        preview = display_marble(marble_type)
        preview.position = np.array([0.0, 0.0])
        return preview

    def _match_group_description(self, group):
        """The codex line for a match group: what its cards trigger on.

        A group is not something the player buys, so its entry describes the
        FAMILY the group stands for: the collision every card of it fires on,
        and how many cards that is (one per card scorer, each with its own
        rolled magnitude). A group whose label already names several shapes
        ("Flat Line/Curved Slope Line/Half Pipe") is described by that label
        instead: spelling the same shapes out again is what pushed those lines
        past the box (see ui.draw_collection).
        """
        label = match_group_label(group)
        if "/" in label:
            return (f"Cards that fire on {label} blocks — "
                    f"one per card scorer.")
        return (f"Cards that fire {match_group_trigger(group)} — "
                f"one per card scorer.")

    def _collection_entries(self):
        """Every collection entry: (kind, value, name, description, has_icon,
        discovered). Undiscovered entries show \"???\" for name and description.

        The list is one flat grid read in AREAS, and the first area is the whole
        CARDS family (user request: "merge cards, actions, and tools into the
        same group, called 'cards' ... move the combined group into the same area
        of the collection"): the whole cards, the 26 match groups they are built
        on, the actions and the tools, one after another. Then the parts a block
        is built from, and then the items that are neither.
        """
        entries = []
        # The cards that are not built on a match group appear one by one. A
        # match-group card is represented by the GROUP it is built on (plus its
        # scorer, which is a component entry of its own), so the codex lists the
        # 26 groups rather than all 832 cards.
        for value in Card.ORDER:
            d = collection.is_card_discovered(value)
            entries.append(("card", value, Card.name(value) if d else "???",
                            Card.description(value) if d else "???", True, d))
        for index, group in enumerate(MATCH_GROUPS):
            d = collection.is_match_group_discovered(index)
            entries.append(("match_group", index,
                            match_group_label(group) if d else "???",
                            self._match_group_description(group) if d else "???",
                            True, d))
        for value in Action.ORDER:
            d = collection.is_action_discovered(value)
            entries.append(("action", value, Action.name(value) if d else "???",
                            Action.description(value, 1) if d else "???", True, d))
        # The TOOLS are the third kind of CARD (user request: "merge cards,
        # actions, and tools into the same group, called 'cards' ... move the
        # combined group into the same area of the collection"), so they stand
        # with the cards and the actions rather than after the parts: the codex
        # reads one CARDS area, then the components a block is built from. A
        # starter tool is always known, like the Start and Finish scorers,
        # because every game deals all four.
        for value in Tool.ORDER:
            d = collection.is_tool_discovered(value)
            entries.append(("tool", value, Tool.name(value) if d else "???",
                            Tool.description(value) if d else "???", True, d))
        for value in Shape.ORDER:
            d = collection.is_component_discovered(Component.SHAPE, value)
            entries.append(("shape", value, Shape.name(value) if d else "???",
                            shape_description(value) if d else "???", True, d))
        for value in Effect.ORDER:
            d = collection.is_component_discovered(Component.EFFECT, value)
            entries.append(("effect", value, Effect.name(value) if d else "???",
                            effect_description(value) if d else "???", True, d))
        for value in Scorer.ORDER:
            d = collection.is_component_discovered(Component.SCORER, value)
            entries.append(("scorer", value, Scorer.name(value) if d else "???",
                            scorer_description(value, Scorer.DEFAULT_AMOUNT.get(value, 0))
                            if d else "???", True, d))
        # The three kinds that are ITEMS in their own right (user request: "make
        # sure all items are in the collection"): the UNPLAYABLE passives and the
        # structures a level stands on the board. The tools are up with the other
        # cards, where their family belongs (see above).
        for value in Passive.ORDER:
            d = collection.is_passive_discovered(value)
            entries.append(("passive", value, Passive.name(value) if d else "???",
                            Passive.description(value) if d else "???", True, d))
        for value in Structure.ORDER:
            d = collection.is_structure_discovered(value)
            entries.append(("structure", value,
                            Structure.name(value) if d else "???",
                            Structure.codex_description(value) if d else "???",
                            True, d))
        # The pack types the shelf can deal, one entry each: a pack is revealed
        # by buying one of its type, and its SIZE is not part of the entry (a
        # big card pack and a giga card pack) — see collection.discover_pack.
        for value in Pack.ORDER:
            d = collection.is_pack_discovered(value)
            entries.append(("pack", value, Pack.name(value) if d else "???",
                            Pack.description(value) if d else "???", True, d))
        # The marbles a run is rolled with: one entry per TYPE, revealed the
        # first time the player holds one (see Game._discover_tray_marbles) --
        # which is what a marble pack, the Marble Bag or a whole tier of the
        # ladder hands over. The plain Vanilla is known from the first game,
        # because every save is dealt three (see collection.ALWAYS_DISCOVERED_-
        # MARBLES).
        for value in MarbleType.ORDER:
            d = collection.is_marble_discovered(value)
            entries.append(("marble", value, MarbleType.name(value) if d else "???",
                            MarbleType.description(value) if d else "???",
                            True, d))
        for value in Trial.ORDER:
            d = collection.is_trial_discovered(value)
            entries.append(("trial", value, Trial.name(value) if d else "???",
                            Trial.description(value) if d else "???", True, d))
        # The MODIFIERS (user request: "add all modifiers ... to the collection"):
        # one entry per kind, revealed the first time the player keeps a graft of
        # that kind out of a Modifier Pack (see Game._discover_modifier). The
        # kinds a pack never deals are here too — the two tiers, the block states
        # and the curses — because the codex lists what a modifier IS, whether or
        # not that one can be found in a pack. The nine gift states a "+BUFF"
        # card pours are NOT entries of their own: they would only be those
        # cards by another name (user request: "In the collection, remove the
        # duplicate modifiers I mentioned earlier (fi/break/dig/reveal gift,
        # chips/mult/xmult/reroll/cash buff)"), so the list is Modifier.CODEX.
        for value in Modifier.CODEX:
            d = collection.is_modifier_discovered(value)
            entries.append(("modifier", value,
                            Modifier.title(value) if d else "???",
                            Modifier.description(value) if d else "???",
                            True, d))
        return entries

    def collection_entry_at(self, pos):
        """The codex entry under a screen position, or None.

        User request: "when hovering over an item in the collection, show the
        same pop-up info box as when the player hovers over the same item in a
        real game." The cells are laid out by ui.collection_entry_rect and
        scrolled by ``collection_scroll`` (see ui.draw_collection), so the hit
        test walks the same list with the same offsets; the two bands the page
        paints over its top and bottom (its heading and its button row) are not
        cells, so a cursor over them reads nothing.
        """
        if pos[1] < ui.COLLECTION_HOVER_TOP:
            return None
        if pos[1] > SCREEN_HEIGHT - ui.COLLECTION_HOVER_BOTTOM:
            return None
        for index, entry in enumerate(self._collection_entries()):
            rect = ui.collection_entry_rect(index)
            rect.y -= self.collection_scroll
            if rect.collidepoint(pos):
                return entry
        return None

    def _collection_entry_item(self, entry):
        """The ITEM a codex entry stands for, so the codex can describe it.

        The info box is the same one a game shows (see Game._describe_item), and
        it describes an ITEM rather than a table row, so a codex cell is turned
        into the item it lists: a card, an action, a tool, a passive, a
        structure, a pack, a marble or a part, each built the way the codex's own
        tables price it. Two entries are not items in their own right, and both
        are turned into the closest thing that is:

        * a MATCH GROUP stands for every card built on it, so it reads as one of
          them (its first card scorer — every group has one, see
          match_group_card), described at the average magnitude a fresh one has;
        * a TRIAL is a way to play a run rather than an item, so it has no info
          box: the cell's own name and text are the whole of it.

        Returns None for a trial (and for an entry kind this build does not
        know).
        """
        kind, value = entry[0], entry[1]
        if kind == "card":
            return CardItem(value, Card.PRICES.get(value, 20))
        if kind == "match_group":
            group = MATCH_GROUPS[value]
            card = match_group_card(group, CARD_SCORERS[0])
            if card is None:
                return None
            return CardItem(card, Card.PRICES.get(card, 20))
        if kind == "action":
            return ActionItem(value, Action.PRICES.get(value, 24))
        if kind == "tool":
            return ToolItem(value, Tool.PRICES.get(value, 0))
        if kind == "passive":
            return PassiveItem(value, Passive.PRICES.get(value, 16))
        if kind == "structure":
            # A structure is free: it is scenery a tool opens (see Structure).
            return StructureItem(value, 0)
        if kind == "pack":
            # A pack is priced by its TYPE and SIZE, which is what its codex
            # entry stands for (see pack_price): a normal one is the size shown.
            return ItemPack(value, Pack.NORMAL, [],
                            pack_price(value, Pack.NORMAL))
        if kind in (Component.SHAPE, Component.EFFECT, Component.SCORER):
            amount = (Scorer.DEFAULT_AMOUNT.get(value, 0)
                      if kind == Component.SCORER else 0)
            return Component(kind, value, amount=amount,
                             price=COMPONENT_PRICES.get((kind, value), 0))
        if kind == "marble":
            # A marble is not sold: a marble pack of its tier hands over that
            # tier's copy count (see marble_pack_copies), which is what its info
            # box states under "Copies".
            rarity = marble_rarity(value)
            return MarbleItem(value, marble_pack_copies(rarity))
        if kind == "modifier":
            # A graft is not sold either: a Modifier Pack hands one over, and its
            # info box describes the modifier itself (see _describe_item_parts).
            return ModifierItem(value, Modifier.PRICES.get(value, 0))
        return None

    def _collection_negative_item(self, entry):
        """The NEGATIVE version of a codex entry's item, or None when it has none.

        User request: "when the collection is open, allow the player to press
        "n" to show the negative version of every entry in the collection (if
        applicable)." The entry is turned into the item it lists (see
        _collection_entry_item) and the NEGATIVE rule is put on it exactly as a
        roll would (see components.negate_item_magnitudes). Packs and structures
        are negative too now — their curse rides on the pack or structure itself
        and on everything it hands over (see Game._apply_pack_modifiers) — while
        a thing with no magnitude at all (a shape, a marble, a trial, a modifier,
        a match-group card) still has no negative version and answers None.

        An EFFECT piece carries the strength it rolled, and a codex entry has no
        roll of its own, so the piece is built at the catalogue's strength first:
        that is the number the codex states, doubled.
        """
        item = self._collection_entry_item(entry)
        if item is None:
            return None
        if entry[0] in ("pack", "structure"):
            Modifier.add(item, Modifier.NEGATIVE, 1)
            return item
        if entry[0] == Component.EFFECT and not getattr(item, "amount", 0):
            item.amount = Effect.MAGNITUDE.get(entry[1], 0)
        if not negate_item_magnitudes(item):
            return None
        Modifier.add(item, Modifier.NEGATIVE, 1)
        return item

    def _collection_negative_description(self, entry, item):
        """The codex sentence for an entry's NEGATIVE version, at ITS numbers.

        The catalogue text states the catalogue's numbers (see
        Game._collection_entries); the negative copy the N key shows states its
        own, exactly as an item's info box does in a game (user request: "for
        negative items, show the final magnitude of the item in its info pop-up
        after the negative modifier's effects are applied").
        """
        kind, value = entry[0], entry[1]
        amount = getattr(item, "amount", 0)
        if kind == "card":
            return card_description(value, amount,
                                    magnitudes=item_magnitude_values(item))
        if kind == "action":
            return Action.description(value, 1, amount)
        if kind == "passive":
            return Passive.description(value, amount)
        if kind == "effect":
            return effect_description(value, amount)
        if kind == Component.SCORER:
            return scorer_description(value, amount, item=item)
        if kind == "tool":
            return Tool.description(value)
        return entry[3]

    def _toggle_crt_filter(self):
        """F2: switch the CRT screen filter on and off, and remember it."""
        self.crt_filter = not self.crt_filter
        metagame.set_crt_filter(self.crt_filter)
        self._set_shop_message(
            f"CRT filter {'on' if self.crt_filter else 'off'}")

    def _present(self):
        """Show the frame that has just been drawn (see run).

        Every screen is drawn into the off-screen frame buffer (self.screen),
        filtered there when the CRT filter is on (see crt.apply), and only then
        blitted to the window in one go: the window never shows a half-filtered
        frame, which is what used to make the picture strobe between filtered
        and unfiltered. Nothing else in the game presents a frame, so this is
        the only flip. F2 toggles the filter.

        The frame is presented OFF-CENTRE while the board is on fire, and for a
        moment after a bomb goes off (user requests: "Add screen shake with a
        shake amount proportional to fire intensity" and "add screen shake when a
        bomb goes off"): the throw is `ui.shake_offset`, the bigger of the fire's
        and a bang's own burst, so the window is cleared first and the whole
        picture lands that many pixels away. A quiet frame's offset is (0, 0),
        which is the plain full-window blit.
        """
        if self.crt_filter:
            crt.apply(self.screen)
        offset = ui.shake_offset(self)
        if offset != (0, 0):
            self.display.fill(BLACK)
        self.display.blit(self.screen, offset)
        pygame.display.flip()

    def run(self):
        while self.running:
            self.handle_events()
            self.update()
            ui.draw(self)
            self._present()
            self.clock.tick(FPS)
        
        pygame.quit()
