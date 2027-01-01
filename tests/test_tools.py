"""The tools beyond the four starters and the two one-shots.

User request: "add all 6 tools." They are the six the design conversation picked,
one per gap in the catalogue (see components.Tool):

    Glowstick      -- reveal, 0 energy: the free one-shot
    Pry Bar        -- dig + break, 2 energy: the two-verb tool
    Chisel         -- fix, 1 energy, AMOUNT = pack sizes up the reward
    Gilding Cloth  -- fix + reveal, 2 energy, AMOUNT = quality tiers up
    Wrecking Bar   -- break, 1 energy, takes the neighbours with it
    Multi-Tool     -- every verb, 1 energy: answers every door there is

Every tool is used up by its opening (user request: "items that are not reusable
should be discarded after use"), so what separates them is the energy they cost
and what they do to the reward — not whether they survive.

These tests pin the table rows down and then play each tool: what it opens, what
it spends, and what it does to the reward.
"""

import random

from tests.game_test_case import *


class ToolTableTests(GameTestCase):
    """The rows the six new tools live in."""

    NEW_TOOLS = None  # filled in setUp from components.Tool

    def setUp(self):
        super().setUp()
        tool = main.Tool
        self.NEW_TOOLS = (tool.GLOWSTICK, tool.PRY_BAR, tool.CHISEL,
                          tool.GILDING_CLOTH, tool.WRECKING_BAR, tool.MULTI_TOOL)

    def test_the_six_new_tools_are_in_the_catalogue(self):
        for value in self.NEW_TOOLS:
            with self.subTest(tool=main.Tool.name(value)):
                self.assertIn(value, main.Tool.ORDER)
                self.assertNotIn(value, main.Tool.STARTERS)
                self.assertIn(value, main.Tool.PACK_ORDER)
                self.assertTrue(main.Tool.description(value))
                self.assertTrue(main.Tool.comment(value))
                self.assertIn(value, main.Tool.COLORS)
                self.assertIn(value, main.Tool.GLYPHS)
                self.assertGreater(main.Tool.PRICES[value], 0)

    def test_the_energy_and_breadth_of_each(self):
        tool = main.Tool
        expected = {
            tool.GLOWSTICK: (0, (main.Verb.REVEAL,), True),
            tool.PRY_BAR: (2, (main.Verb.DIG, main.Verb.BREAK), True),
            tool.CHISEL: (1, (main.Verb.FIX,), True),
            tool.GILDING_CLOTH: (2, (main.Verb.FIX, main.Verb.REVEAL), True),
            tool.WRECKING_BAR: (1, (main.Verb.BREAK,), True),
            tool.MULTI_TOOL: (1, tuple(main.Verb.ORDER), True),
        }
        for value, (energy, verbs, consumes) in expected.items():
            with self.subTest(tool=tool.name(value)):
                self.assertEqual(tool.energy(value), energy)
                self.assertEqual(tool.verbs(value), verbs)
                self.assertEqual(tool.consumes(value), consumes)

    def test_every_tool_is_spent_by_its_use(self):
        # User request: "items that are not reusable should be discarded after
        # use. this is what the 'reusable' keyword does": the energy a tool
        # charges buys the opening, never a second one.
        for value in main.Tool.ORDER:
            with self.subTest(tool=main.Tool.name(value)):
                self.assertTrue(main.Tool.consumes(value))
                self.assertFalse(
                    main.Keyword.survives(main.ToolItem(value)))
        # ...and the one thing that keeps a tool is the keyword itself.
        reusable = main.ToolItem(main.Tool.SHOVEL)
        main.Modifier.add(reusable, main.Modifier.REUSABLE, 1)
        self.assertTrue(main.Keyword.survives(reusable))

    def test_the_two_amount_tools_carry_their_number(self):
        tool = main.Tool
        self.assertEqual(tool.amount(tool.CHISEL), 1)
        self.assertEqual(tool.amount(tool.GILDING_CLOTH), 1)
        for value in (tool.GLOWSTICK, tool.PRY_BAR, tool.WRECKING_BAR,
                      tool.MULTI_TOOL, tool.SHOVEL):
            self.assertEqual(tool.amount(value), 0)
        self.assertEqual(main.ToolItem(tool.CHISEL).amount, 1)
        self.assertEqual(main.ToolItem(tool.SHOVEL).amount, 0)

    def test_only_the_wrecking_bar_sweeps(self):
        for value in main.Tool.ORDER:
            with self.subTest(tool=main.Tool.name(value)):
                self.assertEqual(main.Tool.sweeps(value),
                                 value == main.Tool.WRECKING_BAR)

    def test_a_pack_size_moves_up_the_ladder_and_stops_at_the_top(self):
        tool = main.Tool
        self.assertEqual(tool.bigger_pack_size(main.Pack.NORMAL, 1),
                         main.Pack.BIG)
        self.assertEqual(tool.bigger_pack_size(main.Pack.GIGA, 1),
                         main.Pack.GIGA)
        self.assertEqual(
            tool.bigger_pack_size(main.Pack.NORMAL, 20), main.Pack.SIZE_ORDER[-1])

    def test_a_quality_moves_up_the_tiers_and_stops_at_diamond(self):
        tool = main.Tool
        self.assertEqual(tool.better_quality(main.Quality.NORMAL, 1),
                         main.Quality.GOLDEN)
        self.assertEqual(tool.better_quality(main.Quality.GOLDEN, 1),
                         main.Quality.DIAMOND)
        self.assertEqual(tool.better_quality(main.Quality.DIAMOND, 3),
                         main.Quality.DIAMOND)


class NewToolPlayTests(GameTestCase):
    """Each tool, played the way the player plays it."""

    def setUp(self):
        super().setUp()
        self.game.title_screen = False
        self.game.ensure_board_cells()
        self._start_block()

    # --- helpers ------------------------------------------------------------

    def _start_block(self):
        game = self.game
        existing = [block for block in game.board_blocks()
                    if block.scorer == main.Scorer.START]
        if existing:
            return (existing[0].x, existing[0].y)
        cell = next(c for c in sorted(game.unlocked_cells)
                    if game.item_at_cell(c) is None and c not in game.grid)
        game.grid[cell] = main.Block(cell[0], cell[1], scorer=main.Scorer.START)
        return cell

    def _tool(self, value):
        tool = main.ToolItem(value)
        self.game.toolbox.add(tool)
        self.game.ensure_board_cells()
        self.assertIsNotNone(self._item_cell(tool))
        return tool

    def _structure(self, value, cell):
        """Stand a structure on a square NOBODY else claims (see Game.ensure_board_cells).

        A forced square that another item already claims is dropped by the next
        layout pass, so a test that wants to click one has to pick a square that
        is really free.
        """
        self.assertTrue(self._is_free(cell), f"{cell} is already taken")
        structure = main.StructureItem(value, main.Structure.PRICES[value])
        structure.is_level_structure = True
        self.game.toolbox.add(structure)
        self.game.set_item_cell(structure, cell)
        self.game.shop.items.append(structure)
        return structure

    def _is_free(self, cell):
        game = self.game
        return (cell in game.unlocked_cells and cell not in game.grid
                and game.item_at_cell(cell) is None)

    def _hud_clear(self, cell):
        """Whether the HUD's floating plates leave ``cell`` clickable."""
        rect = self.game._board_item_rect(*cell)
        return self.game.hud_panel_at(rect.center) is None

    def _free_cell(self, away_from=()):
        """A free unlocked square the HUD is not floating over.

        The bar's plates are overlays now (see Game.hud_panel_at), so a square
        under one cannot be clicked: the game's own first-free-square rule comes
        first, and a square further along the board when that one is covered.
        """
        prefer = self.game._first_free_cell(blocked=set(away_from))
        blocked = set(away_from)
        for cell in [prefer] + sorted(self.game.unlocked_cells):
            if cell is None or cell in blocked:
                continue
            if self._is_free(cell) and self._hud_clear(cell):
                return cell
        self.fail("the board has no free square")

    def _free_cells(self, offsets):
        """Free squares laid out at the given offsets from one another."""
        game = self.game
        for cell in sorted(game.unlocked_cells):
            cells = [cell] + [(cell[0] + dx, cell[1] + dy) for dx, dy in offsets]
            if all(self._is_free(other) and self._hud_clear(other)
                   for other in cells):
                return cells
        self.fail("no free squares are laid out like that")

    def _use(self, tool, structure, energy=None):
        self.game._clear_toolbox_selection()
        if energy is not None:
            self.game.energy = energy
        self._click(self._item_pos(tool))
        self._click(self._item_pos(structure))
        self._press(main.pygame.K_s)

    def _structures(self):
        return [item for item in self.game.shop.items
                if getattr(item, "is_level_structure", False)]

    def _rewards(self, kind):
        if kind == "action":
            return list(self.game.actions)
        if kind == "card":
            return list(self.game.cards)
        return [item for item in self.game.toolbox.items
                if getattr(item, "kind", None) == kind]

    # --- Glowstick ----------------------------------------------------------

    def test_a_glowstick_reveals_for_no_energy_and_is_thrown_away(self):
        glowstick = self._tool(main.Tool.GLOWSTICK)
        library = self._structure(main.Structure.LIBRARY, self._free_cell())

        self._use(glowstick, library, energy=0)

        self.assertEqual(self.game.energy, 0)          # it cost nothing
        self.assertFalse(self.game.owns_item(glowstick))
        self.assertEqual(len(self._rewards("pack")), 1)
        self.assertNotIn(library, self._structures())

    # --- Pry bar ------------------------------------------------------------

    def test_a_pry_bar_digs_and_breaks_and_is_discarded(self):
        # The two-verb tool, at two energy a use: it digs a pit and then goes
        # back in the deck, so the mirror needs a second one on the board.
        pit = self._structure(main.Structure.PIT, self._free_cell())
        mirror = self._structure(main.Structure.MIRROR, self._free_cell())
        pry_bar = self._tool(main.Tool.PRY_BAR)

        self._use(pry_bar, pit, energy=2)
        self.assertEqual(self.game.energy, 0)
        self.assert_discarded(pry_bar)

        second = self._tool(main.Tool.PRY_BAR)
        self.game.energy = 2
        self._use(second, mirror)

        self.assertEqual(len(self._rewards("action")), 1)      # Strength
        self.assert_discarded(second)

    def test_a_pry_bar_is_refused_without_its_two_energy(self):
        pry_bar = self._tool(main.Tool.PRY_BAR)
        vault = self._structure(main.Structure.VAULT, self._free_cell())

        self._use(pry_bar, vault, energy=1)

        self.assertEqual(self.game.energy, 1)
        self.assertIn(vault, self._structures())
        self.assertTrue(self.game.owns_item(pry_bar))

    # --- Multi-tool ---------------------------------------------------------

    def test_a_multi_tool_opens_any_door_for_one_energy(self):
        # User request: "make multitool cost 1 energy." What it charges for is
        # the breadth it picks its ONE opening from: it answers every door, and
        # is discarded to the deck like any other tool.
        for value in (main.Structure.QUARRY, main.Structure.SHRINE,
                      main.Structure.VAULT, main.Structure.LIBRARY):
            with self.subTest(structure=main.Structure.name(value)):
                multi_tool = self._tool(main.Tool.MULTI_TOOL)
                structure = self._structure(value, self._free_cell())
                self._use(multi_tool, structure, energy=main.MAX_ENERGY)
                self.assertEqual(self.game.energy, main.MAX_ENERGY - 1)
                self.assert_discarded(multi_tool)
                self.assertNotIn(structure, self._structures())

    def test_a_multi_tool_needs_one_energy(self):
        multi_tool = self._tool(main.Tool.MULTI_TOOL)
        quarry = self._structure(main.Structure.QUARRY, self._free_cell())

        self._use(multi_tool, quarry, energy=0)

        self.assertEqual(self.game.energy, 0)
        self.assertIn(quarry, self._structures())      # refused, nothing spent

        self._use(multi_tool, quarry, energy=1)
        self.assertEqual(self.game.energy, 0)
        self.assertNotIn(quarry, self._structures())

    # --- Chisel -------------------------------------------------------------

    def test_a_chisel_pushes_the_reward_one_pack_size_up(self):
        # The roller is pinned to the smallest size, so the only thing that can
        # move the pack up the ladder is the chisel itself.
        chisel = self._tool(main.Tool.CHISEL)
        original = random.choice
        random.choice = lambda _sizes: main.Pack.NORMAL
        try:
            plain, = self.game._structure_rewards("pack", main.Pack.PART, None)
            chiselled, = self.game._structure_rewards("pack", main.Pack.PART,
                                                     chisel)
        finally:
            random.choice = original

        self.assertEqual(plain.size, main.Pack.NORMAL)
        self.assertEqual(chiselled.size, main.Pack.BIG)

    def test_a_golden_chisel_pushes_two_sizes_up(self):
        # Two chisels folded by a golem carry an amount of 2 (see
        # Game._combine_items), so the same pinned roll comes out two rungs up.
        chisel = self._tool(main.Tool.CHISEL)
        chisel.amount = 2
        original = random.choice
        random.choice = lambda _sizes: main.Pack.NORMAL
        try:
            chiselled, = self.game._structure_rewards("pack", main.Pack.PART,
                                                     chisel)
        finally:
            random.choice = original

        self.assertEqual(chiselled.size, main.Pack.JUMBO)

    def test_a_pack_door_gets_a_bigger_pack_not_two_of_them(self):
        # A pack has a SIZE to grow, so the step goes there and the door still
        # hands over one reward (see _structure_rewards).
        chisel = self._tool(main.Tool.CHISEL)

        rewards = self.game._structure_rewards("pack", main.Pack.PART, chisel)

        self.assertEqual(len(rewards), 1)
        self.assertIn(rewards[0].size, main.Pack.SIZE_ORDER)

    def test_a_chisel_hands_over_a_copy_of_a_door_that_holds_one_item(self):
        # User request: "for structures that do not give packs, make tools that
        # push a structure's pack size higher just add another copy of whatever
        # that structure gives." The mirror is the fix door that holds a single
        # ACTION (a Recognition), which has no pack to grow — so the chisel's
        # step comes out as a second copy of that action.
        chisel = self._tool(main.Tool.CHISEL)
        mirror = self._structure(main.Structure.MIRROR, self._free_cell())

        self._use(chisel, mirror, energy=1)

        copies = [item for item in self.game.actions
                  if item.value == main.Action.RECOGNITION]
        self.assertEqual(len(copies), 2)
        for copy in copies:
            self.assertTrue(self.game.owns_item(copy))
            self.assertIsNotNone(self._item_cell(copy))    # both laid out
        self.assertIn("2x Recognition", self.game.shop_message)
        # The copies are the STEP's, and the chisel is discarded by the swing.
        self.assert_discarded(chisel)
        self.assertEqual(self.game.energy, 0)
        self.assertNotIn(mirror, self._structures())

    def test_a_golden_chisel_hands_over_two_extra_copies(self):
        # The amount is how many steps the shaping makes, and each step is a
        # copy on a door with no pack: two steps, three copies.
        chisel = self._tool(main.Tool.CHISEL)
        chisel.amount = 2
        mirror = self._structure(main.Structure.MIRROR, self._free_cell())

        self._use(chisel, mirror, energy=1)

        copies = [item for item in self.game.actions
                  if item.value == main.Action.RECOGNITION]
        self.assertEqual(len(copies), 3)
        self.assertIn("3x Recognition", self.game.shop_message)

    def test_a_single_item_door_hands_over_one_without_a_shaping_tool(self):
        # The copy rule belongs to the TOOL, not to the door: bare, the door is
        # still worth exactly one reward.
        rewards = self.game._structure_rewards("action", main.Action.RECOGNITION)

        self.assertEqual(len(rewards), 1)

    def test_a_chisel_opens_a_fix_structure_and_is_used_up(self):
        chisel = self._tool(main.Tool.CHISEL)
        shrine = self._structure(main.Structure.SHRINE, self._free_cell())

        self._use(chisel, shrine, energy=1)

        self.assertEqual(self.game.energy, 0)
        self.assert_discarded(chisel)
        packs = self._rewards("pack")
        self.assertEqual(len(packs), 1)
        self.assertGreaterEqual(packs[0].size, main.Pack.BIG)

    # --- Gilding cloth ------------------------------------------------------

    def test_a_gilding_cloth_brings_the_reward_up_a_tier(self):
        cloth = self._tool(main.Tool.GILDING_CLOTH)
        mirror = self._structure(main.Structure.MIRROR, self._free_cell())

        self._use(cloth, mirror, energy=2)

        actions = [item for item in self.game.actions
                   if item.value == main.Action.RECOGNITION]
        self.assertEqual(len(actions), 1)
        self.assertEqual(main.Quality.of(actions[0]), main.Quality.GOLDEN)
        self.assert_discarded(cloth)

    def test_a_gilding_cloth_tiers_up_every_option_of_a_pack(self):
        cloth = self._tool(main.Tool.GILDING_CLOTH)
        shed = self._structure(main.Structure.SHED, self._free_cell())

        self._use(cloth, shed, energy=2)

        pack = self._rewards("pack")[0]
        self.assertTrue(pack.options)
        for option in pack.options:
            expected = (main.Quality.GOLDEN
                        if main.components.can_take_quality_or_curse(option)
                        else main.Quality.NORMAL)
            self.assertEqual(main.Quality.of(option), expected)

    # --- Wrecking bar -------------------------------------------------------

    def test_a_wrecking_bar_opens_the_neighbours_too(self):
        bar = self._tool(main.Tool.WRECKING_BAR)
        anchor, right, below, _further = self._free_cells(
            ((1, 0), (0, 1), (0, 2)))
        vault = self._structure(main.Structure.VAULT, anchor)
        rift = self._structure(main.Structure.RIFT, right)
        library = self._structure(main.Structure.LIBRARY, below)

        self._use(bar, vault, energy=1)

        self.assertNotIn(vault, self._structures())
        self.assertNotIn(rift, self._structures())       # opened with it
        self.assertIn(library, self._structures())       # a reveal-only door
        self.assertEqual(len(self._rewards("pack")), 2)
        self.assert_discarded(bar)

    def test_a_wrecking_bar_leaves_a_lone_structure_alone(self):
        bar = self._tool(main.Tool.WRECKING_BAR)
        vault_cell = self._free_cell()
        vault = self._structure(main.Structure.VAULT, vault_cell)
        far_cell = self._free_cell(away_from=(
            vault_cell, (vault_cell[0] + 1, vault_cell[1]),
            (vault_cell[0] - 1, vault_cell[1]),
            (vault_cell[0], vault_cell[1] + 1),
            (vault_cell[0], vault_cell[1] - 1)))
        far = self._structure(main.Structure.CHEST, far_cell)

        self._use(bar, vault, energy=1)

        self.assertIn(far, self._structures())
        self.assertEqual(len(self._rewards("pack")), 1)

    def test_a_swept_structure_is_spent_for_the_level_too(self):
        bar = self._tool(main.Tool.WRECKING_BAR)
        _anchor, right, below = self._free_cells(((1, 0), (0, 1)))
        vault = self._structure(main.Structure.VAULT, right)
        chest = self._structure(main.Structure.CHEST, below)

        self._use(bar, vault, energy=1)
        self.game.reset_run(False)

        self.assertNotIn(vault, self._structures())
        self.assertNotIn(chest, self._structures())

    # --- the collection, the icon and the save ------------------------------

    def test_every_new_tool_is_a_collection_entry_and_has_an_icon(self):
        self.game._unlock_entire_collection()
        names = {name for kind, value, name, desc, icon, seen
                 in self.game._collection_entries() if kind == "tool"}
        for value in (main.Tool.GLOWSTICK, main.Tool.PRY_BAR, main.Tool.CHISEL,
                      main.Tool.GILDING_CLOTH, main.Tool.WRECKING_BAR,
                      main.Tool.MULTI_TOOL):
            with self.subTest(tool=main.Tool.name(value)):
                self.assertIn(main.Tool.name(value), names)
                self.assertIsNotNone(main.ui._tool_art(value))

    def test_a_tool_s_amount_rides_through_a_save(self):
        chisel = self._tool(main.Tool.CHISEL)
        chisel.amount = 2
        fresh = main.Game()
        save_system._load_save_data(fresh, save_system._save_data(self.game), 1)
        kept = [item for item in fresh.hand_items()
                if getattr(item, "kind", None) == "tool"
                and item.value == main.Tool.CHISEL]
        self.assertEqual(len(kept), 1)
        self.assertEqual(kept[0].amount, 2)

    def test_the_sidebar_states_what_a_tools_amount_does(self):
        chisel = self._tool(main.Tool.CHISEL)
        rows = dict(self.game._describe_item(chisel))
        self.assertIn("Magnitude", rows)
        self.assertIn("pack size", rows["Magnitude"])

        bar = self._tool(main.Tool.WRECKING_BAR)
        rows = dict(self.game._describe_item(bar))
        self.assertIn("Sweep", rows)

    def test_the_golem_folds_two_chisels_and_not_two_glowsticks(self):
        # The map is keyed by the item's own magnitude slots (see
        # components.item_magnitude_slots): a chisel's amount is "amount", and a
        # tool that holds no number at all has nothing to fold.
        chisel = main.ToolItem(main.Tool.CHISEL)
        self.assertEqual(self.game._item_magnitudes(chisel), {"amount": 1})
        glowstick = main.ToolItem(main.Tool.GLOWSTICK)
        self.assertEqual(self.game._item_magnitudes(glowstick), {})


class SheerLuckTests(GameTestCase):
    """The Epic free tool that answers break and fix (user request: "add a tool,
    'sheer luck' (epic). break or fix for 0 energy")."""

    def test_the_catalogue_row(self):
        tool = main.Tool.SHEER_LUCK
        self.assertEqual(main.Tool.name(tool), "Sheer Luck")
        self.assertEqual(main.Tool.verbs(tool), (main.Verb.BREAK, main.Verb.FIX))
        self.assertEqual(main.Tool.energy(tool), 0)
        # EPIC is the price band ($45-$47), and the price is also what a Tool
        # Pack charges for it and what it sells for.
        self.assertIn(main.Tool.PRICES[tool], (45, 46, 47))
        self.assertEqual(main.Rarity.of_kind("tool", tool), main.Rarity.EPIC)
        self.assertEqual(main.Rarity.of(main.ToolItem(tool)), main.Rarity.EPIC)
        self.assertIn(tool, main.Tool.ORDER)
        self.assertIn(tool, main.Tool.PACK_ORDER)
        self.assertNotIn(tool, main.Tool.STARTERS)
        self.assertTrue(main.Tool.description(tool))
        self.assertTrue(main.Tool.comment(tool))
        self.assertIn(tool, main.Tool.COLORS)
        self.assertIn(tool, main.Tool.GLYPHS)
        # A free tool, but its tile says nothing about its fate: its own line
        # already says where a use leaves it, and a tool is only ever DISCARDED
        # (user request: "remove the 'consume' keyword from the sheer luck
        # card" — see Tool.QUIET_FATE).
        self.assertFalse(main.Tool.states_fate(tool))
        self.assertIn(tool, main.Tool.QUIET_FATE)
        self.assertEqual(main.Keyword.line(main.ToolItem(tool)),
                         "break, fix, unsized")
        self.assertIn("discarded back into the deck",
                      main.Tool.description(tool))
        # ...and being free, nothing can make it reusable either (user request:
        # "make all current items not able to make 0-energy items reusable").
        item = main.ToolItem(tool)
        main.Modifier.add(item, main.Modifier.REUSABLE, 1)
        self.assertFalse(main.Keyword.survives(item))
        self.assertNotIn(main.Keyword.REUSABLE, main.Keyword.of(item))

    def test_it_has_an_icon_of_its_own(self):
        art = main.ui._tool_art(main.Tool.SHEER_LUCK)
        self.assertIsNotNone(art)
        painted = {(x, y) for x in range(art.get_width())
                   for y in range(art.get_height())
                   if art.get_at((x, y))[3]}
        self.assertTrue(painted, "its icon is blank")
        for other in main.Tool.ORDER:
            if other == main.Tool.SHEER_LUCK:
                continue
            other_art = main.ui._tool_art(other)
            other_painted = {(x, y) for x in range(other_art.get_width())
                             for y in range(other_art.get_height())
                             if other_art.get_at((x, y))[3]}
            self.assertNotEqual(painted, other_painted,
                                f"its icon looks like {main.Tool.name(other)}'s")

    def _tool(self):
        tool = main.ToolItem(main.Tool.SHEER_LUCK, main.Tool.PRICES[main.Tool.SHEER_LUCK])
        self.game.toolbox.add(tool)
        self.game.ensure_board_cells()
        self.assertIsNotNone(self.game.item_cell(tool))
        return tool

    def _structure(self, value, cell):
        structure = main.StructureItem(value, main.Structure.PRICES[value])
        structure.is_level_structure = True
        self.game.toolbox.add(structure)
        self.game.set_item_cell(structure, cell)
        self.game.shop.items.append(structure)
        return structure

    def _free_cell(self):
        for cell in sorted(self.game.unlocked_cells):
            if (cell not in self.game.grid
                    and self.game.item_at_cell(cell) is None
                    and self.game.hud_panel_at(
                        self.game._board_item_rect(*cell).center) is None):
                return cell
        self.fail("the board has no free square")

    def _use(self, tool, structure):
        self.game._clear_toolbox_selection()
        self._click(self._item_pos(tool))
        self._click(self._item_pos(structure))
        self._press(main.pygame.K_s)

    def test_it_opens_a_break_door_for_free(self):
        tool = self._tool()
        mirror = self._structure(main.Structure.MIRROR, self._free_cell())
        energy = self.game.energy

        self._use(tool, mirror)

        self.assertEqual(self.game.energy, energy)         # 0 energy
        self.assertEqual([action.value for action in self.game.actions],
                         [main.Action.STRENGTH])           # break -> Strength
        self.assert_discarded(tool)

    def test_it_opens_a_fix_door_for_free(self):
        tool = self._tool()
        shrine = self._structure(main.Structure.SHRINE, self._free_cell())
        energy = self.game.energy

        self._use(tool, shrine)

        self.assertEqual(self.game.energy, energy)         # 0 energy
        packs = [item for item in self.game.toolbox.items
                 if getattr(item, "kind", None) == "pack"]
        self.assertEqual([pack.pack_type for pack in packs],
                         [main.Pack.EFFECT])               # fix -> Effect Pack
        self.assert_discarded(tool)

    def test_it_cannot_open_a_dig_or_reveal_door(self):
        tool = self._tool()
        pit = self._structure(main.Structure.PIT, self._free_cell())

        self._use(tool, pit)

        self.assertIn("cannot be", self.game.shop_message)
        self.assertIn(pit, [item for item in self.game.shop.items
                            if getattr(item, "is_level_structure", False)])
        self.assertTrue(self.game.owns_item(tool))
        self.assertIsNotNone(self.game.item_cell(tool), "a refusal spent it")

    def test_a_tool_pack_can_deal_it(self):
        options = main.tool_pack_options()
        self.assertIn(("tool", main.Tool.SHEER_LUCK), options)
