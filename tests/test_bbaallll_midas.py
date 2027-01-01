"""The bbaallll and Midas Ball marbles.

User request: "add a rare ball, 'bbaallll': duplicates every 3 seconds. add an
epic ball, 'midas ball': every 5th block the marble touches becomes temporarily
golden for that LEVEL (if this marble touches a block that is about to be
golden, the golden effect is applied on that touch.)"
"""

from tests.game_test_case import *


class BbaallllMidasTests(GameTestCase):
    def _marble(self, marble_type, chips=10, mult=2, position=(300, 300)):
        marble = self._add_marble(position)
        main._configure_marble_type(marble, marble_type)
        marble.chips = chips
        marble.mult = mult
        return marble

    def _score_off(self, marble, block):
        """One fresh scoring contact of ``marble`` with ``block``."""
        self.game.run_active = True
        marble.collisions_this_tick = [block]
        marble.collisions_last_tick = []
        self.game._handle_block_contacts([block])

    def _chip_block(self, cell, amount=10):
        block = main.Block(cell[0], cell[1], shape=main.Shape.RECT,
                           scorer=main.Scorer.CHIPS_ADD,
                           scorer_amount=amount)
        block.triggers_left = 1
        self.game.grid[cell] = block
        return block

    def test_the_catalogue_rows(self):
        self.assertEqual(main.MarbleType.name(main.MarbleType.BBAALLLL),
                         "Bbaallll")
        self.assertEqual(main.MarbleType.name(main.MarbleType.MIDAS_BALL),
                         "Midas Ball")
        self.assertEqual(main.marble_rarity(main.MarbleType.BBAALLLL),
                         main.Rarity.RARE)
        self.assertEqual(main.marble_rarity(main.MarbleType.MIDAS_BALL),
                         main.Rarity.EPIC)
        self.assertIn("3 seconds",
                      main.MarbleType.description(main.MarbleType.BBAALLLL))
        self.assertIn("5th",
                      main.MarbleType.description(main.MarbleType.MIDAS_BALL))
        self.assertIn("golden",
                      main.MarbleType.description(main.MarbleType.MIDAS_BALL))
        self.assertEqual(
            main.marble_stats(main.MarbleType.BBAALLLL)["duplicate_period"],
            3.0)
        self.assertEqual(
            main.marble_stats(main.MarbleType.MIDAS_BALL)["gild_period"], 5)

    def test_bbaallll_duplicates_every_three_seconds(self):
        marble = self._marble(main.MarbleType.BBAALLLL, chips=12, mult=3)
        marble.velocity = np.array([25.0, -10.0])
        self.assertEqual(marble.duplicate_period, 3.0)

        self.game._update_marble_duplication(2.9)
        self.assertEqual(len(self.game.marbles), 1)
        self.game._update_marble_duplication(0.1)
        self.assertEqual(len(self.game.marbles), 2)

        copy = self.game.marbles[1]
        self.assertEqual(copy.marble_type, main.MarbleType.BBAALLLL)
        self.assertEqual(copy.duplicate_period, 3.0)
        self.assertEqual(copy.duplicate_timer, 0.0)
        self.assertEqual((copy.chips, copy.mult), (12, 3))
        self.assertTrue(np.allclose(copy.velocity, marble.velocity))

    def test_each_bbaallll_copy_keeps_duplicating(self):
        self._marble(main.MarbleType.BBAALLLL)
        self.game._update_marble_duplication(3.0)
        self.assertEqual(len(self.game.marbles), 2)
        self.game._update_marble_duplication(3.0)
        self.assertEqual(len(self.game.marbles), 4)
        self.game._update_marble_duplication(30.0)
        self.assertLessEqual(len(self.game.marbles), main.MAX_MARBLES)

    def test_the_frame_update_runs_the_duplication_clock(self):
        marble = self._marble(main.MarbleType.BBAALLLL)
        marble.duplicate_timer = 3.0 - main.DT / 2
        self.game.run_active = True
        with mock.patch.object(marble.physics, "update"):
            self.game.update()
        self.assertEqual(len(self.game.marbles), 2)

    def test_midas_gilds_every_fifth_block_and_pays_golden_on_that_touch(self):
        marble = self._marble(main.MarbleType.MIDAS_BALL)
        blocks = [self._chip_block((i + 1, 1), 10) for i in range(6)]
        scores = []
        for index, block in enumerate(blocks):
            self.game.score_chips = 0
            self._score_off(marble, block)
            scores.append(self.game.score_chips)
            if index == 4:
                self.assertEqual(main.Quality.of(block), main.Quality.GOLDEN)
                self.assertTrue(block.midas_golden)
                self.assertEqual(block.scorer_amount, 20)
            else:
                self.assertEqual(main.Quality.of(block), main.Quality.NORMAL)
                self.assertFalse(block.midas_golden)
        self.assertEqual(scores[:4], [10, 10, 10, 10])
        self.assertEqual(scores[4], 20)
        self.assertEqual(scores[5], 10)

    def test_midas_gilding_doubles_the_blocks_other_magnitudes(self):
        marble = self._marble(main.MarbleType.MIDAS_BALL)
        for i in range(4):
            self._score_off(marble, self._chip_block((i + 1, 1), 10))
        block = self._chip_block((8, 1), 10)
        block.effects = [main.Effect.PISTON]
        block.effect_amounts = {main.Effect.PISTON: 100.0}
        self._score_off(marble, block)
        self.assertEqual(main.Quality.of(block), main.Quality.GOLDEN)
        self.assertEqual(block.effect_amounts[main.Effect.PISTON], 200.0)

    def test_midas_leaves_an_already_golden_block_alone(self):
        marble = self._marble(main.MarbleType.MIDAS_BALL)
        for i in range(4):
            self._score_off(marble, self._chip_block((i + 1, 1), 10))
        block = self._chip_block((8, 1), 20)
        block.quality = main.Quality.GOLDEN
        self._score_off(marble, block)
        self.assertEqual(main.Quality.of(block), main.Quality.GOLDEN)
        self.assertFalse(block.midas_golden)
        self.assertEqual(block.scorer_amount, 20)

    def test_the_level_boundary_ends_the_golden_effect(self):
        marble = self._marble(main.MarbleType.MIDAS_BALL)
        for i in range(4):
            self._score_off(marble, self._chip_block((i + 1, 1), 10))
        block = self._chip_block((8, 1), 10)
        self._score_off(marble, block)
        self.assertTrue(block.midas_golden)
        self.assertEqual(block.scorer_amount, 20)

        self.game._end_midas_golden()
        self.assertFalse(block.midas_golden)
        self.assertEqual(main.Quality.of(block), main.Quality.NORMAL)
        self.assertEqual(block.scorer_amount, 10)

    def test_resetting_the_roll_undoes_a_gilding_from_that_roll(self):
        marble = self._marble(main.MarbleType.MIDAS_BALL)
        blocks = [self._chip_block((i + 1, 1), 10) for i in range(5)]
        snapshot = self.game._roll_snapshot()
        for block in blocks:
            self._score_off(marble, block)
        target = blocks[4]
        self.assertTrue(target.midas_golden)
        self.assertEqual(target.scorer_amount, 20)

        self.game._restore_roll(snapshot)
        restored = self.game.grid[(5, 1)]
        self.assertFalse(restored.midas_golden)
        self.assertEqual(main.Quality.of(restored), main.Quality.NORMAL)
        self.assertEqual(restored.scorer_amount, 10)

    def test_the_level_cycle_reverts_the_block_before_it_is_swept(self):
        marble = self._marble(main.MarbleType.MIDAS_BALL)
        for i in range(4):
            self._score_off(marble, self._chip_block((i + 1, 1), 10))
        block = self._chip_block((8, 1), 10)
        self._score_off(marble, block)
        self.assertTrue(block.midas_golden)

        self.game._cycle_deck()

        self.assertFalse(block.midas_golden)
        self.assertEqual(main.Quality.of(block), main.Quality.NORMAL)
        self.assertEqual(block.scorer_amount, 10)

    def test_a_save_round_trip_keeps_the_level_scoped_gilding(self):
        marble = self._marble(main.MarbleType.MIDAS_BALL)
        for i in range(4):
            self._score_off(marble, self._chip_block((i + 1, 1), 10))
        block = self._chip_block((8, 1), 10)
        self._score_off(marble, block)
        self.assertTrue(block.midas_golden)

        restored = save_system._deserialize_item(
            save_system._serialize_item(block))

        self.assertTrue(restored.midas_golden)
        self.assertEqual(main.Quality.of(restored), main.Quality.GOLDEN)
        self.assertEqual(restored.scorer_amount, 20)
        self.game._restore_midas_golden_block(restored)
        self.assertFalse(restored.midas_golden)
        self.assertEqual(main.Quality.of(restored), main.Quality.NORMAL)
        self.assertEqual(restored.scorer_amount, 10)
