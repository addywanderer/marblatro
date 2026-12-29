"""The two cards that move the run's ENERGY around.

User requests: "add a card, 'lightning in a bottle': (gain 4 energy, draw cards
equal to the amount of energy this card gives you. break, dig. 1 target, 3
energy). Epic. Comment: 'Makes your hair stand up when you hold it.'" and "add a
card, 'DeepSeek': 'make target card cost 1 less energy (1 target, 0 energy).
Uncommon. Comment: 'Gives Sam Altman a run for his money.'", and then "a single
DeepSeek card can only be used once on the same target card, but multiple copies
of this card can be used on the same target card. For example, you can't make a
card cost 3 less energy than normal using just 1 DeepSeek card, but with 3 you
can."

Lightning in a Bottle opens a structure with break or dig and hands back more
energy than it charged, plus that many cards (see
Game._action_lightning_in_a_bottle). DeepSeek makes one card cheaper for good
(Game._action_deepseek), and the one place that meets a catalogue price with the
discount is components.item_energy_cost — so the badge, the refusal and the spend
cannot disagree.
"""

from tests.game_test_case import *


class EnergyCardCase(GameTestCase):
    """A live game with the two cards and the pieces they touch to hand."""

    def _lightning(self):
        value = main.Action.LIGHTNING_IN_A_BOTTLE
        item = main.ActionItem(value, main.Action.PRICES[value])
        self.game._adopt_action(item)
        self.game.energy = 3
        return item

    def _deepseek(self, reusable=False):
        value = main.Action.DEEPSEEK
        item = main.ActionItem(value, main.Action.PRICES[value])
        if reusable:
            main.Modifier.add(item, main.Modifier.REUSABLE, 1)
        self.game._adopt_action(item)
        return item

    def _structure(self, value=None):
        """A structure of the LEVEL's, standing on the board."""
        value = main.Structure.PIT if value is None else value
        item = main.StructureItem(value, main.Structure.PRICES[value])
        item.is_level_structure = True
        self.game.shop.items.append(item)
        self.game.set_item_cell(item, self.game._first_free_cell())
        return item

    def _deck_card(self, value=None):
        """A whole card waiting in the DECK (the draw's own supply)."""
        value = main.Card.JOKER if value is None else value
        item = main.CardItem(value, main.Card.PRICES.get(value, 24))
        self.game.cards.append(item)
        self.game._to_deck(item)
        return item

    def _use(self, action, *subjects):
        self.game.selection = [action] + list(subjects)
        self.game._refresh_actor()
        return self.game._apply_action()


class LightningCatalogueTests(EnergyCardCase):
    """Its row, the one number it carries, and what that number buys."""

    def test_the_catalogue_row(self):
        value = main.Action.LIGHTNING_IN_A_BOTTLE
        self.assertEqual(main.Action.name(value), "Lightning in a Bottle")
        self.assertEqual(main.Action.comment(value),
                         "Makes your hair stand up when you hold it.")
        self.assertIn(value, main.Action.ORDER)
        self.assertGreater(main.Action.PRICES[value], 0)
        self.assertIn(value, main.Action.GLYPHS)
        self.assertIn(value, main.Action.COLORS)
        # User request: "1 target, 3 energy".
        self.assertTrue(main.Action.needs_target(value))
        self.assertFalse(main.Action.optional_target(value))
        self.assertEqual(main.Action.energy(value), 3)

    def test_it_is_epic_by_its_own_price(self):
        value = main.Action.LIGHTNING_IN_A_BOTTLE
        tier = main.Rarity.of_kind("action", value)
        self.assertEqual(tier, main.Rarity.EPIC)
        self.assertEqual(tier, main.Rarity.from_price(main.Action.PRICES[value]))

    def test_it_is_aimed_at_one_structure(self):
        value = main.Action.LIGHTNING_IN_A_BOTTLE
        self.assertTrue(main.Action.targets_structures(value))
        action = self._lightning()
        self.assertEqual(self.game.required_targets(action), 1)
        pit = self._structure(main.Structure.PIT)
        self.assertTrue(self.game.is_action_target(pit, action))
        card = self._deck_card()
        self.assertFalse(self.game.is_action_target(card, action))

    def test_it_opens_with_break_and_dig(self):
        # User request: "break, dig" — in that order.
        self.assertEqual(main.Action.opens_with(main.Action.LIGHTNING_IN_A_BOTTLE),
                         (main.Verb.BREAK, main.Verb.DIG))

    def test_the_number_it_carries_is_the_energy_it_gives(self):
        value = main.Action.LIGHTNING_IN_A_BOTTLE
        self.assertEqual(main.MAGNITUDES.LIGHTNING_ENERGY, 4)
        self.assertEqual(main.Action.MAGNITUDE[value],
                         main.MAGNITUDES.LIGHTNING_ENERGY)
        item = self._lightning()
        self.assertEqual(item.amount, 4)
        line = main.Action.description(value, 1)
        self.assertIn("gains 4 energy", line)
        # "draw cards equal to the amount of energy this card gives you": the
        # same figure, so it is written once.
        self.assertIn("draws 4 cards", line)
        self.assertIn("(3 energy)", line)
        lines = self.game._wrap_text(line, self.game.tiny_font,
                                     main.ui.COLLECTION_DESC_WIDTH)
        self.assertLessEqual(len(lines), main.ui.COLLECTION_DESC_LINES,
                             "\n".join(lines))

    def test_its_upgrade_doubles_both_figures(self):
        value = main.Action.LIGHTNING_IN_A_BOTTLE
        self.assertTrue(main.Action.can_upgrade(value))
        text = main.Action.upgrade_text(value, 4)
        self.assertIn("gains 8 energy", text)
        self.assertIn("draws 8 cards", text)

    def test_it_draws_its_own_icon_art(self):
        art = main.ui._build_action_art(main.Action.LIGHTNING_IN_A_BOTTLE)
        self.assertEqual(art.get_size(), (main.GRID_SIZE, main.GRID_SIZE))
        self.assertTrue(art.get_bounding_rect().width)


class LightningUseTests(EnergyCardCase):
    """Opening a door, then taking the energy and the cards it hands over."""

    def test_it_opens_the_door_and_pays_out(self):
        action = self._lightning()
        pit = self._structure(main.Structure.PIT)
        for _ in range(5):
            self._deck_card()

        self.assertTrue(self._use(action, pit))

        self.assertIn("dug the pit", self.game.shop_message)
        self.assertIsNone(self.game.item_cell(pit), "the pit is still standing")
        # 4 given back for a use that cost 3, so the run is one energy up...
        self.assertEqual(self.game.energy, 3 - 3 + 4)
        # ...and it drew the four cards out of the deck.
        drawn = [card for card in self.game.cards
                 if self.game.item_cell(card) is not None]
        self.assertEqual(len(drawn), 4)
        self.assertIn("drew ", self.game.shop_message)
        self.assertFalse(self.game.owns_item(action), "the bottle was kept")

    def test_it_breaks_a_door_that_answers_break(self):
        action = self._lightning()
        mirror = self._structure(main.Structure.MIRROR)

        self.assertTrue(self._use(action, mirror))

        self.assertIn("broken the mirror", self.game.shop_message)

    def test_a_door_it_cannot_open_is_refused(self):
        # A shrine answers FIX, which this bottle has no verb for.
        action = self._lightning()
        shrine = self._structure(main.Structure.SHRINE)

        self.assertFalse(self._use(action, shrine))

        self.assertIn("cannot be broken or dug", self.game.shop_message)
        self.assertIsNotNone(self.game.item_cell(shrine))
        self.assertTrue(self.game.owns_item(action))
        self.assertEqual(self.game.energy, 3)

    def test_the_golem_is_refused(self):
        action = self._lightning()
        golem = self._structure(main.Structure.GOLEM)

        self.assertFalse(self._use(action, golem))

        self.assertIn("needs a tool and two items, not a bottle",
                      self.game.shop_message)

    def test_out_of_energy_it_is_kept(self):
        action = self._lightning()
        pit = self._structure(main.Structure.PIT)
        self.game.energy = 2

        self.assertFalse(self._use(action, pit))

        self.assertIn("Out of energy", self.game.shop_message)
        self.assertTrue(self.game.owns_item(action))
        self.assertIsNotNone(self.game.item_cell(pit))

    def test_a_short_deck_only_draws_what_is_there(self):
        action = self._lightning()
        pit = self._structure(main.Structure.PIT)
        self._deck_card()

        self.assertTrue(self._use(action, pit))

        self.assertIn("the deck ran out", self.game.shop_message)


class DeepSeekCatalogueTests(EnergyCardCase):
    """Its row, and the one word a free action wears."""

    def test_the_catalogue_row(self):
        value = main.Action.DEEPSEEK
        self.assertEqual(main.Action.name(value), "DeepSeek")
        self.assertEqual(main.Action.comment(value),
                         "Gives Sam Altman some competition.")
        self.assertIn(value, main.Action.ORDER)
        self.assertIn(value, main.Action.GLYPHS)
        self.assertIn(value, main.Action.COLORS)
        # User request: "1 target, 0 energy".
        self.assertTrue(main.Action.needs_target(value))
        self.assertEqual(main.Action.energy(value), 0)

    def test_it_is_uncommon_by_its_own_price(self):
        value = main.Action.DEEPSEEK
        tier = main.Rarity.of_kind("action", value)
        self.assertEqual(tier, main.Rarity.UNUSUAL)
        self.assertEqual(tier, main.Rarity.from_price(main.Action.PRICES[value]))

    def test_it_is_aimed_at_a_card_the_player_uses_up(self):
        value = main.Action.DEEPSEEK
        self.assertTrue(main.Action.targets_used(value))
        action = self._deepseek()
        tool = main.ToolItem(main.Tool.SHOVEL)
        self.game.toolbox.add(tool)
        self.game.ensure_board_cells()
        self.assertTrue(self.game.is_action_target(tool, action))
        # ...a whole card is refused (it is never played, so there is nothing to
        # make cheaper).
        self.assertFalse(self.game.is_action_target(self._deck_card(), action))

    def test_it_states_the_discount_it_pours(self):
        value = main.Action.DEEPSEEK
        self.assertEqual(main.MAGNITUDES.DEEPSEEK_DISCOUNT, 1)
        line = main.Action.description(value, 1)
        self.assertIn("1 less energy a use", line)
        # Its magnitude is the discount, so it upgrades to a deeper discount.
        self.assertTrue(main.Action.can_upgrade(value))
        self.assertEqual(main.Action.MAGNITUDE[value], 1)
        self.assertIn("2 less energy a use",
                      main.Action.description(value, 2))

    def test_a_free_action_says_consume(self):
        action = self._deepseek()
        self.assertEqual(main.Keyword.of(action),
                         (main.Keyword.CONSUME, main.Keyword.SPECIAL,
                          main.Keyword.NONNEGATIVE))
        self.assertEqual(main.Keyword.line(action),
                         "consume, special, nonnegative")

    def test_it_draws_its_own_icon_art(self):
        art = main.ui._build_action_art(main.Action.DEEPSEEK)
        self.assertEqual(art.get_size(), (main.GRID_SIZE, main.GRID_SIZE))
        self.assertTrue(art.get_bounding_rect().width)


class DeepSeekUseTests(EnergyCardCase):
    """Making a card cheaper, once per copy, for good."""

    def _shovel(self):
        tool = main.ToolItem(main.Tool.SHOVEL)
        self.game.toolbox.add(tool)
        self.game.ensure_board_cells()
        return tool

    def test_it_makes_a_tool_cheaper(self):
        card = self._deepseek()
        shovel = self._shovel()
        self.assertEqual(main.item_energy_cost(shovel), 1)

        self.assertTrue(self._use(card, shovel))

        self.assertEqual(main.item_energy_cost(shovel), 0)
        self.assertEqual(main.ui.info_energy_cost(shovel), 0,
                         "the badge still shows a price, it is just 0")
        # A DeepSeek discount does not make a paid tool print "consume".
        self.assertNotIn("consume", main.Keyword.line(shovel))
        self.assertFalse(self.game.owns_item(card), "the card was kept")

    def test_it_makes_an_action_cheaper(self):
        card = self._deepseek()
        target = main.ActionItem(main.Action.STORMCLOUD,
                                 main.Action.PRICES[main.Action.STORMCLOUD])
        self.game._adopt_action(target)
        self.assertEqual(main.item_energy_cost(target), 1)

        self.assertTrue(self._use(card, target))

        self.assertEqual(main.item_energy_cost(target), 0)
        self.assertNotIn("consume", main.Keyword.line(target))

    def test_the_discounted_price_is_what_a_use_then_costs(self):
        card = self._deepseek()
        target = main.ActionItem(main.Action.DYNAMITE,
                                 main.Action.PRICES[main.Action.DYNAMITE])
        self.game._adopt_action(target)
        super_target = self._structure(main.Structure.PIT)
        self.assertTrue(self._use(card, target))
        self.assertEqual(main.item_energy_cost(target), 1)
        self.game.energy = 1

        self.assertTrue(self._use(target, super_target))

        self.assertEqual(self.game.energy, 0, "the discount was not charged")

    def test_one_copy_may_not_do_it_twice(self):
        # User request: "a single DeepSeek card can only be used once on the
        # same target card, but multiple copies of this card can be used on the
        # same target card. For example, you can't make a card cost 3 less
        # energy than normal using just 1 DeepSeek card, but with 3 you can."
        # A DeepSeek costs NO energy, so a Lacquer can no longer keep it in hand
        # (user request: "make all current items not able to make 0-energy items
        # reusable") — the card's memory of what it has cheapened is what still
        # holds the rule when the same card comes back to hand.
        card = self._deepseek()
        shovel = self._shovel()

        self.assertTrue(self.game._action_deepseek(card, shovel))
        self.assertEqual(main.item_energy_cost(shovel), 0)

        self.assertFalse(self.game._action_deepseek(card, shovel))

        self.assertIn("has already made", self.game.shop_message)
        self.assertEqual(main.Modifier.stacks(shovel, main.Modifier.DISCOUNT), 1)

    def test_three_copies_can_take_three_off(self):
        # User request: "you can't make a card cost 3 less energy than normal
        # using just 1 DeepSeek card, but with 3 you can" — and three is exactly
        # what the Lightning in a Bottle costs.
        target = self._lightning()
        self.assertEqual(main.item_energy_cost(target), 3)

        for expected in (2, 1, 0):
            card = self._deepseek()
            self.assertTrue(self._use(card, target))
            self.assertEqual(main.item_energy_cost(target), expected)

        self.assertEqual(main.Modifier.stacks(target, main.Modifier.DISCOUNT), 3)
        self.assertIsNone(main.ui.info_energy_cost(target))

    def test_a_card_that_is_already_free_is_refused(self):
        card = self._deepseek()
        free = main.ActionItem(main.Action.REROLL, main.Action.PRICES[main.Action.REROLL])
        self.game._adopt_action(free)
        self.assertEqual(main.item_energy_cost(free), 0)

        self.assertFalse(self._use(card, free))

        self.assertIn("already costs no energy", self.game.shop_message)
        self.assertTrue(self.game.owns_item(card))
        self.assertEqual(main.Modifier.stacks(free, main.Modifier.DISCOUNT), 0)

    def test_a_whole_card_a_block_and_a_part_are_refused(self):
        card = self._deepseek()
        joker = self._deck_card()
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 10, 20, "Rect")
        self.game.toolbox.add(block)
        self.game.ensure_board_cells()
        part = main.Component.shape_component(main.Shape.PIPE)
        self.game.toolbox.add(part)
        self.game.ensure_board_cells()

        for target in (joker, block, part):
            with self.subTest(target=getattr(target, "kind", "card")):
                self.assertFalse(self._use(card, target))
                self.assertTrue(self.game.owns_item(card))

    def test_the_discount_and_the_memory_ride_through_a_save(self):
        # A DeepSeek is free, so it is spent by a real use; the memory survives
        # all the same, which is what this test is about.
        card = self._deepseek()
        shovel = self._shovel()
        self.assertTrue(self.game._action_deepseek(card, shovel))

        fresh = main.Game()
        save_system._load_save_data(fresh, save_system._save_data(self.game), 1)

        tools = [item for item in fresh.toolbox.items
                 if getattr(item, "value", None) == main.Tool.SHOVEL]
        # The starter shovel is the player's too, so the pair is checked: one of
        # them is free now and the other still costs its energy.
        self.assertEqual(sorted(main.item_energy_cost(tool) for tool in tools),
                         [0, 1])
        cheap = next(tool for tool in tools if main.item_energy_cost(tool) == 0)
        cards = [item for item in fresh.actions
                 if item.value == main.Action.DEEPSEEK]
        self.assertEqual(len(cards), 1)
        self.assertTrue(cards[0].deepseek_taught)
        # ...and the loaded copy still refuses the same card a second time.
        fresh.selection = [cards[0], cheap]
        fresh._refresh_actor()
        self.assertFalse(fresh._apply_action())

    def test_a_copy_of_the_card_is_a_different_card(self):
        # A duplicated DeepSeek is its own card, so it may teach a card the
        # original already taught (see items.owned_copy).
        card = self._deepseek()
        shovel = self._shovel()
        self.assertTrue(self._use(card, shovel))
        main.Modifier.add(shovel, main.Modifier.DISCOUNT, 0)   # put it back at 1
        copy = items_owned_copy(card)

        self.assertNotEqual(main.item_uid(copy), main.item_uid(card))


def items_owned_copy(item):
    """A copy of an owned item, the way a reward duplicates a shelf offer."""
    return main.owned_copy(item)
