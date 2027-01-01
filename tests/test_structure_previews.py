"""Structure previews: a selected verb tool shows what it can open.

User request: "when a tool that can break, fix, dig, or reveal is selected,
change the icon of all structures that can be unlocked with that tool to the
icon of the pack that they give when that tool is used on them, and box them in
a blue color. ex. when 'flashlight' is selected and there is a 'pit' structure
on the board, then, while flashlight is selected, change the pit's icon to a
normal-sized tool pack and outline it in blue."
"""

from tests.game_test_case import *


class StructurePreviewTests(GameTestCase):
    def _tool(self, value):
        return main.ToolItem(value, 0)

    def _structure(self, value):
        return main.StructureItem(value, 0)

    def _seat(self, item):
        self.game.toolbox.add(item)
        self.game.ensure_board_cells()
        if self.game.item_cell(item) is not None:
            return item
        claimed = set(self.game.grid)
        claimed |= {self.game.item_cell(other)
                    for other in self.game.owned_items()
                    if self.game.item_cell(other) is not None}
        for cell in sorted(self.game.unlocked_cells):
            if cell in claimed or self.game.is_cell_locked(*cell):
                continue
            self.game.set_item_cell(item, cell)
            claimed.add(cell)
            return item
        self.fail("no free board square for the test item")

    def _select(self, item):
        self.game._clear_toolbox_selection()
        self.game._toggle_item_selection(item)

    def _draw(self):
        self.game.screen.fill((0, 0, 0))
        with mock.patch("main.pygame.mouse.get_pos", return_value=(0, 0)):
            self.game.draw()

    def _rect(self, item):
        return self.game._board_item_rect(*self.game.item_cell(item))

    def test_a_selected_flashlight_previews_the_pit_as_a_tool_pack(self):
        pit = self._seat(self._structure(main.Structure.PIT))
        flashlight = self._seat(self._tool(main.Tool.FLASHLIGHT))
        self._select(flashlight)

        self.assertEqual(self.game.structure_reward_preview(pit),
                         (main.Verb.REVEAL, "pack", main.Pack.TOOL))

    def test_the_pit_paints_a_tool_pack_and_a_blue_box(self):
        pit = self._seat(self._structure(main.Structure.PIT))
        flashlight = self._seat(self._tool(main.Tool.FLASHLIGHT))
        rect = self._rect(pit)

        self._draw()
        without = self.game.screen.get_at((rect.centerx, rect.centery))[:3]
        self.assertNotEqual(without, tuple(main.BLUE))

        self._select(flashlight)
        self._draw()
        centre = self.game.screen.get_at((rect.centerx, rect.centery))[:3]
        self.assertEqual(tuple(centre), tuple(main.Pack.color(main.Pack.TOOL)))
        self.assertEqual(
            self.game.screen.get_at((rect.x + 1, rect.y + 1))[:3],
            tuple(main.BLUE))

    def test_a_structure_the_tool_cannot_open_is_not_previewed_or_boxed(self):
        pit = self._seat(self._structure(main.Structure.PIT))
        vault = self._seat(self._structure(main.Structure.VAULT))
        flashlight = self._seat(self._tool(main.Tool.FLASHLIGHT))
        self._select(flashlight)

        self.assertIsNone(self.game.structure_reward_preview(vault))
        self._draw()
        vault_rect = self._rect(vault)
        self.assertNotEqual(
            self.game.screen.get_at((vault_rect.x + 1, vault_rect.y + 1))[:3],
            tuple(main.BLUE))
        pit_rect = self._rect(pit)
        self.assertEqual(
            self.game.screen.get_at((pit_rect.x + 1, pit_rect.y + 1))[:3],
            tuple(main.BLUE))

    def test_clearing_the_tool_clears_the_preview(self):
        pit = self._seat(self._structure(main.Structure.PIT))
        flashlight = self._seat(self._tool(main.Tool.FLASHLIGHT))
        self._select(flashlight)
        self.assertIsNotNone(self.game.structure_reward_preview(pit))

        self.game._clear_toolbox_selection()
        self.assertIsNone(self.game.structure_reward_preview(pit))
        self._draw()
        rect = self._rect(pit)
        self.assertNotEqual(
            self.game.screen.get_at((rect.x + 1, rect.y + 1))[:3],
            tuple(main.BLUE))

    def test_the_selected_target_is_boxed_blue_over_its_role_frame(self):
        pit = self._seat(self._structure(main.Structure.PIT))
        flashlight = self._seat(self._tool(main.Tool.FLASHLIGHT))
        self._select(flashlight)
        self.game._toggle_item_selection(pit)
        self.assertEqual(self.game.selection_color(pit), main.RED)

        self._draw()
        rect = self._rect(pit)
        self.assertEqual(
            self.game.screen.get_at((rect.x + 1, rect.y + 1))[:3],
            tuple(main.BLUE))

    def test_every_verb_tool_previews_exactly_what_it_can_open(self):
        tools = (main.Tool.SHOVEL, main.Tool.FLASHLIGHT,
                 main.Tool.SCREWDRIVER, main.Tool.HAMMER)
        for tool_value in tools:
            tool = self._tool(tool_value)
            verbs = main.Tool.verbs(tool_value)
            for structure_value in main.Structure.ORDER:
                item = self._structure(structure_value)
                self.game.selection = [tool]
                expected_verb = next(
                    (verb for verb in verbs
                     if main.Structure.result(structure_value, verb)
                     is not None), None)
                preview = self.game.structure_reward_preview(item)
                with self.subTest(tool=main.Tool.name(tool_value),
                                  structure=main.Structure.name(structure_value)):
                    if expected_verb is None:
                        self.assertIsNone(preview)
                    else:
                        kind, value = main.Structure.result(
                            structure_value, expected_verb)
                        self.assertEqual(preview, (expected_verb, kind, value))

    def test_multi_verb_tools_preview_the_first_verb_they_try(self):
        pit = self._structure(main.Structure.PIT)
        brick = self._tool(main.Tool.BRICK)
        self.game.selection = [brick]
        self.assertEqual(self.game.structure_reward_preview(pit),
                         (main.Verb.DIG, "pack", main.Pack.PART))

        multi = self._tool(main.Tool.MULTI_TOOL)
        self.game.selection = [multi]
        self.assertEqual(self.game.structure_reward_preview(pit),
                         (main.Verb.DIG, "pack", main.Pack.PART))

        flashlight = self._tool(main.Tool.FLASHLIGHT)
        self.game.selection = [flashlight]
        self.assertEqual(self.game.structure_reward_preview(pit),
                         (main.Verb.REVEAL, "pack", main.Pack.TOOL))

    def test_non_pack_openings_still_preview_and_are_boxed(self):
        mirror = self._seat(self._structure(main.Structure.MIRROR))
        screwdriver = self._seat(self._tool(main.Tool.SCREWDRIVER))
        self._select(screwdriver)

        self.assertEqual(self.game.structure_reward_preview(mirror),
                         (main.Verb.FIX, "action", main.Action.RECOGNITION))
        self.assertIsNone(main.ui.preview_pack_type("action",
                                                    main.Action.RECOGNITION))
        self._draw()
        rect = self._rect(mirror)
        self.assertEqual(
            self.game.screen.get_at((rect.x + 1, rect.y + 1))[:3],
            tuple(main.BLUE))

    def test_the_marble_opened_bellows_is_never_previewed(self):
        bellows = self._structure(main.Structure.BELLOWS)
        for tool_value in (main.Tool.MULTI_TOOL, main.Tool.DRILL,
                           main.Tool.SHOVEL):
            self.game.selection = [self._tool(tool_value)]
            self.assertIsNone(self.game.structure_reward_preview(bellows))

    def test_a_selected_structure_on_its_own_is_not_a_previewing_tool(self):
        pit = self._structure(main.Structure.PIT)
        self.game.selection = [pit]
        self.assertIsNone(self.game.selected_verb_opener())
        self.assertIsNone(self.game.structure_reward_preview(pit))

    def test_pack_preview_covers_ball_packs_and_trades(self):
        self.assertEqual(main.ui.preview_pack_type("pack", main.Pack.CARD),
                         main.Pack.CARD)
        self.assertEqual(main.ui.preview_pack_type("ball", 0), "ball")
        self.assertEqual(main.ui.preview_pack_type("marble", 0), "marble")
        self.assertEqual(main.ui.preview_pack_type("trade", main.Pack.RANDOM),
                         main.Pack.RANDOM)
        self.assertIsNone(main.ui.preview_pack_type("cash", 0))
        self.assertIsNone(main.ui.preview_pack_type("shop", 0))
        self.assertIsNone(main.ui.preview_pack_type("merge", 2))
