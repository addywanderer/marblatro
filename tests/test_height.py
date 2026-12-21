"""The HEIGHT rule: a block's magnitudes grow with the rows above the Start.

User request: "If a block is located 'n' units above the start block, where n
can be negative, multiply all of its magnitudes (this includes its effect and
scorer magnitudes, along with its modifiers' magnitudes) by (1 + n/
HEIGHT_MAGNITUDE_MULTIPLIER), where HEIGHT_MAGNITUDE_MULTIPLIER starts at 0.04
at the beginning of the game."

``n`` is read UP the screen (rows grow downward): a block one row above the
Start is worth 1.04x, one row below 0.96x, and a block level with it pays exactly
what its parts say. The factor reaches the scorer's magnitude (through
Game._resonant_amount), the effect magnitudes physics pulls with (see
Block.effective_effect_magnitude) and a modifier's magnitude (see
Game._apply_item_buffs), and it is DERIVED from the board rather than stored on a
save.
"""

from tests.game_test_case import *  # noqa: F401,F403


class HeightCase(GameTestCase):
    """A start block on a known row, and a helper to stand a block above it."""

    START_ROW = 8

    def setUp(self):
        super().setUp()
        self.game.grid[(5, self.START_ROW)] = main.Block(
            5, self.START_ROW, scorer=main.Scorer.START)

    def _block(self, row, scorer=main.Scorer.CHIPS_ADD, amount=30, effects=None):
        """A block standing on ``row``, refreshed the way a placement refreshes it."""
        block = main.Block(6, row, scorer=scorer, scorer_amount=amount,
                           effects=effects)
        self.game.grid[(6, row)] = block
        block.height_factor = self.game.height_factor(block)
        return block


class HeightFactorTests(HeightCase):
    """The arithmetic: one rate, read off the lowest START block's row."""

    def test_the_rate_starts_at_the_catalogue_value(self):
        self.assertEqual(main.HEIGHT_MAGNITUDE_MULTIPLIER, 0.04)
        self.assertEqual(main.Game().height_magnitude_multiplier,
                         main.HEIGHT_MAGNITUDE_MULTIPLIER)

    def test_a_block_level_with_the_start_has_no_bonus(self):
        block = self._block(self.START_ROW)

        self.assertEqual(self.game.height_factor(block), 1.0)
        self.assertEqual(self.game.height_reference_row(), self.START_ROW)

    def test_rows_above_the_start_are_worth_more_and_rows_below_less(self):
        above = self._block(self.START_ROW - 1)
        two_up = self._block(self.START_ROW - 2)
        below = main.Block(6, self.START_ROW + 1)
        self.game.grid[(6, self.START_ROW + 1)] = below

        self.assertAlmostEqual(self.game.height_factor(above), 1.04)
        self.assertAlmostEqual(self.game.height_factor(two_up), 1.08)
        self.assertAlmostEqual(self.game.height_factor(below), 0.96)

    def test_the_factor_is_floored_rather_than_going_negative(self):
        far = main.Block(5, self.START_ROW + 200)

        self.assertAlmostEqual(self.game.height_factor(far),
                               main.MIN_HEIGHT_FACTOR)

    def test_with_no_start_block_there_is_no_height_rule(self):
        # Nothing to measure from: every block pays exactly what its parts say,
        # rather than being measured off the board's bottom row.
        self.game.grid.pop((5, self.START_ROW))
        block = main.Block(5, 0)

        self.assertIsNone(self.game.height_reference_row())
        self.assertEqual(self.game.height_factor(block), 1.0)

    def test_the_lowest_start_block_is_the_yardstick(self):
        # A spare Start block hangs above the one a run is released from; the
        # LOWER of the two is the row everything is measured against.
        self.game.grid[(5, self.START_ROW - 3)] = main.Block(
            5, self.START_ROW - 3, scorer=main.Scorer.START)
        block = self._block(self.START_ROW - 1)

        self.assertEqual(self.game.height_reference_row(), self.START_ROW)
        self.assertAlmostEqual(self.game.height_factor(block), 1.04)


class HeightPayoffTests(HeightCase):
    """What the factor multiplies: the scorer, the effects and the modifiers."""

    def test_the_scorer_magnitude_is_paid_at_its_height(self):
        block = self._block(self.START_ROW - 2, amount=100)
        marble = self._add_marble()
        marble.chips, marble.mult = 0, 1

        paid = self.game._apply_block_score_effect(marble, block)

        self.assertTrue(paid)
        self.assertAlmostEqual(self.game.score_chips, 108.0)

    def test_a_block_below_the_start_pays_less(self):
        block = self._block(self.START_ROW + 1, amount=100)
        marble = self._add_marble()
        marble.chips, marble.mult = 0, 1

        self.game._apply_block_score_effect(marble, block)

        self.assertAlmostEqual(self.game.score_chips, 96.0)

    def test_an_effect_magnitude_is_pulled_at_its_height(self):
        block = self._block(self.START_ROW - 2,
                            effects=[main.Effect.PISTON])
        block.effect_amounts = {main.Effect.PISTON: 100}

        self.assertEqual(block.effect_magnitude(main.Effect.PISTON), 100)
        self.assertAlmostEqual(
            block.effective_effect_magnitude(main.Effect.PISTON), 108.0)

    def test_a_modifier_magnitude_is_paid_at_the_block_s_height(self):
        block = self._block(self.START_ROW - 2)
        main.Modifier.add(block, main.Modifier.BUFF_MULT, 1)
        self.game.score_mult = 0

        self.game._apply_item_buffs()

        self.assertAlmostEqual(self.game.score_mult,
                               main.MAGNITUDES.BUFF_MULT * 1.08)

    def test_placing_a_block_records_its_height(self):
        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.CHIPS_ADD, 10, 20, "Chips")
        self.game.toolbox.add(item)
        self.game.ensure_board_cells()
        self.game._equip_block(item)

        self.assertTrue(self.game._place_block_at(5, self.START_ROW - 1))

        placed = self.game.grid[(5, self.START_ROW - 1)]
        self.assertAlmostEqual(placed.height_factor, 1.04)

    def test_a_new_level_refreshes_every_block(self):
        block = main.Block(5, 2, scorer=main.Scorer.CHIPS_ADD, scorer_amount=10)
        self.game.grid[(5, 2)] = block
        self.assertEqual(block.height_factor, 1.0)

        self.game._refresh_height_factors()

        self.assertAlmostEqual(block.height_factor,
                               self.game.height_factor(block))
        self.assertGreater(block.height_factor, 1.0)

    def test_the_sidebar_states_the_height_bonus(self):
        above = self._block(self.START_ROW - 2, amount=10)
        level_block = self._block(self.START_ROW, amount=10)

        rows = dict(self.game._describe_item(above))

        self.assertIn("Height", rows)
        self.assertIn("2 rows above", rows["Height"])
        self.assertNotIn("Height", dict(self.game._describe_item(level_block)))


class JokerHeightTests(HeightCase):
    """The Joker whole card raises the rate every block's height is paid at.

    User request: "make the 'joker' card have the 'legendary' rarity and make it
    increase the buff per row above the start block that blocks get (which starts
    at 0.04) by 0.02. for example, a block that normally gives +4 mult that is
    placed 1 row above the start block will give 4 * 1.04 = 4.16 mult, but with 1
    joker card, it will give 4 * (1 + 0.04 + 0.02) = 4.24 mult instead".
    """

    def _joker(self, count=1):
        """Own ``count`` Jokers, standing on the board (they apply there)."""
        for _ in range(count):
            self.game._adopt_card(main.CardItem(
                main.Card.JOKER, main.Card.PRICES[main.Card.JOKER]))
        return [self.game.item_cell(card) for card in self.game.cards]

    def test_a_joker_is_legendary(self):
        self.assertEqual(main.Card.rarity(main.Card.JOKER),
                         main.Rarity.LEGENDARY)

    def test_one_joker_raises_the_rate_by_its_own_magnitude(self):
        self.assertEqual(main.MAGNITUDES.JOKER_HEIGHT_BONUS, 0.02)
        block = self._block(self.START_ROW - 1)
        self.assertAlmostEqual(self.game.height_factor(block), 1.04)

        self._joker()

        self.assertAlmostEqual(self.game.height_factor(block), 1.06)
        self.assertAlmostEqual(self.game.height_factor(self._block(
            self.START_ROW - 2)), 1.12)

    def test_the_joker_stacks_per_copy(self):
        block = self._block(self.START_ROW - 1)

        self._joker(2)

        self.assertAlmostEqual(self.game.height_factor(block), 1.08)

    def test_the_example_block_pays_4_24_mult_with_one_joker(self):
        block = self._block(self.START_ROW - 1, scorer=main.Scorer.MULT_ADD,
                            amount=4)
        marble = self._add_marble()
        marble.chips, marble.mult = 0, 1
        self.game.score_mult = 0
        self.game._apply_block_score_effect(marble, block)
        self.assertAlmostEqual(self.game.score_mult, 4.16)

        self._joker()
        block = self._block(self.START_ROW - 1, scorer=main.Scorer.MULT_ADD,
                            amount=4)
        self.game.score_mult = 0
        self.game._apply_block_score_effect(marble, block)

        self.assertAlmostEqual(self.game.score_mult, 4.24)

    def test_a_joker_in_the_deck_changes_nothing(self):
        block = self._block(self.START_ROW - 1)
        joker = main.CardItem(main.Card.JOKER,
                              main.Card.PRICES[main.Card.JOKER])
        self.game.cards.append(joker)
        self.game.set_item_cell(joker, None)

        self.assertAlmostEqual(self.game.height_factor(block), 1.04)

    def test_gaining_and_losing_a_joker_refreshes_standing_blocks(self):
        block = self._block(self.START_ROW - 1)
        self.assertAlmostEqual(block.height_factor, 1.04)

        self._joker()

        self.assertAlmostEqual(block.height_factor, 1.06)
        self.game.cards.clear()
        self.game._refresh_height_factors()
        self.assertAlmostEqual(block.height_factor, 1.04)


class HeightSaveTests(HeightCase):
    """The RATE rides through a save; the per-block FACTORS are re-derived."""

    def test_the_rate_survives_a_save_and_a_load(self):
        self.game.save_slot = 3
        self.game.height_magnitude_multiplier = 0.25
        save_system.save_game(self.game)

        fresh = main.Game()
        fresh.title_screen = False
        fresh.trials_enabled = False
        save_system.load_slot(fresh, 3)

        self.assertEqual(fresh.height_magnitude_multiplier, 0.25)
        # An old save with none of the keys reads as an untouched game.
        self.assertEqual(main.Game().height_magnitude_multiplier,
                         main.HEIGHT_MAGNITUDE_MULTIPLIER)
