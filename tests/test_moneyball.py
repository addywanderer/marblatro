"""Moneyball: $1 every time it collides with a block.

User request: "add a marble, 'moneyball' (unusual): gain $1 any time this
marble collides with a block."
"""

from tests.game_test_case import *


class MoneyballTests(GameTestCase):
    def _marble(self, marble_type=main.MarbleType.MONEYBALL):
        marble = self._add_marble()
        main._configure_marble_type(marble, marble_type)
        return marble

    def _touch(self, marble, block):
        self.game.run_active = True
        marble.collisions_this_tick = [block]
        marble.collisions_last_tick = []
        self.game._handle_block_contacts([block])

    def _block(self, cell=(1, 1), scorer=main.Scorer.NONE):
        block = main.Block(cell[0], cell[1], scorer=scorer)
        block.triggers_left = 1
        self.game.grid[cell] = block
        return block

    def test_the_catalogue_row(self):
        value = main.MarbleType.MONEYBALL
        self.assertEqual(main.MarbleType.name(value), "Moneyball")
        self.assertEqual(main.marble_rarity(value), main.Rarity.UNUSUAL)
        self.assertIn(value, main.MarbleType.ORDER)
        self.assertEqual(main.marble_stats(value)["collision_cash"], 1)
        self.assertIn("$1", main.MarbleType.description(value))

    def test_it_gains_a_dollar_for_each_block_collision(self):
        marble = self._marble()
        self.assertEqual(marble.collision_cash, 1)
        self.game.cash = 0
        self.game.run_cash_gained = 0
        for index, cell in enumerate(((1, 1), (2, 1), (3, 1))):
            self._touch(marble, self._block(
                cell, main.Scorer.CHIPS_ADD))
        self.assertEqual(self.game.cash, 3)
        self.assertEqual(self.game.run_cash_gained, 3)

    def test_a_plain_wall_is_a_block_too(self):
        marble = self._marble()
        self.game.cash = 0
        self._touch(marble, self._block((1, 1)))
        self.assertEqual(self.game.cash, 1)

    def test_resting_contact_does_not_pay_again(self):
        marble = self._marble()
        block = self._block((1, 1))
        self.game.cash = 0
        self._touch(marble, block)
        self.assertEqual(self.game.cash, 1)
        self.game.run_active = True
        marble.collisions_this_tick = [block]
        marble.collisions_last_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertEqual(self.game.cash, 1)

    def test_other_marbles_do_not_gain_cash(self):
        marble = self._marble(main.MarbleType.VANILLA)
        self.game.cash = 0
        self._touch(marble, self._block((1, 1)))
        self.assertEqual(self.game.cash, 0)

    def test_resetting_the_roll_takes_its_cash_back(self):
        marble = self._marble()
        self.game.cash = 10
        self.game.run_cash_gained = 0
        snapshot = self.game._roll_snapshot()
        self._touch(marble, self._block((1, 1)))
        self.assertEqual(self.game.cash, 11)

        self.game._restore_roll(snapshot)
        self.assertEqual(self.game.cash, 10)
