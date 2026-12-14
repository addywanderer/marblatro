"""What a DESTROYED item leaves behind: a random pack, centred on the Start.

User request: "If an item is destroyed (which is different from being sold) then
create a pack, centered around the start block like drawn items and structures."

Destroying used to be the one fate that paid nothing at all: selling pays cash
(see Game._sell_selected_item), a spent tool goes back to the deck, and what an
effect destroyed simply vanished. Now the three items whose whole purpose is
destruction — Toad juice, a Wasteful block and a Stormcloud (see
components.destroys_other_items) — leave the pack Deep Pockets makes: the shop's
own roller picks its type by rarity and its size flat, and it is seated through
the ordinary door, in rings around the START block.

The second request puts the same rule in the box: "for all items that can
destroy other items, add this to their info pop-ups."
"""

from tests.game_test_case import *  # noqa: F401,F403


class DestructionPackCase(GameTestCase):
    """A live game with a Start block to seat around and a pack counter."""

    START_CELL = (5, 4)

    def setUp(self):
        super().setUp()
        self.game.grid[self.START_CELL] = main.Block(
            self.START_CELL[0], self.START_CELL[1], scorer=main.Scorer.START)

    def _packs(self):
        return [item for item in self.game.toolbox.every_item()
                if getattr(item, "kind", None) == "pack"]

    def _new_packs(self, before):
        made = [item for item in self._packs() if item not in before]
        return made

    def _start_distance(self, cell):
        """How many rings from the Start block ``cell`` stands (Chebyshev)."""
        return max(abs(cell[0] - self.START_CELL[0]),
                   abs(cell[1] - self.START_CELL[1]))

    def _placed_block(self):
        """One of the player's own blocks standing on the board."""
        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.CHIPS_ADD, 10, 20, "Rect +Chips")
        self.game.toolbox.add(item)
        self.game.ensure_board_cells()
        cell = self.game.item_cell(item)
        self.game._equip_block(item)
        self.game._place_block_at(*cell)
        return self.game.grid[cell]

    def _toad_juice(self):
        action = main.ActionItem(main.Action.TOAD_JUICE,
                                 main.Action.PRICES[main.Action.TOAD_JUICE])
        self.game._adopt_action(action)
        return action

    def _use_toad_juice(self, subject):
        action = self._toad_juice()
        self.game.selection = [action, subject]
        self.game._refresh_actor()
        return self.game._apply_action()

    def _structure(self, value):
        item = main.StructureItem(value, main.Structure.PRICES[value])
        item.is_level_structure = True
        self.game.shop.items.append(item)
        self.game.set_item_cell(item, self.game._first_free_cell())
        return item

    def _use_stormcloud(self, version=1, *subjects):
        action = main.ActionItem(main.Action.STORMCLOUD,
                                 main.Action.PRICES[main.Action.STORMCLOUD],
                                 version=version)
        self.game._adopt_action(action)
        self.game.selection = [action] + list(subjects)
        self.game._refresh_actor()
        return self.game._apply_action()


class DestructionPackTests(DestructionPackCase):
    """What the three destroyers leave behind."""

    def test_the_three_items_that_destroy_another_item(self):
        def destroys(item):
            return main.components.destroys_other_items(item)

        self.assertTrue(destroys(self._toad_juice()))
        self.assertTrue(destroys(main.ActionItem(main.Action.STORMCLOUD, 40)))
        self.assertTrue(destroys(main.Block(0, 0, effect=main.Effect.WASTEFUL)))
        self.assertTrue(destroys(main.BlockItem(
            0, 0, main.Shape.RECT, main.Effect.WASTEFUL, main.Scorer.NONE,
            0, 0, "Wasteful Rect")))

    def test_the_items_that_destroy_nothing_are_left_out(self):
        def destroys(item):
            return main.components.destroys_other_items(item)

        # A card that does something else...
        self.assertFalse(destroys(main.ActionItem(main.Action.LANTERN, 30)))
        # ...the Stormcloud's v2, which tears nothing down (user request: "for
        # the v2 upgrade of the action 'stormcloud', make it instead not destroy
        # a structure when used")...
        self.assertFalse(destroys(
            main.ActionItem(main.Action.STORMCLOUD, 40, version=2)))
        # ...a block with no effect that destroys anything...
        self.assertFalse(destroys(main.Block(0, 0, effect=main.Effect.BOUNCY)))
        # ...and a loose Wasteful COMPONENT, which destroys nothing until it is
        # assembled into a block.
        self.assertFalse(destroys(main.Component.effect_component(
            main.Effect.WASTEFUL)))

    def test_toad_juice_leaves_a_pack_where_the_item_was(self):
        block = self._placed_block()
        before = self._packs()

        self.assertTrue(self._use_toad_juice(block))

        made = self._new_packs(before)
        self.assertEqual(len(made), 1, "a destroyed item should leave one pack")
        pack = made[0]
        self.assertIn(pack.pack_type, main.Pack.DEALABLE)
        self.assertIn(pack.size, main.Pack.SIZE_ORDER)
        self.assertIsNotNone(self.game.item_cell(pack))
        self.assertTrue(self.game.owns_item(pack))
        # It takes its place beside the Start block, exactly as a drawn item
        # does (user request: "centered around the start block like drawn items
        # and structures").
        self.assertLessEqual(self._start_distance(self.game.item_cell(pack)), 2)
        self.assertIn(pack.name, self.game.shop_message)

    def test_the_pack_is_seated_on_an_unlocked_square(self):
        block = self._placed_block()
        before = self._packs()

        self._use_toad_juice(block)

        pack = self._new_packs(before)[0]
        self.assertIn(self.game.item_cell(pack), self.game.unlocked_cells)

    def test_a_refused_destruction_leaves_no_pack(self):
        # Toad juice with nothing to destroy spends nothing and pays nothing.
        before = self._packs()
        action = self._toad_juice()
        self.game.selection = [action]
        self.game._refresh_actor()

        self.assertFalse(self.game._apply_action())

        self.assertEqual(self._new_packs(before), [])

    def test_a_stormcloud_leaves_a_pack_for_each_structure_it_tears_down(self):
        # The Pit is opened (and pays a Part PACK of its own), and the Chest —
        # which pays cash, never a pack — is the one torn down. So the only new
        # pack is the one the destruction leaves.
        opened = self._structure(main.Structure.PIT)
        struck = self._structure(main.Structure.CHEST)
        before = len(self._packs())

        self.assertTrue(self._use_stormcloud(1, opened))

        self.assertNotIn(struck, self.game.level_structures(),
                         "the chest was left standing")
        self.assertEqual(len(self._packs()) - before, 2)   # the pit's + the pack

    def test_a_v2_stormcloud_tears_nothing_down_and_leaves_no_pack(self):
        opened = self._structure(main.Structure.CRYSTAL_POOL)   # an ACTION
        struck = self._structure(main.Structure.CHEST)
        before = self._packs()

        self.assertTrue(self._use_stormcloud(2, opened))

        self.assertIn(struck, self.game.level_structures())
        self.assertEqual(self._new_packs(before), [])

    def test_selling_an_item_leaves_no_pack(self):
        # The distinction the request is about: a SOLD item pays cash, not a
        # pack (see Game._sell_selected_item).
        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.CHIPS_ADD, 10, 20, "Rect +Chips")
        self.game.toolbox.add(item)
        self.game.ensure_board_cells()
        before = self._packs()
        cash = self.game.cash

        self.game.selected_toolbox_item = item
        self.game._sell_selected_item()

        self.assertFalse(self.game.owns_item(item))
        self.assertGreater(self.game.cash, cash)
        self.assertEqual(self._new_packs(before), [])


class DestroyerInfoBoxTests(DestructionPackCase):
    """The rule in the box of every item that can destroy another."""

    def _destroy_row(self, item):
        return dict(self.game._describe_item(item)).get("Destroying")

    def test_every_destroyer_says_what_it_leaves(self):
        for name, item in (("Toad juice", self._toad_juice()),
                           ("Stormcloud", main.ActionItem(
                               main.Action.STORMCLOUD, 40)),
                           ("a Wasteful block",
                            main.Block(0, 0, effect=main.Effect.WASTEFUL)),
                           ("a Wasteful block item", main.BlockItem(
                               0, 0, main.Shape.RECT, main.Effect.WASTEFUL,
                               main.Scorer.NONE, 0, 0, "Wasteful Rect"))):
            with self.subTest(item=name):
                row = self._destroy_row(item)
                self.assertIsNotNone(row, f"{name} should say what it leaves")
                self.assertIn("random pack", row)
                self.assertIn("Start", row)

    def test_an_item_that_destroys_nothing_has_no_such_row(self):
        for name, item in (("a Lantern", main.ActionItem(main.Action.LANTERN, 30)),
                           ("a v2 Stormcloud", main.ActionItem(
                               main.Action.STORMCLOUD, 40, version=2)),
                           ("a plain block",
                            main.Block(0, 0, effect=main.Effect.BOUNCY)),
                           ("a loose Wasteful part",
                            main.Component.effect_component(
                                main.Effect.WASTEFUL))):
            with self.subTest(item=name):
                self.assertIsNone(self._destroy_row(item))
