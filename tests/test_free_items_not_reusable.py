"""A FREE item can never be made reusable.

User request: "make all current items not able to make 0-energy items reusable."
A reusable item is kept by its use (see `Keyword.survives`), so a reusable item
that costs no energy is an engine that never stops and never charges the run
anything. Nothing in the game may build one:

* the two things that can GRANT the modifier refuse a free item and are kept —
  the Lacquer action (`Game._action_lacquer`) and the Reusable tool
  (`Modifier.can_apply` / `Game._apply_modifier_tool`);
* the RULE itself refuses it (`components.can_be_reusable`, asked by
  `Keyword.survives` and `Keyword.of`), so an item that somehow carries the
  modifier anyway — a save written before this rule, an item a test pours it on
  — neither survives its use nor claims the word.

"Free" is what a USE really costs, discounts included (`components.
item_energy_cost`), which is why a DeepSeek that makes a card free also takes its
reusability away.

The same request also takes the "consume" word off the Sheer Luck tool (see
`Tool.QUIET_FATE`): a tool is only ever DISCARDED, and its own line already says
where a use leaves it.
"""

from tests.game_test_case import *


class FreeItemCase(GameTestCase):
    """The priced and free items the rule is asked about."""

    def _action(self, value):
        item = main.ActionItem(value, main.Action.PRICES.get(value, 24))
        self.game._adopt_action(item)
        return item

    def _tool(self, value):
        item = main.ToolItem(value, main.Tool.PRICES.get(value, 0))
        self.game.toolbox.add(item)
        self.game.ensure_board_cells()
        return item

    def _graft(self, modifier):
        item = self._tool(main.Tool.REUSABLE)
        self.assertEqual(main.Tool.modifies(main.Tool.REUSABLE),
                         (modifier, 1))
        return item

    def _use(self, actor, subject=None):
        self.game.selection = [actor] + ([subject] if subject is not None else [])
        self.game._refresh_actor()
        if (getattr(actor, "kind", None) == "tool"
                and main.Tool.modifies(actor.value) is not None):
            self.game.selected_tool = actor
            return self.game._apply_modifier_tool(actor)
        return self.game._apply_action()


class TheRuleTests(FreeItemCase):
    """What counts as free, and what the words and the rule say about it."""

    def test_a_free_item_is_never_reusable_a_priced_one_can_be(self):
        free_action = self._action(main.Action.STRENGTH)
        paid_action = self._action(main.Action.EYEBALL)
        free_tool = self._tool(main.Tool.BRICK)
        paid_tool = self._tool(main.Tool.SHOVEL)

        self.assertEqual(components.item_energy_cost(free_action), 0)
        self.assertEqual(components.item_energy_cost(free_tool), 0)
        self.assertFalse(components.can_be_reusable(free_action))
        self.assertFalse(components.can_be_reusable(free_tool))
        self.assertGreater(components.item_energy_cost(paid_action), 0)
        self.assertGreater(components.item_energy_cost(paid_tool), 0)
        self.assertTrue(components.can_be_reusable(paid_action))
        self.assertTrue(components.can_be_reusable(paid_tool))

    def test_the_modifier_never_reaches_the_words_of_a_free_item(self):
        for item in (self._action(main.Action.STRENGTH),
                     self._tool(main.Tool.BRICK)):
            with self.subTest(kind=getattr(item, "kind", None)):
                main.Modifier.add(item, main.Modifier.REUSABLE, 1)
                self.assertTrue(main.Modifier.has(item, main.Modifier.REUSABLE))
                self.assertNotIn(main.Keyword.REUSABLE, main.Keyword.of(item))
                self.assertFalse(main.Keyword.survives(item))

    def test_a_priced_item_still_wears_the_word(self):
        shovel = self._tool(main.Tool.SHOVEL)
        main.Modifier.add(shovel, main.Modifier.REUSABLE, 1)
        self.assertIn(main.Keyword.REUSABLE, main.Keyword.of(shovel))
        self.assertTrue(main.Keyword.survives(shovel))

    def test_a_discount_that_makes_an_item_free_takes_its_reusability(self):
        # The rule reads what a use really costs, so a card DeepSeek made free is
        # free — and a free item is not reusable.
        shovel = self._tool(main.Tool.SHOVEL)
        main.Modifier.add(shovel, main.Modifier.REUSABLE, 1)
        self.assertTrue(components.can_be_reusable(shovel))

        main.Modifier.add(shovel, main.Modifier.DISCOUNT, 1)

        self.assertEqual(components.item_energy_cost(shovel), 0)
        self.assertFalse(components.can_be_reusable(shovel))
        self.assertFalse(main.Keyword.survives(shovel))
        self.assertNotIn(main.Keyword.REUSABLE, main.Keyword.of(shovel))


class TheGrantorsRefuseItTests(FreeItemCase):
    """The Lacquer and the Reusable graft: refused, with the item kept."""

    def test_the_lacquer_refuses_a_free_action(self):
        lacquer = self._action(main.Action.LACQUER)
        free = self._action(main.Action.STRENGTH)

        self.assertFalse(self._use(lacquer, free))

        self.assertIn("costs no energy", self.game.shop_message)
        self.assertNotIn(main.Keyword.REUSABLE, main.Keyword.of(free))
        self.assertTrue(self.game.owns_item(lacquer), "the Lacquer was spent")
        self.assertIn(lacquer, self.game.actions)

    def test_the_lacquer_refuses_a_free_tool(self):
        lacquer = self._action(main.Action.LACQUER)
        brick = self._tool(main.Tool.BRICK)

        self.assertFalse(self._use(lacquer, brick))

        self.assertIn("costs no energy", self.game.shop_message)
        self.assertFalse(main.Keyword.survives(brick))
        self.assertIn(lacquer, self.game.actions, "the Lacquer was spent")

    def test_the_lacquer_still_works_on_a_priced_item(self):
        lacquer = self._action(main.Action.LACQUER)
        shovel = self._tool(main.Tool.SHOVEL)

        self.assertTrue(self._use(lacquer, shovel))

        self.assertTrue(main.Keyword.survives(shovel))
        self.assertIn(main.Keyword.REUSABLE, main.Keyword.of(shovel))
        self.assertNotIn(lacquer, self.game.actions, "the Lacquer was not spent")

    def test_the_reusable_tool_refuses_a_free_action(self):
        free = self._action(main.Action.LANTERN)
        graft = self._graft(main.Modifier.REUSABLE)

        self.assertFalse(self._use(graft, free))

        self.assertIn("costs no energy", self.game.shop_message)
        self.assertFalse(main.Keyword.survives(free))
        self.assertIn(graft, self.game.toolbox.every_item(),
                      "the reusable tool was eaten")

    def test_the_reusable_tool_still_works_on_a_priced_action(self):
        paid = self._action(main.Action.EYEBALL)
        graft = self._graft(main.Modifier.REUSABLE)

        self.assertTrue(self._use(graft, paid))

        self.assertTrue(main.Keyword.survives(paid))
        self.assertEqual(main.Modifier.stacks(paid, main.Modifier.REUSABLE), 1)
        self.assertIn(graft, self.game.drawable_deck_items(),
                      "the reusable tool did not return to the deck")

    def test_can_apply_says_so(self):
        free = self._action(main.Action.STRENGTH)
        paid = self._action(main.Action.EYEBALL)
        self.assertFalse(main.Modifier.can_apply(main.Modifier.REUSABLE, free))
        self.assertTrue(main.Modifier.can_apply(main.Modifier.REUSABLE, paid))


class TheUseStillSpendsItTests(FreeItemCase):
    """A free item that somehow carries the modifier is spent like any other."""

    def test_a_free_action_is_discarded(self):
        free = self._action(main.Action.DEEPSEEK)
        main.Modifier.add(free, main.Modifier.REUSABLE, 1)
        discarded = self.game.discarded_items_run

        self.game._consume_action(free)

        self.assertNotIn(free, self.game.actions)
        self.assertEqual(self.game.discarded_items_run, discarded)

    def test_a_free_consume_tool_is_thrown_away(self):
        brick = self._tool(main.Tool.BRICK)
        main.Modifier.add(brick, main.Modifier.REUSABLE, 1)

        note = self.game._use_up_tool(brick)

        self.assertIn("is destroyed", note)
        self.assertFalse(self.game.owns_item(brick))


class SheerLuckTests(FreeItemCase):
    """The one word the same request took off a card."""

    def test_it_no_longer_says_consume(self):
        sheer = self._tool(main.Tool.SHEER_LUCK)
        self.assertEqual(main.Tool.energy(main.Tool.SHEER_LUCK), 0)
        self.assertIn(main.Tool.SHEER_LUCK, main.Tool.QUIET_FATE)
        self.assertFalse(main.Tool.states_fate(main.Tool.SHEER_LUCK))
        self.assertEqual(main.Keyword.line(sheer), "break, fix, unsized")
        self.assertNotIn(main.Keyword.CONSUME, main.Keyword.of(sheer))
        # Its own line says where a use leaves it, which is why the word is not
        # needed: a tool is discarded back into the deck, never consumed.
        self.assertIn("discarded back into the deck",
                      main.Tool.description(main.Tool.SHEER_LUCK))

    def test_it_cannot_be_made_reusable_either(self):
        sheer = self._tool(main.Tool.SHEER_LUCK)
        self.assertFalse(components.can_be_reusable(sheer))
        # The Lacquer refuses it...
        lacquer = self._action(main.Action.LACQUER)
        self.assertFalse(self._use(lacquer, sheer))
        self.assertIn("costs no energy", self.game.shop_message)
        # ...and the modifier itself gives it nothing even where it lands.
        main.Modifier.add(sheer, main.Modifier.REUSABLE, 1)
        self.assertFalse(main.Keyword.survives(sheer))
