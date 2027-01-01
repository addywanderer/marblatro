"""Jug of Infinite Liquids: empty the board, then draw twice what you emptied.

User request: "add a card, 'Jug of Infinite Liquids' (legendary): 'Discard all
items on the board, including blocks. Draw items equal to twice the number of
items discarded.' (Exhaust 2, 0 targets, 1 energy). Comment: 'Dirty party trick
invented by Mark Rober.'"

It is the first card with the EXHAUST keyword — "the keyword 'exhaust [number]'
means that after it is used [number] amount of times, this card cannot be
redrawn or used again" — so these tests cover both halves: the sweep and the
doubled draw (see Game._action_jug_of_infinite_liquids / _sweep_board_into_deck)
and the two uses that are all the card gets (see Keyword.exhaust_left /
Game._spend_exhaust_use).
"""

from tests.game_test_case import *


def _jug(version=1):
    """An ActionItem for the card, at its catalogue price."""
    return main.ActionItem(main.Action.JUG_OF_INFINITE_LIQUIDS,
                           main.Action.PRICES[main.Action.JUG_OF_INFINITE_LIQUIDS],
                           version=version)


class JugCatalogueTests(GameTestCase):
    """Its row in the catalogue, and the numbers it carries."""

    def test_the_catalogue_row(self):
        value = main.Action.JUG_OF_INFINITE_LIQUIDS
        self.assertEqual(main.Action.name(value), "Jug of Infinite Liquids")
        self.assertEqual(main.Action.comment(value),
                         "Dirty party trick invented by Mark Rober.")
        self.assertIn(value, main.Action.ORDER)
        self.assertGreater(main.Action.PRICES[value], 0)
        self.assertIn(value, main.Action.GLYPHS)
        self.assertIn(value, main.Action.COLORS)
        # User request: "0 targets, 1 energy".
        self.assertFalse(main.Action.needs_target(value))
        self.assertIn(value, main.Action.NO_TARGET)
        self.assertEqual(main.Action.energy(value), 1)

    def test_it_is_legendary_by_its_own_price(self):
        value = main.Action.JUG_OF_INFINITE_LIQUIDS
        tier = main.Rarity.of_kind("action", value)
        self.assertEqual(tier, main.Rarity.LEGENDARY)
        self.assertEqual(tier,
                         main.Rarity.from_price(main.Action.PRICES[value]))

    def test_the_number_it_carries_is_the_draws_per_discard(self):
        value = main.Action.JUG_OF_INFINITE_LIQUIDS
        self.assertEqual(main.MAGNITUDES.JUG_DRAWS_PER_DISCARD, 2)
        self.assertEqual(main.Action.MAGNITUDE[value],
                         main.MAGNITUDES.JUG_DRAWS_PER_DISCARD)
        item = _jug()
        self.assertEqual(item.amount, main.MAGNITUDES.JUG_DRAWS_PER_DISCARD)
        line = main.Action.description(value, 1)
        self.assertIn("including blocks", line)
        self.assertIn("2 items for each one", line)
        self.assertIn("1 energy", line)
        # A golem-folded one says what it would really draw.
        self.assertIn("4 items for each one",
                      main.Action.description(value, 1, 4))



class JugExhaustKeywordTests(GameTestCase):
    """The keyword itself: N uses, and then the card is gone for good."""

    def test_a_fresh_card_says_how_many_uses_it_has(self):
        item = _jug()
        self.assertEqual(main.Action.EXHAUST[main.Action.JUG_OF_INFINITE_LIQUIDS], 2)
        self.assertEqual(main.Keyword.exhaust_left(item), 2)
        self.assertEqual(main.Keyword.line(item), "exhaust 2, nonnegative")
        self.assertIn(main.Modifier.EXHAUST, main.Modifier.ORDER)

    def test_extra_use_applies_to_any_tool(self):
        item = main.ActionItem(main.Action.DEATH,
                               main.Action.PRICES[main.Action.DEATH])
        self.assertIsNone(main.Keyword.exhaust_left(item))
        self.assertNotIn("exhaust", main.Keyword.line(item))
        self.assertTrue(main.Modifier.can_apply(main.Modifier.EXHAUST, item))

        main.Modifier.add(item, main.Modifier.EXHAUST, 1)

        # One base use plus the extra use the graft carries.
        self.assertEqual(main.Keyword.exhaust_left(item), 2)
        self.assertIn(main.Keyword.EXHAUST, main.Keyword.of(item))
        self.assertTrue(main.Keyword.survives(item))

    def test_extra_use_applies_to_tools_as_well(self):
        tool = main.ToolItem(main.Tool.SHOVEL)
        self.assertIsNone(main.Keyword.exhaust_left(tool))
        self.assertTrue(main.Modifier.can_apply(main.Modifier.EXHAUST, tool))

        main.Modifier.add(tool, main.Modifier.EXHAUST, 1)

        self.assertEqual(main.Keyword.exhaust_left(tool), 2)
        self.assertIn("exhaust 2", main.Keyword.line(tool))

    def test_an_extra_use_tool_really_gets_a_second_use(self):
        tool = main.ToolItem(main.Tool.SHOVEL)
        self.game.toolbox.add(tool)
        self.game.ensure_board_cells()
        main.Modifier.add(tool, main.Modifier.EXHAUST, 1)

        self.game._use_up_tool(tool)
        self.assertTrue(self.game.owns_item(tool))
        self.assertEqual(main.Keyword.exhaust_left(tool), 1)

        self.game._use_up_tool(tool)
        self.assertTrue(self.game.owns_item(tool))
        self.assertEqual(main.Keyword.exhaust_left(tool), 0)

        self.game._use_up_tool(tool)
        self.assert_discarded(tool)

    def test_the_rule_is_read_from_the_catalogue_not_the_stacks(self):
        # The catalogue row gives the Jug its base uses; Extra Use adds to them.
        self.assertIn(main.Action.JUG_OF_INFINITE_LIQUIDS, main.Action.EXHAUST)
        self.assertIn(main.Keyword.EXHAUST, main.Keyword.of(_jug()))
        self.assertTrue(main.Keyword.description(main.Keyword.EXHAUST))

        plain = main.ActionItem(main.Action.HORSESHOE, 36)
        main.Modifier.add(plain, main.Modifier.EXHAUST, 3)
        self.assertEqual(main.Keyword.exhaust_left(plain), 4)
        self.assertTrue(any(k == main.Keyword.EXHAUST
                            for k, _ in main.Keyword.tokens(plain)))


class JugUseTests(GameTestCase):
    """What one use does: empty the board, then draw twice what it emptied."""

    def _block(self, name="Rect"):
        """A loose block waiting in the DECK (see _to_deck)."""
        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.CHIPS_ADD, 10, 20, name)
        self.game.toolbox.add(item)
        self.game._to_deck(item)
        return item

    def _placed_block(self, x, y):
        """A block of the player's standing on the board."""
        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.CHIPS_ADD, 10, 20, "Rect")
        self.game.toolbox.add(item)
        self.game.ensure_board_cells()
        block = main.Block(x, y, shape=main.Shape.RECT,
                           scorer=main.Scorer.CHIPS_ADD, scorer_amount=10)
        block.source_item = item
        self.game.grid[(x, y)] = block
        item.placed_cell = (x, y)
        return item

    def _use(self, action):
        self.game.selection = [action]
        self.game._refresh_actor()
        return self.game._apply_action()

    def _on_board(self):
        return [item for item in self.game.hand_items()
                if not self.game._stays_out_of_the_deck(item)]

    def test_it_throws_the_board_back_and_draws_twice_as_many(self):
        for name in ("One", "Two", "Three", "Four", "Five", "Six"):
            self._block(name)
        card = main.CardItem(main.Card.JOKER, 24)
        self.game.cards.append(card)
        self.game.ensure_board_cells()
        action = _jug()
        self.game._adopt_action(action)
        self.game.energy = 3
        thrown = len(self._on_board()) - 1          # the card itself sits out
        self.assertGreater(thrown, 0)

        self.assertTrue(self._use(action))

        self.assertIn(f"poured {thrown} item", self.game.shop_message)
        # Twice as many as it threw, out of the deck it just filled.
        wanted = thrown * main.MAGNITUDES.JUG_DRAWS_PER_DISCARD
        self.assertIn(f"drew {wanted}", self.game.shop_message)
        self.assertEqual(self.game.energy, 2)

    def test_the_placed_blocks_go_with_the_rest(self):
        self._block("Spare")
        placed = self._placed_block(2, 2)
        self.assertIn((2, 2), self.game.grid)
        action = _jug()
        self.game._adopt_action(action)
        self.game.energy = 3

        self.assertTrue(self._use(action))

        # The block comes off the board and its item is in the deck again (see
        # _sweep_board_into_deck / _unplace_block), exactly as the Horseshoe's
        # discard leaves it.
        self.assertNotIn((2, 2), self.game.grid)
        self.assertIsNone(placed.placed_cell)

    def test_it_refuses_an_empty_board_and_an_empty_deck(self):
        # A fresh game owns tools standing on the board; clear them out so the
        # only thing left is the card itself.
        for item in list(self._on_board()):
            self.game._discard_item(item)
        action = _jug()
        self.game._adopt_action(action)
        self.game.energy = 3
        self.assertEqual(self._on_board(), [action])
        self.assertEqual(self.game.drawable_deck_items(), [])

        self.assertFalse(self._use(action))

        self.assertIn("needs an item", self.game.shop_message)
        # Refused and kept: the card, its energy and its uses are untouched.
        self.assertIn(action, self.game.actions)
        self.assertEqual(self.game.energy, 3)
        self.assertEqual(main.Keyword.exhaust_left(action), 2)

    def test_a_version_two_one_draws_four_for_each(self):
        # A deep deck, so the doubled draw is not cut off by the deck running
        # out and the count in the message is the real one.
        for index in range(30):
            self._block(f"Spare {index}")
        self.game.cards.append(main.CardItem(main.Card.JOKER, 24))
        self.game.ensure_board_cells()
        action = _jug()
        self.game._adopt_action(action)
        self.game.energy = 3
        self.game.cash = 10 ** 6
        self.game.selection = [action]
        self.game._refresh_actor()
        self.game._upgrade_action()
        self.assertEqual(action.version, 2)
        self.assertEqual(action.amount,
                         2 * main.MAGNITUDES.JUG_DRAWS_PER_DISCARD)
        thrown = len(self._on_board()) - 1          # the card itself sits out
        self.assertGreater(thrown, 0)

        self.assertTrue(self._use(action))

        wanted = thrown * 2 * main.MAGNITUDES.JUG_DRAWS_PER_DISCARD
        self.assertIn(f"poured {thrown} item", self.game.shop_message)
        self.assertIn(f"drew {wanted}", self.game.shop_message)


class JugExhaustLifecycleTests(GameTestCase):
    """Two uses, and the second one takes the card out of the game for good."""

    def _own(self, *values):
        return [main.CardItem(value, main.Card.PRICES[value]) for value in values]

    def _use(self, action):
        self.game.selection = [action]
        self.game._refresh_actor()
        return self.game._apply_action()

    def _board_to_sweep(self):
        """One card on the board, so a use always has something to throw."""
        card = main.CardItem(main.Card.JOKER, 24)
        self.game.cards.append(card)
        self.game.ensure_board_cells()
        return card

    def test_the_first_use_keeps_the_card_and_spends_one_use(self):
        action = _jug()
        self.game._adopt_action(action)
        self.game.energy = 3
        self._board_to_sweep()

        self.assertTrue(self._use(action))

        self.assertIn(action, self.game.actions)
        self.assertEqual(main.Keyword.exhaust_left(action), 1)
        self.assertEqual(main.Keyword.line(action), "exhaust 1, nonnegative")

    def test_the_use_after_its_two_uses_discards_it(self):
        action = _jug()
        self.game._adopt_action(action)
        self.game.energy = 3
        self._board_to_sweep()
        discarded = self.game.discarded_items_run

        self.assertTrue(self._use(action))
        # The card it drew back gives the next use something to throw.
        self.assertTrue(self._use(action))
        self.assertIn(action, self.game.actions)
        self.assertEqual(main.Keyword.exhaust_left(action), 0)

        self.assertTrue(self._use(action))

        self.assertTrue(self.game.owns_item(action),
                        "the exhausted card was destroyed")
        self.assert_discarded(action)
        self.assertFalse(self.game.is_item_selected(action))
        self.assertIn("exhausted", self.game.shop_message)
        # The use that runs past its protected uses counts its discard (the
        # Trash Can card pays for those).
        self.assertGreater(self.game.discarded_items_run, discarded)

    def test_a_reusable_one_still_survives_only_its_protected_uses(self):
        # "Reusable" cannot outvote "exhaust": the protected uses are the card's
        # own rule, and the next use discards it back into the deck.
        action = _jug()
        main.Modifier.add(action, main.Modifier.REUSABLE, 1)
        self.game._adopt_action(action)
        self.game.energy = 3
        self._board_to_sweep()

        self.assertTrue(self._use(action))
        self.assertIn(action, self.game.actions)     # one use left
        self.assertTrue(self._use(action))
        self.assertIn(action, self.game.actions)     # protected uses spent
        self.assertTrue(self._use(action))

        self.assert_discarded(action)

    def test_the_uses_it_has_left_ride_through_a_save(self):
        action = _jug()
        self.game._adopt_action(action)
        self.game.energy = 3
        self._board_to_sweep()
        self.assertTrue(self._use(action))
        self.assertEqual(main.Keyword.exhaust_left(action), 1)

        fresh = main.Game()
        save_system._load_save_data(fresh, save_system._save_data(self.game), 1)

        kept = [item for item in fresh.actions
                if item.value == main.Action.JUG_OF_INFINITE_LIQUIDS]
        self.assertEqual(len(kept), 1)
        self.assertEqual(main.Keyword.exhaust_left(kept[0]), 1)
        self.assertEqual(main.Keyword.line(kept[0]), "exhaust 1, nonnegative")


class JugInfoBoxTests(GameTestCase):
    """What the box says about the card, at each point of its life."""

    def test_the_keyword_row_carries_the_uses_left(self):
        action = _jug()
        rows = dict(self.game._describe_item(action))
        self.assertIn("exhaust 2", rows["Keywords"])
        # The keyword says the number, so the modifier row would repeat it (and
        # call it stacks), which is why it is not there.
        self.assertNotIn("Modifier - Exhaust", rows)
        self.assertIn("2 items for each one", rows["Card - Jug of Infinite Liquids"])
        self.assertIn("4 items for each one", rows["Upgrade"])

        main.Modifier.set_stacks(action, main.Modifier.EXHAUST, 1)
        rows = dict(self.game._describe_item(action))
        self.assertIn("exhaust 1", rows["Keywords"])

    def test_an_exhausted_card_says_nothing_about_exhausting(self):
        action = _jug()
        main.Modifier.set_stacks(action, main.Modifier.EXHAUST, 0)
        self.assertNotIn("exhaust", main.Keyword.line(action))
