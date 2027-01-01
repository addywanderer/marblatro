"""One scorer's payoff, behaviour and description.

Split out of the old tests/test_run_scoring.py; the shared Game, helpers and
imports live in tests/game_test_case.py.
"""

from tests.game_test_case import *


class ScorersTests(GameTestCase):
    """One scorer's payoff, behaviour and description."""


    def test_none_scorer_block_still_triggers_for_red_border(self):
        # A Scorer.NONE block grants no chips, but it still "triggers" when a
        # marble touches it, so it shows the used (red border) state.
        block = main.Block(0, 0, scorer=main.Scorer.NONE)
        marble = self._add_marble()
        self.game.run_active = True
        self.assertEqual(block.triggers_left, 1)

        marble.collisions_last_tick = []
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])

        self.assertEqual(block.triggers_left, 0)  # red border state
        self.assertEqual(self.game.score_chips, 0)  # no score effect
        self.assertEqual(self.game.score_mult, 1)


    def test_no_effect_none_scorer_block_stays_black(self):
        # A plain wall (no effect, scorer None) keeps the dark wall look.
        block = main.Block(0, 0, shape=main.Shape.RECT,
                           scorer=main.Scorer.NONE, origin=(0, 0))
        block.rect.topleft = (0, 0)
        surface = pygame.Surface([main.GRID_SIZE] * 2)
        prev = main.BLOCK_BORDERS_ON
        try:
            main.BLOCK_BORDERS_ON = False
            block.draw(surface)
            self.assertEqual(surface.get_at(
                (main.GRID_SIZE // 2, main.GRID_SIZE // 2))[:3], main.BLACK)
        finally:
            main.BLOCK_BORDERS_ON = prev


    def test_mult_scorer_multiplies_score(self):
        # An xMult block PAYS its factor with the touch that fires it: a scorer
        # pays out where the marble collides with it (see _apply_xmult_now), so
        # the multiplier moves on the spot and the run banks nothing for it.
        block = main.Block(0, 0, scorer=main.Scorer.MULT_MUL)
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game.run_active = True

        self.game._handle_block_contacts([block])

        self.assertAlmostEqual(self.game.score_mult, 1.5)      # paid on the touch
        self.assertEqual(self.game.run_xmult_pending, 1.0)     # nothing banked
        self.assertEqual(self.game.score_chips, 0)


    def test_quick_scorer_adds_mult_based_on_marble_speed(self):
        # User request: "make the 'quick' scorer pay mult instead of chips,
        # proportional to the speed of the marble when it hits the block (ex.
        # +0.01 mult per px/s the marble is travelling when the marble hits it).
        # Make that proportion (ex. 0.01) that block's magnitude."
        block = main.Block(0, 0, scorer=main.Scorer.QUICK,
                           scorer_amount=main.Scorer.DEFAULT_AMOUNT[main.Scorer.QUICK])
        marble = self._add_marble()
        marble.chips = 0
        marble.mult = 0
        marble.velocity = np.array([2000.0, 0.0])
        marble.collisions_this_tick = [block]
        self.game.run_active = True

        self.game._handle_block_contacts([block])

        self.assertEqual(self.game.score_chips, 0)
        self.assertAlmostEqual(self.game.score_mult, 2000.0 * main.QUICK_SCALE)
        self.assertEqual(block.triggers_left, 0)  # a scoring block, once per run


    def test_the_quick_blocks_rate_is_its_magnitude(self):
        # The proportion is the block's own magnitude, so a strengthened Quick
        # block pays more for the same speed.
        self.game.run_active = True
        gains = []
        for rate in (0.01, 0.03):
            block = main.Block(0, 0, scorer=main.Scorer.QUICK, scorer_amount=rate)
            marble = self._add_marble()
            marble.chips = 0
            marble.mult = 0
            marble.velocity = np.array([1000.0, 0.0])
            marble.collisions_this_tick = [block]
            self.game._handle_block_contacts([block])
            gains.append(self.game.score_mult)

        self.assertAlmostEqual(gains[0], 10.0)
        self.assertAlmostEqual(gains[1], 30.0)


    def test_quick_scorer_rewards_faster_marbles_more(self):
        self.game.run_active = True
        gains = []
        for speed in (1000.0, 4000.0):
            block = main.Block(0, 0, scorer=main.Scorer.QUICK)
            marble = self._add_marble()
            marble.chips = 0
            marble.mult = 0
            marble.velocity = np.array([speed, 0.0])
            marble.collisions_this_tick = [block]
            self.game._handle_block_contacts([block])
            gains.append(self.game.score_mult)

        self.assertGreater(gains[1], gains[0])


    def test_quick_scorer_scores_with_effects_that_pin_marble(self):
        # Effects that hold the marble to rest at the scoring moment (gravity,
        # accelerator, black hole, slippery, fragile) used to read as zero speed
        # and award nothing. Quick now measures the marble's recent peak speed
        # at impact, so every effect still scores.
        for eff in (main.Effect.GRAVITY, main.Effect.ACCELERATOR,
                    main.Effect.BLACK_HOLE, main.Effect.SLIPPERY,
                    main.Effect.FRAGILE):
            mult, block = self._run_quick_drop(eff)
            self.assertGreater(mult, 0, f"{main.Effect.name(eff)} Quick should score")
            self.assertEqual(block.triggers_left, 0)


    def test_quick_scorer_scores_on_rotating_block(self):
        mult, block = self._run_quick_drop(main.Effect.ROTATE)
        self.assertGreater(mult, 0, "Rotate Quick should score")
        self.assertEqual(block.triggers_left, 0)


    def test_pipe_scorer_triggers_when_marble_passes_through_gap(self):
        # A marble passing through a pipe's central cavity (without touching
        # the pillars) still triggers the pipe's scorer.
        chips, left = self._pipe_drop()
        self.assertEqual(chips, 30)
        self.assertEqual(left, 0)


    def test_pipe_scorer_triggers_through_rotated_gap(self):
        # The A key rotates a pipe to a horizontal gap; passing through that
        # cavity also triggers the scorer.
        chips, left = self._pipe_drop(angle=90)
        self.assertEqual(chips, 30)
        self.assertEqual(left, 0)


    def test_drain_scorer_triggers_when_marble_falls_through_funnel(self):
        # A drain's scorer triggers while the marble falls through its funnel,
        # even though the marble never touches the curved walls — the same rule
        # the pipe's central cavity follows (see physics._inside_drain_cavity).
        chips, left = self._drain_drop()
        self.assertEqual(chips, 30)
        self.assertEqual(left, 0)


    def test_cash_scorer_gives_dollars_when_touched(self):
        block = main.Block(0, 0, scorer=main.Scorer.CASH)
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game.run_active = True
        self.game.cash = 100

        self.game._handle_block_contacts([block])

        self.assertEqual(self.game.cash, 115)  # $15 per trigger
        self.assertEqual(block.triggers_left, 0)


    def test_cash_and_lucky_cash_count_to_last_run_cash_gained(self):
        # Cash-scorer and Lucky $40 payouts are added to cash as they happen,
        # tracked in run_cash_gained, and then folded into last_run_cash_gained
        # when the run is awarded — so every dollar earned shows up there.
        self.game.cash = 0
        # Touch a Cash block: +$15.
        cash_block = main.Block(0, 0, scorer=main.Scorer.CASH)
        m = self._add_marble()
        m.collisions_this_tick = [cash_block]
        self.game.run_active = True
        self.game._handle_block_contacts([cash_block])
        # Land a Lucky cash roll: +$40.
        lucky = main.Block(0, 0, scorer=main.Scorer.LUCKY)
        m2 = self._add_marble()
        m2.collisions_this_tick = [lucky]
        with mock.patch.object(self.game.run_rng, "random",
                               side_effect=[0.9, 0.0]):
            self.game._handle_block_contacts([lucky])
        self.assertEqual(self.game.run_cash_gained, 55)
        self.assertEqual(self.game.cash, 55)

        # Award a run with no score-based gain: flat $20 + 10% interest on the
        # 55 held ($5). The whole 55 is folded into last_run_cash_gained.
        self.game.score_total = 1
        self.game._award_cash()
        self.assertEqual(self.game.run_cash_gained, 0)  # folded & cleared
        self.assertEqual(self.game.cash, 55 + 20 + 5)
        self.assertEqual(self.game.last_run_cash_gained, 55 + 20 + 5)




    def test_sharp_scorer_triples_the_multiplier_when_touched(self):
        # Sharp's own factor lands with the touch (see _apply_xmult_now), so the
        # multiplier moves during the run rather than as it settles.
        block = main.Block(0, 0, scorer=main.Scorer.SHARP)
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game.run_active = True

        self.game._handle_block_contacts([block])

        self.assertAlmostEqual(self.game.score_mult, block.scorer_amount)
        self.assertEqual(self.game.run_xmult_pending, 1.0)
        self.assertEqual(block.triggers_left, 0)


    def test_sharp_scorer_block_destroyed_on_continue(self):
        # Sharp blocks have a 1/4 chance to be destroyed when the player moves
        # on from a run; non-Sharp blocks always survive.
        self.game.grid[(1, 1)] = main.Block(1, 1, scorer=main.Scorer.SHARP)
        self.game.grid[(2, 2)] = main.Block(2, 2, scorer=main.Scorer.SHARP)
        self.game.grid[(3, 3)] = main.Block(3, 3, scorer=main.Scorer.CHIPS_ADD,
                                             scorer_amount=10)
        self.game.run_complete = True
        self.game.awaiting_after_run = True
        # The deck cycle takes every block off the board when a run is
        # continued, so it is held aside here: what is under test is the SHARP
        # destruction rule, not the rebuild.
        with mock.patch.object(self.game, "_cycle_deck"), \
                mock.patch("main.random.random", return_value=0.0):  # always destroyed
            self.game._continue_run()
        self.assertNotIn((1, 1), self.game.grid)
        self.assertNotIn((2, 2), self.game.grid)
        self.assertIn((3, 3), self.game.grid)


    def test_sharp_scorer_block_survives_continue_when_lucky(self):
        self.game.grid[(1, 1)] = main.Block(1, 1, scorer=main.Scorer.SHARP)
        self.game.run_complete = True
        self.game.awaiting_after_run = True
        with mock.patch.object(self.game, "_cycle_deck"), \
                mock.patch("main.random.random", return_value=0.9):  # no destruction
            self.game._continue_run()
        self.assertIn((1, 1), self.game.grid)

    def test_sharps_break_chance_is_a_magnitude(self):
        # User request: "for all fractions that an item contains ..., convert that
        # fraction into a decimal and make that decimal a magnitude". Sharp's 1/4
        # destruction chance is the scorer's own "chance" magnitude now (0.25),
        # so a Strength aimed at the block raises the odds it breaks at.
        self.assertEqual(main.MAGNITUDES.SHARP_BREAK_CHANCE, 0.25)
        block = main.Block(1, 1, scorer=main.Scorer.SHARP)
        self.assertIn("chance", [slot.key for slot in block.magnitude_slots()])
        self.assertAlmostEqual(block.magnitude("chance"), 0.25)
        self.assertIn("0.25", main.scorer_description(main.Scorer.SHARP))
        self.game.grid[(1, 1)] = block
        self.game.run_complete = True
        self.game.awaiting_after_run = True
        # A roll of 0.3 survives the catalogue 0.25 ... unless the block has been
        # scaled to 0.5, when the same roll breaks it.
        with mock.patch.object(self.game, "_cycle_deck"), \
                mock.patch("main.random.random", return_value=0.3):
            self.game._continue_run()
        self.assertIn((1, 1), self.game.grid)
        self.game.grid[(1, 1)] = block
        self.game.scale_item_magnitudes(block, 2.0)
        self.assertAlmostEqual(block.magnitude("chance"), 0.5)
        self.game.run_complete = True
        self.game.awaiting_after_run = True
        with mock.patch.object(self.game, "_cycle_deck"), \
                mock.patch("main.random.random", return_value=0.3):
            self.game._continue_run()
        self.assertNotIn((1, 1), self.game.grid)

    def test_luckys_two_chances_are_magnitudes(self):
        # ...and Lucky's 1/3 and 1/9 are its two chance magnitudes (0.33 and
        # 0.11), read off the block that rolls them: a box scaled to a certainty
        # wins both whatever the dice say. Its 20 mult and $40 are magnitudes too
        # (user request: "make the scorer, 'lucky', give 20 mult instead of 130
        # chips. make its 20 mult, 40 cash, and its 0.33/0.11 chance of each,
        # respectively, all part of that scorer's magnitude").
        self.assertEqual(main.MAGNITUDES.LUCKY_MULT_CHANCE, 0.33)
        self.assertEqual(main.MAGNITUDES.LUCKY_CASH_CHANCE, 0.11)
        block = main.Block(0, 0, scorer=main.Scorer.LUCKY)
        self.assertEqual([slot.key for slot in block.magnitude_slots()],
                         ["amount", "mult", "cash", "chance_mult",
                          "chance_cash"])
        self.assertEqual(block.magnitude("mult"), 20)
        self.assertEqual(block.magnitude("cash"), 40)
        self.assertAlmostEqual(block.magnitude("chance_mult"), 0.33)
        self.assertAlmostEqual(block.magnitude("chance_cash"), 0.11)
        self.game.cash = 0
        self.game.score_chips = 0
        self.game.scale_item_magnitudes(block, 10.0)
        rolled = self.game._roll_random_output(main.Scorer.LUCKY, block)
        self.assertTrue(rolled["mult"])
        self.assertTrue(rolled["cash"])
        # ...and at the catalogue chances a roll of 0.5 wins neither.
        plain = main.Block(0, 0, scorer=main.Scorer.LUCKY)
        with mock.patch.object(self.game.run_rng, "random", return_value=0.5):
            rolled = self.game._roll_random_output(main.Scorer.LUCKY, plain)
        self.assertFalse(rolled["mult"])
        self.assertFalse(rolled["cash"])


    def test_parts_scorer_banks_a_component_per_trigger(self):
        # Parts banks one component per trigger and hands NOTHING over while
        # the run plays: the bank is granted only once the player continues
        # the run. (Its old point system stays gone — no points are banked.)
        self.game.toolbox.items.clear()
        self.game.run_active = True
        for _ in range(2):
            block = main.Block(0, 0, scorer=main.Scorer.PARTS)
            marble = self._add_marble()
            marble.collisions_this_tick = [block]
            self.game._handle_block_contacts([block])
        self.assertEqual(self._component_count(), 0)      # nothing granted yet
        self.assertEqual(self.game.parts_run_gain, 2)
        self.game.run_complete = True
        self.game.awaiting_after_run = True
        self.game._continue_run()
        self.assertEqual(self._component_count(), 2)      # granted on continue
        self.assertEqual(self.game.parts_run_gain, 0)
        self.assertNotIn("point", main.scorer_description(main.Scorer.PARTS).lower())


    def test_parts_scorer_banks_one_component_per_single_trigger(self):
        # A lone Parts trigger banks exactly one whole component, and only
        # continuing the run hands it over.
        self.game.toolbox.items.clear()
        self.game.run_active = True
        block = main.Block(0, 0, scorer=main.Scorer.PARTS)
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertEqual(self.game.parts_run_gain, 1)
        self.game.run_complete = True
        self.game.awaiting_after_run = True
        self.game._continue_run()
        self.assertEqual(self.game.parts_run_gain, 0)
        self.assertEqual(self._component_count(), 1)


    def test_parts_bank_is_dropped_when_the_run_is_restarted(self):
        # Only a CONTINUE hands the bank over: restarting the run (R) or
        # starting a fresh one discards it with every other per-run gain.
        # (reset_run refuses to build a run with no Start block on the board.)
        self.game.toolbox.items.clear()
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.run_active = True
        block = main.Block(0, 0, scorer=main.Scorer.PARTS)
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertEqual(self.game.parts_run_gain, 1)
        self.assertTrue(self.game.reset_run())
        self.assertEqual(self.game.parts_run_gain, 0)
        self.assertEqual(self._component_count(), 0)


    def test_parts_reward_comes_home_even_when_the_board_is_full(self):
        # A full board never withholds a reward: the piece is owned and waits for
        # a square (see Toolbox.add), and it comes home on CONTINUE.
        self.game.toolbox.items.clear()
        self.game.toolbox.stash.clear()
        for x in range(main.GRID_WIDTH):
            for y in range(main.GRID_HEIGHT):
                self.game.grid[(x, y)] = main.Block(x, y, scorer=main.Scorer.NONE)
        self.game.ensure_board_cells()
        self.game.parts_run_gain = 1
        self.game.run_complete = True
        self.game.awaiting_after_run = True

        self.game._continue_run()

        granted = [i for i in self.game.toolbox.every_item()
                   if getattr(i, "kind", None) in (main.Component.SHAPE,
                                                   main.Component.EFFECT,
                                                   main.Component.SCORER)]
        self.assertEqual(len(granted), 1)


    def test_parts_description_states_when_the_reward_arrives(self):
        # The rule is in the text the player reads: a Parts piece says its
        # component is handed over once the level is continued, both on a block
        # and as a card's payoff.
        self.assertIn("handed over once the level is continued",
                      main.scorer_description(main.Scorer.PARTS, 1))
        card = main.match_group_card(main.match_group_for_shape(main.Shape.PIPE),
                                     main.Scorer.PARTS)
        self.assertIn("handed over once the level is continued",
                      main.Card.description(card))

    def test_every_resource_scorer_says_its_points_bank_each_level(self):
        # User request: "in each one's info pop-up, say that its points are
        # banked each level, not each roll." The four that bank something say it
        # in every place their text is read: the block/component scorer row, the
        # card's own description, and the info box the player hovers.
        note = "Banked each level, not each roll"
        group = main.match_group_for_shape(main.Shape.PIPE)
        for scorer in (main.Scorer.SHREDS, main.Scorer.RUBBLE,
                       main.Scorer.PICKY, main.Scorer.PARTS):
            with self.subTest(scorer=main.Scorer.name(scorer)):
                amount = main.Scorer.DEFAULT_AMOUNT[scorer]
                self.assertIn(note, main.scorer_description(scorer, amount))
                component = main.Component.scorer_component(scorer,
                                                            amount=amount)
                rows = dict(self.game._describe_item(component))
                self.assertTrue(any(note in row for row in rows.values()),
                                rows)
                card = main.match_group_card(group, scorer)
                self.assertIn(note, main.Card.description(card))
                self.assertIn(note, main.card_description(card, 1.4))
                block = main.Block(0, 0, scorer=scorer, scorer_amount=amount)
                rows = dict(self.game._describe_item(block))
                self.assertTrue(any(note in row for row in rows.values()),
                                rows)
        # ...and nothing else claims to bank anything.
        for scorer in main.Scorer.ORDER:
            if scorer in (main.Scorer.SHREDS, main.Scorer.RUBBLE,
                          main.Scorer.PICKY, main.Scorer.PARTS):
                continue
            self.assertEqual(main.resource_bank_note(scorer), "",
                             main.Scorer.name(scorer))
            self.assertNotIn("each level",
                             main.scorer_description(scorer))


    def test_picky_points_convert_to_a_structure_on_continue(self):
        # Two Picky points earned during a run convert into one PERMANENT
        # STRUCTURE after a run (user request: "a permanent new random structure
        # generated every run"), and that structure is on the board every run
        # from then on.
        self.game.run_active = True
        for _ in range(2):
            block = main.Block(0, 0, scorer=main.Scorer.PICKY)
            marble = self._add_marble()
            marble.collisions_this_tick = [block]
            self.game._handle_block_contacts([block])
        self.assertEqual(self.game.option_run_gain, 1.0)
        self.assertEqual(self.game.bonus_structures, 0)
        self.game.run_complete = True
        self.game.awaiting_after_run = True
        self.game._continue_run()
        self.assertEqual(self.game.option_run_gain, 0)
        self.assertEqual(self.game.option_points, 0)
        self.assertEqual(self.game.bonus_structures, 1)
        # ...and it is standing on the board as a free structure, not a shelf
        # slot: it is scenery a card opens, laid out with the level.
        extra = [item for item in self.game.shop.items
                 if getattr(item, "is_bonus_structure", False)]
        self.assertEqual(len(extra), 1)
        self.assertIsNotNone(self.game.item_cell(extra[0]))
        self.assertIn(extra[0].value, main.Structure.ORDER)

    def test_picky_leftover_points_bank_on_continue(self):
        # Points below a whole point stay banked for a future run: three Picky
        # triggers bank 1.5 points, one converts and the 0.5 stays.
        self.game.run_active = True
        for _ in range(3):
            block = main.Block(0, 0, scorer=main.Scorer.PICKY)
            marble = self._add_marble()
            marble.collisions_this_tick = [block]
            self.game._handle_block_contacts([block])
        self.assertEqual(self.game.option_run_gain, 1.5)
        self.game.run_complete = True
        self.game.awaiting_after_run = True
        self.game._continue_run()
        self.assertEqual(self.game.option_run_gain, 0)
        self.assertEqual(self.game.option_points, 0.5)  # 1.5 - one point
        self.assertEqual(self.game.bonus_structures, 1)


    def test_shreds_scorer_points_convert_only_on_continue(self):
        # A shred trigger banks a whole point, which converts into a random
        # card after a run.
        self.game.cards.clear()
        self.game.run_active = True
        block = main.Block(0, 0, scorer=main.Scorer.SHREDS)
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertAlmostEqual(self.game.shred_run_gain, 1.0)
        self.assertEqual(self.game.cards, [])
        self.game.run_complete = True
        self.game.awaiting_after_run = True
        self.game._continue_run()
        self.assertEqual(self.game.shred_run_gain, 0)
        self.assertEqual(self.game.shred_points, 0)
        self.assertEqual(len(self.game.cards), 1)


    def test_rubble_scorer_points_convert_only_on_continue(self):
        # A rubble trigger banks a whole point, which converts into a random
        # block after a run.
        self.game.toolbox.items.clear()
        self.game.run_active = True
        block = main.Block(0, 0, scorer=main.Scorer.RUBBLE)
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertAlmostEqual(self.game.rubble_run_gain, 1.0)
        self.assertEqual(self.game.rubble_points, 0)
        blocks = [i for i in self.game.toolbox.items if getattr(i, "kind", None) == "block"]
        self.assertEqual(blocks, [])
        self.game.run_complete = True
        self.game.awaiting_after_run = True
        self.game._continue_run()
        self.assertEqual(self.game.rubble_run_gain, 0)
        self.assertEqual(self.game.rubble_points, 0)
        blocks = [i for i in self.game.toolbox.items if getattr(i, "kind", None) == "block"]
        self.assertEqual(len(blocks), 1)


    def test_the_ideas_scorer_is_gone(self):
        # User request: "remove the "ideas" scorer". Its points bought a random
        # action, and nothing banks them any more (see Scorer.RESOURCE_RATE).
        self.assertFalse(hasattr(main.Scorer, "IDEAS"))
        self.assertNotIn(12, main.Scorer.ORDER)
        self.assertNotIn(12, main.Scorer.SHOP_ORDER)
        self.assertNotIn(12, main.Scorer.RESOURCE_RATE)
        self.assertFalse(hasattr(self.game, "idea_points"))
        self.assertFalse(hasattr(self.game, "idea_run_gain"))


    def test_random_scorer_chips_branch_adds_thirty_five(self):
        self.game.score_chips = 100
        self.game.score_mult = 2
        self._trigger_random_block(0.0)  # first third -> +35 chips
        self.assertEqual(self.game.score_chips, 135)
        self.assertEqual(self.game.score_mult, 2)
        self.assertEqual(self._trigger_random_block(0.0).triggers_left, 0)


    def test_random_scorer_mult_branch_adds_five(self):
        self.game.score_chips = 100
        self.game.score_mult = 2
        self._trigger_random_block(0.5)  # middle third -> +5 mult
        self.assertEqual(self.game.score_chips, 100)
        self.assertEqual(self.game.score_mult, 7)


    def test_random_scorer_xmult_branch_multiplies_by_one_point_three(self):
        # The xMult reward is a scorer payoff like the other two, so it lands
        # with the touch: all three rewards pay where they trigger.
        self.game.score_chips = 100
        self.game.score_mult = 2
        self._trigger_random_block(0.9)  # last third -> +0.3 xMult (x1.3)
        self.assertEqual(self.game.score_chips, 100)
        self.assertAlmostEqual(self.game.score_mult, 2 * (1 + main.MAGNITUDES.RANDOM_XMULT))
        self.assertEqual(self.game.run_xmult_pending, 1.0)


    def test_random_scorer_uses_all_three_rewards_over_many_triggers(self):
        # Across many random triggers every reward appears (chips/mult/xMult
        # particles are green/blue/red respectively).
        colors = set()
        for _ in range(90):
            block = main.Block(0, 0, scorer=main.Scorer.RANDOM)
            marble = self._add_marble()
            marble.collisions_this_tick = [block]
            self.game.run_active = True
            self.game._handle_block_contacts([block])
            colors.add(self.game.score_particles[-1].color)
        self.assertEqual(colors, {main.GREEN, main.BLUE, main.RED})


    def test_random_scorers_three_rewards_are_its_magnitudes(self):
        # User request: "make the "random" scorer's +35 chips, 5 mult or +0.3
        # xmult all magnitudes of that scorer": all three are slots of the
        # scorer, so a strengthened block pays more of whichever one it landed.
        block = main.Block(0, 0, scorer=main.Scorer.RANDOM)
        self.assertEqual([slot.key for slot in block.magnitude_slots()],
                         ["amount", "chips", "mult", "xmult"])
        self.assertEqual(block.magnitude("chips"),
                         main.MAGNITUDES.RANDOM_CHIPS)
        self.assertEqual(block.magnitude("mult"), main.MAGNITUDES.RANDOM_MULT)
        self.assertAlmostEqual(block.magnitude("xmult"),
                               main.MAGNITUDES.RANDOM_XMULT)

        def payout(roll, strength):
            """Trigger a Random block scaled by ``strength`` on ``roll``.

            The marble starts at 0 chips and 1 mult, so a chips reward reads as
            the chips it paid and a mult one as 1 + the mult it added.
            """
            touched = main.Block(0, 0, scorer=main.Scorer.RANDOM)
            self.game.grid[(0, 0)] = touched
            self.game.scale_item_magnitudes(touched, strength)
            marble = self._add_marble()
            marble.chips, marble.mult = 0, 1
            marble.collisions_this_tick = [touched]
            self.game.run_active = True
            with mock.patch.object(self.game.run_rng, "random",
                                   return_value=roll):
                self.game._handle_block_contacts([touched])
            return self.game.score_chips, self.game.score_mult

        # Doubled: 70 chips, +10 mult, and x1.6 (1 + 0.6).
        self.assertEqual(payout(0.0, 2.0),
                         (2 * main.MAGNITUDES.RANDOM_CHIPS, 1))
        self.assertAlmostEqual(payout(0.5, 2.0)[1],
                               1 + 2 * main.MAGNITUDES.RANDOM_MULT)
        self.assertAlmostEqual(payout(0.9, 2.0)[1],
                               1 + 2 * main.MAGNITUDES.RANDOM_XMULT)


    def test_seed_scorer_gives_mult_for_each_seed_on_board(self):
        # Seed grants +4 mult (scorer_amount) for EVERY Seed block placed on
        # the board, including the touched block itself.
        self.game.grid[(0, 0)] = touched = main.Block(0, 0, scorer=main.Scorer.SEED)
        self.game.grid[(0, 1)] = main.Block(0, 1, scorer=main.Scorer.SEED)
        self.game.grid[(0, 2)] = main.Block(0, 2, scorer=main.Scorer.MULT_ADD)
        marble = self._add_marble()
        marble.collisions_this_tick = [touched]
        self.game.run_active = True
        self.game.score_mult = 2
        self.game._handle_block_contacts([touched])
        # 2 Seed blocks x +4 mult = +8 mult.
        self.assertEqual(self.game.score_mult, 10)
        self.assertEqual(touched.triggers_left, 0)


    def test_seed_with_no_other_seed_counts_itself(self):
        self.game.grid[(0, 0)] = touched = main.Block(0, 0, scorer=main.Scorer.SEED)
        marble = self._add_marble()
        marble.collisions_this_tick = [touched]
        self.game.run_active = True
        self.game.score_mult = 2
        self.game._handle_block_contacts([touched])
        self.assertEqual(self.game.score_mult, 6)  # 1 seed x +4


    def test_drill_scorer_marks_two_locked_squares_for_continue(self):
        # Touching a Drill block during a run banks two pending locked-square
        # unlocks (granted after a run, discarded on retry).
        self.game.grid[(0, 0)] = touched = main.Block(0, 0, scorer=main.Scorer.DRILL)
        marble = self._add_marble()
        marble.collisions_this_tick = [touched]
        self.game.run_active = True
        self.game.drill_run_units = 0
        self.game._handle_block_contacts([touched])
        self.assertEqual(self.game.drill_run_units, 2)
        self.assertEqual(touched.triggers_left, 0)


    def test_lucky_can_land_both_rolls_together(self):
        self.game.score_mult = 100
        self.game.cash = 50
        self._trigger_lucky([0.0, 0.0])  # mult roll hits AND cash roll hits
        self.assertEqual(self.game.score_mult, 120)
        self.assertEqual(self.game.cash, 90)


    def test_lucky_can_land_neither_roll(self):
        self.game.score_mult = 100
        self.game.cash = 50
        self._trigger_lucky([0.9, 0.9])  # neither roll hits
        self.assertEqual(self.game.score_mult, 100)
        self.assertEqual(self.game.cash, 50)


    def test_lucky_can_land_mult_only(self):
        self.game.score_mult = 100
        self.game.cash = 50
        self._trigger_lucky([0.1, 0.9])  # mult roll hits, cash roll misses
        self.assertEqual(self.game.score_mult, 120)
        self.assertEqual(self.game.cash, 50)


    def test_lucky_can_land_cash_only(self):
        self.game.score_mult = 100
        self.game.cash = 50
        self._trigger_lucky([0.9, 0.0])  # mult roll misses, cash roll hits
        self.assertEqual(self.game.score_mult, 100)
        self.assertEqual(self.game.cash, 90)


    def test_lucky_keeps_its_pre_rolled_outcome_for_the_whole_run(self):
        # The two Lucky rolls are chosen BEFORE the run (0.33 mult hit, 0.11
        # cash miss here), so the block pays 20 mult on every trigger and never
        # the $40 — even though these draws would have missed both.
        block = main.Block(0, 0, scorer=main.Scorer.LUCKY, trigger_limit=2)
        self.game.grid[(0, 0)] = block
        self.game.score_mult = 0
        self.game.cash = 0
        with mock.patch.object(self.game.run_rng, "random",
                               side_effect=[0.0, 0.9]):
            self.game._roll_run_random_outputs()
        self._touch_block(block, 0.9)
        self.assertEqual(self.game.score_mult, 20)
        self.assertEqual(self.game.cash, 0)
        self._touch_block(block, 0.9)
        self.assertEqual(self.game.score_mult, 40)
        self.assertEqual(self.game.cash, 0)
        self.assertEqual(block.triggers_left, 0)


    def test_lucky_cash_roll_repeats_and_counts_in_run_cash(self):
        # The cash roll is pre-rolled too: two triggers of one Lucky block pay
        # $40 twice, and both dollars land in the run's cash gain.
        block = main.Block(0, 0, scorer=main.Scorer.LUCKY, trigger_limit=2)
        self.game.grid[(0, 0)] = block
        self.game.score_chips = 0
        self.game.cash = 0
        with mock.patch.object(self.game.run_rng, "random",
                               side_effect=[0.9, 0.0]):
            self.game._roll_run_random_outputs()
        self._touch_block(block, 0.9)
        self._touch_block(block, 0.9)
        self.assertEqual(self.game.score_chips, 0)
        self.assertEqual(self.game.cash, 80)
        self.assertEqual(self.game.run_cash_gained, 80)


    def test_roomy_scales_with_more_unlocked_units(self):
        # A bigger unlocked region pays out proportionally more.
        self.game.unlocked_cells = {(x, y) for x in range(3) for y in range(3)}  # 9 units
        self.game.score_chips = 0
        block = main.Block(0, 0, scorer=main.Scorer.ROOMY)
        self.game.grid[(0, 0)] = block
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game.run_active = True
        self.game._handle_block_contacts([block])
        # User request: "roomy: 1 instead of 2".
        self.assertEqual(self.game.score_chips, 1 * 9)


    def test_rally_pays_mult_for_fresh_touches_before_it(self):
        # A Rally block grants +1 mult per fresh block contact this run that
        # happened before it; its own touch never counts.
        self.game.run_active = True
        self.game.score_mult = 2
        first = main.Block(0, 0, scorer=main.Scorer.MULT_ADD, scorer_amount=1)
        rally = main.Block(0, 1, scorer=main.Scorer.RALLY)
        self.game.grid[(0, 0)] = first
        self.game.grid[(0, 1)] = rally
        marble = self._add_marble()
        # Fresh touch #1: the plain mult block scores +1 mult.
        marble.collisions_this_tick = [first]
        self.game._handle_block_contacts([first])
        # Fresh touch #2: Rally pays for the 1 earlier touch.
        marble.collisions_this_tick = [rally]
        self.game._handle_block_contacts([rally])
        self.assertEqual(self.game.score_mult, 2 + 1 + 1)  # first +1, rally +1
        self.assertEqual(self.game.run_fresh_touches, 2)


    def test_rally_counts_re_touches_but_not_its_own(self):
        # Re-touching a block adds another fresh contact, so a later Rally
        # block pays more; its own touch is still excluded.
        self.game.run_active = True
        self.game.score_mult = 1
        first = main.Block(0, 0, scorer=main.Scorer.MULT_ADD, scorer_amount=1)
        rally = main.Block(0, 1, scorer=main.Scorer.RALLY)
        self.game.grid[(0, 0)] = first
        self.game.grid[(0, 1)] = rally
        marble = self._add_marble()
        marble.collisions_this_tick = [first]
        self.game._handle_block_contacts([first])   # touch 1 (+1 mult)
        marble.collisions_this_tick = [first]
        self.game._handle_block_contacts([first])   # touch 2 (re-touch, no score)
        marble.collisions_this_tick = [rally]
        self.game._handle_block_contacts([rally])   # touch 3, pays 2
        self.assertEqual(self.game.score_mult, 1 + 1 + 2)


    def test_rally_touches_reset_each_run(self):
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.run_active = True
        block = main.Block(0, 1, scorer=main.Scorer.MULT_ADD, scorer_amount=1)
        self.game.grid[(0, 1)] = block
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertEqual(self.game.run_fresh_touches, 1)
        self.assertTrue(self.game.reset_run())
        self.assertEqual(self.game.run_fresh_touches, 0)


    def test_echo_refires_the_previous_blocks_scorer(self):
        # Echo replays the scoring effect of the block the marble touched
        # right before it (that previous block also scored normally itself).
        self.game.run_active = True
        self.game.score_chips = 0
        prev = main.Block(0, 0, scorer=main.Scorer.CHIPS_ADD, scorer_amount=10)
        echo = main.Block(0, 1, scorer=main.Scorer.ECHO)
        self.game.grid[(0, 0)] = prev
        self.game.grid[(0, 1)] = echo
        marble = self._add_marble()
        marble.collisions_this_tick = [prev]
        self.game._handle_block_contacts([prev])
        marble.collisions_this_tick = [echo]
        self.game._handle_block_contacts([echo])
        self.assertEqual(self.game.score_chips, 10 + 10)
        self.assertEqual(echo.triggers_left, 0)


    def test_echo_pays_the_copy_at_its_own_magnitude(self):
        # User request: "for echo blocks, make their magnitude affect how much
        # the magnitude the scorer they are copying is multiplied by. For
        # example, if I use strength on an echo block and it copies a +mult
        # block that gives 4 mult, the echo block should give 1.5 x 4 = 6 mult."
        for factor, paid in ((1, 4), (1.5, 6), (3, 12), (0.5, 2)):
            with self.subTest(factor=factor):
                self.game.run_active = True
                self.game.grid.clear()
                self.game.marbles = []
                self.game.score_mult = 0
                prev = main.Block(0, 0, scorer=main.Scorer.MULT_ADD,
                                  scorer_amount=4)
                echo = main.Block(0, 1, scorer=main.Scorer.ECHO,
                                  scorer_amount=factor)
                self.game.grid[(0, 0)] = prev
                self.game.grid[(0, 1)] = echo
                marble = self._add_marble()
                self.game._prev_contact_block = None
                marble.collisions_this_tick = [prev]
                self.game._handle_block_contacts([prev])
                before = self.game.score_mult
                marble.collisions_this_tick = [echo]
                self.game._handle_block_contacts([echo])

                self.assertAlmostEqual(self.game.score_mult - before, paid)


    def test_an_echo_with_no_amount_echoes_at_one(self):
        # A block written before echoes carried a factor (an old save, a
        # hand-built block) has nothing to read: the copy is paid at 1 its own
        # magnitude, exactly as the box's underlined 1 says.
        self.game.run_active = True
        self.game.grid.clear()
        self.game.score_chips = 0
        prev = main.Block(0, 0, scorer=main.Scorer.CHIPS_ADD, scorer_amount=10)
        echo = main.Block(0, 1, scorer=main.Scorer.ECHO, scorer_amount=0)
        self.game.grid[(0, 0)] = prev
        self.game.grid[(0, 1)] = echo
        marble = self._add_marble()
        marble.collisions_this_tick = [prev]
        self.game._handle_block_contacts([prev])
        marble.collisions_this_tick = [echo]
        self.game._handle_block_contacts([echo])

        self.assertEqual(self.game.score_chips, 10 + 10)


    def test_strength_makes_the_echo_pay_more(self):
        # The user's own example, end to end: "if I use strength on an echo block
        # and it copies a +mult block that gives 4 mult, the echo block should
        # give 1.5 x 4 = 6 mult." The factor is a FLOAT (1.0) so Strength's x1.5
        # is 1.5 — a whole 1 would round it to 2 (see components.scale_magnitude).
        self.game.run_active = True
        self.game.grid.clear()
        self.game.marbles = []
        prev = main.Block(0, 0, scorer=main.Scorer.MULT_ADD, scorer_amount=4)
        echo = main.Block(0, 1, scorer=main.Scorer.ECHO)
        self.game.grid[(0, 0)] = prev
        self.game.grid[(0, 1)] = echo
        marble = self._add_marble()

        def touch(block):
            marble.collisions_this_tick = [block]
            self.game._handle_block_contacts([block])

        def echo_pays():
            prev.triggers_left = 1
            echo.triggers_left = 1
            self.game.score_mult = 0
            self.game._prev_contact_block = None
            touch(prev)
            before = self.game.score_mult
            touch(echo)
            return self.game.score_mult - before

        self.assertEqual(echo_pays(), 4)
        changed = self.game.scale_item_magnitudes(echo, 1.5)
        self.assertEqual([(slot.label, was, now) for slot, was, now in changed],
                         [("Scorer", 1.0, 1.5)])
        self.assertEqual(echo_pays(), 6)
        self.assertIn("multiplied by 1.5",
                      main.scorer_description(main.Scorer.ECHO, echo.scorer_amount))


    def test_the_echo_factor_rolls_like_any_other_magnitude(self):
        # The magnitude IS the factor the echo copies at (1 at the average).
        # It used to be floored at 1 so a rolled-down echo could not pay less
        # than the block it copies; user request: "remove the cap on magnitudes
        # and allow them to be negative", so there is no floor any more — a
        # rolled-down echo is simply a weak (or negative) one.
        self.assertEqual(main.Scorer.DEFAULT_AMOUNT[main.Scorer.ECHO], 1)
        self.assertIn(main.Scorer.ECHO, main.Scorer.MULTIPLIER_MAGNITUDE)
        self.assertIn("multiplied by 1",
                      main.scorer_description(main.Scorer.ECHO))
        self.assertIn("multiplied by 1.5",
                      main.scorer_description(main.Scorer.ECHO, 1.5))
        self.assertIn("1", components.magnitude_number_texts(
            main.Block(0, 0, scorer=main.Scorer.ECHO)))
        rolls = [main.roll_scorer_amount(main.Scorer.ECHO) for _ in range(4000)]
        self.assertTrue(any(r < 1 for r in rolls), "the factor never rolled under 1")
        self.assertTrue(any(r < 0 for r in rolls), "the factor never went negative")


    def test_the_echo_factor_scales_only_magnitudes_not_counts(self):
        # The factor goes on the MAGNITUDE, never on a count: an echoed Parts
        # block still banks its ONE component a trigger, whatever the factor.
        self.game.run_active = True
        self.game.grid.clear()
        self.game.marbles = []
        self.game.parts_run_gain = 0
        prev = main.Block(0, 0, scorer=main.Scorer.PARTS, scorer_amount=2)
        echo = main.Block(0, 1, scorer=main.Scorer.ECHO, scorer_amount=2)
        self.game.grid[(0, 0)] = prev
        self.game.grid[(0, 1)] = echo
        marble = self._add_marble()
        marble.collisions_this_tick = [prev]
        self.game._handle_block_contacts([prev])
        marble.collisions_this_tick = [echo]
        self.game._handle_block_contacts([echo])

        self.assertEqual(self.game.parts_run_gain, 1 + 1)


    def test_echo_ignores_plain_and_role_blocks(self):
        # Echo only copies real scoring blocks: plain (NONE), START/FINISH,
        # and other Echo blocks are skipped, but its own trigger is spent.
        self.game.run_active = True
        self.game.score_mult = 3
        plain = main.Block(0, 0, scorer=main.Scorer.NONE)
        echo = main.Block(0, 1, scorer=main.Scorer.ECHO)
        self.game.grid[(0, 0)] = plain
        self.game.grid[(0, 1)] = echo
        marble = self._add_marble()
        marble.collisions_this_tick = [plain]
        self.game._handle_block_contacts([plain])
        marble.collisions_this_tick = [echo]
        self.game._handle_block_contacts([echo])
        self.assertEqual(self.game.score_mult, 3)
        self.assertEqual(echo.triggers_left, 0)


    def test_powerline_pays_per_block_in_its_row(self):
        # +25 chips for every block in the same row (including itself); other
        # rows don't count.
        self.game.run_active = True
        self.game.score_chips = 0
        touched = main.Block(1, 0, scorer=main.Scorer.POWERLINE)
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.MULT_ADD)
        self.game.grid[(1, 0)] = touched
        self.game.grid[(2, 0)] = main.Block(2, 0, scorer=main.Scorer.CHIPS_ADD)
        self.game.grid[(0, 1)] = main.Block(0, 1, scorer=main.Scorer.CHIPS_ADD)
        marble = self._add_marble()
        marble.collisions_this_tick = [touched]
        self.game._handle_block_contacts([touched])
        self.assertEqual(self.game.score_chips, 25 * 3)  # 3 blocks in row 0


    def test_frontier_corner_pays_two_borders_on_a_full_board(self):
        # Fully unlocked board: nothing is locked any more, so a corner block
        # pays only for its two outer borders.
        block = main.Block(0, 0, scorer=main.Scorer.FRONTIER)
        self._touch_frontier(block, {(x, y) for x in range(main.GRID_WIDTH)
                                     for y in range(main.GRID_HEIGHT)})
        self.assertEqual(self.game.score_mult, 1 + 3 * 2)
        self.assertEqual(block.triggers_left, 0)


    def test_frontier_edge_pays_one_border_on_a_full_board(self):
        # Fully unlocked board: a non-corner edge block pays for one border.
        block = main.Block(0, 1, scorer=main.Scorer.FRONTIER)
        self._touch_frontier(block, {(x, y) for x in range(main.GRID_WIDTH)
                                     for y in range(main.GRID_HEIGHT)})
        self.assertEqual(self.game.score_mult, 1 + 3 * 1)


    def test_frontier_interior_pays_nothing_on_a_full_board(self):
        # Fully unlocked board: an interior block faces no locked unit and no
        # border, so it pays nothing (trigger still spent).
        block = main.Block(1, 1, scorer=main.Scorer.FRONTIER)
        self._touch_frontier(block, {(x, y) for x in range(main.GRID_WIDTH)
                                     for y in range(main.GRID_HEIGHT)})
        self.assertEqual(self.game.score_mult, 1)
        self.assertEqual(block.triggers_left, 0)


    def test_frontier_pays_for_locked_neighbours(self):
        # Unlocked region is the L {(0,0), (1,0), (0,1)}. At (1,0) the
        # neighbours are (0,0) unlocked (pays nothing), (1,-1) the outer
        # border, and the two locked squares (2,0)/(1,1) — three units.
        block = main.Block(1, 0, scorer=main.Scorer.FRONTIER)
        self._touch_frontier(block, {(0, 0), (1, 0), (0, 1)})
        self.assertEqual(self.game.score_mult, 1 + 3 * 3)


    def test_frontier_surrounded_by_locked_units_pays_four(self):
        # A lone unlocked square in the middle of the board faces locked units
        # on all four sides, so all four directions pay.
        block = main.Block(3, 3, scorer=main.Scorer.FRONTIER)
        self._touch_frontier(block, {(3, 3)})
        self.assertEqual(self.game.score_mult, 1 + 3 * 4)


    def test_cluster_pays_three_mult_per_adjacent_block(self):
        # +3 mult for each of the four orthogonal neighbours.
        block = main.Block(2, 2, scorer=main.Scorer.CLUSTER)
        self._touch_cluster(block, ((1, 2), (3, 2), (2, 1), (2, 3)))
        self.assertEqual(self.game.score_mult, 1 + 3 * 4)
        self.assertEqual(block.triggers_left, 0)


    def test_cluster_ignores_diagonal_neighbours(self):
        # A diagonal block is not adjacent: four diagonals pay nothing.
        block = main.Block(2, 2, scorer=main.Scorer.CLUSTER)
        self._touch_cluster(block, ((1, 1), (3, 1), (1, 3), (3, 3)))
        self.assertEqual(self.game.score_mult, 1)
        self.assertEqual(block.triggers_left, 0)


    def test_cluster_counts_only_orthogonal_neighbours(self):
        # Three orthogonal neighbours + all four diagonals -> only the three.
        block = main.Block(2, 2, scorer=main.Scorer.CLUSTER)
        self._touch_cluster(block, ((1, 2), (2, 1), (2, 3),
                                    (1, 1), (3, 1), (1, 3), (3, 3)))
        self.assertEqual(self.game.score_mult, 1 + 3 * 3)


    def test_cluster_alone_gives_nothing(self):
        # A lone Cluster block (and its own cell, which never counts) is worth
        # nothing, but the trigger is still spent.
        block = main.Block(5, 5, scorer=main.Scorer.CLUSTER)
        self._touch_cluster(block, ())
        self.assertEqual(self.game.score_mult, 1)
        self.assertEqual(block.triggers_left, 0)


    def test_colossus_description_names_its_payoff(self):
        desc = main.scorer_description(main.Scorer.COLOSSUS, 0.1)
        self.assertIn("0.1", desc)
        self.assertIn("radius", desc)


    def test_colossus_pays_xmult_per_pixel_above_the_base_radius(self):
        # A marble grown to 16 px (8 px above the base 8) pays its own rate for
        # each of those 8 pixels as xMult, and it lands with the touch (see
        # _apply_xmult_now).
        block = main.Block(0, 0, scorer=main.Scorer.COLOSSUS)
        self.game.grid[(0, 0)] = block
        self.game.run_active = True
        self.game.score_mult = 2
        marble = self._add_marble()
        marble.radius = main.MARBLE_RADIUS + 8
        marble.collisions_this_tick = [block]

        self.game._handle_block_contacts([block])

        self.assertAlmostEqual(self.game.score_mult,
                               2 * (1 + block.scorer_amount * 8))
        self.assertEqual(self.game.run_xmult_pending, 1.0)
        self.assertEqual(block.triggers_left, 0)


    def test_colossus_keeps_scaling_with_a_huge_marble(self):
        block = main.Block(0, 0, scorer=main.Scorer.COLOSSUS)
        self.game.grid[(0, 0)] = block
        self.game.run_active = True
        self.game.score_mult = 1
        marble = self._add_marble()
        marble.radius = main.MARBLE_RADIUS * 4  # doubled twice by Growing blocks
        marble.collisions_this_tick = [block]

        self.game._handle_block_contacts([block])

        self.assertAlmostEqual(self.game.score_mult,
                               1 + block.scorer_amount * 24)


    def test_colossus_gives_nothing_at_the_base_radius(self):
        # A marble at (or below) its base size gains nothing, but the trigger
        # is still spent.
        block = main.Block(0, 0, scorer=main.Scorer.COLOSSUS)
        self.game.grid[(0, 0)] = block
        self.game.run_active = True
        self.game.score_mult = 3
        marble = self._add_marble()  # radius == MARBLE_RADIUS
        marble.collisions_this_tick = [block]

        self.game._handle_block_contacts([block])

        self.assertEqual(self.game.score_mult, 3)
        self.assertEqual(block.triggers_left, 0)


    def test_undertaker_pays_mult_per_block_destroyed_this_run(self):
        block = main.Block(0, 0, scorer=main.Scorer.UNDERTAKER)
        self.game.grid[(0, 0)] = block
        self.game.run_active = True
        self.game.score_mult = 1
        self.game.run_blocks_destroyed = 2
        marble = self._add_marble()
        marble.collisions_this_tick = [block]

        self.game._handle_block_contacts([block])

        self.assertEqual(self.game.score_mult, 1 + 30 * 2)
        self.assertEqual(block.triggers_left, 0)


    def test_undertaker_gives_nothing_with_no_destroyed_blocks(self):
        block = main.Block(0, 0, scorer=main.Scorer.UNDERTAKER)
        self.game.grid[(0, 0)] = block
        self.game.run_active = True
        self.game.score_mult = 1
        marble = self._add_marble()
        marble.collisions_this_tick = [block]

        self.game._handle_block_contacts([block])

        self.assertEqual(self.game.score_mult, 1)
        self.assertEqual(block.triggers_left, 0)


    def test_a_satanic_death_counts_as_a_block_destroyed(self):
        block = main.Block(1, 1, scorer=main.Scorer.SATANIC, origin=(0, 0))
        block.rect.topleft = (0, 0)
        marble = main.Marble(200, 200)  # far away this frame
        marble.collisions_this_tick = [block]  # ...but it touched last frame
        marble.physics.update(marble, main.DT, [block])
        self.assertTrue(getattr(block, "satanic_leave", False))
        self.game.grid[(1, 1)] = block
        self.game.run_active = True
        self.game.marbles = []

        self.game.update()

        self.assertNotIn((1, 1), self.game.grid)
        self.assertEqual(self.game.run_blocks_destroyed, 1)




    def test_a_resource_scorers_line_states_the_points_it_pays(self):
        # A resource-point scorer states the POINT count its magnitude buys —
        # the number the player actually reads — and nothing beside it: the
        # roll's deviation is the info box's Magnitudes row's business now (user
        # request: "only show an item's FINAL magnitude that it actually gives
        # when triggered, after all modifiers to the magnitude have been
        # applied").
        desc = main.scorer_description(main.Scorer.PICKY, 1.4)
        self.assertIn("Gives 0.7 structure point.", desc)
        self.assertNotIn("(+0.2)", desc)
        self.assertNotIn("+0.4", desc)
        # A whole-point scorer's count steps with its own magnitude.
        self.assertIn("Gives 1.1 shred points.",
                      main.scorer_description(main.Scorer.SHREDS, 1.1))
        self.assertIn("Gives 0.9 shred point.",
                      main.scorer_description(main.Scorer.SHREDS, 0.9))
        self.assertIn("Gives 1 rubble point.",
                      main.scorer_description(main.Scorer.RUBBLE, 1))
        # ...and a match-group card with a rolled resource magnitude does too.
        group = main.match_group_for_shape(main.Shape.PIPE)
        card_text = components._match_group_description(group, main.Scorer.PICKY,
                                                        1.4)
        self.assertIn("Gives 0.7 structure point", card_text)
        self.assertNotIn("(+0.2)", card_text)
        # A catalogue card (no rolled magnitude) states no token either.
        token = re.compile(r"\([+-]?\d+(\.\d+)?\)")
        catalogue = main.Card.description(
            main.match_group_card(group, main.Scorer.RUBBLE))
        self.assertIsNone(token.search(catalogue), catalogue)




    def test_a_role_scorer_component_counts_as_a_way_to_field_the_role(self):
        self.game.toolbox.items.clear()
        component = main.Component.scorer_component(main.Scorer.START)
        self.game.toolbox.add(component)
        # A role component can be assembled back into a role block, so it is
        # the last way to field the role and cannot be sold.
        self.assertTrue(self.game._unsellable(component))

        self.game.toolbox.add(main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                                             main.Scorer.START, 0, 109, "Start Block",
                                             effects=[]))
        self.assertFalse(self.game._unsellable(component))


    def test_start_scorer_component_cannot_be_sold(self):
        self.game.toolbox.items.clear()
        component = main.Component.scorer_component(main.Scorer.START)
        self.game.toolbox.add(component)
        self.game.cash = 0

        self.game._equip_block(component)
        self.game._sell_selected_item()

        self.assertIn(component, self.game.toolbox.items)
        self.assertEqual(self.game.cash, 0)


    def test_gilded_converts_its_magnitude_of_chips_into_mult(self):
        # 60 chips at the average magnitude (0.2) -> +12 mult (user request:
        # "make 'gilded''s proportion of converting 1/6 of chips into mult 0.2
        # instead, and make 0.2 its magnitude").
        self.assertEqual(main.Scorer.DEFAULT_AMOUNT[main.Scorer.GILDED], 0.2)
        self.game.run_active = True
        self.game.score_chips = 60
        self.game.score_mult = 1
        block = main.Block(0, 0, scorer=main.Scorer.GILDED)
        self.game.grid[(0, 0)] = block
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertAlmostEqual(self.game.score_mult, 1 + 12)
        self.assertEqual(block.triggers_left, 0)

    def test_a_rolled_gilded_magnitude_pays_its_own_rate(self):
        # The magnitude is rolled like any other, so a block can gild harder or
        # softer than 0.2 — and an effect rolled above average scales it.
        self.game.run_active = True
        self.game.score_chips = 100
        self.game.score_mult = 1
        block = main.Block(0, 0, scorer=main.Scorer.GILDED, scorer_amount=0.25)
        self.game.grid[(0, 0)] = block
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertAlmostEqual(self.game.score_mult, 1 + 25)


    def test_bomb_touch_detonates_on_the_spot(self):
        # User request: "make the 'bomb' scorer detonate immediately when the
        # marble touches it." The contact IS the detonation: the ring around the
        # bomb opens there and then, and the bomb destroys itself mid-roll
        # instead of being primed for the run's end.
        self.game.run_active = True
        self.game._reset_board_to_start()               # a mostly locked board
        cell = self.game._locked_adjacent_cells()[0]    # a locked frontier square
        block = main.Block(cell[0], cell[1], scorer=main.Scorer.BOMB)
        self.game.grid[cell] = block
        before = set(self.game.unlocked_cells)
        marble = self._add_marble()
        marble.collisions_this_tick = [block]

        self.game._handle_block_contacts([block])

        ring = {(cell[0] + dx, cell[1] + dy)
                for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
        self.assertTrue(ring - before, "the blast should have opened squares")
        self.assertTrue(ring.issubset(self.game.unlocked_cells))
        self.assertNotIn(cell, self.game.grid)          # it went off
        self.assertEqual(self.game.bomb_cells, set())   # nothing was primed
        self.assertEqual(block.triggers_left, 0)

    def test_a_bomb_scorers_magnitude_is_its_blast_radius(self):
        self.assertEqual(main.Scorer.DEFAULT_AMOUNT[main.Scorer.BOMB], 1)
        self.assertEqual(main.Scorer.blast_radius(1), 1)
        self.assertEqual(main.Scorer.blast_radius(2), 2)
        self.assertEqual(main.Scorer.blast_radius(0.2), 1)
        self.assertIn("within 2 cells",
                      main.scorer_description(main.Scorer.BOMB, 2))
        self.game._reset_board_to_start()
        cell = self.game._locked_adjacent_cells()[0]
        block = main.Block(cell[0], cell[1], scorer=main.Scorer.BOMB,
                           scorer_amount=2)
        self.game.grid[cell] = block
        before = set(self.game.unlocked_cells)
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game.run_active = True

        self.game._handle_block_contacts([block])

        gained = self.game.unlocked_cells - before
        self.assertTrue(gained)
        self.assertTrue(any(
            max(abs(x - cell[0]), abs(y - cell[1])) == 2 for x, y in gained),
            "the magnitude-2 bomb should open squares two cells away")
        self.assertNotIn(cell, self.game.grid)

    def test_a_bomb_card_keeps_its_magnitude_as_the_primed_radius(self):
        self.game._reset_board_to_start()
        cell = self.game._locked_adjacent_cells()[0]
        block = main.Block(cell[0], cell[1], scorer=main.Scorer.CHIPS_ADD,
                           scorer_amount=10)
        self.game.grid[cell] = block
        before = set(self.game.unlocked_cells)

        main.cards._fire_block_payoff(
            self.game, None, main.Scorer.BOMB, 2, block, fx=0, fy=0)
        self.assertEqual(self.game.bomb_radii[cell], 2)

        self.game._detonate_bombs(announce=False)

        gained = self.game.unlocked_cells - before
        self.assertTrue(any(
            max(abs(x - cell[0]), abs(y - cell[1])) == 2 for x, y in gained))
        self.assertEqual(self.game.bomb_radii, {})

    def test_a_primed_bomb_still_waits_for_the_run_to_end(self):
        # The BOMB CARD's bomb is a different door: it primes a cell and still
        # blasts once the run finishes (see Game._detonate_bombs), so the scorer
        # going off on contact did not take that with it.
        self.game._reset_board_to_start()               # a mostly locked board
        cell = self.game._locked_adjacent_cells()[0]
        self.game.bomb_cells = {cell}
        self.game.grid[cell] = main.Block(cell[0], cell[1],
                                          scorer=main.Scorer.BOMB)

        self.game._detonate_bombs()

        self.assertEqual(self.game.bomb_cells, set())
        self.assertNotIn(cell, self.game.grid)
        self.assertIn("Bombs detonated", self.game.shop_message)


    def test_the_bomb_shakes_the_screen(self):
        # User request: "add screen shake when a bomb goes off."
        self.game._reset_board_to_start()
        cell = self.game._locked_adjacent_cells()[0]
        block = main.Block(cell[0], cell[1], scorer=main.Scorer.BOMB)
        self.game.grid[cell] = block
        self.game.shake_burst_timer = 0.0

        self.game._blast_bomb(cell[0], cell[1])

        self.assertEqual(self.game.shake_burst_timer,
                         main.SHAKE_BURST_SECONDS)

    def test_resetting_the_roll_locks_the_squares_a_bomb_opened(self):
        # User request: "when a bomb has gone off and the player presses r,
        # undo the board squares it unlocked." The board is part of the roll's
        # state, so R puts it back as the roll found it.
        # A brand-new game: the board is still mostly locked, so the blast has a
        # frontier to open (see tests/test_board_units.py — no files written).
        save_system.start_new_game_in_slot(self.game, 1)
        self.game.title_screen = False
        self.game.trials_enabled = False
        finish = max(self.game.unlocked_cells)
        self.game.grid[finish] = main.Block(finish[0], finish[1],
                                            scorer=main.Scorer.FINISH)
        self.assertTrue(self.game.start_roll())
        rolled = set(self.game.unlocked_cells)

        opened = None
        for cell in self.game._locked_adjacent_cells():
            self.game.grid[cell] = main.Block(cell[0], cell[1],
                                              scorer=main.Scorer.BOMB)
            self.game._blast_bomb(cell[0], cell[1])
            if set(self.game.unlocked_cells) - rolled:
                opened = cell
                break
        self.assertIsNotNone(opened, "the blast should have opened squares")

        self.assertTrue(self.game.reset_roll())

        self.assertEqual(self.game.unlocked_cells, rolled)
        self.assertNotIn(opened, self.game.grid)

    def test_resetting_the_roll_rebuilds_the_bomb_and_its_item(self):
        # User request: "When the player resets the run, make sure to reset
        # EVERYTHING that the marble affected." Going off takes the bomb AND the
        # item it was built from with it (see Game._blast_bomb /
        # _release_block_item), and the rewind is not a resurrection — so the
        # roll writes the pair down before the bang, and R hands both back (see
        # Game._undo_roll_changes).
        save_system.start_new_game_in_slot(self.game, 1)
        self.game.title_screen = False
        self.game.trials_enabled = False
        finish = max(self.game.unlocked_cells)
        self.game.grid[finish] = main.Block(finish[0], finish[1],
                                            scorer=main.Scorer.FINISH)
        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.BOMB, 0, 20, "Bomb")
        self.game.toolbox.add(item)
        self.game.ensure_board_cells()
        cell = self.game._first_free_cell()
        block = main.Block(cell[0], cell[1], scorer=main.Scorer.BOMB)
        block.source_item = item
        item.placed_cell = cell
        self.game.grid[cell] = block
        self.assertTrue(self.game.start_roll())

        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertNotIn(cell, self.game.grid)              # it went off
        self.assertNotIn(item, self.game.toolbox.every_item())

        self.assertTrue(self.game.reset_roll())

        self.assertIs(self.game.grid.get(cell), block)      # the bomb is back
        self.assertIn(item, self.game.toolbox.every_item())  # ...and its item
        self.assertIs(block.source_item, item)
        self.assertEqual(item.placed_cell, cell)

    def test_resetting_the_roll_rebuilds_a_satanic_block(self):
        # The same rule for the other block the marble destroys for good: a
        # satanic block dies once the marble leaves it, and takes its item with
        # it (see physics / Game.update).
        save_system.start_new_game_in_slot(self.game, 1)
        self.game.title_screen = False
        self.game.trials_enabled = False
        finish = max(self.game.unlocked_cells)
        self.game.grid[finish] = main.Block(finish[0], finish[1],
                                            scorer=main.Scorer.FINISH)
        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.SATANIC, 0, 20, "Satanic")
        self.game.toolbox.add(item)
        self.game.ensure_board_cells()
        cell = self.game._first_free_cell()
        block = main.Block(cell[0], cell[1], scorer=main.Scorer.SATANIC)
        block.source_item = item
        item.placed_cell = cell
        self.game.grid[cell] = block
        self.assertTrue(self.game.start_roll())
        # What physics leaves behind when the marble has come and gone.
        block.satanic_leave = True
        self.game.marbles = []

        self.game.update()
        self.assertNotIn(cell, self.game.grid)
        self.assertNotIn(item, self.game.toolbox.every_item())
        self.assertEqual(self.game.run_blocks_destroyed, 1)

        self.assertTrue(self.game.reset_roll())

        self.assertIs(self.game.grid.get(cell), block)
        self.assertIn(item, self.game.toolbox.every_item())
        self.assertIs(block.source_item, item)
        self.assertEqual(self.game.run_blocks_destroyed, 0)

    # ---- Effective pays per EFFECT (user request: "make the 'effective'
    # scorer give +0.4 xmult for each effect its block has") ------------------

    def _effective_fire(self, effects, amount=None):
        """Touch an Effective block with those effects; return the factor paid."""
        kwargs = {} if amount is None else {"scorer_amount": amount}
        block = main.Block(0, 0, effects=effects, scorer=main.Scorer.EFFECTIVE,
                           **kwargs)
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game.run_active = True
        self.game.score_mult = 2
        self.game._handle_block_contacts([block])
        self.assertEqual(block.triggers_left, 0)
        return self.game.score_mult / 2

    def test_effective_scorer_pays_xmult_for_each_effect(self):
        # +0.4 xMult per effect at the average, so two effects multiply the
        # multiplier by 1.8 rather than by 2.5 as the old two-effect rule did.
        factor = self._effective_fire([main.Effect.BOUNCY, main.Effect.SLIPPERY])

        self.assertAlmostEqual(factor, 1.8)
        self.assertEqual(self.game.run_xmult_pending, 1.0)

    def test_effective_scorer_pays_for_a_single_effect_too(self):
        # One effect is 1 + 0.4 = 1.4: a built block needs no second effect.
        self.assertAlmostEqual(self._effective_fire([main.Effect.BOUNCY]), 1.4)

    def test_effective_scorer_pays_more_for_every_extra_effect(self):
        four = self._effective_fire([main.Effect.BOUNCY, main.Effect.SLIPPERY,
                                    main.Effect.ACCELERATOR, main.Effect.ROTATE])

        self.assertAlmostEqual(four, 1 + 0.4 * 4)

    def test_a_plain_wall_pays_nothing(self):
        # A block with no effect at all carries Effect.NONE, which is not an
        # effect: the trigger is spent and the multiplier is untouched.
        self.assertAlmostEqual(self._effective_fire([main.Effect.NONE]), 1.0)

    def test_effect_none_is_not_counted_among_real_effects(self):
        self.assertAlmostEqual(
            self._effective_fire([main.Effect.NONE, main.Effect.BOUNCY]), 1.4)

    def test_the_rolled_magnitude_is_the_rate_per_effect(self):
        # A well-rolled piece pays more per effect: 0.6 x 2 effects = +1.2.
        self.assertAlmostEqual(
            self._effective_fire([main.Effect.BOUNCY, main.Effect.SLIPPERY],
                                 amount=0.6), 1 + 0.6 * 2)

    def test_the_live_payoff_row_counts_the_effects(self):
        block = main.Block(1, 2, effects=[main.Effect.BOUNCY, main.Effect.SLIPPERY],
                           scorer=main.Scorer.EFFECTIVE, scorer_amount=0.4)
        self.game.grid[(1, 2)] = block

        label, row = self.game._live_payoff_row(block)

        self.assertEqual(label, "Now")
        self.assertEqual(row, "Gives +0.8 xMult (0.4 x 2 effects)")

    def test_an_effective_card_pays_per_effect(self):
        # The card half reads the same count (see cards._fire_effective) and
        # banks its factor like every other card xMult.
        value = main.match_group_card(
            main.match_group_for_shape(main.Shape.PIPE), main.Scorer.EFFECTIVE)
        self.game.cards.append(main.CardItem(value, 40))
        self._seat_cards()
        pipe = main.Block(0, 0, shape=main.Shape.PIPE, scorer=main.Scorer.NONE,
                          effects=[main.Effect.BOUNCY, main.Effect.SLIPPERY])
        self.game.score_mult = 2

        self._card_fire(pipe)

        self.assertAlmostEqual(self.game.run_xmult_pending, 1.8)
        self.assertEqual(self.game.score_mult, 2)   # banked, not applied yet


    def test_block_composes_shape_effect_and_scorer(self):
        block = main.Block(1, 2, shape=main.Shape.LINE, effect=main.Effect.BOUNCY,
                           scorer=main.Scorer.CHIPS_ADD, scorer_amount=25)

        self.assertEqual(block.shape, main.Shape.LINE)
        self.assertEqual(block.effect, main.Effect.BOUNCY)
        self.assertEqual(block.scorer, main.Scorer.CHIPS_ADD)
        self.assertEqual(block.scorer_amount, 25)


    def test_scorer_has_default_amount(self):
        chips = main.Block(0, 0, scorer=main.Scorer.CHIPS_ADD)
        mult_add = main.Block(0, 0, scorer=main.Scorer.MULT_ADD)
        mult_mul = main.Block(0, 0, scorer=main.Scorer.MULT_MUL)

        self.assertEqual(chips.scorer_amount, 30)
        self.assertEqual(mult_add.scorer_amount, 4)
        self.assertEqual(mult_mul.scorer_amount, 1.5)


    def test_descriptions_exist_for_all_shapes_effects_scorers(self):
        for shape in main.Shape.ORDER:
            self.assertTrue(main.shape_description(shape))
        for effect in main.Effect.ORDER:
            self.assertTrue(main.effect_description(effect))
        for scorer in main.Scorer.ORDER:
            self.assertTrue(main.scorer_description(scorer, main.Scorer.DEFAULT_AMOUNT.get(scorer, 0)))


    def test_every_scorer_has_its_own_trigger_sound(self):
        import sounds
        self._assert_waves_are_distinct(list(main.Scorer.ORDER),
                                       sounds._scorer_wave, "scorer")


    def test_block_contact_plays_the_effect_and_scorer_sounds(self):
        block = main.Block(0, 0, scorer=main.Scorer.CHIPS_ADD,
                           effects=[main.Effect.BOUNCY, main.Effect.STICKY])
        self.game.run_active = True
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        with mock.patch("main.sounds.play_effect") as effect_sound, \
             mock.patch("main.sounds.play_scorer") as scorer_sound:
            self.game._handle_block_contacts([block])
        # Every effect on the block rings, then the scorer that fired.
        self.assertEqual([call.args[0] for call in effect_sound.call_args_list],
                         [main.Effect.BOUNCY, main.Effect.STICKY])
        scorer_sound.assert_called_once_with(main.Scorer.CHIPS_ADD)
        # Staying in contact is not a new collision: no sound at all.
        marble.collisions_last_tick = [block]
        with mock.patch("main.sounds.play_effect") as effect_sound, \
             mock.patch("main.sounds.play_scorer") as scorer_sound:
            self.game._handle_block_contacts([block])
        effect_sound.assert_not_called()
        scorer_sound.assert_not_called()


    def test_start_and_finish_blocks_do_not_ring_a_scorer_sound(self):
        self.game.run_active = True
        for scorer in (main.Scorer.START, main.Scorer.FINISH):
            block = main.Block(0, 0, scorer=scorer)
            marble = self._add_marble()
            marble.collisions_this_tick = [block]
            with mock.patch("main.sounds.play_scorer") as scorer_sound:
                self.game._handle_block_contacts([block])
            scorer_sound.assert_not_called()


    def test_voyager_magnitude_is_rolled_around_the_average_rate(self):
        # The rate rolls like every other scalar: 0.007 steps by 0.0007 (user
        # request: "voyager: 0.007 instead of 0.01"). It used to be capped and
        # floored; user request: "remove the cap on magnitudes and allow them to
        # be negative", so now it may land anywhere, negative included.
        self.assertAlmostEqual(main.Scorer.DEFAULT_AMOUNT[
            main.Scorer.VOYAGER], 0.007)
        self.assertAlmostEqual(main.magnitude_step(main.Scorer.DEFAULT_AMOUNT[
            main.Scorer.VOYAGER]), 0.0007)
        rolls = [main.roll_scorer_amount(main.Scorer.VOYAGER) for _ in range(4000)]
        # The roll is continuous, so a sample of these tiny rates spreads over
        # far more than the 17 whole-step values the rolled grid used to hold.
        self.assertGreater(len(set(rolls)), 17)
        self.assertTrue(any(r < 0 for r in rolls), "the rate never went negative")
        for amount in rolls:
            # A rate is written at the precision its own average implies (see
            # magnitude_precision: six decimals for a 0.007 average), so a roll
            # carries no arithmetic dust.
            self.assertRolledMagnitude(amount, 0.007)
        # A piece costs the catalog price whatever rate it rolled (the table
        # price is the average-rate price): the roll is upside, not cost.
        base = main.COMPONENT_PRICES[(main.Component.SCORER, main.Scorer.VOYAGER)]
        strong = main.Component.scorer_component(main.Scorer.VOYAGER, amount=0.0126)
        weak = main.Component.scorer_component(main.Scorer.VOYAGER, amount=0.0014)
        self.assertEqual(strong.price, base)
        self.assertEqual(weak.price, base)
        self.assertEqual((strong.amount, weak.amount), (0.0126, 0.0014))
        # The description names the rolled rate it gives, and nothing beside it
        # (user request: "only show an item's FINAL magnitude that it actually
        # gives when triggered, after all modifiers to the magnitude have been
        # applied").
        desc = main.scorer_description(main.Scorer.VOYAGER, 0.0126)
        self.assertIn("0.0126 mult", desc)
        self.assertNotIn("(+0.0056)", desc)


    def test_voyager_block_adds_mult_per_pixel_traveled(self):
        # A Voyager block adds its own rate (0.01 mult at the average) for each
        # pixel the touching marble had already traveled this run.
        self.game.score_mult = 1
        self.game.run_active = True
        block = main.Block(0, 0, scorer=main.Scorer.VOYAGER, scorer_amount=0.01)
        marble = self._add_marble()
        marble.distance = 2400.0
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertAlmostEqual(self.game.score_mult, 1 + 0.01 * 2400)
        self.assertEqual(block.triggers_left, 0)


    def test_voyager_block_pays_a_fraction_of_a_pixel_of_travel(self):
        # The rate is per pixel, not per whole unit of distance: 55 px of
        # travel at the rolled 0.01 rate is +0.55 mult, kept as a float.
        self.game.score_mult = 1
        self.game.run_active = True
        block = main.Block(0, 0, scorer=main.Scorer.VOYAGER, scorer_amount=0.01)
        marble = self._add_marble()
        marble.distance = 55.0
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertAlmostEqual(self.game.score_mult, 1.55)
        self.assertNotEqual(self.game.score_mult, int(self.game.score_mult))


    def test_voyager_block_counts_only_the_touching_marble(self):
        # The reward uses the marble that touched the block, not every marble.
        self.game.score_mult = 1
        self.game.run_active = True
        other = self._add_marble()
        other.distance = 8000.0  # traveled far but never touches the block
        block = main.Block(0, 0, scorer=main.Scorer.VOYAGER, scorer_amount=0.01)
        marble = self._add_marble()
        marble.distance = 800.0
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertAlmostEqual(self.game.score_mult, 1 + 0.01 * 800)


    def test_voyager_block_gives_nothing_without_travel(self):
        # A marble that has not moved yet adds no mult, but the trigger is
        # still spent (the block shows its used state).
        self.game.score_mult = 1
        self.game.run_active = True
        block = main.Block(0, 0, scorer=main.Scorer.VOYAGER, scorer_amount=0.01)
        marble = self._add_marble()
        marble.distance = 0.0
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertEqual(self.game.score_mult, 1)
        self.assertEqual(block.triggers_left, 0)


    def test_summit_block_adds_three_quarter_mult_per_row_above_bottom(self):
        # A Summit block at row 0 (the top row) sits GRID_HEIGHT - 1 rows
        # above the bottom row, so it adds 0.75 * (GRID_HEIGHT - 1) mult.
        self.game.score_mult = 1
        self.game.run_active = True
        block = main.Block(0, 0, scorer=main.Scorer.SUMMIT)  # row 0 = top row
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertAlmostEqual(self.game.score_mult,
                               1 + 0.75 * (main.GRID_HEIGHT - 1))
        self.assertEqual(block.triggers_left, 0)


    def test_summit_block_mid_board_scales_with_row(self):
        # A block partway up adds 0.75 mult for each row above the bottom row.
        self.game.score_mult = 1
        self.game.run_active = True
        row = main.GRID_HEIGHT - 1 - 10  # ten rows above the bottom row
        block = main.Block(0, row, scorer=main.Scorer.SUMMIT, scorer_amount=0.5)
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertAlmostEqual(self.game.score_mult, 1 + 0.5 * 10)


    def test_summit_block_on_bottom_row_gives_nothing(self):
        # A Summit block on the bottom row (row GRID_HEIGHT - 1) is 0 units
        # above it, so it grants no mult; the trigger is still spent.
        self.game.score_mult = 1
        self.game.run_active = True
        block = main.Block(0, main.GRID_HEIGHT - 1, scorer=main.Scorer.SUMMIT)
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertEqual(self.game.score_mult, 1)
        self.assertEqual(block.triggers_left, 0)


    def test_summit_block_fractional_mult_is_kept_as_float(self):
        # The 0.75-per-row mult stays fractional internally (nothing rounds the
        # reward); only the UI display rounds to a tenth.
        self.game.score_mult = 1
        self.game.run_active = True
        block = main.Block(0, main.GRID_HEIGHT - 1 - 7, scorer=main.Scorer.SUMMIT)
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertAlmostEqual(self.game.score_mult, 1 + 0.75 * 7)
        self.assertNotEqual(self.game.score_mult, int(self.game.score_mult))

    # ---- Summit measures from the START block, not the bottom row -----------
    # User request: "Make the 'summit' scorer give some amount of mult
    # proportional to how many rows higher that it is located than the
    # bottommost start block, not the 'bottom row'."

    def _start(self, row):
        """A Start block on the given row (what a run is measured from)."""
        block = main.Block(0, row, scorer=main.Scorer.START)
        self.game.grid[(0, row)] = block
        return block

    def _summit_fire(self, row, amount=0.75):
        """Fire a Summit block on the given row and return the mult it gained."""
        self.game.score_mult = 1
        self.game.run_active = True
        block = main.Block(1, row, scorer=main.Scorer.SUMMIT,
                           scorer_amount=amount)
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        return self.game.score_mult - 1

    def test_a_summit_pays_for_the_rows_it_stands_above_the_start(self):
        self._start(10)

        gained = self._summit_fire(4)

        self.assertAlmostEqual(gained, 0.75 * 6)

    def test_a_summit_on_the_starts_own_row_pays_nothing(self):
        self._start(10)

        gained = self._summit_fire(10)

        self.assertEqual(gained, 0)

    def test_a_summit_below_the_start_pays_nothing(self):
        # The Start is the FLOOR: a mountain under it is not a mountain. The
        # trigger is still spent (the block shows its used state).
        self._start(4)
        self.game.score_mult = 1
        self.game.run_active = True
        block = main.Block(1, 10, scorer=main.Scorer.SUMMIT)
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])

        self.assertEqual(self.game.score_mult, 1)
        self.assertEqual(block.triggers_left, 0)

    def test_the_lowest_start_block_is_the_one_that_counts(self):
        # Nothing stops a player building a second Start: the LOWEST one is the
        # floor the run could start from, so it is the one a Summit measures.
        self._start(6)
        self._start(14)

        gained = self._summit_fire(4)

        self.assertAlmostEqual(gained, 0.75 * 10)

    def test_moving_the_start_block_moves_the_measure(self):
        # The whole point of the rule: the summit is measured from where the
        # player put the Start, so raising it lowers what a Summit pays.
        start = self._start(14)
        low = self._summit_fire(4)

        start.y = 10
        self.game.grid[(0, 14)] = None
        self.game.grid[(0, 10)] = start

        self.assertAlmostEqual(self._summit_fire(4), 0.75 * 6)
        self.assertAlmostEqual(low, 0.75 * 10)

    def test_a_board_with_no_start_block_measures_from_the_bottom_row(self):
        # Nothing to measure from yet (the build phase of a first run): the row
        # the scorer used before this rule is the one every board has.
        gained = self._summit_fire(0)

        self.assertAlmostEqual(gained, 0.75 * (main.GRID_HEIGHT - 1))

    def test_the_live_payoff_row_names_the_start_block(self):
        self._start(10)
        block = main.Block(1, 4, scorer=main.Scorer.SUMMIT, scorer_amount=0.75)

        label, row = self.game._live_payoff_row(block)

        self.assertEqual(label, "Now")
        self.assertIn("6 rows above the lowest Start block", row)
        self.assertIn("0.75 x 6", row)

    def test_a_summit_card_measures_from_the_start_block_too(self):
        # The card half reads the same measure (see cards._fire_summit), so a
        # card and a block can never disagree about where the mountain starts.
        self._start(10)
        value = main.match_group_card(
            main.match_group_for_shape(main.Shape.PIPE), main.Scorer.SUMMIT)
        self.game.cards.append(main.CardItem(value, 40))
        self._seat_cards()
        self.game.score_mult = 1
        pipe = main.Block(0, 4, shape=main.Shape.PIPE, scorer=main.Scorer.NONE)

        self._card_fire(pipe)

        self.assertAlmostEqual(self.game.score_mult, 1 + 0.75 * 6)


    def test_airball_block_adds_eight_mult_per_air_second(self):
        # An Airball block rewards the touching marble's airborne streak: 2.5s
        # of air right before the touch -> +8 * 2.5 = +20 mult.
        self.game.score_mult = 1
        self.game.run_active = True
        block = main.Block(0, 0, scorer=main.Scorer.AIRBALL, scorer_amount=8)
        marble = self._add_marble()
        marble.air_streak = 2.5
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertAlmostEqual(self.game.score_mult, 1 + 8 * 2.5)
        self.assertEqual(block.triggers_left, 0)


    def test_airball_block_counts_only_the_touching_marble(self):
        # The reward uses the marble that touched the block, not every marble.
        self.game.score_mult = 1
        self.game.run_active = True
        other = self._add_marble()
        other.air_streak = 50.0  # lots of air, but never touches this block
        block = main.Block(0, 0, scorer=main.Scorer.AIRBALL)
        marble = self._add_marble()
        marble.air_streak = 0.5
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertAlmostEqual(self.game.score_mult, 1 + 8 * 0.5)


    def test_airball_block_gives_nothing_when_marble_had_no_air(self):
        # A marble that just touched another block has a 0 air streak, so the
        # Airball block grants nothing but still spends its trigger.
        self.game.score_mult = 1
        self.game.run_active = True
        block = main.Block(0, 0, scorer=main.Scorer.AIRBALL)
        marble = self._add_marble()
        marble.air_streak = 0.0
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertEqual(self.game.score_mult, 1)
        self.assertEqual(block.triggers_left, 0)


    def test_airball_block_fractional_mult_is_kept_as_float(self):
        # Fractional air seconds count: 0.6s -> 8 * 0.6 = 4.8 mult, kept as a
        # float (only the UI rounds it to a tenth).
        self.game.score_mult = 1
        self.game.run_active = True
        block = main.Block(0, 0, scorer=main.Scorer.AIRBALL)
        marble = self._add_marble()
        marble.air_streak = 0.6
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertAlmostEqual(self.game.score_mult, 1 + 8 * 0.6)
        self.assertNotEqual(self.game.score_mult, int(self.game.score_mult))


    def test_airball_air_streak_accumulates_while_marble_airborne(self):
        # A marble with nothing under it stays airborne, so its air streak
        # grows every frame it has no block contact.
        self.game.marbles = [main.Marble(360, 120)]
        self.game.run_active = True
        for _ in range(30):
            self.game.update()
        self.assertGreater(self.game.marbles[0].air_streak, 0.2)


    def test_airball_air_streak_resets_while_marble_rests_on_block(self):
        # A marble resting on a floor block is in contact, so its air streak is
        # zeroed (an Airball touch right after it would reward 0 air).
        floor = main.Block(5, 8)
        self.game.grid[(5, 8)] = floor
        marble = main.Marble(floor.rect.centerx, floor.rect.top - main.MARBLE_RADIUS - 1)
        self.game.marbles = [marble]
        self.game.run_active = True
        for _ in range(20):
            self.game.update()
        self.assertLess(marble.air_streak, 0.2)


    def test_satanic_block_multiplies_mult_by_6_66_when_touched(self):
        block = main.Block(0, 0, scorer=main.Scorer.SATANIC)
        self.game.score_mult = 2
        self.game.run_active = True
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertAlmostEqual(self.game.score_mult, 2 * 6.66)   # paid on the touch
        self.assertEqual(self.game.run_xmult_pending, 1.0)
        self.assertEqual(block.triggers_left, 0)


    def test_satanic_block_is_removed_after_marble_touches_and_leaves(self):
        # A marble that touched the block last frame and is no longer touching
        # flags it; the game then removes the block from the board for good.
        block = main.Block(0, 0, scorer=main.Scorer.SATANIC, origin=(0, 0))
        block.rect.topleft = (0, 0)
        marble = main.Marble(200, 200)  # far from the block this frame
        marble.collisions_this_tick = [block]  # ...but it touched last frame
        marble.physics.update(marble, main.DT, [block])
        self.assertTrue(getattr(block, "satanic_leave", False))
        # The game removes the flagged block from the grid on its next update.
        self.game.grid[(1, 1)] = block
        self.game.run_active = True
        self.game.marbles = []
        self.game.update()
        self.assertNotIn((1, 1), self.game.grid)


    def test_sharp_then_mult_then_sharp_sequence(self):
        # A Sharp block, then a +Mult block, then another Sharp block: each
        # factor lands where it fires (a scorer pays on the touch, see
        # _apply_xmult_now), so the +4 mult goes in BETWEEN them —
        # ((1 x f) + 4) x f — rather than multiplying the run's settled total by
        # f x f at the end.
        sharp = main.Block(0, 0, scorer=main.Scorer.SHARP)
        factor = sharp.scorer_amount
        self.game.score_mult = 1
        self.game.run_active = True

        def fire(block):
            marble = self.game.marbles[0]
            marble.collisions_this_tick = [block]
            self.game._handle_block_contacts([block])

        # One marble takes every hit in the sequence: the score lives on the
        # marble (see Game.score_chips), so the +4 mult lands in among the
        # factors on that one marble.
        self._add_marble()
        fire(sharp)
        self.assertAlmostEqual(self.game.score_mult, factor)
        fire(main.Block(0, 0, scorer=main.Scorer.MULT_ADD, scorer_amount=4))
        self.assertAlmostEqual(self.game.score_mult, factor + 4)
        fire(main.Block(0, 0, scorer=main.Scorer.SHARP))
        self.assertAlmostEqual(self.game.score_mult, (factor + 4) * factor)
        self.assertEqual(self.game.run_xmult_pending, 1.0)   # nothing banked


    def test_a_naturally_v2_action_is_already_maxed(self):
        # A naturally rolled v2 needs no upgrade and costs nothing: the action
        # arrives that way from the roller every offer goes through (see
        # Shop._offer_of), so a v2 is what the buy price already paid for.
        # Which action the weighted roll lands on is pinned, because a card with
        # only ONE version is clamped back to v1 whoever rolls it (see
        # ActionItem).
        def offered(value):
            wanted = ("action", value)

            def choose(pool, weight):
                return wanted if wanted in pool else pool[0]
            return mock.patch("rolling.rarity_weighted_choice", side_effect=choose)

        with mock.patch("rolling.random_action_version", return_value=2), \
                offered(main.Action.LANTERN):
            action = self.game.shop._offer_of(main.Pack.TOOL_KIND, 0, 0)
        self.game.actions.append(action)
        self.game.selected_action = action
        self.game.cash = 1000

        self.game._upgrade_action()

        self.assertEqual(action.version, 2)
        self.assertEqual(self.game.cash, 1000)  # nothing to pay: already v2

        # ...while a one-version card is offered at v1 whatever the roller said.
        with mock.patch("rolling.random_action_version", return_value=2), \
                offered(main.Action.MULTICARD):
            single = self.game.shop._offer_of(main.Pack.TOOL_KIND, 1, 1)
        self.assertEqual(single.version, 1)

    def test_state_dependent_scorers_say_what_they_pay_right_now(self):
        # A scorer that pays for the state of the game states its RATE in its
        # description; the sidebar adds what that rate comes to with things as
        # they are — the user's example: 40 unlocked board units and a +2 chips
        # Roomy reads "Gives +80 chips (2 x 40 unlocked units)".
        self.game.unlocked_cells = {(x, y) for x in range(main.GRID_WIDTH)
                                    for y in range(main.GRID_HEIGHT)}
        roomy = main.Component.scorer_component(main.Scorer.ROOMY, amount=2,
                                                col=1, row=1)
        self.game.unlocked_cells = {(x, 0) for x in range(main.GRID_WIDTH)}
        self.game.unlocked_cells |= {(0, y) for y in range(1, 4)}
        units = len(self.game.unlocked_cells)
        self.assertEqual(units, main.GRID_WIDTH + 3)
        # (The group row comes last now ? see components.Group ? so the live row
        # is looked up rather than indexed from the end.)
        self.assertEqual(
            dict(self.game._describe_item(roomy))["Now"],
            f"Gives +{2 * units} chips (2 x {units} unlocked units)")
        # ...and the row follows the board: unlock one more unit and the number
        # moves with it.
        self.game.unlocked_cells.add((5, 5))
        units += 1
        self.assertEqual(
            dict(self.game._describe_item(roomy))["Now"],
            f"Gives +{2 * units} chips (2 x {units} unlocked units)")
        # A fixed scorer needs no such row: the description already says +30.
        flat = main.Component.scorer_component(main.Scorer.CHIPS_ADD, amount=30,
                                               col=1, row=1)
        labels = [label for label, _ in self.game._describe_item(flat)]
        self.assertNotIn("Now", labels)

    def test_the_board_wide_scorers_read_the_board_and_the_run(self):
        # Roomy is not the only one: Seed counts the Seed blocks on the board,
        # Gilded reads the chips the run has, Undertaker the blocks destroyed in
        # it and Rally the fresh touches banked before its own.
        seed = main.Block(1, 1, scorer=main.Scorer.SEED, scorer_amount=4)
        self.game.grid[(1, 1)] = seed
        self.game.grid[(2, 1)] = main.Block(2, 1, scorer=main.Scorer.SEED,
                                            scorer_amount=4)
        self.assertEqual(
            self.game._scorer_payoff_row(main.Scorer.SEED, 4),
            "Gives +8 mult (4 x 2 Seed blocks)")
        # The Garden card doubles what each Seed pays (see the scorer branch).
        self.game.cards.append(main.CardItem(main.Card.GARDEN, 40))
        self._seat_cards()
        self.assertEqual(
            self.game._scorer_payoff_row(main.Scorer.SEED, 4),
            "Gives +16 mult (8 x 2 Seed blocks)")
        self.game.score_chips = 60
        self.assertEqual(self.game._scorer_payoff_row(main.Scorer.GILDED, 0.2),
                         "Gives +12 mult (0.2 of 60 chips)")
        self.game.run_blocks_destroyed = 3
        self.assertEqual(
            self.game._scorer_payoff_row(main.Scorer.UNDERTAKER, 30),
            "Gives +90 mult (30 x 3 blocks destroyed this level)")
        self.game.run_fresh_touches = 4
        self.assertEqual(
            self.game._scorer_payoff_row(main.Scorer.RALLY, 1),
            "Gives +3 mult (1 x 3 earlier fresh touches this level)")

    def test_placed_blocks_read_their_own_square_and_hand_ones_do_not(self):
        # Summit, Powerline, Frontier and Cluster pay for WHERE the block is:
        # a placed block has a square, so it can say what it pays there, while
        # the same scorer in the shop or the inventory has none yet.
        self.game.grid.clear()
        board = {(1, 1): 0, (2, 1): 0, (3, 1): 0}     # three blocks in row 1
        for (x, y) in board:
            self.game.grid[(x, y)] = main.Block(x, y, scorer=main.Scorer.NONE,
                                                scorer_amount=0)
        summit = main.Block(1, 1, scorer=main.Scorer.SUMMIT, scorer_amount=0.75)
        self.game.grid[(1, 1)] = summit
        rows = dict(self.game._describe_item(summit))
        self.assertEqual(rows["Now"],
                         f"Gives +{0.75 * (main.GRID_HEIGHT - 2):g} mult "
                         f"(0.75 x {main.GRID_HEIGHT - 2} rows above the lowest "
                         "Start block)")
        self.assertEqual(self.game._scorer_payoff_row(main.Scorer.POWERLINE, 25,
                                                      block=summit),
                         "Gives +75 chips (25 x 3 blocks in its row)")
        cluster = main.Block(2, 1, scorer=main.Scorer.CLUSTER, scorer_amount=3)
        self.game.grid[(2, 1)] = cluster
        self.assertEqual(self.game._scorer_payoff_row(main.Scorer.CLUSTER, 3,
                                                      block=cluster),
                         "Gives +6 mult (3 x 2 adjacent blocks)")
        # A block in hand (or a scorer component) has no square to read.
        for item in (main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                                    main.Scorer.CLUSTER, 3, 20, "Cluster"),
                     main.Component.scorer_component(main.Scorer.SUMMIT, amount=1,
                                                     col=1, row=1)):
            with self.subTest(item=item.name):
                labels = [label for label, _ in self.game._describe_item(item)]
                self.assertNotIn("Now", labels)

    def test_scorers_that_pay_for_the_marble_get_no_now_row(self):
        # Quick pays for the marble's speed, Airball its air time, Voyager its
        # distance and Colossus its size: there is no settled number to report
        # until the marble actually touches the block.
        for scorer in (main.Scorer.QUICK, main.Scorer.AIRBALL,
                       main.Scorer.VOYAGER, main.Scorer.COLOSSUS):
            with self.subTest(scorer=main.Scorer.name(scorer)):
                self.assertIsNone(self.game._scorer_payoff_row(scorer, 2))
                self.assertIsNone(
                    self.game._scorer_payoff_row(scorer, 2,
                                                 block=main.Block(1, 1)))

    def test_scorer_descriptions_state_the_final_magnitude_alone(self):
        # The line states the number the item GIVES — the FINAL magnitude, after
        # the roll and every modifier — and nothing beside it (user request:
        # "only show an item's FINAL magnitude that it actually gives when
        # triggered, after all modifiers to the magnitude have been applied"):
        # no "(+2)" deviation token, no "(0)", no "above the average" sentence.
        self.assertEqual(main.scorer_description(main.Scorer.CHIPS_ADD, 33),
                         "Adds 33 chips when touched")
        self.assertEqual(main.scorer_description(main.Scorer.MULT_ADD, 3),
                         "Adds +3 mult when touched")
        self.assertEqual(main.scorer_description(main.Scorer.CHIPS_ADD, 30),
                         "Adds 30 chips when touched")
        deviation = re.compile(r"\([+-]?\d+(\.\d+)?\)")
        for scorer in main.Scorer.SHOP_ORDER:
            with self.subTest(scorer=main.Scorer.name(scorer)):
                text = main.scorer_description(scorer, 33)
                self.assertIsNone(deviation.search(text), text)
                self.assertNotIn("average", text)
        # Quick's magnitude is the mult it pays per px/s of the marble's speed
        # (user request: "make the 'quick' scorer pay mult instead of chips,
        # proportional to the speed ... Make that proportion (ex. 0.01) that
        # block's magnitude"), so its line states it.
        self.assertIn("0.01 mult",
                      main.scorer_description(main.Scorer.QUICK))
        self.assertIn("px/s", main.scorer_description(main.Scorer.QUICK))
        # A rolled xMult reads its own factor.
        self.assertIn("by 4 when touched",
                      main.scorer_description(main.Scorer.SHARP, 4))
        # Effective's magnitude is the xMult it pays PER effect.
        self.assertIn("+0.4 xMult",
                      main.scorer_description(main.Scorer.EFFECTIVE, 0.4))
        self.assertIn("for each effect",
                      main.scorer_description(main.Scorer.EFFECTIVE, 0.4))
        # The amount-dependent scorers all follow their own magnitude.
        self.assertIn("Gives 2 components", main.scorer_description(main.Scorer.PARTS, 2))
        self.assertIn("Gives 1 component", main.scorer_description(main.Scorer.PARTS, 1))
        self.assertIn("gives 3 Board Units",
                      main.scorer_description(main.Scorer.DRILL, 3))


    def test_a_bought_block_keeps_its_own_effects_and_scorer(self):
        # A shop block's components carry their own rolled magnitudes, and the
        # block keeps them when it is bought, placed, erased and returned.
        # The shelf sells structures now (see Shop._random_offer), so a block is
        # placed on it rather than hunted for. A portal block is bought as a PAIR of fresh blocks and so is
        # a Key/Lock half, so the offer itself would never reach the inventory:
        # take a plain block.
        block = self._place_shop_offer(
            "block", (0, main.SHOP_ITEM_ROW),
            predicate=lambda offer: not offer.has_effect(main.Effect.PORTAL)
            and main.paired_shape(offer.shape) is None)
        amount = block.scorer_amount
        amounts = dict(block.effect_amounts)
        self.game.toolbox.items.clear()
        self.game.toolbox.stash.clear()
        self.game.cash = 1000
        self.game._buy_shop_item(block)
        bought = next(i for i in self.game.toolbox.items
                      if getattr(i, "kind", None) == "block")
        self.assertIs(bought, block)      # the purchase is the offer itself
        self.game._equip_block(bought)
        event = mock.Mock()
        event.type = main.pygame.MOUSEBUTTONDOWN
        event.button = 1
        with mock.patch("main.pygame.mouse.get_pos",
                        return_value=self._grid_pos(3, 3)), \
             mock.patch("main.pygame.event.get", return_value=[event]):
            self.game.handle_events()

        placed = self.game.grid[(3, 3)]
        self.assertEqual(placed.scorer_amount, amount)
        for e, magnitude in amounts.items():
            self.assertEqual(placed.effect_magnitude(e), magnitude)
        # Erasing it hands the same block (and the same magnitudes) back, at
        # the price it came in with.
        self.game._erase_block_at(3, 3)
        returned = next(i for i in self.game.toolbox.items
                        if getattr(i, "kind", None) == "block")
        self.assertEqual(returned.scorer_amount, amount)
        self.assertEqual(returned.effect_amounts, amounts)
        self.assertEqual(returned.price, block.price)


    def test_parts_and_rubble_grants_roll_magnitudes(self):
        # The reward paths roll magnitudes exactly like the shop does, so a
        # granted piece is never a flat average.
        random.seed(4242)
        amounts = set()
        self.game.toolbox.items.clear()
        # The inventory only keeps what it has slots for, so open it right up
        # before flooding it with grants.
        self.game.toolbox.base_slots = 200
        for _ in range(80):
            self.game._grant_random_component()
        for item in self.game.toolbox.items:
            if getattr(item, "kind", None) != main.Component.SCORER:
                continue
            step = main.magnitude_step(main.Scorer.DEFAULT_AMOUNT[item.value])
            if not step:
                continue
            amounts.add(item.amount)
            self.assertRolledMagnitude(item.amount,
                                       main.Scorer.DEFAULT_AMOUNT[item.value])
            self.assertEqual(item.price,
                             main.scorer_component_price(item.value))
        self.assertGreater(len(amounts), 1)  # 80 grants never all roll alike

        # A Rubble block carries a magnitude for each scaleable effect.
        self.game.toolbox.items.clear()
        self.game._grant_random_block()
        granted = self.game.toolbox.items[-1]
        for e in granted.effects:
            if e in main.Effect.MAGNITUDE:
                self.assertRolledMagnitude(granted.effect_amounts[e],
                                           main.Effect.MAGNITUDE[e])


    # --- Spirit: tokens that keep a scorer firing -------------------------

    def test_spirit_destroys_the_block_and_keeps_its_scorer_as_a_token(self):
        block = main.Block(3, 4, shape=main.Shape.RECT, scorer=main.Scorer.MULT_ADD,
                           scorer_amount=4, effects=[main.Effect.BOUNCY])
        self.game.grid[(3, 4)] = block
        action = main.ActionItem(main.Action.SPIRIT, 36)
        cash_before = self.game.cash

        self.assertTrue(self.game._action_spirit(action, block))

        self.assertNotIn((3, 4), self.game.grid)
        self.assertEqual(len(self.game.tokens), 1)
        token = self.game.tokens[0]
        self.assertEqual(token.scorer, main.Scorer.MULT_ADD)
        self.assertEqual(token.scorer_amount, 4)
        self.assertEqual(token.runs_left, 2)
        self.assertEqual((token.x, token.y), (3, 4))  # the cell it stood in
        self.assertEqual(token.effects, [main.Effect.BOUNCY])
        self.assertEqual(self.game.cash, cash_before)  # a sacrifice pays nothing


    def test_spirit_refuses_roles_scorerless_blocks_and_a_full_token_column(self):
        action = main.ActionItem(main.Action.SPIRIT, 36)
        start = main.Block(3, 3, scorer=main.Scorer.START)
        plain = main.Block(4, 3, scorer=main.Scorer.NONE)
        self.game.grid[(3, 3)] = start
        self.game.grid[(4, 3)] = plain

        self.assertFalse(self.game._action_spirit(action, start))
        self.assertFalse(self.game._action_spirit(action, plain))
        self.assertFalse(self.game._action_spirit(
            action, main.CardItem(main.Card.GARDEN, 36)))

        self.game.tokens = [_token(main.Scorer.CASH, 15)
                            for _ in range(main.MAX_TOKENS)]
        keeper = main.Block(5, 3, scorer=main.Scorer.CASH, scorer_amount=15)
        self.game.grid[(5, 3)] = keeper
        self.assertFalse(self.game._action_spirit(action, keeper))
        self.assertIn((5, 3), self.game.grid)  # the block was not consumed


    def test_a_token_fires_its_scorer_at_the_start_of_each_run(self):
        seed = main.Block(3, 4, scorer=main.Scorer.MULT_ADD, scorer_amount=4,
                          effects=[])
        self.game.grid[(3, 4)] = seed
        self.game._action_spirit(main.ActionItem(main.Action.SPIRIT, 36), seed)
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.upgrades_enabled = False
        # What the run starts with is the game's own business: read it from a run
        # with no tokens, then let the token fire on top of it.
        base_chips, base_mult = self._start_run_base()

        self.assertTrue(self.game.reset_run())

        # +4 mult from the kept scorer, on top of the run's own starting mult.
        self.assertEqual(self.game.score_mult, base_mult + 4)
        self.assertEqual(self.game.score_chips, base_chips)
        self.assertTrue(self.game.tokens[0].fired)


    def test_a_satanic_token_dies_with_its_scorer_and_a_sharp_one_usually_survives(self):
        # Saturnic scorers destroy themselves after a run, so the token does
        # too; a Sharp scorer only has its usual 1/4 destruction chance.
        satanic = _token(main.Scorer.SATANIC, 6.66)
        satanic.fired = True
        sharp = _token(main.Scorer.SHARP, 3)
        sharp.fired = True
        self.game.tokens = [satanic, sharp]

        with mock.patch("main.random.random", return_value=0.9):
            self.game._advance_tokens()
        self.assertNotIn(satanic, self.game.tokens)
        self.assertIn(sharp, self.game.tokens)

        sharp.fired = True
        with mock.patch("main.random.random", return_value=0.1):
            self.game._advance_tokens()
        self.assertEqual(self.game.tokens, [])


    def test_portal_scorer_activates_when_marble_passes_through(self):
        a = main.Block(5, 5, shape=main.Shape.NONE, effect=main.Effect.PORTAL,
                       scorer=main.Scorer.CHIPS_ADD, scorer_amount=10, portal_number=1)
        b = main.Block(2, 2, shape=main.Shape.NONE, effect=main.Effect.PORTAL,
                       scorer=main.Scorer.NONE, portal_number=1)
        self.game.grid[(5, 5)] = a
        self.game.grid[(2, 2)] = b
        marble = self._add_marble((a.rect.centerx, a.rect.centery))
        self.game.run_active = True

        marble.physics.update(marble, main.DT, list(self.game.grid.values()))
        self.game._handle_block_contacts(list(self.game.grid.values()))

        # Passing through the entry portal fires its scorer once.
        self.assertEqual(self.game.score_chips, 10)
        self.assertEqual(a.triggers_left, 0)
        self.assertEqual(b.triggers_left, 0)  # the pair shares one trigger count


    def test_portal_scorer_does_not_activate_on_exit_portal(self):
        a = main.Block(5, 5, shape=main.Shape.NONE, effect=main.Effect.PORTAL,
                       scorer=main.Scorer.NONE, portal_number=1)
        b = main.Block(2, 2, shape=main.Shape.NONE, effect=main.Effect.PORTAL,
                       scorer=main.Scorer.CHIPS_ADD, scorer_amount=10, portal_number=1)
        self.game.grid[(5, 5)] = a
        self.game.grid[(2, 2)] = b
        marble = self._add_marble((a.rect.centerx, a.rect.centery))
        self.game.run_active = True

        marble.physics.update(marble, main.DT, list(self.game.grid.values()))
        self.game._handle_block_contacts(list(self.game.grid.values()))

        # Arriving at the exit portal does NOT score it (the marble didn't pass through).
        self.assertEqual(self.game.score_chips, 0)
        self.assertEqual(b.triggers_left, 1)


    def test_portal_scorer_stops_after_trigger_limit(self):
        a = main.Block(5, 5, shape=main.Shape.NONE, effect=main.Effect.PORTAL,
                       scorer=main.Scorer.CHIPS_ADD, scorer_amount=10, portal_number=1)
        b = main.Block(2, 2, shape=main.Shape.NONE, effect=main.Effect.PORTAL,
                       scorer=main.Scorer.NONE, portal_number=1)
        self.game.grid[(5, 5)] = a
        self.game.grid[(2, 2)] = b
        marble = self._add_marble((a.rect.centerx, a.rect.centery))
        self.game.run_active = True

        # First pass-through: scores and exhausts the portal (border turns red).
        marble.physics.update(marble, main.DT, list(self.game.grid.values()))
        self.game._handle_block_contacts(list(self.game.grid.values()))
        self.assertEqual(self.game.score_chips, 10)
        self.assertEqual(a.triggers_left, 0)
        self.assertEqual(b.triggers_left, 0)  # the pair shares one trigger count

        # A fresh pass-through: the scorer no longer fires.
        marble.position = np.array([a.rect.centerx, a.rect.centery], dtype=float)
        marble.velocity = np.array([0.0, 0.0])
        marble.collisions_last_tick = []
        marble.collisions_this_tick = []
        marble.last_portal_cells = None
        marble.physics.update(marble, main.DT, list(self.game.grid.values()))
        self.game._handle_block_contacts(list(self.game.grid.values()))
        self.assertEqual(self.game.score_chips, 10)  # unchanged


    def test_lone_portal_scorer_activates_on_pass_through(self):
        a = main.Block(5, 5, shape=main.Shape.RECT, effect=main.Effect.PORTAL,
                       scorer=main.Scorer.CHIPS_ADD, scorer_amount=10, portal_number=1)
        self.game.grid[(5, 5)] = a
        marble = self._add_marble((a.rect.centerx, a.rect.centery))
        self.game.run_active = True

        marble.physics.update(marble, main.DT, list(self.game.grid.values()))
        self.game._handle_block_contacts(list(self.game.grid.values()))

        # A portal with no partner still scores a marble that passes through it.
        self.assertEqual(self.game.score_chips, 10)
        self.assertEqual(a.triggers_left, 0)


    def test_portal_scorer_resets_each_run(self):
        a = main.Block(5, 5, shape=main.Shape.NONE, effect=main.Effect.PORTAL,
                       scorer=main.Scorer.CHIPS_ADD, scorer_amount=10, portal_number=1)
        self.game.grid[(5, 5)] = a
        self.game.grid[(1, 1)] = main.Block(1, 1, scorer=main.Scorer.START)
        self.assertTrue(self.game.reset_run())
        a.triggers_left = 0  # used up during a run

        self.assertTrue(self.game.reset_run())
        self.assertEqual(a.triggers_left, 1)  # the portal can score again next run


    def test_a_resource_scorers_default_magnitude_banks_exactly_its_rate(self):
        # A resource scorer's magnitude is the number of RATE units a trigger
        # earns, so at its own default magnitude it banks exactly what
        # RESOURCE_RATE states — the same relationship every other scorer has
        # with its average. Picky's magnitude used to be 0.5, which made a
        # default Picky trigger bank half of what RESOURCE_RATE promised.
        for scorer in main.Scorer.RESOURCE_RATE:
            with self.subTest(scorer=main.Scorer.name(scorer)):
                default = main.Scorer.DEFAULT_AMOUNT[scorer]
                self.assertAlmostEqual(
                    components.resource_points_for(scorer, default),
                    main.Scorer.RESOURCE_RATE[scorer])
        self.assertEqual(main.Scorer.DEFAULT_AMOUNT[main.Scorer.PICKY], 1)
        self.assertEqual(main.Scorer.RESOURCE_RATE[main.Scorer.PICKY], 0.5)


class PackedScorerTests(GameTestCase):
    """Packed: the NEXT roll gets extra energy when it is touched.

    User request: "make the 'packed' scorer give the player 1 extra energy on
    the next roll." A touch happens mid-roll, when nothing can be spent, so the
    amount is banked and paid into the bar when that roll ends (see
    Game._pay_next_roll_energy).
    """

    def test_the_scorer_data(self):
        self.assertEqual(main.Scorer.name(main.Scorer.PACKED), "Packed")
        self.assertIn(main.Scorer.PACKED, main.Scorer.ORDER)
        self.assertIn(main.Scorer.PACKED, main.Scorer.SHOP_ORDER)
        self.assertIn(main.Scorer.PACKED, components.CARD_SCORERS)
        self.assertIn(main.Scorer.PACKED, components.FLAT_CARD_SCORERS)
        self.assertEqual(main.Scorer.DEFAULT_AMOUNT[main.Scorer.PACKED], 1)
        self.assertGreater(
            main.COMPONENT_PRICES[(main.Component.SCORER, main.Scorer.PACKED)], 0)
        self.assertIn("energy", main.scorer_description(main.Scorer.PACKED).lower())
        self.assertIn("next roll",
                      main.scorer_description(main.Scorer.PACKED).lower())

    def test_touching_it_banks_one_energy_for_the_next_roll(self):
        # It does NOT unlock a square any more: the energy waits for the roll to
        # end, because a roll in flight has nothing to spend it on.
        self.game._reset_board_to_start()
        block = main.Block(0, 0, scorer=main.Scorer.PACKED)
        before_squares = len(self.game.unlocked_cells)
        self.game.energy = 2
        self.assertEqual(self.game.next_roll_energy, 0)

        self._card_fire(block)

        self.assertEqual(self.game.next_roll_energy, 1)
        self.assertEqual(self.game.energy, 2)          # not paid yet
        self.assertEqual(len(self.game.unlocked_cells), before_squares)

    def test_the_energy_arrives_on_top_of_the_whole_bar(self):
        # The roll boundary hands the bar back whole FIRST, so Packed's point is
        # extra: the build phase opens holding one more than the player's max
        # (user request: "items that give the player extra energy (such as the
        # Packed scorer) should be applied after the player's current energy is
        # set to its max energy").
        self._start_a_roll_that_will_not_clear()
        self.game.next_roll_energy = 1
        self.game.energy = 0                     # a spent bar is no obstacle

        self._finish_the_roll()

        self.assertEqual(self.game.energy, self.game.max_energy + 1)
        self.assertEqual(self.game.next_roll_energy, 0)
        self.assertIn("Packed banked +1 energy", self.game.shop_message)

    def test_a_taller_magnitude_banks_more(self):
        block = main.Block(0, 0, scorer=main.Scorer.PACKED, scorer_amount=5)
        self._card_fire(block)
        self.assertEqual(self.game.next_roll_energy, 5)

    def test_a_roll_reset_takes_the_energy_back(self):
        # R (and the board edit that resets a roll) must not mint energy: the
        # bank is part of the roll's snapshot and the roll hands back what it
        # paid (see _restore_roll). The whole bar the boundary handed back stays;
        # only the payment comes off it.
        self._start_a_roll_that_will_not_clear()
        self.game.next_roll_energy = 2
        self.game.energy = 0
        self._finish_the_roll()
        self.assertEqual(self.game.energy, self.game.max_energy + 2)

        self.assertTrue(self.game.reset_roll())

        self.assertEqual(self.game.energy, self.game.max_energy)
        self.assertEqual(self.game.next_roll_energy, 0)

    def test_a_reset_takes_back_only_its_own_rolls_payment(self):
        # The bar is refilled at every boundary, so an earlier roll's payment was
        # already wiped by the refill that followed it: R subtracts only what the
        # roll it replays paid (see _end_roll), or a fresh bar would be docked a
        # point it never held.
        self._start_a_roll_that_will_not_clear()
        self.game.next_roll_energy = 1
        self._finish_the_roll()                      # roll A pays 1
        self.assertEqual(self.game.energy, self.game.max_energy + 1)

        self.assertTrue(self.game.start_roll())
        self._finish_the_roll()                      # roll B pays nothing

        self.assertTrue(self.game.reset_roll())

        self.assertEqual(self.game.energy, self.game.max_energy)

    def test_a_new_run_banks_nothing(self):
        # The bar is handed back whole at the start of a run, so a bank that no
        # next roll could use is dropped with the run it belonged to.
        self.game.next_roll_energy = 3
        self._seat_a_start_and_finish()
        self.assertTrue(self.game.reset_run())

        self.assertEqual(self.game.next_roll_energy, 0)

    def test_the_card_banks_the_same_room(self):
        # The flat (match group x Packed) card pays the same gain a block does,
        # when the marble hits a block the card's group matches.
        pipe = main.match_group_for_shape(main.Shape.PIPE)
        self.game.cards = [_card_item(pipe, main.Scorer.PACKED)]
        self._seat_cards()
        self.assertEqual(self.game.next_roll_energy, 0)

        self._card_fire(main.Block(0, 0, shape=main.Shape.PIPE,
                                   scorer=main.Scorer.NONE))

        self.assertEqual(self.game.next_roll_energy,
                         main.Scorer.DEFAULT_AMOUNT[main.Scorer.PACKED])

    # --- helpers ---------------------------------------------------------

    def _seat_a_start_and_finish(self):
        """The role blocks a run needs, so a roll can be released."""
        self.game.grid[(5, 1)] = main.Block(5, 1, scorer=main.Scorer.START)
        self.game.grid[(5, 9)] = main.Block(5, 9, scorer=main.Scorer.FINISH)

    def _start_a_roll_that_will_not_clear(self):
        """Roll, with the level's score target out of reach.

        These tests are about the ROLL boundary, and a level's SCORE now clears
        it (see Game.score_beats_target): the target is raised after the level is
        laid out (so its cast keeps its health) so the roll's own score does not
        end the run before the roll does.
        """
        self._seat_a_start_and_finish()
        self.assertTrue(self.game.start_roll())
        self.game.required_score = 10 ** 9

    def _finish_the_roll(self):
        """Everything the roll released comes home, which ends the ROLL."""
        for marble in self.game.marbles:
            marble.finished = True
        self.game._handle_block_contacts([])


class WhistleScorerTests(GameTestCase):
    """Whistle: the collision hands its neighbours an extra trigger.

    User request: "add a new scorer, 'whistle': collision -> gives adjacent
    blocks +1 trigger ... rarity: rare ... does NOT have the reusable keyword,
    and not having this keyword is the default." A scorer is a block PART, so
    the whistle has no energy cost and no verb (see Scorer): it pays nothing
    itself, it makes the blocks beside it score again.
    """

    def _page(self, cells):
        """Stand a whistle at (5, 5) with a block on each other given cell."""
        self.game.grid[(5, 5)] = main.Block(5, 5, scorer=main.Scorer.WHISTLE)
        placed = {}
        for cell, scorer in cells.items():
            block = main.Block(*cell, scorer=scorer)
            block.triggers_left = 0          # already spent this run
            self.game.grid[cell] = block
            placed[cell] = block
        return self.game.grid[(5, 5)], placed

    def _touch(self, whistle):
        self._touch_block(whistle)
        return whistle

    def test_the_scorer_data(self):
        self.assertEqual(main.Scorer.name(main.Scorer.WHISTLE), "Whistle")
        self.assertIn(main.Scorer.WHISTLE, main.Scorer.ORDER)
        self.assertIn(main.Scorer.WHISTLE, main.Scorer.SHOP_ORDER)
        self.assertIn(main.Scorer.WHISTLE, components.CARD_SCORERS)
        self.assertIn(main.Scorer.WHISTLE, components.FLAT_CARD_SCORERS)
        self.assertEqual(main.Scorer.DEFAULT_AMOUNT[main.Scorer.WHISTLE], 1)
        price = main.COMPONENT_PRICES[
            (main.Component.SCORER, main.Scorer.WHISTLE)]
        # "rarity: rare" — a part's tier follows its price (see Rarity.BANDS).
        self.assertEqual(main.Rarity.from_price(price), main.Rarity.RARE)
        self.assertIn("trigger", main.scorer_description(main.Scorer.WHISTLE))

    def test_the_collision_gives_each_adjacent_block_a_trigger(self):
        whistle, placed = self._page({(5, 4): main.Scorer.CHIPS_ADD,
                                      (4, 5): main.Scorer.MULT_ADD,
                                      (6, 5): main.Scorer.CASH,
                                      (5, 6): main.Scorer.QUICK})

        self._touch(whistle)

        for cell, block in placed.items():
            with self.subTest(cell=cell):
                self.assertEqual(block.triggers_left, 1)

    def test_a_diagonal_neighbour_gains_nothing(self):
        # Up/down/left/right only, like Cluster's neighbours.
        whistle, placed = self._page({(4, 4): main.Scorer.CHIPS_ADD,
                                      (6, 6): main.Scorer.MULT_ADD})

        self._touch(whistle)

        for cell, block in placed.items():
            with self.subTest(cell=cell):
                self.assertEqual(block.triggers_left, 0)

    def test_a_role_or_a_bare_block_gains_nothing(self):
        # A role never spends a trigger and a block with no scorer has nothing to
        # trigger, so the grant would be wasted (Deja Vu refuses them too).
        whistle, placed = self._page({(5, 4): main.Scorer.START,
                                      (4, 5): main.Scorer.FINISH,
                                      (6, 5): main.Scorer.NONE})

        self._touch(whistle)

        for cell, block in placed.items():
            with self.subTest(cell=cell):
                self.assertEqual(block.triggers_left, 0)

    def test_an_enemy_gains_nothing(self):
        self.game.grid[(5, 5)] = main.Block(5, 5, scorer=main.Scorer.WHISTLE)
        foe = main.Block(5, 4, scorer=main.Scorer.ENEMY)
        foe.triggers_left = 0
        self.game.grid[(5, 4)] = foe

        self._touch(self.game.grid[(5, 5)])

        self.assertEqual(foe.triggers_left, 0)

    def test_the_extra_trigger_is_spent_this_run_only(self):
        # The block's own limit — what the next run refills to — is left alone,
        # so a whistle parked in the same place cannot raise it for good.
        whistle, placed = self._page({(5, 4): main.Scorer.CHIPS_ADD})
        neighbour = placed[(5, 4)]
        self.assertEqual(neighbour.trigger_limit, 1)

        self._touch(whistle)

        self.assertEqual(neighbour.triggers_left, 1)
        self.assertEqual(neighbour.trigger_limit, 1)
        self.assertEqual(self.game._trigger_limit(neighbour), 1)

    def test_a_taller_magnitude_gives_more_triggers(self):
        whistle = main.Block(5, 5, scorer=main.Scorer.WHISTLE, scorer_amount=2)
        self.game.grid[(5, 5)] = whistle
        neighbour = main.Block(5, 4, scorer=main.Scorer.CHIPS_ADD)
        neighbour.triggers_left = 0
        self.game.grid[(5, 4)] = neighbour

        self._touch(whistle)

        self.assertEqual(neighbour.triggers_left, 2)

    def test_the_neighbour_actually_scores_again(self):
        # What the extra trigger is FOR: a spent neighbour scores once more when
        # the marble reaches it again.
        whistle, placed = self._page({(5, 4): main.Scorer.CHIPS_ADD})
        neighbour = placed[(5, 4)]
        self.game.score_chips = 0

        self._touch(whistle)
        self._touch_block(neighbour)

        self.assertEqual(self.game.score_chips, neighbour.scorer_amount)
        self.assertEqual(neighbour.triggers_left, 0)

    def test_the_card_gives_the_triggers_when_it_fires(self):
        # The (group x Whistle) card hands the same triggers to the blocks around
        # the block the marble collided with.
        pipe = main.match_group_for_shape(main.Shape.PIPE)
        self.game.cards = [_card_item(pipe, main.Scorer.WHISTLE)]
        self._seat_cards()
        pipe_block = main.Block(5, 5, shape=main.Shape.PIPE,
                                scorer=main.Scorer.NONE)
        self.game.grid[(5, 5)] = pipe_block
        neighbour = main.Block(5, 4, scorer=main.Scorer.CHIPS_ADD)
        neighbour.triggers_left = 0
        self.game.grid[(5, 4)] = neighbour

        self._card_fire(pipe_block)

        self.assertEqual(neighbour.triggers_left,
                         main.Scorer.DEFAULT_AMOUNT[main.Scorer.WHISTLE])


class RandomOutputRollTests(GameTestCase):
    """Lucky and Random keep the outcome they rolled for the roll they rolled it for.

    User request: "make sure that the randomized rolls of the 'lucky' and
    'random' scorers stay the same for each roll". Their dice are the run's own
    (Game.run_rng, seeded from run_seed), like every other random output, so a
    roll that is replayed rolls the same luck instead of a fresh one — and the
    global stream cannot decide anything for them.
    """

    def test_the_rolls_come_from_the_runs_own_dice(self):
        block = main.Block(0, 0, scorer=main.Scorer.RANDOM)
        self.game.grid[(0, 0)] = block
        # A hostile global draw changes nothing: the 0.9 is the run's.
        with mock.patch("main.random.random", return_value=0.0), \
                mock.patch.object(self.game.run_rng, "random",
                                  return_value=0.9):
            self.game._roll_run_random_outputs()
        self.assertEqual(block.random_rolls["reward"], 2)   # +0.3 xMult

    def test_the_same_run_lays_its_rolls_out_the_same_way(self):
        block = main.Block(2, 2, scorer=main.Scorer.RANDOM)
        self.game.grid[(2, 2)] = block
        self.game._roll_run_random_outputs()
        first = block.random_rolls["reward"]
        block.random_rolls = {}
        # The run laid out again draws the same outcome: run_rng is re-seeded
        # from the run's own seed before the rolls are made (see Game.reset_run).
        self.game.run_rng.seed(self.game.run_seed)
        self.game._roll_run_random_outputs()
        self.assertEqual(block.random_rolls["reward"], first)

    def test_a_reset_roll_replays_the_same_lucky_and_random_outcomes(self):
        self.game.grid[(5, 1)] = main.Block(5, 1, scorer=main.Scorer.START)
        self.game.grid[(5, 9)] = main.Block(5, 9, scorer=main.Scorer.FINISH)
        self.game.grid[(2, 2)] = main.Block(2, 2, scorer=main.Scorer.LUCKY)
        self.game.grid[(3, 3)] = main.Block(3, 3, scorer=main.Scorer.RANDOM)
        self.assertTrue(self.game.start_roll())      # rolls the run's outcomes
        self.game.required_score = 10 ** 9
        first = (dict(self.game.grid[(2, 2)].random_rolls),
                 dict(self.game.grid[(3, 3)].random_rolls))

        for marble in self.game.marbles:
            marble.finished = True
        self.game._handle_block_contacts([])         # the roll ends
        self.assertTrue(self.game.reset_roll())      # R: the same roll again

        self.assertEqual(dict(self.game.grid[(2, 2)].random_rolls), first[0])
        self.assertEqual(dict(self.game.grid[(3, 3)].random_rolls), first[1])
        # ...and rolling it again does not redraw them either.
        self.assertTrue(self.game.start_roll())
        self.assertEqual(dict(self.game.grid[(2, 2)].random_rolls), first[0])
        self.assertEqual(dict(self.game.grid[(3, 3)].random_rolls), first[1])
