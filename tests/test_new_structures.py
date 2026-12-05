"""The nine structures that pay in something other than an item.

User request (the structure design pass): "add all of them. Make dice tower give
3-4 rerolls and survey stone give 5-10 board units."

Every door in the roster paid in the same currency before these: a pack or an
action, handed over by a tool, for free. The nine added here exist because the
game had rewards with no door (a marble, a reroll, cash, Board Units) and
because no door had ever asked the player for anything, cared WHICH verb opened
it, or needed the marble:

* **Spring** — dig it and a marble pack comes up (the run's fuel, and the one
  reward no pack door could reach: Pack.RANDOM_SOURCES holds no marbles);
* **Dice Tower** — reveal it for 3-4 Reroll cards;
* **Chest** — break it for $20-30;
* **Survey Stone** — reveal it for 5-10 Board Units;
* **Wishing Well** — the first door that ASKS: $25 first (Structure.COSTS), then
  a Giga Random pack (Structure.PACK_SIZES);
* **Sinkhole** — the first door that takes an ITEM (a "trade" result): one of
  yours is swallowed and a Random pack takes its place;
* **Oracle** — the second door whose reward depends on the VERB: reveal is a
  Card pack, break is two Scorer packs and one of your blocks shattered
  (Structure.PACK_COUNTS / SHATTERS);
* **Anvil** — fix it with one of your items selected and it rises a quality tier,
  doubling its magnitudes exactly as a golem fold does;
* **Bellows** — the one door the MARBLE opens: three strikes in all and a Random
  pack comes out (Structure.MARBLE_OPENS). It answers no verb, so a tool is
  refused.
"""

from tests.game_test_case import *  # noqa: F401,F403

NEW_STRUCTURES = (main.Structure.SPRING, main.Structure.DICE_TOWER,
                  main.Structure.CHEST, main.Structure.SURVEY_STONE,
                  main.Structure.WISHING_WELL, main.Structure.SINKHOLE,
                  main.Structure.ORACLE, main.Structure.ANVIL,
                  main.Structure.BELLOWS)


class NewStructureCase(GameTestCase):
    """A live game with a door of the player's own and a tool for any verb."""

    def _door(self, value):
        """A structure standing on a free square of the board."""
        item = main.StructureItem(value, main.Structure.PRICES[value])
        item.is_level_structure = True
        self.game.shop.items.append(item)
        self.game.set_item_cell(item, self.game._first_free_cell())
        return item

    def _tool(self, verb=None):
        value = main.Tool.MULTI_TOOL if verb is None else main.Tool.for_verb(verb)
        tool = main.ToolItem(value)
        self.game.toolbox.add(tool)
        self.game.ensure_board_cells()
        return tool

    def _open(self, structure, verb, *subjects):
        """Use a tool of ``verb`` on ``structure``, with anything else selected."""
        self.game.energy = self.game.energy or main.MAX_ENERGY
        self.game.energy = main.MAX_ENERGY
        tool = self._tool(verb)
        self.game.selection = [tool, structure] + list(subjects)
        self.game._refresh_actor()
        return self.game._apply_tool()

    def _packs(self):
        return [item for item in self.game.toolbox.every_item()
                if getattr(item, "kind", None) == "pack"]

    def _reroll_cards(self):
        return [item for item in self.game.actions
                if getattr(item, "value", None) == main.Action.REROLL]


class NewStructureTableTests(NewStructureCase):
    """The rows the new doors live in."""

    def test_every_one_is_a_real_door(self):
        for value in NEW_STRUCTURES:
            with self.subTest(structure=main.Structure.name(value)):
                self.assertIn(value, main.Structure.ORDER)
                self.assertIn(value, main.Structure.NAMES)
                self.assertIn(value, main.Structure.RESULTS)
                self.assertIn(value, main.Structure.COMMENTS)
                self.assertIn(value, main.Structure.COLORS)
                self.assertIn(value, main.Structure.GLYPHS)
                self.assertIn(value, main.Structure.RARITIES)
                # Structures stay FREE; a door that wants something wants it for
                # its OPENING (see Structure.COSTS).
                self.assertEqual(main.Structure.PRICES[value], 0)
                self.assertTrue(main.Structure.description(value))
                self.assertTrue(main.Structure.codex_description(value))

    def test_each_pays_in_its_own_currency(self):
        self.assertEqual(main.Structure.result(main.Structure.SPRING,
                                               main.Verb.DIG)[0], "marble")
        self.assertEqual(main.Structure.result(main.Structure.DICE_TOWER,
                                               main.Verb.REVEAL)[0], "rerolls")
        self.assertEqual(main.Structure.result(main.Structure.CHEST,
                                               main.Verb.BREAK)[0], "cash")
        self.assertEqual(main.Structure.result(main.Structure.SURVEY_STONE,
                                               main.Verb.REVEAL)[0],
                         "board_units")
        self.assertEqual(main.Structure.result(main.Structure.SINKHOLE,
                                               main.Verb.DIG)[0], "trade")
        self.assertEqual(main.Structure.result(main.Structure.ANVIL,
                                               main.Verb.FIX)[0], "gild")

    def test_the_two_that_ask_are_the_two_that_ask(self):
        self.assertEqual(main.Structure.cost(main.Structure.WISHING_WELL),
                         main.MAGNITUDES.WISHING_WELL_COST)
        self.assertTrue(main.Structure.takes_an_item(main.Structure.SINKHOLE))
        self.assertTrue(main.Structure.takes_an_item(main.Structure.ANVIL))
        # ...and nothing else does.
        for value in main.Structure.ORDER:
            if value in (main.Structure.SINKHOLE, main.Structure.ANVIL,
                         main.Structure.GOLEM):
                continue
            with self.subTest(structure=main.Structure.name(value)):
                self.assertFalse(main.Structure.takes_an_item(value))

    def test_the_oracle_answers_two_verbs_differently(self):
        self.assertEqual(main.Structure.result(main.Structure.ORACLE,
                                               main.Verb.REVEAL),
                         ("pack", main.Pack.CARD))
        self.assertEqual(main.Structure.result(main.Structure.ORACLE,
                                               main.Verb.BREAK),
                         ("pack", main.Pack.SCORER))
        self.assertEqual(main.Structure.pack_count(main.Structure.ORACLE,
                                                   main.Verb.BREAK), 2)
        self.assertEqual(main.Structure.shatters(main.Structure.ORACLE,
                                                 main.Verb.BREAK), 1)
        self.assertEqual(main.Structure.pack_count(main.Structure.ORACLE,
                                                   main.Verb.REVEAL), 1)
        self.assertEqual(main.Structure.shatters(main.Structure.ORACLE,
                                                 main.Verb.REVEAL), 0)

    def test_the_well_deals_a_fixed_giga_pack(self):
        self.assertEqual(main.Structure.pack_size(main.Structure.WISHING_WELL,
                                                  main.Verb.DIG),
                         main.Pack.GIGA)

    def test_the_bellows_is_the_marble_door(self):
        self.assertEqual(main.Structure.verbs(main.Structure.BELLOWS), [])
        self.assertEqual(main.Structure.marble_strikes(main.Structure.BELLOWS),
                         main.MAGNITUDES.BELLOWS_STRIKES)
        self.assertEqual(main.Structure.marble_result(main.Structure.BELLOWS),
                         ("pack", main.Pack.RANDOM))
        # Every other door is opened by a tool.
        for value in main.Structure.ORDER:
            if value == main.Structure.BELLOWS:
                continue
            with self.subTest(structure=main.Structure.name(value)):
                self.assertEqual(main.Structure.marble_strikes(value), 0)

    def test_each_one_draws_an_icon_of_its_own(self):
        fingerprints = set()
        for value in NEW_STRUCTURES:
            with self.subTest(structure=main.Structure.name(value)):
                surface = pygame.Surface((main.GRID_SIZE, main.GRID_SIZE))
                surface.fill(main.Structure.COLORS[value])
                drawn = main.ui._draw_structure_icon(
                    surface, value,
                    pygame.Rect(0, 0, main.GRID_SIZE, main.GRID_SIZE))
                self.assertTrue(drawn, "no icon art")
                fingerprints.add(pygame.image.tostring(surface, "RGB"))
        self.assertEqual(len(fingerprints), len(NEW_STRUCTURES))


class CurrencyDoorTests(NewStructureCase):
    """The four doors that pay in what the game runs on."""

    def test_the_spring_hands_over_a_marble_pack(self):
        self.assertTrue(self._open(self._door(main.Structure.SPRING),
                                   main.Verb.DIG))

        packs = self._packs()
        self.assertEqual(len(packs), 1)
        self.assertEqual(packs[0].options[0].kind, "marble")

    def test_the_dice_tower_hands_over_three_or_four_rerolls(self):
        for _ in range(6):
            self.game.shop.items.clear()
            before = len(self._reroll_cards())
            self.assertTrue(self._open(self._door(main.Structure.DICE_TOWER),
                                       main.Verb.REVEAL))
            made = len(self._reroll_cards()) - before
            self.assertIn(made, (main.MAGNITUDES.DICE_TOWER_REROLLS_MIN,
                                 main.MAGNITUDES.DICE_TOWER_REROLLS_MAX))

    def test_the_chest_hands_over_cash(self):
        start = self.game.cash

        self.assertTrue(self._open(self._door(main.Structure.CHEST),
                                   main.Verb.BREAK))

        made = self.game.cash - start
        self.assertGreaterEqual(made, main.MAGNITUDES.CHEST_CASH_MIN)
        self.assertLessEqual(made, main.MAGNITUDES.CHEST_CASH_MAX)
        # Mid-run cash counts as the run's earnings (see _award_cash).
        self.assertEqual(self.game.run_cash_gained, made)

    def test_the_survey_stone_hands_over_board_units(self):
        start = self.game.board_units

        self.assertTrue(self._open(self._door(main.Structure.SURVEY_STONE),
                                   main.Verb.REVEAL))

        made = self.game.board_units - start
        self.assertGreaterEqual(made, main.MAGNITUDES.SURVEY_STONE_UNITS_MIN)
        self.assertLessEqual(made, main.MAGNITUDES.SURVEY_STONE_UNITS_MAX)


class BargainDoorTests(NewStructureCase):
    """The doors that ask for something before they pay."""

    def test_the_well_charges_its_price(self):
        door = self._door(main.Structure.WISHING_WELL)
        self.game.cash = 100

        self.assertTrue(self._open(door, main.Verb.DIG))

        self.assertEqual(self.game.cash,
                         100 - main.MAGNITUDES.WISHING_WELL_COST)
        packs = self._packs()
        self.assertEqual(len(packs), 1)
        self.assertEqual(packs[0].size, main.Pack.GIGA)

    def test_the_well_refuses_a_player_who_cannot_pay(self):
        door = self._door(main.Structure.WISHING_WELL)
        self.game.cash = main.MAGNITUDES.WISHING_WELL_COST - 1
        energy = self.game.energy

        self.assertFalse(self._open(door, main.Verb.DIG))

        self.assertIn("asks for", self.game.shop_message)
        self.assertEqual(self.game.cash, main.MAGNITUDES.WISHING_WELL_COST - 1)
        self.assertEqual(self.game.energy, energy)     # nothing was spent
        self.assertTrue(self.game.is_structure(door), "the door was spent")

    def test_the_sinkhole_swallows_one_of_your_items(self):
        door = self._door(main.Structure.SINKHOLE)
        card = main.CardItem(main.Card.HOARD, 50)
        self.game.cards.append(card)
        self.game._on_item_gained(card)

        self.assertTrue(self._open(door, main.Verb.DIG, card))

        self.assertFalse(self.game.owns_item(card), "the item was not swallowed")
        self.assertEqual(len(self._packs()), 1)

    def test_the_sinkhole_needs_exactly_one_item(self):
        door = self._door(main.Structure.SINKHOLE)

        self.assertFalse(self._open(door, main.Verb.DIG))

        self.assertIn("works on 1 of your items", self.game.shop_message)
        self.assertTrue(self.game.is_structure(door))

    def test_the_anvil_raises_a_tier_and_doubles_the_magnitudes(self):
        door = self._door(main.Structure.ANVIL)
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 10, 30, "Rect")
        self.game.toolbox.add(block)
        self.game.ensure_board_cells()
        before = block.amount

        self.assertTrue(self._open(door, main.Verb.FIX, block))

        self.assertEqual(main.Quality.of(block), main.Quality.GOLDEN)
        self.assertEqual(block.amount, before * 2)

    def test_the_anvil_refuses_a_diamond(self):
        door = self._door(main.Structure.ANVIL)
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 10, 30, "Rect")
        main.Modifier.add(block, main.Modifier.DIAMOND, 1)
        self.game.toolbox.add(block)
        self.game.ensure_board_cells()

        self.assertFalse(self._open(door, main.Verb.FIX, block))

        self.assertIn("cannot rise", self.game.shop_message)
        self.assertTrue(self.game.is_structure(door))


class OracleDoorTests(NewStructureCase):
    """The door whose reward depends on which verb opened it."""

    def test_revealing_it_is_a_card_pack(self):
        door = self._door(main.Structure.ORACLE)

        self.assertTrue(self._open(door, main.Verb.REVEAL))

        packs = self._packs()
        self.assertEqual(len(packs), 1)
        self.assertEqual(packs[0].pack_type, main.Pack.CARD)

    def test_breaking_it_pays_twice_and_takes_a_block(self):
        door = self._door(main.Structure.ORACLE)
        cell = self.game._first_free_cell()
        self.game.grid[cell] = main.Block(cell[0], cell[1],
                                          scorer=main.Scorer.CHIPS_ADD)

        self.assertTrue(self._open(door, main.Verb.BREAK))

        packs = self._packs()
        self.assertEqual(len(packs), 2)
        self.assertTrue(all(pack.pack_type == main.Pack.SCORER for pack in packs))
        self.assertEqual(self.game.grid, {}, "a block should have shattered")

    def test_it_never_takes_the_last_start_or_finish(self):
        # A level can never be made unwinnable by asking a door to pay.
        door = self._door(main.Structure.ORACLE)
        cell = self.game._first_free_cell()
        self.game.grid[cell] = main.Block(cell[0], cell[1],
                                          scorer=main.Scorer.START)

        self.assertTrue(self._open(door, main.Verb.BREAK))

        self.assertIn(cell, self.game.grid, "the only Start block was broken")


class BellowsDoorTests(NewStructureCase):
    """The door the marble opens."""

    def _strike(self, door, marble, rect):
        """Roll the marble into the door's square once (edge-triggered)."""
        marble.position = rect.center
        self.game.marbles = [marble]
        self.game._update_marble_structures()
        marble.position = (rect.centerx + main.GRID_SIZE * 3, rect.centery)
        self.game._update_marble_structures()

    def _marble_in(self, door):
        cell = self.game.item_cell(door)
        rect = self.game._board_item_rect(*cell)
        marble = main.Marble(rect.centerx, rect.centery)
        marble.chips = self.game._base_chips
        marble.mult = self.game._base_mult
        return marble, rect

    def test_a_tool_cannot_open_it(self):
        door = self._door(main.Structure.BELLOWS)

        self.assertFalse(self._open(door, main.Verb.DIG))

        self.assertIn("cannot be", self.game.shop_message)
        self.assertTrue(self.game.is_structure(door))

    def test_three_strikes_open_it(self):
        door = self._door(main.Structure.BELLOWS)
        marble, rect = self._marble_in(door)

        self._strike(door, marble, rect)
        self.assertEqual(door.strikes, 1)
        self._strike(door, marble, rect)
        self.assertEqual(door.strikes, 2)
        self._strike(door, marble, rect)

        self.assertEqual(len(self._packs()), 1)
        self.assertIn("is opened", self.game.shop_message)

    def test_one_pass_counts_once(self):
        # A strike is EDGE-triggered: a marble resting inside is not a drill.
        door = self._door(main.Structure.BELLOWS)
        marble, rect = self._marble_in(door)

        marble.position = rect.center
        self.game.marbles = [marble]
        for _ in range(10):
            self.game._update_marble_structures()

        self.assertEqual(door.strikes, 1)

    def test_the_box_says_how_many_strikes_it_has_taken(self):
        door = self._door(main.Structure.BELLOWS)
        marble, rect = self._marble_in(door)
        self._strike(door, marble, rect)

        rows = dict(self.game._describe_item(door))

        self.assertEqual(rows["Opened by"], "the marble (3 strikes)")
        self.assertIn("1 of 3", rows["Strikes"])

    def test_it_wears_the_struck_trigger(self):
        # The pair in the box is the one place the trigger is stated, and a door
        # the marble opens is STRUCK rather than used (see Trigger.STRUCK).
        door = self._door(main.Structure.BELLOWS)

        self.assertEqual(main.Trigger.of(door), main.Trigger.STRUCK)
        self.assertEqual(main.Trigger.line(door),
                         "(struck -> Random Pack in 3 marble strikes)")
