"""The collection, and the icons every item wears.

User request: "make sure all items are in the collection, if they aren't
already. give all items an icon if they don't already have one."

A codex entry is one SECTION per kind of item (see collection._empty): the
components a block is made of, whole cards, match groups, actions, packs,
trials, and the three kinds that are items in their own right -- TOOLS, the
unplayable PASSIVES, and the STRUCTURES a level stands on the board. These
tests pin down that nothing is missing from that list, that every kind is
revealed by doing the thing that hands it over, and that every value in every
table draws a picture of its own rather than a letter standing in for one.
"""

import pygame

from tests.game_test_case import *


class CollectionCoverageTests(GameTestCase):
    """Every item is in the collection, and each is revealed by obtaining one."""

    # --- helpers ------------------------------------------------------------

    def _entries(self):
        return self.game._collection_entries()

    def _values_by_kind(self):
        found = {}
        for kind, value, name, desc, has_icon, discovered in self._entries():
            found.setdefault(kind, []).append(value)
        return found

    def _free_cell(self):
        game = self.game
        return next(c for c in sorted(game.unlocked_cells)
                    if game.item_at_cell(c) is None and c not in game.grid)

    def _tool(self, verb):
        return next(item for item in self.game.toolbox.items
                    if getattr(item, "kind", None) == "tool" and item.verb == verb)

    def _open_structure(self, value):
        """Stand a structure on the board and open it with the player's clicks."""
        game = self.game
        structure = main.StructureItem(value, main.Structure.PRICES[value])
        game.toolbox.add(structure)
        game.ensure_board_cells()
        verb = main.Structure.verbs(value)[0]
        # A tool is used up by its opening, so each call brings its own.
        tool = main.ToolItem(main.Tool.for_verb(verb),
                             main.Tool.PRICES[main.Tool.for_verb(verb)])
        game.toolbox.add(tool)
        game.ensure_board_cells()
        game._clear_toolbox_selection()
        game.energy = 99
        self._click(self._item_pos(tool))
        self._click(self._item_pos(structure))
        self._press(main.pygame.K_s)
        return structure

    # --- every kind of item is a section ------------------------------------

    def test_every_kind_of_item_has_a_section_of_its_own(self):
        kinds = self._values_by_kind()
        for kind in ("card", "match_group", "action", "shape", "effect",
                     "scorer", "tool", "passive", "structure", "pack", "marble",
                     "trial"):
            with self.subTest(kind=kind):
                self.assertIn(kind, kinds, "this kind can never be seen")
        self.assertNotIn("modifier", kinds)

    def test_every_tool_is_listed_once(self):
        listed = self._values_by_kind()["tool"]
        self.assertEqual(sorted(listed), sorted(main.Tool.ORDER))

    def test_every_passive_is_listed_once(self):
        listed = self._values_by_kind()["passive"]
        self.assertEqual(sorted(listed), sorted(main.Passive.ORDER))

    def test_every_structure_is_listed_once(self):
        listed = self._values_by_kind()["structure"]
        self.assertEqual(sorted(listed), sorted(main.Structure.ORDER))

    def test_every_listed_entry_names_and_describes_its_item(self):
        self.game._unlock_entire_collection()
        for kind, value, name, desc, has_icon, discovered in self._entries():
            with self.subTest(entry=f"{kind}:{value}"):
                self.assertTrue(discovered)
                self.assertNotEqual(name, "???")
                self.assertNotEqual(desc, "???")
                self.assertTrue(has_icon)

    def test_every_card_and_action_is_listed_once_under_its_own_name(self):
        # Tools, passives and structures have a "listed once" test each; cards
        # and actions used to be checked one item at a time, in the file of the
        # item (a "the codex lists it" test per card or action: a value missing
        # from the codex, listed twice, or wearing another item's name). One pass
        # over both kinds says the same thing for every one of them.
        self.game._unlock_entire_collection()
        by_kind = {}
        for kind, value, name, desc, has_icon, discovered in self._entries():
            by_kind.setdefault(kind, []).append((value, name))
        for kind, order, namer in (("card", main.Card.ORDER, main.Card.name),
                                   ("action", main.Action.ORDER,
                                    main.Action.name)):
            listed = by_kind.get(kind, [])
            self.assertEqual(sorted(value for value, _ in listed), sorted(order),
                             f"{kind}s are not listed exactly once")
            for value, name in listed:
                with self.subTest(kind=kind, item=name):
                    self.assertEqual(name, namer(value))

    def test_an_unseen_entry_says_question_marks(self):
        self.assertFalse(collection.is_structure_discovered(main.Structure.RIFT))
        for kind, value, name, desc, has_icon, discovered in self._entries():
            if kind == "structure" and value == main.Structure.RIFT:
                self.assertEqual(name, "???")
                self.assertEqual(desc, "???")
                self.assertFalse(discovered)

    # --- what reveals what ---------------------------------------------------

    def test_the_starter_tools_are_known_from_the_first_game(self):
        # Every game deals all four starters into the first hand, so the player
        # has seen them before the codex is ever opened.
        for value in main.Tool.STARTERS:
            with self.subTest(tool=main.Tool.name(value)):
                self.assertTrue(collection.is_tool_discovered(value))
        self.assertFalse(collection.is_tool_discovered(main.Tool.BRICK))

    def test_keeping_a_tool_from_a_pack_reveals_it(self):
        option = main.ToolItem(main.Tool.BRICK)
        self.assertFalse(collection.is_tool_discovered(main.Tool.BRICK))

        self.game._receive_pack_item(option)

        self.assertTrue(collection.is_tool_discovered(main.Tool.BRICK))
        self.assertTrue(any(popup.title == "New tool"
                            and popup.description == "Brick"
                            for popup in self.game.popups))

    def test_keeping_a_passive_from_a_pack_reveals_it(self):
        option = main.PassiveItem(main.Passive.CONCRETE,
                                  main.Passive.PRICES[main.Passive.CONCRETE])
        self.assertFalse(collection.is_passive_discovered(main.Passive.CONCRETE))

        self.game._receive_pack_item(option)

        self.assertTrue(collection.is_passive_discovered(main.Passive.CONCRETE))
        self.assertTrue(any(popup.title == "New item"
                            and popup.description == "Concrete"
                            for popup in self.game.popups))

    def test_opening_a_structure_reveals_it(self):
        value = main.Structure.LIBRARY
        self.assertFalse(collection.is_structure_discovered(value))

        self._open_structure(value)

        self.assertTrue(collection.is_structure_discovered(value))
        self.assertTrue(any(popup.title == "New structure"
                            and popup.description == main.Structure.name(value)
                            for popup in self.game.popups))

    def test_opening_the_same_structure_twice_only_pops_once(self):
        value = main.Structure.QUARRY
        self._open_structure(value)
        self.game.popups = []

        self._open_structure(value)

        self.assertFalse(any(popup.title == "New structure"
                             for popup in self.game.popups))

    def test_a_discovery_survives_a_reload(self):
        self.game._receive_pack_item(main.ToolItem(main.Tool.MATCH))
        self.game._receive_pack_item(main.PassiveItem(
            main.Passive.CONCRETE, main.Passive.PRICES[main.Passive.CONCRETE]))
        self._open_structure(main.Structure.MINT)

        collection.reset()          # the next game reads the file again

        self.assertTrue(collection.is_tool_discovered(main.Tool.MATCH))
        self.assertTrue(collection.is_passive_discovered(main.Passive.CONCRETE))
        self.assertTrue(collection.is_structure_discovered(main.Structure.MINT))

    # --- every door that hands an item over reveals it ----------------------
    #
    # A discovery that never happened is indistinguishable from one that did not
    # save: the entry stays "???" for good. The shop's own doors (buying an
    # offer, keeping a pack option) revealed their goods; these tests cover the
    # doors that did NOT, which is what "the unlocking of some items in the
    # collection don't save" was.

    def test_a_converted_component_reveals_itself(self):
        # Shreds/Rubble/Ideas convert a point into a part outside any pack.
        self.game._grant_random_component()

        granted = self.game.toolbox.items[-1]
        self.assertTrue(
            collection.is_component_discovered(granted.kind, granted.value),
            "the converted part was never revealed")

    def test_an_action_kept_from_an_action_pack_reveals_itself(self):
        # An Action Pack is where most actions come from, so keeping one has to
        # reveal it in the codex (see Game._receive_pack_item, which adopts the
        # action like any other and so runs _adopt_action's reveal).
        value = main.Action.STRENGTH
        option = main.ActionItem(value, main.Action.PRICES[value])
        self.game.open_pack = main.ItemPack(
            main.Pack.RANDOM, main.Pack.SIZE_ORDER[0], [option], 10)
        self.assertFalse(collection.is_action_discovered(value))

        taken, _message = self.game._receive_pack_item(option)

        self.assertTrue(taken)
        self.assertTrue(collection.is_action_discovered(value))

    def test_a_pack_pulled_out_of_a_structure_reveals_its_type(self):        # Opening a Pit hands over a Part Pack; the shelf sells nothing, so this
        # is the ONLY way the packs section can be filled in play.
        self.assertFalse(collection.is_pack_discovered(main.Pack.PART))

        self.game._adopt_rewards(
            self.game._structure_rewards("pack", main.Pack.PART))

        self.assertTrue(collection.is_pack_discovered(main.Pack.PART))

    def test_a_pack_from_deep_pockets_reveals_its_type(self):
        action = main.ActionItem(main.Action.DEEP_POCKETS, 30)
        self.game._adopt_action(action)
        self.game.energy = self.game.max_energy
        self.game.selection = [action]
        self.game._refresh_actor()

        self.assertTrue(self.game._apply_action())

        self.assertTrue(any(collection.is_pack_discovered(value)
                            for value in main.Pack.ORDER),
                        "the pack Deep Pockets made was never revealed")

    def test_an_action_pulled_out_of_a_structure_reveals_itself(self):
        # A Crystal Pool or a Mirror hands over an action nobody bought.
        value = main.Action.EXPANSION
        self.assertFalse(collection.is_action_discovered(value))

        self.game._adopt_rewards(
            self.game._structure_rewards("action", value))

        self.assertTrue(collection.is_action_discovered(value))

    def _assemble_and_capture(self):
        """Assemble a block and return the item, wherever it ended up.

        ``_finish_assembly`` reveals the block's parts and then PLACES it on the
        board, so the item is not in the toolbox afterwards: it is captured at
        the one door the reveal goes through (see Game._discover_block).
        """
        built = []
        discover = self.game._discover_block

        def spy(item):
            built.append(item)
            return discover(item)

        with mock.patch.object(self.game, "_discover_block", side_effect=spy):
            self.game._clear_toolbox_selection()
            self.game.selection = []
            self.game._assemble_block()
        self.assertEqual(len(built), 1)
        return built[0]

    def test_assembling_a_block_reveals_the_parts_it_is_made_of(self):
        # A wall built with nothing assigned is the default block — an
        # effect-less, scorer-less one whose SHAPE is rolled — and the player
        # owns it, so the shape it rolled and its (None) scorer are known.
        self.assertFalse(collection.is_component_discovered(
            main.Component.SHAPE, main.Shape.RECT))

        block = self._assemble_and_capture()

        self.assertIn(block.shape, main.Shape.ORDER)
        self.assertTrue(collection.is_component_discovered(
            main.Component.SHAPE, block.shape))
        self.assertTrue(collection.is_component_discovered(
            main.Component.SCORER, main.Scorer.NONE))

    def test_a_kept_key_lock_pair_reveals_both_shapes(self):
        value = main.Shape.KEY
        other = main.paired_shape(value)
        option = main.BlockItem(0, 0, value, main.Effect.NONE,
                                main.Scorer.CHIPS_ADD, 1, 10, "Key Chips")

        self.game._receive_pack_item(option)

        self.assertTrue(collection.is_component_discovered(
            main.Component.SHAPE, value))
        self.assertTrue(collection.is_component_discovered(
            main.Component.SHAPE, other))

    def test_every_revealing_door_survives_a_reload(self):
        self.game._grant_random_component()
        granted = self.game.toolbox.items[-1]
        part = (granted.kind, granted.value)
        self.game._adopt_rewards(
            self.game._structure_rewards("pack", main.Pack.PART))
        self.game._adopt_rewards(
            self.game._structure_rewards("action", main.Action.EXPANSION))
        block = self._assemble_and_capture()

        collection.reset()          # the next game reads the file again

        self.assertTrue(collection.is_component_discovered(*part))
        self.assertTrue(collection.is_pack_discovered(main.Pack.PART))
        self.assertTrue(collection.is_action_discovered(main.Action.EXPANSION))
        self.assertTrue(collection.is_component_discovered(
            main.Component.SHAPE, block.shape))

    def test_the_unlock_button_reveals_every_item_kind(self):
        self.game._unlock_entire_collection()
        for value in main.Tool.ORDER:
            self.assertTrue(collection.is_tool_discovered(value))
        for value in main.Passive.ORDER:
            self.assertTrue(collection.is_passive_discovered(value))
        for value in main.Structure.ORDER:
            self.assertTrue(collection.is_structure_discovered(value))
        for value in main.MarbleType.ORDER:
            self.assertTrue(collection.is_marble_discovered(value))

    # --- the screen ----------------------------------------------------------

    def test_the_codex_draws_every_entry_revealed(self):
        self.game._unlock_entire_collection()
        self.game.collection_scroll = 0
        main.ui.draw_collection(self.game)
        self.assertGreater(len(self._entries()), 200)


class CollectionPopupTests(GameTestCase):
    """Clicking a codex entry opens a pack-style info pop-up."""

    def setUp(self):
        super().setUp()
        self.game._unlock_entire_collection()
        self.game.collection_open = True
        self.game.collection_scroll = 0

    def _entries(self):
        return self.game._collection_entries()

    def _index_of(self, kind, value):
        return next(index for index, entry in enumerate(self._entries())
                    if entry[0] == kind and entry[1] == value)

    def _cell(self, index):
        cell = main.ui.collection_entry_rect(index)
        cell.y -= self.game.collection_scroll
        return cell

    def test_clicking_an_entry_opens_the_pack_style_popup(self):
        index = self._index_of("card", main.Card.JOKER)
        cell = self._cell(index)

        self._click(cell.center)

        self.assertIsNotNone(self.game.collection_popup_entry)
        self.assertEqual(self.game.collection_popup_entry[:2],
                         ("card", main.Card.JOKER))
        item = self.game._collection_entry_item(self.game.collection_popup_entry)
        panel = main.ui.collection_popup_panel_rect(self.game, item)
        self.assertTrue(self.game.screen.get_rect().contains(panel))
        with mock.patch.object(main.ui, "draw_item_info") as draw:
            main.ui.draw_collection(self.game)
        self.assertEqual(draw.call_count, 1)
        _game, drawn_item, source = draw.call_args[0][:3]
        self.assertEqual(source, "collection")
        self.assertEqual(drawn_item.value, main.Card.JOKER)

    def test_the_popup_closes_from_its_button_or_outside_click(self):
        index = self._index_of("card", main.Card.JOKER)
        cell = self._cell(index)
        self._click(cell.center)
        entry = self.game.collection_popup_entry
        item = self.game._collection_entry_item(entry)

        self._click(main.ui.collection_popup_close_rect(self.game, item).center)
        self.assertIsNone(self.game.collection_popup_entry)

        self._click(cell.center)
        panel = main.ui.collection_popup_panel_rect(self.game,
                                                    self.game._collection_entry_item(
                                                        self.game.collection_popup_entry))
        self._click((panel.left - 4, panel.centery))
        self.assertIsNone(self.game.collection_popup_entry)

    def test_escape_closes_the_popup(self):
        index = self._index_of("card", main.Card.JOKER)
        self._click(self._cell(index).center)
        self._press(main.pygame.K_ESCAPE)
        self.assertIsNone(self.game.collection_popup_entry)

    def test_a_locked_entry_opens_no_popup(self):
        entry = self._entries()[self._index_of("card", main.Card.JOKER)]
        locked = [tuple(entry[:5]) + (False,)]
        with mock.patch.object(self.game, "_collection_entries",
                               return_value=locked):
            self._click(main.ui.collection_entry_rect(0).center)
        self.assertIsNone(self.game.collection_popup_entry)

    def test_the_cells_do_not_draw_description_text(self):
        with (mock.patch.object(main.ui, "_draw_description_line") as draw,
              mock.patch("main.pygame.mouse.get_pos", return_value=(0, 0))):
            main.ui.draw_collection(self.game)
        self.assertEqual(draw.call_count, 0)


class MarbleCodexTests(GameTestCase):
    """The marbles a run is rolled with, one codex entry per TYPE.

    User request: "add marbles to the collection." A marble is a pack's
    contents rather than a thing the shelf sells, so it is revealed by HOLDING
    one: every door a marble arrives through (a marble pack, the Marble Bag, a
    loaded save) ends in Game.sync_marble_column, which is the tray's one writer
    (see Game._discover_tray_marbles). The three plain Vanillas every save is
    dealt are known from the first game, like a starter tool.
    """

    def _marbles(self):
        return [entry for entry in self.game._collection_entries()
                if entry[0] == "marble"]

    def _marble(self, value):
        return next(entry for entry in self._marbles() if entry[1] == value)

    def test_every_marble_is_listed_once(self):
        listed = [entry[1] for entry in self._marbles()]
        self.assertEqual(listed, list(main.MarbleType.ORDER))

    def test_an_unseen_marble_says_question_marks(self):
        entry = self._marble(main.MarbleType.BOULDER)
        self.assertEqual(entry[2], "???")
        self.assertEqual(entry[3], "???")
        self.assertFalse(entry[5])

    def test_the_plain_marble_is_known_from_the_first_game(self):
        # Every save is dealt MARBLE_START_COUNT plain Vanillas, so the codex
        # can never hold that one back as a discovery.
        self.assertIn(main.MarbleType.VANILLA,
                      collection.ALWAYS_DISCOVERED_MARBLES)
        self.assertTrue(collection.is_marble_discovered(main.MarbleType.VANILLA))
        self.assertFalse(collection.is_marble_discovered(main.MarbleType.BOULDER))

    def test_keeping_a_marble_from_a_pack_reveals_it(self):
        value = main.MarbleType.PING_PONG
        option = main.MarbleItem(value, 2)
        self.assertFalse(collection.is_marble_discovered(value))

        kept, _message = self.game._receive_pack_item(option)

        self.assertTrue(kept)
        self.assertIn(value, self.game.marbles_owned)
        self.assertTrue(collection.is_marble_discovered(value))
        self.assertTrue(any(popup.title == "New marble"
                            and popup.description == main.MarbleType.name(value)
                            for popup in self.game.popups))

    def test_a_marble_kept_twice_only_pops_once(self):
        option = main.MarbleItem(main.MarbleType.GUM_BALL, 1)
        self.game._receive_pack_item(option)
        self.game.popups = []

        self.game._receive_pack_item(main.MarbleItem(main.MarbleType.GUM_BALL, 1))

        self.assertFalse(any(popup.title == "New marble"
                             for popup in self.game.popups))

    def test_a_tray_that_was_loaded_reveals_what_it_holds(self):
        # A save made before marbles were in the codex still reveals them: a
        # load ends in sync_marble_column (see save_system), the tray's one door.
        self.game.marbles_owned = [main.MarbleType.GLASS_BALL]

        self.game.sync_marble_column()

        self.assertTrue(collection.is_marble_discovered(
            main.MarbleType.GLASS_BALL))

    def test_the_marble_in_the_hole_is_a_marble_that_is_held(self):
        # A rolled marble has left the tray for the hole, but the player still
        # owns it (see the tray + hole + spent invariant), so it is revealed.
        self.game.marbles_owned = []
        self.game.hole_marble = main.MarbleType.GHOST_BALL

        self.game.sync_marble_column()

        self.assertTrue(collection.is_marble_discovered(
            main.MarbleType.GHOST_BALL))

    def test_a_marble_discovery_survives_a_reload(self):
        self.game._receive_pack_item(main.MarbleItem(main.MarbleType.SUPER_BALL, 1))

        collection.reset()          # the next game reads the file again

        self.assertTrue(collection.is_marble_discovered(main.MarbleType.SUPER_BALL))

    def test_a_marble_entry_wears_its_tier_and_says_where_it_comes_from(self):
        value = main.MarbleType.RUBBER_BALL
        collection.discover_marble(value)
        entry = self._marble(value)
        _kind, _value, name, desc, has_icon, discovered = entry
        self.assertTrue(discovered)
        self.assertTrue(has_icon)
        self.assertEqual(name, main.MarbleType.name(value))
        self.assertEqual(desc, main.MarbleType.description(value))
        # Its family is its own — a marble is not a pack (user request: "In the
        # collection, marbles are labelled as packs, so fix this") — and its
        # tier is the ladder's.
        self.assertEqual(main.ui.collection_entry_group("marble"),
                         main.Group.MARBLE)
        self.assertEqual(main.Group.name(main.Group.MARBLE), "Marble")
        rarity = main.marble_rarity(value)
        self.assertEqual(main.Rarity.of_kind("marble", value), rarity)
        # ...and its info box is the marble's own: what it rolls like, the tier
        # whose pack deals it, and how many copies that pack hands over.
        item = self.game._collection_entry_item(entry)
        self.assertEqual(getattr(item, "kind", None), "marble")
        rows = dict(self.game._describe_item(item))
        self.assertEqual(rows[f"Marble - {name}"],
                         main.MarbleType.description(value))
        self.assertIn(main.Rarity.name(rarity), rows["Tier"])
        self.assertIn(f"{main.marble_pack_copies(rarity)} per pick", rows["Copies"])

    def test_a_marble_cell_is_a_hover_target(self):
        # Hovering the cell shows the marble's own info box: the hit test finds
        # the entry and the entry builds the item (see ui.draw_collection).
        entries = self.game._collection_entries()
        index = next(i for i, entry in enumerate(entries) if entry[0] == "marble")
        rect = main.ui.collection_entry_rect(index)
        self.game.collection_scroll = max(0, rect.top - 300)
        rect.y -= self.game.collection_scroll

        entry = self.game.collection_entry_at(rect.center)

        self.assertIsNotNone(entry)
        self.assertEqual((entry[0], entry[1]), ("marble", entries[index][1]))
        self.assertEqual(getattr(self.game._collection_entry_item(entry), "kind", None),
                         "marble")

    def test_a_marble_cell_draws_its_own_sphere(self):
        # Every marble's cell is a sphere of its own (its type's art) on its
        # tier's colour (see ui.draw_collection_icon), so no two read alike.
        rect = pygame.Rect(10, 10, main.GRID_SIZE, main.GRID_SIZE)
        pictures = {}
        for value in main.MarbleType.ORDER:
            with self.subTest(marble=main.MarbleType.name(value)):
                self.game.screen.fill((0, 0, 0))
                main.ui.draw_collection_icon(self.game, "marble", value, rect)
                picture = pygame.image.tostring(
                    self.game.screen.subsurface(rect).copy(), "RGBA")
                pictures.setdefault(picture, []).append(value)
        duplicates = [values for values in pictures.values() if len(values) > 1]
        self.assertEqual(duplicates, [], "two marbles share one picture")


class CollectionGroupBoxTests(GameTestCase):
    """Every codex cell says which GROUP its entry is in, and says it short.

    User request: "add a box in each entry of the collection that shows which
    group that item is in (without the group's description)." The box lives in
    the cell's bottom corner and carries the family's name ALONE
    (ui.draw_collection_group) — the info box's badge names the family and hands
    out what it is for on hover (ui._draw_group_badge), and a cell is no hover
    target.
    """

    def _index_of(self, kind, value):
        for index, entry in enumerate(self.game._collection_entries()):
            if entry[0] == kind and entry[1] == value:
                return index
        self.fail(f"no {kind} entry for {value}")

    def _drawn_box(self, cell, group, discovered=True):
        """Draw one box on a blank screen and return (its rect, the surface)."""
        self.game.screen.fill((0, 0, 0))
        main.ui.draw_collection_group(self.game, cell, group, discovered)
        return main.ui.collection_group_rect(self.game, cell, group)

    def test_every_entry_shows_a_box(self):
        kinds = {entry[0] for entry in self.game._collection_entries()}
        for kind in kinds:
            with self.subTest(kind=kind):
                self.assertIn(main.ui.collection_entry_group(kind),
                              main.Group.ORDER)
        # A trial is a way to play a run, not an item: its box says so...
        self.assertEqual(main.ui.collection_entry_group("trial"),
                         main.Group.TRIAL)
        # ...and something that is neither has no box at all.
        self.assertIsNone(main.ui.collection_entry_group("nonsense"))

    def test_the_cards_and_the_tools_wear_a_box_each(self):
        # User request: "merge actions and tools into one group, called
        # tools": a card (and a match-group entry, the cards built on that
        # group) names the CARDS family, and an action and a tool name the one
        # TOOLS family.
        groups = {kind: main.ui.collection_entry_group(kind)
                  for kind in ("card", "match_group", "action", "tool")}

        self.assertEqual(groups["card"], main.Group.CARDS)
        self.assertEqual(groups["match_group"], main.Group.CARDS)
        self.assertEqual(groups["action"], main.Group.TOOLS)
        self.assertEqual(groups["tool"], main.Group.TOOLS)
        self.assertEqual(main.Group.name(main.Group.CARDS), "Cards")
        self.assertEqual(main.Group.name(main.Group.TOOLS), "Tools")

    def test_the_box_carries_the_name_and_not_the_family_line(self):
        cell = main.ui.collection_entry_rect(0)
        group = main.Group.CARDS

        box = self._drawn_box(cell, group)

        # Only the name fits: the cell's box is no taller than the info box's
        # badge needs just to write the name.
        self.assertEqual(box.height, main.ui.COLLECTION_GROUP_H)
        self.assertLessEqual(box.height,
                             main.ui.group_badge_height("CARDS"))
        # ...and what it drew is the name in the family's colour, with none of
        # the grey a description would have been drawn in.
        colour = main.Group.color(group)
        inside = [(x, y) for x in range(box.left + 2, box.right - 2)
                  for y in range(box.top + 2, box.bottom - 2)]
        name_pixels = [pos for pos in inside
                       if tuple(self.game.screen.get_at(pos))[:3] == colour]
        self.assertGreater(len(name_pixels), 10, "the group's name was not drawn")
        grey = (214, 214, 214)      # the badge's description ink
        self.assertEqual(
            [pos for pos in inside
             if tuple(self.game.screen.get_at(pos))[:3] == grey], [],
            "the box printed the group's description")

    def test_the_box_sits_in_the_cells_corner_in_the_groups_colour(self):
        value = main.Tool.BRICK
        collection.discover_tool(value)        # so the cell is not dimmed
        index = self._index_of("tool", value)
        cell = main.ui.collection_entry_rect(index)
        # The tool entries sit far down the list, so scroll them into view (the
        # codex skips a cell that is off-screen entirely).
        self.game.collection_scroll = max(0, cell.top - 200)
        main.ui.draw_collection(self.game)
        cell = cell.move(0, -self.game.collection_scroll)
        group = main.Group.TOOLS
        colour = main.Group.color(group)
        box = main.ui.collection_group_rect(self.game, cell, group)

        # The border wears the family's colour, on a dark tint of it...
        self.assertEqual(
            tuple(self.game.screen.get_at((box.centerx, box.top)))[:3], colour)
        # ...(sampled inside the border, clear of the centred name)...
        self.assertEqual(
            tuple(self.game.screen.get_at((box.left + 2, box.centery)))[:3],
            components.shade(colour, -0.72))
        # ...and it is wholly inside the cell, below the icon/name/rarity row
        # and clear of the tier tag the cards print beside it.
        self.assertGreaterEqual(box.left, cell.left)
        self.assertLessEqual(box.right, cell.right)
        self.assertLessEqual(box.bottom, cell.bottom)
        self.assertGreaterEqual(box.top, cell.top + 44)

    def test_an_unseen_entry_wears_a_dimmed_box(self):
        box = self._drawn_box(main.ui.collection_entry_rect(0),
                              main.Group.STRUCTURE, discovered=False)

        border = tuple(self.game.screen.get_at((box.centerx, box.top)))[:3]

        self.assertEqual(border, (110, 110, 120))
        self.assertNotEqual(border, main.Group.color(main.Group.STRUCTURE))


class CardsAreaTests(GameTestCase):
    """The codex reads one CARDS area, drawn in one style.

    User request: "move the combined group into the same area of the collection,
    and give them all the same ui style" — the cards, the actions and the tools
    are drawn alike (a card face, see ui._draw_card_frame) and the codex lists
    them one after another; an action and a tool read as the TOOLS family now
    (user request: "merge actions and tools into one group, called tools").
    """

    def _entries(self):
        return self.game._collection_entries()

    def test_cards_actions_and_tools_are_one_contiguous_area(self):
        kinds = [entry[0] for entry in self._entries()]
        family = [index for index, kind in enumerate(kinds)
                  if kind in ("card", "match_group", "action", "tool")]
        self.assertTrue(family, "the cards area is empty")
        # Nothing else stands between them: the area runs from the first to the
        # last family entry with no part or item in it.
        blocked = [kinds[index] for index in range(family[0], family[-1] + 1)
                   if index not in family]
        self.assertEqual(blocked, [])
        # ...and every one of the three kinds is in it.
        self.assertEqual({kinds[index] for index in family},
                         {"card", "match_group", "action", "tool"})

    def test_the_cards_area_comes_first(self):
        # The parts a block is built from follow the family, as they always
        # have: the codex opens with the cards.
        kinds = [entry[0] for entry in self._entries()]
        self.assertIn(kinds[0], ("card", "match_group"))

    def _first_in_tier(self, kind, tier=main.Rarity.UNUSUAL):
        """The first item of KIND in ``tier``, as (kind, item).

        The TIER is named rather than "the first one that is not Common": the
        three kinds have to be compared in the SAME tier for their frames to be
        comparable, and the first non-Common card is a Legendary one now (Joker)
        while the first non-Common action and tool are Unusual.
        """
        prices = {"card": main.Card.PRICES, "action": main.Action.PRICES,
                  "tool": main.Tool.PRICES}
        order = {"card": main.Card.ORDER, "action": main.Action.ORDER,
                 "tool": main.Tool.ORDER}[kind]
        factory = {"card": main.CardItem, "action": main.ActionItem,
                   "tool": main.ToolItem}[kind]
        for value in order:
            if main.Rarity.of_kind(kind, value) == tier:
                return kind, factory(value, prices[kind].get(value, 0))
        return None

    def _common_sample(self, kind):
        prices = {"card": main.Card.PRICES, "action": main.Action.PRICES,
                  "tool": main.Tool.PRICES}
        order = {"card": main.Card.ORDER, "action": main.Action.ORDER,
                 "tool": main.Tool.ORDER}[kind]
        factory = {"card": main.CardItem, "action": main.ActionItem,
                   "tool": main.ToolItem}[kind]
        for value in order:
            if main.Rarity.of_kind(kind, value) == main.Rarity.COMMON:
                return kind, factory(value, prices[kind].get(value, 0))
        return None

    def test_a_cell_of_each_kind_wears_the_family_frame(self):
        # A whole card, an action and a tool are drawn with the same rounded
        # face and the same RARITY frame (see ui._draw_card_frame): the pixel on
        # the frame's left edge is the item's tier colour for all three, and the
        # corner is cut round like a card's.
        rect = pygame.Rect(0, 0, main.GRID_SIZE, main.GRID_SIZE)

        def drawn(kind, item):
            surface = pygame.Surface(rect.size, pygame.SRCALPHA)
            main.ui.draw_shop_item(surface, item, surface.get_rect())
            return (tuple(surface.get_at((rect.left, rect.centery)))[:3],
                    tuple(surface.get_at((0, 0)))[:3])

        for kind in ("card", "action", "tool"):
            for sample in (self._common_sample(kind), self._first_in_tier(kind)):
                if sample is None:
                    continue
                with self.subTest(kind=kind, item=sample[1].value):
                    frame, corner = drawn(*sample)
                    self.assertEqual(frame, main.Rarity.color(
                        main.Rarity.of_kind(kind, sample[1].value)))
                    self.assertEqual(corner, (0, 0, 0))     # a rounded corner
        # The three kinds read apart by their TIER, not by their kind: the same
        # tier looks the same on a card, an action and a tool...
        common = [drawn(*self._common_sample(kind))[0]
                  for kind in ("card", "action", "tool")]
        self.assertEqual(len({tuple(colour) for colour in common}), 1)
        # ...and a rarer one wears its own colour.
        rare = [drawn(*self._first_in_tier(kind))[0]
                for kind in ("card", "action", "tool")]
        self.assertEqual(len({tuple(colour) for colour in rare}), 1)
        self.assertNotEqual(common[0], rare[0])


class ItemIconTests(GameTestCase):
    """Every item wears an icon of its own: nothing is a bare letter."""

    def _fingerprint(self, art):
        rect = art.get_bounding_rect()
        return (rect.width, rect.height,
                pygame.image.tostring(art, "RGBA"))

    def _assert_own_icons(self, arts, label):
        seen = {}
        for value, art in arts:
            with self.subTest(item=f"{label}:{value}"):
                self.assertIsNotNone(art, "no icon art")
                width, height, _ = self._fingerprint(art)
                self.assertGreater(width, 0)
                self.assertGreater(height, 0)
            seen.setdefault(self._fingerprint(art)[2], []).append(value)
        duplicates = [values for values in seen.values() if len(values) > 1]
        self.assertEqual(duplicates, [], f"two {label}s share one picture")

    def test_every_tool_has_its_own_icon(self):
        self._assert_own_icons(
            [(value, main.ui._tool_art(value)) for value in main.Tool.ORDER],
            "tool")

    def test_every_passive_has_its_own_icon(self):
        self._assert_own_icons(
            [(value, main.ui._passive_art(value))
             for value in main.Passive.ORDER], "passive")

    def test_every_pack_has_its_own_icon(self):
        self._assert_own_icons(
            [(value, main.ui._pack_art(value)) for value in main.Pack.ORDER],
            "pack")

    def test_every_scorer_has_its_own_icon(self):
        # The three run roles have faces of their own (a marble, a checkerboard,
        # a plain tile), so they are the only values with no art.
        roles = {main.Scorer.NONE, main.Scorer.START, main.Scorer.FINISH}
        arts = [(value, main.ui._scorer_art(value)) for value in main.Scorer.ORDER
                if value not in roles]
        self._assert_own_icons(arts, "scorer")
        for value in roles:
            self.assertIsNone(main.ui._scorer_art(value))

    def test_every_structure_still_has_its_own_icon(self):
        surface = pygame.Surface((main.GRID_SIZE, main.GRID_SIZE))
        for value in main.Structure.ORDER:
            with self.subTest(structure=main.Structure.name(value)):
                self.assertTrue(main.ui._draw_structure_icon(
                    surface, value,
                    pygame.Rect(0, 0, main.GRID_SIZE, main.GRID_SIZE)))

    def test_an_unknown_value_falls_back_to_its_letter(self):
        self.assertIsNone(main.ui._tool_art(99))
        self.assertIsNone(main.ui._passive_art(99))
        self.assertIsNone(main.ui._pack_art(99))
        self.assertIsNone(main.ui._scorer_art(99))
        # ...and drawing one is still a tile, not a crash.
        surface = pygame.Surface((main.GRID_SIZE, main.GRID_SIZE))
        main.ui.draw_tool(surface, main.ToolItem(99), surface.get_rect())
        main.ui.draw_passive(surface, main.PassiveItem(99), surface.get_rect())
        main.ui.draw_pack_bundle(surface, 99, surface.get_rect())

    def test_a_tool_tile_shows_a_picture_not_a_flat_face(self):
        rect = pygame.Rect(0, 0, main.GRID_SIZE, main.GRID_SIZE)
        for value in main.Tool.ORDER:
            with self.subTest(tool=main.Tool.name(value)):
                surface = pygame.Surface((main.GRID_SIZE, main.GRID_SIZE))
                surface.fill((0, 0, 0))
                main.ui.draw_tool(surface, main.ToolItem(value), rect)
                flat = main.Tool.COLORS[value]
                marked = sum(
                    1
                    for x in range(2, rect.width - 2)
                    for y in range(2, rect.height - 2)
                    if tuple(surface.get_at((x, y)))[:3] != flat)
                self.assertGreater(marked, 20)

    def test_a_scorer_tile_shows_its_mark_on_its_colour(self):
        item = main.Component.scorer_component(main.Scorer.CASH, amount=30)
        surface = pygame.Surface((main.GRID_SIZE, main.GRID_SIZE))
        surface.fill((0, 0, 0))
        main.ui.draw_shop_item(surface, item, surface.get_rect())
        colour = main.Scorer.color(main.Scorer.CASH)
        marked = sum(
            1
            for x in range(2, main.GRID_SIZE - 2)
            for y in range(2, main.GRID_SIZE - 2)
            if tuple(surface.get_at((x, y)))[:3] not in (colour, (0, 0, 0)))
        self.assertGreater(marked, 20)
