"""The nine structures that pay in something other than an item.

User request (the structure design pass): "add all of them. Make dice tower give
3-4 rerolls and survey stone give 5-10 board units."

Every door in the roster paid in the same currency before these: a pack or an
action, handed over by a tool, for free. The nine added here exist because the
game had rewards with no door (a marble, a reroll, cash, Board Units) and
because no door had ever asked the player for anything, cared WHICH verb opened
it, or needed the marble:

* **Spring** — dig it and a ball pack comes up (the run's fuel, and the one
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
* **Bellows** — the one door the MARBLE opens: three strikes on one roll and a
  Random pack comes out (Structure.MARBLE_OPENS; a new roll starts the count
  over — Game._refill_marble_strikes). It answers no verb, so a tool is refused.
"""

from tests.game_test_case import *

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
                                               main.Verb.DIG)[0], "ball")
        self.assertEqual(main.Structure.result(main.Structure.DICE_TOWER,
                                               main.Verb.REVEAL)[0], "rerolls")
        self.assertEqual(main.Structure.result(main.Structure.CHEST,
                                               main.Verb.BREAK)[0], "cash")
        self.assertEqual(main.Structure.result(main.Structure.SURVEY_STONE,
                                               main.Verb.REVEAL)[0],
                         "squares")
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

    def test_the_spring_hands_over_a_ball_pack(self):
        self.assertTrue(self._open(self._door(main.Structure.SPRING),
                                   main.Verb.DIG))

        packs = self._packs()
        self.assertEqual(len(packs), 1)
        self.assertEqual(packs[0].pack_type, "ball")
        self.assertEqual(len(packs[0].options), main.BALL_PACK_BASE_SIZE)
        self.assertEqual(packs[0].keep, 1)
        self.assertTrue(all(option.kind == "marble"
                            for option in packs[0].options))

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
        # The money is the PLAYER's, not the run's earnings: a door opens once,
        # so nothing may hand it back (user report: "after I opened a chest, I
        # gained $20. then, after moving on to a different roll, my cash reset
        # from $80 back to $60, which was what I started with").
        self.assertEqual(self.game.run_cash_gained, 0)

    def test_the_chests_cash_survives_the_run_boundaries(self):
        # A run laid out from the top (T, a board edit, R — see Game.reset_run)
        # refunds its own earnings by subtracting what the discarded run gained.
        # The chest's money is not one of those earnings, so it stays in the
        # wallet.
        start = self.game.cash
        self.assertTrue(self._open(self._door(main.Structure.CHEST),
                                   main.Verb.BREAK))
        paid = self.game.cash - start
        self.assertGreater(paid, 0)

        # A run needs a Start block to release its marble from.
        self.game.grid[(5, 1)] = main.Block(5, 1, scorer=main.Scorer.START)
        self.assertTrue(self.game.reset_run())
        self.assertEqual(self.game.cash, start + paid)

    def test_the_chests_cash_survives_a_roll_reset(self):
        # The reported bug's other half: a ROLL reset (R) used to put the whole
        # WALLET back the way it was when that roll started, so a chest opened
        # between two rolls paid its money and then had it been taken away again
        # the moment the player touched the board. The chest is opened with a
        # TOOL, which is the player's own doing and not the marble's, so R
        # refuses the roll outright now (user request: "when anything that the
        # marble cannot affect is changed (ex opening a pack, using a tool), then
        # don't allow the player to reset the roll") — and the chest's money is
        # the player's either way.
        # A run needs a Start block to release its marble from.
        self.game.grid[(5, 1)] = main.Block(5, 1, scorer=main.Scorer.START)
        self.game.grid[(5, 9)] = main.Block(5, 9, scorer=main.Scorer.FINISH)
        self.assertTrue(self.game.start_roll())
        for marble in self.game.marbles:
            marble.finished = True
        # The roll is over; the RUN is not (see Game._end_roll).
        self.game._handle_block_contacts([])
        start = self.game.cash
        self.assertTrue(self._open(self._door(main.Structure.CHEST),
                                   main.Verb.BREAK))
        paid = self.game.cash - start
        self.assertGreater(paid, 0)

        # A board edit does not touch a roll that has already ended at all (user
        # request: "When I press 't' and the marble reaches the finish, and then
        # I move an item, do not reset the roll"), so the chest's money stands.
        self.assertFalse(self.game._reset_roll_for_edit())
        self.assertEqual(self.game.cash, start + paid)

        # ...and R refuses: the tool that opened the chest is not the marble's to
        # undo, and it says which change closed the rewind.
        self.assertFalse(self.game.reset_roll())
        self.assertIn("a tool was used", self.game.shop_message)
        self.assertEqual(self.game.cash, start + paid)

    def test_a_discarded_roll_hands_back_the_cash_it_paid(self):
        # ...and the money a roll DOES pay still comes back out: a Cash or Lucky
        # scorer block pays into the wallet as it triggers and counts itself in
        # run_cash_gained, which is the counter a reset now reads (see
        # _restore_roll) — so a reset roll cannot leave its own winnings behind.
        self.game.grid[(5, 1)] = main.Block(5, 1, scorer=main.Scorer.START)
        self.game.grid[(5, 9)] = main.Block(5, 9, scorer=main.Scorer.FINISH)
        self.assertTrue(self.game.start_roll())
        start = self.game.cash
        self.game.run_cash_gained += 15
        self.game.cash += 15

        self.assertTrue(self.game.reset_roll())

        self.assertEqual(self.game.cash, start)
        self.assertEqual(self.game.run_cash_gained, 0)

    def test_the_survey_stone_unlocks_squares_on_the_spot(self):
        # User request: "Make the 'survey stone' structure unlock random board
        # squares off the frontier, on the spot." No Board Units are handed over:
        # the board itself grows as the door opens, on squares nobody had to
        # pick.
        self.game._reset_board_to_start()      # a mostly locked board
        before = len(self.game.unlocked_cells)
        self.game.board_units = 0

        self.assertTrue(self._open(self._door(main.Structure.SURVEY_STONE),
                                   main.Verb.REVEAL))

        made = len(self.game.unlocked_cells) - before
        self.assertGreaterEqual(made, main.MAGNITUDES.SURVEY_STONE_SQUARES_MIN)
        self.assertLessEqual(made, main.MAGNITUDES.SURVEY_STONE_SQUARES_MAX)
        # ...and it paid no currency: the squares ARE the reward.
        self.assertEqual(self.game.board_units, 0)
        self.assertIn("board square", self.game.shop_message)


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

    def test_the_sinkhole_refuses_an_item_worth_nothing(self):
        # User request: "Make the 'sinkhole' structure not able to destroy items
        # with a sell value of 0."
        door = self._door(main.Structure.SINKHOLE)
        brick = main.ToolItem(main.Tool.BRICK)     # a free tool: $0 to sell
        self.game.toolbox.add(brick)
        self.game.ensure_board_cells()
        self.assertEqual(self.game._sell_price(brick), 0)
        energy = self.game.energy

        self.assertFalse(self._open(door, main.Verb.DIG, brick))

        self.assertIn("worth selling", self.game.shop_message)
        self.assertTrue(self.game.owns_item(brick))
        self.assertTrue(self.game.is_structure(door))   # kept, not spent
        self.assertEqual(self.game.energy, energy)      # nothing was paid
        self.assertEqual(self._packs(), [])

    def test_the_sinkhole_says_what_it_will_swallow(self):
        # The rule is in the door's own info pop-up, both lines of it.
        self.assertIn("worth selling",
                      main.Structure.description(main.Structure.SINKHOLE))
        self.assertIn("worth selling",
                      main.Structure.CODEX[main.Structure.SINKHOLE])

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
        # The square the door stands on is the BOARD's square, in world pixels
        # — the space the marble and the blocks live in (see _board_cell_rect).
        rect = self.game._board_cell_rect(*cell)
        marble = main.Marble(rect.centerx, rect.centery)
        marble.chips = self.game._base_chips
        marble.mult = self.game._base_mult
        return marble, rect

    def _begin_run(self):
        """Start a RUN, so the next T launches another marble and not the level."""
        self.game.grid[(5, 1)] = main.Block(5, 1, scorer=main.Scorer.START)
        self.game.grid[(5, 9)] = main.Block(5, 9, scorer=main.Scorer.FINISH)
        self.assertTrue(self.game.start_roll())

    def _end_roll(self):
        """Run the roll in flight into the finish, so T can take the next one."""
        for marble in self.game.marbles:
            marble.finished = True
        self.game._handle_block_contacts([])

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

    def test_a_fast_marble_that_crosses_the_square_still_strikes(self):
        # User report: "bellows can't collide with the marble." A marble covers
        # up to MAX_MARBLE_SPEED / 60 px between two frames — more than a whole
        # square — so the blow is decided by the PATH it took, not by the point
        # it ended the frame on (see Game._marble_enters_structure).
        door = self._door(main.Structure.BELLOWS)
        marble, rect = self._marble_in(door)
        self.game.marbles = [marble]
        marble.position = (rect.centerx, rect.top - main.GRID_SIZE)
        self.game._update_marble_structures()          # where it was
        marble.position = (rect.centerx, rect.bottom + main.GRID_SIZE)
        self.game._update_marble_structures()          # straight over the top

        self.assertEqual(door.strikes, 1)
        self.assertIn("takes the blow", self.game.shop_message)

    def test_a_marble_that_only_clips_the_square_strikes_too(self):
        # The door counts the marble's BODY, not its centre: a marble whose edge
        # reaches into the tile has hit it.
        door = self._door(main.Structure.BELLOWS)
        marble, rect = self._marble_in(door)
        self.game.marbles = [marble]
        marble.position = (rect.centerx, rect.top - 2)

        self.game._update_marble_structures()

        self.assertEqual(door.strikes, 1)

    def test_the_strike_zone_stays_on_the_board_when_the_view_is_panned(self):
        # User report: "it still works inconsistently, not recognizing collision
        # with the bellows every time". The marble and the blocks live in world
        # pixels, while the rect an item is DRAWN in has the camera taken off:
        # testing the blow against the drawn rect slid the door's square sideways
        # the moment the board was dragged, so a marble could cross the bellows
        # the player could see and take no blow (see Game._board_cell_rect).
        door = self._door(main.Structure.BELLOWS)
        marble, rect = self._marble_in(door)
        self.game.marbles = [marble]
        self.game.camera = (main.GRID_SIZE * 5, main.GRID_SIZE * 2)

        marble.position = (rect.centerx, rect.top - main.GRID_SIZE)
        self.game._update_marble_structures()
        marble.position = rect.center
        self.game._update_marble_structures()

        self.assertEqual(door.strikes, 1)

    def test_the_window_showing_another_square_is_not_a_blow(self):
        # The other half of that bug: on a panned board, the square the door is
        # DRAWN on is not the square it stands on. A marble passing through
        # where it only APPEARS to be has not reached it.
        door = self._door(main.Structure.BELLOWS)
        marble, _rect = self._marble_in(door)
        self.game.marbles = [marble]
        self.game.camera = (main.GRID_SIZE * 5, main.GRID_SIZE * 2)
        drawn = self.game._board_item_rect(*self.game.item_cell(door))

        marble.position = (drawn.centerx, drawn.top - main.GRID_SIZE)
        self.game._update_marble_structures()
        marble.position = drawn.center
        self.game._update_marble_structures()

        self.assertEqual(getattr(door, "strikes", 0), 0)
        self.assertTrue(self.game.is_structure(door))

    def test_a_marble_that_leaves_and_returns_strikes_again(self):
        door = self._door(main.Structure.BELLOWS)
        marble, rect = self._marble_in(door)
        self.game.marbles = [marble]
        marble.position = rect.center
        self.game._update_marble_structures()
        marble.position = (rect.centerx, rect.top - 4 * main.GRID_SIZE)
        self.game._update_marble_structures()
        self.assertEqual(door.strikes, 1)   # leaving is not a blow

        marble.position = rect.center
        self.game._update_marble_structures()

        self.assertEqual(door.strikes, 2)

    def test_the_box_says_how_many_strikes_it_has_taken(self):
        door = self._door(main.Structure.BELLOWS)
        marble, rect = self._marble_in(door)
        self._strike(door, marble, rect)

        rows = dict(self.game._describe_item(door))

        self.assertNotIn("Opened by", rows)
        self.assertIn("1 of 3", rows["Strikes"])
        self.assertIn("on this roll", rows["Strikes"])

    def test_it_wears_the_struck_trigger(self):
        # The pair in the box is the one place the trigger is stated, and a door
        # the marble opens is STRUCK rather than used (see Trigger.STRUCK).
        door = self._door(main.Structure.BELLOWS)

        self.assertEqual(main.Trigger.of(door), main.Trigger.STRUCK)
        self.assertEqual(main.Trigger.line(door),
                         "(struck -> Random Pack in 3 marble strikes on one roll)")

    def test_the_strikes_have_to_land_on_the_same_roll(self):
        # User request: "make the 'bellows' structure only give its reward when
        # the marble touches it 3 times on the same roll." Two blows in one roll
        # and a third in the next is not an opening: the count is the ROLL's (see
        # Game._refill_marble_strikes, which start_roll calls for every marble).
        self._begin_run()
        door = self._door(main.Structure.BELLOWS)
        marble, rect = self._marble_in(door)
        packs = len(self._packs())

        self._strike(door, marble, rect)
        self._strike(door, marble, rect)
        self.assertEqual(door.strikes, 2)
        self._end_roll()

        self.assertTrue(self.game.start_roll())        # the next marble: a roll

        self.assertEqual(door.strikes, 0, "the new roll should start the count")
        self.assertTrue(self.game.is_structure(door))
        self.assertEqual(len(self._packs()), packs, "it opened on two blows")

    def test_the_third_blow_of_a_new_roll_does_not_open_it(self):
        # The other half of the rule: the carried-over blows are GONE, so two
        # blows last roll plus one this roll is one blow short.
        self._begin_run()
        door = self._door(main.Structure.BELLOWS)
        marble, rect = self._marble_in(door)
        self._strike(door, marble, rect)
        self._strike(door, marble, rect)
        self._end_roll()
        self.assertTrue(self.game.start_roll())

        self._strike(door, marble, rect)

        self.assertTrue(self.game.is_structure(door), "it opened a roll early")
        self.assertEqual(door.strikes, 1)

    def test_restarting_the_roll_takes_the_strikes_back(self):
        # R is the same roll starting again, so the blows the attempt landed go
        # back with everything else it did (see Game.reset_roll).
        self._begin_run()
        door = self._door(main.Structure.BELLOWS)
        marble, rect = self._marble_in(door)
        self._strike(door, marble, rect)
        self._strike(door, marble, rect)
        self.assertEqual(door.strikes, 2)

        self.assertTrue(self.game.reset_roll())

        self.assertEqual(door.strikes, 0)

    def test_restarting_the_roll_puts_the_opened_door_back(self):
        # User request: "When the player resets the run, make sure to reset
        # EVERYTHING that the marble affected. ... the 'gallows' structure that
        # was unlocked by the marble and turned into a random pack should turn
        # back into its structure." The bellows answers no tool (see
        # Structure.MARBLE_OPENS), so opening it is the ROLL's doing: R hands the
        # door back on its own square, takes the pack it dealt away and starts
        # the count over (see Game._undo_roll_changes).
        self._begin_run()
        door = self._door(main.Structure.BELLOWS)
        cell = self.game.item_cell(door)
        marble, rect = self._marble_in(door)
        packs = len(self._packs())
        for _ in range(main.MAGNITUDES.BELLOWS_STRIKES):
            self._strike(door, marble, rect)
        self.assertEqual(len(self._packs()), packs + 1,
                         "the door should have paid")
        self.assertNotIn(door, self.game.shop.items)

        self.assertTrue(self.game.reset_roll())

        self.assertIn(door, self.game.shop.items)
        self.assertTrue(self.game.owns_item(door))
        self.assertEqual(self.game.item_cell(door), cell)
        self.assertEqual(len(self._packs()), packs,
                         "the pack it dealt should be gone")
        self.assertEqual(door.strikes, 0)
        # ...and the door is not left marked as spent, so the layout pass may
        # deal it like any other structure again.
        self.assertNotIn(self.game._spent_structure_entry(door, cell),
                         self.game.spent_structures)

    def test_a_level_s_first_roll_starts_the_count_too(self):
        # The other door into a roll (see Game.reset_run): a door the player owns
        # keeps its square through the layout and opens the level's first roll
        # with a clean count.
        self.game.grid[(5, 1)] = main.Block(5, 1, scorer=main.Scorer.START)
        door = self._door(main.Structure.BELLOWS)
        door.is_level_structure = False          # the player's own, not the level's
        door.strikes = 2

        self.assertTrue(self.game.reset_run())

        self.assertEqual(door.strikes, 0)
        self.assertTrue(self.game.is_structure(door))
