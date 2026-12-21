"""One shared Game and every helper the split test modules use.

The behaviour suite used to be a single 15k-line tests/test_run_scoring.py. It
is now split by topic — test_ui, test_shop, test_cards, test_blocks, … — all
inheriting from the GameTestCase below, which owns:

* the per-test Game (a real ``main.Game()`` on the dummy SDL driver, with the
  player-data paths redirected into a temp folder so a test can never touch a
  real save),
* every helper the tests share (clicking, pressing keys, placing blocks,
  flying a marble into a block, and the pixel probes used by the UI tests).

A split module starts with ``from tests.game_test_case import *`` and defines
one ``class XxxTests(GameTestCase)``; nothing else needs importing.
"""

import hashlib
import inspect
import itertools
import json
import math
import os
import random
import re
import shutil
import sys
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import numpy as np
import pygame

import achievements
import collection
import components
import main
import metagame
import profiles
import save_system
import shop

__all__ = [
    "CONDITIONS_COMMENTED_OUT",
    "NAMED_CARDS_GONE",
    "GameTestCase",
    "_card_for_block",
    "_card_item",
    "_effect_card_value",
    "_group_card",
    "_shape_card_value",
    "_token",
    "achievements",
    "collection",
    "components",
    "inspect",
    "itertools",
    "json",
    "main",
    "math",
    "metagame",
    "mock",
    "np",
    "os",
    "profiles",
    "pygame",
    "random",
    "re",
    "save_system",
    "shop",
    "shutil",
    "sys",
    "tempfile",
    "unittest",
]


# COMMENTED OUT WITH THE CONDITIONS (user request: "comment out all the code for
# conditions"): every test that exercised the condition system — a composed
# (condition x scorer) card, the card builder, splitting a card into halves, or
# the classic card names the conditions were split from — carries
#
#     @unittest.skipUnless(hasattr(main, "Condition"), CONDITIONS_COMMENTED_OUT)
#
# so it stays in the file, verbatim and ready to run, and is skipped for exactly
# as long as the condition system is commented out (components.py's
# `_COMMENTED_OUT_CONDITION_CLASS`). Uncommenting the conditions makes
# `main.Condition` exist again and these tests run as they always did.
CONDITIONS_COMMENTED_OUT = ("the condition system is commented out — "
                            "see components.py and main.py")

# The fourteen NAMED CARDS (Joker, Explorer, Astronaut, ... — see
# components.Card.NAMED) are the named conditions' whole-card form: the classic
# cards, unsplittable. A test that only needs a classic card to exist (it uses
# main.Card.JOKER & friends and the ordinary run hooks) carries
#
#     @unittest.skipUnless(hasattr(main.Card, "JOKER"), NAMED_CARDS_GONE)
#
# so it runs while the cards are there and parks itself if they ever go away
# again. Tests that need the CONDITION SYSTEM (a composed condition x scorer
# card, the card builder, splitting) carry the CONDITIONS_COMMENTED_OUT marker
# above instead and stay parked.
NAMED_CARDS_GONE = ("the named cards (Joker, Explorer, ...) are not defined — "
                    "see components.Card.NAMED")

# The NEGATIVE modifier (user request: "make all items have a 3% chance to have
# the "negative" modifier") is a random curse on every item an ordinary test
# would assert the CATALOGUE numbers of, so the whole suite rolls it NEVER: this
# module is imported by every test module, so the chance is off for all of them
# (the plain unittest.TestCase tests included). The tests that are about the
# modifier put the real chance back for themselves — read it off
# main.NEGATIVE_CHANCE (components.NEGATIVE_CHANCE), which this does NOT touch.
main.rolling.NEGATIVE_CHANCE = 0.0


def _group_card(group, scorer):
    """The card value for a (match group x scorer) pair."""
    return main.match_group_card(group, scorer)


# The shelf kind each offer kind is drawn from (see Shop._offer_of), for tests
# that need one particular kind of shop offer on the shelf (see
# GameTestCase._place_shop_offer).
_SHOP_OFFER_SOURCES = {
    main.Component.SHAPE: main.Pack.SHAPE,
    main.Component.EFFECT: main.Pack.EFFECT,
    main.Component.SCORER: main.Pack.SCORER,
    "block": main.Pack.BLOCK,
    "card": main.Pack.CARD,
    "action": main.Pack.TOOL_KIND,
    "tool": main.Pack.TOOL_KIND,
}


def _card_item(group, scorer, amount=None):
    """A CardItem for a (match group x scorer) card, at the AVERAGE magnitude.

    Tests read exact payoffs, so the magnitude is the scorer's default unless a
    test passes its own (a rolled one would make the assertion depend on luck).
    """
    value = _group_card(group, scorer)
    if amount is None:
        amount = main.Scorer.DEFAULT_AMOUNT.get(scorer, 0)
    return main.CardItem(value, main.Card.PRICES[value], amount=amount)


def _token(scorer, amount=None, shape=main.Shape.RECT, effects=None,
           x=0, y=0, runs_left=None):
    """A Spirit token keeping a block built for ``scorer`` (see ScorerToken).

    A token stores the whole block it was made from, so the tests build one the
    way the Spirit action does: a plain block with that scorer and magnitude.
    """
    if amount is None:
        amount = main.Scorer.DEFAULT_AMOUNT.get(scorer, 0)
    return main.ScorerToken(
        main.Block(x, y, shape=shape, effect=main.Effect.NONE, scorer=scorer,
                   scorer_amount=amount, effects=effects),
        runs_left=runs_left)


def _card_for_block(block, scorer, amount=None):
    """A card item whose match group covers ``block`` (its shape, else effect).

    The shape is tried first — a block is matched by its shape group as well as
    by every effect group it carries — and an effect is used when the shape is
    in no group (a plain rect wall). Returns None for a block nothing matches.
    """
    group = main.match_group_for_shape(block.shape)
    if group is None:
        for effect in getattr(block, "effects", ()):
            group = main.match_group_for_effect(effect)
            if group is not None:
                break
    return None if group is None else _card_item(group, scorer, amount)


# COMMENTED OUT with the conditions (user request: "comment out all the code for
# conditions"): the composed-card shims. They pointed main.Card.JOKER & friends
# at the (condition x scorer) card that played each removed classic card's role;
# a card is a (match group x scorer) pair now, so the classic cards no longer
# exist in any form and the tests that used them are disabled with the rest of
# the condition tests.
#
# def _magnitude_card(condition, scorer):
#     """The composed magnitude card value for (condition x unit scorer)."""
#     return main.condition_scorer_card(condition, scorer)
#

def _install_card_shims():
    # The legacy score-type aliases -> the unit scorers they correspond to.
    main.Card.SCORE_CHIPS = main.Scorer.CHIPS_ADD
    main.Card.SCORE_MULT = main.Scorer.MULT_ADD
    main.Card.SCORE_XMULT = main.Scorer.MULT_MUL


# The shims must be installed before any test module builds its tests.
_install_card_shims()


def _shape_card_value(shape, scorer):
    """The card value for a shape: the shape group's card for that scorer."""
    return _group_card(main.match_group_for_shape(shape), scorer)


def _effect_card_value(effect, scorer):
    """The card value for an effect: the effect group's card for that scorer."""
    return _group_card(main.match_group_for_effect(effect), scorer)


class GameTestCase(unittest.TestCase):
    """A live Game plus the helpers every split test module shares."""

    def setUp(self):
        self.game = main.Game()
        self.game.title_screen = False  # skip the title screen in tests
        # A fresh Game draws the trial of the run it opens on — and on the
        # default difficulty that run plays one. A Slim pickings draw has
        # already shed two shop options by the time a test sees the game (see
        # Game._trim_shop_for_trial), which would leave the starting shop 13
        # items big 1 draw in 15. Switching the trial system off first is what
        # keeps it full (nothing trims a shop while trials are disabled), so
        # rebuilding the shop puts every test on the same 15-item one.
        self.game.trials_enabled = False  # no random trial in generic tests
        if self.game.current_trial == main.Trial.SLIM_PICKINGS:
            self.game.shop.refresh()
        self.game.run_active = False
        self.game.run_complete = False
        self.game.score_chips = 0
        self.game.score_mult = 1
        # Keep the global achievements file out of test runs: achievements are
        # persisted globally, so each test starts from a clean unlocked set.
        self._ach_tmp = tempfile.mkdtemp()
        self._old_ach_file = achievements.FILE_PATH
        achievements.FILE_PATH = os.path.join(self._ach_tmp, "achievements.json")
        achievements.reset()
        # The metagame (dice + run-start upgrades) is global too; keep it out
        # of test runs so no test inherits a leftover bonus.
        self._old_meta_file = metagame.FILE_PATH
        metagame.FILE_PATH = os.path.join(self._ach_tmp, "metagame.json")
        metagame.reset()
        # The collection (discovered cards/components/trials) is global too.
        self._old_collection_file = collection.FILE_PATH
        collection.FILE_PATH = os.path.join(self._ach_tmp, "collection.json")
        collection.reset()
        # A few tests here save the game (P), so point the save slots at the
        # throwaway folder as well: the suite must never write into a profile.
        self._old_saves_dir = save_system.SAVES_DIR
        save_system.SAVES_DIR = os.path.join(self._ach_tmp, "saves")


    def tearDown(self):
        save_system.SAVES_DIR = self._old_saves_dir
        achievements.FILE_PATH = self._old_ach_file
        achievements.reset()
        metagame.FILE_PATH = self._old_meta_file
        metagame.reset()
        collection.FILE_PATH = self._old_collection_file
        collection.reset()
        shutil.rmtree(self._ach_tmp, ignore_errors=True)


    def assertRolledMagnitude(self, magnitude, average):
        """A rolled magnitude is finite and written at its own precision.

        User request: "remove the cap on magnitudes and allow them to be
        negative." A roll is no longer bound to a floor or a cap — it may be
        negative and may be far above its average — so what a test can ask of
        one is what is still true of every roll: it is a real number, and it is
        rounded to the precision a magnitude of its size can mean (see
        magnitude_precision), so no arithmetic dust reaches a price, a
        description or a save.
        """
        self.assertTrue(math.isfinite(magnitude), magnitude)
        self.assertEqual(magnitude,
                         round(magnitude, main.magnitude_precision(average)),
                         magnitude)

    def _add_marble(self, position=(300, 300)):
        marble = main.Marble(*position)
        # A marble a test puts on the board starts worth the game's current
        # score, exactly as every marble a run releases starts worth the run's
        # base (the live score lives on the marble now — see Game.score_chips).
        marble.chips = self.game._base_chips
        marble.mult = self.game._base_mult
        self.game.marbles.append(marble)
        return marble


    def _out_of_marbles(self):
        """Empty the tray and the hole: the roll in flight is the run's last.

        A run is rolled once per MARBLE now (user request: "you roll again with
        another marble ... until the level is cleared or you run out of
        marbles"), so a test that wants a run to END on its current roll has to
        leave the player with nothing left to roll.
        """
        self.game.marbles_owned = []
        self.game.hole_marble = None


    def _start_run_base(self):
        """Start a run with no tokens in play; return the (chips, mult) it dealt.

        The chips and mult a run STARTS with are the game's to set (see
        reset_run), so a test that measures what a token or card ADDS to a run
        must not hard-code them: it reads the base from a run with nothing in
        play, then starts the real run and compares.
        """
        tokens, self.game.tokens = self.game.tokens, []
        self.game.reset_run()
        base = (self.game.score_chips, self.game.score_mult)
        self.game.tokens = tokens
        return base


    def _grid_pos(self, gx, gy):
        """A screen point inside the given grid cell, clear of the HUD's panels.

        The bar's furniture floats OVER the board now (user request: "Make each
        part of the top bar an overlay over the board instead of a separate
        section"), so a press under a panel belongs to the panel and never reaches
        the board (see Game.hud_panel_at). The cell itself is still the cell the
        caller asked for: this only picks the corner of it that no panel covers.
        """
        x0 = main.MARBLE_BOX_COORDS[0] + gx * main.GRID_SIZE
        y0 = main.MARBLE_BOX_COORDS[1] + gy * main.GRID_SIZE
        for dx, dy in ((5, 5), (5, 35), (35, 5), (35, 35)):
            pos = (x0 + dx, y0 + dy)
            if self.game.hud_panel_at(pos) is None:
                return pos
        return (x0 + 5, y0 + 5)


    def _item_pos(self, item):
        """A screen point on the board square the owned item stands on."""
        self.game.ensure_board_cells()
        cell = self.game.item_cell(item)
        self.assertIsNotNone(cell, f"{item!r} has no board square")
        return self._grid_pos(*cell)


    def _item_cell(self, item):
        """The board square the owned item stands on."""
        self.game.ensure_board_cells()
        return self.game.item_cell(item)

    def assert_discarded(self, item):
        """A USED item is DISCARDED, not destroyed: it is the player's, off the board.

        User request: "when tools are used, they should be DISCARDED, not
        destroyed. discarded means they go back into the deck and can be used
        again from there." So a discarded tool keeps its ownership, gives up its
        board square and is listed by the deck (see Game._to_deck / deck_items).
        """
        self.assertTrue(self.game.owns_item(item), f"{item!r} was destroyed")
        self.assertIsNone(self.game.item_cell(item),
                          f"{item!r} kept its board square")
        self.assertIn(item, self.game.deck_items(),
                      f"{item!r} is not in the deck")


    def _region_has_white(self, rect):
        """True when any pure-white pixel appears in the given screen region."""
        return any(self.game.screen.get_at((x, y))[:3] == main.WHITE
                   for x in range(rect.left, rect.right)
                   for y in range(rect.top, rect.bottom))

    def _pixel_hash(self, surface):
        """A short fingerprint of a surface's pixels.

        Art comparisons use this rather than the raw bytes: an ``assertEqual``
        on two ``pygame.image.tostring`` results prints the whole image into the
        failure report when it fails, which buries everything else.
        """
        return hashlib.sha1(pygame.image.tostring(surface, "RGB")).hexdigest()


    def _marble_box_title_region(self):
        """The bottom-left region of the board (marble box) where its title sits."""
        return pygame.Rect(main.MARBLE_BOX_COORDS[0] + 6,
                           main.MARBLE_BOX_COORDS[1] + main.MARBLE_BOX_COORDS[3] - 28,
                           220, 26)


    def _toolbox_title_region(self):
        """The top-left strip of the inventory (toolbox) where its title sits.

        The inventory is labelled the way the card and action areas are (see
        ui.draw_toolbox): the label sits just ABOVE the panel's top-left
        corner. The panel's own size follows the inventory (see Toolbox.rect),
        so the strip follows the rect the game is drawing rather than the
        full-size coords.
        """
        panel = self.game.toolbox.rect
        return pygame.Rect(panel.x + 6, panel.y - 20, panel.width, 20)


    def _run_quick_drop(self, effect):
        """Drop a marble onto a Quick block with the given effect and run physics.

        Returns (mult gained, the block) — a Quick block pays MULT at a rate of
        its own magnitude per px/s of the marble's speed. A marble is released
        above the block and the game is stepped until the block's trigger is used
        up, so the physics (forces, collisions, effect behavior) all play out for
        real.

        Trials are switched off for this game: a fresh Game DRAWS one (see
        _choose_trial), and a drawn Phantom would let the marble phase through
        the block (0 chips), Elephant double it, Vertigo pull it sideways — the
        outcome would then depend on where the global RNG stream happened to
        be, which any change that draws differently shifts.
        """
        game = main.Game()
        game.title_screen = False
        game.trials_enabled = False
        game.score_chips = 0
        game.score_mult = 0
        game.run_active = True
        block = main.Block(4, 5, shape=main.Shape.RECT, effect=effect, scorer=main.Scorer.QUICK)
        game.grid[(4, 5)] = block
        marble = main.Marble(main.MARBLE_BOX_COORDS[0] + 4 * main.GRID_SIZE + 20,
                             main.MARBLE_BOX_COORDS[1] + 2 * main.GRID_SIZE + 20)
        marble.velocity = np.array([0.0, 300.0])
        game.marbles.append(marble)
        for _ in range(60 * 5):
            game.update()
            if block.triggers_left == 0:
                break
        return game.score_mult, block


    def _pipe_drop(self, angle=0):
        """Drop a marble through a pipe's cavity; returns (chips, triggers_left).

        Runs real physics so the marble passes through the pipe's gap without
        touching the pillars. Trials are off (see _run_quick_drop): Vertigo's
        rolled gravity or Elephant's doubled marble would decide this drop.
        """
        game = main.Game()
        game.title_screen = False
        game.trials_enabled = False
        game.score_chips = 0
        game.run_active = True
        pipe = main.Block(4, 5, shape=main.Shape.PIPE, scorer=main.Scorer.CHIPS_ADD,
                          scorer_amount=30, angle=angle)
        game.grid[(4, 5)] = pipe
        if angle == 0:
            marble = main.Marble(main.MARBLE_BOX_COORDS[0] + 4 * main.GRID_SIZE + 20,
                                 main.MARBLE_BOX_COORDS[1] + 2 * main.GRID_SIZE + 20)
            marble.velocity = np.array([0.0, 200.0])
        else:
            # A 90-degree pipe has a horizontal gap at the cell's vertical
            # center: enter from the left and pass through it.
            marble = main.Marble(main.MARBLE_BOX_COORDS[0] + 4 * main.GRID_SIZE - 30,
                                 main.MARBLE_BOX_COORDS[1] + 5 * main.GRID_SIZE + 20)
            marble.velocity = np.array([200.0, 0.0])
        game.marbles.append(marble)
        for _ in range(60 * 4):
            game.update()
            if pipe.triggers_left == 0:
                break
        return game.score_chips, pipe.triggers_left


    def _drain_drop(self):
        """Drop a marble through a drain's funnel; returns (chips, triggers_left).

        Runs real physics so the marble falls down the funnel's middle without
        ever touching its curved walls. Trials are off (see _run_quick_drop).
        """
        game = main.Game()
        game.title_screen = False
        game.trials_enabled = False
        game.score_chips = 0
        game.run_active = True
        drain = main.Block(4, 5, shape=main.Shape.DRAIN, scorer=main.Scorer.CHIPS_ADD,
                           scorer_amount=30)
        game.grid[(4, 5)] = drain
        marble = main.Marble(main.MARBLE_BOX_COORDS[0] + 4 * main.GRID_SIZE + 20,
                             main.MARBLE_BOX_COORDS[1] + 2 * main.GRID_SIZE + 20)
        marble.velocity = np.array([0.0, 200.0])
        game.marbles.append(marble)
        for _ in range(60 * 4):
            game.update()
            if drain.triggers_left == 0:
                break
        return game.score_chips, drain.triggers_left


    def _trigger_random_block(self, roll):
        block = main.Block(0, 0, scorer=main.Scorer.RANDOM)
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game.run_active = True
        with mock.patch.object(self.game.run_rng, "random", return_value=roll):
            self.game._handle_block_contacts([block])
        return block


    def _trigger_lucky(self, rolls):
        """Trigger a Lucky block with the given draws (mult roll, then cash roll)."""
        block = main.Block(0, 0, scorer=main.Scorer.LUCKY)
        self.game.grid[(0, 0)] = block
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game.run_active = True
        with mock.patch.object(self.game.run_rng, "random", side_effect=rolls):
            self.game._handle_block_contacts([block])
        return block


    def _touch_block(self, block, random_value=0.9):
        """Touch a block once with the run's dice patched to a constant.

        The patch proves a pre-rolled outcome is being reused: if the block
        rolled now, this value would decide the reward instead. The dice are the
        run's own (see Game.run_rng), which is what rolls a random-output scorer.

        One marble flies through every touch: the score lives on the marble
        (see Game.score_chips), so reusing it is what lets a second touch add to
        what the first one earned, exactly as a single marble bouncing round
        the board does.
        """
        if not self.game.marbles:
            self._add_marble()
        marble = self.game.marbles[0]
        marble.collisions_this_tick = [block]
        self.game.run_active = True
        with mock.patch.object(self.game.run_rng, "random",
                               return_value=random_value):
            self.game._handle_block_contacts([block])


    def _touch_frontier(self, block, unlocked_cells):
        """Touch a Frontier block on a board with the given unlocked cells."""
        self.game.run_active = True
        self.game.score_mult = 1
        self.game.unlocked_cells = set(unlocked_cells)
        self.game._board_walls_dirty = True
        self.game.grid[(block.x, block.y)] = block
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        return block


    def _touch_cluster(self, block, filled_cells):
        """Place a Cluster block plus the given filled cells and touch it once."""
        self.game.run_active = True
        self.game.score_mult = 1
        self.game.grid[(block.x, block.y)] = block
        for cell in filled_cells:
            self.game.grid[cell] = main.Block(*cell, scorer=main.Scorer.NONE)
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        return block


    # --- The nine utility whole cards ---------------------------------------

    def _touch_blocks(self, blocks):
        """Fresh-touch each block in turn with one marble, in the given order."""
        self.game.run_active = True
        if not self.game.marbles:
            self._add_marble()
        marble = self.game.marbles[0]
        for block in blocks:
            self.game.grid[(block.x, block.y)] = block
            marble.collisions_this_tick = [block]
            self.game._handle_block_contacts([block])
        return marble


    # --- Unplayable cards: they only act while they are ON THE BOARD ---------

    def _seat_cards(self, *cards):
        """Deal board squares to whole cards so their effects APPLY.

        User request: "make the effects of unplayable cards only apply when they
        are on the board." A card waiting in the deck pays nothing now, so a test
        that hands `game.cards` a card and then reads its effect has to put it in
        the hand — which is what the run's draw does in the game (see
        Game._on_item_gained). No card: every card the player owns.
        """
        for card in (cards or self.game.cards):
            if self.game.item_cell(card) is None:
                self.game._on_item_gained(card)
        return cards


    # --- Procrastination: the run's second chance ---------------------------

    def _start_procrastination_run(self, own_card=True, cards=None):
        """Fly a one-column ladder run (Start -> scoring field -> Finish).

        The marble falls the whole height of the box through a no-hitbox field
        block and lands on the Finish block, so the run ends about half a second
        in — short enough that a rewind reaches back to its very first frame.
        Returns (marble, scoring block).

        ``cards`` replaces the card area outright, for the tests that need more
        than one copy of the card (a second Procrastination, or a Blueprint
        copying the first); otherwise ``own_card`` puts one copy in the area.
        """
        self.game.grid.clear()
        self.game.grid[(5, 1)] = main.Block(5, 1, scorer=main.Scorer.START)
        self.game.grid[(5, 5)] = main.Block(
            5, 5, shape=main.Shape.NONE, scorer=main.Scorer.CHIPS_ADD,
            scorer_amount=10)
        self.game.grid[(5, 9)] = main.Block(5, 9, scorer=main.Scorer.FINISH)
        if cards is not None:
            self.game.cards = list(cards)
        elif own_card:
            self.game.cards = [main.CardItem(main.Card.PROCRASTINATION, 46)]
        # A card is only on the BOARD while it is drawn from the deck, so the
        # cards a test is about are dealt squares here (see Game._card_live).
        self._seat_cards()
        self.game.reset_run()
        # The run's LAST roll: a run is rolled once per marble now, so a test
        # that wants the run to END when this marble comes home has to leave the
        # player nothing to roll (see Game._end_roll).
        self._out_of_marbles()
        return self.game.marbles[0], self.game.grid[(5, 5)]


    # --- Essence: cash every run, a slot gone, tokens when sold --------------

    def _card_fillers(self, count):
        """Distinct whole cards to fill the card area with."""
        values = [main.Card.SHOWMAN, main.Card.GARDEN, main.Card.COUPON,
                  main.Card.MARKET, main.Card.MINESHAFT]
        return [main.CardItem(value, 30) for value in values[:count]]


    # --- Concert: +1 trigger for the blocks with a shape, effect and scorer --

    def _concert_block(self, shape=main.Shape.PIPE, effects=(main.Effect.BOUNCY,),
                       scorer=main.Scorer.CHIPS_ADD, x=1, y=1):
        """A block on the board built from the given parts (Concert's rule is
        about exactly these three)."""
        block = main.Block(x, y, shape=shape, scorer=scorer, scorer_amount=30,
                           effects=list(effects))
        self.game.grid[(x, y)] = block
        return block


    # --- Shop offers: placing one particular kind on the shelf --------------

    def _place_shop_offer(self, kind, cell=1, predicate=None):
        """Put an offer of ``kind`` on the shelf's item row and return it.

        The shelf deals STRUCTURES now (see Shop._random_offer), while the goods
        themselves come out of packs, so a test that needs ONE particular kind
        must place one — drawn by the same roller a pack uses — rather than
        hunt a rolled shelf for it: hunting made those tests pass or fail on the
        roll. ``predicate`` narrows it
        further (a portal block, say, is bought as a pair).
        """
        source = _SHOP_OFFER_SOURCES[kind]
        offer = None
        for _ in range(main.OFFER_DUPLICATE_TRIES):
            offer = self.game.shop._offer_of(source, cell, main.SHOP_ITEM_ROW)
            # A run role sold as a part comes back as a ready-made block (see
            # Shop._scorer_offer), so a scorer request re-rolls until it is
            # really a scorer.
            if getattr(offer, "kind", None) == kind and (
                    predicate is None or predicate(offer)):
                break
        self.game.shop.items = [i for i in self.game.shop.items
                                if (i.col, i.row) != (cell, main.SHOP_ITEM_ROW)]
        self.game.shop.items.append(offer)
        return offer


    def _click(self, pos, mod=0):
        """Click the play screen at ``pos``; ``mod`` is the keyboard modifier mask."""
        self._click_button(pos, 1, mod)


    def _stock_shelf(self, structures=3, packs=0):
        """Put offers on the shop's shelf by hand.

        The shelf deals NOTHING now (user request: "add structures as part of
        the level. remove the remaining shop items"): structures belong to the
        LEVEL, and the packs that used to be generated each run are gone. A test
        that still exercises the shelf's own machinery -- buying, holding,
        hovering an offer -- stocks it here with the same rollers a shelf used.
        """
        used = set()
        for index in range(structures):
            self.game.shop.items.append(
                self.game.shop._random_offer(
                    col=1 + index, row=main.SHOP_ITEM_ROW, used=used))
        for index in range(packs):
            self.game.shop.items.append(
                self.game.shop._roll_pack(main.Pack.SHAPE, main.Pack.NORMAL,
                                          col=main.SHOP_PACK_COL + index,
                                          row=main.SHOP_PACK_ROW))
        return self.game.shop.items

    def _buy_pack(self, pack):
        """Buy a pack from its offer and open it, the way a player does.

        Buying hands over the pack ITEM (user request: "make packs a type of
        item that open when the player selects one and presses 's'"), so opening
        is its own step: this is the two clicks a test means by "buying a pack".
        """
        self.game._buy_shop_item(pack)
        if self.game.owns_item(pack):
            self.game._open_owned_pack(pack)
        return pack


    def _right_click(self, pos):
        """Right-click the play screen at ``pos`` — the shop's BUY click."""
        self._click_button(pos, 3)


    def _middle_click(self, pos):
        """Middle-click the play screen at ``pos`` — the Hoard card's hold click."""
        self._click_button(pos, 2)


    def _click_button(self, pos, button, mod=0):
        """Click the play screen at ``pos`` with the given mouse button."""
        event = mock.Mock()
        event.type = main.pygame.MOUSEBUTTONDOWN
        event.button = button
        # A real click always carries its position and a mod mask (0 for a plain
        # click); the deck overlay's pick reads the position, and the inventory
        # reads the mask for its ctrl/shift-click discard picks.
        event.pos = pos
        event.mod = mod
        with mock.patch("main.pygame.mouse.get_pos", return_value=pos), \
             mock.patch("main.pygame.event.get", return_value=[event]):
            self.game.handle_events()


    def _release(self, pos, button=1):
        """Let the mouse go at ``pos``: the up half of a click.

        A press alone leaves the game with the button still down (``drawing``
        stays on), which a real click never does — anything that clicks twice in
        a row calls this in between.
        """
        event = mock.Mock()
        event.type = main.pygame.MOUSEBUTTONUP
        event.button = button
        event.pos = pos
        event.mod = 0
        with mock.patch("main.pygame.mouse.get_pos", return_value=pos), \
             mock.patch("main.pygame.event.get", return_value=[event]):
            self.game.handle_events()


    def _press(self, key):
        event = mock.Mock()
        event.type = main.pygame.KEYDOWN
        event.key = key
        with mock.patch("main.pygame.mouse.get_pos", return_value=(0, 0)), \
             mock.patch("main.pygame.event.get", return_value=[event]):
            self.game.handle_events()


    def _roll(self):
        """Roll the way the game asks for it: a marble dragged into the hole.

        User request: "Make the player actually need to select and drag a marble
        into the hole for the roll to start." Loading the hole is therefore part
        of pressing T, not something T does for itself (see Game.start_roll); a
        test that wants a roll goes through this.
        """
        self.game._load_hole_marble(0)
        self.game.sync_marble_column()
        return self.game.start_roll()


    def _play_run(self, score):
        """Simulate one complete marble run with the given total score, then continue."""
        self.game.marbles = []
        marble = self._add_marble()
        marble.finished = True
        self.game.run_active = True
        self.game.run_complete = False
        self.game.score_chips = score
        self.game.score_mult = 1
        # An ideal run time so a large score_chips produces a high total score
        # (the time factor's modulator makes a zero-time run score 0 on time).
        self.game.run_time = main.TIME_IDEAL
        self.game._handle_block_contacts([])
        self.game._continue_run()  # the player clicks CONTINUE to move on


    def _assert_waves_are_distinct(self, ids, wave, name):
        """Every id's waveform is audible, unclipped, and unlike every other."""
        shapes = {}
        for i in ids:
            samples = wave(i)
            self.assertGreater(len(samples), 0)
            peak = float(np.max(np.abs(samples)))
            self.assertGreater(peak, 0.05, f"{name} {i} is silent")
            self.assertLessEqual(peak, 1.0, f"{name} {i} clips")
            shapes[i] = samples / peak  # compare SHAPE, not loudness
        for a, b in itertools.combinations(ids, 2):
            n = min(len(shapes[a]), len(shapes[b]))
            diff = float(np.max(np.abs(shapes[a][:n] - shapes[b][:n])))
            self.assertGreater(diff, 0.2,
                               f"{name} {a} and {b} sound too alike")


    def _new_shapes(self):
        # COMMENTED OUT with the shape itself (user request: "comment out the
        # cradle shape"): main.Shape.CRADLE was the last entry here.
        return (main.Shape.SPIKE, main.Shape.PLATFORM, main.Shape.CORNER,
                main.Shape.PEG, main.Shape.SAWTOOTH)


    def _new_effects(self):
        return (main.Effect.REPULSOR, main.Effect.CONVEYOR, main.Effect.ZIPPER,
                main.Effect.PHASE, main.Effect.SPLITTER, main.Effect.GONDOLA,
                main.Effect.WASTEFUL, main.Effect.MIME, main.Effect.YEETUS)


    # COMMENTED OUT with the conditions: assigning a condition + scorer in the
    # toolbox and pressing S built a card. Cards are whole now, so there is
    # nothing to build (see main.Game's commented-out _build_card).
    #
    # def _assign_and_build(self, condition, scorer):
    #     """Assign a condition + scorer in the toolbox and press S (build)."""
    #     self.game.toolbox.items.clear()
    #     self.game.toolbox.add(condition)
    #     self.game.toolbox.add(scorer)
    #     self.game._select_toolbox_component(condition)
    #     self.game._select_toolbox_component(scorer)
    #     self.game._build_card()


    def _card_fire(self, block, marble=None):
        """Simulate a fresh marble collision with a block (collision cards fire)."""
        for m in self.game.marbles:
            m.collisions_last_tick = []
            m.collisions_this_tick = []
        if marble is None:
            marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game.run_active = True
        self.game._handle_block_contacts([block])
        return marble


    def _component_count(self):
        """How many shape/effect/scorer components the toolbox holds.

        Parts rewards land as toolbox components, so this is the count a Parts
        test reads (blocks and card items are ignored).
        """
        kinds = (main.Component.SHAPE, main.Component.EFFECT, main.Component.SCORER)
        return len([i for i in self.game.toolbox.items
                    if getattr(i, "kind", None) in kinds])

    def _complete_run(self, score, cleared=True):
        """Finish a level with the given score, clearing it or not.

        A level is won by defeating its enemies — or by its score reaching the
        level's required score (see Game.score_beats_target) — and getting every
        marble to the Finish (see components.LEVELS), so ``cleared`` is what
        decides the result: a run that "fails" leaves an enemy standing AND a
        target the score cannot reach. ``score`` sets what the run's total is
        worth (cash, the fire).
        """
        self.game.marbles = []
        marble = self._add_marble()
        marble.finished = True
        self.game.run_active = True
        self.game.run_complete = False
        self.game.score_chips = score
        self.game.score_mult = 1
        if cleared:
            # A level is cleared by beating its enemies, so the winning run
            # kills them before its marble comes home.
            for enemy in self.game.live_enemies():
                self.game._defeat_enemy(enemy)
        else:
            # A failing run is one that leaves a foe standing, which is a DEBT
            # the level is still owed (see Game.enemies_owed): a stray enemy on a
            # level that owes no kill would not fail the run. The target goes out
            # of reach too, or the score alone would clear the level anyway.
            self.game.level_enemies_required = self.game.enemies_defeated + 1
            block = main.Enemy(1, 1)
            self.game.grid[(1, 1)] = block
            self.addCleanup(lambda: self.game.grid.pop((1, 1), None))
            self.game.required_score = max(int(self.game.required_score),
                                           int(score) ** 2 + 1)
        # A run is rolled once per MARBLE: "failing" it means running out of
        # marbles with an enemy still owed (user request: "until the level is
        # cleared or you run out of marbles"). A run that still has a marble in
        # the tray simply rolls again (see Game._end_roll).
        self._out_of_marbles()
        self.game._handle_block_contacts([])


    # --- A placed block's price is the price it was placed with ------------

    def _place_priced_block(self, gx, gy, price):
        """Place a toolbox block bought for ``price`` on the grid, for real."""
        self.game.toolbox.items.clear()
        item = main.BlockItem(0, 0, main.Shape.PIPE, main.Effect.NONE,
                              main.Scorer.CHIPS_ADD, 30, price, "Pipe +Chips")
        self.game.toolbox.add(item)
        self.game._equip_block(item)
        self._click(self._grid_pos(gx, gy))
        # A real click ends with MOUSEBUTTONUP (which clears `drawing`); the
        # test helper only sends the press, so release it by hand or the next
        # click would place again instead of selecting.
        self.game.drawing = False
        return self.game.grid[(gx, gy)]
