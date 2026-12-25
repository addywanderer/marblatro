"""Keeping items at game over, and the Time Machine card."""

from tests.game_test_case import *


class TimeMachineCardTests(GameTestCase):
    """Time Machine's catalogue row and its extra keep slot."""

    def test_the_card_is_in_the_catalogue(self):
        value = main.Card.TIME_MACHINE
        self.assertEqual(main.Card.name(value), "Time Machine")
        self.assertIn(value, main.Card.ORDER)
        self.assertIn(value, main.Card.GLYPHS)
        self.assertIn(value, main.Card.COLORS)
        self.assertIn("keep another item", main.Card.description(value).lower())
        self.assertIsNone(components.card_scorer(value))
        self.assertIsNone(components.match_group_card_meta(value))

    def test_it_is_rare_by_its_own_price(self):
        value = main.Card.TIME_MACHINE
        self.assertEqual(main.Card.rarity(value), components.Rarity.RARE)
        self.assertEqual(main.Card.rarity(value),
                         components.Rarity.from_price(main.Card.PRICES[value]))

    def test_it_grants_one_more_keep(self):
        game = self.game
        self.assertEqual(game.gameover_keep_limit(), 1)
        card = main.CardItem(main.Card.TIME_MACHINE,
                             main.Card.PRICES[main.Card.TIME_MACHINE])
        game._adopt_card(card)
        self.assertEqual(game.gameover_keep_limit(), 2)


class GameOverKeepTests(GameTestCase):
    """Selecting items on the game-over screen, and carrying them forward."""

    def _card(self, value):
        item = main.CardItem(value, main.Card.PRICES[value])
        self.game._adopt_card(item)
        return item

    def _deck_index(self, item):
        for index, shown in enumerate(self.game.deck_overlay_items()):
            if shown is item:
                return index
        self.fail("item is not in the deck overlay")

    def _click_item(self, item):
        rect = main.ui.deck_item_rect(self._deck_index(item))
        self._click(rect.center)

    def _open_picker(self):
        self.game.save_slot = 1
        self.game.game_over = True
        self._click(main.GAME_OVER_KEEP_BUTTON_RECT.center)
        self.assertTrue(self.game.gameover_keep_picking())
        self.assertTrue(self.game.deck_open())

    def test_the_free_start_block_cannot_be_kept(self):
        self._open_picker()
        start = next(item for item in self.game.deck_overlay_items()
                     if getattr(item, "kind", None) == "block"
                     and getattr(item, "scorer", None) == main.Scorer.START)
        self._click_item(start)
        self.assertEqual(self.game.kept_for_next_game, [])

    def test_one_item_can_be_selected_and_deselected(self):
        card = self._card(main.Card.BATTERY)
        self._open_picker()
        self._click_item(card)
        self.assertEqual(self.game.kept_for_next_game, [card])
        self._click_item(card)
        self.assertEqual(self.game.kept_for_next_game, [])

    def test_the_default_limit_is_one_item(self):
        first = self._card(main.Card.BATTERY)
        second = self._card(main.Card.ANCHOR)
        self._open_picker()
        self._click_item(first)
        self._click_item(second)
        self.assertEqual(self.game.kept_for_next_game, [first])

    def test_time_machine_allows_keeping_one_more_item(self):
        machine = self._card(main.Card.TIME_MACHINE)
        other = self._card(main.Card.ANCHOR)
        self._open_picker()
        self._click_item(machine)
        self._click_item(other)
        self.assertEqual(self.game.kept_for_next_game, [machine, other])

    def test_selected_items_carry_into_the_next_game_in_the_slot(self):
        first = self._card(main.Card.TIME_MACHINE)
        second = self._card(main.Card.ANCHOR)
        self._open_picker()
        self._click_item(first)
        self._click_item(second)
        self.game.close_gameover_keep_picker()
        self._click(main.GAME_OVER_NEW_BUTTON_RECT.center)
        self.assertTrue(self.game.marble_selecting)
        save_system.start_new_game_with_marble(self.game,
                                               main.MarbleType.VANILLA)
        self.assertFalse(self.game.game_over)
        self.assertTrue(any(card is first for card in self.game.cards))
        self.assertTrue(any(card is second for card in self.game.cards))
        self.assertEqual(self.game.kept_for_next_game, [])
        starts = [item for item in self.game.toolbox.every_item()
                  if getattr(item, "kind", None) == "block"
                  and getattr(item, "scorer", None) == main.Scorer.START]
        self.assertEqual(len(starts), 1)

    def test_kept_choice_survives_a_return_to_title_and_starting_again(self):
        card = self._card(main.Card.BATTERY)
        self._open_picker()
        self._click_item(card)
        self.game.close_gameover_keep_picker()
        self.assertTrue(save_system.save_game(self.game, announce=False))
        self.game._return_to_main_menu()
        self.assertTrue(self.game.title_screen)
        save_system.begin_new_game_selection(self.game, 1)
        save_system.start_new_game_with_marble(self.game,
                                               main.MarbleType.VANILLA)
        self.assertTrue(any(getattr(owned, "value", None) == main.Card.BATTERY
                            for owned in self.game.cards))
        self.assertEqual(self.game.kept_for_next_game, [])
