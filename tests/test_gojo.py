"""Satoru Gojo: infinite marbles, and every marble obtained counts double.

User request: "add a card, 'Satoru Gojo' (legendary): you can have infinite
marbles. Double quantity of all marbles obtained." (unplayable), comment
"DOMAIN EXPANSION: INFINITE MARBLES!!!".

The card reaches the one marble rule nothing else touched — the COLUMN's
capacity (MARBLE_COLUMN_CAPACITY) — and it doubles what every door hands over.
Both are one question each on the game (Game.marble_column_free /
Game.marble_grant_count), so no marble door can be left out of either.
"""

from tests.game_test_case import *  # noqa: F401,F403


def _own(*values):
    """Card items for the given whole cards, at their catalog prices."""
    return [main.CardItem(value, main.Card.PRICES[value]) for value in values]


class GojoCatalogueTests(GameTestCase):
    """Its row in the catalogue, and the way it reads."""

    def test_the_card_is_in_the_catalogue(self):
        value = main.Card.SATORU_GOJO
        self.assertEqual(main.Card.name(value), "Satoru Gojo")
        self.assertEqual(main.Card.comment(value),
                         "DOMAIN EXPANSION: INFINITE MARBLES!!!")
        self.assertIn(value, main.Card.ORDER)
        self.assertGreater(main.Card.PRICES[value], 0)
        self.assertIn(value, main.Card.GLYPHS)
        self.assertIn(value, main.Card.COLORS)
        # A whole card: nothing to split it into and no hidden scorer.
        self.assertIsNone(components.card_scorer(value))
        self.assertIsNone(components.match_group_card_meta(value))

    def test_it_is_legendary_and_the_dearest_card_in_the_game(self):
        value = main.Card.SATORU_GOJO
        self.assertEqual(main.Card.rarity(value), components.Rarity.LEGENDARY)
        self.assertEqual(main.Card.rarity_name(value), "Legendary")
        # The band its price sits in is Legendary too, which is the one rarity
        # rule (see Rarity.from_price).
        self.assertEqual(main.Card.rarity(value),
                         components.Rarity.from_price(main.Card.PRICES[value]))
        others = [main.Card.PRICES[card] for card in main.Card.ORDER
                  if card != value]
        self.assertGreater(main.Card.PRICES[value], max(others))

    def test_its_line_states_both_rules_from_their_own_numbers(self):
        value = main.Card.SATORU_GOJO
        line = main.Card.description(value)
        self.assertIn("any number of marbles", line)
        self.assertIn(f"multiplied by {main.MAGNITUDES.GOJO_MARBLE_MULTIPLIER:g}",
                      line)
        # It is unplayable like every whole card: it pays by being owned.
        item = _own(value)[0]
        self.assertIn(main.Keyword.UNPLAYABLE, main.Keyword.of(item))

    def test_it_has_icon_art_of_its_own(self):
        art = main.ui._build_whole_card_art(main.Card.SATORU_GOJO)
        self.assertGreater(art.get_bounding_rect().width, 0)


class GojoMarbleColumnTests(GameTestCase):
    """The column never fills, so nothing is withheld and no pick is refused."""

    def _fill_column(self, count=main.MARBLE_COLUMN_CAPACITY):
        self.game.hole_marble = None
        self.game.marbles_owned = [main.MarbleType.VANILLA] * count
        self.game.sync_marble_column()
        return self.game

    def test_a_full_column_no_longer_withholds_a_marble(self):
        self._fill_column()
        self.assertEqual(self.game.marble_column_free(), 0)
        # The card lifts the cap...
        self.game.cards = _own(main.Card.SATORU_GOJO)
        self.assertEqual(self.game.marble_column_free(),
                         main.MARBLE_COLUMN_UNLIMITED)

        taken, message = self.game._receive_pack_item(
            main.MarbleItem(main.MarbleType.GUM_BALL, 1))

        self.assertTrue(taken)
        self.assertNotIn("full", message)
        # ...so the marble really is kept: the tray grows past the capacity (by
        # the two copies the card doubles one into).
        self.assertEqual(len(self.game.column_marbles()),
                         main.MARBLE_COLUMN_CAPACITY
                         + main.MAGNITUDES.GOJO_MARBLE_MULTIPLIER)
        self.assertEqual(self.game.column_marbles()[-1], main.MarbleType.GUM_BALL)

    def test_a_pick_past_the_cap_keeps_every_copy(self):
        self._fill_column(main.MARBLE_COLUMN_CAPACITY - 1)
        self.game.cards = _own(main.Card.SATORU_GOJO)

        taken, message = self.game._receive_pack_item(
            main.MarbleItem(main.MarbleType.GUM_BALL, 3))

        self.assertTrue(taken)
        self.assertNotIn("column is full", message)
        # Three copies, doubled by the card (see the doubling tests below).
        copies = 3 * main.MAGNITUDES.GOJO_MARBLE_MULTIPLIER
        self.assertEqual(len(self.game.column_marbles()),
                         main.MARBLE_COLUMN_CAPACITY - 1 + copies)

    def test_the_strip_still_shows_fifteen_slots_and_counts_the_whole_tray(self):
        # The bar's width is not the tray's limit: the sockets stay 15 wide and
        # the caption counts what is really held.
        self.game.cards = _own(main.Card.SATORU_GOJO)
        self._fill_column(main.MARBLE_COLUMN_CAPACITY + 5)
        self.assertEqual(self.game.marble_column.capacity,
                         main.MARBLE_COLUMN_CAPACITY)
        self.assertEqual(self.game.marble_column.used,
                         main.MARBLE_COLUMN_CAPACITY)
        self.assertEqual(len(self.game.column_marbles()),
                         main.MARBLE_COLUMN_CAPACITY + 5)
        # ...and the bar draws it without raising.
        self.game.screen.fill(main.BLACK)
        main.ui.draw_marble_column(self.game)

    def test_the_pack_overlay_stops_warning_about_lost_marbles(self):
        self._fill_column(main.MARBLE_COLUMN_CAPACITY - 1)
        option = main.MarbleItem(main.MarbleType.GUM_BALL, 3)
        self.assertGreater(main.ui.marble_pick_loss(self.game, option), 0)

        self.game.cards = _own(main.Card.SATORU_GOJO)

        self.assertEqual(main.ui.marble_pick_loss(self.game, option), 0)

    def test_without_the_card_the_cap_still_holds(self):
        self._fill_column()
        self.assertEqual(self.game.marble_column_free(), 0)
        taken, message = self.game._receive_pack_item(
            main.MarbleItem(main.MarbleType.GUM_BALL, 1))
        self.assertFalse(taken)
        self.assertIn("column is full", message)


class GojoDoublingTests(GameTestCase):
    """Every marble obtained is multiplied by the card's own number."""

    def test_a_marble_pack_pick_hands_over_double(self):
        self.game.hole_marble = None
        self.game.marbles_owned = []
        self.game.sync_marble_column()
        self.game.cards = _own(main.Card.SATORU_GOJO)

        taken, _message = self.game._receive_pack_item(
            main.MarbleItem(main.MarbleType.GUM_BALL, 3))

        self.assertTrue(taken)
        self.assertEqual(
            len(self.game.column_marbles()),
            3 * main.MAGNITUDES.GOJO_MARBLE_MULTIPLIER)

    def test_the_marble_bag_hands_over_double(self):
        self.game.cards = _own(main.Card.MARBLE_BAG, main.Card.SATORU_GOJO)
        self.game.hole_marble = None
        self.game.marbles_owned = [main.MarbleType.VANILLA,
                                   main.MarbleType.GLASS_BALL]
        self.game.sync_marble_column()

        dealt = self.game._deal_marble_bag()

        expected = (main.MAGNITUDES.MARBLE_BAG_COPIES
                    * main.MAGNITUDES.GOJO_MARBLE_MULTIPLIER)
        self.assertEqual(dealt, [main.MarbleType.GLASS_BALL] * expected)
        self.assertEqual(self.game.marbles_owned.count(main.MarbleType.GLASS_BALL),
                         1 + expected)

    def test_without_the_card_a_grant_is_what_it_says(self):
        self.game.hole_marble = None
        self.game.marbles_owned = []
        self.game.sync_marble_column()

        taken, _message = self.game._receive_pack_item(
            main.MarbleItem(main.MarbleType.GUM_BALL, 3))

        self.assertTrue(taken)
        self.assertEqual(len(self.game.column_marbles()), 3)

    def test_the_multiplier_is_one_question_the_doors_share(self):
        # One door-agnostic answer, so a new marble source doubles by asking it
        # and no source can be forgotten (see Game.marble_grant_count).
        self.assertEqual(self.game.marble_grant_count(1), 1)
        self.game.cards = _own(main.Card.SATORU_GOJO)
        self.assertEqual(self.game.marble_grant_count(1),
                         main.MAGNITUDES.GOJO_MARBLE_MULTIPLIER)
        self.assertEqual(self.game.marble_grant_count(0), 0)

    def test_a_disabled_card_lifts_nothing(self):
        # The Card cutter trial silences a card for the run (see Game._has_card),
        # and the column it widened closes with it.
        self.game.cards = _own(main.Card.SATORU_GOJO)
        self.assertFalse(self.game._card_disabled(self.game.cards[0]))
        self.game._card_disabled = lambda card: True
        self.assertFalse(self.game.has_infinite_marbles())
        self.game.hole_marble = None
        self.game.marbles_owned = [main.MarbleType.VANILLA] * 15
        self.game.sync_marble_column()
        self.assertEqual(self.game.marble_column_free(), 0)
