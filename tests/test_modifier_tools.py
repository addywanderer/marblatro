"""The former modifier items that are tools now, and the removed modifier pack.

User request: "remove modifier pack and reliquary. convert golden, diamond,
negative, version 2, reusable, token into tools and comment out all other
modifier items. update the collection accordingly."
"""

import re

from tests.game_test_case import *


class RemovedModifierContentTests(GameTestCase):
    """The Modifier Pack, the Reliquary and the other modifier items are gone."""

    def test_modifier_pack_is_gone(self):
        self.assertFalse(hasattr(main.Pack, "MODIFIER"))
        self.assertNotIn(10, main.Pack.ORDER)
        self.assertNotIn(10, main.Pack.DEALABLE)
        self.assertNotIn(10, main.Pack.RANDOM_SOURCES)
        self.assertNotIn("Modifier Pack",
                         [main.Pack.name(value) for value in main.Pack.ORDER])

    def test_reliquary_is_gone(self):
        self.assertFalse(hasattr(main.Structure, "RELIQUARY"))
        self.assertNotIn(24, main.Structure.ORDER)
        self.assertNotIn(24, main.Structure.RESULTS)
        self.assertNotIn(24, main.Structure.NAMES)
        offered = {value for level in main.LEVELS
                   for value in level.authored_structures}
        self.assertNotIn(24, offered)

    def test_the_other_modifier_items_are_not_tools_or_collection_entries(self):
        for name in ("FORGOTTEN", "TEMPORARY", "RETRIGGERABLE", "FLIPPED",
                     "DISABLED", "EXHAUST", "DISCOUNT"):
            with self.subTest(name=name):
                self.assertFalse(hasattr(main.Tool, name))
        self.assertEqual(main.Modifier.CODEX, ())
        self.assertEqual(main.Modifier.PACKABLE, ())

    def test_collection_has_the_six_tools_and_no_modifier_pack_or_reliquary(self):
        self.game._unlock_entire_collection()
        entries = self.game._collection_entries()
        tools = {entry[1]: entry[2] for entry in entries if entry[0] == "tool"}
        for value, expected in (
                (main.Tool.GOLDEN, "Golden"),
                (main.Tool.DIAMOND, "Diamond"),
                (main.Tool.NEGATIVE, "Negative"),
                (main.Tool.VERSION_2, "Version 2"),
                (main.Tool.REUSABLE, "Reusable"),
                (main.Tool.TOKEN, "Token")):
            with self.subTest(tool=expected):
                self.assertEqual(tools[value], expected)
        self.assertFalse(any(entry[0] == "modifier" for entry in entries))
        self.assertFalse(any(entry[0] == "pack" and entry[1] == 10
                             for entry in entries))
        self.assertFalse(any(entry[0] == "structure" and entry[1] == 24
                             for entry in entries))


class ModifierToolCatalogueTests(GameTestCase):
    """The six converted tools live in the Tool catalogue."""

    def test_six_tools_are_priced_described_and_in_the_tool_pack(self):
        wanted = (main.Tool.GOLDEN, main.Tool.DIAMOND, main.Tool.NEGATIVE,
                  main.Tool.VERSION_2, main.Tool.REUSABLE, main.Tool.TOKEN)
        for value in wanted:
            with self.subTest(tool=main.Tool.name(value)):
                self.assertIn(value, main.Tool.ORDER)
                self.assertIn(value, main.Tool.PACK_ORDER)
                self.assertTrue(main.Tool.description(value))
                self.assertTrue(main.Tool.comment(value))
                self.assertIn(value, main.Tool.COLORS)
                self.assertIn(value, main.Tool.GLYPHS)
                self.assertIn(value, main.Tool.PRICES)
                self.assertEqual(main.Tool.energy(value), 1)
                self.assertEqual(main.Tool.verbs(value), ())
                self.assertIsNotNone(main.Tool.modifies(value))
                self.assertEqual(main.Tool.modify_target(value), "item")

    def test_info_box_describes_the_modifier_and_its_targets(self):
        for value in (main.Tool.GOLDEN, main.Tool.DIAMOND,
                      main.Tool.NEGATIVE, main.Tool.VERSION_2,
                      main.Tool.REUSABLE, main.Tool.TOKEN):
            item = main.ToolItem(value, main.Tool.PRICES[value])
            rows = self.game._describe_item(item)
            labels = [label for label, _text in rows]
            with self.subTest(tool=main.Tool.name(value)):
                self.assertTrue(any(label.startswith("Modifier - ")
                                    for label in labels))
                self.assertIn("Applies to", labels)
                self.assertIn("Ability - Modify", labels)
                usage = dict(rows)["Ability - Modify"]
                self.assertIn("own items", usage)
                self.assertIsNone(re.search(
                    r"\bactions?\b", " ".join(str(text) for _l, text in rows),
                    re.IGNORECASE))

    def test_tool_pack_options_include_the_converted_tools(self):
        values = {value for kind, value in components.tool_pack_options()
                  if kind == "tool"}
        for value in (main.Tool.GOLDEN, main.Tool.DIAMOND,
                      main.Tool.NEGATIVE, main.Tool.VERSION_2,
                      main.Tool.REUSABLE, main.Tool.TOKEN):
            self.assertIn(value, values)


class ModifierToolUseTests(GameTestCase):
    """Using each converted tool writes its modifier through the real door."""

    def _add(self, item):
        self.game.toolbox.add(item)
        self.game.ensure_board_cells()
        return item

    def _block_item(self):
        return self._add(main.BlockItem(
            0, 0, main.Shape.RECT, main.Effect.NONE,
            main.Scorer.CHIPS_ADD, 10, 20, "Rect"))

    def _tool(self, value):
        return self._add(main.ToolItem(value, main.Tool.PRICES[value]))

    def _action(self, value):
        item = main.ActionItem(value, main.Action.PRICES.get(value, 0))
        self.game._adopt_action(item)
        return item

    def _pour(self, tool, subject):
        self.game.energy = 10
        self.game.selection = [tool, subject]
        self.game._refresh_actor()
        self.game.selected_tool = tool
        return self.game._apply_modifier_tool(tool)

    def test_golden_and_diamond_climb_the_tier_ladder(self):
        block = self._block_item()
        before = block.scorer_amount
        golden = self._tool(main.Tool.GOLDEN)
        self.assertTrue(self._pour(golden, block))
        self.assertEqual(main.Quality.of(block), main.Quality.GOLDEN)
        self.assertEqual(block.scorer_amount, before * 2)
        self.assertIn(golden, self.game.drawable_deck_items())
        self.assertEqual(self.game.energy, 9)

        diamond = self._tool(main.Tool.DIAMOND)
        self.assertTrue(self._pour(diamond, block))
        self.assertEqual(main.Quality.of(block), main.Quality.DIAMOND)
        self.assertEqual(block.scorer_amount, before * 4)

        # Diamond refuses a plain item and keeps the tool.
        plain = self._block_item()
        refused = self._tool(main.Tool.DIAMOND)
        self.game.energy = 10
        self.assertFalse(self._pour(refused, plain))
        self.assertIn(refused, self.game.toolbox.every_item())
        self.assertEqual(self.game.energy, 10)

    def test_negative_curse_tool_flips_the_target(self):
        block = self._block_item()
        before = block.scorer_amount
        negative = self._tool(main.Tool.NEGATIVE)
        self.assertTrue(self._pour(negative, block))
        self.assertTrue(main.Modifier.has(block, main.Modifier.NEGATIVE))
        self.assertEqual(block.scorer_amount,
                         components.scale_magnitude(before,
                                                    main.NEGATIVE_FACTOR))

    def test_version_2_tool_upgrades_an_upgradeable_action(self):
        value = next(v for v in main.Action.ORDER if main.Action.can_upgrade(v))
        action = self._action(value)
        tool = self._tool(main.Tool.VERSION_2)
        self.assertTrue(self._pour(tool, action))
        self.assertEqual(action.version, 2)
        self.assertTrue(main.Modifier.has(action, main.Modifier.V2))

        locked = next(v for v in main.Action.ORDER
                      if not main.Action.can_upgrade(v))
        not_upgradeable = self._action(locked)
        refused = self._tool(main.Tool.VERSION_2)
        self.game.energy = 10
        self.assertFalse(self._pour(refused, not_upgradeable))
        self.assertEqual(not_upgradeable.version, 1)
        self.assertIn(refused, self.game.toolbox.every_item())

    def test_reusable_tool_makes_a_paid_tool_survive(self):
        shovel = self._tool(main.Tool.SHOVEL)
        tool = self._tool(main.Tool.REUSABLE)
        self.assertTrue(self._pour(tool, shovel))
        self.assertTrue(main.Modifier.has(shovel, main.Modifier.REUSABLE))
        self.assertTrue(main.Keyword.survives(shovel))

        free = self._tool(main.Tool.BRICK)
        refused = self._tool(main.Tool.REUSABLE)
        self.game.energy = 10
        self.assertFalse(self._pour(refused, free))
        self.assertIn(refused, self.game.toolbox.every_item())

    def test_token_tool_turns_a_block_into_a_one_run_token(self):
        block = self._block_item()
        token_tool = self._tool(main.Tool.TOKEN)
        self.assertTrue(self._pour(token_tool, block))
        self.assertEqual(len(self.game.tokens), 1)
        token = self.game.tokens[0]
        self.assertEqual(token.runs_left, 1)
        self.assertEqual(token.block.scorer, main.Scorer.CHIPS_ADD)
        self.assertTrue(main.Modifier.has(block, main.Modifier.TOKEN))
        self.assertNotIn(block, self.game.toolbox.items)

    def test_using_a_modifier_tool_through_s_works(self):
        block = self._block_item()
        tool = self._tool(main.Tool.GOLDEN)
        self.game.energy = 10
        self.game.selection = [tool, block]
        self.game._refresh_actor()
        self.game.selected_tool = tool
        self.assertTrue(self.game._use_ability())
        self.assertEqual(main.Quality.of(block), main.Quality.GOLDEN)

    def test_vodka_still_pours_forgotten_onto_a_card(self):
        card = main.CardItem(main.Card.JOKER, main.Card.PRICES[main.Card.JOKER])
        self.game.cards.append(card)
        self.game._on_item_gained(card)
        vodka = self._tool(main.Tool.VODKA)
        self.assertTrue(self._pour(vodka, card))
        self.assertEqual(main.Modifier.stacks(card, main.Modifier.FORGOTTEN),
                         main.MAGNITUDES.VODKA_FORGOTTEN)
