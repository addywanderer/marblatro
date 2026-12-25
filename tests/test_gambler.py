"""Compulsive Gambler: the draw itself hands over the run's energy as rerolls.

User request: "add a card, 'Compulsive Gambler' (epic): when this card is drawn,
create rerolls equal to energy you have. (unplayable). Comment: 'AGAIN! AGAIN!
AGAIN!'".

It is the first card that pays on the DRAW rather than on a use, a collision or
a run boundary, so it wears its own trigger (Trigger.DRAWN, listed in
Card.DRAWN) and every door that deals items runs one "drawn" hook
(Game._settle_drawn_cards, which also holds Smelly Socks).
"""

from tests.game_test_case import *


def _card(value):
    """The card item for a whole card, at its catalogue price."""
    return main.CardItem(value, main.Card.PRICES[value])


class GamblerCatalogueTests(GameTestCase):
    """Its row in the catalogue, and the way it reads."""

    def test_the_card_is_in_the_catalogue(self):
        value = main.Card.COMPULSIVE_GAMBLER
        self.assertEqual(main.Card.name(value), "Compulsive Gambler")
        self.assertEqual(main.Card.comment(value), "AGAIN! AGAIN! AGAIN!")
        self.assertIn(value, main.Card.ORDER)
        self.assertGreater(main.Card.PRICES[value], 0)
        self.assertIn(value, main.Card.GLYPHS)
        self.assertIn(value, main.Card.COLORS)
        # A whole card: nothing to split it into and no hidden scorer.
        self.assertIsNone(components.card_scorer(value))
        self.assertIsNone(components.match_group_card_meta(value))

    def test_it_is_epic_by_its_own_price(self):
        value = main.Card.COMPULSIVE_GAMBLER
        self.assertEqual(main.Card.rarity(value), components.Rarity.EPIC)
        self.assertEqual(main.Card.rarity(value),
                         components.Rarity.from_price(main.Card.PRICES[value]))

    def test_its_line_says_a_reroll_per_energy(self):
        line = main.Card.description(main.Card.COMPULSIVE_GAMBLER)
        self.assertIn("Reroll card", line)
        self.assertIn("energy", line)
        self.assertIn("drawn", line)
        # It is unplayable like every whole card: it pays by being drawn.
        self.assertIn(main.Keyword.UNPLAYABLE,
                      main.Keyword.of(_card(main.Card.COMPULSIVE_GAMBLER)))



class GamblerTriggerTests(GameTestCase):
    """The pair it wears: "(drawn -> ...)", not the "(always -> ...)" default."""

    def test_the_trigger_vocabulary_has_a_drawn_kind(self):
        self.assertIn(main.Trigger.DRAWN, main.Trigger.ORDER)
        self.assertEqual(main.Trigger.name(main.Trigger.DRAWN), "drawn")
        self.assertTrue(main.Trigger.description(main.Trigger.DRAWN))

    def test_the_card_wears_it(self):
        card = _card(main.Card.COMPULSIVE_GAMBLER)
        self.assertEqual(main.Trigger.of(card), main.Trigger.DRAWN)
        self.assertIn(main.Card.COMPULSIVE_GAMBLER, main.Card.DRAWN)

    def test_its_pair_states_the_timing_once(self):
        pair = main.Trigger.line(_card(main.Card.COMPULSIVE_GAMBLER))
        self.assertTrue(pair.startswith("(drawn -> "), pair)
        # The timing is the trigger half, so the effect half must not repeat it.
        self.assertEqual(pair.count("drawn"), 1, pair)
        self.assertIn("Reroll card", pair)

    def test_the_other_utility_cards_are_still_always_on(self):
        # Everything that is not listed in Card.DRAWN keeps the trigger it had.
        self.assertEqual(main.Trigger.of(_card(main.Card.BATTERY)),
                         main.Trigger.ALWAYS)
        self.assertEqual(main.Trigger.of(_card(main.Card.ANCHOR)),
                         main.Trigger.ALWAYS)
        # ...and the Joker, which raises the height bonus every block gets while
        # it stands on the board, is always on rather than a start card now.
        self.assertEqual(main.Trigger.of(_card(main.Card.JOKER)),
                         main.Trigger.ALWAYS)


class GamblerDrawTests(GameTestCase):
    """What a draw of the card hands over."""

    def _own_gambler(self):
        card = _card(main.Card.COMPULSIVE_GAMBLER)
        self.game.cards.append(card)
        return card

    def _rerolls(self):
        """The Reroll cards the player is holding (see _spawn_reroll_cards)."""
        return [item for item in self.game.actions
                if getattr(item, "value", None) == main.Action.REROLL]

    def _draw_it_in_a_hand(self):
        """Own the gambler, put it in the deck, and deal the run's hand."""
        card = self._own_gambler()
        self.game._to_deck(card)
        self.game.draw_deck_hand()
        return card

    def test_a_drawn_hand_deals_one_reroll_per_point_of_energy(self):
        card = self._draw_it_in_a_hand()

        self.assertIn(card, self.game.drawn_items())
        self.assertEqual(len(self._rerolls()), self.game.max_energy)

    def test_its_magnitude_sets_the_rerolls_per_energy(self):
        card = self._own_gambler()
        self.assertEqual(main.components.item_magnitude(card, "rerolls"),
                         main.MAGNITUDES.COMPULSIVE_GAMBLER_REROLLS)
        card.set_magnitude("rerolls", 2)
        self.game._to_deck(card)
        self.game.draw_deck_hand()

        self.assertEqual(len(self._rerolls()), 2 * self.game.max_energy)

    def test_the_energy_bar_sets_the_count(self):
        # The bar, not the leftovers: a Battery bought in a shop raises it, so
        # the same card deals one more Reroll.
        self.game.cards.append(_card(main.Card.BATTERY))
        self._draw_it_in_a_hand()

        self.assertEqual(len(self._rerolls()),
                         main.MAX_ENERGY + main.MAGNITUDES.BATTERY_ENERGY)

    def test_a_mid_run_draw_deals_them_too(self):
        # Every draw door runs the same hook (_draw_one_item is what Wasteful,
        # a Lantern and a Mime all use).
        card = self._own_gambler()
        self.game._to_deck(card)

        drawn = self.game._draw_one_item()

        self.assertIs(drawn, card)
        self.assertEqual(len(self._rerolls()), self.game.max_energy)

    def test_a_chosen_deck_pick_deals_them_too(self):
        # ...and so does an Eyeball's chosen pick (see _draw_deck_card).
        card = self._own_gambler()
        self.game._to_deck(card)

        self.assertTrue(self.game._draw_deck_card(card))

        self.assertEqual(len(self._rerolls()), self.game.max_energy)

    def test_a_draw_onto_a_given_square_still_fires(self):
        # _draw_one_item has two branches — onto the square a card made free
        # (Wasteful), or into the hand — and both are the same door.
        card = self._own_gambler()
        self.game._to_deck(card)
        cell = self.game._free_board_cell(self.game.ensure_board_cells())

        drawn = self.game._draw_one_item(cell=cell)

        self.assertIs(drawn, card)
        self.assertEqual(self.game.item_cell(card), cell)
        self.assertEqual(len(self._rerolls()), self.game.max_energy)

    def test_owning_it_is_not_drawing_it(self):
        # A card bought into the hand pays nothing until a draw deals it.
        card = self._own_gambler()
        self.game._on_item_gained(card)

        self.game.draw_deck_hand()

        self.assertEqual(self._rerolls(), [])

    def test_it_says_what_it_dealt(self):
        self._draw_it_in_a_hand()

        self.assertIn("Compulsive Gambler", self.game.shop_message)
        self.assertIn("Reroll card", self.game.shop_message)

    def test_the_run_owes_what_it_dealt(self):
        # The card is drawn again by the next run's hand, so a roll reset must
        # take this draw's cards back rather than deal a second helping.
        self._draw_it_in_a_hand()
        made = self._rerolls()
        self.assertTrue(made)
        self.assertEqual(len(self.game.reroll_cards_run_gain), len(made))

        self.game._take_back_run_rerolls()

        self.assertEqual(self._rerolls(), [])

    def test_what_it_deals_are_real_reroll_cards(self):
        self._draw_it_in_a_hand()

        for item in self._rerolls():
            with self.subTest(item=item.name):
                self.assertIsInstance(item, main.ActionItem)
                self.assertEqual(item.value, main.Action.REROLL)
                self.assertTrue(self.game.owns_item(item))
                # On the board, so the player can aim it at a structure.
                self.assertIsNotNone(self.game.item_cell(item))
                self.assertIn(item, self.game.actions)

    def test_one_hook_runs_every_drawn_card_rule(self):
        # Smelly Socks and Compulsive Gambler both act on the draw, so the one
        # hook settles both: the socks takes its handmate and the gambler pays.
        socks = _card(main.Card.SMELLY_SOCKS)
        self.game.cards.append(socks)
        victim = _card(main.Card.JOKER)
        self.game.cards.append(victim)
        self.game._on_item_gained(victim)
        self.game.deck_drawn = [socks, victim]

        returned = self.game._settle_drawn_cards([socks, self._own_gambler()])

        self.assertEqual(len(returned), 2)
        self.assertIsNone(self.game.item_cell(victim),
                          "the socks did not take its handmate")
        self.assertEqual(len(self._rerolls()), self.game.max_energy)
