"""The one-shot actions (Death, Recognition, Deja Vu, ...).

Split out of the old tests/test_run_scoring.py; the shared Game, helpers and
imports live in tests/game_test_case.py.
"""

from tests.game_test_case import *  # noqa: F401,F403


class ActionsTests(GameTestCase):
    """The one-shot actions (Death, Recognition, Deja Vu, ...)."""


    def test_a_trigger_banks_a_point_per_unit_of_magnitude(self):
        # A trigger banks its own magnitude in points and one point always
        # converts: a point a unit for Shreds and Rubble, half a point a unit
        # for Picky. The count reads as a decimal, because a rolled
        # magnitude lands off any small fraction's grid — a Rubble trigger's
        # 1.4 points would read "1 2/5", and a Picky 1.1 would read "1/2".
        self.assertEqual(main.points_text(0.5), "0.5")
        self.assertEqual(main.points_text(0.7), "0.7")
        self.assertEqual(main.points_text(1.5), "1.5")
        self.assertEqual(main.points_text(1 / 3), "0.333")
        self.assertEqual(main.points_text(2), "2")
        self.assertEqual(self.game._resource_cost(), 1)
        for scorer, rate in ((main.Scorer.SHREDS, 1),
                             (main.Scorer.RUBBLE, 1),
                             (main.Scorer.PICKY, 0.5)):
            with self.subTest(scorer=main.Scorer.name(scorer)):
                self.assertAlmostEqual(components.resource_points_for(scorer, 1),
                                       rate)
                # ...and a 3-magnitude scorer banks three times that.
                self.assertAlmostEqual(components.resource_points_for(scorer, 3),
                                       rate * 3)
        # Parts and Fresh are not point scorers: Parts banks whole components
        # (see parts_run_gain) and Fresh deals its Reroll card right away.
        self.assertEqual(components.resource_points_for(main.Scorer.PARTS, 3), 0)
        self.assertEqual(components.resource_points_for(main.Scorer.FRESH, 3), 0)


    def test_a_trigger_banks_the_points_the_description_states(self):
        # The description and the bank agree: a 1-magnitude Rubble block says
        # "1 rubble point" and banks exactly that.
        block = main.Block(0, 0, scorer=main.Scorer.RUBBLE)
        self.assertIn("1 rubble point.",
                      main.scorer_description(block.scorer, block.scorer_amount))
        self.game.run_active = True
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertAlmostEqual(self.game.rubble_run_gain, 1.0)


    def test_action_data_lives_in_components(self):
        # Every action has a name, price, glyph, colors, and v1/v2 text.
        self.assertEqual(main.Action.name(main.Action.DEATH), "Death")
        self.assertEqual(main.Action.name(main.Action.RECOGNITION), "Recognition")
        self.assertEqual(main.Action.name(main.Action.DEJA_VU), "Deja Vu")
        self.assertEqual(main.Action.name(main.Action.ANOINTMENT), "Anointment")
        self.assertEqual(main.Action.name(main.Action.STRENGTH), "Strength")
        self.assertEqual(main.Action.name(main.Action.SPIRIT), "Spirit")
        self.assertEqual(main.Action.name(main.Action.CLEANSWEEP), "Cleansweep")
        self.assertEqual(main.Action.name(main.Action.EXPANSION), "Expansion")
        self.assertEqual(main.Action.name(main.Action.BRAINSTORM), "Brainstorm")
        self.assertEqual(main.Action.name(main.Action.MASS_PRODUCTION),
                         "Mass production")
        self.assertEqual(main.Action.name(main.Action.GRACE), "Grace")
        self.assertEqual(main.Action.name(main.Action.INACTION), "Inaction")
        self.assertEqual(main.Action.name(main.Action.FORESIGHT), "Foresight")
        self.assertEqual(main.Action.PRICES[main.Action.DEATH], 24)
        self.assertEqual(main.Action.PRICES[main.Action.RECOGNITION], 24)
        self.assertEqual(main.Action.PRICES[main.Action.DEJA_VU], 28)
        self.assertEqual(main.Action.PRICES[main.Action.EXPANSION], 25)
        self.assertEqual(main.Action.PRICES[main.Action.BRAINSTORM], 25)
        self.assertEqual(main.Action.PRICES[main.Action.GRACE], 25)
        # Inaction is priced like the cheap actions and Foresight is the
        # dearest in the catalogue: it widens the action area itself.
        self.assertEqual(main.Action.PRICES[main.Action.INACTION], 24)
        self.assertEqual(main.Action.PRICES[main.Action.FORESIGHT], 90)
        self.assertGreater(main.Action.PRICES[main.Action.FORESIGHT],
                           max(main.Action.PRICES[value]
                               for value in main.Action.ORDER
                               if value != main.Action.FORESIGHT))
        for value in main.Action.ORDER:
            self.assertGreater(main.Action.PRICES[value], 0)
            self.assertIn(value, main.Action.GLYPHS)
            self.assertIn(value, main.Action.COLORS)
            self.assertTrue(main.Action.description(value, 1))
            self.assertTrue(main.Action.description(value, 2))
        self.assertEqual(main.Action.ORDER,
                         [main.Action.DEATH, main.Action.RECOGNITION,
                          main.Action.DEJA_VU, main.Action.ANOINTMENT,
                          main.Action.STRENGTH, main.Action.SPIRIT,
                          main.Action.CLEANSWEEP, main.Action.EXPANSION,
                          main.Action.BRAINSTORM, main.Action.MASS_PRODUCTION,
                          main.Action.GRACE, main.Action.INACTION,
                          main.Action.FORESIGHT,
                          main.Action.LANTERN, main.Action.EYEBALL,
                          main.Action.DEEP_POCKETS, main.Action.NASTY_COCKTAIL,
                          main.Action.REROLL, main.Action.DYNAMITE,
                          main.Action.HORSESHOE, main.Action.RECYCLING,
                          main.Action.STORMCLOUD, main.Action.FLOOR_PLANS,
                          main.Action.TOAD_JUICE, main.Action.LACQUER,
                          main.Action.JUG_OF_INFINITE_LIQUIDS,
                          main.Action.MULTICARD,
                          main.Action.LIGHTNING_IN_A_BOTTLE,
                          main.Action.DEEPSEEK,
                          main.Action.PLUS_CHIPS, main.Action.PLUS_MULT,
                          main.Action.PLUS_BREAK, main.Action.PLUS_FIX,
                          main.Action.PLUS_DIG, main.Action.PLUS_REVEAL,
                          main.Action.PLUS_XMULT, main.Action.PLUS_REROLL,
                          main.Action.PLUS_CASH])
        # Deja Vu's two versions add triggers: +1, then +100.
        self.assertIn("+1 trigger", main.Action.description(main.Action.DEJA_VU, 1))
        self.assertIn("+100 triggers", main.Action.description(main.Action.DEJA_VU, 2))

    def test_the_later_actions_description_their_versions(self):
        # Each of the four later actions says what v1 does and what the upgrade
        # buys, in the shop's and collection's own words.
        self.assertIn("4 Board Units",
                      main.Action.description(main.Action.EXPANSION, 1))
        self.assertIn("every locked board square",
                      main.Action.description(main.Action.EXPANSION, 2))
        self.assertIn("2 Reroll cards",
                      main.Action.description(main.Action.BRAINSTORM, 1))
        self.assertIn("4 Reroll cards",
                      main.Action.description(main.Action.BRAINSTORM, 2))
        self.assertIn("Triples the resource points",
                      main.Action.description(main.Action.MASS_PRODUCTION, 1))
        self.assertIn("Doubles every resource point",
                      main.Action.description(main.Action.MASS_PRODUCTION, 2))
        self.assertIn("+1 xMult",
                      main.Action.description(main.Action.GRACE, 1))
        self.assertIn("required score",
                      main.Action.description(main.Action.GRACE, 2))


    def test_a_new_action_is_rolled_for_the_free_v2(self):
        # random_action_version is the single roll behind every new action.
        self.assertEqual(main.ACTION_V2_CHANCE, 0.01)
        random.seed(4242)
        rolls = [main.random_action_version() for _ in range(20000)]
        self.assertIn(1, rolls)
        self.assertIn(2, rolls)
        share = rolls.count(2) / len(rolls)
        self.assertAlmostEqual(share, main.ACTION_V2_CHANCE, delta=0.004)


    def test_an_upgraded_action_is_gold_framed_and_gold_tagged(self):
        # An upgraded action has to be recognisable at a glance on a full shelf:
        # a v2 is drawn with a gold frame and a solid gold tag in its corner,
        # while a v1 wears the family frame every card in the CARDS group wears
        # (its RARITY's colour, see ui._draw_card_frame) and its small "v1"
        # label.
        gold = (255, 215, 0)
        rect = pygame.Rect(0, 0, main.GRID_SIZE, main.GRID_SIZE)
        canvas = pygame.Surface((main.GRID_SIZE, main.GRID_SIZE), pygame.SRCALPHA)
        tag = main.ui.action_version_tag_rect(rect)

        def draw(version):
            canvas.fill((0, 0, 0, 0))
            main.ui.draw_action(canvas, main.ActionItem(main.Action.DEATH, 24,
                                                        version=version), rect)
            return (canvas.get_at((rect.left, rect.centery))[:3],
                    canvas.get_at((tag.left + 2, tag.centery))[:3])

        v1_frame, v1_tag = draw(1)
        self.assertEqual(v1_frame,
                         main.Rarity.color(main.Rarity.of_kind(
                             "action", main.Action.DEATH)))
        self.assertNotEqual(v1_frame, main.WHITE)
        self.assertNotEqual(v1_tag, gold)  # a small label, not a plate

        v2_frame, v2_tag = draw(2)
        self.assertEqual(v2_tag, gold)     # the plate is solid gold
        self.assertNotEqual(v2_frame, main.WHITE)
        # The frame pulses so it catches the eye, but only between two golds.
        frames = set()
        for ticks in (0, 130, 260, 390, 520):
            with mock.patch("main.pygame.time.get_ticks", return_value=ticks):
                frames.add(draw(2)[0])
        self.assertGreater(len(frames), 1)
        for frame in frames:
            self.assertEqual(frame[0], 255)
            self.assertLess(frame[2], 200)  # never pulses all the way to white


    def test_action_area_never_caps(self):
        # User request: "make the player able to have infinitely many actions" —
        # the old two-slot cap is gone, so a purchase keeps landing.
        self.game.cash = 10000
        for _ in range(5):
            self.game._buy_shop_item(main.ActionItem(main.Action.DEATH, 60))
        self.assertEqual(len(self.game.actions), 5)
        self.assertNotIn("only hold", self.game.shop_message)
        self.assertEqual(self.game.max_actions, main.SLOTS_UNLIMITED)


    def test_action_upgrade_to_v2_costs_200(self):
        action = main.ActionItem(main.Action.DEATH, 60)
        self.game.actions.append(action)
        self.game.cash = 1000
        self.game.selected_action = action
        self.game._upgrade_action()
        self.assertEqual(action.version, 2)
        self.assertEqual(self.game.cash, 1000 - main.ACTION_UPGRADE_COST)

    def test_upgrading_the_expansion_costs_twenty_times_more(self):
        # User request: "make upgrading to the v2 version of the 'expansion'
        # action cost 20x more." Its v2 opens EVERY locked square, so it is
        # priced as the whole-board purchase it is.
        expansion = main.ActionItem(main.Action.EXPANSION,
                                    main.Action.PRICES[main.Action.EXPANSION])
        self.game.actions.append(expansion)
        price = self.game._action_upgrade_cost(expansion)
        self.assertEqual(price, main.ACTION_UPGRADE_COST * 20)
        death = main.ActionItem(main.Action.DEATH, 60)
        self.assertEqual(self.game._action_upgrade_cost(death),
                         main.ACTION_UPGRADE_COST)
        self.game.selected_action = expansion
        # Not enough for it -> no purchase, and the price is what is named.
        self.game.cash = price - 1
        self.game._upgrade_action()
        self.assertEqual(expansion.version, 1)
        self.assertEqual(self.game.cash, price - 1)
        self.assertIn(f"${price}", self.game.shop_message)
        self.game.cash = price
        self.game._upgrade_action()
        self.assertEqual(expansion.version, 2)
        self.assertEqual(self.game.cash, 0)

    def test_the_expansions_upgrade_price_is_what_its_card_says(self):
        # One number, three surfaces: the v1 row on the card, the v2-on-the-
        # shelf note, and the purchase itself (see Game._action_upgrade_cost).
        self.game.cash = 0
        expansion = main.ActionItem(main.Action.EXPANSION,
                                    main.Action.PRICES[main.Action.EXPANSION])
        self.game.shop.items.append(expansion)
        price = main.ACTION_UPGRADE_COST * 20
        self.assertIn(f"${price}",
                      dict(self.game._describe_item(expansion))["Version"])
        upgraded = main.ActionItem(main.Action.EXPANSION,
                                   main.Action.PRICES[main.Action.EXPANSION],
                                   version=2)
        self.game.shop.items = [upgraded]
        self.assertIn(f"a free ${price}", self.game._v2_shelf_note())


    def test_v2_action_cannot_be_upgraded(self):
        action = main.ActionItem(main.Action.RECOGNITION, 60, version=2)
        self.game.actions.append(action)
        self.game.cash = 1000
        self.game.selected_action = action
        self.game._upgrade_action()
        self.assertEqual(action.version, 2)
        self.assertEqual(self.game.cash, 1000)  # no charge, already v2

    def test_the_info_box_says_what_the_v2_upgrade_does(self):
        # User request: "if an action has a v2 upgrade, say what that upgraded
        # version does in its info pop-up."
        def rows(item):
            return dict(self.game._describe_item_rows(item)[1])

        death = rows(main.ActionItem(main.Action.DEATH, 24))
        self.assertIn("6x", death["Upgrade"])
        # The card's own line is its CURRENT version alone: the catalogue's terse
        # "(v2: ...)" teaser gives way to the row below it.
        self.assertNotIn("(v2", death["Card - Death"])
        self.assertIn("50% more", death["Card - Death"])

        # An action whose strength is a NUMBER gets a v2 the v1 line never hinted
        # at, quoted at the magnitude the upgrade would leave.
        lantern = main.ActionItem(main.Action.LANTERN, 24)
        self.assertIn("Draws 4 items", rows(lantern)["Upgrade"])
        # ...including what a golem has already doubled: 4 becomes 8.
        lantern.amount = 4
        self.assertIn("Draws 8 items", rows(lantern)["Upgrade"])

        # An upgraded card has nothing left to buy (its own line is the v2 text
        # now) and a one-version card has no v2 to describe.
        self.assertNotIn("Upgrade", rows(main.ActionItem(
            main.Action.DEATH, 24, version=2)))
        self.assertNotIn("Upgrade", rows(main.ActionItem(
            main.Action.TOAD_JUICE, 24)))

        # The pair row states the version the copy in hand is, so a v2 does not
        # sit under a v1 rule.
        upgraded = main.ActionItem(main.Action.DEATH, 24, version=2)
        self.assertIn("6x", rows(upgraded)["Triggers"])

    def test_every_action_offers_an_upgrade_only_when_it_has_one(self):
        # User request: "some actions have a 'v2' ui that shows that they can be
        # upgraded to have more abilities. if they cannot be upgraded, then the
        # ui is lying. if so, remove that ui for that action." One answer for
        # the whole catalogue: a card wears its version tag, its info box names
        # a version, and a purchase really changes the card exactly when
        # Action.can_upgrade says it can be upgraded.
        rect = pygame.Rect(0, 0, main.GRID_SIZE, main.GRID_SIZE)
        canvas = pygame.Surface((main.GRID_SIZE, main.GRID_SIZE), pygame.SRCALPHA)
        tag = main.ui.action_version_tag_rect(rect)
        gold = (255, 215, 0)
        for value in main.Action.ORDER:
            name = main.Action.name(value)
            item = main.ActionItem(value, main.Action.PRICES.get(value, 0))
            upgradeable = main.Action.can_upgrade(value)

            canvas.fill((0, 0, 0, 0))
            main.ui.draw_action(canvas, item, rect)
            tagged = any(canvas.get_at((x, y))[:3] == gold
                         for x in range(tag.left, tag.right)
                         for y in range(tag.top, tag.bottom))
            self.assertEqual(tagged, upgradeable, f"{name} wears a version tag")
            self.assertEqual("Version" in dict(self.game._describe_item(item)),
                             upgradeable, f"{name} names a version in its box")
            if not upgradeable:
                # Nothing left to sell: no tile, and the "v2" it is handed
                # anyway is clamped away.
                self.assertEqual(main.ActionItem(value, 0, version=2).version,
                                 1, name)
                continue
            # An upgradeable card really gains something: the tile is offered
            # and the purchase changes what the card says.
            self.game.actions.append(item)
            self.assertTrue(self.game.can_buy_action_upgrade(item), name)
            before = main.Action.description(value, 1, item.amount)
            self.game.cash = 10000
            self.game.selected_action = item
            self.game._upgrade_action()
            self.assertEqual(item.version, 2, name)
            self.assertFalse(self.game.can_buy_action_upgrade(item), name)
            self.assertNotEqual(
                before, main.Action.description(value, 2, item.amount), name)


    def test_recognition_action_v1_duplicates_block_for_its_cost(self):
        block = main.BlockItem(0, 0, main.Shape.PIPE, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 30, 50, "Pipe")
        self.game.toolbox.add(block)
        action = main.ActionItem(main.Action.RECOGNITION, 60)
        self.game.actions.append(action)
        self.game.cash = 100
        self.game.selection.append(block)
        self.game.selected_action = action
        self.game.selected_action_subject = block
        self.assertTrue(self.game._apply_action())
        # The original stays and a paid copy joins the toolbox.
        self.assertIn(block, self.game.toolbox.items)
        copies = [i for i in self.game.toolbox.items
                  if i is not block and getattr(i, "kind", None) == "block"
                  and i.shape == block.shape and i.scorer == block.scorer]
        self.assertEqual(len(copies), 1)
        self.assertEqual(self.game.cash, 100 - 50)
        self.assertEqual(self.game.actions, [])  # consumed


    def _portal(self, number):
        """A portal block item carrying ``number``, owned by the player."""
        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.CHIPS_ADD, 10, 30, "Portal Rect",
                              portal_number=number,
                              effects=[main.Effect.PORTAL])
        self.game.toolbox.add(item)
        return item

    def _recognise(self, subject):
        """Run Recognition (v1) on ``subject`` the way the action does."""
        action = main.ActionItem(main.Action.RECOGNITION,
                                 main.Action.PRICES[main.Action.RECOGNITION])
        self.game.cash = 1000
        return self.game._action_recognition(action, subject)

    def _portal_copies(self, subject):
        return [item for item in self.game.toolbox.items
                if item is not subject
                and getattr(item, "portal_number", 0)]

    def test_a_duplicated_portal_takes_the_original_s_key(self):
        # User request: "when duplicating a portal, make the duplicate have the
        # same key as the original (so the original and the duplicate are linked
        # and teleport marbles to each other)". A LONE portal has no partner, so
        # its copy is the partner it was missing.
        lone = self._portal(main.next_portal_number())

        self.assertTrue(self._recognise(lone))

        copies = self._portal_copies(lone)
        self.assertEqual(len(copies), 1)
        self.assertEqual(copies[0].portal_number, lone.portal_number)
        self.assertIn(f"#{lone.portal_number}", self.game.shop_message)

    def test_a_duplicate_beside_an_existing_partner_takes_a_fresh_key(self):
        # "...unless there is already another portal with that key": a second
        # copy would be a THIRD portal in a group meant to be a pair, so it gets
        # a key of its own.
        lone = self._portal(main.next_portal_number())
        self.assertTrue(self._recognise(lone))          # the pair the lone one needed
        self.assertTrue(self._recognise(lone))          # ...and one too many

        copies = self._portal_copies(lone)
        self.assertEqual(len(copies), 2)
        keyed = [item for item in copies
                 if item.portal_number == lone.portal_number]
        self.assertEqual(len(keyed), 1)                 # exactly one partner shares it
        fresh = [item for item in copies
                 if item.portal_number != lone.portal_number]
        self.assertEqual(len(fresh), 1)
        self.assertNotEqual(fresh[0].portal_number, lone.portal_number)

    def test_duplicating_a_placed_portal_reads_the_board_too(self):
        # A placed block and the item it was built from are one existence (see
        # Game._place_block_at), so the item is not mistaken for a second portal
        # on the key — and a real partner on the board is.
        number = main.next_portal_number()
        lone = self._portal(number)
        self.game.grid[(6, 6)] = main.Block(6, 6, shape=main.Shape.RECT,
                                            scorer=main.Scorer.CHIPS_ADD,
                                            effects=[main.Effect.PORTAL],
                                            portal_number=number)
        placed = self.game.grid[(6, 6)]
        lone.placed_cell = (6, 6)
        placed.source_item = lone

        self.assertTrue(self._recognise(placed))
        self.assertEqual(self._portal_copies(lone)[0].portal_number, number)

        # A different portal already on that key: the next copy needs its own.
        self.game.grid[(7, 6)] = main.Block(7, 6, shape=main.Shape.RECT,
                                            scorer=main.Scorer.CHIPS_ADD,
                                            effects=[main.Effect.PORTAL],
                                            portal_number=number)
        self.assertTrue(self._recognise(lone))
        numbers = [item.portal_number for item in self._portal_copies(lone)]
        self.assertIn(number, numbers)                  # the first copy kept it
        self.assertEqual(len([n for n in numbers if n != number]), 1)

    def test_duplicating_a_placed_portal_reads_the_board_too(self):
        # A placed block and the item it was built from are one existence (see
        # Game._place_block_at), so the item is not mistaken for a second portal
        # on the key — and a real partner on the board is.
        number = main.next_portal_number()
        lone = self._portal(number)
        self.game.grid[(6, 6)] = main.Block(6, 6, shape=main.Shape.RECT,
                                            scorer=main.Scorer.CHIPS_ADD,
                                            effects=[main.Effect.PORTAL],
                                            portal_number=number)
        placed = self.game.grid[(6, 6)]
        lone.placed_cell = (6, 6)
        placed.source_item = lone

        self.assertTrue(self._recognise(placed))
        self.assertEqual(self._portal_copies(placed)[0].portal_number, number)

        # A different portal already on that key: the next copy needs its own.
        self.game.grid[(7, 6)] = main.Block(7, 6, shape=main.Shape.RECT,
                                            scorer=main.Scorer.CHIPS_ADD,
                                            effects=[main.Effect.PORTAL],
                                            portal_number=number)
        self.assertTrue(self._recognise(lone))
        numbers = [item.portal_number for item in self._portal_copies(lone)]
        self.assertIn(number, numbers)                  # the first copy kept it
        self.assertEqual(len([n for n in numbers if n != number]), 1)

    def test_duplicating_a_block_that_is_not_a_portal_keeps_no_key(self):
        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.CHIPS_ADD, 10, 30, "Rect")
        self.game.toolbox.add(item)
        before = list(self.game.toolbox.items)

        self.assertTrue(self._recognise(item))

        copies = [other for other in self.game.toolbox.items
                  if all(other is not old for old in before)]
        self.assertEqual(len(copies), 1)
        self.assertEqual(getattr(copies[0], "portal_number", 0), 0)


    def test_apply_action_requires_subject(self):
        action = main.ActionItem(main.Action.DEATH, 60)
        self.game.actions.append(action)
        self.game.selected_action = action
        self.game.selected_action_subject = None
        self.assertFalse(self.game._apply_action())
        self.assertIn(action, self.game.actions)  # not consumed without a target


    # --- Cleansweep: an action that spends the purse on cards -------------

    def test_cleansweep_data_lives_in_components(self):
        self.assertEqual(main.Action.name(main.Action.CLEANSWEEP), "Cleansweep")
        self.assertGreater(main.Action.PRICES[main.Action.CLEANSWEEP], 0)
        self.assertIn("empty unlocked board square",
                      main.Action.description(main.Action.CLEANSWEEP, 1))
        self.assertIn("cash", main.Action.description(main.Action.CLEANSWEEP, 1))
        # v2 does the same sweep without the cost.
        self.assertIn("without spending your cash",
                      main.Action.description(main.Action.CLEANSWEEP, 2))
        # It acts on the player, not on a piece, so it needs no target — and so
        # do the later actions, which act on the board, the shop, the resource
        # banks, the run itself, the deck and the level's structures.
        for action in main.Action.NO_TARGET:
            self.assertFalse(main.Action.needs_target(action),
                             main.Action.name(action))
        self.assertEqual(set(main.Action.NO_TARGET),
                         {main.Action.CLEANSWEEP, main.Action.EXPANSION,
                          main.Action.BRAINSTORM, main.Action.MASS_PRODUCTION,
                          main.Action.GRACE, main.Action.INACTION,
                          main.Action.FORESIGHT, main.Action.LANTERN,
                          main.Action.EYEBALL, main.Action.DEEP_POCKETS,
                         main.Action.NASTY_COCKTAIL, main.Action.HORSESHOE,
                         main.Action.FLOOR_PLANS,
                         main.Action.JUG_OF_INFINITE_LIQUIDS})
        for action in main.Action.ORDER:
            if action not in main.Action.NO_TARGET:
                self.assertTrue(main.Action.needs_target(action),
                                main.Action.name(action))


    def _sweep_board(self):
        """A small unlocked board: the START block and 8 empty squares."""
        self.game.grid.clear()
        self.game.toolbox.items.clear()
        self.game.toolbox.stash.clear()
        self.game.cards.clear()
        self.game.actions.clear()
        self.game.shop.items.clear()
        self.game.unlocked_cells = {(x, y) for x in range(3) for y in range(3)}
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        return 8

    def test_cleansweep_spends_the_cash_to_fill_every_empty_square(self):
        # User request: "make the 'cleansweep' tool, instead of creating 5 cards,
        # fill every empty unlocked board square with a random card (item with
        # the unplayable keyword)." A Cleansweep is paid for with the whole
        # purse, and every empty unlocked square gets one card — each of them an
        # unplayable card item. Its own cards are drawn without repeats (see
        # _draw_random_card_value), even though duplicates are allowed everywhere
        # else since the one-copy rule was removed (user request: "remove the
        # one-copy rule").
        empty = self._sweep_board()
        self.game.cash = 250
        action = main.ActionItem(main.Action.CLEANSWEEP, 36)
        self.game.actions.append(action)
        self.game.selected_action = action
        self.assertIsNone(self.game.selected_action_subject)

        self.assertTrue(self.game._apply_action())

        self.assertEqual(self.game.cash, 0)
        self.assertEqual(len(self.game.cards), empty)
        cells = {self.game.item_cell(card) for card in self.game.cards}
        self.assertEqual(cells,
                         set(self.game.unlocked_cells) - {(0, 0)})
        for card in self.game.cards:
            self.assertEqual(getattr(card, "kind", None), "card")
            self.assertTrue(main.Card.name(card.value))
            self.assertIn(main.Keyword.UNPLAYABLE, main.Keyword.of(card))
        drawn = [card.value for card in self.game.cards]
        self.assertEqual(len(set(drawn)), len(drawn))  # one sweep: all different
        self.assertIn("$250", self.game.shop_message)
        self.assertNotIn(action, self.game.actions)  # consumed
        self.assertIsNone(self.game.selected_action)


    def test_v2_cleansweep_fills_the_squares_without_spending_the_cash(self):
        empty = self._sweep_board()
        self.game.cash = 250
        action = main.ActionItem(main.Action.CLEANSWEEP, 36, version=2)
        self.game.actions.append(action)
        self.game.selected_action = action

        self.assertTrue(self.game._apply_action())

        self.assertEqual(self.game.cash, 250)
        self.assertEqual(len(self.game.cards), empty)
        self.assertNotIn("$", self.game.shop_message)


    def test_cleansweep_refuses_when_no_square_is_empty(self):
        self._sweep_board()
        self.game.unlocked_cells = {(0, 0)}
        self.game.cash = 250
        action = main.ActionItem(main.Action.CLEANSWEEP, 36)
        self.game.actions.append(action)
        self.game.selected_action = action

        self.assertFalse(self.game._apply_action())

        self.assertEqual(self.game.cash, 250)   # nothing was spent
        self.assertEqual(self.game.cards, [])
        self.assertIn("No empty unlocked board square", self.game.shop_message)
        self.assertIn(action, self.game.actions)


    def test_cleansweep_says_it_needs_no_target(self):
        # Selecting an action and the info-box hint both tell the player what
        # to do next: a targeted action asks for a target, Cleansweep doesn't.
        cleansweep = main.ActionItem(main.Action.CLEANSWEEP, 36)
        death = main.ActionItem(main.Action.DEATH, 24)
        self.game.actions.append(cleansweep)

        self.game._select_action(cleansweep)
        self.assertIn("press S to use", self.game.shop_message)
        self.assertIn("no target", self.game._action_hint(cleansweep, "board"))

        self.game._select_action(death)
        self.assertIn("click a target block/card", self.game.shop_message)
        self.assertIn("Click a target", self.game._action_hint(death, "board"))


    def _use_action(self, value, version=1):
        """Select and fire an action the way the S key does; returns (ok, item)."""
        item = main.ActionItem(value, main.Action.PRICES[value], version=version)
        self.game.actions.append(item)
        self.game.selected_action = item
        return self.game._apply_action(), item

    def _reroll_cards(self):
        """The Reroll cards the player is holding (see _spawn_reroll_cards)."""
        return [item for item in self.game.actions
                if getattr(item, "value", None) == main.Action.REROLL]

    def test_expansion_hands_over_four_board_units(self):
        # User request: "make all items that unlock random board squares give
        # board squares instead, unless otherwise stated." A v1 hands over 4
        # Board Units — the player picks the squares they open (see
        # _grant_board_units) — and unlocks nothing itself.
        self.game._reset_board_to_start()
        before_squares = len(self.game.unlocked_cells)
        before_units = self.game.board_units
        applied, item = self._use_action(main.Action.EXPANSION)
        self.assertTrue(applied)
        self.assertEqual(self.game.board_units, before_units + main.EXPANSION_SQUARES)
        self.assertEqual(len(self.game.unlocked_cells), before_squares,
                         "the action picked squares itself")
        self.assertNotIn(item, self.game.actions)      # the action is spent
        self.assertIn("Board Unit", self.game.shop_message)

    def test_a_board_unit_opens_the_square_the_player_picks(self):
        # ...and the unit the action handed over does what the button's does.
        self.game._reset_board_to_start()
        applied, _item = self._use_action(main.Action.EXPANSION)
        self.assertTrue(applied)
        locked = self.game._locked_adjacent_cells()[0]
        self.game.board_units -= 1
        self.assertTrue(self.game._unlock_cell(*locked))
        self.assertIn(locked, self.game.unlocked_cells)

    def test_v2_expansion_unlocks_the_whole_board(self):
        # The UPGRADE is the "otherwise stated" exception: it says it unlocks
        # the whole board, so it does.
        self.game._reset_board_to_start()
        applied, _item = self._use_action(main.Action.EXPANSION, version=2)
        self.assertTrue(applied)
        self.assertEqual(len(self.game.unlocked_cells),
                         main.GRID_WIDTH * main.GRID_HEIGHT)
        self.assertFalse(self.game.board_locked())
        self.assertIn("whole board", self.game.shop_message)

    def test_expansion_is_refused_and_kept_on_a_full_board(self):
        # The harness game's board starts fully unlocked: there is nothing to
        # unlock, so the action is not spent.
        self.assertEqual(len(self.game.unlocked_cells),
                         main.GRID_WIDTH * main.GRID_HEIGHT)
        applied, item = self._use_action(main.Action.EXPANSION)
        self.assertFalse(applied)
        self.assertIn(item, self.game.actions)
        self.assertIn("already fully unlocked", self.game.shop_message)

    def test_brainstorm_deals_reroll_cards(self):
        # User request: "make all reroll mechanics spawn this card on the board
        # when triggered." Brainstorm used to bank free shop rerolls, which the
        # shelf's rework left nothing to spend; what it does now is deal the
        # card that IS a reroll (see Game._spawn_reroll_cards).
        self.assertEqual(self._reroll_cards(), [])
        applied, _item = self._use_action(main.Action.BRAINSTORM)
        self.assertTrue(applied)
        cards = self._reroll_cards()
        self.assertEqual(len(cards), main.BRAINSTORM_REROLLS)
        for card in cards:
            self.assertIsNotNone(self.game.item_cell(card),
                                 "a dealt card did not land on the board")
            self.assertEqual(card.value, main.Action.REROLL)
        # They are BOUGHT, not earned by the run, so they are not in the ledger
        # a retry takes back (see reroll_cards_run_gain).
        self.assertEqual(self.game.reroll_cards_run_gain, [])

    def test_v2_brainstorm_deals_four_reroll_cards(self):
        applied, _item = self._use_action(main.Action.BRAINSTORM, version=2)
        self.assertTrue(applied)
        self.assertEqual(len(self._reroll_cards()),
                         main.BRAINSTORM_REROLLS_V2)

    def test_mass_production_triples_this_runs_resource_points(self):
        applied, _item = self._use_action(main.Action.MASS_PRODUCTION)
        self.assertTrue(applied)
        self.assertEqual(self.game.resource_point_multiplier(),
                         main.MASS_PRODUCTION_RUN_FACTOR)
        self.game._add_resource_points(main.Scorer.SHREDS, 0.25)
        self.assertAlmostEqual(self.game.shred_run_gain,
                               0.25 * main.MASS_PRODUCTION_RUN_FACTOR)
        # The points bank when the run ends, and the run's factor is spent with
        # them (the fraction stays under the conversion threshold of 1).
        self.game._commit_resource_points()
        self.assertAlmostEqual(self.game.shred_points, 0.75)
        self.assertEqual(self.game.resource_gain_mult, 1.0)
        self.game._add_resource_points(main.Scorer.SHREDS, 0.25)
        self.assertAlmostEqual(self.game.shred_run_gain, 0.25)

    def test_v2_mass_production_doubles_every_point_for_good(self):
        applied, _item = self._use_action(main.Action.MASS_PRODUCTION, version=2)
        self.assertTrue(applied)
        self.assertEqual(self.game.resource_gain_bonus,
                         main.MASS_PRODUCTION_FOREVER_FACTOR)
        # Three runs of fractional triggers, each below the conversion point,
        # all banked at twice their worth. A second copy cannot compound it.
        for _ in range(3):
            self.game._add_resource_points(main.Scorer.RUBBLE, 0.1)
            self.game._commit_resource_points()
        self.assertAlmostEqual(
            self.game.rubble_points,
            3 * 0.1 * main.MASS_PRODUCTION_FOREVER_FACTOR)
        self.assertEqual(self.game.resource_gain_mult, 1.0)
        self._use_action(main.Action.MASS_PRODUCTION, version=2)
        self.assertEqual(self.game.resource_gain_bonus,
                         main.MASS_PRODUCTION_FOREVER_FACTOR)

    def test_grace_adds_one_xmult_to_the_run(self):
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        applied, _item = self._use_action(main.Action.GRACE)
        self.assertTrue(applied)
        self.assertEqual(self.game.run_xmult_bonus, main.GRACE_RUN_XMULT)
        # The run's bank carries it from its first frame — including after a
        # restart or a re-set-up of the same run.
        self.game.reset_run(False)
        self.assertEqual(self.game.run_xmult_pending,
                         1.0 + main.GRACE_RUN_XMULT)
        # It is a whole +1 xMult on top of whatever the run banks, and it lands
        # with the rest of the run's xMult as the run settles.
        self.game._apply_xmult(3.0)
        self.game.score_mult = 10
        self.game._flush_run_xmult()
        self.assertEqual(self.game.score_mult, 10 * 3.0 * 2.0)
        # The bonus belonged to that run: the next one starts without it.
        self._complete_run(1000000)
        self.game._continue_run()
        self.assertEqual(self.game.run_xmult_bonus, 0.0)
        self.game.reset_run(False)
        self.assertEqual(self.game.run_xmult_pending, 1.0)

    def test_v2_grace_drops_the_runs_required_score_to_zero(self):
        self.game.required_score = 1000
        applied, _item = self._use_action(main.Action.GRACE, version=2)
        self.assertTrue(applied)
        self.assertEqual(self.game.required_score, 0)
        # A run that scores nothing at all is still cleared (score >= 0), so
        # the run is free but counts as met.
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self._complete_run(0)
        self.assertTrue(self.game.run_cleared)
        self.assertTrue(self.game.run_results[-1])

    def test_actions_appear_in_collection_entries(self):
        entries = self.game._collection_entries()
        actions = [e for e in entries if e[0] == "action"]
        self.assertEqual(len(actions), len(main.Action.ORDER))
        for kind, value, name, desc, has_icon, discovered in actions:
            self.assertIn(value, main.Action.ORDER)
            self.assertEqual(name, "???")
            self.assertEqual(desc, "???")
            self.assertTrue(has_icon)
            self.assertFalse(discovered)


    def test_anointment_rolls_a_magnitude_for_each_new_effect(self):
        random.seed(99)
        action = main.ActionItem(main.Action.ANOINTMENT, 32)
        scalable = []
        # Anointment hands out random effects, so bless several blocks to be
        # sure some of them are scaleable ones.
        for i in range(8):
            block = main.BlockItem(0, i, main.Shape.RECT, main.Effect.NONE,
                                   main.Scorer.CHIPS_ADD, 30, 20, "Rect +Chips",
                                   effects=[])
            self.game.toolbox.items.append(block)
            self.game._action_anointment(action, block)
            scalable += [e for e in block.effects if e in main.Effect.MAGNITUDE]

        self.assertTrue(scalable)
        for block in [i for i in self.game.toolbox.items
                      if getattr(i, "effects", None) is not None]:
            for e in block.effects:
                if e not in main.Effect.MAGNITUDE:
                    self.assertNotIn(e, block.effect_amounts)
                    continue
                # Each blessed effect carries its own rolled magnitude.
                magnitude = block.effect_amounts[e]
                average = main.Effect.MAGNITUDE[e]
                self.assertRolledMagnitude(magnitude, average)


    def test_no_1000_handed_means_no_free_action_after_a_run(self):
        self.game.actions.clear()
        self.game.run_complete = True
        self.game.awaiting_after_run = True

        self.game._continue_run()

        self.assertEqual(self.game.actions, [])


    # --- Deja Vu: an action that grants trigger-limit upgrades ------------

    def test_deja_vu_gives_a_block_one_extra_trigger(self):
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 30, 50, "Rect +Chips")
        self.game.toolbox.add(block)
        action = main.ActionItem(main.Action.DEJA_VU, 56)

        self.assertTrue(self.game._action_deja_vu(action, block))

        self.assertEqual(block.trigger_limit, 2)
        # The action is free once bought: no cash is tracked as refundable.
        self.assertEqual(block.trigger_paid, 0)


    def test_v2_deja_vu_gives_a_hundred_triggers(self):
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 30, 50, "Rect +Chips")
        self.game.toolbox.add(block)
        action = main.ActionItem(main.Action.DEJA_VU, 56, version=2)

        self.assertTrue(self.game._action_deja_vu(action, block))

        self.assertEqual(block.trigger_limit, 101)


    def test_deja_vu_revives_a_spent_block_on_the_board(self):
        placed = main.Block(3, 3, scorer=main.Scorer.CHIPS_ADD)
        self.game.grid[(3, 3)] = placed
        placed.triggers_left = 0
        action = main.ActionItem(main.Action.DEJA_VU, 56)

        self.assertTrue(self.game._action_deja_vu(action, placed))

        self.assertEqual(placed.trigger_limit, 2)
        self.assertEqual(placed.triggers_left, 1)  # usable again this run


    def test_deja_vu_upgrades_both_halves_of_a_portal_pair(self):
        number = main.next_portal_number()
        placed = main.Block(3, 3, scorer=main.Scorer.CHIPS_ADD, portal_number=number,
                            effects=[main.Effect.PORTAL])
        partner = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                                 main.Scorer.CHIPS_ADD, 30, 50, "Rect +Chips",
                                 portal_number=number, effects=[main.Effect.PORTAL])
        self.game.grid[(3, 3)] = placed
        self.game.toolbox.add(partner)
        action = main.ActionItem(main.Action.DEJA_VU, 56)

        self.assertTrue(self.game._action_deja_vu(action, placed))

        self.assertEqual(placed.trigger_limit, 2)
        self.assertEqual(partner.trigger_limit, 2)


    def test_deja_vu_refuses_blocks_that_never_spend_a_trigger(self):
        action = main.ActionItem(main.Action.DEJA_VU, 56)
        start = main.Block(3, 3, scorer=main.Scorer.START)
        self.game.grid[(3, 3)] = start
        plain = main.Block(4, 3, scorer=main.Scorer.NONE)
        self.game.grid[(4, 3)] = plain
        card = main.CardItem(main.Card.GARDEN, 36)

        self.assertFalse(self.game._action_deja_vu(action, start))
        self.assertFalse(self.game._action_deja_vu(action, plain))
        self.assertFalse(self.game._action_deja_vu(action, card))

        self.assertEqual(start.trigger_limit, 1)
        self.assertEqual(plain.trigger_limit, 1)


    def test_applying_deja_vu_consumes_the_action(self):
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 30, 50, "Rect +Chips")
        self.game.toolbox.add(block)
        action = main.ActionItem(main.Action.DEJA_VU, 56)
        self.game.actions.append(action)
        self.game.selection.append(block)
        self.game.selected_action = action
        self.game.selected_action_subject = block
        self.game.cash = 100

        self.assertTrue(self.game._apply_action())

        self.assertEqual(block.trigger_limit, 2)
        self.assertNotIn(action, self.game.actions)
        self.assertEqual(self.game.cash, 100)  # the action was already bought


    def test_anointment_never_hands_out_a_lone_portal(self):
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 30, 20, "b", effects=[])
        self.game.toolbox.add(block)
        for _ in range(40):
            for effect in self.game._random_new_effects(block, 2):
                self.assertNotEqual(effect, main.Effect.PORTAL)


    def test_anointment_v2_blesses_every_block_on_the_board_and_in_the_inventory(self):
        board = main.Block(2, 2, shape=main.Shape.RECT, scorer=main.Scorer.MULT_ADD,
                           effects=[])
        self.game.grid[(2, 2)] = board
        owned = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CASH, 15, 20, "b", effects=[])
        self.game.toolbox.add(owned)
        action = main.ActionItem(main.Action.ANOINTMENT, 32, version=2)

        self.assertTrue(self.game._action_anointment(action, owned))

        self.assertEqual(len(board.effects), 1)
        self.assertEqual(len(owned.effects), 1)


    # --- Strength: scorer amounts -----------------------------------------

    def test_strength_raises_whole_amounts_by_half_and_then_triples(self):
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 30, 20, "b", effects=[])
        self.game.toolbox.add(block)

        self.assertTrue(self.game._action_strength(
            main.ActionItem(main.Action.STRENGTH, 28), block))
        self.assertEqual(block.scorer_amount, 45)  # +50%

        self.assertTrue(self.game._action_strength(
            main.ActionItem(main.Action.STRENGTH, 28, version=2), block))
        self.assertEqual(block.scorer_amount, 135)  # tripled


    def test_strength_keeps_fractional_amounts_fractional(self):
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.MULT_MUL, 1.5, 20, "b", effects=[])
        self.game.toolbox.add(block)

        self.game._action_strength(main.ActionItem(main.Action.STRENGTH, 28), block)

        self.assertAlmostEqual(block.scorer_amount, 2.25)


    def test_strength_refuses_blocks_with_nothing_to_strengthen(self):
        action = main.ActionItem(main.Action.STRENGTH, 28)
        plain = main.Block(3, 3, scorer=main.Scorer.NONE)
        start = main.Block(4, 3, scorer=main.Scorer.START)
        self.game.grid[(3, 3)] = plain
        self.game.grid[(4, 3)] = start

        self.assertFalse(self.game._action_strength(action, plain))
        self.assertFalse(self.game._action_strength(action, start))
        self.assertFalse(self.game._action_strength(
            action, main.CardItem(main.Card.GARDEN, 36)))
        self.assertEqual(start.scorer_amount, 0)


class LanternTests(GameTestCase):
    """The Lantern: draw its own magnitude in items, then discard itself.

    User request: "add an item, 'lantern': 0 targets, draw 2 items and discard
    this card", and "make sure ALL numbers are encoded as magnitudes: using a
    golem on 2 lanterns should create a new lantern that draws 4 items". So the
    draw count is the item's own amount (MAGNITUDES.ACTIONS), never a constant
    in the handler.
    """

    def _deck(self, count=6):
        """Put ``count`` loose components in the deck (items off the board)."""
        for _ in range(count):
            shape = main.Component.shape_component(main.Shape.SLOPE)
            self.game.toolbox.add(shape)
            self.game._to_deck(shape)
        return len(self.game.deck_items())

    def _lantern(self, amount=None):
        lantern = main.ActionItem(main.Action.LANTERN,
                                  main.Action.PRICES[main.Action.LANTERN],
                                  amount=amount)
        self.game._adopt_action(lantern)
        self.game.selected_action = lantern
        return lantern

    def _use(self, lantern):
        self.game.selected_action = lantern
        return self.game._apply_action()

    def test_the_lantern_carries_its_draw_count_as_a_magnitude(self):
        self.assertEqual(main.Action.MAGNITUDE[main.Action.LANTERN],
                         main.MAGNITUDES.LANTERN_DRAWS)
        # A fresh Lantern is created already holding that magnitude...
        self.assertEqual(self._lantern().amount,
                         main.MAGNITUDES.LANTERN_DRAWS)
        # ...and states it, so the sidebar cannot drift from what it does.
        self.assertIn(f"{main.MAGNITUDES.LANTERN_DRAWS:g} items",
                      main.Action.description(main.Action.LANTERN))

    def test_the_lantern_draws_its_magnitude_and_discards_itself(self):
        deck = self._deck()
        lantern = self._lantern()

        self.assertTrue(self._use(lantern))

        self.assertEqual(len(self.game.deck_items()),
                         deck - main.MAGNITUDES.LANTERN_DRAWS)
        self.assertFalse(self.game.owns_item(lantern))
        self.assertEqual(self.game.discarded_items_run, 1)
        self.assertIn("drew", self.game.shop_message)

    def test_a_merged_lantern_draws_four_items(self):
        # The golem's answer (see tests/test_structures.py): the magnitude IS
        # the draw count, so 4 draws 4.
        deck = self._deck(10)
        lantern = self._lantern(amount=main.MAGNITUDES.LANTERN_DRAWS * 2)

        self.assertTrue(self._use(lantern))

        self.assertEqual(len(self.game.deck_items()), deck - 4)

    def test_the_lantern_needs_something_to_draw(self):
        self.assertEqual(self.game.deck_items(), [])
        lantern = self._lantern()

        self.assertFalse(self._use(lantern))

        self.assertTrue(self.game.owns_item(lantern))
        self.assertEqual(self.game.discarded_items_run, 0)
        self.assertIn("deck", self.game.shop_message)

    def test_the_lantern_draws_onto_its_own_square(self):
        self._deck()
        lantern = self._lantern()
        home = self.game.item_cell(lantern)
        self.assertIsNotNone(home)

        self.assertTrue(self._use(lantern))

        # The first item drawn takes the square the Lantern burned out on, so
        # the draw appears where the light was.
        drawn = self.game.item_at_cell(home)
        self.assertIsNotNone(drawn)
        self.assertIn(drawn, self.game.owned_items())

    def test_an_upgraded_lantern_draws_twice_as_many(self):
        deck = self._deck(10)
        lantern = self._lantern()
        self.game.cash = 1000
        self.game.selected_action = lantern
        self.game._upgrade_action()

        self.assertEqual(lantern.version, 2)
        self.assertEqual(lantern.amount, main.MAGNITUDES.LANTERN_DRAWS * 2)

        self.assertTrue(self._use(lantern))
        self.assertEqual(len(self.game.deck_items()), deck - lantern.amount)


class InactionTests(GameTestCase):
    """The Inaction action: it does nothing, and two of them buy a point of energy."""

    def _use(self, version=1):
        """Select a fresh Inaction and use it; return whether it applied."""
        action = main.ActionItem(main.Action.INACTION, 24, version=version)
        self.game.actions.append(action)
        self.game.selected_action = action
        return self.game._apply_action()

    def test_the_action_data(self):
        self.assertEqual(main.Action.name(main.Action.INACTION), "Inaction")
        # The description is the joke, word for word, plus what it pays.
        self.assertEqual(main.Action.description(main.Action.INACTION, 1),
                         "...does nothing? Two of them buy a point of run energy.")
        self.assertEqual(main.Action.PRICES[main.Action.INACTION], 24)
        self.assertIn(main.Action.INACTION, main.Action.ORDER)
        # User request: "after using 2 of the 'inaction' card, make the player
        # gain 1 max energy."
        self.assertEqual(main.INACTION_USES_PER_ENERGY, 2)
        self.assertEqual(main.MAGNITUDES.INACTION_ENERGY, 1)
        # It acts on the player, not on a piece: selecting it and pressing S
        # uses it, with no target to pick (see Action.NO_TARGET).
        self.assertFalse(main.Action.needs_target(main.Action.INACTION))
        self.game.actions.append(main.ActionItem(main.Action.INACTION, 24))
        self.game._select_action(self.game.actions[-1])
        self.assertIn("press S", self.game.shop_message)

    def test_two_uses_buy_a_point_of_run_energy(self):
        base = self.game.max_energy
        # The first use is a step toward the second, not half a point.
        self.assertTrue(self._use())
        self.assertEqual(self.game.inaction_used, 1)
        self.assertEqual(self.game.max_energy, base)
        self.assertIn("1 more for a point of energy", self.game.shop_message)
        self.assertTrue(self._use())
        self.assertEqual(self.game.inaction_used, 2)
        self.assertEqual(self.game.max_energy, base + 1)
        self.assertIn("energy a run now", self.game.shop_message)
        # It keeps counting: two more uses is another point, and a run started
        # after them is given the bigger budget.
        self.assertTrue(self._use())
        self.assertTrue(self._use())
        self.assertEqual(self.game.max_energy, base + 2)
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.assertTrue(self.game.reset_run(False))
        self.assertEqual(self.game.energy, base + 2)

    def test_each_use_is_consumed_like_any_other_action(self):
        action = main.ActionItem(main.Action.INACTION, 24)
        self.game.actions.append(action)
        self.game.selected_action = action

        self.assertTrue(self.game._apply_action())

        self.assertNotIn(action, self.game.actions)
        self.assertIsNone(self.game.selected_action)

    def test_a_v2_inaction_buys_the_point_on_the_spot(self):
        # The v2 pays the second use itself: one use, one point of energy.
        base = self.game.max_energy
        self.assertTrue(self._use(version=2))
        self.assertEqual(self.game.max_energy, base + 1)
        self.assertEqual(self.game.inaction_used, main.INACTION_USES_PER_ENERGY)
        self.assertIn("bought a point of energy", self.game.shop_message)
        # The v1 counter still works alongside it: two more uses, one more point.
        self.assertTrue(self._use())
        self.assertTrue(self._use())
        self.assertEqual(self.game.max_energy, base + 2)
        self.assertIn("buys the point of energy on the spot",
                      main.Action.description(main.Action.INACTION, 2))

    def test_the_point_is_never_refused_for_want_of_panel_room(self):
        # The energy is the player's, not a slot in a panel: the use that
        # completes the point always lands.
        base = self.game.max_energy
        for _ in range(main.INACTION_USES_PER_ENERGY - 1):
            self.assertTrue(self._use())
        self.assertTrue(self._use())
        self.assertEqual(self.game.inaction_used, main.INACTION_USES_PER_ENERGY)
        self.assertEqual(self.game.max_energy, base + 1)

    def test_inaction_and_a_battery_both_count_toward_the_budget(self):
        self.game.cards.append(main.CardItem(main.Card.BATTERY, 60))
        self._seat_cards()
        base = main.MAX_ENERGY + main.MAGNITUDES.BATTERY_ENERGY
        self.assertEqual(self.game.max_energy, base)
        for _ in range(main.INACTION_USES_PER_ENERGY):
            self.assertTrue(self._use())
        self.assertEqual(self.game.max_energy,
                         base + main.MAGNITUDES.INACTION_ENERGY)


class ForesightTests(GameTestCase):
    """The Foresight action: one more item drawn every run, for good."""

    def _use(self, version=1):
        action = main.ActionItem(main.Action.FORESIGHT, 90, version=version)
        self.game.actions.append(action)
        self.game.selected_action = action
        return self.game._apply_action()

    def test_the_action_data(self):
        self.assertEqual(main.Action.name(main.Action.FORESIGHT), "Foresight")
        self.assertIn(main.Action.FORESIGHT, main.Action.ORDER)
        # Relatively expensive: the dearest action in the catalogue.
        others = [main.Action.PRICES[v] for v in main.Action.ORDER
                  if v != main.Action.FORESIGHT]
        self.assertEqual(main.Action.PRICES[main.Action.FORESIGHT], 90)
        self.assertGreater(main.Action.PRICES[main.Action.FORESIGHT], max(others))
        self.assertFalse(main.Action.needs_target(main.Action.FORESIGHT))
        # User request: "after using the card 'foresight', make the player draw 1
        # extra item each run."
        self.assertEqual(main.FORESIGHT_EXTRA_DRAWS, 1)
        self.assertIn("1 extra item every run",
                      main.Action.description(main.Action.FORESIGHT, 1))

    def test_it_permanently_widens_every_runs_draw(self):
        self.assertEqual(self.game.hand_size, main.HAND_SIZE)

        self.assertTrue(self._use())

        self.assertEqual(self.game.foresight_draws, 1)
        self.assertEqual(self.game.hand_size, main.HAND_SIZE + 1)
        self.assertIn("every run's draw", self.game.shop_message)
        # ...and a run's hand really is one item wider: deal from a deck with
        # items to spare and the draw comes out at HAND_SIZE + 1.
        for _ in range(main.HAND_SIZE + 2):
            item = main.CardItem(main.Card.GARDEN, 36)
            self.game.toolbox.add(item)
            self.game._to_deck(item)
        self.assertEqual(len(self.game.draw_deck_hand()), main.HAND_SIZE + 1)

    def test_a_v2_foresight_draws_two_extra(self):
        self.assertTrue(self._use(version=2))

        self.assertEqual(self.game.foresight_draws, 2)
        self.assertEqual(self.game.hand_size, main.HAND_SIZE + 2)
        self.assertIn("2 extra", main.Action.description(main.Action.FORESIGHT, 2))

    def test_the_wider_draw_survives_a_save(self):
        self.assertTrue(self._use())
        path = self._save_round_trip()
        self.assertEqual(path.foresight_draws, 1)
        self.assertEqual(path.hand_size, main.HAND_SIZE + 1)

    def _save_round_trip(self):
        """Save the game to slot 1 and load it into a fresh Game."""
        self.game.save_slot = 1
        save_system.save_game(self.game)
        fresh = main.Game()
        save_system.load_slot(fresh, 1)
        return fresh

    def test_it_is_never_refused_for_want_of_room(self):
        # Cards and actions lie on the board and neither area is capped (see
        # Game.max_actions), so a Foresight owned beside a crowd of actions
        # always lands.
        self.assertEqual(self.game.max_actions, main.SLOTS_UNLIMITED)
        self.game.actions = [main.ActionItem(main.Action.DEATH, 48)
                             for _ in range(4)]
        action = main.ActionItem(main.Action.FORESIGHT, 90)
        self.game.actions.append(action)
        self.game.selected_action = action
        self.assertTrue(self.game._apply_action())

        self.assertEqual(self.game.hand_size, main.HAND_SIZE + 1)

class ToadJuiceTests(GameTestCase):
    """Toad juice: destroy one of the player's items, for 1 energy.

    User request: "add a card, 'toad juice': destroy selected item. costs 1
    energy". It is aimed at any of the player's items (see Action.ANY_TARGET,
    like Recycling), and what it destroys leaves through the ordinary discard
    door (see Game._discard_item).
    """

    def _use(self, subject, version=1):
        """Select and fire a Toad juice the way the S key does."""
        action = main.ActionItem(main.Action.TOAD_JUICE,
                                 main.Action.PRICES[main.Action.TOAD_JUICE],
                                 version=version)
        self.game.actions.append(action)
        self.game.selection.append(subject)
        self.game.selected_action = action
        self.game.selected_action_subject = subject
        return self.game._apply_action(), action

    def _placed_block(self):
        """One of the player's own blocks on the board, and its item."""
        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.CHIPS_ADD, 10, 20, "Rect +Chips")
        self.game.toolbox.add(item)
        self.game.ensure_board_cells()
        cell = self.game.item_cell(item)
        self.game._equip_block(item)
        self.assertTrue(self.game._place_block_at(*cell))
        return self.game.grid[cell], item, cell

    def test_the_card_is_one_energy_and_says_what_it_does(self):
        self.assertEqual(main.Action.name(main.Action.TOAD_JUICE),
                         "Toad juice")
        self.assertEqual(main.Action.energy(main.Action.TOAD_JUICE), 1)
        self.assertTrue(main.Action.needs_target(main.Action.TOAD_JUICE))
        self.assertTrue(main.Action.targets_anything(main.Action.TOAD_JUICE))
        for version in (1, 2):
            text = main.Action.description(main.Action.TOAD_JUICE, version)
            self.assertIn("estroy", text)
            self.assertIn("1 energy", text)

    def test_it_destroys_a_placed_block_and_the_item_behind_it(self):
        block, item, cell = self._placed_block()
        energy = self.game.energy
        discarded = self.game.discarded_items_run

        applied, action = self._use(block)

        self.assertTrue(applied)
        self.assertNotIn(cell, self.game.grid)
        self.assertFalse(self.game.owns_item(item))
        # The card is spent by its use — every used card is, unless it is
        # reusable (user request: "items that are not reusable should be
        # discarded after use").
        self.assertNotIn(action, self.game.actions)
        self.assertEqual(self.game.energy, energy - 1)   # 1 energy
        # Two discards: the block it destroyed and the card it spent.
        self.assertEqual(self.game.discarded_items_run, discarded + 2)
        self.assertIn("destroyed", self.game.shop_message)

    def test_a_card_with_no_upgrade_wears_no_version_ui(self):
        # User request: "only show the 'v1' UI on a card if that card can be
        # upgraded. otherwise, don't show it." Toad juice has one version, so its
        # card wears no tag, its info box says nothing about versions, the
        # UPGRADE button is not offered for it, and the upgrade itself is refused
        # without spending anything.
        toad = main.ActionItem(main.Action.TOAD_JUICE,
                               main.Action.PRICES[main.Action.TOAD_JUICE])
        death = main.ActionItem(main.Action.DEATH,
                                main.Action.PRICES[main.Action.DEATH])
        self.assertFalse(main.Action.can_upgrade(main.Action.TOAD_JUICE))
        self.assertTrue(main.Action.can_upgrade(main.Action.DEATH))

        rect = pygame.Rect(0, 0, main.GRID_SIZE, main.GRID_SIZE)
        tag = main.ui.action_version_tag_rect(rect)

        def tag_is_gold(item, version=1):
            """True when the card writes its gold version tag in the corner."""
            canvas = pygame.Surface((main.GRID_SIZE, main.GRID_SIZE),
                                    pygame.SRCALPHA)
            canvas.fill((0, 0, 0, 0))
            main.ui.draw_action(canvas, main.ActionItem(item.value, item.price,
                                                       version=version), rect)
            gold = (255, 215, 0)
            return any(canvas.get_at((x, y))[:3] == gold
                       for x in range(tag.left, tag.right)
                       for y in range(tag.top, tag.bottom))

        # Nothing is written in the corner of a card with no upgrade...
        self.assertFalse(tag_is_gold(toad))
        # ...while an upgradeable one still says which version it is.
        self.assertTrue(tag_is_gold(death))

        self.assertNotIn("Version", dict(self.game._describe_item(toad)))

        self.game.actions.append(toad)
        self.game.selected_action = toad
        self.game.cash = 1000
        self.game._upgrade_action()
        self.assertEqual(toad.version, 1)
        self.assertEqual(self.game.cash, 1000)
        self.assertIn("no upgrade", self.game.shop_message)

    def test_a_card_with_no_upgrade_is_never_rolled_as_v2(self):
        # A rolled v2 would be a version that changes nothing, so the windfall
        # skips the cards that only have one version.
        random.seed(99)
        rolls = {main.random_action_version(main.Action.TOAD_JUICE)
                 for _ in range(2000)}
        self.assertEqual(rolls, {1})
        self.assertIn(2, {main.random_action_version(main.Action.DEATH)
                          for _ in range(2000)})
        # ...and a v2 handed to one anyway (an old save) is clamped, so no tile
        # can wear a gold "v2" frame it could never have bought.
        self.assertEqual(main.ActionItem(main.Action.TOAD_JUICE, 24,
                                         version=2).version, 1)
        self.assertEqual(main.ActionItem(main.Action.DEATH, 24,
                                         version=2).version, 2)

    def test_the_upgrade_tile_is_drawn_only_when_it_would_buy_something(self):
        # User request: "some actions have a 'v2' ui that shows that they can be
        # upgraded to have more abilities. if they cannot be upgraded, then the
        # ui is lying. if so, remove that ui for that action." The tile and the
        # purchase ask the same question (Game.can_buy_action_upgrade), so a
        # v2 card, a single-version card and a packed-but-unspent action wear no
        # tile, while a v1 card that can be upgraded does.
        plain = main.ActionItem(main.Action.DEATH, 24)
        upgraded = main.ActionItem(main.Action.DEATH, 24, version=2)
        toad = main.ActionItem(main.Action.TOAD_JUICE, 24)
        for item in (plain, upgraded, toad):
            self.game._adopt_action(item)
        self.game.cash = 1000

        def tile(selected):
            self.game.selected_action = selected
            self.game.selected_toolbox_item = None
            self.game.draw()
            return pygame.image.tostring(
                self.game.screen.subsurface(main.ACTION_UPGRADE_RECT), "RGB")

        blank = tile(None)
        self.assertNotEqual(tile(plain), blank)     # a v1 gets the button
        self.assertEqual(tile(upgraded), blank)     # a v2 has nothing left
        self.assertEqual(tile(toad), blank)         # one version only
        # The same three answers from the predicate itself.
        self.assertTrue(self.game.can_buy_action_upgrade(plain))
        self.assertFalse(self.game.can_buy_action_upgrade(upgraded))
        self.assertFalse(self.game.can_buy_action_upgrade(toad))
        # An action that is not the player's yet (a shop offer) is not buyable
        # either.
        offer = main.ActionItem(main.Action.DEATH, 24)
        self.assertFalse(self.game.can_buy_action_upgrade(offer))

    def test_the_selection_prompt_names_a_version_only_when_there_is_one(self):
        # "(v1)" on a card with a single version is the same lie as a version
        # tag on it: it names a version the player can never leave.
        toad = main.ActionItem(main.Action.TOAD_JUICE, 24)
        self.game._adopt_action(toad)
        self.game._select_action(toad)
        self.assertNotIn("(v", self.game.shop_message)
        self.assertIn("Toad juice", self.game.shop_message)

        death = main.ActionItem(main.Action.DEATH, 24, version=2)
        self.game._adopt_action(death)
        self.game._select_action(death)
        self.assertIn("Death (v2)", self.game.shop_message)

    def test_it_destroys_a_card_out_of_the_hand(self):
        card = main.CardItem(main.Card.SHOWMAN, 48)
        self.game.cards.append(card)

        applied, _action = self._use(card)

        self.assertTrue(applied)
        self.assertNotIn(card, self.game.cards)

    def test_it_destroys_a_component_piece(self):
        piece = main.Component.effect_component(main.Effect.REPULSOR)
        self.game.toolbox.add(piece)
        self.game.ensure_board_cells()

        applied, _action = self._use(piece)

        self.assertTrue(applied)
        self.assertFalse(self.game.owns_item(piece))

    def test_it_refuses_the_levels_enemy_and_keeps_the_card(self):
        # The immunity is the same one every destroy door has (user request:
        # "they cannot be destroyed by cards that can destroy the player's own
        # items").
        enemy = main.Enemy(0, 0, main.EnemyType.SLIME)
        self.game.grid[(0, 0)] = enemy
        energy = self.game.energy

        applied, action = self._use(enemy)

        self.assertFalse(applied)
        self.assertIs(self.game.grid.get((0, 0)), enemy)
        self.assertIn(action, self.game.actions)
        self.assertEqual(self.game.energy, energy)

    def test_it_refuses_the_last_start_block(self):
        # Strip the game down to ONE Start block, so it is the player's last.
        self.game.grid = {cell: block for cell, block in self.game.grid.items()
                          if getattr(block, "scorer", None) != main.Scorer.START}
        self.game.toolbox.items = [
            item for item in self.game.toolbox.items
            if main.Scorer.START not in (getattr(item, "scorer", None),
                                         getattr(item, "value", None))]
        start = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.grid[(0, 0)] = start
        self.assertEqual(self.game._role_blocks_owned(main.Scorer.START), 1)

        applied, action = self._use(start)

        self.assertFalse(applied)
        self.assertIs(self.game.grid.get((0, 0)), start)
        self.assertIn(action, self.game.actions)

    def test_it_works_through_the_keys(self):
        # The real path: click the card, click what it should destroy, press S.
        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.CHIPS_ADD, 10, 20, "Rect +Chips")
        self.game.toolbox.add(item)
        self.game.ensure_board_cells()
        cell = self.game.item_cell(item)
        self.game._equip_block(item)
        self.assertTrue(self.game._place_block_at(*cell))
        block = self.game.grid[cell]
        action = main.ActionItem(main.Action.TOAD_JUICE,
                                 main.Action.PRICES[main.Action.TOAD_JUICE])
        self.game._adopt_action(action)

        self._click(self._item_pos(action))
        self._click(self._item_pos(block))
        self._press(main.pygame.K_s)

        self.assertNotIn(cell, self.game.grid)
        self.assertFalse(self.game.owns_item(item))
        # The use spends the card along with the block it destroyed.
        self.assertFalse(self.game.owns_item(action))
        self.assertEqual(self.game.energy, main.MAX_ENERGY - 1)

    def test_it_is_not_used_without_the_energy(self):
        block, _item, cell = self._placed_block()
        self.game.energy = 0

        applied, action = self._use(block)

        self.assertFalse(applied)
        self.assertIn(cell, self.game.grid)
        self.assertIn(action, self.game.actions)
        self.assertIn("energy", self.game.shop_message)
