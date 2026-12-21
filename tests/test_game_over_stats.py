"""The run stats shown on the game-over screen (see ui.draw_game_over)."""

from tests.game_test_case import *


class RunStatTrackingTests(GameTestCase):
    """Every stat the game-over screen lists is recorded as play happens."""

    def test_a_settled_roll_records_its_own_score_and_marble(self):
        self.game.score_banked = 100.0
        self.game.score_total = 250.5
        self.game.roll_marbles_spent = [main.MarbleType.VANILLA]
        self.game._note_settled_roll()

        self.assertAlmostEqual(self.game.max_roll_score, 150.5)
        self.assertEqual(self.game.total_marbles_spent, 1)

        self.game.score_banked = 200.0
        self.game.score_total = 260.0
        self.game._note_settled_roll()
        self.assertAlmostEqual(self.game.max_roll_score, 150.5)
        self.assertEqual(self.game.total_marbles_spent, 2)

    def test_rerolls_are_counted(self):
        self.game.cash = 1000
        self.game._pay_for_reroll("the counter")
        self.assertEqual(self.game.total_rerolls_used, 1)
        self.game.free_rerolls = 1
        self.game._pay_for_reroll("the counter")
        self.assertEqual(self.game.total_rerolls_used, 2)

    def test_most_energy_tracks_the_highest_bar_ever_held(self):
        self.game.energy = self.game.max_energy
        baseline = self.game.max_energy_held
        self.game.energy = baseline + 4
        self.assertEqual(self.game.max_energy_held, baseline + 4)
        self.game.energy = 0
        self.assertEqual(self.game.max_energy_held, baseline + 4)

    def test_new_collection_entries_are_counted_once(self):
        before = self.game.collection_discoveries
        self.game._discover_card(main.Card.INFERNO)
        self.game._discover_card(main.Card.INFERNO)
        self.assertEqual(self.game.collection_discoveries, before + 1)

    def test_block_triggers_are_counted(self):
        block = main.Block(2, 3, shape=main.Shape.RECT,
                           scorer=main.Scorer.CHIPS_ADD, scorer_amount=10)
        self.game.grid[(2, 3)] = block
        marble = self._add_marble()
        before = self.game.blocks_triggered
        self.game._apply_block_score_effect(marble, block)
        self.assertEqual(self.game.blocks_triggered, before + 1)

    def test_items_obtained_and_sold_are_counted(self):
        card = main.CardItem(main.Card.JOKER, main.Card.PRICES[main.Card.JOKER])
        self.game._adopt_card(card)
        self.assertEqual(self.game.items_obtained, 1)
        self.game.selected_toolbox_item = card
        self.game._sell_selected_item()
        self.assertEqual(self.game.items_sold, 1)

    def test_highest_row_is_measured_above_the_start_block(self):
        self.game.grid[(5, 8)] = main.Block(5, 8, scorer=main.Scorer.START)
        marble = self._add_marble((5 * main.GRID_SIZE + 20,
                                   5 * main.GRID_SIZE + 20))
        self.game._note_visited_cell(marble)
        self.assertGreaterEqual(self.game.highest_row_reached, 3)

        lower = self._add_marble((5 * main.GRID_SIZE + 20,
                                  12 * main.GRID_SIZE + 20))
        self.game._note_visited_cell(lower)
        self.assertGreaterEqual(self.game.highest_row_reached, 3)

    def test_opening_a_structure_is_counted_but_selling_it_is_not(self):
        opened = main.StructureItem(main.Structure.LIBRARY, 0)
        self.game._consume_structure(opened)
        self.assertEqual(self.game.structures_opened, 1)

        sold = main.StructureItem(main.Structure.LIBRARY, 0)
        self.game._consume_structure(sold, discover=False)
        self.assertEqual(self.game.structures_opened, 1)

    def test_the_game_over_screen_draws_with_all_the_stats(self):
        self.game.game_over = True
        self.game.max_roll_score = 1234.5
        self.game.total_rerolls_used = 7
        self.game.max_cash_held = 900
        self.game.max_last_run_cash_gained = 120
        self.game.max_energy_held = 6
        self.game.collection_discoveries = 12
        self.game.blocks_triggered = 345
        self.game.items_obtained = 23
        self.game.items_sold = 4
        self.game.total_marbles_spent = 9
        self.game.highest_row_reached = 5
        self.game.structures_opened = 3
        self.game.draw()


class RunStatsSaveTests(GameTestCase):
    """The game-over stats ride through a save and a load."""

    def test_new_stats_round_trip_through_a_save(self):
        self.game.save_slot = 1
        self.game.max_roll_score = 321.5
        self.game.total_rerolls_used = 6
        self.game.energy = 5
        self.game.max_energy_held = 9
        self.game.collection_discoveries = 4
        self.game.blocks_triggered = 55
        self.game.items_obtained = 8
        self.game.items_sold = 3
        self.game.total_marbles_spent = 7
        self.game.highest_row_reached = 2
        self.game.structures_opened = 1
        save_system.save_game(self.game)

        fresh = main.Game()
        fresh.title_screen = False
        fresh.trials_enabled = False
        save_system.load_slot(fresh, 1)

        self.assertAlmostEqual(fresh.max_roll_score, 321.5)
        self.assertEqual(fresh.total_rerolls_used, 6)
        self.assertEqual(fresh.max_energy_held, 9)
        self.assertEqual(fresh.collection_discoveries, 4)
        self.assertEqual(fresh.blocks_triggered, 55)
        self.assertEqual(fresh.items_obtained, 8)
        self.assertEqual(fresh.items_sold, 3)
        self.assertEqual(fresh.total_marbles_spent, 7)
        self.assertEqual(fresh.highest_row_reached, 2)
        self.assertEqual(fresh.structures_opened, 1)
