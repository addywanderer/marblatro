"""The shop, prices, buying, selling, assembly and the economy.

Split out of the old tests/test_run_scoring.py; the shared Game, helpers and
imports live in tests/game_test_case.py.
"""

from tests.game_test_case import *


class ShopTests(GameTestCase):
    """The shop, prices, buying, selling, assembly and the economy."""


    def _reroll_cards(self):
        """The Reroll cards the player is holding (see _spawn_reroll_cards)."""
        return [item for item in self.game.actions
                if getattr(item, "value", None) == main.Action.REROLL]

    def _fresh_hit(self):
        """One Fresh block trigger on a live run."""
        self.game.run_active = True
        block = main.Block(0, 0, scorer=main.Scorer.FRESH)
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        return block


    def test_erasing_broken_fragile_block_refunds_original_shape(self):
        block = main.Block(2, 3, shape=main.Shape.RECT, effect=main.Effect.FRAGILE,
                           scorer=main.Scorer.NONE)
        block.shape = main.Shape.NONE
        block._fragile_shape = main.Shape.RECT
        self.game.grid[(2, 3)] = block

        self.game._erase_block_at(2, 3)

        refunded = self.game.toolbox.items[-1]
        self.assertEqual(refunded.shape, main.Shape.RECT)


    def test_handle_events_places_assembled_block_on_grid_from_mouse_position(self):
        # Assemble a block from assigned components, then place it via a click.
        shape_c = main.Component.shape_component(main.Shape.RECT, 0, "Rect")
        effect_c = main.Component.effect_component(main.Effect.BOUNCY, 0, "Bouncy")
        scorer_c = main.Component.scorer_component(main.Scorer.CHIPS_ADD, 10, 0, "+Chips")
        for component in (shape_c, effect_c, scorer_c):
            self.game.toolbox.add(component)
            self.game._use_component(component)
        self.game._assemble_block()
        self.assertTrue(self.game.has_selected)

        event = mock.Mock()
        event.type = main.pygame.MOUSEBUTTONDOWN
        event.button = 1

        with mock.patch("main.pygame.mouse.get_pos", return_value=self._grid_pos(2, 4)), \
             mock.patch("main.pygame.event.get", return_value=[event]):
            self.game.handle_events()

        self.assertIn((2, 4), self.game.grid)
        block = self.game.grid[(2, 4)]
        self.assertEqual(block.shape, main.Shape.RECT)
        self.assertEqual(block.effect, main.Effect.BOUNCY)
        self.assertEqual(block.scorer, main.Scorer.CHIPS_ADD)
        self.assertEqual(block.rect.x, main.MARBLE_BOX_COORDS[0] + 2 * main.GRID_SIZE)
        self.assertEqual(block.rect.y, main.MARBLE_BOX_COORDS[1] + 4 * main.GRID_SIZE)


    def test_cash_scorer_is_defined_and_shop_available(self):
        self.assertIn(main.Scorer.CASH, main.Scorer.ORDER)
        self.assertIn(main.Scorer.CASH, main.Scorer.SHOP_ORDER)
        self.assertEqual(main.Scorer.name(main.Scorer.CASH), "Cash")
        self.assertEqual(main.Scorer.DEFAULT_AMOUNT[main.Scorer.CASH], 15)
        self.assertGreater(main.COMPONENT_PRICES[(main.Component.SCORER, main.Scorer.CASH)], 0)
        self.assertIn("$15", main.scorer_description(main.Scorer.CASH, 15))


    def test_cash_breakdown_records_every_cash_source(self):
        # The breakdown splits a run's earnings into the flat base payment, the
        # interest on the cash held, the over-the-target score bonus, Cash
        # cards, and the Cash/Lucky scorers — and always adds up to the total.
        self.game.trials_enabled = False
        self.game.cash = 100  # -> $10 interest
        self.game.card_cash_run_gain = 15
        self.game.run_cash_gained = 40  # already paid out mid-run
        self.game.score_total = 100
        self.game.required_score = 10
        self.game._award_cash()
        breakdown = self.game.last_run_cash_breakdown
        score_cash = max(0, int(main.CASH_SCALE * (np.log(100) - np.log(10))))
        self.assertEqual(breakdown["base"], 20)
        self.assertEqual(breakdown["interest"], 10)
        self.assertEqual(breakdown["score"], score_cash)
        self.assertEqual(breakdown["cards"], 15)
        self.assertEqual(breakdown["scorers"], 40)
        self.assertEqual(self.game.last_run_cash_gained,
                         sum(breakdown.values()))
        self.assertEqual(self.game.cash, 100 + 20 + 10 + score_cash + 15)


    def test_cash_breakdown_empty_before_the_first_run(self):
        self.game.last_run_cash_breakdown = {}
        rows = self.game._describe_item(main.CASH_BREAKDOWN)
        self.assertEqual([label for label, _ in rows], ["Last level"])
        self.assertIn("No level", rows[0][1])


    def test_sharp_scorer_is_defined_and_shop_available(self):
        self.assertIn(main.Scorer.SHARP, main.Scorer.ORDER)
        self.assertIn(main.Scorer.SHARP, main.Scorer.SHOP_ORDER)
        self.assertEqual(main.Scorer.name(main.Scorer.SHARP), "Sharp")
        self.assertEqual(main.Scorer.DEFAULT_AMOUNT[main.Scorer.SHARP], 2)
        self.assertGreater(main.COMPONENT_PRICES[(main.Component.SCORER, main.Scorer.SHARP)], 0)
        self.assertIn("destroy", main.scorer_description(main.Scorer.SHARP).lower())


    def test_resource_scorers_are_defined_and_shop_available(self):
        for scorer, name in ((main.Scorer.PARTS, "Parts"), (main.Scorer.SHREDS, "Shreds"),
                             (main.Scorer.RUBBLE, "Rubble")):
            self.assertIn(scorer, main.Scorer.ORDER)
            self.assertIn(scorer, main.Scorer.SHOP_ORDER)
            self.assertEqual(main.Scorer.name(scorer), name)
            self.assertEqual(main.Scorer.DEFAULT_AMOUNT[scorer], 1)
            self.assertGreater(main.COMPONENT_PRICES[(main.Component.SCORER, scorer)], 0)
            self.assertTrue(main.scorer_description(scorer))


    def test_fresh_scorer_is_defined_and_shop_available(self):
        self.assertIn(main.Scorer.FRESH, main.Scorer.ORDER)
        self.assertIn(main.Scorer.FRESH, main.Scorer.SHOP_ORDER)
        self.assertEqual(main.Scorer.name(main.Scorer.FRESH), "Fresh")
        self.assertEqual(main.Scorer.DEFAULT_AMOUNT[main.Scorer.FRESH], 1)
        self.assertGreater(main.COMPONENT_PRICES[(main.Component.SCORER, main.Scorer.FRESH)], 0)
        self.assertIn("reroll", main.scorer_description(main.Scorer.FRESH).lower())
        # Fresh is also a card scorer: every match group can offer it (a card
        # that deals a Reroll card when the marble collides with the block).
        self.assertIn(main.Scorer.FRESH, components.CARD_SCORERS)
        self.assertIn(main.Scorer.FRESH, components.FLAT_CARD_SCORERS)
        group = main.match_group_for_shape(main.Shape.PIPE)
        value = main.match_group_card(group, main.Scorer.FRESH)
        self.assertGreaterEqual(value, components.MATCH_GROUP_CARD_OFFSET)
        self.assertEqual(components.match_group_card_meta(value),
                         (group, main.Scorer.FRESH))


    def test_fresh_scorer_gives_a_reroll_card_per_hit(self):
        # Fresh deals its Reroll card onto the board IMMEDIATELY per trigger
        # (user request: "make all reroll mechanics spawn this card on the board
        # when triggered") — its old point system, and the free shop reroll it
        # used to bank, are both gone.
        self.game.run_active = True
        for _ in range(3):
            block = main.Block(0, 0, scorer=main.Scorer.FRESH)
            marble = self._add_marble()
            marble.collisions_this_tick = [block]
            self.game._handle_block_contacts([block])
        self.assertEqual(len(self._reroll_cards()), 3)


    def test_fresh_single_hit_deals_its_card_straight_away(self):
        # One Fresh hit is a Reroll card right away; there is no partial bank
        # of "fresh points" that waits for a future run.
        self.game.run_active = True
        block = main.Block(0, 0, scorer=main.Scorer.FRESH)
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertEqual(len(self._reroll_cards()), 1)


    def test_free_reroll_refreshes_shop_without_cost_then_costs_again(self):
        # A banked free reroll makes the shop refresh cost $0 for one use;
        # after it is spent the usual $20 fee comes back.
        self.game.free_rerolls = 1
        self.game.cash = 0
        self.game._refresh_shop()
        self.assertEqual(self.game.free_rerolls, 0)
        self.assertEqual(self.game.cash, 0)  # no fee charged
        self.assertIn("Free reroll", self.game.shop_message)
        # No free reroll left: the refresh costs the normal fee again.
        self.game.cash = 60
        self.game._refresh_shop()
        self.assertEqual(self.game.cash, 60 - main.SHOP_REFRESH_COST)
        self.assertIn("Refreshed shop", self.game.shop_message)


    def test_picky_scorer_is_defined_and_shop_available(self):
        self.assertIn(main.Scorer.PICKY, main.Scorer.ORDER)
        self.assertIn(main.Scorer.PICKY, main.Scorer.SHOP_ORDER)
        self.assertEqual(main.Scorer.name(main.Scorer.PICKY), "Picky")
        self.assertEqual(main.Scorer.DEFAULT_AMOUNT[main.Scorer.PICKY], 1)
        self.assertGreater(main.COMPONENT_PRICES[(main.Component.SCORER, main.Scorer.PICKY)], 0)
        self.assertIn("structure", main.scorer_description(
            main.Scorer.PICKY).lower())
        # Picky is also a card scorer: every match group can offer it (a card
        # that banks a structure point when the marble collides with the block).
        self.assertIn(main.Scorer.PICKY, components.CARD_SCORERS)
        self.assertIn(main.Scorer.PICKY, components.FLAT_CARD_SCORERS)
        group = main.match_group_for_shape(main.Shape.PIPE)
        value = main.match_group_card(group, main.Scorer.PICKY)
        self.assertGreaterEqual(value, components.MATCH_GROUP_CARD_OFFSET)
        self.assertEqual(components.match_group_card_meta(value),
                         (group, main.Scorer.PICKY))


    def test_the_counters_kinds_follow_their_tiers(self):
        # User request: "make the frequency of everything in the collection
        # change based on its rarity, including in the shop." A loose offer's
        # KIND is a pack type (but for the loose tool, see Pack.TOOL_KIND), so
        # it is drawn by its own tier (see Pack.kind_rarity): the Common kinds
        # come up most, the Rare cards and loose tools least (the mix used to be
        # a hand-written table, SHELF_WEIGHTS). A seeded stream keeps it stable.
        # A SHAPE is not sold any more (user request: "make shapes not
        # obtainable through structures" — the counter is opened through the
        # SHOP structure): a block rolls its own shape when it is created.
        self.assertFalse(hasattr(main.Pack, "SHELF_WEIGHTS"))
        self.assertFalse(hasattr(main.Pack, "shelf_weight"))
        self.assertIn(main.Pack.CARD, main.Pack.SHELF_KINDS)
        self.assertNotIn(main.Pack.SHAPE, main.Pack.SHELF_KINDS)

        sources = []
        roll = main.Shop._offer_of

        def spy(shop, source, col, row, parts_only=False):
            sources.append(source)
            return roll(shop, source, col, row, parts_only=parts_only)

        main.random.seed(20241121)
        with mock.patch.object(main.Shop, "_offer_of", spy):
            for _ in range(4000):
                self.game.shop.roll_shelf_offer(0, 0)
        self.assertTrue(sources)
        self.assertEqual(set(sources) - set(main.Pack.SHELF_KINDS), set())
        weights = main.rolling.rarity_weights(main.Pack.SHELF_KINDS,
                                              main.Pack.kind_rarity)
        total = sum(weights)
        for kind, weight in zip(main.Pack.SHELF_KINDS, weights):
            share = sources.count(kind) / len(sources)
            with self.subTest(kind=str(kind)):
                self.assertAlmostEqual(share, weight / total, delta=0.03)
        self.assertGreater(sources.count(main.Pack.EFFECT),
                           sources.count(main.Pack.CARD))

    def test_the_packs_it_deals_follow_their_tiers(self):
        # ...and so does the TYPE of each pack on the counter (see
        # Pack.RARITIES): the packs of ordinary things come up most and the Epic
        # random pack least. A SIZE is not a collection entry and has no tier, so
        # the four sizes are still drawn flat. A SHAPE pack is never dealt (see
        # Pack.DEALABLE: a block rolls its own shape now).
        main.random.seed(20241122)
        rolls = 3000
        drawn = [self.game.shop.roll_pack_offer(0, 0) for _ in range(rolls)]
        self.assertNotIn(main.Pack.SHAPE, main.Pack.DEALABLE)
        self.assertEqual({pack.pack_type for pack in drawn},
                         set(main.Pack.DEALABLE))
        weights = main.rolling.rarity_weights(main.Pack.DEALABLE, main.Pack.rarity)
        total = sum(weights)
        for value, weight in zip(main.Pack.DEALABLE, weights):
            share = sum(1 for pack in drawn if pack.pack_type == value) / rolls
            with self.subTest(pack=main.Pack.name(value)):
                self.assertAlmostEqual(share, weight / total, delta=0.03)
        sizes = {pack.size for pack in drawn}
        self.assertEqual(sizes, set(main.Pack.SIZE_ORDER))

    def test_bonus_shop_offer_kinds_follow_the_structure_odds(self):
        # A bonus slot deals its structure by RARITY (see Structure.RARITIES):
        # the Common doors — pits, pools, quarries — come up most and the Epic
        # rift least. Measured over enough rolls that the sampling noise is far
        # smaller than the gaps between the tiers (a seeded stream keeps the test
        # stable). A level only deals ITS OWN structures (see components.Level),
        # so play the last one, which authors every structure in the game.
        self.game.run_number = len(main.LEVELS) - 1
        self.assertEqual(
            sorted(set(self.game.current_level().authored_structures)),
            sorted(main.Structure.ORDER))
        main.random.seed(20241109)
        counts = {}
        rolls = 4000
        for _ in range(rolls):
            item = self.game.shop._random_offer(col=1, row=5)
            self.assertEqual(item.kind, "structure")
            counts[item.value] = counts.get(item.value, 0) + 1
        self.assertEqual(sorted(counts), sorted(main.Structure.ORDER))
        # The rarity weights, times each structure's own frequency (the Library
        # is dealt three times as often and the Shop twice as often as their tier
        # alone would - see Structure.FREQUENCY).
        weights = main.rolling.rarity_weights(main.Structure.ORDER,
                                              main.Structure.rarity,
                                              main.Structure.frequency)
        total = sum(weights)
        for value, weight in zip(main.Structure.ORDER, weights):
            with self.subTest(structure=main.Structure.name(value)):
                share = counts[value] / rolls
                self.assertAlmostEqual(share, weight / total, delta=0.03)
        # ...so a Common door really does come up more often than the rift.
        self.assertGreater(counts[main.Structure.PIT], counts[main.Structure.RIFT])





    def test_a_committed_run_keeps_its_rerolls_through_the_next_reset(self):
        # Each run counts only its own Fresh hits, and a run that has been
        # CONTINUE'd is settled: its ledger is cleared at the commit (see
        # _continue_run), so building/starting the NEXT run cannot take the
        # cards it dealt back.
        self._fresh_hit()
        dealt = self._reroll_cards()
        self.assertEqual(len(dealt), 1)
        self.game.run_complete = True
        self.game.awaiting_after_run = True

        self.game._continue_run()

        self.assertEqual(self.game.reroll_cards_run_gain, [])
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.assertTrue(self.game.reset_run())
        self.assertIn(dealt[0], self.game.actions,
                      "the committed run's card was taken back")


    def test_restarting_a_run_takes_back_the_cards_its_blocks_dealt(self):
        # A Fresh hit deals its card the moment it triggers, so restarting the
        # run deals that card back — while a card kept from an earlier run
        # stays, and one already used is simply not un-spent.
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        older = main.ActionItem(main.Action.REROLL, 26)
        self.game.actions.append(older)  # kept from an earlier run
        self._fresh_hit()
        self.assertEqual(len(self._reroll_cards()), 2)

        self.assertTrue(self.game.reset_run())

        self.assertEqual(self._reroll_cards(), [older])
        self.assertEqual(self.game.reroll_cards_run_gain, [])


    def test_leaving_before_a_run_finishes_keeps_its_cards(self):
        # Same rule as the point banks: saving/quitting/menu while building has
        # no finished run to settle, so a dealt Reroll card survives it.
        card = main.ActionItem(main.Action.REROLL, 26)
        self.game.actions.append(card)
        self.game.run_complete = False
        self.game.awaiting_after_run = False

        self.game._settle_finished_run()

        self.assertIn(card, self.game.actions)


    def test_a_new_run_keeps_the_rerolls(self):
        # Only a roll reset empties the ledger; starting the next run leaves an
        # owned card alone, like the resource points.
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        card = main.ActionItem(main.Action.REROLL, 26)
        self.game.actions.append(card)

        self.assertTrue(self.game.reset_run())

        self.assertIn(card, self.game.actions)


    def test_quick_scorer_is_defined_and_shop_available(self):
        self.assertIn(main.Scorer.QUICK, main.Scorer.ORDER)
        self.assertIn(main.Scorer.QUICK, main.Scorer.SHOP_ORDER)
        self.assertEqual(main.Scorer.name(main.Scorer.QUICK), "Quick")
        self.assertGreater(main.COMPONENT_PRICES[(main.Component.SCORER, main.Scorer.QUICK)], 0)
        # Quick pays MULT at its own rate per px/s now (user request: "make the
        # 'quick' scorer pay mult instead of chips, proportional to the speed of
        # the marble when it hits the block ... Make that proportion (ex. 0.01)
        # that block's magnitude"), so its line states the rate it pays at.
        desc = main.scorer_description(main.Scorer.QUICK)
        self.assertIn("mult", desc)
        self.assertIn(f"{main.Scorer.DEFAULT_AMOUNT[main.Scorer.QUICK]:g}",
                      desc)
        self.assertIn("px/s", desc)


    def test_random_scorer_is_defined_and_shop_available(self):
        self.assertIn(main.Scorer.RANDOM, main.Scorer.ORDER)
        self.assertIn(main.Scorer.RANDOM, main.Scorer.SHOP_ORDER)
        self.assertEqual(main.Scorer.name(main.Scorer.RANDOM), "Random")
        self.assertGreater(main.COMPONENT_PRICES[(main.Component.SCORER, main.Scorer.RANDOM)], 0)
        self.assertIn("35 chips", main.scorer_description(main.Scorer.RANDOM))


    def test_seed_scorer_is_defined_and_shop_available(self):
        self.assertIn(main.Scorer.SEED, main.Scorer.ORDER)
        self.assertIn(main.Scorer.SEED, main.Scorer.SHOP_ORDER)
        self.assertEqual(main.Scorer.name(main.Scorer.SEED), "Seed")
        self.assertEqual(main.Scorer.DEFAULT_AMOUNT[main.Scorer.SEED], 4)
        self.assertGreater(main.COMPONENT_PRICES[(main.Component.SCORER, main.Scorer.SEED)], 0)
        self.assertIn("Seed block", main.scorer_description(main.Scorer.SEED))


    def test_drill_scorer_is_defined_and_shop_available(self):
        self.assertIn(main.Scorer.DRILL, main.Scorer.ORDER)
        self.assertIn(main.Scorer.DRILL, main.Scorer.SHOP_ORDER)
        self.assertEqual(main.Scorer.name(main.Scorer.DRILL), "Drill")
        self.assertGreater(main.COMPONENT_PRICES[(main.Component.SCORER, main.Scorer.DRILL)], 0)
        self.assertIn("locked", main.scorer_description(main.Scorer.DRILL))


    def test_lucky_scorer_is_defined_and_shop_available(self):
        self.assertIn(main.Scorer.LUCKY, main.Scorer.ORDER)
        self.assertIn(main.Scorer.LUCKY, main.Scorer.SHOP_ORDER)
        self.assertEqual(main.Scorer.name(main.Scorer.LUCKY), "Lucky")
        self.assertEqual(main.Scorer.color(main.Scorer.LUCKY), (255, 185, 0))
        self.assertGreater(main.COMPONENT_PRICES[(main.Component.SCORER, main.Scorer.LUCKY)], 0)
        desc = main.scorer_description(main.Scorer.LUCKY)
        # The two chances are decimal magnitudes now (user request: "for all
        # fractions that an item contains ..., convert that fraction into a
        # decimal and make that decimal a magnitude"): they were 1/3 and 1/9. Its
        # rewards are magnitudes too, and the mult is 20 now rather than 130
        # chips (user request: "make the scorer, 'lucky', give 20 mult instead of
        # 130 chips. make its 20 mult, 40 cash, and its 0.33/0.11 chance of each,
        # respectively, all part of that scorer's magnitude").
        self.assertIn(f"{main.MAGNITUDES.LUCKY_MULT_CHANCE:g}", desc)
        self.assertIn(f"+{main.MAGNITUDES.LUCKY_MULT} mult", desc)
        self.assertNotIn("130", desc)
        self.assertIn("$40", desc)
        self.assertIn(f"{main.MAGNITUDES.LUCKY_CASH_CHANCE:g}", desc)


    def test_a_new_run_rerolls_random_outputs(self):
        # Moving on to the NEXT run chooses fresh outcomes — while replaying the
        # SAME run (R, T) keeps the ones it already decided. The dice are the
        # run's own (Game.run_rng), so the patched draw has to rig those.
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        block = main.Block(1, 0, scorer=main.Scorer.RANDOM)
        self.game.grid[(1, 0)] = block
        with mock.patch.object(self.game.run_rng, "random",
                               return_value=0.9):  # xMult
            self.game.reset_run(True)
        self.assertEqual(block.random_rolls["reward"], 2)
        # Replaying the run (R / T, same run number) does not re-roll it, even
        # with the RNG rigged the other way.
        with mock.patch.object(self.game.run_rng, "random", return_value=0.0):
            self.game.reset_run(True)
        self.assertEqual(block.random_rolls["reward"], 2)
        # The next run decides afresh.
        self.game.run_number += 1
        with mock.patch.object(self.game.run_rng, "random",
                               return_value=0.0):  # chips
            self.game.reset_run(True)
        self.assertEqual(block.random_rolls["reward"], 0)


    def test_roomy_scorer_is_defined_and_shop_available(self):
        self.assertIn(main.Scorer.ROOMY, main.Scorer.ORDER)
        self.assertIn(main.Scorer.ROOMY, main.Scorer.SHOP_ORDER)
        self.assertEqual(main.Scorer.name(main.Scorer.ROOMY), "Roomy")
        # User request: "roomy: 1 instead of 2".
        self.assertEqual(main.Scorer.DEFAULT_AMOUNT[main.Scorer.ROOMY], 1)
        self.assertGreater(main.COMPONENT_PRICES[(main.Component.SCORER, main.Scorer.ROOMY)], 0)
        desc = main.scorer_description(main.Scorer.ROOMY, 1)
        self.assertIn("1 chips", desc)
        self.assertIn("unlocked board unit", desc)


    def test_roomy_gives_a_chip_per_unlocked_board_unit(self):
        # Roomy pays +1 chip for every unlocked board unit when touched (user
        # request: "roomy: 1 instead of 2").
        self.game.unlocked_cells = {(0, 0), (0, 1), (1, 0), (1, 1)}  # 4 units
        self.game.score_chips = 100
        block = main.Block(0, 0, scorer=main.Scorer.ROOMY)
        self.game.grid[(0, 0)] = block
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game.run_active = True
        self.game._handle_block_contacts([block])
        self.assertEqual(self.game.score_chips, 100 + 1 * 4)
        self.assertEqual(block.triggers_left, 0)


    def test_rally_scorer_is_defined_and_shop_available(self):
        self.assertIn(main.Scorer.RALLY, main.Scorer.ORDER)
        self.assertIn(main.Scorer.RALLY, main.Scorer.SHOP_ORDER)
        self.assertEqual(main.Scorer.name(main.Scorer.RALLY), "Rally")
        self.assertEqual(main.Scorer.DEFAULT_AMOUNT[main.Scorer.RALLY], 1)
        self.assertGreater(main.COMPONENT_PRICES[(main.Component.SCORER, main.Scorer.RALLY)], 0)
        desc = main.scorer_description(main.Scorer.RALLY, 1)
        self.assertIn("1 mult", desc)
        self.assertIn("fresh block touch", desc)


    def test_echo_scorer_is_defined_and_shop_available(self):
        self.assertIn(main.Scorer.ECHO, main.Scorer.ORDER)
        self.assertIn(main.Scorer.ECHO, main.Scorer.SHOP_ORDER)
        self.assertEqual(main.Scorer.name(main.Scorer.ECHO), "Echo")
        # Its magnitude is the FACTOR the copied scorer is paid at (user
        # request: "make the echo's magnitude an underlined 1, which means it
        # multiplies the magnitude of the scorer it is copying by 1").
        self.assertEqual(main.Scorer.DEFAULT_AMOUNT[main.Scorer.ECHO], 1)
        self.assertGreater(main.COMPONENT_PRICES[(main.Component.SCORER, main.Scorer.ECHO)], 0)
        self.assertIn("previous block", main.scorer_description(main.Scorer.ECHO))
        self.assertIn("multiplied by 1",
                      main.scorer_description(main.Scorer.ECHO))


    def test_powerline_scorer_is_defined_and_shop_available(self):
        self.assertIn(main.Scorer.POWERLINE, main.Scorer.ORDER)
        self.assertIn(main.Scorer.POWERLINE, main.Scorer.SHOP_ORDER)
        self.assertEqual(main.Scorer.name(main.Scorer.POWERLINE), "Powerline")
        self.assertEqual(main.Scorer.DEFAULT_AMOUNT[main.Scorer.POWERLINE], 25)
        self.assertGreater(main.COMPONENT_PRICES[(main.Component.SCORER, main.Scorer.POWERLINE)], 0)
        desc = main.scorer_description(main.Scorer.POWERLINE, 25)
        self.assertIn("25 chips", desc)
        self.assertIn("row", desc)


    def test_frontier_scorer_is_defined_and_shop_available(self):
        self.assertIn(main.Scorer.FRONTIER, main.Scorer.ORDER)
        self.assertIn(main.Scorer.FRONTIER, main.Scorer.SHOP_ORDER)
        self.assertEqual(main.Scorer.name(main.Scorer.FRONTIER), "Frontier")
        self.assertEqual(main.Scorer.DEFAULT_AMOUNT[main.Scorer.FRONTIER], 3)
        self.assertGreater(main.COMPONENT_PRICES[(main.Component.SCORER, main.Scorer.FRONTIER)], 0)
        desc = main.scorer_description(main.Scorer.FRONTIER, 3)
        self.assertIn("3 mult", desc)
        self.assertIn("border", desc)
        self.assertIn("adjacent", desc)


    def test_cluster_scorer_is_defined_and_shop_available(self):
        self.assertIn(main.Scorer.CLUSTER, main.Scorer.ORDER)
        self.assertIn(main.Scorer.CLUSTER, main.Scorer.SHOP_ORDER)
        self.assertEqual(main.Scorer.name(main.Scorer.CLUSTER), "Cluster")
        self.assertEqual(main.Scorer.DEFAULT_AMOUNT[main.Scorer.CLUSTER], 3)
        self.assertGreater(
            main.COMPONENT_PRICES[(main.Component.SCORER, main.Scorer.CLUSTER)], 0)
        desc = main.scorer_description(main.Scorer.CLUSTER, 3)
        self.assertIn("3 mult", desc)
        self.assertIn("adjacent", desc)
        # Like its geometry siblings (Powerline/Frontier), Cluster is a block
        # scorer, so it builds no magnitude card — but it IS a card scorer: a
        # generic card pays its payoff for the block the condition hands it.
        self.assertIn(main.Scorer.CLUSTER, components.CARD_SCORERS)
        self.assertIn(main.Scorer.CLUSTER, components.FLAT_CARD_SCORERS)


    def test_buying_a_lock_block_adds_a_matching_key(self):
        # A Key/Lock block is bought as a matched pair (like a portal): both
        # halves share a fresh key number and the pair costs one price.
        self.game.toolbox.items.clear()
        lock = main.BlockItem(0, 0, main.Shape.LOCK, main.Effect.NONE,
                              main.Scorer.NONE, 0, 30, "Lock Block")
        self.game.cash = 1000

        self.game._buy_shop_item(lock)

        halves = [i for i in self.game.toolbox.items
                  if main.paired_shape(i.shape) is not None]
        self.assertEqual(len(halves), 2)
        self.assertEqual({i.shape for i in halves},
                         {main.Shape.KEY, main.Shape.LOCK})
        self.assertEqual(halves[0].key_number, halves[1].key_number)
        self.assertGreater(halves[0].key_number, 0)
        self.assertEqual(self.game.cash, 1000 - lock.price)  # charged once
        # The offer itself is the bought half, unlocked where it lay.
        self.assertIn(lock, self.game.toolbox.items)
        self.assertEqual(lock.key_number, halves[0].key_number)


    def test_buying_a_key_block_adds_a_matching_lock(self):
        # The other half works the same way round: a Key-shaped offer brings
        # its Lock.
        self.game.toolbox.items.clear()
        key = main.BlockItem(0, 0, main.Shape.KEY, main.Effect.NONE,
                             main.Scorer.CHIPS_ADD, 30, 40, "Key +Chips")
        self.game.cash = 1000

        self.game._buy_shop_item(key)

        halves = [i for i in self.game.toolbox.items
                  if main.paired_shape(i.shape) is not None]
        self.assertEqual({i.shape for i in halves},
                         {main.Shape.KEY, main.Shape.LOCK})
        # Both halves keep the offer's scorer.
        self.assertEqual({i.scorer for i in halves}, {main.Scorer.CHIPS_ADD})
        self.assertGreater(halves[0].key_number, 0)


    def test_a_key_lock_pair_still_joins_a_full_board(self):
        self.game.toolbox.items.clear()
        self.game.toolbox.stash.clear()
        for x in range(main.GRID_WIDTH):
            for y in range(main.GRID_HEIGHT):
                self.game.grid[(x, y)] = main.Block(x, y, scorer=main.Scorer.NONE)
        self.game.ensure_board_cells()
        lock = main.BlockItem(0, 0, main.Shape.LOCK, main.Effect.NONE,
                              main.Scorer.NONE, 0, 50, "Lock Block")
        self.game.cash = 1000

        self.game._buy_shop_item(lock)

        halves = [i for i in self.game.toolbox.every_item()
                  if getattr(i, "key_number", 0)]
        self.assertEqual(len(halves), 2)
        self.assertEqual({h.shape for h in halves},
                         {main.Shape.LOCK, main.Shape.KEY})
        self.assertEqual(self.game.cash, 1000 - self.game._buy_price(lock))


    def test_assembling_a_lock_shape_adds_its_key_half(self):
        self.game.toolbox.items.clear()
        shape_c = main.Component.shape_component(main.Shape.LOCK)
        scorer_c = main.Component.scorer_component(main.Scorer.NONE)
        for component in (shape_c, scorer_c):
            self.game.toolbox.add(component)
            self.game._use_component(component)

        self.game._assemble_block()

        halves = [i for i in self.game.toolbox.items
                  if main.paired_shape(i.shape) is not None]
        self.assertEqual(len(halves), 2)
        self.assertEqual({i.shape for i in halves},
                         {main.Shape.KEY, main.Shape.LOCK})
        self.assertEqual(halves[0].key_number, halves[1].key_number)
        self.assertGreater(halves[0].key_number, 0)
        self.assertTrue(self.game.has_selected)  # one half is equipped


    def test_assembling_a_plain_shape_stays_a_single_block(self):
        self.game.toolbox.items.clear()
        shape_c = main.Component.shape_component(main.Shape.RECT)
        self.game.toolbox.add(shape_c)
        self.game._use_component(shape_c)

        self.game._assemble_block()

        self.assertEqual(len(self.game.toolbox.items), 1)
        self.assertEqual(self.game.toolbox.items[0].shape, main.Shape.RECT)


    def test_selling_a_key_half_deletes_its_lock(self):
        key = main.BlockItem(0, 0, main.Shape.KEY, main.Effect.NONE,
                             main.Scorer.NONE, 0, 10, "Key", key_number=7)
        lock = main.BlockItem(0, 0, main.Shape.LOCK, main.Effect.NONE,
                              main.Scorer.NONE, 0, 10, "Lock", key_number=7)
        other = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.NONE, 0, 10, "Plain")
        for item in (key, lock, other):
            self.game.toolbox.add(item)

        self.game._equip_block(key)
        self.game._sell_selected_item()

        self.assertNotIn(key, self.game.toolbox.items)
        self.assertNotIn(lock, self.game.toolbox.items)  # the partner went too
        self.assertIn(other, self.game.toolbox.items)


    def test_disassembling_a_placed_lock_deletes_its_key(self):
        self.game.cash = 1000
        self.game.toolbox.items.clear()
        key = main.BlockItem(0, 0, main.Shape.KEY, main.Effect.NONE,
                             main.Scorer.NONE, 0, 10, "Key", key_number=9)
        self.game.toolbox.add(key)
        lock = main.Block(3, 3, shape=main.Shape.LOCK, key_number=9)
        self.game.grid[(3, 3)] = lock
        self.game._equip_block(lock)

        self.game._disassemble_block()

        self.assertNotIn((3, 3), self.game.grid)
        self.assertNotIn(key, self.game.toolbox.items)


    # --- Colossus / Undertaker / Debt ---------------------------------------

    def test_new_scorers_are_defined_and_shop_available(self):
        for scorer, name, amount in ((main.Scorer.COLOSSUS, "Colossus", 0.04),
                                     (main.Scorer.UNDERTAKER, "Undertaker", 30),
                                     (main.Scorer.DEBT, "Debt", 60)):
            self.assertIn(scorer, main.Scorer.ORDER)
            self.assertIn(scorer, main.Scorer.SHOP_ORDER)
            self.assertEqual(main.Scorer.name(scorer), name)
            self.assertEqual(main.Scorer.DEFAULT_AMOUNT[scorer], amount)
            self.assertGreater(
                main.COMPONENT_PRICES[(main.Component.SCORER, scorer)], 0)
            self.assertTrue(main.scorer_description(scorer, amount))
            # Board/run/marble readers, so they build no magnitude card — but
            # they ARE card scorers: a generic card pays them from the block
            # its condition hands the card (see components.CARD_SCORERS).
            self.assertIn(scorer, components.CARD_SCORERS)
            self.assertIn(scorer, components.FLAT_CARD_SCORERS)


    def test_debt_cancels_the_interest_in_the_run_award(self):
        self.game.cash = 500  # would pay $50 of interest
        self.game.debt_run_triggered = True

        self._complete_run(10000)

        rows = self.game.last_run_cash_breakdown
        self.assertEqual(rows["interest"], 0)
        self.assertTrue(rows["debt"])
        self.assertIn("Debt", dict(self.game._cash_breakdown_rows())["Interest"])


    def test_interest_still_pays_without_a_debt_block(self):
        self.game.cash = 500

        self._complete_run(10000)

        rows = self.game.last_run_cash_breakdown
        self.assertEqual(rows["interest"], 50)
        self.assertFalse(rows["debt"])
        self.assertNotIn("Debt", dict(self.game._cash_breakdown_rows())["Interest"])


    def test_compound_interest_doubles_the_interest(self):
        self.game.cards.append(main.CardItem(main.Card.COMPOUND_INTEREST, 36))
        self._seat_cards()
        self.game.cash = 500  # $1 per $10 would pay $50

        self._complete_run(10000)

        rows = self.game.last_run_cash_breakdown
        self.assertEqual(rows["interest"], 100)
        # The doubled interest really landed in the cash award.
        self.assertEqual(self.game.cash, 500 + rows["base"] + rows["interest"]
                         + rows["score"] + rows["cards"] + rows["scorers"])
        self.assertTrue(rows["debt"] is False)


    def test_debt_still_cancels_compound_interest(self):
        self.game.cards.append(main.CardItem(main.Card.COMPOUND_INTEREST, 36))
        self.game.cash = 500
        self.game.debt_run_triggered = True

        self._complete_run(10000)

        self.assertEqual(self.game.last_run_cash_breakdown["interest"], 0)


    def test_coupon_discounts_shop_options_but_not_board_units(self):
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.NONE, 0, 40, "B")
        card = main.CardItem(main.Card.GARDEN, 40)
        component = main.Component.shape_component(main.Shape.RECT)
        self.assertEqual(self.game._buy_price(block), 40)
        self.assertEqual(self.game._buy_price(card), 40)
        self.assertEqual(self.game._buy_price(component), component.price)

        self.game.cards.append(main.CardItem(main.Card.COUPON, 46))
        self._seat_cards()

        self.assertEqual(self.game._buy_price(block), 30)     # 40 x 0.75
        self.assertEqual(self.game._buy_price(card), 30)
        self.assertEqual(self.game._buy_price(component),
                         int(component.price * 0.75))
        # Board Units are bought through their own tile, so they are exempt.
        self.assertEqual(self.game._board_unit_price(), main.BOARD_UNIT_PRICE)
        self.game.cash = 100
        self.game._buy_board_unit()
        self.assertEqual(self.game.cash, 100 - main.BOARD_UNIT_PRICE)


    def test_mineshaft_makes_board_units_cost_60_percent(self):
        self.assertEqual(self.game._board_unit_price(), main.BOARD_UNIT_PRICE)
        self.assertEqual(main.MAGNITUDES.MINESHAFT_PRICE_FACTOR, 0.6)

        self.game.cards.append(main.CardItem(main.Card.MINESHAFT, 28))
        self._seat_cards()

        price = int(main.BOARD_UNIT_PRICE * 0.6 + 0.5)
        self.assertEqual(self.game._board_unit_price(), price)
        self.game.cash = price
        self.game._buy_board_unit()
        self.assertEqual(self.game.board_units, 1)
        self.assertEqual(self.game.cash, 0)
        # One dollar short is no longer enough.
        self.game.cash = price - 1
        self.game._buy_board_unit()
        self.assertEqual(self.game.board_units, 1)
        self.assertEqual(self.game.cash, price - 1)


    def test_market_raises_the_sale_refund_to_three_quarters(self):
        self.game.toolbox.items.clear()
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.NONE, 0, 40, "B")
        self.game.toolbox.add(block)
        self.game.cash = 0
        self.game._equip_block(block)
        self.game._sell_selected_item()
        self.assertEqual(self.game.cash, 20)  # half by default

        self.game.cards.append(main.CardItem(main.Card.MARKET, 26))
        self._seat_cards()
        marker = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                                main.Scorer.NONE, 0, 40, "M")
        self.game.toolbox.add(marker)
        self.game._equip_block(marker)
        self.game._sell_selected_item()
        self.assertEqual(self.game.cash, 20 + 30)  # 40 x 0.75

        # Cards refund the same fraction.
        card = main.CardItem(main.Card.GARDEN, 40)
        self.game.cards.append(card)
        self._seat_cards()
        self.game.selected_toolbox_item = card
        self.game._sell_selected_item()
        self.assertEqual(self.game.cash, 50 + 30)
        self.assertNotIn(card, self.game.cards)


    def test_selling_essence_distils_two_permanent_tokens(self):
        # (The seed is the one that draws two scorers that do not destroy
        # themselves: the catalogue shifted when the Ideas scorer came out.)
        random.seed(12)
        self.game.cards = [main.CardItem(main.Card.ESSENCE, 48)]
        self.game.selected_toolbox_item = self.game.cards[0]

        self.game._sell_selected_item()

        self.assertEqual(len(self.game.tokens), main.ESSENCE_TOKENS)
        self.assertIn("Spirit token", self.game.shop_message)
        # Random: the shop's scorers (never a run role, never the no-scorer
        # NONE), each with its own rolled magnitude and like a random block.
        shop_scorers = [s for s in main.Scorer.SHOP_ORDER
                        if s not in (main.Scorer.START, main.Scorer.FINISH,
                                     main.Scorer.NONE)]
        for token in self.game.tokens:
            self.assertIn(token.scorer, shop_scorers)
            self.assertIsNone(token.runs_left)  # permanent
            average = main.Scorer.DEFAULT_AMOUNT[token.scorer]
            self.assertRolledMagnitude(token.scorer_amount, average)
            self.assertTrue(set(token.effects) <= set(main.Effect.REAL_ORDER))
        # A permanent token survives a run (its scorer's own self-destruction
        # rules aside), so the distils really are for every run after this one.
        keeper = [t for t in self.game.tokens
                  if t.scorer not in (main.Scorer.SATANIC, main.Scorer.SHARP)]
        self.assertTrue(keeper)
        self.game.tokens = keeper
        for token in self.game.tokens:
            token.fired = True
        self.game._advance_tokens()
        self.assertEqual(len(self.game.tokens), len(keeper))
        # The rolls are random: selling several Essences gives different keeps.
        scorers = set()
        for _ in range(6):
            self.game.tokens = []
            self.game.cards = [main.CardItem(main.Card.ESSENCE, 48)]
            self.game.selected_toolbox_item = self.game.cards[0]
            self.game._sell_selected_item()
            scorers.update(t.scorer for t in self.game.tokens)
        self.assertGreater(len(scorers), 2)


    def test_selling_essence_stops_at_a_full_token_area(self):
        # Only the tokens that fit are distilled, and the sale says so.
        self.game.tokens = [_token(main.Scorer.CASH, 15, runs_left=None)
                            for _ in range(main.MAX_TOKENS - 1)]
        self.game.cards = [main.CardItem(main.Card.ESSENCE, 48)]
        self.game.selected_toolbox_item = self.game.cards[0]

        self.game._sell_selected_item()

        self.assertEqual(len(self.game.tokens), main.MAX_TOKENS)
        self.assertIn("1 permanent Spirit token", self.game.shop_message)
        # A completely full inventory of tokens has no room at all, and the
        # sale still works.
        self.game.cards = [main.CardItem(main.Card.ESSENCE, 48)]
        self.game.selected_toolbox_item = self.game.cards[0]
        self.game._sell_selected_item()

        self.assertEqual(len(self.game.tokens), main.MAX_TOKENS)
        self.assertEqual(self.game.cards, [])
        self.assertIn("no room", self.game.shop_message)


    def test_buying_concert_mid_run_leaves_the_dealt_triggers_alone(self):
        # The card raises the LIMIT; a trigger already dealt is not handed out
        # again (the same rule the paid trigger upgrade follows). The next refill
        # brings the extra one.
        block = self._concert_block()
        self.game.grid[(1, 5)] = main.Block(1, 5, scorer=main.Scorer.START)
        self.game.grid[(1, 9)] = main.Block(1, 9, scorer=main.Scorer.FINISH)
        self.game.reset_run()
        self.assertEqual(block.triggers_left, 1)

        self.game.cards = [main.CardItem(main.Card.CONCERT, 44)]
        self._seat_cards()

        self.assertEqual(self.game._trigger_limit(block), 2)   # the limit moved
        self.assertEqual(block.triggers_left, 1)               # the dealt one did not
        self.game.reset_run()
        self.assertEqual(block.triggers_left, 2)


    def test_selling_or_cutting_concert_takes_the_extra_trigger_away(self):
        block = self._concert_block()
        self.game.cards = [main.CardItem(main.Card.CONCERT, 44)]
        self._seat_cards()
        self.game.grid[(1, 5)] = main.Block(1, 5, scorer=main.Scorer.START)
        self.game.grid[(1, 9)] = main.Block(1, 9, scorer=main.Scorer.FINISH)
        self.game.reset_run()
        self.assertEqual(block.triggers_left, 2)

        # The Card cutter trial silences the card like any other passive card,
        # so the blocks fall back to their own limit (nothing was written to
        # them, so nothing has to be undone).
        self.game.disabled_card = self.game.cards[0]
        self.assertEqual(self.game._trigger_limit(block), 1)
        self.assertEqual(self.game._item_name(block), "Bouncy Pipe +Chips v1")

        self.game.disabled_card = None
        self.assertEqual(self.game._trigger_limit(block), 2)
        # Selling it does the same for good (and the trigger it already dealt
        # stays for this run).
        self.game.selected_toolbox_item = self.game.cards[0]
        self.game._sell_selected_item()
        self.assertEqual(self.game.cards, [])
        self.assertEqual(self.game._trigger_limit(block), 1)
        self.assertEqual(block.triggers_left, 2)


    @unittest.skipUnless(hasattr(main, "Condition"), CONDITIONS_COMMENTED_OUT)
    def test_board_sell_total_adds_up_each_blocks_sell_price(self):
        priced = main.Block(0, 5, scorer=main.Scorer.NONE)
        priced.resale_price = 30
        self.game.grid[(0, 5)] = priced
        plain = main.Block(1, 5, scorer=main.Scorer.NONE)
        self.game.grid[(1, 5)] = plain
        expected = 30 + main.block_price_for(plain.shape, plain.effects,
                                             plain.scorer)

        self.assertEqual(main.cards.board_sell_total(self.game), expected)
        # An assembled-from-nothing block is worth $0.
        free = main.Block(2, 5, scorer=main.Scorer.NONE)
        free.resale_price = 0
        self.game.grid[(2, 5)] = free
        self.assertEqual(main.cards.board_sell_total(self.game), expected)


    # --- Card magnitudes: a card carries its scorer half's own roll -------

    def test_shop_cards_with_a_scorer_half_roll_a_magnitude(self):
        # A composed card offer (condition x scorer) comes with the scorer
        # half's own rolled magnitude, priced for it; a whole card (Coupon,
        # Showman, ...) has no scorer half and carries none.
        seen = set()
        for _ in range(200):
            item = self.game.shop._offer_of(main.Pack.CARD, 0, 0)
            self.assertEqual(item.kind, "card")
            with self.subTest(card=main.Card.name(item.value)):
                scorer = main.card_scorer(item.value)
                if scorer is None:
                    self.assertEqual(item.amount, 0)
                    self.assertEqual(item.price, main.Card.PRICES.get(item.value, 20))
                    continue
                average = main.Scorer.DEFAULT_AMOUNT[scorer]
                step = main.magnitude_step(average)
                if not step:
                    self.assertEqual(item.amount, average)
                else:
                    self.assertRolledMagnitude(item.amount, average)
                seen.add(item.amount)
                self.assertEqual(item.price, main.card_price_for(item.value))
        # The rolls really vary (a flat average would give one value).
        self.assertGreater(len(seen), 1)

    def test_card_description_follows_the_magnitude_but_its_price_does_not(self):
        value = main.match_group_card(main.match_group_for_shape(main.Shape.PIPE),
                                      main.Scorer.CHIPS_ADD)
        catalog = main.Card.PRICES[value]
        strong = main.make_card_item(value, amount=45)
        weak = main.make_card_item(value, amount=15)

        # The roll shows in what the card pays and says — the FINAL number
        # alone, with no roll-deviation token beside it (user request: "only
        # show an item's FINAL magnitude that it actually gives when triggered,
        # after all modifiers to the magnitude have been applied")...
        rows = dict(self.game._describe_item(strong))
        text = rows[f"Card - {main.Card.name(value)}"]
        self.assertIn("+45 chips", text)
        self.assertNotIn("(+15)", text)
        # ...but never in what it costs.
        self.assertEqual(strong.price, catalog)
        self.assertEqual(weak.price, catalog)
        self.assertEqual(strong.price, main.card_price_for(value))
        # A whole card keeps its catalog PRICE, but it does state the numbers it
        # rolled — a Coupon rolled to 27% says 27%, not the catalogue's 25%
        # (user request: "for negative items, show the final magnitude of the
        # item in its info pop-up after the negative modifier's effects are
        # applied").
        coupon = main.make_card_item(main.Card.COUPON)
        self.assertEqual(coupon.amount, 0)
        self.assertEqual(coupon.price, main.Card.PRICES[main.Card.COUPON])
        self.assertEqual(dict(self.game._describe_item(coupon))
                         [f"Card - {main.Card.name(main.Card.COUPON)}"],
                         main.card_text(main.Card.COUPON,
                                        main.item_magnitude_values(coupon)))
        self.assertEqual(main.card_text(main.Card.COUPON),
                         main.Card.description(main.Card.COUPON))


    def test_the_death_action_cannot_sell_a_role_block(self):
        # User request: "I should be able to sell everything on the board except
        # for the start and finish blocks, enemies, and props" — Death obeys it,
        # and a SPARE role block is no more for sale than the last one.
        action = main.ActionItem(main.Action.DEATH, 48)
        self.game.toolbox.items.clear()
        start = main.Block(3, 3, scorer=main.Scorer.START)
        self.game.grid[(3, 3)] = start
        self.game.cash = 0

        self.assertFalse(self.game._action_death(action, start))
        self.assertIn((3, 3), self.game.grid)
        self.assertEqual(self.game.cash, 0)
        self.assertIn("can't be sold", self.game.shop_message)

        spare = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.START, 0, 109, "Start Block", effects=[])
        self.game.toolbox.add(spare)
        self.assertFalse(self.game._action_death(action, start))
        self.assertIn((3, 3), self.game.grid)
        self.assertEqual(self.game.cash, 0)

        # ...and an ordinary block as before.
        self.game.cash = 0
        plain = main.Block(4, 3, scorer=main.Scorer.NONE)
        self.game.grid[(4, 3)] = plain
        self.assertTrue(self.game._action_death(action, plain))
        self.assertNotIn((4, 3), self.game.grid)
        self.assertGreater(self.game.cash, 0)


    def test_unsellable_covers_role_blocks_and_their_scorer_components(self):
        self.assertTrue(self.game._unsellable(
            main.Block(0, 0, scorer=main.Scorer.START)))
        self.assertTrue(self.game._unsellable(
            main.Block(0, 0, scorer=main.Scorer.FINISH)))
        self.assertTrue(self.game._unsellable(
            main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                           main.Scorer.START, 0, 0, "Start")))
        self.assertTrue(self.game._unsellable(
            main.Component.scorer_component(main.Scorer.START)))
        self.assertTrue(self.game._unsellable(
            main.Component.scorer_component(main.Scorer.FINISH)))
        # Ordinary items are sellable as before.
        self.assertFalse(self.game._unsellable(
            main.Block(0, 0, scorer=main.Scorer.CHIPS_ADD)))
        self.assertFalse(self.game._unsellable(
            main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                           main.Scorer.NONE, 0, 20, "Plain")))
        self.assertFalse(self.game._unsellable(
            main.Component.scorer_component(main.Scorer.CHIPS_ADD)))
        self.assertFalse(self.game._unsellable(main.CardItem(main.Card.GARDEN, 36)))


    # --- The roles are priced shop goods -----------------------------------

    def test_run_roles_are_priced_shop_goods(self):
        self.assertIn(main.Scorer.START, main.Scorer.SHOP_ORDER)
        self.assertIn(main.Scorer.FINISH, main.Scorer.SHOP_ORDER)
        self.assertEqual(main.COMPONENT_PRICES[(main.Component.SCORER, main.Scorer.START)], 140)
        self.assertEqual(main.COMPONENT_PRICES[(main.Component.SCORER, main.Scorer.FINISH)], 65)
        # A role block is a plain Rect, so its price is the ordinary block
        # formula over Rect + the role (75% of 6 + 0 + role).
        self.assertEqual(main.block_price_for(main.Shape.RECT, [], main.Scorer.START), 109)
        self.assertEqual(main.block_price_for(main.Shape.RECT, [], main.Scorer.FINISH), 53)
        # A part's odds are its TIER's (see Rarity.WEIGHTS). Both roles cost more
        # than the last band, so both are Legendary and share the one weight —
        # which is well under any Common part's, so a role is still the rarest
        # thing a block can be built from.
        self.assertEqual(main.Rarity.of_kind(main.Component.SCORER, main.Scorer.START),
                         main.Rarity.LEGENDARY)
        self.assertEqual(main.component_weight(main.Component.SCORER, main.Scorer.START),
                         main.component_weight(main.Component.SCORER,
                                               main.Scorer.FINISH))
        self.assertGreater(
            main.component_weight(main.Component.SHAPE, main.Shape.RECT),
            main.component_weight(main.Component.SCORER, main.Scorer.START))


    def test_the_starter_role_blocks_match_the_shop_offer(self):
        roles = [item for item in self.game.toolbox.items
                 if getattr(item, "scorer", None) in (main.Scorer.START, main.Scorer.FINISH)]

        self.assertEqual([role.scorer for role in roles],
                         [main.Scorer.START, main.Scorer.FINISH])
        for role in roles:
            self.assertEqual(role.shape, main.Shape.RECT)
            self.assertEqual(role.effects, [])
            self.assertEqual(role.price,
                             main.block_price_for(main.Shape.RECT, [], role.scorer))


    def test_a_role_scorer_offer_is_a_ready_made_block(self):
        # A scorer offer that rolls a run ROLE (Start/Finish) is dealt as a
        # ready-made Rect block rather than a loose scorer piece — a role is a
        # run's spine, never a part assembled onto someone else's physics. The
        # shelf and a scorer pack share this one roller (see _scorer_offer).
        for scorer in (main.Scorer.START, main.Scorer.FINISH):
            with self.subTest(scorer=main.Scorer.name(scorer)):
                role = self.game.shop._scorer_offer(scorer, 0, 0)
                self.assertEqual(getattr(role, "kind", None), "block")
                self.assertEqual(role.scorer, scorer)
                self.assertEqual(role.shape, main.Shape.RECT)
                self.assertEqual(role.effects, [])
                self.assertEqual(role.price,
                                 main.block_price_for(main.Shape.RECT, [], scorer))
        # ...while an ordinary scorer is dealt as a loose component.
        piece = self.game.shop._scorer_offer(main.Scorer.CHIPS_ADD, 0, 0)
        self.assertEqual(piece.kind, main.Component.SCORER)
        self.assertEqual(piece.value, main.Scorer.CHIPS_ADD)


    def test_gilded_scorer_is_defined_and_shop_available(self):
        self.assertIn(main.Scorer.GILDED, main.Scorer.ORDER)
        self.assertIn(main.Scorer.GILDED, main.Scorer.SHOP_ORDER)
        self.assertEqual(main.Scorer.name(main.Scorer.GILDED), "Gilded")
        # Its magnitude IS the rate it converts chips at (user request: "make
        # 'gilded''s proportion of converting 1/6 of chips into mult 0.2
        # instead, and make 0.2 its magnitude").
        self.assertEqual(main.Scorer.DEFAULT_AMOUNT[main.Scorer.GILDED], 0.2)
        self.assertGreater(main.COMPONENT_PRICES[(main.Component.SCORER, main.Scorer.GILDED)], 0)
        self.assertIn("0.2 of your current chips as mult",
                      main.scorer_description(main.Scorer.GILDED))


    def test_bomb_scorer_is_defined_and_shop_available(self):
        self.assertIn(main.Scorer.BOMB, main.Scorer.ORDER)
        self.assertIn(main.Scorer.BOMB, main.Scorer.SHOP_ORDER)
        self.assertEqual(main.Scorer.name(main.Scorer.BOMB), "Bomb")
        self.assertEqual(main.Scorer.DEFAULT_AMOUNT[main.Scorer.BOMB], 1)
        self.assertGreater(main.COMPONENT_PRICES[(main.Component.SCORER, main.Scorer.BOMB)], 0)
        desc = main.scorer_description(main.Scorer.BOMB)
        # It goes off on contact (user request: "make the 'bomb' scorer detonate
        # immediately when the marble touches it").
        self.assertIn("immediately", desc)
        self.assertIn("within 1", desc)


    def test_rigged_casino_reweights_random_blocks(self):
        # With the Rigged Casino card, Random blocks roll chips:mult:xMult at
        # 1:3:9 odds instead of the even thirds.
        self.game.cards.append(main.CardItem(main.Card.RIGGED_CASINO, 48))
        self._seat_cards()

        def trigger(roll):
            block = main.Block(0, 0, scorer=main.Scorer.RANDOM)
            self.game.grid[(0, 0)] = block
            marble = self._add_marble()
            marble.collisions_this_tick = [block]
            self.game.run_active = True
            with mock.patch.object(self.game.run_rng, "random",
                                   return_value=roll):
                self.game._handle_block_contacts([block])
            return block

        # roll 0.05 (< 1/13) -> +35 chips.
        self.game.score_chips = 100
        self.game.score_mult = 2
        trigger(0.05)
        self.assertEqual(self.game.score_chips, 135)
        # roll 0.2 (< 4/13) -> +5 mult.
        trigger(0.2)
        self.assertAlmostEqual(self.game.score_mult, 7)
        # roll 0.5 (>= 4/13) -> the favored xMult reward, paid on the touch like
        # the other two rewards (a scorer pays where it fires).
        self.game.score_mult = 2
        trigger(0.5)
        self.assertAlmostEqual(
            self.game.score_mult, 2 * (1 + main.MAGNITUDES.RANDOM_XMULT))
        self.assertEqual(self.game.run_xmult_pending, 1.0)


    def test_effective_scorer_is_defined_and_shop_available(self):
        self.assertIn(main.Scorer.EFFECTIVE, main.Scorer.ORDER)
        self.assertIn(main.Scorer.EFFECTIVE, main.Scorer.SHOP_ORDER)
        self.assertEqual(main.Scorer.name(main.Scorer.EFFECTIVE), "Effective")
        self.assertEqual(main.Scorer.DEFAULT_AMOUNT[main.Scorer.EFFECTIVE], 0.4)
        self.assertGreater(main.COMPONENT_PRICES[(main.Component.SCORER, main.Scorer.EFFECTIVE)], 0)
        self.assertIn("for each effect",
                      main.scorer_description(main.Scorer.EFFECTIVE))


    @unittest.skipUnless(hasattr(main, "Condition"), CONDITIONS_COMMENTED_OUT)
    def test_every_condition_and_component_has_a_price(self):
        # A component missing from COMPONENT_PRICES is priced 0, which makes it
        # free in the shop and, with no tier to read, drawn as Common.
        for condition in main.CONDITION_ORDER:
            price = main.COMPONENT_PRICES.get((main.Component.CONDITION, condition))
            self.assertIsNotNone(price,
                                 f"{main.Condition.name(condition)} has no price")
            self.assertGreater(price, 0,
                               f"{main.Condition.name(condition)} is priced 0")
            self.assertGreater(main.component_weight(main.Component.CONDITION, condition),
                               0)
        for shape in main.Shape.ORDER:
            self.assertGreater(main.COMPONENT_PRICES[(main.Component.SHAPE, shape)], 0)
        for effect in main.Effect.ORDER:
            self.assertGreater(main.COMPONENT_PRICES[(main.Component.EFFECT, effect)], 0)
        for scorer in main.Scorer.ORDER:
            self.assertGreater(main.COMPONENT_PRICES[(main.Component.SCORER, scorer)], 0)


    def test_shop_refresh_fails_without_enough_cash(self):
        self.game.cash = main.SHOP_REFRESH_COST - 1
        before = [item.name for item in self.game.shop.items]

        self.game._refresh_shop()

        self.assertEqual(self.game.cash, main.SHOP_REFRESH_COST - 1)
        self.assertEqual([item.name for item in self.game.shop.items], before)
        self.assertTrue(self.game.shop_message)


    def test_f_key_disassembles_selected_block(self):
        block = main.BlockItem(0, 0, main.Shape.CIRCLE, main.Effect.GRAVITY,
                               main.Scorer.CHIPS_ADD, 10, 20, "Circle +Chips")
        self.game.toolbox.items.clear()
        self.game.toolbox.add(block)
        self.game.selected_toolbox_item = block
        self.game.cash = 100

        self.game._disassemble_block()

        self.assertEqual(self.game.cash, 100 - main.DISASSEMBLE_COST)
        self.assertNotIn(block, self.game.toolbox.items)
        kinds = {item.kind for item in self.game.toolbox.items}
        self.assertEqual(kinds, {main.Component.SHAPE, main.Component.EFFECT, main.Component.SCORER})
        shapes = [item.value for item in self.game.toolbox.items if item.kind == main.Component.SHAPE]
        self.assertEqual(shapes, [main.Shape.CIRCLE])


    def test_f_key_disassembles_placed_block(self):
        placed = main.Block(2, 3, shape=main.Shape.RECT, effect=main.Effect.BOUNCY,
                            scorer=main.Scorer.CHIPS_ADD, scorer_amount=10)
        self.game.toolbox.items.clear()
        self.game.grid[(2, 3)] = placed
        self.game._select_placed_block(placed)
        self.game.cash = 100

        self.game._disassemble_block()

        self.assertNotIn((2, 3), self.game.grid)
        kinds = {item.kind for item in self.game.toolbox.items}
        self.assertEqual(kinds, {main.Component.SHAPE, main.Component.EFFECT, main.Component.SCORER})
        self.assertEqual(self.game.cash, 100 - main.DISASSEMBLE_COST)


    def test_disassemble_fails_without_enough_cash(self):
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 10, 20, "B")
        self.game.toolbox.items.clear()
        self.game.toolbox.add(block)
        self.game.selected_toolbox_item = block
        self.game.cash = main.DISASSEMBLE_COST - 1

        self.game._disassemble_block()

        self.assertEqual(self.game.cash, main.DISASSEMBLE_COST - 1)
        self.assertIn(block, self.game.toolbox.items)
        self.assertTrue(self.game.shop_message)


    def test_disassemble_requires_selected_block(self):
        self.game.cash = 100
        self.game.selected_toolbox_item = None
        self.game._disassemble_block()
        self.assertTrue(self.game.shop_message)


    def test_s_key_presses_disassemble_selected_block(self):
        self.game.toolbox.items.clear()
        block = main.BlockItem(0, 0, main.Shape.CIRCLE, main.Effect.GRAVITY,
                               main.Scorer.CHIPS_ADD, 10, 20, "Circle +Chips")
        self.game.toolbox.add(block)
        self.game.selected_toolbox_item = block
        self.game.cash = 100

        self._press(main.pygame.K_s)

        self.assertEqual(self.game.cash, 100 - main.DISASSEMBLE_COST)
        self.assertNotIn(block, self.game.toolbox.items)
        parts = [i for i in self.game.toolbox.items if i.kind != "block"]
        self.assertEqual(len(parts), 3)


    def test_clicking_a_shop_offer_selects_it_alongside_the_block(self):
        self._stock_shelf(3)
        self.game.toolbox.items.clear()
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 10, 20, "B")
        self.game.toolbox.add(block)
        self.game._equip_block(block)
        offer = self.game.shop.items[0]

        self._click(self._item_pos(offer))

        # A shop offer is an item like every other: the click turns ITS switch
        # on and leaves the block's alone, so the block stays the actor.
        self.assertTrue(self.game.is_item_selected(offer))
        self.assertTrue(self.game.is_item_selected(block))
        self.assertIs(self.game.selected_toolbox_item, block)


    def test_assembling_keeps_new_block_selected(self):
        self.game.toolbox.items.clear()
        shape_c = main.Component.shape_component(main.Shape.RECT, 0, "Rect")
        effect_c = main.Component.effect_component(main.Effect.BOUNCY, 0, "Bouncy")
        scorer_c = main.Component.scorer_component(main.Scorer.CHIPS_ADD, 10, 0, "+Chips")
        for component in (shape_c, effect_c, scorer_c):
            self.game.toolbox.add(component)
            self.game._use_component(component)

        self.game._assemble_block()

        # The fresh block stays in hand: the one just built is the one the
        # player is holding (it may already stand on the board — see
        # _finish_assembly — but it is the selection either way).
        self.assertTrue(self.game.has_selected)
        self.assertIsNotNone(self.game.selected_toolbox_item)
        self.assertIsInstance(self.game.selected_toolbox_item,
                              (main.Block, main.BlockItem))


    def test_info_target_at_finds_shop_items_and_board_items(self):
        self._stock_shelf(3)
        # A shop offer is an item lying on the board now, so hovering it reports
        # the shelf it belongs to rather than the board (see _info_target_at).
        shop = self.game.shop.items[0]
        target, source = self.game._info_target_at(self._item_pos(shop))
        self.assertIs(target, shop)
        self.assertEqual(source, "shop")

        # An owned item lies on a board square now, so hovering it reports the
        # board (see Game._info_target_at).
        owned = self.game.toolbox.items[0]
        target, source = self.game._info_target_at(self._item_pos(owned))
        self.assertIs(target, owned)
        self.assertEqual(source, "board")

        block = main.Block(2, 3, scorer=main.Scorer.CHIPS_ADD)
        self.game.grid[(2, 3)] = block
        target, source = self.game._info_target_at(self._grid_pos(2, 3))
        self.assertIs(target, block)
        self.assertEqual(source, "board")


    def test_right_clicking_shop_item_buys_it(self):
        self.game.toolbox.items.clear()
        # The shelf's slots are mixed now, and a pack can cost more than the
        # starting purse, so this puts a cheap offer on the shelf by hand
        # (a shape piece is the cheapest kind) and makes sure it is affordable.
        item = self.game.shop._offer_of(main.Pack.SHAPE, 1, main.SHOP_ITEM_ROW)
        self.game.shop.items = [item]
        self.game.cash = max(self.game.cash, self.game._buy_price(item) + 50)
        cash_before = self.game.cash

        self._right_click(self._item_pos(item))

        self.assertLess(self.game.cash, cash_before)  # right-click buys it
        self.assertTrue(self.game.shop_message)


    def test_left_clicking_shop_item_only_offers_to_move_it(self):
        # A locked offer is an item like any other: left-click picks it up (it
        # can be moved around the board), and only a right-click unlocks it.
        self.game.toolbox.items.clear()
        item = self.game.shop._offer_of(main.Pack.SHAPE, 1, main.SHOP_ITEM_ROW)
        self.game.shop.items = [item]
        self.game.cash = max(self.game.cash, self.game._buy_price(item) + 50)
        cash_before = self.game.cash

        self._click(self._item_pos(item))

        self.assertEqual(self.game.cash, cash_before)  # nothing bought
        self.assertTrue(self.game.is_item_selected(item))
        self.assertIn("right-click to buy", self.game.shop_message)


    def test_selling_selected_block_refunds_half_price(self):
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 10, 20, "Rect +Chips")
        self.game.toolbox.items.clear()
        self.game.toolbox.add(block)
        self.game._equip_block(block)  # select the block from the toolbox
        self.game.cash = 50

        self.game._sell_selected_item()

        self.assertEqual(self.game.cash, 50 + block.price // 2)
        self.assertNotIn(block, self.game.toolbox.items)
        self.assertIsNone(self.game.selected_toolbox_item)
        self.assertFalse(self.game.has_selected)
        self.assertTrue(self.game.shop_message)


    def test_selling_component_refunds_half_price(self):
        comp = main.Component.effect_component(main.Effect.BOUNCY)
        self.game.toolbox.items.clear()
        self.game.toolbox.add(comp)
        self.game.selected_toolbox_item = comp
        self.game.cash = 50

        self.game._sell_selected_item()

        self.assertEqual(self.game.cash, 50 + comp.price // 2)
        self.assertNotIn(comp, self.game.toolbox.items)
        self.assertIsNone(self.game.selected_toolbox_item)
        self.assertTrue(self.game.shop_message)


    def test_selling_without_selected_item_does_nothing(self):
        self.game.selected_toolbox_item = None
        self.game.cash = 50
        before = len(self.game.toolbox.items)

        self.game._sell_selected_item()

        self.assertEqual(self.game.cash, 50)
        self.assertEqual(len(self.game.toolbox.items), before)


    def test_b_key_sells_selected_block(self):
        self.game.toolbox.items.clear()
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 10, 20, "B")
        self.game.toolbox.add(block)
        self.game._equip_block(block)
        self.game.cash = 50

        self._press(main.pygame.K_b)

        self.assertEqual(self.game.cash, 50 + block.price // 2)
        self.assertNotIn(block, self.game.toolbox.items)
        self.assertIsNone(self.game.selected_toolbox_item)


    def test_b_key_sells_selected_component(self):
        comp = main.Component.effect_component(main.Effect.BOUNCY)
        self.game.toolbox.items.clear()
        self.game.toolbox.add(comp)
        self.game._select_toolbox_component(comp)
        self.game.cash = 50

        self._press(main.pygame.K_b)

        self.assertEqual(self.game.cash, 50 + comp.price // 2)
        self.assertNotIn(comp, self.game.toolbox.items)


    def test_clicking_owned_card_selects_it_for_selling(self):
        # Left-clicking an owned card selects it as the active item, so pressing
        # B sells it for half its original price. The card lies on a board square
        # (see Game.ensure_board_cells).
        card = _card_item(main.match_group_for_shape(main.Shape.PIPE),
                          main.Scorer.MULT_ADD)
        self.game.cards.append(card)
        self.game._on_item_gained(card)
        self._click(self._item_pos(card))
        self.assertIs(self.game.selected_toolbox_item, card)


    def test_b_key_sells_selected_card_for_half_price(self):
        card = _card_item(main.match_group_for_shape(main.Shape.PIPE),
                          main.Scorer.MULT_ADD)
        self.game.cards.append(card)
        self.game.cash = 50
        self.game.selected_toolbox_item = card

        self._press(main.pygame.K_b)

        self.assertNotIn(card, self.game.cards)
        self.assertEqual(self.game.cash, 50 + card.price // 2)
        self.assertIsNone(self.game.selected_toolbox_item)


    @unittest.skipUnless(hasattr(main, "Condition"), CONDITIONS_COMMENTED_OUT)
    def test_s_key_disassembles_splittable_card_into_halves(self):
        # Pressing S on a selected splittable card (e.g. Joker = START x
        # +Mult) pays $70 and returns its condition + scorer to the toolbox.
        self.game.toolbox.items.clear()
        card = main.CardItem(main.Card.JOKER, 20)
        self.game.cards.append(card)
        self.game.cash = 100
        self.game.selected_toolbox_item = card
        before = len(self.game.toolbox.items)

        self._press(main.pygame.K_s)

        self.assertNotIn(card, self.game.cards)
        self.assertEqual(self.game.cash, 100 - main.CARD_DISASSEMBLE_COST)
        self.assertIsNone(self.game.selected_toolbox_item)
        self.assertEqual(len(self.game.toolbox.items), before + 2)
        kinds = sorted(i.kind for i in self.game.toolbox.items)
        self.assertEqual(kinds, ["condition", "scorer"])
        condition = next(i for i in self.game.toolbox.items if i.kind == "condition")
        scorer = next(i for i in self.game.toolbox.items if i.kind == "scorer")
        self.assertEqual(condition.value, main.Condition.START)
        self.assertEqual(scorer.value, main.Scorer.MULT_ADD)


    @unittest.skipUnless(hasattr(main, "Condition"), CONDITIONS_COMMENTED_OUT)
    def test_s_key_cannot_disassemble_whole_card(self):
        # Whole cards (ERR 404 / Blueprint / Showman) have no halves to split.
        card = main.CardItem(main.Card.BLUEPRINT, 35)
        self.game.cards.append(card)
        self.game.cash = 100
        self.game.selected_toolbox_item = card
        self._press(main.pygame.K_s)
        self.assertIn(card, self.game.cards)
        self.assertEqual(self.game.cash, 100)
        self.assertIn("cannot be split", self.game.shop_message)


    @unittest.skipUnless(hasattr(main, "Condition"), CONDITIONS_COMMENTED_OUT)
    def test_s_key_card_disassemble_requires_cash(self):
        card = main.CardItem(main.Card.JOKER, 20)
        self.game.cards.append(card)
        self.game.cash = main.CARD_DISASSEMBLE_COST - 1
        self.game.selected_toolbox_item = card
        self._press(main.pygame.K_s)
        self.assertIn(card, self.game.cards)  # nothing happened
        self.assertEqual(self.game.cash, main.CARD_DISASSEMBLE_COST - 1)
        self.assertIn("Need $", self.game.shop_message)


    def test_assembling_only_a_scorer_rolls_a_shape(self):
        # A lone +Chips scorer assembles a +Chips block: the effect defaults to
        # None, and the SHAPE is ROLLED from the whole catalogue by rarity (user
        # request: "when the player creates a block, that block gets a random
        # shape from among all shapes, with shapes that have a higher rarity
        # being less likely to occur").
        self.game.toolbox.items.clear()
        scorer = main.Component.scorer_component(main.Scorer.CHIPS_ADD, 10, 0, "+Chips")
        self.game.toolbox.add(scorer)
        self.game._use_component(scorer)

        self.game._assemble_block()

        blocks = [i for i in self.game.toolbox.items if i.kind == "block"]
        self.assertEqual(len(blocks), 1)
        self.assertIn(blocks[0].shape, main.Shape.ORDER)      # rolled shape
        self.assertEqual(blocks[0].effect, main.Effect.NONE)  # default effect
        self.assertEqual(blocks[0].scorer, main.Scorer.CHIPS_ADD)
        self.assertEqual(blocks[0].scorer_amount, 10)
        self.assertNotIn(scorer, self.game.toolbox.items)  # consumed
        # The block is worth 75% of its parts, and the +Chips piece is priced
        # for its OWN magnitude (10 chips, well below the 30 average, is a
        # cheap scorer). The rolled shape is not a part the player paid for.
        self.assertEqual(
            blocks[0].price, int(main.scorer_component_price(main.Scorer.CHIPS_ADD) * 0.75))

    def test_a_rolled_shape_comes_from_the_whole_catalogue(self):
        # The roll covers every shape (Rect included) and is weighted by tier,
        # so a board's worth of builds turns up more than one shape and the plain
        # ones come up more often than a Key or a Lock.
        main.random.seed(424242)
        counts = {shape: 0 for shape in main.Shape.ORDER}
        for _ in range(2000):
            counts[main.rolling.roll_shape()] += 1
        self.assertEqual(set(counts), set(main.Shape.ORDER))
        self.assertTrue(all(counts.values()), "a shape never came up")
        self.assertGreater(counts[main.Shape.RECT], counts[main.Shape.KEY])
        self.assertGreater(counts[main.Shape.RECT], counts[main.Shape.LOCK])


    def test_assembling_partial_parts_defaults_the_rest(self):
        # A lone effect makes a block with that effect and no scorer; its shape
        # is rolled (see _assemble_block).
        self.game.toolbox.items.clear()
        eff = main.Component.effect_component(main.Effect.BOUNCY)
        self.game.toolbox.add(eff)
        self.game._use_component(eff)
        self.game._assemble_block()
        blocks = [i for i in self.game.toolbox.items if i.kind == "block"]
        self.assertEqual(len(blocks), 1)
        self.assertIn(blocks[0].shape, main.Shape.ORDER)      # rolled shape
        self.assertEqual(blocks[0].effect, main.Effect.BOUNCY)
        self.assertEqual(blocks[0].scorer, main.Scorer.NONE)  # default scorer

        # A lone shape makes a plain effect-less, scorer-less block of it.
        self.game.toolbox.items.clear()
        shape_c = main.Component.shape_component(main.Shape.SLOPE)
        self.game.toolbox.add(shape_c)
        self.game._use_component(shape_c)
        self.game._assemble_block()
        blocks = [i for i in self.game.toolbox.items if i.kind == "block"]
        self.assertEqual(len(blocks), 1)
        self.assertEqual(blocks[0].shape, main.Shape.SLOPE)
        self.assertEqual(blocks[0].effect, main.Effect.NONE)
        self.assertEqual(blocks[0].scorer, main.Scorer.NONE)


    def test_s_key_assembles_when_components_assigned(self):
        self.game.toolbox.items.clear()
        shape_c = main.Component.shape_component(main.Shape.RECT, 0, "Rect")
        effect_c = main.Component.effect_component(main.Effect.BOUNCY, 0, "Bouncy")
        scorer = main.Component.scorer_component(main.Scorer.CHIPS_ADD, 10, 0, "+Chips")
        for component in (shape_c, effect_c, scorer):
            self.game.toolbox.add(component)
            self.game._use_component(component)

        self._press(main.pygame.K_s)

        blocks = [i for i in self.game.toolbox.items if i.kind == "block"]
        self.assertEqual(len(blocks), 1)
        self.assertEqual(blocks[0].effect, main.Effect.BOUNCY)
        self.assertTrue(self.game.has_selected)  # the fresh block is equipped
        # Assigned components were consumed by assembly.
        self.assertNotIn(shape_c, self.game.toolbox.items)
        self.assertNotIn(effect_c, self.game.toolbox.items)
        self.assertNotIn(scorer, self.game.toolbox.items)


    def test_s_key_disassembles_when_block_selected(self):
        self.game.toolbox.items.clear()
        block = main.BlockItem(0, 0, main.Shape.CIRCLE, main.Effect.GRAVITY,
                               main.Scorer.CHIPS_ADD, 10, 20, "Circle +Chips")
        self.game.toolbox.add(block)
        self.game.selected_toolbox_item = block
        self.game.cash = 100

        self._press(main.pygame.K_s)

        self.assertEqual(self.game.cash, 100 - main.DISASSEMBLE_COST)
        self.assertNotIn(block, self.game.toolbox.items)
        self.assertEqual(len([i for i in self.game.toolbox.items if i.kind != "block"]), 3)


    def test_s_key_with_nothing_opens_the_shape_popup_and_builds_the_pick(self):
        # User request: "when the player assembles a block with no scorer or
        # effects by just pressing s with nothing selected, create a pop-up using
        # the same code as that of a pack, and allow the player to assemble that
        # block with any shape of their choice and with no effects or scorer."
        # So S opens a pack (see Game._open_shape_pick) whose options are every
        # shape in the game, and keeping one assembles the plain block with that
        # shape: no effects, no scorer, worth nothing (the free defaults).
        self.game.toolbox.items.clear()
        self.game.selected_toolbox_item = None
        self.game._clear_assigned_parts()

        self._press(main.pygame.K_s)

        pack = self.game.open_pack
        self.assertIsNotNone(pack)
        self.assertEqual(pack.pack_type, main.SHAPE_PICK_PACK)
        self.assertEqual([option.value for option in pack.options],
                         list(main.Shape.ORDER))
        self.assertEqual(self.game.pack_keep(pack), 1)
        # Nothing has been built yet: the player is choosing the shape.
        self.assertEqual([i for i in self.game.toolbox.items if i.kind == "block"],
                         [])
        # Keep the Slope: the pop-up closes and the block is built with it.
        index = [option.value for option in pack.options].index(main.Shape.SLOPE)
        self._click(main.ui.pack_option_rects(self.game)[index].center)

        self.assertIsNone(self.game.open_pack)
        blocks = [i for i in self.game.toolbox.items if i.kind == "block"]
        self.assertEqual(len(blocks), 1)
        self.assertEqual(blocks[0].shape, main.Shape.SLOPE)
        self.assertEqual(blocks[0].effect, main.Effect.NONE)
        self.assertEqual(blocks[0].scorer, main.Scorer.NONE)
        self.assertEqual(blocks[0].price, 0)  # free defaults are worth nothing

    def test_the_shape_popup_can_be_cancelled(self):
        # The pop-up's one button is CANCEL (see ui.pack_button_label): every
        # shape is on the table, so there is no reroll and no rest to skip, and
        # cancelling builds nothing.
        self.game.toolbox.items.clear()
        self.game.selected_toolbox_item = None
        self.game._clear_assigned_parts()
        self._press(main.pygame.K_s)

        self.assertEqual(sorted(main.ui.pack_footer_rects(self.game)), ["skip"])
        self.assertIsNone(main.ui.pack_reroll_rect(self.game))
        self.assertEqual(main.ui.pack_button_label(self.game, "skip"), "CANCEL")
        self._click(main.ui.pack_skip_rect(self.game).center)

        self.assertIsNone(self.game.open_pack)
        self.assertEqual([i for i in self.game.toolbox.items if i.kind == "block"],
                         [])
        self.assertIn("no shape picked", self.game.shop_message)

    def test_the_shape_popup_lays_every_shape_out_on_the_screen(self):
        # The pop-up is the pack overlay's own panel (see ui.draw_pack_overlay),
        # with the shapes in a wide row so the panel stays on the screen.
        self.game.selected_toolbox_item = None
        self.game._clear_assigned_parts()
        self.game._open_shape_pick()

        panel = main.ui.pack_panel_rect(self.game)
        rects = main.ui.pack_option_rects(self.game)
        self.assertEqual(len(rects), len(main.Shape.ORDER))
        self.assertLessEqual(panel.top, panel.bottom)
        self.assertTrue(main.pygame.Rect(0, 0, main.SCREEN_WIDTH,
                                         main.SCREEN_HEIGHT).contains(panel))
        for rect in rects:
            self.assertTrue(panel.contains(rect))
        # Every shape's own cell: the hit test maps a click back to its option.
        self.assertEqual(self.game.pack_option_at(rects[0].center), 0)
        self.assertEqual(self.game.pack_option_at(rects[-1].center),
                         len(main.Shape.ORDER) - 1)
        main.ui.draw_pack_overlay(self.game)
        self.game.open_pack = None

    def test_the_shape_popup_does_not_open_over_another_pack(self):
        # One pack owns the screen at a time: S with nothing selected while a
        # real pack is open refuses rather than replacing its options.
        pack = self.game.shop._roll_pack(main.Pack.EFFECT, main.Pack.NORMAL)
        self.game.open_pack = pack
        self.game.selected_toolbox_item = None
        self.game._clear_assigned_parts()

        self.assertFalse(self.game._open_shape_pick())

        self.assertIs(self.game.open_pack, pack)
        self.assertIn("Finish the open pack", self.game.shop_message)
        self.game.open_pack = None


    def test_selecting_component_assigns_it_to_the_next_block(self):
        comp = main.Component.shape_component(main.Shape.SLOPE)
        self.game.toolbox.items.clear()
        self.game.toolbox.add(comp)

        self.game._select_toolbox_component(comp)

        self.assertIs(self.game.selected_toolbox_item, comp)
        self.assertIs(self.game.assigned_part(main.Component.SHAPE), comp)
        self.assertIn(comp, self.game.toolbox.items)  # stays in the toolbox
        self.assertFalse(self.game.has_selected)


    def test_selling_assigned_component_refunds_half_and_unassigns(self):
        comp = main.Component.shape_component(main.Shape.SLOPE)
        self.game.toolbox.items.clear()
        self.game.toolbox.add(comp)
        self.game._select_toolbox_component(comp)
        self.game.cash = 50

        self.game._sell_selected_item()

        self.assertEqual(self.game.cash, 50 + comp.price // 2)
        self.assertIsNone(self.game.assigned_part(main.Component.SHAPE))
        self.assertIsNone(self.game.selected_toolbox_item)
        self.assertTrue(self.game.shop_message)


    def test_a_part_is_assigned_when_any_part_is_picked(self):
        # Any single part — a shape, an effect, or a scorer — is enough for S
        # to assemble: the missing parts become the free defaults.
        self.game._clear_assigned_parts()
        self.assertFalse(self.game.has_assigned_parts())
        self.game._use_component(
            main.Component.shape_component(main.Shape.RECT))
        self.assertTrue(self.game.has_assigned_parts())
        self.game._clear_assigned_parts()
        self.game._use_component(
            main.Component.effect_component(main.Effect.BOUNCY))
        self.assertTrue(self.game.has_assigned_parts())
        self.game._clear_assigned_parts()
        self.game._use_component(
            main.Component.scorer_component(main.Scorer.CHIPS_ADD, 10))
        self.assertTrue(self.game.has_assigned_parts())


    def test_buying_component_adds_to_toolbox_and_deducts_cash(self):
        component = self.game.shop._offer_of(main.Pack.EFFECT, 1,
                                             main.SHOP_ITEM_ROW)
        self.assertEqual(component.kind, main.Component.EFFECT)
        self.game.shop.items = [component]
        self.game.cash = 1000

        self.game._buy_shop_item(component)

        # The offer itself becomes the player's component, unlocked where it lay,
        # and no locked copy of it is left on the shelf (see Game._unlock_offer).
        owned = [i for i in self.game.toolbox.items
                 if i.kind == component.kind and i.value == component.value]
        self.assertEqual(len(owned), 1)
        self.assertIs(owned[0], component)
        self.assertNotIn(component, self.game.shop.items)
        self.assertEqual(self.game.cash, 1000 - component.price)


    def test_buying_an_effect_unlocks_it_where_it_lay(self):
        # The reported case: buy an effect offer and THAT tile is the player's —
        # unlocked, in the same place on the board, with no locked copy of the
        # effect left for sale anywhere (user request: "if I buy a shrinking
        # effect, that shop item should become unlocked, stay in the same place on
        # the board as where it was bought, and no locked ... shop item should
        # exist anymore").
        self.game.cash = 1000
        offer = self.game.shop._offer_of(main.Pack.EFFECT, 1,
                                         main.SHOP_ITEM_ROW)
        self.game.shop.items = [offer]
        self.game.ensure_board_cells()
        home = self.game.item_cell(offer)
        self.assertIsNotNone(home)
        self.assertTrue(self.game.is_shop_offer(offer))

        self.game._buy_shop_item(offer)

        self.assertFalse(self.game.is_shop_offer(offer))
        self.assertTrue(self.game.owns_item(offer))
        self.assertEqual(self.game.item_cell(offer), home)
        self.assertIs(self.game.item_at_cell(home), offer)
        self.assertIsNone(self.game.shop.offer_at_cell(home))
        self.assertEqual([item for item in self.game.shop.items
                          if getattr(item, "kind", None) == main.Component.EFFECT
                          and item.value == offer.value], [])


    def test_shop_purchase_fails_without_enough_cash(self):
        self._stock_shelf(3)
        item = self.game.shop.items[0]
        self.game.cash = item.price - 1

        self.game._buy_shop_item(item)

        self.assertEqual(self.game.cash, item.price - 1)
        self.assertTrue(self.game.shop_message)


    def test_buying_plays_coin_sound(self):
        self._stock_shelf(2, 1)  # a pack is on sale
        # Every successful purchase clinks coins. A structure is free and is not
        # bought at all, so the thing bought here is a pack.
        component = next(item for item in self.game.shop.items
                         if item.kind == "pack")
        self.game.cash = 1000
        with mock.patch("main.sounds.play_coin") as play:
            self.game._buy_shop_item(component)
        play.assert_called_once()


    def test_buying_without_enough_cash_does_not_play_sound(self):
        self._stock_shelf(3)
        # A failed purchase (not enough cash) makes no coin sound.
        item = self.game.shop.items[0]
        self.game.cash = 0
        with mock.patch("main.sounds.play_coin") as play:
            self.game._buy_shop_item(item)
        play.assert_not_called()


    def test_assembling_plays_mech_sound(self):
        # Assembling a block whirs and crunches.
        self.game.toolbox.items.clear()
        shape_c = main.Component.shape_component(main.Shape.RECT, 0, "Rect")
        effect_c = main.Component.effect_component(main.Effect.BOUNCY, 0, "Bouncy")
        scorer = main.Component.scorer_component(main.Scorer.CHIPS_ADD, 10, 0, "+Chips")
        for component in (shape_c, effect_c, scorer):
            self.game.toolbox.add(component)
            self.game._use_component(component)
        with mock.patch("main.sounds.play_mech") as play:
            self.game._assemble_block()
        play.assert_called_once()


    def test_disassembling_plays_mech_sound(self):
        # Disassembling a block whirs and crunches too.
        self.game.toolbox.items.clear()
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 10, 50, "Rect +Chips")
        self.game.toolbox.add(block)
        self.game.selected_toolbox_item = block
        self.game.cash = 1000
        with mock.patch("main.sounds.play_mech") as play:
            self.game._disassemble_block()
        play.assert_called_once()


    def test_shop_item_at_hits_item_cell(self):
        self._stock_shelf(3)
        item = self.game.shop.items[0]

        self.assertIs(self.game.shop.item_at(self._item_pos(item)), item)
        # A point outside the board (the top bar) hits no offer at all.
        self.assertIsNone(self.game.shop.item_at((5, 5)))


    def test_reseating_a_shelf_seats_offers_and_packs_in_the_layouts_cells(self):
        # The cells belong to the layout, not to the save: offers are seated in
        # the offer row, packs in the pack row beside the Board Unit, and
        # anything past those two rows fills the rows below them — so whatever a
        # save hands back, every offer lands in a cell this shelf HAS (see
        # Shop.reseat).
        shop = self.game.shop
        shop.items = ([main.Component.shape_component(main.Shape.PIPE)
                       for _ in range(main.SHOP_ITEM_SLOTS + 2)]
                      + [shop._roll_pack(main.Pack.SHAPE,
                                         random.choice(main.Pack.SIZE_ORDER))
                         for _ in range(main.SHOP_PACK_SLOTS + 1)])
        shop.reseat()

        offers = [i for i in shop.items if i.kind != "pack"]
        packs = [i for i in shop.items if i.kind == "pack"]
        bonus = shop._bonus_cells()
        self.assertEqual([(i.col, i.row) for i in offers],
                         [(1 + n, main.SHOP_ITEM_ROW)
                          for n in range(main.SHOP_ITEM_SLOTS)] + bonus[:2])
        self.assertEqual([(i.col, i.row) for i in packs],
                         [(main.SHOP_PACK_COL + n, main.SHOP_PACK_ROW)
                          for n in range(main.SHOP_PACK_SLOTS)] + bonus[2:3])
        for item in shop.items:
            self.assertLess(item.col, shop.cols)
            self.assertLess(item.row, shop.rows)
            self.assertIs(shop.offer_at_cell(self._item_cell(item)), item)


    def test_a_shelf_with_more_offers_than_the_panel_can_hold_keeps_only_what_fits(self):
        # An older save can hold more offers than this shelf has cells for, and
        # Picky can bank more bonus slots than it has room for: the shelf keeps
        # the ones it can draw and drops the rest, rather than keeping offers in
        # cells outside the panel where nothing could see or click them.
        shop = self.game.shop
        shop.items = [main.CardItem(main.Card.GARDEN, 36)
                      for _ in range(3 * shop.cols * shop.rows)]
        shop.reseat()

        self.assertEqual(len(shop.items),
                         main.SHOP_ITEM_SLOTS + len(shop._bonus_cells()))
        cells = [(i.col, i.row) for i in shop.items]
        self.assertEqual(len(set(cells)), len(cells))
        self.assertTrue(all(0 < col < shop.cols and 0 <= row < shop.rows
                            for col, row in cells))
        self.assertTrue(all(shop.offer_at_cell(self._item_cell(item)) is item
                            for item in shop.items))


    def test_shop_never_offers_the_free_default_parts(self):
        # The Rect shape, None effect, and None scorer are assembly defaults,
        # so they are never dealt as loose components (blocks may still use
        # them — a plain wall is a legitimately useful pre-built block).
        for _ in range(200):
            for source, default in ((main.Pack.SHAPE, main.Shape.RECT),
                                    (main.Pack.EFFECT, main.Effect.NONE),
                                    (main.Pack.SCORER, main.Scorer.NONE)):
                # parts_only: a scorer pack may deal a run ROLE, which comes
                # back as a ready-made block and has no .value to compare.
                offer = self.game.shop._offer_of(source, 0, 0, parts_only=True)
                self.assertNotEqual(offer.value, default)

    def test_a_card_pack_deals_real_cards_and_never_one_twice(self):
        # Cards come out of card packs now (the shelf sells structures), and a
        # pack never deals the same card twice: its roller keeps each option off
        # the ones already dealt (see Shop._roll_pack_option).
        seen = set()
        for _ in range(60):
            pack = self.game.shop._roll_pack(main.Pack.CARD, 2)
            cards = list(pack.options)
            self.assertTrue(cards)
            for item in cards:
                self.assertEqual(item.kind, "card")
                self.assertGreaterEqual(item.value, 0)
            self.assertEqual(len({c.value for c in cards}), len(cards))
            seen |= {c.value for c in cards}
        # Whole cards and match-group cards both turn up.
        self.assertTrue(seen & set(main.Card.ORDER))

    def test_a_card_pack_never_deals_the_same_card_twice(self):
        # The pack's roller keeps each option off the ones already dealt (see
        # Shop._roll_pack_option), so a jumbo card pack is five different cards.
        for _ in range(40):
            pack = self.game.shop._roll_pack(main.Pack.CARD, 2)
            values = [option.value for option in pack.options]
            self.assertEqual(len(set(values)), len(values))

    def test_new_shapes_have_names_descriptions_and_prices(self):
        # Each new shape is a first-class component: named, described, priced.
        for shape in self._new_shapes():
            self.assertIn(shape, main.Shape.ORDER)
            self.assertNotEqual(main.Shape.name(shape), "Unknown")
            self.assertTrue(main.shape_description(shape))
            self.assertGreater(
                main.COMPONENT_PRICES[(main.Component.SHAPE, shape)], 0)


    def test_new_effects_have_names_descriptions_and_prices(self):
        # Each new effect is a first-class component: named, described, priced,
        # and available to random shop blocks (REAL_ORDER).
        for effect in self._new_effects():
            self.assertIn(effect, main.Effect.REAL_ORDER)
            self.assertNotEqual(main.Effect.name(effect), "Unknown")
            self.assertTrue(main.effect_description(effect))
            self.assertGreater(
                main.COMPONENT_PRICES[(main.Component.EFFECT, effect)], 0)
        # The splitter is the expensive one, priced at $124.
        self.assertEqual(
            main.COMPONENT_PRICES[(main.Component.EFFECT, main.Effect.SPLITTER)], 124)


    @unittest.skipUnless(hasattr(main, "Condition"), CONDITIONS_COMMENTED_OUT)
    def test_shop_offers_two_conditions_next_to_cards(self):
        # Two random conditions sit next to the two whole cards in the shop.
        conds = [i for i in self.game.shop.items if i.kind == main.Component.CONDITION]
        self.assertEqual(len(conds), 2)
        self.assertTrue(all(i.row == 3 for i in conds))
        self.assertTrue(all(i.value in main.CONDITION_ORDER for i in conds))


    @unittest.skipUnless(hasattr(main, "Condition"), CONDITIONS_COMMENTED_OUT)
    def test_buying_condition_adds_to_toolbox_and_discovers(self):
        # Buying a condition puts it in the toolbox and reveals it.
        self.game.cash = 1000
        cond = next(i for i in self.game.shop.items
                    if i.kind == main.Component.CONDITION)
        self.game._buy_shop_item(cond)
        self.assertIn(cond, self.game.toolbox.items)
        self.assertTrue(collection.is_condition_discovered(cond.value))
        self.assertTrue(any(p.title == "New condition" for p in self.game.popups))


    @unittest.skipUnless(hasattr(main, "Condition"), CONDITIONS_COMMENTED_OUT)
    def test_buying_splittable_card_reveals_its_halves(self):
        # Buying a whole splittable card (Joker) reveals its condition + scorer
        # halves instead of the card itself.
        self.game.cash = 1000
        self.game._buy_shop_item(main.CardItem(main.Card.JOKER, 20))
        self.assertFalse(collection.is_card_discovered(main.Card.JOKER))
        condition, scorer = main.splittable_card_condition_scorer(main.Card.JOKER)
        self.assertEqual(condition, main.Condition.START)
        self.assertEqual(scorer, main.Scorer.MULT_ADD)
        self.assertTrue(collection.is_condition_discovered(condition))
        self.assertTrue(collection.is_component_discovered(main.Component.SCORER, scorer))
        self.assertTrue(any(p.title == "New condition" for p in self.game.popups))


    def test_shop_can_offer_grid_only_prebuilt_cards(self):
        # Over many rolls a card pack's options include derived grid cards that
        # were never in the old fixed catalog, proving pre-built splittable
        # cards can carry any scorer.
        seen = set()
        for _ in range(200):
            seen.add(self.game.shop._offer_of(main.Pack.CARD, 0, 0).value)
        grid_only = [v for v in seen if v not in main.Card.ORDER]
        self.assertTrue(grid_only)

    def test_fresh_card_deals_a_reroll_card_on_matching_collision(self):
        value = _group_card(main.match_group_for_shape(main.Shape.PIPE),
                            main.Scorer.FRESH)
        self.game.cards.append(main.CardItem(value, 40))
        self._seat_cards()
        pipe = main.Block(0, 0, shape=main.Shape.PIPE, scorer=main.Scorer.NONE)
        self._card_fire(pipe)
        self.assertEqual(len(self._reroll_cards()), 1)
        self.assertIsNotNone(self.game.item_cell(self._reroll_cards()[0]))


    def test_voyager_scorer_is_defined_and_shop_available(self):
        self.assertIn(main.Scorer.VOYAGER, main.Scorer.ORDER)
        self.assertIn(main.Scorer.VOYAGER, main.Scorer.SHOP_ORDER)
        self.assertEqual(main.Scorer.name(main.Scorer.VOYAGER), "Voyager")
        self.assertGreater(main.COMPONENT_PRICES[(main.Component.SCORER, main.Scorer.VOYAGER)], 0)
        # The magnitude is the mult per PIXEL of travel, rolled around 0.007
        # (user request: "voyager: 0.007 instead of 0.01").
        self.assertAlmostEqual(main.Scorer.DEFAULT_AMOUNT[main.Scorer.VOYAGER], 0.007)
        desc = main.scorer_description(main.Scorer.VOYAGER, 0.007)
        self.assertIn("traveled", desc.lower())
        self.assertIn("0.007 mult", desc)
        self.assertIn("pixel", desc.lower())
        # Voyager is also a card scorer: every match group can offer it (a card
        # that adds mult from the run's total travel).
        self.assertIn(main.Scorer.VOYAGER, components.CARD_SCORERS)
        self.assertIn(main.Scorer.VOYAGER, components.FLAT_CARD_SCORERS)
        group = main.match_group_for_shape(main.Shape.PIPE)
        value = main.match_group_card(group, main.Scorer.VOYAGER)
        self.assertGreaterEqual(value, components.MATCH_GROUP_CARD_OFFSET)
        self.assertEqual(components.match_group_card_meta(value),
                         (group, main.Scorer.VOYAGER))


    def test_summit_scorer_is_defined_and_shop_available(self):
        self.assertIn(main.Scorer.SUMMIT, main.Scorer.ORDER)
        self.assertIn(main.Scorer.SUMMIT, main.Scorer.SHOP_ORDER)
        self.assertEqual(main.Scorer.name(main.Scorer.SUMMIT), "Summit")
        self.assertAlmostEqual(main.Scorer.DEFAULT_AMOUNT[main.Scorer.SUMMIT], 0.75)
        self.assertGreater(main.COMPONENT_PRICES[(main.Component.SCORER, main.Scorer.SUMMIT)], 0)
        self.assertIn("above the lowest start block",
                      main.scorer_description(main.Scorer.SUMMIT, 0.75).lower())
        # Summit is also a card scorer: every match group can offer it (the card
        # measures how far the triggering block stands above the Start block).
        self.assertIn(main.Scorer.SUMMIT, components.CARD_SCORERS)
        self.assertIn(main.Scorer.SUMMIT, components.FLAT_CARD_SCORERS)
        group = main.match_group_for_shape(main.Shape.PIPE)
        value = main.match_group_card(group, main.Scorer.SUMMIT)
        self.assertGreaterEqual(value, components.MATCH_GROUP_CARD_OFFSET)
        self.assertEqual(components.match_group_card_meta(value),
                         (group, main.Scorer.SUMMIT))


    def test_airball_scorer_is_defined_and_shop_available(self):
        self.assertIn(main.Scorer.AIRBALL, main.Scorer.ORDER)
        self.assertIn(main.Scorer.AIRBALL, main.Scorer.SHOP_ORDER)
        self.assertEqual(main.Scorer.name(main.Scorer.AIRBALL), "Airball")
        self.assertEqual(main.Scorer.DEFAULT_AMOUNT[main.Scorer.AIRBALL], 8)
        self.assertGreater(main.COMPONENT_PRICES[(main.Component.SCORER, main.Scorer.AIRBALL)], 0)
        self.assertIn("airborne", main.scorer_description(main.Scorer.AIRBALL, 8).lower())
        # Airball is also a card scorer (every match group can offer it; the
        # card rewards the touching marble's air streak).
        self.assertIn(main.Scorer.AIRBALL, components.CARD_SCORERS)
        self.assertIn(main.Scorer.AIRBALL, components.FLAT_CARD_SCORERS)
        group = main.match_group_for_shape(main.Shape.PIPE)
        value = main.match_group_card(group, main.Scorer.AIRBALL)
        self.assertGreaterEqual(value, components.MATCH_GROUP_CARD_OFFSET)
        self.assertEqual(components.match_group_card_meta(value),
                         (group, main.Scorer.AIRBALL))
        # A match-group card's glyph is its GROUP's (not the scorer's), so this
        # Pipe card carries the Pipe group's glyph.
        self.assertEqual(main.Card.GLYPHS.get(value),
                         components.match_group_glyph(group))
        # ... and its face color is the scorer's own color.
        self.assertEqual(main.Card.COLORS[value], main.Scorer.color(main.Scorer.AIRBALL))


    def test_satanic_scorer_is_defined_and_shop_available(self):
        self.assertIn(main.Scorer.SATANIC, main.Scorer.ORDER)
        self.assertIn(main.Scorer.SATANIC, main.Scorer.SHOP_ORDER)
        self.assertEqual(main.Scorer.name(main.Scorer.SATANIC), "Satanic")
        self.assertAlmostEqual(main.Scorer.DEFAULT_AMOUNT[main.Scorer.SATANIC], 6.66)
        self.assertGreater(main.COMPONENT_PRICES[(main.Component.SCORER, main.Scorer.SATANIC)], 0)
        self.assertIn("destroyed", main.scorer_description(main.Scorer.SATANIC).lower())
        # A Satanic CARD says it is destroyed after one run (the block's own
        # description is about a marble leaving it).
        card_desc = main.Card.description(main.match_group_card(
            main.match_group_for_shape(main.Shape.PIPE), main.Scorer.SATANIC))
        self.assertIn("x6.66 mult", card_desc)
        self.assertIn("destroyed after one level", card_desc)
        # Satanic is also a card scorer: every match group can offer it (its
        # card is destroyed after a run).
        self.assertIn(main.Scorer.SATANIC, components.CARD_SCORERS)
        self.assertIn(main.Scorer.SATANIC, components.FLAT_CARD_SCORERS)
        group = main.match_group_for_shape(main.Shape.PIPE)
        value = main.match_group_card(group, main.Scorer.SATANIC)
        self.assertGreaterEqual(value, components.MATCH_GROUP_CARD_OFFSET)
        self.assertEqual(components.match_group_card_meta(value),
                         (group, main.Scorer.SATANIC))


    def test_magnitude_card_prices_scale_with_scorer_and_condition(self):
        # A magnitude card's price is its condition + scorer price, so +Chips
        # is cheapest and xMult most expensive for one condition, while the
        # condition price runs INVERSELY to the component it matches.
        pipe = main.Shape.PIPE
        pipe_chips = main.Card.PRICES[_shape_card_value(pipe, main.Scorer.CHIPS_ADD)]
        pipe_mult = main.Card.PRICES[_shape_card_value(pipe, main.Scorer.MULT_ADD)]
        pipe_xmult = main.Card.PRICES[_shape_card_value(pipe, main.Scorer.MULT_MUL)]
        self.assertLess(pipe_chips, pipe_mult)
        self.assertLess(pipe_mult, pipe_xmult)
        # A pricey effect (Portal, $42 > Bouncy, $28) has the CHEAPER condition,
        # so its magnitude card is cheaper than the cheaper effect's card.
        bouncy = main.Card.PRICES[_effect_card_value(main.Effect.BOUNCY, main.Scorer.MULT_ADD)]
        portal = main.Card.PRICES[_effect_card_value(main.Effect.PORTAL, main.Scorer.MULT_ADD)]
        self.assertGreater(bouncy, portal)
        # The same inversion holds for shapes: Circle ($8) is cheaper than Pipe
        # Bend ($12), so its condition - and its card - costs more.
        circle = main.Card.PRICES[_shape_card_value(main.Shape.CIRCLE, main.Scorer.MULT_MUL)]
        pipe_bend = main.Card.PRICES[_shape_card_value(main.Shape.PIPE_BEND, main.Scorer.MULT_MUL)]
        self.assertGreater(circle, pipe_bend)


    @unittest.skipUnless(hasattr(main, "Condition"), CONDITIONS_COMMENTED_OUT)
    def test_condition_prices_run_inversely_to_their_component(self):
        # A shape/effect collision condition costs the inverse of the component
        # it matches: the cheapest block's condition is the dearest, and the
        # pricey Splitter's condition is the cheapest — never free.
        def shape_cond(shape):
            return main.COMPONENT_PRICES[
                (main.Component.CONDITION,
                 main.Condition.SHAPE_BASE + main.Shape.ORDER.index(shape))]

        def effect_cond(effect):
            return main.COMPONENT_PRICES[
                (main.Component.CONDITION,
                 main.Condition.EFFECT_BASE + main.Effect.ORDER.index(effect))]

        rect_price = main.COMPONENT_PRICES[(main.Component.SHAPE, main.Shape.RECT)]
        splitter_price = main.COMPONENT_PRICES[(main.Component.EFFECT,
                                                main.Effect.SPLITTER)]
        self.assertGreater(shape_cond(main.Shape.RECT), rect_price)
        self.assertLess(effect_cond(main.Effect.SPLITTER), splitter_price)
        self.assertLess(effect_cond(main.Effect.SPLITTER),
                        effect_cond(main.Effect.BOUNCY))
        self.assertGreater(shape_cond(main.Shape.PEG),
                           shape_cond(main.Shape.LINE))
        # The relation holds across the whole table, with a floor under it.
        pairs = [(main.COMPONENT_PRICES[(main.Component.SHAPE, shape)],
                  shape_cond(shape)) for shape in main.Shape.ORDER]
        pairs += [(main.COMPONENT_PRICES[(main.Component.EFFECT, effect)],
                   effect_cond(effect)) for effect in main.Effect.ORDER]
        for price, cond_price in pairs:
            self.assertGreaterEqual(cond_price, components.CONDITION_PRICE_FLOOR)
            for other_price, other_cond_price in pairs:
                if price < other_price:
                    self.assertGreaterEqual(cond_price, other_cond_price)


    def test_buying_card_adds_to_card_area_not_toolbox(self):
        self.game.toolbox.items.clear()
        self.game.cash = 1000
        # The ERR 404 card converts to a random card when bought, so it isn't
        # the same object — take an ordinary card instead.
        card = main.make_card_item(main.Card.GARDEN, col=1,
                                   row=main.SHOP_ITEM_ROW)
        self.game.shop.items = [card]
        before_cash = self.game.cash
        self.game._buy_shop_item(card)
        self.assertIn(card, self.game.cards)
        self.assertNotIn(card, self.game.toolbox.items)
        self.assertEqual(self.game.cash, before_cash - card.price)


    def test_a_duplicate_card_can_be_bought(self):
        # The one-copy rule is gone (user request: "remove the one-copy rule"),
        # so a second copy of a card is a card like any other: it is bought and
        # paid for normally.
        card = _card_item(main.match_group_for_shape(main.Shape.PIPE),
                          main.Scorer.MULT_ADD)
        self.game.cards.append(card)
        self.game.cash = 1000
        self.game._buy_shop_item(main.CardItem(card.value, card.price,
                                               amount=card.amount))
        self.assertEqual(len(self.game.cards), 2)  # the duplicate landed
        self.assertEqual(self.game.cash, 1000 - card.price)

    def test_the_shop_offers_cards_and_actions_the_player_already_has(self):
        # Nothing is filtered out any more: every card of the catalogue and
        # every action in it is on offer, whether or not the player holds one
        # (see the CARD and ACTION slots of Shop._offer_of).
        self.game.cards.append(main.CardItem(main.Card.GARDEN, 36))
        self.game.actions = [main.ActionItem(main.Action.DEATH, 24)]
        card_values = set()
        action_values = set()
        for _ in range(400):
            card_values.add(self.game.shop._offer_of(main.Pack.CARD, 0, 0).value)
            offer = self.game.shop._offer_of(main.Pack.TOOL_KIND, 0, 0)
            if offer.kind == "action":
                action_values.add(offer.value)
        self.assertIn(main.Card.GARDEN, card_values)
        self.assertIn(main.Action.DEATH, action_values)

    def test_a_bought_card_or_action_leaves_the_shelf(self):
        # A bought card moves into the card area and a bought action into the
        # action area, so the offer itself comes off the shelf for the rest of
        # the refresh (like a Slim pickings removal) instead of showing the
        # same purchase twice.
        self.game.cash = 1000
        card = main.CardItem(main.Card.GARDEN, 36, col=1, row=main.SHOP_ITEM_ROW)
        action = main.ActionItem(main.Action.DEATH, 24, col=2,
                                 row=main.SHOP_ITEM_ROW)
        component = main.Component.shape_component(main.Shape.PIPE, col=3,
                                                   row=main.SHOP_ITEM_ROW)
        self.game.shop.items = [card, action, component]
        before = len(self.game.shop.items)
        self.game._buy_shop_item(card)
        self.assertNotIn(card, self.game.shop.items)
        self.assertIn(card, self.game.cards)
        self.game._buy_shop_item(action)
        self.assertNotIn(action, self.game.shop.items)
        self.assertIn(action, self.game.actions)
        self.assertEqual(len(self.game.shop.items), before - 2)
        # A component leaves the shelf too: buying it unlocks that very tile
        # where it lies (user request), so no locked copy is left behind.
        self.game._buy_shop_item(component)
        self.assertNotIn(component, self.game.shop.items)
        self.assertTrue(self.game.owns_item(component))

    @unittest.skipUnless(hasattr(main, "Condition"), CONDITIONS_COMMENTED_OUT)
    def test_shop_card_slots_combine_conditions_and_unsplittables_equally(self):
        # Each card slot draws equally from a combined pool of conditions and
        # the indivisible whole cards; a condition draw gets a random scorer
        # attached, becoming a composed (condition x scorer) card offer.
        draws = [main.random_card_option_value() for _ in range(5000)]
        whole = [v for v in draws if v in main.Card.ORDER]
        composed = [v for v in draws if v not in whole]
        # The pool is the conditions plus the indivisible whole cards, drawn
        # uniformly. The Few Blocks condition also shares ERR 404's id 9, and
        # that entry resolves to the whole card, so one extra whole-card draw
        # hides in the condition entries.
        expected = ((len(main.Card.ORDER) + 1)
                    / (len(components.CONDITION_ORDER) + len(main.Card.ORDER)))
        self.assertAlmostEqual(len(whole) / len(draws), expected, delta=0.03)
        self.assertTrue(composed)  # conditions dominate the pool
        # Every composed draw attached a scorer: it is exactly the composed
        # card for its (condition, scorer) halves.
        for v in composed:
            condition, scorer = main.splittable_card_condition_scorer(v)
            self.assertEqual(v, main.condition_scorer_card(condition, scorer))


    def test_shop_can_offer_unsplittable_whole_cards(self):
        # The indivisible whole cards (the Card.ORDER catalog, incl. Garden /
        # Rigged Casino / Conquistador) are in the card pool, so a card pack
        # deals them sometimes.
        seen = set()
        for _ in range(300):
            seen.add(self.game.shop._offer_of(main.Pack.CARD, 0, 0).value)
        self.assertTrue(seen & set(main.Card.ORDER))
        self.assertTrue(seen & {main.Card.GARDEN, main.Card.RIGGED_CASINO,
                                main.Card.CONQUISTADOR})

    def test_the_loose_tool_kind_deals_the_whole_tools_family(self):
        # User request: "make sure all items that give "actions" instead give
        # tools (which is the combined group of the old actions, plus the old
        # tools)". The counter's loose kind deals either an old action (priced
        # by the catalogue, rolled for its version) or an old tool (priced by
        # Tool.PRICES) — never anything outside the two catalogues.
        action_values, tool_values = set(), set()
        for _ in range(400):
            item = self.game.shop._offer_of(main.Pack.TOOL_KIND, 0,
                                            main.SHOP_ITEM_ROW)
            self.assertEqual(item.row, main.SHOP_ITEM_ROW)
            if item.kind == "action":
                self.assertIn(item.value, main.Action.ORDER)
                self.assertEqual(item.price, main.Action.PRICES[item.value])
                self.assertIn(item.version, (1, 2))
                action_values.add(item.value)
            else:
                self.assertEqual(item.kind, "tool")
                self.assertIn(item.value, main.Tool.ORDER)
                self.assertEqual(item.price, main.Tool.PRICES[item.value])
                tool_values.add(item.value)
        self.assertTrue(action_values)
        self.assertTrue(tool_values)

    def test_action_prices_are_halved_and_the_upgrade_costs_200(self):
        # The first three action prices were halved (48 -> 24, 56 -> 28) and
        # upgrading an action to v2 is a flat $200 (it used to be $300, then
        # $240). The three later actions are stronger, so they sit a tier up.
        # The Expansion is the one exception: its whole-board v2 costs twenty
        # times that (user request: "make upgrading to the v2 version of the
        # 'expansion' action cost 20x more"), see
        # Action.UPGRADE_COST_MULTIPLIER.
        self.assertEqual(main.ACTION_UPGRADE_COST, 200)
        self.assertEqual(main.Action.upgrade_cost_multiplier(main.Action.EXPANSION),
                         20)
        for other in (main.Action.DEATH, main.Action.RECOGNITION,
                      main.Action.DEJA_VU, main.Action.ANOINTMENT,
                      main.Action.STRENGTH, main.Action.SPIRIT):
            with self.subTest(action=other):
                self.assertEqual(main.Action.upgrade_cost_multiplier(other), 1)
        self.assertEqual(main.Action.PRICES[main.Action.DEATH], 24)
        self.assertEqual(main.Action.PRICES[main.Action.RECOGNITION], 24)
        self.assertEqual(main.Action.PRICES[main.Action.DEJA_VU], 28)
        self.assertEqual(main.Action.PRICES[main.Action.ANOINTMENT], 32)
        self.assertEqual(main.Action.PRICES[main.Action.STRENGTH], 28)
        self.assertEqual(main.Action.PRICES[main.Action.SPIRIT], 36)
        action = None
        for _ in range(60):
            offer = self.game.shop._offer_of(main.Pack.TOOL_KIND, 0, 0)
            if offer.kind == "action":
                action = offer
                break
        self.assertIsNotNone(action)
        self.assertEqual(action.price, main.Action.PRICES[action.value])

    def test_a_random_tool_grant_draws_from_the_whole_tools_group(self):
        # User request: "make sure all items that give "actions" instead give
        # tools (which is the combined group of the old actions, plus the old
        # tools)". The pool is that whole family — every old action and every
        # old tool the player is not simply given — and a grant lands as the
        # item it is: an old action in the action area, an old tool in the
        # toolbox.
        pool = main.tool_grant_pool()
        self.assertEqual({kind for kind, _value in pool}, {"action", "tool"})
        self.assertEqual([value for kind, value in pool if kind == "action"],
                         list(main.Action.ORDER))
        tools = [value for kind, value in pool if kind == "tool"]
        self.assertNotIn(main.Tool.SHOVEL, tools)      # the starter kit is free
        self.assertTrue(set(tools) <= set(main.Tool.ORDER))
        self.assertTrue(set(main.Tool.PACK_ORDER) <= set(tools))
        # ...and both halves of the family really do turn up.
        self.game.actions.clear()
        kinds = set()
        for _ in range(40):
            item = self.game._grant_random_tool()
            self.assertIsNotNone(item)
            kinds.add(item.kind)
            if item.kind == "action":
                self.assertIn(item, self.game.actions)
            else:
                self.assertIn(item, self.game.toolbox.every_item())
        self.assertEqual(kinds, {"action", "tool"})


    def test_a_v2_action_on_the_shelf_prices_in_gold(self):
        # The shelf flag has to be readable without hovering: an already-upgraded
        # action is worth an extra ACTION_UPGRADE_COST, so its tile is drawn
        # gold-framed (see ui.draw_action). The offer lies on the board now — the
        # shop panel is gone — so it wears the same tile it would anywhere else;
        # the padlock the board marks it with is left out of the measurement.
        self.game.trials_enabled = False  # no Slim pickings trim to shift items
        self.game.shop_message = ""

        def gold_pixels(version):
            # The shelf deals an action only now and then, so this draws one by
            # hand: the tile's own drawing is what is under test.
            action = main.ActionItem(main.Action.DEATH,
                                     main.Action.PRICES[main.Action.DEATH],
                                     version=version, col=1,
                                     row=main.SHOP_ITEM_ROW)
            tile = pygame.Surface((main.GRID_SIZE, main.GRID_SIZE))
            tile.fill(main.BLACK)
            main.ui.draw_shop_item(tile, action, tile.get_rect())
            return sum(self._is_gold(tile.get_at((x, y))[:3])
                       for x in range(tile.get_width())
                       for y in range(tile.get_height()))

        plain, upgraded = gold_pixels(1), gold_pixels(2)
        # A v1 keeps the plain white frame, so only its small gold "v1" tag
        # shows; a v2's whole frame is gold.
        self.assertLess(plain, 200)
        self.assertGreater(upgraded, plain * 2)

    @staticmethod
    def _is_gold(pixel):
        """True for the golds a v2 action's frame breathes between."""
        red, green, blue = pixel
        return red == 255 and green >= 210 and blue <= 180


    def test_buying_action_adds_to_action_area_not_toolbox(self):
        self.game.cash = 1000
        action = main.ActionItem(main.Action.DEATH, 60)
        self.game._buy_shop_item(action)
        self.assertIn(action, self.game.actions)
        self.assertNotIn(action, self.game.toolbox.items)
        self.assertEqual(self.game.cash, 1000 - 60)


    def test_death_action_v1_sells_block_for_one_and_a_half(self):
        block = main.BlockItem(0, 0, main.Shape.PIPE, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 30, 50, "Pipe")
        self.game.toolbox.add(block)
        action = main.ActionItem(main.Action.DEATH, 60)
        self.game.actions.append(action)
        self.game.cash = 100
        self.game.selection.append(block)
        self.game.selected_action = action
        self.game.selected_action_subject = block
        self.assertTrue(self.game._apply_action())
        self.assertNotIn(block, self.game.toolbox.items)
        self.assertEqual(self.game.cash, 100 + int(50 * 1.5))
        self.assertEqual(self.game.actions, [])  # consumed


    def test_death_action_v2_sells_block_for_six_times(self):
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.MULT_ADD, 4, 40, "Rect")
        self.game.toolbox.add(block)
        action = main.ActionItem(main.Action.DEATH, 60, version=2)
        self.game.actions.append(action)
        self.game.cash = 100
        self.game.selection.append(block)
        self.game.selected_action = action
        self.game.selected_action_subject = block
        self.assertTrue(self.game._apply_action())
        self.assertEqual(self.game.cash, 100 + 40 * 6)


    def test_death_action_sells_card_for_one_and_a_half(self):
        card = _card_item(main.match_group_for_shape(main.Shape.PIPE),
                          main.Scorer.CHIPS_ADD)
        self.game.cards.append(card)
        action = main.ActionItem(main.Action.DEATH, 60)
        self.game.actions.append(action)
        self.game.cash = 100
        self.game.selection.append(card)
        self.game.selected_action = action
        self.game.selected_action_subject = card
        self.assertTrue(self.game._apply_action())
        self.assertNotIn(card, self.game.cards)
        self.assertEqual(self.game.cash, 100 + int(card.price * 1.5))


    def test_buying_action_discovers_it_in_collection(self):
        self.game.cash = 1000
        self.game._buy_shop_item(main.ActionItem(main.Action.RECOGNITION, 60))
        self.assertTrue(collection.is_action_discovered(main.Action.RECOGNITION))
        self.assertTrue(any(p.title == "New action" for p in self.game.popups))


    def test_marble_weight_trial_sets_effect_mass_mult(self):
        # Marble weight rolls a factor (2.0 heavy / 0.5 light) each run; the
        # marble uses it to scale only effect pushes (1/effect_mass).
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.trials_enabled = True
        self.game.current_trial = main.Trial.MARBLE_WEIGHT
        with mock.patch("main.random.choice", return_value=2.0):
            self.game._apply_trial()
        self.assertEqual(self.game.trial_marble_weight, 2.0)
        self.game.reset_run(False)
        self.assertTrue(all(m.effect_mass_mult == 2.0 for m in self.game.marbles))


    def test_inflation_trial_raises_prices_and_fees(self):
        # Inflation applies a 50% surcharge to shop prices and fees while it is
        # the current trial (chosen before the run, so its shop is inflated).
        self.game.trials_enabled = True
        self.game.current_trial = main.Trial.INFLATION
        self.assertEqual(self.game._inflated(100), 150)
        self.assertEqual(self.game._inflated(main.SHOP_REFRESH_COST),
                         int(main.SHOP_REFRESH_COST * 1.5 + 0.5))
        item = main.Component.effect_component(main.Effect.BOUNCY)
        self.assertEqual(self.game._buy_price(item),
                         self.game._inflated(item.price))
        # The surcharge disappears when the trial is not inflation.
        self.game.current_trial = main.Trial.HANDS_TIED
        self.assertEqual(self.game._inflated(100), 100)
        self.assertEqual(self.game._buy_price(item), item.price)


    def test_trial_display_left_half_buys_a_different_random_trial(self):
        self.game.trials_enabled = True
        self.game.current_trial = main.Trial.HANDS_TIED
        self.game.cash = 1000
        self.game._apply_trial()
        self.assertEqual(self.game.trial_debuffed_blocks, set())  # empty board
        bought = self.game._click_trial_display(
            (main.TRIAL_BOX_RECT.left + 5, main.TRIAL_BOX_RECT.centery))
        self.assertTrue(bought)
        self.assertEqual(self.game.cash, 1000 - main.TRIAL_CHANGE_COST)
        self.assertIn(self.game.current_trial, main.Trial.ORDER)
        self.assertNotEqual(self.game.current_trial, main.Trial.HANDS_TIED)
        self.assertIn("Trial changed", self.game.shop_message)


    def test_trial_display_right_half_buys_no_trial(self):
        self.game.trials_enabled = True
        self.game.current_trial = main.Trial.LONG_RUN
        self.game.cash = 1000
        bought = self.game._click_trial_display(
            (main.TRIAL_BOX_RECT.right - 5, main.TRIAL_BOX_RECT.centery))
        self.assertTrue(bought)
        self.assertEqual(self.game.cash, 1000 - main.TRIAL_DISABLE_COST)
        self.assertIsNone(self.game.current_trial)
        self.assertEqual(self.game.shop_message,
                         f"Trial disabled (${main.TRIAL_DISABLE_COST})")
        # Buying it away twice is refused (and free).
        self.assertFalse(self.game._click_trial_display(
            (main.TRIAL_BOX_RECT.right - 5, main.TRIAL_BOX_RECT.centery)))
        self.assertEqual(self.game.cash, 1000 - main.TRIAL_DISABLE_COST)
        self.assertIn("no trial", self.game.shop_message)


    def test_clicking_the_trial_display_halves_buys_trial_changes(self):
        # The click handler routes the display's two halves to the purchases.
        self.game.trials_enabled = True
        self.game.current_trial = main.Trial.LONG_RUN
        self.game.cash = 1000
        self._click((main.TRIAL_BOX_RECT.left + 5, main.TRIAL_BOX_RECT.centery))
        self.assertEqual(self.game.cash, 1000 - main.TRIAL_CHANGE_COST)
        self.assertNotEqual(self.game.current_trial, main.Trial.LONG_RUN)
        self._click((main.TRIAL_BOX_RECT.right - 5, main.TRIAL_BOX_RECT.centery))
        self.assertEqual(
            self.game.cash,
            1000 - main.TRIAL_CHANGE_COST - main.TRIAL_DISABLE_COST)
        self.assertIsNone(self.game.current_trial)


    def test_shop_blocks_are_made_of_random_valid_components(self):
        blocks = [item for item in self.game.shop.items if item.kind == "block"]

        for block in blocks:
            self.assertIn(block.shape, main.Shape.ORDER)
            self.assertIn(block.effect, main.Effect.ORDER)
            self.assertIn(block.scorer, main.Scorer.ORDER)
            # The scorer arrives with its own rolled magnitude: a continuous
            # deviation from the average (and exactly the average for a scorer
            # whose amount is not a magnitude at all).
            average = main.Scorer.DEFAULT_AMOUNT[block.scorer]
            step = main.magnitude_step(average)
            if not step:
                self.assertEqual(block.scorer_amount, average)
            else:
                # ...and free of arithmetic noise, so a price and a description
                # read the value the block actually pays. A roll may now be
                # negative and as large as the uncapped draw takes it (user
                # request: "remove the cap on magnitudes and allow them to be
                # negative").
                self.assertRolledMagnitude(block.scorer_amount, average)
            # A scaleable effect records its strength; an on/off one has none.
            for e in block.effects:
                if e in main.Effect.MAGNITUDE:
                    self.assertIn(e, block.effect_amounts)
                    self.assertRolledMagnitude(block.effect_amounts[e],
                                               main.Effect.MAGNITUDE[e])
                else:
                    self.assertNotIn(e, block.effect_amounts)


    def test_shop_never_sells_role_scorer_components(self):
        # START and FINISH are shop goods now, but only ever as ready-made
        # plain Rect blocks: a role SCORER component would let the player
        # assemble a role block with an arbitrary shape and effects, and a role
        # block must never carry physics the player did not choose.
        for _ in range(40):
            self.game.shop.refresh()
            for item in self.game.shop.items:
                if item.kind == main.Component.SCORER:
                    self.assertNotIn(item.value, (main.Scorer.START, main.Scorer.FINISH))
                if getattr(item, "scorer", None) in (main.Scorer.START, main.Scorer.FINISH):
                    self.assertEqual(item.shape, main.Shape.RECT)
                    self.assertEqual(item.effects, [])


    def test_component_weight_is_the_components_tier(self):
        # A part's odds ARE its rarity (user request: "make the frequency of
        # everything in the collection change based on its rarity"): the weight
        # is its tier's Rarity.WEIGHTS row, so a Common part comes up five times
        # as often as a Legendary one and two parts of one tier come up equally
        # often. It used to be 1/price, which fell off far faster than the tiers.
        for kind, pool in ((main.Component.SHAPE, main.Shape.ORDER),
                           (main.Component.EFFECT, main.Effect.ORDER),
                           (main.Component.SCORER, main.Scorer.ORDER)):
            for value in pool:
                with self.subTest(kind=kind, value=value):
                    self.assertEqual(
                        main.component_weight(kind, value),
                        main.Rarity.weight(main.Rarity.of_kind(kind, value)))
            common = [v for v in pool
                      if main.Rarity.of_kind(kind, v) == main.Rarity.COMMON]
            rarer = [v for v in pool
                     if main.Rarity.of_kind(kind, v) != main.Rarity.COMMON]
            if common and rarer:
                self.assertGreater(main.component_weight(kind, common[0]),
                                   main.component_weight(kind, rarer[-1]))
        self.assertGreater(main.component_weight(main.Component.SHAPE, main.Shape.RECT),
                           main.component_weight(main.Component.SHAPE,
                                                 main.Shape.KEY))
        self.assertGreater(main.component_weight(main.Component.SCORER, main.Scorer.NONE),
                           main.component_weight(main.Component.SCORER,
                                                 main.Scorer.START))
        self.assertLess(main.component_weight(main.Component.EFFECT,
                                              main.Effect.SPLITTER),
                        main.component_weight(main.Component.EFFECT,
                                              main.Effect.PISTON))

    def test_block_rarity_is_product_of_component_rarities(self):
        # A block's frequency is the product of its components' weights, so
        # each rare part compounds the block's rarity multiplicatively.
        def block_weight(shape, effect, scorer):
            return (main.component_weight(main.Component.SHAPE, shape)
                    * main.component_weight(main.Component.EFFECT, effect)
                    * main.component_weight(main.Component.SCORER, scorer))

        cheap = block_weight(main.Shape.RECT, main.Effect.NONE, main.Scorer.NONE)
        one_rare = block_weight(main.Shape.RECT, main.Effect.NONE, main.Scorer.START)
        two_rare = block_weight(main.Shape.RECT, main.Effect.SPLITTER,
                                main.Scorer.START)
        # The parts are chosen so each step really is a step: a Common shape and
        # no effect, then a Legendary scorer, then a Legendary effect as well.
        self.assertEqual(main.Rarity.of_kind(main.Component.SHAPE, main.Shape.RECT),
                         main.Rarity.COMMON)
        self.assertEqual(main.Rarity.of_kind(main.Component.EFFECT,
                                             main.Effect.NONE),
                         main.Rarity.COMMON)
        self.assertEqual(main.Rarity.of_kind(main.Component.EFFECT,
                                             main.Effect.SPLITTER),
                         main.Rarity.LEGENDARY)
        self.assertEqual(main.Rarity.of_kind(main.Component.SCORER, main.Scorer.START),
                         main.Rarity.LEGENDARY)

        self.assertGreater(cheap, one_rare)
        self.assertGreater(one_rare, two_rare)
        # Each added rare part shrinks the odds by that part's own ratio, so the
        # effect compounds instead of adding.
        self.assertGreater(cheap / one_rare, 1)
        self.assertGreater(one_rare / two_rare, 1)
        self.assertGreater((cheap / one_rare) * (one_rare / two_rare), 1)


    def test_weighted_sample_without_replacement_returns_distinct_items(self):
        with mock.patch("main.random.choices", side_effect=lambda *a, **kw: [a[0][0]]):
            result = main.weighted_sample_without_replacement([1, 2, 3], [1, 1, 1], 2)
        self.assertEqual(len(result), 2)
        self.assertEqual(len(set(result)), 2)  # distinct items, no duplicates


    def test_shop_weighted_sampling_favors_cheap_components(self):
        # Over many draws the cheapest shape appears more often than the rarest.
        main.random.seed(20240824)
        shape_weights = [main.component_weight(main.Component.SHAPE, s) for s in main.Shape.ORDER]
        picks = [main.random.choices(main.Shape.ORDER, weights=shape_weights, k=1)[0]
                 for _ in range(2000)]
        self.assertGreater(picks.count(main.Shape.RECT), picks.count(main.Shape.CURVED_SLOPE))


    def test_shop_refreshes_when_continuing(self):
        marble = self._add_marble()
        marble.distance = 100.0
        marble.finished = True
        self.game.run_active = True
        self.game.run_complete = False
        self.game.run_time = 3.0
        before = [item.name for item in self.game.shop.items]

        self.game._handle_block_contacts([])

        self.assertTrue(self.game.run_complete)
        # The shop is not rerolled until the player clicks CONTINUE.
        self.assertEqual([item.name for item in self.game.shop.items], before)

        self.game._continue_run()

        after = [item.name for item in self.game.shop.items]
        self.assertNotEqual(before, after)


    def test_block_price_is_75_percent_of_component_sum(self):
        # Every part is priced at its CATALOG price, so the block's price never
        # follows the magnitudes its parts rolled on the shelf.
        block = self.game.shop._random_block_offer(0, 0)
        total = (main.COMPONENT_PRICES[(main.Component.SHAPE, block.shape)]
                 + sum(main.effect_component_price(e) for e in block.effects)
                 + main.scorer_component_price(block.scorer))

        self.assertEqual(block.price, int(total * 0.75))


    def test_block_price_sums_all_effects(self):
        price = main.block_price_for(main.Shape.RECT,
                                     [main.Effect.BOUNCY, main.Effect.PISTON],
                                     main.Scorer.CHIPS_ADD)
        total = (main.COMPONENT_PRICES[(main.Component.SHAPE, main.Shape.RECT)]
                 + main.COMPONENT_PRICES[(main.Component.EFFECT, main.Effect.BOUNCY)]
                 + main.COMPONENT_PRICES[(main.Component.EFFECT, main.Effect.PISTON)]
                 + main.COMPONENT_PRICES[(main.Component.SCORER, main.Scorer.CHIPS_ADD)])
        self.assertEqual(price, int(total * 0.75))


    def test_block_price_with_single_effect_matches_effect_component(self):
        price = main.block_price_for(main.Shape.RECT, [main.Effect.GRAVITY], main.Scorer.CHIPS_ADD)
        total = (main.COMPONENT_PRICES[(main.Component.SHAPE, main.Shape.RECT)]
                 + main.COMPONENT_PRICES[(main.Component.EFFECT, main.Effect.GRAVITY)]
                 + main.COMPONENT_PRICES[(main.Component.SCORER, main.Scorer.CHIPS_ADD)])
        self.assertEqual(price, int(total * 0.75))


    def test_buying_block_equips_and_placing_keeps_its_spot(self):
        self.game.toolbox.items.clear()
        # Use a plain (non-portal) block so buying it adds exactly one item.
        block_item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                                    main.Scorer.CHIPS_ADD, 10, 20, "Rect +Chips")
        self.game.cash = 1000
        self.game._buy_shop_item(block_item)
        # The offer itself is the purchase, unlocked where it lay (see
        # Game._unlock_offer).
        self.assertEqual(len(self.game.toolbox.items), 1)
        bought = self.game.toolbox.items[0]
        self.assertIs(bought, block_item)
        self.assertIsNone(self.game.selected_shape)  # not auto-equipped

        # Equip from the toolbox, then place it via a click.
        self.game._equip_block(bought)
        self.assertTrue(self.game.has_selected)
        event = mock.Mock()
        event.type = main.pygame.MOUSEBUTTONDOWN
        event.button = 1
        with mock.patch("main.pygame.mouse.get_pos", return_value=self._grid_pos(2, 4)), \
             mock.patch("main.pygame.event.get", return_value=[event]):
            self.game.handle_events()

        self.assertIn((2, 4), self.game.grid)
        placed = self.game.grid[(2, 4)]
        self.assertEqual(placed.shape, bought.shape)
        self.assertEqual(placed.scorer, bought.scorer)
        # The block keeps the inventory spot it was bought into (user request:
        # "when a block is placed on the board, make its spot in the inventory
        # still occupied with the block").
        self.assertIn(bought, self.game.toolbox.items)
        self.assertEqual(bought.placed_cell, (2, 4))
        self.assertFalse(self.game.has_selected)


    def test_toolbox_component_assigns_to_the_next_block(self):
        self.game.toolbox.items.clear()
        shape_c = main.Component.shape_component(main.Shape.LINE, 0, "Line")
        self.game.toolbox.add(shape_c)

        self.game._use_component(shape_c)

        self.assertIs(self.game.assigned_part(main.Component.SHAPE), shape_c)
        self.assertIn(shape_c, self.game.toolbox.items)  # stays in the toolbox
        self.assertFalse(self.game.has_selected)  # components can't be placed directly


    def test_the_assigned_parts_combine_into_a_block(self):
        self.game.toolbox.items.clear()
        shape_c = main.Component.shape_component(main.Shape.SLOPE, 0, "Slope")
        effect_c = main.Component.effect_component(main.Effect.BOUNCY, 0, "Bouncy")
        scorer_c = main.Component.scorer_component(main.Scorer.MULT_MUL, 2, 0, "xMult")
        for component in (shape_c, effect_c, scorer_c):
            self.game.toolbox.add(component)
            self.game._use_component(component)

        self.game._assemble_block()

        self.assertTrue(self.game.has_selected)
        self.assertEqual(self.game.selected_shape, main.Shape.SLOPE)
        self.assertEqual(self.game.selected_effect, main.Effect.BOUNCY)
        self.assertEqual(self.game.selected_scorer, main.Scorer.MULT_MUL)
        self.assertEqual(self.game.selected_scorer_amount, 2)
        # Assigning a component keeps it in the toolbox; assembling consumes it.
        self.assertNotIn(shape_c, self.game.toolbox.items)
        self.assertNotIn(effect_c, self.game.toolbox.items)
        self.assertNotIn(scorer_c, self.game.toolbox.items)
        # The assembled block is added to the toolbox.
        blocks = [item for item in self.game.toolbox.items if item.kind == "block"]
        self.assertEqual(len(blocks), 1)
        self.assertEqual(blocks[0].shape, main.Shape.SLOPE)
        self.assertEqual(blocks[0].effect, main.Effect.BOUNCY)
        self.assertEqual(blocks[0].scorer, main.Scorer.MULT_MUL)


    def test_assembling_consumes_one_copy_and_keeps_leftover(self):
        self.game.toolbox.items.clear()
        shape_c = main.Component.shape_component(main.Shape.RECT, 0, "Rect")
        shape_twin = main.owned_copy(shape_c)   # a real second copy, not the same object
        effect_c = main.Component.effect_component(main.Effect.BOUNCY, 0, "Bouncy")
        scorer_c = main.Component.scorer_component(main.Scorer.CHIPS_ADD, 10, 0, "+Chips")
        self.game.toolbox.add(shape_c)
        self.game.toolbox.add(shape_twin)       # the second copy
        self.game.toolbox.add(effect_c)
        self.game.toolbox.add(scorer_c)
        for component in (shape_c, effect_c, scorer_c):
            self.game._use_component(component)

        self.game._assemble_block()

        # Assembly consumed one copy; the leftover duplicate survives on the board.
        self.assertEqual(self.game.toolbox.items.count(shape_c), 0)
        self.assertEqual(self.game.toolbox.items.count(shape_twin), 1)
        self.assertIsNotNone(self.game.item_cell(shape_twin))
        self.assertNotIn(effect_c, self.game.toolbox.items)
        self.assertNotIn(scorer_c, self.game.toolbox.items)
        self.assertEqual(len([i for i in self.game.toolbox.items if i.kind == "block"]), 1)


    def test_assembled_block_is_added_to_toolbox(self):
        self.game.toolbox.items.clear()
        shape_c = main.Component.shape_component(main.Shape.RECT, 0, "Rect")
        effect_c = main.Component.effect_component(main.Effect.BOUNCY, 0, "Bouncy")
        scorer_c = main.Component.scorer_component(main.Scorer.FINISH, 0, 0, "Finish")
        for component in (shape_c, effect_c, scorer_c):
            self.game.toolbox.add(component)
            self.game._use_component(component)

        self.game._assemble_block()

        # The three components were consumed when assembled; only the block remains.
        self.assertEqual(len(self.game.toolbox.items), 1)
        assembled = self.game.toolbox.items[0]
        self.assertEqual(assembled.kind, "block")
        self.assertEqual(assembled.scorer, main.Scorer.FINISH)


    def test_the_inventory_never_holds_one_object_twice(self):
        # The inventory holds ITEMS, not references to items (see Toolbox.add):
        # adding an object the player already owns leaves the inventory alone, so
        # one item can never occupy two board squares or wear two switches.
        self.game.toolbox.items.clear()
        eff = main.Component.effect_component(main.Effect.BOUNCY)
        self.game.toolbox.add(eff)
        self.game.toolbox.add(eff)  # the same object again

        self.assertEqual(self.game.toolbox.items.count(eff), 1)
        self.assertNotIn(eff, self.game.toolbox.stash)
        # A real second copy is a different item, and both are laid out.
        twin = main.owned_copy(eff)
        self.game.toolbox.add(twin)
        self.assertEqual(len(self.game.toolbox.items), 2)
        self.assertIsNot(self.game.item_cell(eff), self.game.item_cell(twin))


    def test_assembling_two_copies_consumes_one(self):
        # Two COPIES of one component are two items: an assembly consumes the
        # piece that was assigned and leaves the other one owned and on the board.
        self.game.toolbox.items.clear()
        eff = main.Component.effect_component(main.Effect.BOUNCY)
        twin = main.owned_copy(eff)
        shape = main.Component.shape_component(main.Shape.RECT)
        scorer = main.Component.scorer_component(main.Scorer.CHIPS_ADD, 10)
        for piece in (eff, twin, shape, scorer):
            self.game.toolbox.add(piece)
        for component in (eff, shape, scorer):
            self.game._use_component(component)

        self.game._assemble_block()

        self.assertIn(twin, self.game.toolbox.items)  # the leftover copy survives
        self.assertNotIn(eff, self.game.toolbox.items)
        self.assertIsNotNone(self.game.item_cell(twin))
        blocks = [i for i in self.game.toolbox.items if i.kind == "block"]
        self.assertEqual(len(blocks), 1)


    def _buy_fresh_offer(self, make_offer):
        """Put a brand-new offer on the shelf and buy it.

        The shelf deletes an offer when it is bought (see Game._unlock_offer), so
        a test that buys the same KIND twice has to offer it twice.
        """
        offer = make_offer()
        self.game.shop.items = [offer]
        price = self.game._buy_price(offer)
        self.game._buy_shop_item(offer)
        return offer, price


    def test_buying_same_shop_item_twice_is_allowed(self):
        self.game.toolbox.items.clear()
        self.game.cash = 1000
        make = lambda: main.Component.effect_component(main.Effect.BOUNCY)

        first_item, first = self._buy_fresh_offer(make)
        second_item, second = self._buy_fresh_offer(make)

        # Duplicate buys are allowed (the player may own several copies of the
        # same kind), but the second copy is more expensive — and the two copies
        # are two ITEMS, each bought where its own tile lay.
        copies = [i for i in self.game.toolbox.items
                  if i.kind == first_item.kind and i.value == first_item.value]
        self.assertEqual(len(copies), 2)
        self.assertIs(copies[0], first_item)
        self.assertIs(copies[1], second_item)
        self.assertNotEqual(self.game.item_cell(copies[0]),
                            self.game.item_cell(copies[1]))
        self.assertGreater(second, first)
        self.assertEqual(self.game.cash, 1000 - first - second)


    def test_buying_duplicate_component_costs_more(self):
        self.game.toolbox.items.clear()
        self.game.cash = 1000
        # A fixed-magnitude piece: the shop rolls magnitudes now, and a cheap
        # roll's duplicate increments can round away at these prices.
        make = lambda: main.Component.scorer_component(
            main.Scorer.MULT_MUL, amount=2)

        first_item, first = self._buy_fresh_offer(make)
        _second_item, price_second = self._buy_fresh_offer(make)
        _third_item, price_third = self._buy_fresh_offer(make)

        self.assertGreater(price_second, first)
        self.assertGreater(price_third, price_second)
        copies = [i for i in self.game.toolbox.items
                  if i.kind == first_item.kind and i.value == first_item.value]
        self.assertEqual(len(copies), 3)


    def test_component_price_increase_is_permanent_after_sale(self):
        # Once a component is bought, its price stays elevated even after the
        # copy leaves the toolbox: the increase is permanent (per-purchase),
        # not tied to how many copies are currently owned.
        self.game.toolbox.items.clear()
        self.game.cash = 1000
        item = self._place_shop_offer(main.Component.EFFECT)
        base = item.price
        first = self.game._buy_price(item)
        self.game._buy_shop_item(item)
        bought = item                        # the tile itself became the purchase
        self.assertTrue(self.game.owns_item(bought))
        self.game.toolbox.items.remove(bought)  # the copy is sold / used up
        after = self.game._buy_price(item)
        expected = int(base * (1 + main.DUPLICATE_PRICE_INCREMENT))  # sqrt(1) == 1
        self.assertEqual(after, expected)  # still elevated with the copy gone
        self.assertGreater(after, first)


    def test_buying_block_counts_toward_component_prices(self):
        # Buying a block also counts every component it contains, so the
        # component prices rise even though they weren't bought directly.
        self.game.toolbox.items.clear()
        self.game.cash = 1000
        block = self.game.shop._random_block_offer(1, main.SHOP_ITEM_ROW)
        self.assertIsNotNone(block)
        self.game.shop.items = [block]
        self.game._buy_shop_item(block)
        self.assertGreaterEqual(
            self.game.component_purchases.get((main.Component.SHAPE, block.shape), 0), 1)
        for e in block.effects:
            self.assertGreaterEqual(
                self.game.component_purchases.get((main.Component.EFFECT, e), 0), 1)
        self.assertGreaterEqual(
            self.game.component_purchases.get((main.Component.SCORER, block.scorer), 0), 1)


    def test_duplicate_price_increase_diminishes(self):
        # Each additional copy of the same component adds a smaller increment,
        # so the price keeps rising but more and more slowly (a square-root
        # curve, not linear). A higher-priced scorer keeps the increments
        # distinct after integer rounding.
        self.game.toolbox.items.clear()
        self.game.cash = 100000
        make = lambda: main.Component.scorer_component(
            main.Scorer.MULT_MUL, amount=2)  # base 25
        _a, first = self._buy_fresh_offer(make)
        _b, second = self._buy_fresh_offer(make)
        _c, third = self._buy_fresh_offer(make)
        _d, fourth = self._buy_fresh_offer(make)
        self.assertGreater(second - first, third - second)
        self.assertGreater(third - second, fourth - third)
        self.assertGreater(fourth, third)


    def test_duplicate_pricing_does_not_affect_rarity(self):
        make = lambda: self.game.shop._offer_of(
            main.Pack.EFFECT, 1, main.SHOP_ITEM_ROW)
        item = make()
        before = main.component_weight(item.kind, item.value)
        self.game.cash = 1000
        self._buy_fresh_offer(make)
        self._buy_fresh_offer(make)
        # Rarity is based only on the base price, never on how many you own.
        self.assertEqual(main.component_weight(item.kind, item.value), before)


    def test_trigger_upgrade_cost_is_a_flat_hundred_dollars(self):
        # User request: "make raising a block's trigger limit cost 100$." The
        # block's own shape, effects, scorer and price no longer matter.
        self.assertEqual(main.TRIGGER_UPGRADE_COST, 100)
        cheap = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.NONE, 0, 10, "cheap")
        chips = main.BlockItem(0, 0, main.Shape.CURVED_SLOPE, main.Effect.PORTAL,
                              main.Scorer.CHIPS_ADD, 0, 100, "chips")
        plain_shape = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                                     main.Scorer.CHIPS_ADD, 0, 10, "plain")

        for block in (cheap, chips, plain_shape):
            with self.subTest(block=block.name):
                self.assertEqual(self.game._trigger_upgrade_cost(block), 100)


    def test_the_upgrade_tile_raises_a_selected_blocks_trigger_limit(self):
        # User request: "add a button below the trial box when a block is
        # selected that raises that block's trigger limit." The tile under the
        # trial box is ACTION_UPGRADE_RECT (see ui.draw_action_upgrade_button).
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 10, 50, "Rect +Chips")
        self.game.toolbox.items.append(block)
        self.game.selected_toolbox_item = block
        self.game.cash = main.TRIGGER_UPGRADE_COST

        self._click(main.ACTION_UPGRADE_RECT.center)

        self.assertEqual(block.trigger_limit, 2)
        self.assertEqual(self.game.cash, 0)
        self.assertIn("Trigger limit now", self.game.shop_message)

    def test_the_upgrade_tile_is_drawn_for_a_selected_block_only(self):
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 10, 50, "Rect +Chips")
        self.game.toolbox.items.append(block)
        self.game.cash = 1000
        self.game.selected_toolbox_item = None
        self.game.draw()
        before = pygame.image.tostring(
            self.game.screen.subsurface(main.ACTION_UPGRADE_RECT), "RGB")

        self.game.selected_toolbox_item = block
        self.game.draw()
        after = pygame.image.tostring(
            self.game.screen.subsurface(main.ACTION_UPGRADE_RECT), "RGB")

        self.assertNotEqual(before, after)
        # The tile's own price is drawn from the current upgrade cost (so a
        # Coupon discount would show too; see _trigger_upgrade_cost).
        self.assertEqual(self.game._trigger_upgrade_cost(block), 100)


    def test_upgrading_a_trigger_counts_as_buying_the_scorers_component(self):
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 10, 50, "Rect +Chips")
        self.game.toolbox.items.append(block)
        self.game.selected_toolbox_item = block
        self.game.cash = 1000
        component = main.Component.scorer_component(main.Scorer.CHIPS_ADD, 10)
        before_price = self.game._buy_price(component)

        self.game._upgrade_trigger_limit()

        # The scorer's shop price rose exactly as if it had been bought...
        self.assertEqual(self.game.component_purchases
                         [(main.Component.SCORER, main.Scorer.CHIPS_ADD)], 1)
        self.assertGreater(self.game._buy_price(component), before_price)
        # ...while the upgrade itself stays the flat $100.
        self.assertEqual(self.game._trigger_upgrade_cost(block),
                         main.TRIGGER_UPGRADE_COST)


    def test_shop_effect_pieces_always_carry_a_real_magnitude(self):
        # Regression: the shop's two effect slots used to build their piece
        # without a roll, so a scaleable effect arrived with magnitude 0 and the
        # sidebar read "0 px/s^2, 3000 below the 3000 px/s^2 average" — a
        # zero-strength repulsor, which no roll can produce (the weakest roll is
        # 8 steps below the average).
        for _ in range(40):
            self.game.shop.refresh()
            for item in self.game.shop.items:
                if item.kind != main.Component.EFFECT:
                    continue
                if item.value not in main.Effect.MAGNITUDE:
                    self.assertEqual(item.effect_magnitude, 0)  # an on/off effect
                    continue
                average = main.Effect.MAGNITUDE[item.value]
                self.assertRolledMagnitude(item.effect_magnitude, average)
                self.assertEqual(item.price,
                                 main.effect_component_price(item.value))
                # ...and the sidebar never claims a zero strength.
                text = dict(self.game._describe_item(item))["Effect - "
                                                            f"{main.Effect.name(item.value)}"]
                self.assertNotIn(" 0 px/s", text)  # the bug read "0 px/s^2, 3000 below"
        # A repulsor rolled over and over never comes out at exactly 0: the
        # draw is continuous, so the chance of landing on one exact number is
        # none (it may now land on any number at all, negative included).
        seen = {main.roll_effect_magnitude(main.Effect.REPULSOR) for _ in range(3000)}
        self.assertNotIn(0, seen)
        self.assertTrue(any(value < 0 for value in seen),
                        "the strength never went negative")


    def test_disassembling_a_block_hands_back_its_own_magnitudes(self):
        # The pieces you get back are the ones the block was made of: a block
        # holding a 2100 px/s piston gives back a 2100 px/s piston piece.
        self.game.cash = 1000
        self.game.toolbox.items.clear()
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 45, 99, "Rect +Chips",
                               effects=[main.Effect.PISTON],
                               effect_amounts={main.Effect.PISTON: 2100})
        self.game.toolbox.add(block)
        self.game.selected_toolbox_item = block

        self.game._disassemble_block()

        piston = next(i for i in self.game.toolbox.items
                      if getattr(i, "kind", None) == main.Component.EFFECT)
        self.assertEqual(piston.value, main.Effect.PISTON)
        self.assertEqual(piston.effect_magnitude, 2100)
        self.assertEqual(piston.price, main.effect_component_price(main.Effect.PISTON))
        scorer = next(i for i in self.game.toolbox.items
                      if getattr(i, "kind", None) == main.Component.SCORER)
        self.assertEqual(scorer.amount, 45)  # the scorer keeps its amount too


    def test_component_prices_ignore_the_rolled_magnitude(self):
        # A piece costs its catalog price whatever it rolled: a strong roll is
        # free upside to hunt for, never a bigger bill.
        chips = main.COMPONENT_PRICES[(main.Component.SCORER, main.Scorer.CHIPS_ADD)]
        for amount in (6, 15, 30, 45, 54):
            with self.subTest(amount=amount):
                self.assertEqual(main.scorer_component_price(main.Scorer.CHIPS_ADD),
                                 chips)
        # Roles and magnitude-less scorers are priced by the same table.
        self.assertEqual(main.scorer_component_price(main.Scorer.START), 140)
        piston = main.COMPONENT_PRICES[(main.Component.EFFECT, main.Effect.PISTON)]
        self.assertEqual(main.effect_component_price(main.Effect.PISTON), piston)
        self.assertEqual(main.effect_component_price(main.Effect.FRAGILE),
                         main.COMPONENT_PRICES[(main.Component.EFFECT, main.Effect.FRAGILE)])
        # The piece itself still CARRIES the strength it rolled.
        strong = main.Component.scorer_component(main.Scorer.CHIPS_ADD, amount=45)
        weak = main.Component.scorer_component(main.Scorer.CHIPS_ADD, amount=15)
        self.assertEqual((strong.amount, weak.amount), (45, 15))
        self.assertEqual(strong.price, weak.price)


    def test_block_price_ignores_the_rolled_magnitudes(self):
        # Two blocks with the same parts cost the same however they rolled.
        average = main.block_price_for(main.Shape.RECT, [main.Effect.PISTON],
                                       main.Scorer.CHIPS_ADD)
        strong = main.Component.effect_component(main.Effect.PISTON, magnitude=1800)
        weak = main.Component.effect_component(main.Effect.PISTON, magnitude=900)
        self.assertEqual(strong.price, weak.price)
        self.assertNotEqual(strong.effect_magnitude, weak.effect_magnitude)
        # A role block is priced from the same table as everything else.
        self.assertEqual(main.block_price_for(main.Shape.RECT, [], main.Scorer.START), 109)
        self.assertEqual(main.block_price_for(main.Shape.RECT, [], main.Scorer.FINISH), 53)
        # The roll is nowhere in the sum either.
        self.assertEqual(average,
                         main.block_price_for(main.Shape.RECT, [main.Effect.PISTON],
                                              main.Scorer.CHIPS_ADD))


    def test_assembling_keeps_the_effects_own_magnitude(self):
        # The effect piece's rolled strength travels onto the assembled block.
        self.game.toolbox.items.clear()
        effect = main.Component.effect_component(main.Effect.PISTON, magnitude=1800)
        self.game.toolbox.add(effect)
        self.game._use_component(effect)

        self.game._assemble_block()

        block = next(i for i in self.game.toolbox.items if i.kind == "block")
        self.assertEqual(block.effect_magnitude(main.Effect.PISTON), 1800)
        self.assertEqual(block.price, int(main.effect_component_price(
            main.Effect.PISTON) * 0.75))


    def test_upgrade_cost_follows_the_inflation_trial_and_the_coupon_card(self):
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 10, 50, "Rect +Chips")
        base = self.game._trigger_upgrade_cost(block)
        self.assertEqual(base, 100)

        # User request: "make the 'coupon' card multiply this cost by 0.75,
        # where 0.75 is a magnitude and 'coupon' is inverted and positive
        # keywords."
        coupon = main.CardItem(main.Card.COUPON, 46)
        self.assertAlmostEqual(coupon.magnitude("multiplier"), 0.75)
        self.assertIn(main.Keyword.INVERTED, main.Keyword.of(coupon))
        self.assertIn(main.Keyword.POSITIVE, main.Keyword.of(coupon))
        self.game.cards.append(coupon)
        self._seat_cards()
        self.assertEqual(self.game._trigger_upgrade_cost(block), 75)

        self.game.cards.clear()
        self.game.trials_enabled = True
        self.game.current_trial = main.Trial.INFLATION
        self.assertEqual(self.game._trigger_upgrade_cost(block), 150)
        self.game.current_trial = None


    # --- Tesseract: a permanent xMult bonus per shop reroll ---------------

    def test_tesseract_gains_xmult_for_every_reroll_while_owned(self):
        self.game.cash = 1000
        self.game.cards.append(main.CardItem(main.Card.TESSERACT, 44))
        self._seat_cards()
        self.assertEqual(self.game.tesseract_bonus, 1.0)

        self.game._refresh_shop()

        self.assertAlmostEqual(self.game.tesseract_bonus,
                               1.0 + main.TESSERACT_REROLL_XMULT)
        self.assertIn("Tesseract", self.game.shop_message)
        # A paid reroll and a banked (Fresh) free reroll both count.
        self.game.free_rerolls = 1
        self.game._refresh_shop()
        self.assertAlmostEqual(self.game.tesseract_bonus,
                               1.0 + 2 * main.TESSERACT_REROLL_XMULT)


    # --- Anointment: random effects ---------------------------------------

    def test_anointment_gives_two_random_effects_and_reprices_the_block(self):
        block = main.BlockItem(0, 0, main.Shape.CIRCLE, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 30, 20, "Circle +Chips",
                               effects=[])
        self.game.toolbox.add(block)
        action = main.ActionItem(main.Action.ANOINTMENT, 32)

        self.assertTrue(self.game._action_anointment(action, block))

        self.assertEqual(len(block.effects), 2)
        self.assertEqual(len(set(block.effects)), 2)
        self.assertNotIn(main.Effect.PORTAL, block.effects)
        # The two new effects are paid for in the block's price, so a sale,
        # Death and Painting all see the block's real worth — at the catalog
        # price of each new effect, never for the magnitude it rolled.
        added = sum(main.effect_component_price(e) for e in block.effects)
        self.assertEqual(block.price, 20 + added)


    def test_sell_refunds_trigger_upgrade_cash(self):
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE, main.Scorer.CHIPS_ADD,
                               10, 50, "Rect +Chips", trigger_limit=3, trigger_paid=150)
        self.game.toolbox.items.append(block)
        self.game.selected_toolbox_item = block
        self.game.cash = 0

        self.game._sell_selected_item()

        self.assertEqual(self.game.cash, block.price // 2 + 150)


    def test_placed_block_keeps_trigger_upgrade_through_erase_and_sell(self):
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE, main.Scorer.CHIPS_ADD,
                               10, 50, "Rect +Chips", trigger_limit=2, trigger_paid=120)
        self.game.toolbox.items.append(block)
        # Place it with its upgraded trigger data, then erase (refund) it.
        self.game.grid[(2, 2)] = main.Block(2, 2, shape=main.Shape.RECT, effect=main.Effect.NONE,
                                            scorer=main.Scorer.CHIPS_ADD, scorer_amount=10,
                                            trigger_limit=block.trigger_limit,
                                            trigger_paid=block.trigger_paid)
        self.game._erase_block_at(2, 2)
        refunded = self.game.toolbox.items[-1]
        self.assertEqual(refunded.trigger_limit, 2)
        self.assertEqual(refunded.trigger_paid, 120)

        self.game.selected_toolbox_item = refunded
        self.game.cash = 0
        self.game._sell_selected_item()
        self.assertEqual(self.game.cash, refunded.price // 2 + 120)


    def test_placed_block_keeps_the_items_price_not_a_part_recount(self):
        # Placing a block stamps it with the price of the item it came from, so
        # its worth never drifts to a re-summed part total: this item was sold
        # for $7 while its parts would price the block differently.
        placed = self._place_priced_block(2, 4, 7)
        self.assertEqual(placed.resale_price, 7)
        self.assertEqual(main.block_resale_price(placed), 7)
        self.assertNotEqual(
            main.block_price_for(placed.shape, placed.effects, placed.scorer), 7)


    def test_death_and_recognition_use_the_placed_blocks_stored_price(self):
        # Death pays 1.5x the price the block was placed with, and Recognition
        # charges that same price, even though a recount of its parts says more.
        placed = self._place_priced_block(2, 4, 7)
        death = main.ActionItem(main.Action.DEATH, 24)
        self.game.cash = 100
        self.assertTrue(self.game._action_death(death, placed))
        self.assertEqual(self.game.cash, 100 + int(7 * 1.5))

        duplicate = self._place_priced_block(3, 4, 7)
        recognition = main.ActionItem(main.Action.RECOGNITION, 24)
        self.game.cash = 100
        self.assertTrue(self.game._action_recognition(recognition, duplicate))
        self.assertEqual(self.game.cash, 100 - int(7 * 0.5))


    def test_moving_and_erasing_a_placed_block_keeps_its_price(self):
        # A move hands the block back to the inventory at its stored price, so
        # the block that lands in the new cell is worth the same $7.
        placed = self._place_priced_block(2, 4, 7)
        self.assertEqual(placed.resale_price, 7)
        self._click(self._grid_pos(2, 4))  # select the placed block
        self.game.drawing = False  # release the button before the move click
        self._click(self._grid_pos(3, 3))  # move it
        self.assertEqual(self.game.grid[(3, 3)].resale_price, 7)

        self.game._erase_block_at(3, 3)
        self.assertEqual(self.game.toolbox.items[-1].price, 7)


    def test_placed_block_price_survives_a_save_round_trip(self):
        placed = self._place_priced_block(2, 4, 7)
        data = save_system._serialize_item(placed)
        self.assertEqual(data["resale_price"], 7)

        restored = save_system._deserialize_item(data)
        self.assertEqual(restored.resale_price, 7)
        self.assertEqual(main.block_resale_price(restored), 7)

        # A save written before the price was stored leaves it unset, and the
        # first read materializes the part total on the block once.
        legacy = dict(data)
        legacy.pop("resale_price")
        old = save_system._deserialize_item(legacy)
        self.assertIsNone(old.resale_price)
        price = main.block_resale_price(old)
        self.assertEqual(old.resale_price, price)
        self.assertEqual(main.block_resale_price(old), price)


    def test_block_resale_price_materializes_for_an_unpriced_block(self):
        # A hand-built block (never placed from an item) has no stored price:
        # the helper derives the part total once and keeps it, so later reads
        # can no longer drift.
        block = main.Block(2, 2, shape=main.Shape.PIPE, scorer=main.Scorer.CHIPS_ADD,
                           scorer_amount=30)
        self.assertIsNone(getattr(block, "resale_price", None))
        price = main.block_resale_price(block)
        self.assertEqual(price,
                         main.block_price_for(block.shape, block.effects,
                                              block.scorer))
        self.assertEqual(block.resale_price, price)
        self.assertEqual(main.block_resale_price(block), price)


    def test_shattered_fragile_block_is_priced_by_its_original_shape(self):
        # A shattered fragile block is a Shape.NONE cell; without a stored
        # price it is still worth what it was built as (the shape a refund
        # hands back), not a NONE cell's price.
        block = main.Block(2, 2, shape=main.Shape.RECT, effect=main.Effect.FRAGILE)
        block._fragile_shape = block.shape
        block.shape = main.Shape.NONE
        self.assertEqual(main.block_resale_price(block),
                         main.block_price_for(main.Shape.RECT, block.effects,
                                              block.scorer))


    def test_portal_effect_is_defined_and_shop_available(self):
        self.assertIn(main.Effect.PORTAL, main.Effect.ORDER)
        self.assertEqual(main.Effect.name(main.Effect.PORTAL), "Portal")
        self.assertGreater(main.COMPONENT_PRICES[(main.Component.EFFECT, main.Effect.PORTAL)], 0)
        self.assertIn("portal", main.effect_description(main.Effect.PORTAL).lower())


    def test_rotate_effect_is_defined_and_shop_available(self):
        self.assertIn(main.Effect.ROTATE, main.Effect.ORDER)
        self.assertEqual(main.Effect.name(main.Effect.ROTATE), "Rotate")
        self.assertGreater(main.COMPONENT_PRICES[(main.Component.EFFECT, main.Effect.ROTATE)], 0)
        self.assertIn("rotat", main.effect_description(main.Effect.ROTATE).lower())


    def test_slippery_effect_is_defined_and_shop_available(self):
        self.assertIn(main.Effect.SLIPPERY, main.Effect.ORDER)
        self.assertIn(main.Effect.SLIPPERY, main.Effect.REAL_ORDER)
        self.assertEqual(main.Effect.name(main.Effect.SLIPPERY), "Slippery")
        self.assertGreater(main.COMPONENT_PRICES[(main.Component.EFFECT, main.Effect.SLIPPERY)], 0)
        self.assertIn("slide", main.effect_description(main.Effect.SLIPPERY).lower())


    def test_fragile_effect_is_defined_and_shop_available(self):
        self.assertIn(main.Effect.FRAGILE, main.Effect.ORDER)
        self.assertIn(main.Effect.FRAGILE, main.Effect.REAL_ORDER)
        self.assertEqual(main.Effect.name(main.Effect.FRAGILE), "Fragile")
        self.assertGreater(main.COMPONENT_PRICES[(main.Component.EFFECT, main.Effect.FRAGILE)], 0)
        self.assertIn("shatter", main.effect_description(main.Effect.FRAGILE).lower())


    def test_growing_shrinking_effects_are_defined_and_shop_available(self):
        for effect, name in ((main.Effect.GROWING, "Growing"),
                             (main.Effect.SHRINKING, "Shrinking")):
            with self.subTest(effect=name):
                self.assertIn(effect, main.Effect.ORDER)
                self.assertIn(effect, main.Effect.REAL_ORDER)
                self.assertEqual(main.Effect.name(effect), name)
                self.assertGreater(main.COMPONENT_PRICES[(main.Component.EFFECT, effect)], 0)
                self.assertTrue(main.effect_description(effect))


    def test_shop_blocks_have_real_or_no_effects(self):
        # A pre-built block's effects are always real ones; it may also roll
        # NO effect at all (a plain wall), but never the literal None effect.
        for _ in range(60):
            item = self.game.shop._random_block_offer(0, 0)
            self.assertLessEqual(len(item.effects), len(main.Effect.REAL_ORDER))
            self.assertNotIn(main.Effect.NONE, item.effects)
            self.assertTrue(all(e in main.Effect.REAL_ORDER for e in item.effects))

    def test_random_shop_blocks_can_have_no_effect(self):
        # Over many rolls, pre-built blocks sometimes have no effect (a plain
        # wall) and sometimes have real effects.
        plain = effectful = 0
        for _ in range(400):
            item = self.game.shop._random_block_offer(0, 0)
            if item.effects:
                effectful += 1
            else:
                plain += 1
        self.assertGreater(plain, 0)
        self.assertGreater(effectful, 0)

    def test_buying_portal_block_adds_two_copies_with_same_number(self):
        self.game.toolbox.items.clear()
        portal = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.PORTAL,
                                main.Scorer.NONE, 0, 50, "Portal Block")
        self.game.cash = 1000

        self.game._buy_shop_item(portal)

        # Buying one portal block yields a pair that shares a fresh number: the
        # offer itself is the first half, unlocked where it lay.
        portals = [i for i in self.game.toolbox.items if getattr(i, "effect", None) == main.Effect.PORTAL]
        self.assertEqual(len(portals), 2)
        self.assertEqual(portals[0].portal_number, portals[1].portal_number)
        self.assertGreater(portals[0].portal_number, 0)
        self.assertIn(portal, self.game.toolbox.items)
        self.assertGreater(portal.portal_number, 0)
        self.assertEqual(self.game.cash, 1000 - portal.price)  # charged once
        self.assertEqual(len(self.game.toolbox.items), 2)


    def test_buying_non_portal_block_adds_single_item(self):
        self.game.toolbox.items.clear()
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 10, 20, "B")
        self.game.cash = 1000

        self.game._buy_shop_item(block)

        self.assertEqual(len(self.game.toolbox.items), 1)
        self.assertIs(self.game.toolbox.items[0], block)  # the offer itself
        self.assertEqual(self.game.toolbox.items[0].shape, block.shape)


    def test_a_portal_pair_still_joins_a_full_board(self):
        # The board can be full, but a purchase is never refused: both halves are
        # owned, and whichever squares free up later takes them (see Toolbox.add).
        self.game.toolbox.items.clear()
        self.game.toolbox.stash.clear()
        for x in range(main.GRID_WIDTH):
            for y in range(main.GRID_HEIGHT):
                self.game.grid[(x, y)] = main.Block(x, y, scorer=main.Scorer.NONE)
        self.game.ensure_board_cells()
        portal = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.PORTAL,
                                main.Scorer.NONE, 0, 50, "Portal Block")
        self.game.cash = 1000

        self.game._buy_shop_item(portal)

        portals = [i for i in self.game.toolbox.every_item()
                   if getattr(i, "effect", None) == main.Effect.PORTAL]
        self.assertEqual(len(portals), 2)
        self.assertEqual(portals[0].portal_number, portals[1].portal_number)
        self.assertEqual(self.game.cash, 1000 - self.game._buy_price(portal))


    def test_assembling_portal_block_adds_two_copies_with_same_number(self):
        self.game.toolbox.items.clear()
        shape_c = main.Component.shape_component(main.Shape.RECT)
        effect_c = main.Component.effect_component(main.Effect.PORTAL)
        scorer_c = main.Component.scorer_component(main.Scorer.NONE)
        for component in (shape_c, effect_c, scorer_c):
            self.game.toolbox.add(component)
            self.game._use_component(component)

        self.game._assemble_block()

        portals = [i for i in self.game.toolbox.items
                   if getattr(i, "effect", None) == main.Effect.PORTAL]
        self.assertEqual(len(portals), 2)
        self.assertEqual(portals[0].portal_number, portals[1].portal_number)
        self.assertGreater(portals[0].portal_number, 0)
        # One of the pair is equipped, and it is a block built from that pair.
        self.assertTrue(self.game.has_selected)
        held = self.game.selected_toolbox_item
        self.assertEqual(getattr(held, "portal_number", 0),
                         portals[0].portal_number)


    def test_assembling_multi_effect_block_preserves_all_effects(self):
        self.game.toolbox.items.clear()
        shape_c = main.Component.shape_component(main.Shape.RECT)
        scorer_c = main.Component.scorer_component(main.Scorer.CHIPS_ADD, 10)
        bouncy = main.Component.effect_component(main.Effect.BOUNCY)
        piston = main.Component.effect_component(main.Effect.PISTON)
        for component in (shape_c, scorer_c, bouncy, piston):
            self.game.toolbox.add(component)
            self.game._use_component(component)

        self.game._assemble_block()

        blocks = [i for i in self.game.toolbox.items if i.kind == "block"]
        self.assertEqual(len(blocks), 1)
        self.assertEqual(set(blocks[0].effects), {main.Effect.BOUNCY, main.Effect.PISTON})
        self.assertEqual(blocks[0].effect, main.Effect.BOUNCY)  # first effect
        self.assertTrue(blocks[0].has_effect(main.Effect.PISTON))


    def test_disassembling_multi_effect_block_returns_all_effect_components(self):
        self.game.toolbox.items.clear()
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.BOUNCY,
                               main.Scorer.CHIPS_ADD, 10, 20, "B",
                               effects=[main.Effect.BOUNCY, main.Effect.PISTON])
        self.game.toolbox.add(block)
        self.game.selected_toolbox_item = block
        self.game.cash = 100

        self.game._disassemble_block()

        effects = [i for i in self.game.toolbox.items if i.kind == main.Component.EFFECT]
        self.assertEqual(len(effects), 2)
        self.assertEqual({e.value for e in effects}, {main.Effect.BOUNCY, main.Effect.PISTON})


    def test_disassembling_portal_block_deletes_paired_toolbox_block(self):
        self.game.toolbox.items.clear()
        a = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.PORTAL, main.Scorer.NONE,
                           0, 50, "Portal A", portal_number=7)
        b = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.PORTAL, main.Scorer.NONE,
                           0, 50, "Portal B", portal_number=7)
        self.game.toolbox.add(a)
        self.game.toolbox.add(b)
        self.game.cash = 100
        self.game.selected_toolbox_item = a

        self.game._disassemble_block()

        # The paired portal block is deleted; only a's three parts remain.
        self.assertEqual(len([i for i in self.game.toolbox.items if i.kind == "block"]), 0)
        self.assertEqual(len(self.game.toolbox.items), 3)
        self.assertNotIn(b, self.game.toolbox.items)


    def test_disassembling_portal_block_deletes_paired_grid_block(self):
        self.game.toolbox.items.clear()
        a = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.PORTAL, main.Scorer.NONE,
                           0, 50, "Portal A", portal_number=7)
        b = main.Block(5, 5, shape=main.Shape.RECT, effect=main.Effect.PORTAL,
                       scorer=main.Scorer.NONE, portal_number=7)
        self.game.toolbox.add(a)
        self.game.grid[(5, 5)] = b
        self.game.cash = 100
        self.game.selected_toolbox_item = a

        self.game._disassemble_block()

        self.assertNotIn((5, 5), self.game.grid)  # the placed paired portal is deleted


    def test_refunding_portal_block_preserves_number(self):
        block = main.Block(2, 3, shape=main.Shape.RECT, effect=main.Effect.PORTAL,
                           scorer=main.Scorer.NONE, portal_number=9)
        self.game.toolbox.items.clear()

        self.game._refund_block(block)

        portal = [i for i in self.game.toolbox.items if i.effect == main.Effect.PORTAL]
        self.assertEqual(len(portal), 1)
        self.assertEqual(portal[0].portal_number, 9)


    def test_selling_portal_block_deletes_paired_toolbox_block(self):
        self.game.toolbox.items.clear()
        a = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.PORTAL, main.Scorer.NONE,
                           0, 50, "Portal A", portal_number=7)
        b = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.PORTAL, main.Scorer.NONE,
                           0, 50, "Portal B", portal_number=7)
        self.game.toolbox.add(a)
        self.game.toolbox.add(b)
        self.game._equip_block(a)
        self.game.cash = 50

        self.game._sell_selected_item()

        self.assertEqual(self.game.cash, 50 + a.price // 2)
        self.assertNotIn(a, self.game.toolbox.items)
        self.assertNotIn(b, self.game.toolbox.items)  # the paired portal is deleted too
        self.assertEqual(len([i for i in self.game.toolbox.items if i.kind == "block"]), 0)


    def test_selling_portal_block_deletes_paired_grid_block(self):
        self.game.toolbox.items.clear()
        a = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.PORTAL, main.Scorer.NONE,
                           0, 50, "Portal A", portal_number=7)
        b = main.Block(5, 5, shape=main.Shape.RECT, effect=main.Effect.PORTAL,
                       scorer=main.Scorer.NONE, portal_number=7)
        self.game.toolbox.add(a)
        self.game.grid[(5, 5)] = b
        self.game._equip_block(a)
        self.game.cash = 50

        self.game._sell_selected_item()

        self.assertNotIn(a, self.game.toolbox.items)
        self.assertNotIn((5, 5), self.game.grid)  # the placed paired portal is deleted


    def test_selling_portal_block_deletes_partner_and_refunds(self):
        self.game.toolbox.items.clear()
        a = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.PORTAL, main.Scorer.NONE,
                           0, 50, "Portal A", portal_number=7)
        b = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.PORTAL, main.Scorer.NONE,
                           0, 50, "Portal B", portal_number=7)
        self.game.toolbox.add(a)
        self.game.toolbox.add(b)
        self.game.selected_toolbox_item = a
        self.game.cash = 50

        self.game._sell_selected_item()

        self.assertNotIn(a, self.game.toolbox.items)
        self.assertNotIn(b, self.game.toolbox.items)  # the partner is deleted
        self.assertEqual(self.game.cash, 50 + a.price // 2)


    def test_selling_non_portal_block_leaves_portal_pairs_alone(self):
        self.game.toolbox.items.clear()
        a = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.PORTAL, main.Scorer.NONE,
                           0, 50, "Portal A", portal_number=7)
        b = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.PORTAL, main.Scorer.NONE,
                           0, 50, "Portal B", portal_number=7)
        plain = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 10, 20, "Plain")
        for item in (a, b, plain):
            self.game.toolbox.add(item)
        self.game._equip_block(plain)
        self.game.cash = 50

        self.game._sell_selected_item()

        self.assertIn(a, self.game.toolbox.items)
        self.assertIn(b, self.game.toolbox.items)  # selling a plain block doesn't touch portals


    def test_placing_assembled_block_via_events(self):
        self.game.toolbox.items.clear()
        shape_c = main.Component.shape_component(main.Shape.RECT, 0, "Rect")
        effect_c = main.Component.effect_component(main.Effect.NONE, 0, "None")
        scorer_c = main.Component.scorer_component(main.Scorer.CHIPS_ADD, 10, 0, "+Chips")
        for component in (shape_c, effect_c, scorer_c):
            self.game.toolbox.add(component)
            self.game._use_component(component)
        self.game._assemble_block()

        event = mock.Mock()
        event.type = main.pygame.MOUSEBUTTONDOWN
        event.button = 1
        with mock.patch("main.pygame.mouse.get_pos", return_value=self._grid_pos(2, 4)), \
             mock.patch("main.pygame.event.get", return_value=[event]):
            self.game.handle_events()

        self.assertIn((2, 4), self.game.grid)
        self.assertFalse(self.game.has_selected)  # one block per assembly
        # The assembled block keeps the inventory spot it was assembled into
        # (see _place_block_at), so it is still one block there — just marked as
        # standing on the board.
        blocks = [i for i in self.game.toolbox.items if i.kind == "block"]
        self.assertEqual(len(blocks), 1)
        self.assertEqual(blocks[0].placed_cell, (2, 4))


class EarthquakeTests(GameTestCase):
    """Earthquake: every magnitude a PACK deals comes out 10% higher."""

    def _own_earthquake(self):
        self.game.cards.append(main.CardItem(main.Card.EARTHQUAKE, 38))
        self._seat_cards()

    def _rolled_components(self):
        """Some pack components, all rolled from one seed.

        Each entry is ("scorer" | "effect", value, magnitude), the shape
        _expected reads.
        """
        random.seed(11)
        out = []
        for source in (main.Pack.EFFECT, main.Pack.SCORER) * 3:
            item = self.game.shop._offer_of(source, 0, 0)
            out.append((item.kind, item.value, item.amount))
        return out

    def _expected(self, offered):
        """What one offer's magnitude should read, raised and re-rounded."""
        kind, value, magnitude = offered
        average = (main.Scorer.DEFAULT_AMOUNT.get(value, 0)
                   if kind == "scorer" else main.Effect.MAGNITUDE.get(value, 0))
        return round(magnitude * main.EARTHQUAKE_MAGNITUDE_FACTOR,
                     main.magnitude_precision(average))

    def test_earthquake_card_data(self):
        self.assertIn(main.Card.EARTHQUAKE, main.Card.ORDER)
        self.assertEqual(main.Card.name(main.Card.EARTHQUAKE), "Earthquake")
        self.assertEqual(main.Card.PRICES[main.Card.EARTHQUAKE], 38)
        self.assertEqual(main.Card.rarity_name(main.Card.EARTHQUAKE), "Unusual")
        self.assertTrue(main.Card.comment(main.Card.EARTHQUAKE))
        self.assertIn("0.1", main.Card.description(main.Card.EARTHQUAKE))
        self.assertIn(main.Card.EARTHQUAKE, main.Card.COLORS)
        self.assertIn(main.Card.EARTHQUAKE, main.Card.GLYPHS)
        # A passive utility card like Coupon's: the roller owns the mechanic and
        # reads the card, so it is neither grouped nor measured.
        self.assertIsNone(components.match_group_card_meta(main.Card.EARTHQUAKE))
        self.assertIsNone(components.card_scorer(main.Card.EARTHQUAKE))
        self.assertNotIn(main.Card.EARTHQUAKE, components.NAMED_CARD_ORDER)
        self.assertEqual(main.EARTHQUAKE_MAGNITUDE_FACTOR, 1.1)

    def test_the_quake_factor_is_the_card(self):
        self.assertEqual(self.game.shop._quake_factor(), 1.0)
        # Without the card a magnitude is handed back untouched.
        self.assertEqual(self.game.shop._quake(30, 30), 30)
        self.assertEqual(self.game.shop._quake(4.4, 4), 4.4)

        self._own_earthquake()

        self.assertEqual(self.game.shop._quake_factor(), 1.1)
        self.assertEqual(self.game.shop._quake(30, 30), 33)
        # A reroll keeps the precision a magnitude of its size means.
        self.assertEqual(self.game.shop._quake(4.4, 4), 4.84)
        # The Card cutter silences it like every other card effect.
        self.game.disabled_card = self.game.cards[-1]
        self.assertEqual(self.game.shop._quake_factor(), 1.0)

    def test_every_component_a_pack_rolls_is_a_tenth_higher(self):
        # The raise is applied to the ROLL (see Shop._quake), so an offer is the
        # quake of what the same roller would have dealt unraised: the same seed
        # rolls the same OFFER (kind and value), and only the magnitude differs.
        # A scorer with no magnitude to roll (Lucky, Start, Finish) stays 0
        # either way — there is nothing to raise.
        plain = self._rolled_components()

        self._own_earthquake()
        raised = self._rolled_components()

        self.assertEqual(len(plain), 6)
        for offered, raised_offer in zip(plain, raised):
            self.assertEqual(offered[:2], raised_offer[:2])
            self.assertAlmostEqual(raised_offer[2], self._expected(offered),
                                   msg=f"{offered[0]} offer {offered[1]}")

    def test_the_block_rolls_are_raised_too(self):
        # A pre-built block rolls its own scorer amount and effect strengths;
        # both are the shop's rolls, so both are quaked (and the same seed
        # gives the same block to compare against).
        def roll_one_block():
            random.seed(31)
            return self.game.shop._offer_of(main.Pack.BLOCK, 0, 0)

        plain = roll_one_block()

        self._own_earthquake()
        raised = roll_one_block()

        # The same block — the same draws decide its parts and its tier — at a
        # raised strength.
        self.assertEqual(plain.scorer, raised.scorer)
        self.assertEqual(plain.effects, raised.effects)
        self.assertAlmostEqual(raised.amount, self._expected(
            ("scorer", plain.scorer, plain.amount)))
        for effect, magnitude in plain.effect_amounts.items():
            self.assertAlmostEqual(
                raised.effect_amounts[effect],
                round(magnitude * main.EARTHQUAKE_MAGNITUDE_FACTOR,
                      main.magnitude_precision(
                          main.Effect.MAGNITUDE.get(effect, 0))))

    def test_a_bought_piece_keeps_the_raised_magnitude(self):
        # The quake is applied to the ROLL, so what the player buys carries the
        # raise for good — selling the card afterwards does not shrink it.
        self._own_earthquake()
        # A scorer PIECE off the shelf (a run role is dealt as a whole block).
        offer = None
        for _ in range(200):
            dealt = self.game.shop._offer_of(main.Pack.SCORER, 1,
                                             main.SHOP_ITEM_ROW)
            if dealt.kind == main.Component.SCORER:
                offer = dealt
                break
        self.assertIsNotNone(offer, "no scorer piece was dealt")
