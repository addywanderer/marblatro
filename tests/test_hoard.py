"""Hoard: middle-click a structure to pin it against a card's random take-down.

The card used to hold a SHOP OFFER in place across a reroll, but the shelf sells
nothing any more (the level lays its own structures out and the reroll button is
gone), so the pin protects a structure from the two cards that pull one down at
random instead: Stormcloud and Deep Pockets (see Game.takeable_structures).

The card data lives in components.py with the other whole cards, the pin itself
is Game._toggle_shop_lock / Game.is_hoarded, and a hoarded structure says so in
its hover hint (see Game._action_hint) while its tile wears the unbought
padlock. These tests cover the card's rule, its cap ("one hoarded structure per
copy of this card"), what the pin protects, what happens when the card leaves,
and the event wiring: right-click BUYS an offer now, so the pin is on the middle
button.
"""

from tests.game_test_case import *


class HoardCardTests(GameTestCase):
    """The Hoard whole card: one hoarded structure per copy of it."""

    def setUp(self):
        super().setUp()
        save_system.start_new_game_in_slot(self.game, 1)
        self.game.title_screen = False
        self.game.trials_enabled = False
        self.game.ensure_board_cells()

    # --- helpers ----------------------------------------------------------

    def _own_hoard(self, copies=1):
        for _ in range(copies):
            self.game.cards.append(main.CardItem(main.Card.HOARD, 36))
            self._seat_cards()

    def _structures(self):
        """The level's structures, standing on their board squares."""
        structures = self.game.level_structures()
        self.assertTrue(structures, "the level laid no structures out")
        return structures

    def _hoard(self, item):
        """Middle-click the structure ``item`` through the real event handler."""
        self._middle_click(self._item_pos(item))

    def _action(self, value, price, amount=1):
        item = main.ActionItem(value, price, amount=amount)
        self.game._adopt_action(item)
        self.game.energy = self.game.max_energy
        return item

    def _use(self, action, subject=None):
        """Use the action (on the subject) through the real S-key dispatch."""
        self.game.selection = [action] + ([subject] if subject is not None else [])
        self.game._refresh_actor()
        return self.game._apply_action()

    # --- the catalogue row ------------------------------------------------

    def test_hoard_card_data(self):
        self.assertIn(main.Card.HOARD, main.Card.ORDER)
        self.assertEqual(main.Card.name(main.Card.HOARD), "Hoard")
        self.assertEqual(main.Card.PRICES[main.Card.HOARD], 36)
        self.assertEqual(main.Card.rarity_name(main.Card.HOARD), "Unusual")
        self.assertTrue(main.Card.comment(main.Card.HOARD))
        # The line says what the card does NOW: protects one of your items from
        # being destroyed or discarded for the level.
        line = main.Card.description(main.Card.HOARD)
        self.assertIn("Middle-click", line)
        self.assertIn("item", line)
        self.assertIn("destroyed", line)
        self.assertIn("discarded", line)
        self.assertNotIn("shop", line.lower())
        self.assertIn(main.Card.HOARD, main.Card.COLORS)
        self.assertIn(main.Card.HOARD, main.Card.GLYPHS)
        # A whole card: no group half and no scorer half to split it into.
        self.assertIsNone(components.match_group_card_meta(main.Card.HOARD))
        self.assertIsNone(components.card_scorer(main.Card.HOARD))

    # --- the cap ----------------------------------------------------------

    def test_the_cap_is_one_hoarded_structure_per_copy_of_the_card(self):
        self.assertEqual(self.game.shop_lock_cap(), 0)
        self._own_hoard()
        self.assertEqual(self.game.shop_lock_cap(), 1)
        self._own_hoard()
        self.assertEqual(self.game.shop_lock_cap(), 2)

    def test_middle_clicking_a_hoarded_structure_again_releases_it(self):
        self._own_hoard()
        structure = self._structures()[0]
        self._hoard(structure)
        self.assertTrue(self.game.is_hoarded(structure))

        self._hoard(structure)

        self.assertEqual(self.game.shop.locked, [])
        self.assertFalse(self.game.is_hoarded(structure))
        self.assertIn("Released", self.game.shop_message)

    def test_a_second_hoard_needs_a_second_copy_of_the_card(self):
        self._own_hoard()
        first, second = self._structures()[:2]
        self._hoard(first)
        # The cap is full: the click is still the card's business (the player is
        # told why), so the board's erase never sees it.
        self._hoard(second)

        self.assertFalse(self.game.is_hoarded(second))
        self.assertIn("release one first", self.game.shop_message)

        # A second copy of the card pins the second structure as well.
        self._own_hoard()
        self._hoard(second)
        self.assertTrue(self.game.is_hoarded(first))
        self.assertTrue(self.game.is_hoarded(second))

    def test_without_the_card_a_middle_click_hoards_nothing(self):
        structure = self._structures()[0]
        self._hoard(structure)
        self.assertEqual(self.game.shop.locked, [])
        self.assertFalse(self.game.is_hoarded(structure))
        self.assertIn("you do not own it", self.game.shop_message)

    def test_a_middle_click_on_an_empty_square_does_nothing(self):
        self._own_hoard()
        cell = (main.GRID_WIDTH - 1, main.GRID_HEIGHT - 1)
        self.assertIsNone(self.game.item_at_cell(cell))
        self.assertFalse(self.game._toggle_shop_lock(self._grid_pos(*cell)))
        self.assertEqual(self.game.shop.locked, [])

    def test_a_hoard_the_card_can_no_longer_pay_for_is_released(self):
        # Selling a copy drops the cap, and the structure pinned LAST gives way
        # first: what the player pinned first is what stays hoarded.
        self._own_hoard(2)
        first, second = self._structures()[:2]
        self._hoard(first)
        self._hoard(second)
        self.assertTrue(self.game.is_hoarded(second))

        self.game.cards.pop()                 # one copy sold
        self.game._clip_shop_locks()
        self.assertTrue(self.game.is_hoarded(first))
        self.assertFalse(self.game.is_hoarded(second))

        self.game.cards = []                  # both copies gone
        self.game._clip_shop_locks()
        self.assertEqual(self.game.shop.locked, [])
        self.assertFalse(self.game.is_hoarded(first))

    def test_a_card_cutter_hoard_pins_nothing(self):
        # The cut card applies no effect, so its pin is released with it.
        hoard = main.CardItem(main.Card.HOARD, 36)
        self.game.cards = [hoard]
        self._seat_cards()
        structure = self._structures()[0]
        self._hoard(structure)
        self.assertTrue(self.game.is_hoarded(structure))

        self.game.disabled_card = hoard
        self.assertEqual(self.game.shop_lock_cap(), 0)
        self.game._clip_shop_locks()
        self.assertEqual(self.game.shop.locked, [])
        self.assertFalse(self.game.is_hoarded(structure))

    # --- what the pin protects --------------------------------------------

    def test_takeable_structures_leaves_out_the_hoarded_ones(self):
        self._own_hoard()
        structures = self._structures()
        self._hoard(structures[0])

        takeable = self.game.takeable_structures()

        self.assertEqual(len(takeable), len(structures) - 1)
        self.assertNotIn(structures[0], takeable)

    def test_deep_pockets_pulls_down_an_unhoarded_structure_only(self):
        # Every structure but one is pinned, so the random take-down has exactly
        # one candidate.
        self._own_hoard(3)
        structures = self._structures()
        safe, victim = structures[:-1], structures[-1]
        for structure in safe:
            self._hoard(structure)
        self.assertEqual(self.game.takeable_structures(), [victim])

        self.assertTrue(self._use(self._action(main.Action.DEEP_POCKETS, 30)))

        self.assertEqual(len(self.game.level_structures()), len(structures) - 1)
        for structure in safe:
            self.assertTrue(self.game.is_hoarded(structure))

    def test_deep_pockets_with_everything_hoarded_pulls_nothing_down(self):
        structures = self._structures()
        self._own_hoard(len(structures))
        for structure in structures:
            self._hoard(structure)
        self.assertEqual(self.game.takeable_structures(), [])

        self.assertTrue(self._use(self._action(main.Action.DEEP_POCKETS, 30)))

        self.assertIn("Hoard kept", self.game.shop_message)
        self.assertEqual(len(self.game.level_structures()), len(structures))

    def test_a_stormcloud_with_everything_hoarded_tears_nothing_down(self):
        structures = self._structures()
        self._own_hoard(len(structures))
        for structure in structures:
            self._hoard(structure)
        opened = structures[0]
        # The storm still OPENS the door it is aimed at; the level's own Pit is
        # the one structure some verb reaches (see Structure.result).
        verbs = main.Action.opens_with(main.Action.STORMCLOUD)
        self.assertTrue(any(main.Structure.result(opened.value, verb) is not None
                            for verb in verbs))

        self.assertTrue(self._use(self._action(main.Action.STORMCLOUD, 40),
                                  opened))

        self.assertIn("Hoard kept", self.game.shop_message)
        self.assertEqual(len(self.game.level_structures()), len(structures) - 1)

    def test_opening_a_hoarded_structure_releases_its_pin(self):
        # The player can still SPEND a hoarded structure: the pin only stops the
        # random take-downs.
        self._own_hoard()
        structure = self._structures()[0]
        self._hoard(structure)
        self.assertTrue(self.game.is_hoarded(structure))

        self.game._consume_structure(structure)

        self.assertEqual(self.game.shop.locked, [])

    # --- the event wiring -------------------------------------------------

    def test_middle_clicking_a_structure_never_erases_the_board(self):
        # End to end through the real event handler: the middle button is the
        # Hoard card's, so the board is untouched.
        self._own_hoard()
        structure = self._structures()[0]
        self.game.grid[(2, 2)] = main.Block(2, 2, scorer=main.Scorer.CHIPS_ADD)

        self._hoard(structure)

        self.assertEqual(self.game.shop.locked, [self.game.hold_key(structure)])
        self.assertIn((2, 2), self.game.grid)
        self.assertTrue(self.game.is_hoarded(structure))

    def test_right_clicking_a_shop_offer_buys_it_instead_of_hoarding_it(self):
        # Right-click is the BUY click (user request), so a Hoard player's
        # right-click unlocks the offer rather than pinning it.
        self._stock_shelf(3)
        self.game.ensure_board_cells()
        self._own_hoard()
        self.game.cash = 5000
        offer = self.game.shop.items[0]
        price = self.game._buy_price(offer)

        self._right_click(self._item_pos(offer))

        self.assertEqual(self.game.cash, 5000 - price)
        self.assertEqual(self.game.shop.locked, [])

    # --- the new protection: no destroy/discard for the level -----------------

    def _tool(self):
        tool = main.ToolItem(main.Tool.SHOVEL, 12)
        self.game.toolbox.add(tool)
        self.game._on_item_gained(tool)
        return tool

    def test_middle_clicking_any_owned_item_hoards_it(self):
        self._own_hoard()
        tool = self._tool()
        self._hoard(tool)
        self.assertTrue(self.game.is_hoarded(tool))
        self.assertEqual(self.game.shop.locked, [self.game.hold_key(tool)])

    def test_death_cannot_take_a_hoarded_card(self):
        self._own_hoard()
        card = main.CardItem(main.Card.JOKER, 40)
        self.game.cards.append(card)
        self._seat_cards(card)
        self._hoard(card)
        death = self._action(main.Action.DEATH, 24)
        cash = self.game.cash

        self.assertFalse(self._use(death, card))

        self.assertIn(card, self.game.cards)
        self.assertEqual(self.game.cash, cash)
        self.assertIn("Hoard protects", self.game.shop_message)

    def test_recycling_cannot_take_a_hoarded_item(self):
        self._own_hoard()
        tool = self._tool()
        self._hoard(tool)
        recycling = self._action(main.Action.RECYCLING, 42)

        self.assertFalse(self._use(recycling, tool))

        self.assertTrue(self.game.owns_item(tool))
        self.assertIsNotNone(self.game.item_cell(tool))
        self.assertIn("Hoard protects", self.game.shop_message)

    def test_spirit_cannot_take_a_hoarded_block(self):
        self._own_hoard()
        block = main.Block(2, 2, scorer=main.Scorer.CHIPS_ADD,
                           scorer_amount=30)
        self.game.grid[(2, 2)] = block
        self._middle_click(self._grid_pos(2, 2))
        self.assertTrue(self.game.is_hoarded(block))
        spirit = self._action(main.Action.SPIRIT, 36)

        self.assertFalse(self._use(spirit, block))

        self.assertIs(self.game.grid.get((2, 2)), block)
        self.assertEqual(self.game.tokens, [])
        self.assertIn("Hoard protects", self.game.shop_message)

    def test_toad_juice_cannot_destroy_a_hoarded_item(self):
        self._own_hoard()
        tool = self._tool()
        self._hoard(tool)
        toad = self._action(main.Action.TOAD_JUICE, 24)

        self.assertFalse(self._use(toad, tool))

        self.assertTrue(self.game.owns_item(tool))

    def test_a_hoarded_item_stays_through_the_next_roll(self):
        self._own_hoard()
        kept = self._tool()
        other = self._tool()
        self._hoard(kept)

        moved = self.game._return_hand_cards_to_deck()

        self.assertNotIn(kept, moved)
        self.assertIsNotNone(self.game.item_cell(kept))
        self.assertIn(other, moved)
        self.assertIsNone(self.game.item_cell(other))

    def test_the_level_boundary_ends_hoarding(self):
        self._own_hoard()
        tool = self._tool()
        self._hoard(tool)
        self.assertTrue(self.game.is_hoarded(tool))

        self.game._cycle_deck()

        self.assertFalse(self.game.is_hoarded(tool))
        self.assertEqual(self.game.shop.locked, [])
