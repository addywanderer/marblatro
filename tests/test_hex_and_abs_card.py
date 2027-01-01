"""Hex Ball and the "|" absolute-value card.

User requests: "add a legendary marble, 'hex ball': every second hit block, the
magnitudes of all parts of that block (effects and scorer) are multiplied by
-1.5." and "add an unplayable card, '|' (legendary): '|x| ^ |.||'. The total
score is taken the absolute value of and then raised to the power of 1.11, where
1.11 is NOT a magnitude."
"""

from tests.game_test_case import *


class HexBallTests(GameTestCase):
    def _marble(self):
        marble = self._add_marble()
        main._configure_marble_type(marble, main.MarbleType.HEX_BALL)
        return marble

    def _touch(self, marble, block):
        self.game.run_active = True
        marble.collisions_this_tick = [block]
        marble.collisions_last_tick = []
        self.game._handle_block_contacts([block])

    def _block(self, cell, amount=10, effects=(), effect_amounts=None):
        block = main.Block(cell[0], cell[1], scorer=main.Scorer.CHIPS_ADD,
                           scorer_amount=amount, effects=list(effects),
                           effect_amounts=dict(effect_amounts or {}))
        block.triggers_left = 1
        self.game.grid[cell] = block
        return block

    def test_the_catalogue_row(self):
        value = main.MarbleType.HEX_BALL
        self.assertEqual(main.MarbleType.name(value), "Hex Ball")
        self.assertEqual(main.marble_rarity(value), main.Rarity.LEGENDARY)
        self.assertIn(value, main.MarbleType.ORDER)
        self.assertEqual(main.marble_stats(value)["hex_period"], 2)
        self.assertIn("-1.5", main.MarbleType.description(value))

    def test_every_second_hit_block_is_multiplied_by_minus_one_point_five(self):
        marble = self._marble()
        blocks = [self._block((i + 1, 1), 10) for i in range(4)]
        for block in blocks:
            self._touch(marble, block)
        self.assertEqual([block.scorer_amount for block in blocks],
                         [10, -15, 10, -15])

    def test_all_parts_of_the_block_are_scaled(self):
        marble = self._marble()
        self._touch(marble, self._block((1, 1), 10))
        target = self._block((2, 1), 20,
                             effects=[main.Effect.PISTON],
                             effect_amounts={main.Effect.PISTON: 100.0})
        self._touch(marble, target)
        self.assertEqual(target.scorer_amount, -30)
        self.assertEqual(target.effect_amounts[main.Effect.PISTON], -150.0)

    def test_a_roll_reset_undoes_the_hexing(self):
        marble = self._marble()
        blocks = [self._block((i + 1, 1), 10) for i in range(2)]
        snapshot = self.game._roll_snapshot()
        for block in blocks:
            self._touch(marble, block)
        self.assertEqual(blocks[1].scorer_amount, -15)

        self.game._restore_roll(snapshot)
        restored = self.game.grid[(2, 1)]
        self.assertEqual(restored.scorer_amount, 10)


class AbsoluteCardTests(GameTestCase):
    def _card(self, live=True):
        card = main.CardItem(main.Card.ABS_CARD,
                             main.Card.PRICES[main.Card.ABS_CARD])
        self.game.cards = [card]
        if live:
            self._seat_cards()
        return card

    def test_the_catalogue_row(self):
        value = main.Card.ABS_CARD
        self.assertEqual(main.Card.name(value), "|")
        self.assertEqual(main.Card.rarity(value), main.Rarity.LEGENDARY)
        self.assertEqual(main.Card.description(value), "|x| ^ |.||")
        self.assertIn(value, main.Card.ORDER)
        self.assertEqual(main.ABS_CARD_EXPONENT, 1.11)
        card = main.CardItem(value, main.Card.PRICES[value])
        self.assertIn(main.Keyword.UNPLAYABLE, main.Keyword.of(card))
        self.assertIn(main.Keyword.PERSISTENT, main.Keyword.of(card))

    def test_the_power_is_not_a_magnitude(self):
        value = main.Card.ABS_CARD
        self.assertNotIn(value, main.Card.MAGNITUDES)
        card = main.CardItem(value, main.Card.PRICES[value])
        self.assertEqual(card.magnitude_slots(), ())
        self.assertFalse(main.components.has_magnitude(card))

    def test_the_total_becomes_the_absolute_value_raised_to_1_point_11(self):
        marble = self._add_marble()
        marble.chips = 3.0
        marble.mult = -4.0
        self.game.score_banked = 0.0
        self.game.marbles = [marble]
        raw = self.game._compute_total_score()
        self.assertLess(raw, 0.0)

        self._card()
        expected = abs(raw) ** 1.11
        self.assertAlmostEqual(self.game._compute_total_score(), expected)

    def test_the_card_only_works_while_on_the_board(self):
        marble = self._add_marble()
        marble.chips = 5.0
        marble.mult = 2.0
        self.game.score_banked = 0.0
        self.game.marbles = [marble]
        raw = self.game._compute_total_score()

        self._card(live=False)
        self.assertAlmostEqual(self.game._compute_total_score(), raw)
        self._seat_cards()
        self.assertAlmostEqual(self.game._compute_total_score(),
                               abs(raw) ** 1.11)
