"""The measured whole cards: the fourteen classic cards, plus Fountain and
Intangible.

Each named CONDITION the card system was built around is one whole card again
(user request: "add back the named conditions you commented out, as
unsplittable cards"), so the trigger and the payoff live in the card: nothing is
composed, nothing splits, and nothing is rolled — a Joker always pays +4 mult.
The Fountain (user request: "add a card, fountain, that gives +0.25 xmult for
each time a marble consecutively touches 3 different blocks with each one in the
pipe group") and the Intangible (user request: "add a card, 'intangible', which
gives +0.5 mult for each second a marble is inside a block and +15 mult for
each second the marble is inside a locked board unit") are the two cards in that
table which never were named conditions: they are measured exactly the same way,
so they play through the same machinery.

The payoffs are the canonical (condition x scorer) pairings the named conditions
came from, on the magnitude model every card used then: one unit is
+30 chips / +4 mult / +0.25 xMult, scaled by the card's ratio (see
components.Card.NAMED). So Joker ratio 1.0 is +4 mult, Pillar 0.25 is +1 mult a
column block, Plane 0.5 is +15 chips an air second, Banker 1/30 is +1 chip per
$10, Ripped Card 4.0 is +120 chips, Island 2.0 is +0.5 xMult a group, Fountain
1.0 is +0.25 xMult a pipe streak, and Intangible ratio 3.75 is +15 mult a block
second with the locked-unit rate (0.5 mult a second) as its own magnitude.

Where each card fires: the start of a run (cards.apply_cards, called by
reset_run), the end of it (cards.apply_cards_on_finish, called by the run's
finish path), or each fragile break (cards.on_fragile_broken).
"""

import collections

from tests.game_test_case import *


def _own(*values):
    """Card items for the given whole cards, at their catalog prices."""
    return [main.CardItem(value, main.Card.PRICES[value]) for value in values]


class NamedCardCatalogueTests(GameTestCase):
    """The measured cards exist, priced, tiered, drawn and unsplittable."""

    def test_the_measured_cards_are_whole_cards(self):
        names = [main.Card.name(value) for value in components.NAMED_CARD_ORDER]
        self.assertEqual(names,
                         ["Plane", "Pillar",
                          "Banker", "Wrecking Ball", "Skater", "Glitch",
                          "Ripped Card", "Cozy", "Painting", "Synthesizer",
                          "Island", "Fountain", "Intangible",
                          "Stencil", "Claustrophobia",
                          "Matrix", "Trash Can", "Attrition", "Connoisseur"])
        for value in components.NAMED_CARD_ORDER:
            with self.subTest(card=main.Card.name(value)):
                # A whole card: in the catalogue (so the shop offers it and the
                # codex lists it), with no group and no scorer half — there is
                # nothing to split it into and nothing to roll.
                self.assertIn(value, main.Card.ORDER)
                self.assertIsNone(components.match_group_card_meta(value))
                self.assertIsNone(components.card_scorer(value))
                self.assertNotIn(value, components.match_group_card_values())
                self.assertTrue(main.Card.description(value))
                self.assertTrue(main.Card.comment(value))
                self.assertEqual(main.Card.PRICES[value],
                                 main.card_price_for(value))

    def test_each_card_fires_in_its_own_phase(self):
        phases = {main.Card.name(value): components.named_card_phase(value)
                  for value in components.NAMED_CARD_ORDER}
        starts = {name for name, phase in phases.items() if phase == "start"}
        ends = {name for name, phase in phases.items() if phase == "end"}
        self.assertEqual(starts, {"Pillar", "Banker", "Glitch",
                                  "Ripped Card", "Cozy", "Painting",
                                  "Synthesizer", "Claustrophobia"})
        # Every xMult card is here: an xMult an unplayable card gives applies at
        # the end of the run (user request: "make all unplayable cards that give
        # xmult apply their xmult at the end of the run"), which puts Stencil and
        # Connoisseur beside Skater, Fountain and Island.
        self.assertEqual(ends, {"Plane", "Skater",
                                "Fountain", "Island", "Intangible", "Matrix",
                                "Trash Can", "Attrition", "Stencil",
                                "Connoisseur"})
        self.assertEqual([name for name, phase in phases.items()
                          if phase == "fragile"], ["Wrecking Ball"])
        # A card that is not named has no start/end/fragile phase at all: the
        # match-group cards fire on a collision and the utility cards are
        # passives.
        for value in (main.Card.ERR_404, main.Card.COUPON,
                      main.Card.GARDEN):
            self.assertIsNone(components.named_card_phase(value))
        self.assertIsNone(components.named_card_meta(
            components.match_group_card_values()[0]))

    def test_every_xmult_card_applies_at_the_end_of_the_run(self):
        # User request: "make all unplayable cards that give xmult apply their
        # xmult at the end of the run": every measured card whose payoff is an
        # xMult fires in the END phase, and its line says so.
        xmult_cards = [value for value in components.NAMED_CARD_ORDER
                       if components.named_card_meta(value)[1]
                       == main.Scorer.MULT_MUL]
        self.assertEqual({main.Card.name(value) for value in xmult_cards},
                         {"Skater", "Island", "Fountain", "Stencil",
                          "Connoisseur"})
        for value in xmult_cards:
            with self.subTest(card=main.Card.name(value)):
                self.assertEqual(components.named_card_phase(value), "end")
                self.assertIn("at the end of the level",
                              main.Card.description(value))

    def test_the_payoffs_are_the_canonical_pairings(self):
        # (phase, scorer, ratio, measure) per card — the named condition each
        # one came from, whose canonical scorer reproduces the classic card.
        # Fountain never was a named condition, so its row is the one card here
        # whose ratio (1.0) was chosen rather than inherited: 1.0 x the standard
        # +0.25 xMult base is the +0.25 the card asks for.
        expected = {
            "Joker": ("start", main.Scorer.MULT_ADD, 1.0, "start"),
            # The five rates that changed with the balance pass are stated from
            # their magnitudes, so the test reads the same numbers: Pillar +2 a
            # column block, Banker +0.3 chips a dollar held, Wrecking Ball +10
            # a break, Painting +0.7 chips a dollar of board and Intangible +15
            # mult a block second.
            "Plane": ("end", main.Scorer.CHIPS_ADD, 0.5, "air_time"),
            "Pillar": ("start", main.Scorer.MULT_ADD,
                       main.MAGNITUDES.PILLAR_MULT
                       / main.MAGNITUDES.MULT_PER_UNIT, "fullest_column"),
            "Banker": ("start", main.Scorer.CHIPS_ADD,
                       main.MAGNITUDES.BANKER_CHIPS
                       / main.MAGNITUDES.CHIPS_PER_UNIT, "cash_held"),
            "Wrecking Ball": ("fragile", main.Scorer.MULT_ADD,
                              main.MAGNITUDES.WRECKING_BALL_MULT
                              / main.MAGNITUDES.MULT_PER_UNIT,
                              "fragile_breaks"),
            "Skater": ("end", main.Scorer.MULT_MUL, 0.8, "slippery"),
            "Glitch": ("start", main.Scorer.MULT_ADD, 1.0, "random"),
            "Ripped Card": ("start", main.Scorer.CHIPS_ADD, 4.0, "few_blocks"),
            "Cozy": ("start", main.Scorer.CHIPS_ADD, 3.0, "cozy"),
            "Painting": ("start", main.Scorer.CHIPS_ADD,
                         main.MAGNITUDES.PAINTING_CHIPS
                         / main.MAGNITUDES.CHIPS_PER_UNIT, "painting"),
            "Synthesizer": ("start", main.Scorer.MULT_ADD, 0.75, "synthesizer"),
            "Island": ("end", main.Scorer.MULT_MUL, 0.5, "island"),
            "Fountain": ("end", main.Scorer.MULT_MUL, 1.0, "pipe_streak"),
            "Intangible": ("end", main.Scorer.MULT_ADD,
                           main.MAGNITUDES.INTANGIBLE_MULT
                           / main.MAGNITUDES.MULT_PER_UNIT, "inside_time"),
            "Stencil": ("end", main.Scorer.MULT_MUL, 4.0, "stencil_slots"),
            "Claustrophobia": ("start", main.Scorer.MULT_ADD, 3.0 / 4.0,
                               "plain_rects"),
            "Matrix": ("end", main.Scorer.CHIPS_ADD, 1.5,
                       "inside_locked_no_phase"),
            # Trash Can's ratio is its chip magnitude over the standard +30
            # chip unit (see MAGNITUDES.TRASH_CAN_CHIPS).
            "Trash Can": ("end", main.Scorer.CHIPS_ADD,
                          main.MAGNITUDES.TRASH_CAN_CHIPS
                          / main.MAGNITUDES.CHIPS_PER_UNIT, "items_discarded"),
            # The two measured cards that reach the MARBLES: Attrition pays its
            # mult magnitude over the standard +4 mult unit, and Connoisseur its
            # xMult magnitude over the standard +0.25 xMult unit.
            "Attrition": ("end", main.Scorer.MULT_ADD,
                          main.MAGNITUDES.ATTRITION_MULT
                          / main.MAGNITUDES.MULT_PER_UNIT, "marbles_spent"),
            "Connoisseur": ("end", main.Scorer.MULT_MUL,
                            main.MAGNITUDES.CONNOISSEUR_XMULT
                            / main.MAGNITUDES.XMULT_PER_UNIT, "marble_rarities"),
        }
        for value in components.NAMED_CARD_ORDER:
            meta = components.named_card_meta(value)
            self.assertEqual(meta, expected[main.Card.name(value)],
                             main.Card.name(value))

    def test_the_tiers_follow_the_prices(self):
        priced = sorted((main.Card.PRICES[value], value)
                        for value in components.NAMED_CARD_ORDER)
        tiers = collections.Counter()
        for price, value in priced:
            tier = main.Card.rarity(value)
            tiers[tier] += 1
            if price <= 28:
                self.assertEqual(tier, components.Rarity.COMMON,
                                 main.Card.name(value))
            elif price <= 38:
                self.assertEqual(tier, components.Rarity.UNUSUAL,
                                 main.Card.name(value))
            elif price <= 44:
                self.assertEqual(tier, components.Rarity.RARE,
                                 main.Card.name(value))
            elif price <= 47:
                self.assertEqual(tier, components.Rarity.EPIC,
                                 main.Card.name(value))
            else:
                self.assertEqual(tier, components.Rarity.LEGENDARY,
                                 main.Card.name(value))
        # Eleven cheap measured cards and the dear ones: every one of the
        # cheap cards is a Common or an Unusual. The measured cards' first dear
        # tier arrives later: Stencil ($46) is Epic and Claustrophobia ($40) is
        # the one Rare. (Explorer is not measured any more — it pays mid-roll
        # — and neither is Astronaut, which checks every 0.1s, Swashbuckler,
        # whose fraction is its magnitude now, nor Joker, whose height bonus is
        # a rule the board reads: the nineteen that are divide eleven Common to
        # five Unusual, one Rare and one Epic.)
        self.assertEqual(tiers[components.Rarity.COMMON], 11)
        self.assertEqual(tiers[components.Rarity.UNUSUAL], 5)
        self.assertEqual(tiers[components.Rarity.RARE], 1)
        self.assertEqual({main.Card.rarity(v) for v in
                          (main.Card.EXPLORER, main.Card.SKATER,
                           main.Card.ISLAND, main.Card.FOUNTAIN)},
                         {components.Rarity.UNUSUAL})
        self.assertEqual(main.Card.rarity_name(main.Card.SWASHBUCKLER), "Rare")
        self.assertEqual(main.Card.rarity_name(main.Card.STENCIL), "Epic")

    def test_every_measured_card_has_icon_art(self):
        # The card face draws the named condition's own art (the jester's hat,
        # the column, ...), so no card here falls back to a letter and no two of
        # them wear the same picture.
        drawings = set()
        for value in components.NAMED_CARD_ORDER:
            art = main.ui._whole_card_art(value)
            self.assertGreater(art.get_bounding_rect().width, 0,
                               main.Card.name(value))
            drawings.add(pygame.image.tobytes(art, "RGBA"))
        self.assertEqual(len(drawings), 19)

class TrashCanTests(GameTestCase):
    """The Trash Can: +20 chips at the end of the run per item discarded this run.

    User request: "add a card, 'trash can': +20 chips for each item discarded
    this run", and "make sure ALL numbers are encoded as magnitudes": the card's
    chips a unit live in MAGNITUDES.TRASH_CAN_CHIPS, and the run's count is the
    one Game._discard_to_deck keeps.
    """

    def _finish(self, *values):
        self.game.cards = _own(*values)
        self._seat_cards()
        self.game._apply_cards_on_finish()
        self.game._flush_run_xmult()

    def test_the_card_pays_its_magnitude_per_item_discarded(self):
        per_item = int(main.MAGNITUDES.CHIPS_PER_UNIT
                       * main.MAGNITUDES.CARD_RATIOS[main.Card.TRASH_CAN] + 0.5)
        self.assertEqual(per_item, main.MAGNITUDES.TRASH_CAN_CHIPS)
        self.game.score_chips = 10
        self.game.discarded_items_run = 3

        self._finish(main.Card.TRASH_CAN)

        self.assertEqual(self.game.score_chips, 10 + 3 * per_item)

    def test_an_empty_bin_pays_nothing(self):
        self.game.score_chips = 10
        self.game.discarded_items_run = 0

        self._finish(main.Card.TRASH_CAN)

        self.assertEqual(self.game.score_chips, 10)

    def test_the_bin_counts_what_the_run_discarded(self):
        # A discard returns the item to the deck; a destruction does not count.
        lantern = main.ActionItem(main.Action.LANTERN,
                                  main.Action.PRICES[main.Action.LANTERN])
        self.game._adopt_action(lantern)
        first = main.Component.effect_component(main.Effect.BOUNCY)
        self.game.toolbox.add(first)
        card = main.CardItem(main.Card.JOKER,
                             main.Card.PRICES[main.Card.JOKER])
        self.game.cards.append(card)
        self.game._to_deck(card)
        self.assertEqual(self.game.discarded_items_run, 0)

        self.assertTrue(self.game._discard_item(first))
        self.assertEqual(self.game.discarded_items_run, 0,
                         "a destroyed item was counted as discarded")

        self.game.selection = [lantern]
        self.game._refresh_actor()
        self.assertTrue(self.game._apply_action())

        self.assertIn(lantern, self.game.deck_items())
        self.assertEqual(self.game.discarded_items_run, 1)

    def test_a_fresh_run_starts_with_an_empty_bin(self):
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.discarded_items_run = 5

        self.assertTrue(self.game.reset_run(False))

        self.assertEqual(self.game.discarded_items_run, 0)

    def test_the_description_states_the_magnitude(self):
        text = main.Card.description(main.Card.TRASH_CAN)
        self.assertIn(str(main.MAGNITUDES.TRASH_CAN_CHIPS), text)
        self.assertIn("discarded", text)

    def test_the_shop_pool_holds_the_named_cards(self):
        pool = main.card_offer_entries()
        for value in components.NAMED_CARD_ORDER:
            self.assertIn(value, pool)
        random.seed(20240925)
        seen = {main.random_card_option_value() for _ in range(4000)}
        self.assertTrue(seen & set(components.NAMED_CARD_ORDER))

    def test_the_codex_lists_a_named_card(self):
        # A named card is a codex entry like any other card: undiscovered it
        # shows as ???, and discovering it puts its real name on the entry.
        entries = {entry[1]: entry for entry in self.game._collection_entries()
                   if entry[0] == "card"}
        for value in components.NAMED_CARD_ORDER:
            self.assertIn(value, entries)
            self.assertEqual(entries[value][2], "???")
        collection.discover_card(main.Card.JOKER)
        entries = {entry[1]: entry for entry in self.game._collection_entries()
                   if entry[0] == "card"}
        self.assertEqual(entries[main.Card.JOKER][2], "Joker")


class NamedCardStartTests(GameTestCase):
    """The eight cards that fire at the start of a run.

    Joker is not one of them any more: it raises the height bonus every block
    gets per row above the Start rather than paying a run-scoped total (user
    request: "make the 'joker' card have the 'legendary' rarity and make it
    increase the buff per row above the start block that blocks get (which
    starts at 0.04) by 0.02"), so it is tested in test_height.JokerHeightTests.
    """

    def _start(self, *values):
        """Own ``values`` and fire the start-of-run cards."""
        self.game.cards = _own(*values)
        self._seat_cards()
        self.game._apply_cards()

    def test_the_banker_pays_its_rate_per_dollar_held(self):
        # User request: "Banker: 0.3 chips per $1 held, where 0.3 is its
        # magnitude." $555 x 0.3 = 166.5 chips — the rate is a FRACTION of a
        # chip, so the total is rounded rather than the rate (see
        # Game._apply_named_card).
        self.assertEqual(main.MAGNITUDES.BANKER_CHIPS, 0.3)
        self.game.score_chips = 1
        self.game.cash = 555
        self._start(main.Card.BANKER)
        self.assertEqual(self.game.score_chips, 1 + 166.5)
        # No cash at all is nothing — no chips, no particle.
        self.game.cards = _own(main.Card.BANKER)
        self._seat_cards()
        self.game.score_chips = 1
        self.game.cash = 0
        self.game.score_particles.clear()
        self.game._apply_cards()
        self.assertEqual(self.game.score_chips, 1)
        self.assertEqual(len(self.game.score_particles), 0)

    def test_the_pillar_pays_two_mult_a_fullest_column_block(self):
        # User request: "Pillar: +2 mult instead of +1".
        self.game.grid = {}
        for gy in range(3):
            self.game.grid[(3, gy)] = main.Block(3, gy)
        self.game.grid[(4, 0)] = main.Block(4, 0)
        self.game.score_mult = 1
        self._start(main.Card.PILLAR)
        self.assertEqual(self.game.score_mult, 1 + 2 * 3)
        # An empty board measures 0 columns: nothing to pay.
        self.game.grid = {}
        self.game.score_mult = 1
        self.game.score_particles.clear()
        self._start(main.Card.PILLAR)
        self.assertEqual(self.game.score_mult, 1)
        self.assertEqual(len(self.game.score_particles), 0)

    def test_the_glitch_pays_a_random_zero_to_twenty_four_mult(self):
        self.game.score_mult = 1
        self._start(main.Card.GLITCH)
        gained = self.game.score_mult - 1
        self.assertGreaterEqual(gained, 0)
        self.assertLessEqual(gained, 24)  # 6 units x the +4 base
        self.assertEqual(len(self.game.score_particles), 1)

    def test_the_glitch_pays_the_same_amount_when_the_run_replays(self):
        # The roll comes from the run's own RNG (Game.run_rng), so a replayed
        # run pays what it paid before instead of rerolling until it lands high.
        paid = []
        for _ in range(2):
            self.game.run_rng.seed(self.game.run_seed)
            self.game.score_mult = 1
            self._start(main.Card.GLITCH)
            paid.append(self.game.score_mult)
        self.assertEqual(paid[0], paid[1])

    def test_the_ripped_card_pays_120_chips_on_a_small_board(self):
        self.game.grid = {}
        for gx in range(5):
            self.game.grid[(gx, 0)] = main.Block(gx, 0)
        self.game.score_chips = 1
        self._start(main.Card.RIPPED_CARD)
        self.assertEqual(self.game.score_chips, 1 + 120)
        self.assertEqual(len(self.game.score_particles), 1)

    def test_the_ripped_card_pays_nothing_on_a_big_board(self):
        self.game.grid = {}
        for gx in range(6):
            self.game.grid[(gx, 0)] = main.Block(gx, 0)
        self.game.score_chips = 1
        self.game.score_particles.clear()
        self._start(main.Card.RIPPED_CARD)
        self.assertEqual(self.game.score_chips, 1)
        self.assertEqual(len(self.game.score_particles), 0)

    def test_the_ripped_card_counts_only_the_players_blocks(self):
        # User request: "make sure ripped card does what it says it does: if
        # there are 5 blocks on the board, it should give 120 chips." The two
        # role blocks, the level's props and its enemies are not the player's
        # build, so a board of 5 player blocks plus them still pays.
        self.game.grid = {
            (0, 0): main.Block(0, 0, scorer=main.Scorer.START),
            (1, 0): main.Block(1, 0, scorer=main.Scorer.FINISH),
        }
        prop = main.Block(2, 0)
        prop.is_level_prop = True
        self.game.grid[(2, 0)] = prop
        for gx in range(5):
            self.game.grid[(gx, 2)] = main.Block(gx, 2)
        self.game.score_chips = 1
        self.game.score_particles.clear()
        self._start(main.Card.RIPPED_CARD)
        self.assertEqual(self.game.score_chips, 1 + 120)
        self.assertEqual(len(self.game.score_particles), 1)
        # A sixth player block flips the gate off.
        self.game.grid[(5, 2)] = main.Block(5, 2)
        self.game.score_chips = 1
        self.game.score_particles.clear()
        self._start(main.Card.RIPPED_CARD)
        self.assertEqual(self.game.score_chips, 1)
        self.assertEqual(len(self.game.score_particles), 0)

    def test_the_cozy_card_pays_90_chips_while_the_board_is_small(self):
        self.assertIn("30 or fewer board units",
                      main.Card.description(main.Card.COZY))
        self.game.unlocked_cells = {(x, y) for x in range(6) for y in range(5)}
        self.assertEqual(len(self.game.unlocked_cells), 30)
        self.game.score_chips = 1
        self._start(main.Card.COZY)
        self.assertEqual(self.game.score_chips, 1 + 90)
        # One more unlocked unit than the gate allows: no payout at all.
        self.game.unlocked_cells = (self.game.unlocked_cells | {(6, 0)})
        self.assertEqual(len(self.game.unlocked_cells), 31)
        self.game.score_chips = 1
        self.game.score_particles.clear()
        self._start(main.Card.COZY)
        self.assertEqual(self.game.score_chips, 1)
        self.assertEqual(len(self.game.score_particles), 0)

    def test_the_painting_pays_its_rate_a_dollar_of_board_value(self):
        # User request: "make the painting card give 0.7 chips per 1$ of board
        # sell value instead of 3". $100 of board sell value x 0.7 = 70 chips.
        self.assertEqual(main.MAGNITUDES.PAINTING_CHIPS, 0.7)
        self.game.grid = {}
        for gx, price in ((0, 60), (1, 40)):
            block = main.Block(gx, 0)
            block.resale_price = price
            self.game.grid[(gx, 0)] = block
        self.assertEqual(main.cards.board_sell_total(self.game), 100)
        self.game.score_chips = 1
        self._start(main.Card.PAINTING)
        self.assertEqual(self.game.score_chips, 1 + 0.7 * 100)

    def test_the_synthesizer_pays_three_mult_a_card(self):
        self.game.cards = _own(main.Card.SYNTHESIZER)
        self._seat_cards()
        self.game.score_mult = 1
        self.game._apply_cards()
        self.assertEqual(self.game.score_mult, 1 + 3)   # one card: itself
        # The measure is the card area, so with two Synthesizers BOTH count the
        # other (each pays for both cards) — the card rewards a full area.
        self.game.cards = _own(main.Card.SYNTHESIZER, main.Card.SYNTHESIZER)
        self._seat_cards()
        self.game.score_mult = 1
        self.game._apply_cards()
        self.assertEqual(self.game.score_mult, 1 + 3 * 2 * 2)





class NamedCardEndTests(GameTestCase):
    """The cards whose measure is only final once the run is over."""

    def _finish(self, *values):
        """Own the cards, run the end step, and settle the banked xMult.

        The run's own finish path calls _apply_cards_on_finish and then
        _flush_run_xmult (see Game._handle_block_contacts), so a test that
        reads the multiplier afterwards has to do both.
        """
        self.game.cards = _own(*values)
        self._seat_cards()
        self.game._apply_cards_on_finish()
        self.game._flush_run_xmult()

    def test_the_island_pays_an_eighth_of_an_xmult_a_group(self):
        # Island is an xMult card, so it fires as the run SETTLES (see the
        # Card.NAMED row): three separated squares are three islands (corners do
        # not connect), and the factor lands with the rest of the xMult bank.
        # Its magnitude is the +0.25-xMult-a-unit base at the card's 0.5 ratio,
        # i.e. +0.125 xMult a group — the number its description states.
        self.game.unlocked_cells = {(0, 0), (2, 0), (4, 0)}
        self.game.score_mult = 10
        self._finish(main.Card.ISLAND)
        self.assertAlmostEqual(self.game.score_mult, 10 * (1 + 0.125 * 3))
        # A solid 2x3 block of units is ONE island, however big: the card
        # rewards a fragmented board, not a large one.
        self.game.unlocked_cells = {(x, y) for x in range(3) for y in range(2)}
        self.game.score_mult = 10
        self._finish(main.Card.ISLAND)
        self.assertAlmostEqual(self.game.score_mult, 10 * 1.125)


    def test_the_plane_pays_fifteen_chips_an_air_second(self):
        # 2.5 airborne seconds pay a fractional 37.5 chips, kept as-is (only the
        # particle text rounds) — the rule every unit card follows.
        self.game.air_time = 2.5
        self.game.score_chips = 1
        self._finish(main.Card.PLANE)
        self.assertEqual(self.game.score_chips, 1 + 15 * 2.5)
        # No air time at all: nothing paid, nothing popped.
        self.game.air_time = 0.0
        self.game.score_chips = 1
        self.game.score_particles.clear()
        self._finish(main.Card.PLANE)
        self.assertEqual(self.game.score_chips, 1)
        self.assertEqual(len(self.game.score_particles), 0)

    def test_the_skater_multiplies_by_one_point_two_a_slippery_block(self):
        self.game.toolbox.items.clear()
        self.game.toolbox.add(main.BlockItem(
            0, 0, main.Shape.RECT, main.Effect.NONE, main.Scorer.CHIPS_ADD, 10,
            20, "S1", effects=[main.Effect.SLIPPERY]))
        self.game.grid[(0, 0)] = main.Block(0, 0, effects=[main.Effect.SLIPPERY])
        self.game.grid[(0, 1)] = main.Block(0, 1)
        self.game.score_mult = 1
        # At the start of the run it is a no-op: Island, Skater and the other
        # xMult cards all wait for the run to settle.
        self.game.cards = _own(main.Card.SKATER)
        self._seat_cards()
        self.game._apply_cards()
        self.assertAlmostEqual(self.game.score_mult, 1.0)
        self._finish(main.Card.SKATER)
        self.assertAlmostEqual(self.game.score_mult, 1 + 0.2 * 2)
        # Owning no slippery blocks is neutral — and pops nothing.
        self.game.toolbox.items.clear()
        self.game.grid = {}
        self.game.score_mult = 1
        self.game.score_particles.clear()
        self._finish(main.Card.SKATER)
        self.assertAlmostEqual(self.game.score_mult, 1.0)
        self.assertEqual(len(self.game.score_particles), 0)

    def test_the_explorer_is_not_a_measured_card(self):
        # User request: "Make the 'explorer' card give +0.2 mult when any marble
        # visits a board unit that no marble has been in for that roll, where 0.2
        # is a magnitude." It pays DURING the roll, unit by unit, so it has no
        # start/end/fragile phase, no measure and no payoff row — the rule itself
        # is tested with the visited map (see test_runs).
        self.assertNotIn(main.Card.EXPLORER, components.NAMED_CARD_ORDER)
        self.assertIsNone(components.named_card_phase(main.Card.EXPLORER))
        self.assertIsNone(self.game._card_payoff_row(main.Card.EXPLORER))

    def test_the_explorer_states_its_magnitude_in_its_description(self):
        # The number is typed once, in MAGNITUDES.EXPLORER_MULT, and the card's
        # line reads it back, so the face cannot drift from the rule.
        self.assertEqual(main.MAGNITUDES.EXPLORER_MULT, 0.2)
        line = main.Card.description(main.Card.EXPLORER)
        self.assertIn(f"{main.MAGNITUDES.EXPLORER_MULT:g} mult", line)
        self.assertIn("no marble has been in yet this roll", line)

    def test_the_end_cards_pay_through_a_real_run_finish(self):
        # The end-of-run cards are applied by the run's own finish path (not
        # only when a test calls them by hand): a finished run pays the
        # Plane's air-time chips before the score is finalized.
        self.game.cards = _own(main.Card.PLANE)
        self._seat_cards()
        self.game.marbles = []
        marble = self._add_marble()
        self.game.air_time = 2.5
        marble.finished = True
        self.game.run_active = True
        self.game.run_complete = False
        self.game.score_chips = 100
        self.game.score_mult = 1
        self.game.required_score = 100
        self.game._handle_block_contacts([])
        self.assertAlmostEqual(self.game.score_chips, 100 + 15 * 2.5)
        self.assertTrue(self.game.run_complete)

    def test_info_boxes_say_board_instead_of_card_area(self):
        for value in main.Card.ORDER:
            item = main.CardItem(value, main.Card.PRICES.get(value, 20))
            for label, text in self.game._describe_item(item):
                with self.subTest(card=main.Card.name(value), row=label):
                    self.assertNotIn("card area", text.lower())
        self.assertIn("board", main.Card.description(main.Card.SYNTHESIZER))
        self.assertIn("board", main.Card.description(main.Card.BLUEPRINT))


class AstronautTests(GameTestCase):
    """Astronaut: +2 mult every 0.1s if any marble was pulled by a black hole.

    User request: "make astronaut give +2 mult if, in the last 0.1s, any marble
    was pulled by a black hole (it checks every 0.1s)."
    """

    def _own(self, copies=1):
        self.game.cards = _own(*([main.Card.ASTRONAUT] * copies))
        self._seat_cards()

    def _marble(self, pulled=False):
        marble = self._add_marble()
        marble.under_black_hole = pulled
        return marble

    def _check(self, dt=None):
        self.game._check_astronaut(
            main.MAGNITUDES.ASTRONAUT_CHECK_INTERVAL if dt is None else dt)

    def test_astronaut_is_a_live_card_with_a_two_mult_magnitude(self):
        self.assertNotIn(main.Card.ASTRONAUT, components.NAMED_CARD_ORDER)
        self.assertIsNone(components.named_card_phase(main.Card.ASTRONAUT))
        self.assertIsNone(self.game._card_payoff_row(main.Card.ASTRONAUT))
        self.assertEqual(main.MAGNITUDES.ASTRONAUT_MULT, 2)
        card = main.CardItem(main.Card.ASTRONAUT,
                             main.Card.PRICES[main.Card.ASTRONAUT])
        self.assertEqual([slot.key for slot in card.magnitude_slots()],
                         ["mult"])
        self.assertEqual(card.magnitude("mult"), 2)
        text = main.Card.description(main.Card.ASTRONAUT)
        self.assertIn("2 mult", text)
        self.assertIn("black hole", text)
        self.assertIn("0.1s", text)

    def test_it_pays_two_mult_per_check_when_a_marble_was_pulled(self):
        self._own()
        self._marble(pulled=True)
        self.game.score_mult = 1
        self.game.run_active = True
        half = main.MAGNITUDES.ASTRONAUT_CHECK_INTERVAL / 2
        self._check(half)
        self.assertEqual(self.game.score_mult, 1)
        self._check(half)
        self.assertAlmostEqual(self.game.score_mult, 3)
        # No pull in the next window: nothing more is paid.
        self.game.marbles[0].under_black_hole = False
        self._check()
        self.assertAlmostEqual(self.game.score_mult, 3)

    def test_any_marble_pulled_in_the_window_counts(self):
        self._own()
        self._marble(pulled=False)
        self._marble(pulled=True)
        self.game.score_mult = 1
        self.game.run_active = True
        self._check()
        self.assertAlmostEqual(self.game.score_mult, 3)

    def test_a_pull_early_in_the_window_still_pays_at_the_check(self):
        self._own()
        marble = self._marble(pulled=True)
        self.game.score_mult = 1
        self.game.run_active = True
        half = main.MAGNITUDES.ASTRONAUT_CHECK_INTERVAL / 2
        self._check(half)
        marble.under_black_hole = False
        self._check(half)
        self.assertAlmostEqual(self.game.score_mult, 3)

    def test_two_copies_and_strength_scale_the_check_payout(self):
        self._own(copies=2)
        self._marble(pulled=True)
        self.game.score_mult = 1
        self.game.run_active = True
        strength = main.ActionItem(main.Action.STRENGTH,
                                   main.Action.PRICES[main.Action.STRENGTH])
        self.game._adopt_action(strength)
        self.assertTrue(self.game._action_strength(
            strength, self.game.cards[0]))
        # Two copies of 2 -> 4, one of them strengthened 1.5x -> 3+2 = 5.
        self._check()
        self.assertAlmostEqual(self.game.score_mult, 6)

    def test_reset_run_clears_the_check_window(self):
        self.game.astronaut_timer = 0.05
        self.game.astronaut_pulled = True
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.assertTrue(self.game.reset_run())
        self.assertEqual(self.game.astronaut_timer, 0.0)
        self.assertFalse(self.game.astronaut_pulled)

    def test_the_real_frame_loop_pays_on_the_check(self):
        self.game.trials_enabled = False
        self.game.upgrades_enabled = False
        self.game.grid = {}
        block = main.Block(5, 5, shape=main.Shape.RECT,
                           effect=main.Effect.BLACK_HOLE,
                           scorer=main.Scorer.NONE)
        self.game.grid[(5, 5)] = block
        self._own()
        marble = main.Marble(block.rect.centerx - 100, block.rect.centery)
        marble.velocity = np.array([0.0, 0.0])
        self.game.marbles = [marble]
        self.game.run_active = True
        self.game.score_mult = 1
        interval = main.MAGNITUDES.ASTRONAUT_CHECK_INTERVAL
        self.game.astronaut_timer = interval - main.DT
        self.game.update()
        self.assertAlmostEqual(self.game.score_mult, 3)


class FountainTests(GameTestCase):
    """The Fountain: +0.25 xMult for every sliding window of 3 pipe touches."""

    def _pipe(self, shape, gx):
        """A plain pipe-group block on the board, at column ``gx``."""
        block = main.Block(gx, 0, shape=shape)
        self.game.grid[(gx, 0)] = block
        return block

    def _touch(self, block):
        """One FRESH contact with a block, through the real contact handler.

        Physics raises and lowers ``collisions_this_tick`` as the marble enters
        and leaves a block, so writing the tick's contact list by hand is how
        every other contact test drives a touch (see GameTestCase._touch_block).
        """
        marble = (self.game.marbles[0] if self.game.marbles
                  else self._add_marble())
        marble.collisions_this_tick = [block]
        self.game.run_active = True
        self.game._handle_block_contacts([block])

    def test_the_fountain_counts_the_pipe_group_of_shapes(self):
        # The group is the three shapes the user named — Pipe Bend, Pipe and
        # Drain — and it is literally the match-group catalogue's pipe group, so
        # the card and the Pipe/Drain/Pipe Bend cards can never disagree about
        # what a pipe is.
        self.assertEqual(components.PIPE_GROUP_SHAPES,
                         (main.Shape.PIPE, main.Shape.DRAIN,
                          main.Shape.PIPE_BEND))
        self.assertIs(components.SHAPE_GROUPS[0], components.PIPE_GROUP_SHAPES)
        self.assertEqual(main.FOUNTAIN_STREAK_LENGTH, 3)
        self.assertIn("Pipe, Drain or Pipe Bend",
                      main.Card.description(main.Card.FOUNTAIN))
        self.assertIn("0.25 xMult", main.Card.description(main.Card.FOUNTAIN))
        self.assertEqual(main.Card.rarity_name(main.Card.FOUNTAIN), "Unusual")

    def test_three_pipe_blocks_in_a_row_pay_a_quarter_xmult(self):
        self.game.cards = _own(main.Card.FOUNTAIN)
        self._seat_cards()
        for gx, shape in enumerate((main.Shape.PIPE, main.Shape.PIPE_BEND,
                                    main.Shape.DRAIN)):
            self._touch(self._pipe(shape, gx))
        self.assertEqual(self.game.pipe_streak_run_units, 1)
        self.game.score_mult = 10
        self.game._apply_cards_on_finish()
        self.game._flush_run_xmult()
        self.assertAlmostEqual(self.game.score_mult, 10 * 1.25)
        self.assertEqual(len(self.game.score_particles), 2)   # + the settlement

    def test_repeated_pipe_blocks_still_count(self):
        pipe = self._pipe(main.Shape.PIPE, 0)
        drain = self._pipe(main.Shape.DRAIN, 1)
        bend = self._pipe(main.Shape.PIPE_BEND, 2)
        for block in (pipe, pipe, drain):
            self._touch(block)
        # pipe, pipe, drain is three touches even though one repeats.
        self.assertEqual(self.game.pipe_streak_run_units, 1)
        self.assertEqual(self.game.pipe_streak_blocks, [pipe, drain])
        self._touch(bend)
        self.assertEqual(self.game.pipe_streak_run_units, 2)
        self.assertEqual(self.game.pipe_streak_blocks, [drain, bend])

    def test_four_touches_pay_the_overlapping_windows_twice(self):
        # User request: touching 1, 2, 3, 4 gives +0.25 xMult twice: for
        # (1, 2, 3) and for (2, 3, 4).
        blocks = [self._pipe(shape, gx) for gx, shape in enumerate(
            (main.Shape.PIPE, main.Shape.DRAIN, main.Shape.PIPE_BEND,
             main.Shape.PIPE))]
        for block in blocks:
            self._touch(block)
        self.assertEqual(self.game.pipe_streak_run_units, 2)
        self.assertEqual(self.game.pipe_streak_blocks, blocks[2:])
        self.game.cards = _own(main.Card.FOUNTAIN)
        self._seat_cards()
        self.game.score_mult = 10
        self.game._apply_cards_on_finish()
        self.game._flush_run_xmult()
        self.assertAlmostEqual(self.game.score_mult, 10 * (1 + 0.25 * 2))

    def test_any_other_block_breaks_the_streak(self):
        pipe = self._pipe(main.Shape.PIPE, 0)
        drain = self._pipe(main.Shape.DRAIN, 1)
        wall = main.Block(5, 0, shape=main.Shape.RECT)
        self.game.grid[(5, 0)] = wall
        for block in (pipe, drain, wall):
            self._touch(block)
        # Two pipe touches and then something else: the streak is gone, and the
        # next pipe block starts a fresh one from scratch.
        self.assertEqual(self.game.pipe_streak_blocks, [])
        self._touch(self._pipe(main.Shape.PIPE_BEND, 2))
        self.assertEqual(self.game.pipe_streak_run_units, 0)
        self.assertEqual(len(self.game.pipe_streak_blocks), 1)

    def test_a_longer_chain_pays_every_overlapping_window(self):
        shapes = (main.Shape.PIPE, main.Shape.DRAIN, main.Shape.PIPE_BEND,
                  main.Shape.PIPE, main.Shape.DRAIN, main.Shape.PIPE_BEND)
        for gx, shape in enumerate(shapes):
            self._touch(self._pipe(shape, gx))
        self.game.cards = _own(main.Card.FOUNTAIN)
        self._seat_cards()
        self.game.score_mult = 4
        self.game._apply_cards_on_finish()
        self.game._flush_run_xmult()
        # Six touches complete four sliding groups: 1-3, 2-4, 3-5 and 4-6.
        # They pay +0.25 each as ONE x2 factor, not four compounded x1.25s.
        self.assertAlmostEqual(self.game.score_mult, 4 * (1 + 0.25 * 4))

    def test_no_streak_pays_nothing(self):
        self.game.cards = _own(main.Card.FOUNTAIN)
        self.game.score_mult = 7
        self.game._apply_cards_on_finish()
        self.assertEqual(self.game.score_mult, 7)
        self.assertEqual(len(self.game.score_particles), 0)

    def test_the_streak_belongs_to_the_run(self):
        for gx, shape in enumerate((main.Shape.PIPE, main.Shape.DRAIN,
                                    main.Shape.PIPE_BEND)):
            self._touch(self._pipe(shape, gx))
        self.assertEqual(self.game.pipe_streak_run_units, 1)
        self.game.grid[(9, 9)] = main.Block(9, 9, scorer=main.Scorer.START)
        self.assertTrue(self.game.reset_run())
        self.assertEqual(self.game.pipe_streak_run_units, 0)
        self.assertEqual(self.game.pipe_streak_blocks, [])


class IntangibleTests(GameTestCase):
    """The Intangible: +15 mult an inside second, +0.5 inside a locked unit.

    User request: "reverse the intangible card's values: 15 mult per second in a
    block, 0.5 mult per second in a locked board unit."
    """

    def test_the_card_prices_and_describes_its_two_rates(self):
        self.assertEqual(main.Card.name(main.Card.INTANGIBLE), "Intangible")
        self.assertEqual(main.Card.PRICES[main.Card.INTANGIBLE], 26)
        self.assertEqual(main.Card.rarity_name(main.Card.INTANGIBLE), "Common")
        description = main.Card.description(main.Card.INTANGIBLE)
        self.assertIn("15 mult", description)
        self.assertIn("0.5 a second", description)
        self.assertIn("locked board unit", description)
        self.assertIn("at the end of the level", description)

    def test_the_locked_unit_rate_is_its_own_magnitude(self):
        card = main.CardItem(main.Card.INTANGIBLE,
                             main.Card.PRICES[main.Card.INTANGIBLE])
        slots = main.components.item_magnitude_slots(card)
        self.assertEqual([slot.key for slot in slots], ["ratio", "locked"])
        self.assertEqual(slots[1].base,
                         main.MAGNITUDES.INTANGIBLE_LOCKED_MULT)
        self.assertEqual(card.magnitude("locked"),
                         main.MAGNITUDES.INTANGIBLE_LOCKED_MULT)
        self.assertTrue({"15", "0.5"}
                        <= set(main.components.magnitude_number_texts(card)))

    def test_it_pays_fifteen_mult_for_each_second_inside_a_block(self):
        # 4 inside seconds x 15 = +60 mult, paid as the run settles (the measure
        # is only final once the marbles have stopped).
        self.game.cards = _own(main.Card.INTANGIBLE)
        self._seat_cards()
        self.game.inside_block_time = 4.0
        self.game.score_mult = 1
        self.game._apply_cards_on_finish()
        self.assertAlmostEqual(self.game.score_mult, 1 + 15 * 4)
        self.assertEqual(len(self.game.score_particles), 1)
        # The two clauses add up: 4 block seconds and 1 locked-unit second pay
        # +60 and +0.5 on top of the same run's mult.
        self.game.inside_locked_time = 1.0
        self.game.score_mult = 1
        self.game._apply_cards_on_finish()
        self.assertAlmostEqual(self.game.score_mult, 1 + 15 * 4 + 0.5)

    def test_owning_no_intangible_pays_nothing(self):
        # The counters fill up for every run; only the card turns them into mult.
        self.game.inside_block_time = 4.0
        self.game.inside_locked_time = 1.0
        self.game.score_mult = 1
        self.game.score_particles.clear()
        self.game._apply_cards_on_finish()
        self.assertAlmostEqual(self.game.score_mult, 1)
        self.assertEqual(len(self.game.score_particles), 0)

    def test_it_pays_half_a_mult_for_each_second_in_a_locked_unit(self):
        self.game.cards = _own(main.Card.INTANGIBLE)
        self._seat_cards()
        self.game.inside_locked_time = 2.0
        self.game.score_mult = 1
        self.game._apply_cards_on_finish()
        self.assertAlmostEqual(self.game.score_mult, 1 + 0.5 * 2)

    def test_magnifying_the_card_scales_both_rates(self):
        card = _own(main.Card.INTANGIBLE)[0]
        self.game.cards = [card]
        self._seat_cards()
        self.game.scale_item_magnitudes(card, 1.5, label="Strength")
        self.game.inside_block_time = 2.0
        self.game.inside_locked_time = 4.0
        self.game.score_mult = 1
        self.game._apply_cards_on_finish()
        self.assertAlmostEqual(
            self.game.score_mult,
            1 + 2.0 * (15 * 1.5) + 4.0 * (0.5 * 1.5))

    def test_the_now_row_adds_both_rates(self):
        card = _own(main.Card.INTANGIBLE)[0]
        self.game.cards = [card]
        self._seat_cards()
        self.game.inside_block_time = 2.0
        self.game.inside_locked_time = 3.0
        row = dict(self.game._describe_item(card))["Now"]
        self.assertIn("31.5 mult", row)
        self.assertIn("2.0s inside blocks + 3.0s inside locked units", row)

    def test_no_time_inside_pays_nothing(self):
        self.game.cards = _own(main.Card.INTANGIBLE)
        self.game.score_mult = 7
        self.game._apply_cards_on_finish()
        self.assertEqual(self.game.score_mult, 7)
        self.assertEqual(len(self.game.score_particles), 0)

    def test_the_inside_time_measure_counts_block_seconds_only(self):
        # The locked rate is its own magnitude now, not part of this measure.
        # The measure itself is checked the way every other card's units are
        # (see cards._named_card_units).
        self.game.inside_block_time = 3.0
        self.game.inside_locked_time = 0.5
        self.assertEqual(
            main.cards._named_card_units(self.game, "inside_time"), 3.0)

    def test_a_marble_phasing_through_a_block_banks_inside_time(self):
        # "Inside" is any overlap with a block's HITBOX, which only the phase
        # effect can produce: a phasing marble flies through the solid and banks
        # every frame it is in there, and the end card turns those seconds into
        # mult.
        self.game.cards = _own(main.Card.INTANGIBLE)
        self._seat_cards()
        self.game.grid.clear()
        block = main.Block(4, 5, shape=main.Shape.RECT)
        self.game.grid[(4, 5)] = block
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.upgrades_enabled = False
        self.assertTrue(self.game.reset_run())
        self.assertEqual(self.game.inside_block_time, 0.0)
        marble = self.game.marbles[0]
        marble.position = np.array([block.rect.centerx, block.rect.top - 20],
                                   dtype=float)
        marble.velocity = np.array([0.0, 200.0])
        marble.phase_timer = 5.0
        for _ in range(60):
            marble.phase_timer = max(marble.phase_timer, 5.0)  # keep it phasing
            self.game.update()
            if marble.position[1] > block.rect.bottom + 20:
                break
        self.assertGreater(self.game.inside_block_time, 0.0)
        self.game.score_mult = 1
        self.game._apply_cards_on_finish()
        self.assertAlmostEqual(self.game.score_mult,
                               1 + 15 * self.game.inside_block_time)

    def test_touching_or_passing_through_a_block_is_not_inside_it(self):
        # A marble that rests on a block, sits in a pipe's cavity, crosses a
        # Shape.NONE field or is merely inside a block's grid CELL touches no
        # hitbox at all, so none of those seconds count: every position that
        # banks time is one the marble could only reach by phasing.
        self.game.grid.clear()
        resting = main.Block(4, 5, shape=main.Shape.RECT)
        self.game.grid[(4, 5)] = resting
        # Exactly on the surface: the centre sits one radius above the top edge.
        marble = self._add_marble((resting.rect.centerx,
                                   resting.rect.top - main.MARBLE_RADIUS))
        self.assertFalse(marble.physics.overlaps_block(marble, resting))
        self.game._count_inside_time(marble)
        self.assertEqual(self.game.inside_block_time, 0.0)
        # Sitting in the pipe's cavity: inside the CELL, clear of the pillars.
        pipe = main.Block(6, 5, shape=main.Shape.PIPE)
        self.game.grid[(6, 5)] = pipe
        marble.position = np.array([pipe.rect.centerx, pipe.rect.centery], dtype=float)
        self.assertFalse(marble.physics.overlaps_block(marble, pipe))
        self.game._count_inside_time(marble)
        self.assertEqual(self.game.inside_block_time, 0.0)
        # A Shape.NONE field has no hitbox to be inside of.
        field = main.Block(8, 5, shape=main.Shape.NONE)
        self.game.grid[(8, 5)] = field
        marble.position = np.array([field.rect.centerx, field.rect.centery],
                                   dtype=float)
        self.assertFalse(marble.physics.overlaps_block(marble, field))
        self.game._count_inside_time(marble)
        self.assertEqual(self.game.inside_block_time, 0.0)
        # ...and overlapping the block's real solid DOES bank a frame.
        marble.position = np.array([resting.rect.centerx, resting.rect.centery],
                                   dtype=float)
        self.assertTrue(marble.physics.overlaps_block(marble, resting))
        self.game._count_inside_time(marble)
        self.assertAlmostEqual(self.game.inside_block_time, main.DT)

    def test_inside_a_locked_board_unit_banks_that_time_too(self):
        # A locked square is solid, so a marble can only be inside one by
        # phasing — but then the second counts, at the locked rate (the measure
        # weights it 30x), and it is counted apart from the inside-a-block time.
        self.game.grid.clear()
        self.game.unlocked_cells = {(x, y) for x in range(6) for y in range(2)}
        self.game._board_walls_dirty = True
        # A locked square only exists as a WALL where the marble could reach it:
        # the frontier around the unlocked region (see _board_wall_blocks). The
        # square under the unlocked block is one of them.
        marble = self._add_marble((main.MARBLE_BOX_COORDS[0] + 5 * main.GRID_SIZE + 20,
                                   main.MARBLE_BOX_COORDS[1] + 2 * main.GRID_SIZE + 20))
        self.game._count_inside_time(marble)
        self.assertEqual(self.game.inside_locked_time, main.DT)
        self.assertEqual(self.game.inside_block_time, 0.0)
        # Resting in an UNLOCKED unit with no blocks around banks nothing (the
        # board holds no placed blocks either).
        marble.position = np.array([main.MARBLE_BOX_COORDS[0] + 20,
                                    main.MARBLE_BOX_COORDS[1] + 20], dtype=float)
        self.game._count_inside_time(marble)
        self.assertEqual(self.game.inside_locked_time, main.DT)
        # A fully unlocked board has no locked units at all.
        self.game.unlocked_cells = {(x, y) for x in range(main.GRID_WIDTH)
                                    for y in range(main.GRID_HEIGHT)}
        self.game._board_walls_dirty = True
        marble.position = np.array([main.MARBLE_BOX_COORDS[0] + 5 * main.GRID_SIZE + 20,
                                    main.MARBLE_BOX_COORDS[1] + 5 * main.GRID_SIZE + 20],
                                   dtype=float)
        self.game._count_inside_time(marble)
        self.assertEqual(self.game.inside_locked_time, main.DT)

    def test_the_inside_time_belongs_to_the_run(self):
        self.game.inside_block_time = 2.0
        self.game.inside_locked_time = 1.0
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.assertTrue(self.game.reset_run())
        self.assertEqual(self.game.inside_block_time, 0.0)
        self.assertEqual(self.game.inside_locked_time, 0.0)


class MatrixTests(GameTestCase):
    """The Matrix: +45 chips a second inside a locked unit, while not phasing."""

    def _lock_unit(self, unlocked=((0, 0),)):
        """Lock every board unit but the given ones (and drop placed blocks)."""
        self.game.grid.clear()
        self.game.unlocked_cells = set(unlocked)
        self.game._board_walls_dirty = True

    def _marble_at(self, x, y):
        """A marble centred at a board PIXEL position."""
        return self._add_marble((main.MARBLE_BOX_COORDS[0] + x,
                                 main.MARBLE_BOX_COORDS[1] + y))

    def test_the_card_data(self):
        self.assertEqual(main.Card.name(main.Card.MATRIX), "Matrix")
        self.assertEqual(main.Card.PRICES[main.Card.MATRIX], 30)
        self.assertEqual(main.Card.rarity_name(main.Card.MATRIX), "Unusual")
        self.assertTrue(main.Card.comment(main.Card.MATRIX))
        description = main.Card.description(main.Card.MATRIX)
        self.assertIn("45 chips", description)
        self.assertIn("locked board unit", description)
        self.assertIn("at the end of the level", description)
        self.assertIn(main.Card.MATRIX, main.Card.ORDER)
        self.assertIn(main.Card.MATRIX, main.Card.COLORS)
        self.assertIn(main.Card.MATRIX, main.Card.GLYPHS)
        # A whole card: no group half, no scorer half, and its rate comes from
        # the measured table (chips base 30 x ratio 1.5 = 45 a second).
        self.assertIsNone(components.match_group_card_meta(main.Card.MATRIX))
        self.assertIsNone(components.card_scorer(main.Card.MATRIX))
        self.assertIn(main.Card.MATRIX, components.NAMED_CARD_ORDER)

    def test_it_pays_forty_five_chips_a_second(self):
        # 2 unphased seconds x 45 = +90 chips, paid as the run settles (the
        # measure is only final once the marbles have stopped).
        self.game.cards = _own(main.Card.MATRIX)
        self._seat_cards()
        self.game.inside_locked_no_phase_time = 2.0
        self.game.score_chips = 100
        self.game._apply_cards_on_finish()
        self.assertEqual(self.game.score_chips, 100 + 90)
        self.assertEqual(len(self.game.score_particles), 1)
        # ...and no time inside pays nothing at all.
        self.game.inside_locked_no_phase_time = 0.0
        self.game.score_chips = 100
        self.game.score_particles.clear()
        self.game._apply_cards_on_finish()
        self.assertEqual(self.game.score_chips, 100)
        self.assertEqual(len(self.game.score_particles), 0)

    def test_owning_no_matrix_pays_nothing(self):
        self.game.inside_locked_no_phase_time = 5.0
        self.game.score_chips = 100
        self.game._apply_cards_on_finish()
        self.assertEqual(self.game.score_chips, 100)

    def test_only_the_unphased_seconds_count(self):
        # The user's rule: the card counts time inside a locked unit WITHOUT the
        # phase effect, so a phasing marble buried in a wall banks nothing —
        # only the frames it is still inside once its phase has run out do.
        self._lock_unit()
        marble = self._marble_at(5 * main.GRID_SIZE + 20,
                                 5 * main.GRID_SIZE + 20)   # a locked unit
        self.game._count_locked_no_phase_time(marble)
        self.assertAlmostEqual(self.game.inside_locked_no_phase_time, main.DT)
        marble.phase_timer = 1.0
        self.game._count_locked_no_phase_time(marble)
        self.assertAlmostEqual(self.game.inside_locked_no_phase_time, main.DT)
        marble.phase_timer = 0.0
        self.game._count_locked_no_phase_time(marble)
        self.assertAlmostEqual(self.game.inside_locked_no_phase_time, 2 * main.DT)

    def test_the_measure_is_the_marble_body_not_its_centre(self):
        # "Inside" is the user's geometric definition: ANY point of the marble
        # overlapping ANY point of the unit. This marble's CENTRE is in the only
        # unlocked unit, but its body reaches over the boundary into the locked
        # unit next door, so it banks.
        self._lock_unit(unlocked=((0, 0),))
        marble = self._marble_at(main.GRID_SIZE - 2, 20.0)
        self.game._count_locked_no_phase_time(marble)
        self.assertAlmostEqual(self.game.inside_locked_no_phase_time, main.DT)
        # ...while a marble clear of every locked unit banks nothing: the units
        # here are all locked, but this one's centre is in the unlocked (0, 0)
        # with its body reaching only into it.
        marble = self._marble_at(20.0, 20.0)
        self.game.inside_locked_no_phase_time = 0.0
        self.game._count_locked_no_phase_time(marble)
        self.assertEqual(self.game.inside_locked_no_phase_time, 0.0)

    def test_a_marble_straddling_four_locked_units_banks_once_a_frame(self):
        # "A marble inside a locked board unit" is a yes or no for that marble:
        # the seconds are not multiplied by how many walls it is standing in.
        # This one sits on the corner where four units meet — one of them
        # unlocked — so its body is in three locked units at once.
        self._lock_unit(unlocked=((0, 0),))
        marble = self._marble_at(main.GRID_SIZE, main.GRID_SIZE)
        self.game._count_locked_no_phase_time(marble)
        self.assertAlmostEqual(self.game.inside_locked_no_phase_time, main.DT)

    def test_an_unlocked_unit_banks_nothing(self):
        self._lock_unit()
        marble = self._marble_at(20.0, 20.0)
        self.game._count_locked_no_phase_time(marble)
        self.assertEqual(self.game.inside_locked_no_phase_time, 0.0)
        # A fully unlocked board has no locked units at all.
        self._lock_unit(unlocked={(x, y) for x in range(main.GRID_WIDTH)
                                  for y in range(main.GRID_HEIGHT)})
        marble = self._marble_at(5 * main.GRID_SIZE + 20, 5 * main.GRID_SIZE + 20)
        self.game._count_locked_no_phase_time(marble)
        self.assertEqual(self.game.inside_locked_no_phase_time, 0.0)

    def test_each_marble_banks_its_own_seconds(self):
        self._lock_unit()
        first = self._marble_at(5 * main.GRID_SIZE + 20, 5 * main.GRID_SIZE + 20)
        second = self._marble_at(6 * main.GRID_SIZE + 20, 6 * main.GRID_SIZE + 20)
        self.game._count_locked_no_phase_time(first)
        self.game._count_locked_no_phase_time(second)
        self.assertAlmostEqual(self.game.inside_locked_no_phase_time, 2 * main.DT)

    def test_the_measure_belongs_to_the_run(self):
        self.game.inside_locked_no_phase_time = 3.0
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.assertTrue(self.game.reset_run())
        self.assertEqual(self.game.inside_locked_no_phase_time, 0.0)

    def test_the_run_accumulates_it_while_it_plays(self):
        # The real frame loop feeds it, not only a test's direct call: a marble
        # dropped inside a locked unit banks seconds as the run plays.
        self._lock_unit()
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.upgrades_enabled = False
        self.assertTrue(self.game.reset_run())
        marble = self.game.marbles[0]
        # The locked unit it is inside is a frontier wall — the only locked
        # squares the marble can reach (see Game._board_wall_blocks).
        marble.position = np.array(
            [main.MARBLE_BOX_COORDS[0] + 20,
             main.MARBLE_BOX_COORDS[1] + main.GRID_SIZE + 20], dtype=float)
        self.game.run_active = True
        self.game.update()
        self.assertGreater(self.game.inside_locked_no_phase_time, 0.0)


class NamedCardFragileTests(GameTestCase):
    """The Wrecking Ball: +10 mult a break, banked for good.

    User request: "wrecking ball: +10 mult instead of +3".
    """

    def test_the_wrecking_ball_banks_ten_mult_a_break(self):
        self.game.cards = _own(main.Card.WRECKING_BALL)
        self._seat_cards()
        self.game.score_mult = 1
        self.game.run_active = True
        self.game._on_fragile_broken(main.Block(0, 0, effect=main.Effect.FRAGILE))
        self.assertEqual(self.game.score_mult, 11)  # live
        self.assertEqual(self.game.wrecking_run_gain[main.Scorer.MULT_ADD], 10)
        self.assertEqual(self.game.wrecking_bonus[main.Scorer.MULT_ADD], 0)
        particle = self.game.score_particles[-1]
        self.assertEqual((particle.text, particle.color), ("10", main.BLUE))

    def test_the_banked_bonus_applies_at_the_start_of_every_run(self):
        self.game.cards = _own(main.Card.WRECKING_BALL)
        self._seat_cards()
        self.game.wrecking_bonus[main.Scorer.MULT_ADD] = 6
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.assertTrue(self.game.reset_run())
        self.assertEqual(self.game.score_mult, main.RUN_BASE_MULT + 6)


    def test_a_blueprint_copies_the_wrecking_ball(self):
        self.game.cards = _own(main.Card.WRECKING_BALL, main.Card.BLUEPRINT)
        self._seat_cards()
        self.game.score_mult = 1
        self.game.run_active = True
        self.game._on_fragile_broken(main.Block(0, 0, effect=main.Effect.FRAGILE))
        self.assertEqual(self.game.score_mult, 1 + 20)  # the card and its copy
        self.assertEqual(self.game.wrecking_run_gain[main.Scorer.MULT_ADD], 20)


class NamedCardOwnershipTests(GameTestCase):
    """Blueprint, the Card cutter trial, and what a named card does NOT do."""

    def test_a_blueprint_copies_a_start_card(self):
        self.game.cash = 100
        self.game.cards = _own(main.Card.BANKER, main.Card.BLUEPRINT)
        self._seat_cards()
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.assertTrue(self.game.reset_run())
        self.assertEqual(self.game.score_chips, main.RUN_BASE_CHIPS + 30 + 30)
        # A Blueprint in the leftmost slot has nothing to copy.
        self.game.cards = _own(main.Card.BLUEPRINT, main.Card.BANKER)
        self._seat_cards()
        self.assertTrue(self.game.reset_run())
        self.assertEqual(self.game.score_chips, main.RUN_BASE_CHIPS + 30)

    def test_a_blueprint_copies_an_end_card(self):
        self.game.cards = _own(main.Card.SKATER, main.Card.BLUEPRINT)
        self._seat_cards()
        self.game.toolbox.items.clear()
        self.game.grid = {}
        self.game.toolbox.add(main.BlockItem(
            0, 0, main.Shape.RECT, main.Effect.NONE, main.Scorer.CHIPS_ADD, 10,
            20, "S1", effects=[main.Effect.SLIPPERY]))
        self.game.score_mult = 1
        # One slippery block: x1.2, paid twice (the card and the Blueprint's
        # copy of it).
        self.game._apply_cards_on_finish()
        self.game._flush_run_xmult()
        self.assertAlmostEqual(self.game.score_mult, 1.2 ** 2)

    def test_the_card_cutter_trial_takes_a_named_card_out_of_the_run(self):
        joker = main.CardItem(main.Card.JOKER, 20)
        self.game.cards = [joker]
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.current_trial = main.Trial.CARD_CUTTER
        self.game._apply_trial()
        self.assertIs(self.game.disabled_card, joker)
        self.game.reset_run(False)
        self.assertEqual(self.game.score_mult, main.RUN_BASE_MULT)   # the Joker was cut
        self.assertEqual(self.game.score_chips, main.RUN_BASE_CHIPS)

    def test_a_named_card_does_nothing_on_a_collision(self):
        # A named card fires at its own moment, never on a hit: colliding with a
        # block leaves the score exactly as the block's own scorer left it.
        self.game.cards = _own(main.Card.JOKER, main.Card.BANKER,
                               main.Card.RIPPED_CARD)
        block = main.Block(0, 0, shape=main.Shape.PIPE)
        self.game.score_chips = 0
        self.game.score_mult = 1
        self.game.run_active = True
        block.triggers_left = 1
        main.cards.apply_card_on_collision(self.game, block)
        self.assertEqual(self.game.score_chips, 0)
        self.assertEqual(self.game.score_mult, 1)
        self.assertEqual(len(self.game.score_particles), 0)

    def test_a_named_card_is_never_sold_as_a_scorer_card(self):
        # A named card carries no scorer half, so the shop rolls no magnitude
        # for it and the card pays, prices and describes itself as it stands
        # (see components.card_scorer / make_card_item).
        for value in components.NAMED_CARD_ORDER:
            self.assertIsNone(components.card_scorer(value),
                              main.Card.name(value))
            self.assertEqual(main.CardItem(value, main.Card.PRICES[value]).amount,
                             0, main.Card.name(value))
        self.game.cards = _own(main.Card.JOKER)
        self.assertEqual(main.cards.effective_card_value(self.game, 0),
                         main.Card.JOKER)
        self.assertEqual(main.cards.effective_card_amount(self.game, 0), 0)


class SwashbucklerTests(GameTestCase):
    """Swashbuckler: +mult equal to a fifth of the cards' total sell price."""

    def _sell_total(self):
        """The sell price of every card the player owns."""
        return sum(self.game._sell_price(card) for card in self.game.cards)

    def test_the_card_data(self):
        self.assertEqual(main.Card.name(main.Card.SWASHBUCKLER), "Swashbuckler")
        self.assertEqual(main.Card.PRICES[main.Card.SWASHBUCKLER], 42)
        self.assertEqual(main.Card.rarity_name(main.Card.SWASHBUCKLER), "Rare")
        self.assertTrue(main.Card.comment(main.Card.SWASHBUCKLER))
        self.assertIn("0.2", main.Card.description(main.Card.SWASHBUCKLER))
        self.assertIn("sell price", main.Card.description(main.Card.SWASHBUCKLER))

    def test_the_fraction_is_the_cards_magnitude(self):
        # User request: "for all fractions that an item contains (ex.
        # swashbuckler converts 1/5 of the sum of cards' sell values into mult),
        # convert that fraction into a decimal and make that decimal a magnitude
        # (ex. convert 1/5 to 0.2 and make 0.2 swashbuckler's magnitude)". The
        # card is not a measured card any more: the 0.2 it turns each dollar of
        # sell value into is its own magnitude, and its line reads it back.
        card = main.CardItem(main.Card.SWASHBUCKLER, 42)
        self.assertEqual([slot.key for slot in card.magnitude_slots()],
                         ["fraction"])
        self.assertAlmostEqual(card.magnitude("fraction"), 0.2)
        self.assertAlmostEqual(main.MAGNITUDES.SWASHBUCKLER_FRACTION, 0.2)
        self.assertIn(f"{main.MAGNITUDES.SWASHBUCKLER_FRACTION:g}",
                      main.Card.description(main.Card.SWASHBUCKLER))
        self.assertNotIn(main.Card.SWASHBUCKLER, components.NAMED_CARD_ORDER)
        self.assertIsNone(components.named_card_phase(main.Card.SWASHBUCKLER))

    def test_a_strengthened_swashbuckler_takes_a_bigger_share(self):
        # ...and because it is a magnitude, a Strength raises the share the card
        # turns into mult: 0.2 becomes 0.3.
        self.game.cards = _own(main.Card.SWASHBUCKLER)
        self._seat_cards()
        card = self.game.cards[0]
        self.game.scale_item_magnitudes(card, 1.5)
        self.assertAlmostEqual(card.magnitude("fraction"), 0.3)
        self.game.score_mult = 1
        self.game._apply_cards()
        self.assertAlmostEqual(self.game.score_mult - 1,
                               self._sell_total() * 0.3)

    def test_it_pays_a_fifth_of_the_cards_sell_price(self):
        # Coupon and Market are passive, so the only start-of-run payoff in the
        # area is the Swashbuckler's own.
        self.game.cards = _own(main.Card.SWASHBUCKLER, main.Card.COUPON,
                               main.Card.MARKET)
        self._seat_cards()
        expected = self._sell_total() / 5
        self.game.score_mult = 1
        self.game._apply_cards()
        self.assertAlmostEqual(self.game.score_mult, 1 + expected)
        # Its own price counts, so the card is never worth nothing on its own.
        self.game.cards = _own(main.Card.SWASHBUCKLER)
        self._seat_cards()
        self.game.score_mult = 1
        self.game._apply_cards()
        alone = self.game.score_mult - 1
        self.assertGreater(alone, 0)
        self.assertAlmostEqual(alone, self._sell_total() / 5)

    def test_a_dearer_card_pays_more(self):
        # The measure is the cards' worth, so swapping a cheap card for a dear
        # one raises the payoff instead of leaving it alone.
        self.game.cards = _own(main.Card.SWASHBUCKLER, main.Card.RIPPED_CARD)
        self._seat_cards()
        self.game.score_mult = 1
        self.game._apply_cards()
        cheap = self.game.score_mult
        self.game.cards = _own(main.Card.SWASHBUCKLER, main.Card.INFINITY)
        self._seat_cards()
        self.game.score_mult = 1
        self.game._apply_cards()
        self.assertGreater(self.game.score_mult, cheap)

    def test_the_measure_is_the_same_sell_price_a_sale_refunds(self):
        # The Market card refunds 75% instead of 50%, and Swashbuckler reads the
        # same number a sale would pay, so Market raises the card's mult too.
        self.game.cards = _own(main.Card.SWASHBUCKLER, main.Card.COUPON)
        self._seat_cards()
        self.game.score_mult = 1
        self.game._apply_cards()
        plain = self.game.score_mult - 1
        self.game.cards.append(main.CardItem(main.Card.MARKET, 26))
        self._seat_cards()
        expected = self._sell_total() / 5
        self.game.score_mult = 1
        self.game._apply_cards()
        self.assertGreater(self.game.score_mult - 1, plain)
        self.assertAlmostEqual(self.game.score_mult - 1, expected)

    def test_the_particle_takes_the_blue_mult_colour(self):
        self.game.cards = _own(main.Card.SWASHBUCKLER)
        self._seat_cards()
        self.game.score_particles.clear()
        self.game._apply_cards()
        self.assertEqual(len(self.game.score_particles), 1)
        self.assertEqual(self.game.score_particles[0].color, main.BLUE)


class StencilTests(GameTestCase):
    """Stencil: +1 xMult for each card slot no OTHER card is filling."""

    def _start(self, *values):
        """Own the cards, fire the end of the run, and settle the xMult.

        Stencil is an xMult card, and an xMult a card pays is a run-end
        calculation (user request: "make all unplayable cards that give xmult
        apply their xmult at the end of the run"), so it pays with the other end
        cards and the bank lands when the run settles (see Game._apply_xmult /
        _flush_run_xmult) — the same two steps a finished run takes (see
        NamedCardEndTests._finish).
        """
        self.game.cards = _own(*values)
        self._seat_cards()
        self.game.score_mult = 1
        self.game._apply_cards()
        self.game._apply_cards_on_finish()
        self.game._flush_run_xmult()

    def test_the_card_data(self):
        self.assertEqual(main.Card.name(main.Card.STENCIL), "Stencil")
        self.assertEqual(main.Card.PRICES[main.Card.STENCIL], 46)
        self.assertEqual(main.Card.rarity_name(main.Card.STENCIL), "Epic")
        self.assertTrue(main.Card.comment(main.Card.STENCIL))
        self.assertIn("+1 xMult", main.Card.description(main.Card.STENCIL))
        # The player may hold any number of cards, so the line names the FIVE
        # slots the card counts instead of talking about "empty card slots" the
        # area no longer has (user request: "make the player able to have
        # unlimited cards. and update the 'stencil' info pop-up to match").
        text = main.Card.description(main.Card.STENCIL)
        self.assertIn("5 card slots no other card fills", text)
        self.assertIn("counting its own", text)

    def test_stencil_alone_in_five_slots_multiplies_by_five(self):
        # The user's example: only the Stencil, five card slots in all, so all
        # five count (its own slot included) and the multiplier goes x5. The five
        # are MAX_CARDS — the area the card's rule was written against: the
        # player may hold any number of cards now, so counting the real area
        # would multiply the score by a near-endless number.
        self.assertEqual(main.MAX_CARDS, 5)
        self._start(main.Card.STENCIL)
        self.assertEqual(self.game.score_mult, 5)

    def test_its_sidebar_row_says_what_it_pays_with_the_area_as_it_is(self):
        # The card's description states its rate (+1 xMult a slot it fills);
        # the sidebar row adds what that comes to right now — the user's second
        # example, a Stencil alone among five slots reading x5 — and names the
        # FIVE slots out of which it counts (the player's own area is unlimited).
        card = main.CardItem(main.Card.STENCIL, 46)
        self.game.cards = [card]
        rows = dict(self.game._describe_item(card))
        self.assertEqual(
            rows["Now"],
            "Pays x5 mult at the end of the level (4 of 5 card slots free)")
        # Another card takes a slot: the row drops with it.
        self.game.cards = [card, main.CardItem(main.Card.COUPON, 40)]
        rows = dict(self.game._describe_item(card))
        self.assertEqual(
            rows["Now"],
            "Pays x4 mult at the end of the level (3 of 5 card slots free)")
        # A full area leaves it nothing to multiply (its gate is shut), which
        # the row says rather than reporting x1.
        self.game.cards = [card] + self._card_fillers(4)
        rows = dict(self.game._describe_item(card))
        self.assertEqual(
            rows["Now"],
            "Pays nothing at the end of the level (0 of 5 card slots free)")

    def test_a_card_with_no_measure_of_its_own_gets_no_now_row(self):
        # Joker's payoff is a fixed +4 mult and Wrecking Ball's a rate per
        # break, so neither has a total to report (see _card_payoff_row).
        for value in (main.Card.JOKER, main.Card.WRECKING_BALL):
            with self.subTest(card=main.Card.name(value)):
                item = main.CardItem(value, 30)
                self.game.cards = [item]
                labels = [label for label, _ in self.game._describe_item(item)]
                self.assertNotIn("Now", labels)
        # A match-group card has no measure either: it pays per collision.
        item = main.CardItem(main.match_group_card(
            main.match_group_for_shape(main.Shape.PIPE), main.Scorer.CHIPS_ADD), 30)
        self.game.cards = [item]
        labels = [label for label, _ in self.game._describe_item(item)]
        self.assertNotIn("Now", labels)

    def test_every_measured_cards_row_reports_its_own_measure(self):
        # Each measured card reads a different thing, so each row names it: the
        # measure's value in brackets is what the payoff was computed from.
        self.game.unlocked_cells = {(x, y) for x in range(3) for y in range(3)}
        cases = (
            (main.Card.COZY, "unlocked units"),
            (main.Card.SYNTHESIZER, "cards held"),
            (main.Card.PAINTING, "of board sell value"),
            (main.Card.ISLAND, "of unlocked units"),
            (main.Card.PILLAR, "blocks in the fullest column"),
        )
        for value, wanted in cases:
            with self.subTest(card=main.Card.name(value)):
                row = self.game._card_payoff_row(value)
                self.assertIsNotNone(row, f"{main.Card.name(value)} has no row")
                self.assertIn(wanted, row)
                self.assertIn("Pays ", row)
                self.assertRegex(row, r"at the (start|end) of the level")

    def test_every_other_card_costs_it_a_whole_x_mult(self):
        self._start(main.Card.STENCIL, main.Card.COUPON)
        self.assertEqual(self.game.score_mult, 4)     # four slots, x4
        self._start(main.Card.STENCIL, main.Card.COUPON, main.Card.MARKET,
                    main.Card.MINESHAFT)
        self.assertEqual(self.game.score_mult, 2)     # one slot left, x2

    def test_a_full_card_area_leaves_it_nothing_to_multiply(self):
        # Every other slot taken: there is no headroom left, so the card pays
        # nothing at all (its gate, exactly like Island with no groups).
        self.game.cards = _own(main.Card.STENCIL, main.Card.COUPON,
                               main.Card.MARKET, main.Card.MINESHAFT,
                               main.Card.GARDEN)
        self.assertEqual(len(self.game.cards), main.MAX_CARDS)
        self.assertEqual(main.cards.stencil_units(self.game), 0)
        self.game.score_mult = 1
        self.game.score_particles.clear()
        self.game._apply_cards()
        self.game._apply_cards_on_finish()
        self.game._flush_run_xmult()
        self.assertEqual(self.game.score_mult, 1)
        self.assertEqual(len(self.game.score_particles), 0)

    def test_essence_no_longer_takes_a_slot_away(self):
        # Essence used to shrink the card area by one. The player may hold any
        # number of cards now (user request: "make the player able to have any
        # number of cards"), so there is no slot to trade: the card's $50 a run
        # and its two Spirit tokens when sold are all it does, and the Stencil
        # beside it counts the same fixed five slots either way.
        self.game.cards = _own(main.Card.STENCIL, main.Card.ESSENCE)
        self._seat_cards()
        self.assertEqual(self.game.max_cards, main.SLOTS_UNLIMITED)
        self.assertEqual(main.cards.stencil_units(self.game), 3)
        self.game.score_mult = 1
        self.game._apply_cards()
        self.game._apply_cards_on_finish()
        self.game._flush_run_xmult()
        self.assertEqual(self.game.score_mult, 4)
        self.assertNotIn("card slot", main.Card.description(main.Card.ESSENCE))

    def test_a_second_stencil_multiplies_by_the_same_number_again(self):
        self._start(main.Card.STENCIL, main.Card.STENCIL)
        self.assertEqual(self.game.score_mult, 25)    # x5 then x5

    def test_the_bank_a_real_run_makes_survives_to_the_finish(self):
        # Stencil is an xMult card, and an xMult a card pays is a run-end
        # calculation (user request: "make all unplayable cards that give xmult
        # apply their xmult at the end of the run"): the bank a run starts with
        # is set up by the reset, and the card's x5 lands in it when the run
        # finishes (see Game._flush_run_xmult).
        self.game.cards = _own(main.Card.STENCIL)
        self._seat_cards()
        self.game.grid[(5, 6)] = main.Block(5, 6, scorer=main.Scorer.START)
        self.game.grid[(6, 7)] = main.Block(6, 7, scorer=main.Scorer.FINISH)

        self.assertTrue(self.game.reset_run())
        self.assertEqual(self.game.run_xmult_pending, 1.0)   # nothing banked yet

        self.game._apply_cards_on_finish()
        self.assertEqual(self.game.run_xmult_pending, 5.0)   # Stencil's x5

        started_at = self.game.score_mult
        self.game._flush_run_xmult()
        self.assertAlmostEqual(self.game.score_mult, started_at * 5)

    def test_a_cut_stencil_does_nothing(self):
        # The Card cutter silences the card's effect, so no xMult lands.
        stencil = main.CardItem(main.Card.STENCIL, 46)
        self.game.cards = [stencil]
        self.game.disabled_card = stencil
        self.game.score_mult = 1
        self.game._apply_cards()
        self.game._apply_cards_on_finish()
        self.game._flush_run_xmult()
        self.assertEqual(self.game.score_mult, 1)


class ClaustrophobiaTests(GameTestCase):
    """Claustrophobia: +3 mult a plain Rect wall on the board, at run start."""

    def _start(self, *values):
        """Own the cards, fire the start of the run, and read the multiplier."""
        self.game.cards = _own(*values)
        self._seat_cards()
        self.game.score_mult = 0
        self.game._apply_cards()

    def test_the_card_data(self):
        self.assertEqual(main.Card.name(main.Card.CLAUSTROPHOBIA),
                         "Claustrophobia")
        self.assertEqual(main.Card.PRICES[main.Card.CLAUSTROPHOBIA], 40)
        self.assertEqual(main.Card.rarity_name(main.Card.CLAUSTROPHOBIA), "Rare")
        self.assertTrue(main.Card.comment(main.Card.CLAUSTROPHOBIA))
        self.assertIn("3 mult", main.Card.description(main.Card.CLAUSTROPHOBIA))
        self.assertIn("Rect", main.Card.description(main.Card.CLAUSTROPHOBIA))
        # A measured card like the classic ones: it pays at the START of a run,
        # where the board it counts is the board the run will play.
        self.assertEqual(components.named_card_phase(main.Card.CLAUSTROPHOBIA),
                         "start")

    def test_three_mult_for_every_plain_wall(self):
        self.game.grid = {(x, 1): main.Block(x, 1) for x in range(4)}
        self.assertEqual(main.cards.plain_rect_count(self.game), 4)

        self._start(main.Card.CLAUSTROPHOBIA)

        self.assertEqual(self.game.score_mult, 12)      # 4 x 3
        self.assertEqual(len(self.game.score_particles), 1)

    def test_only_plain_rects_count(self):
        # A wall with an EFFECT, a wall with a SCORER, and another SHAPE are
        # each something more than plain, so only the bare Rect pays.
        self.game.grid = {
            (0, 1): main.Block(0, 1),                                # plain
            (1, 1): main.Block(1, 1, effects=[main.Effect.BOUNCY]),
            (2, 1): main.Block(2, 1, scorer=main.Scorer.CHIPS_ADD),
            (3, 1): main.Block(3, 1, shape=main.Shape.CIRCLE),
        }
        self.assertEqual(main.cards.plain_rect_count(self.game), 1)

        self._start(main.Card.CLAUSTROPHOBIA)

        self.assertEqual(self.game.score_mult, 3)

    def test_a_plain_rect_with_a_start_or_finish_role_is_not_plain(self):
        # The run's roles are Rect blocks with a scorer, so they never count:
        # the card cannot be paid for by the two blocks every board has.
        start = main.Block(1, 1, scorer=main.Scorer.START)
        finish = main.Block(2, 1, scorer=main.Scorer.FINISH)
        self.game.grid = {(1, 1): start, (2, 1): finish}

        self.assertEqual(main.cards.plain_rect_count(self.game), 0)
        self._start(main.Card.CLAUSTROPHOBIA)
        self.assertEqual(self.game.score_mult, 0)

    def test_only_the_board_counts_not_the_inventory(self):
        # "on the board": a wall waiting in the inventory is not crowding the
        # marble box, so it pays nothing.
        self.game.grid = {}
        self.game.toolbox.add(main.BlockItem(0, 0, main.Shape.RECT,
                                             main.Effect.NONE, main.Scorer.NONE,
                                             0, 12, "Wall"))

        self.assertEqual(main.cards.plain_rect_count(self.game), 0)
        self._start(main.Card.CLAUSTROPHOBIA)
        self.assertEqual(self.game.score_mult, 0)
        self.assertEqual(len(self.game.score_particles), 0)

    def test_the_locked_squares_own_walls_do_not_count(self):
        # A locked board is drawn as walls the GAME generates around the locked
        # region; they never sit in the grid, so they are not the player's
        # walls and the card does not pay for them.
        self.game._reset_board_to_start()
        self.game.grid = {}

        self.assertEqual(main.cards.plain_rect_count(self.game), 0)
        self._start(main.Card.CLAUSTROPHOBIA)
        self.assertEqual(self.game.score_mult, 0)

    def test_an_empty_board_pays_nothing_at_all(self):
        self.game.grid = {}

        self._start(main.Card.CLAUSTROPHOBIA)

        self.assertEqual(self.game.score_mult, 0)       # the card's gate
        self.assertEqual(len(self.game.score_particles), 0)

    def test_a_cut_card_pays_nothing(self):
        card = main.CardItem(main.Card.CLAUSTROPHOBIA, 40)
        self.game.cards = [card]
        self.game.disabled_card = card
        self.game.grid = {(x, 1): main.Block(x, 1) for x in range(4)}
        self.game.score_mult = 0

        self.game._apply_cards()

        self.assertEqual(self.game.score_mult, 0)

    def test_it_pays_every_run(self):
        self.game.grid = {(1, 1): main.Block(1, 1)}
        self.game.cards = _own(main.Card.CLAUSTROPHOBIA)
        self._seat_cards()
        for _ in range(3):
            self.game.score_mult = 0
            self.game._apply_cards()
            self.assertEqual(self.game.score_mult, 3)

