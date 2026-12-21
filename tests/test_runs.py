"""A run's life: scoring, cash, marbles, trails and the run cycle.

Split out of the old tests/test_run_scoring.py; the shared Game, helpers and
imports live in tests/game_test_case.py.
"""

from tests.game_test_case import *  # noqa: F401,F403


class RunsTests(GameTestCase):
    """A run's life: scoring, cash, marbles, trails and the run cycle."""


    def test_reset_run_requires_start_and_spawns_one_marble_per_start(self):
        # No start block: cannot start a run.
        self.assertFalse(self.game.reset_run())

        self.game.grid[(1, 1)] = main.Block(1, 1, scorer=main.Scorer.START)
        self.game.grid[(3, 3)] = main.Block(3, 3, scorer=main.Scorer.START)

        self.assertTrue(self.game.reset_run())
        self.assertEqual(len(self.game.marbles), 2)
        self.assertEqual(self.game.marbles[0].position[0], self.game.grid[(1, 1)].rect.centerx)
        self.assertEqual(self.game.marbles[1].position[0], self.game.grid[(3, 3)].rect.centerx)


    def test_marble_tracks_recent_speed_during_physics(self):
        game = main.Game()
        game.title_screen = False
        game.run_active = True
        marble = main.Marble(500, 200)
        marble.velocity = np.array([0.0, 2000.0])
        game.marbles.append(marble)
        game.update()
        # The marble's recent peak speed is sampled before collision resolution
        # each physics frame, so it tracks how fast the marble is moving.
        self.assertGreater(marble.recent_speed, 1000)


    def test_saving_mid_build_keeps_the_committed_runs_cash_and_result(self):
        # The save (P) / quit / MAIN MENU paths call _settle_finished_run()
        # while the player is building, where the finished run was already
        # COMMITTED by CONTINUE: its cash award, its result entry and its
        # win/loss all have to survive that.
        self.game.cash = 100
        self.game.score_total = 10000
        self.game.required_score = 1
        self.game._award_cash()          # the finished run's award lands
        cash_after_award = self.game.cash
        awarded = self.game.last_run_cash_gained
        self.game.run_results = [True]
        self.game.runs_cleared = 2
        self.game.failed_runs = 1
        self.game.run_complete = False
        self.game.awaiting_after_run = False   # CONTINUE was already clicked

        self.game._settle_finished_run()       # the save/quit/menu path

        self.assertEqual(self.game.cash, cash_after_award)
        self.assertEqual(self.game.last_run_cash_gained, awarded)
        self.assertEqual(self.game.run_results, [True])
        self.assertEqual(self.game.runs_cleared, 2)
        self.assertEqual(self.game.failed_runs, 1)


    def test_cash_readout_breakdown_survives_save_and_load(self):
        save_system.start_new_game_in_slot(self.game, 3)
        self.game.trials_enabled = False
        self.game.last_run_cash_gained = 55
        self.game.last_run_cash_breakdown = {"base": 20, "interest": 5,
                                             "score": 0, "cards": 0,
                                             "scorers": 30}
        save_system.save_game(self.game)
        fresh = main.Game()
        save_system.load_slot(fresh, 3)
        self.assertEqual(fresh.last_run_cash_gained, 55)
        self.assertEqual(fresh.last_run_cash_breakdown,
                         {"base": 20, "interest": 5, "score": 0,
                          "cards": 0, "scorers": 30})
        self.assertEqual(sum(fresh.last_run_cash_breakdown.values()), 55)


    def test_resource_points_persist_across_runs(self):
        # Banked resource points are not reset when a new run starts, but this
        # run's pending gain is.
        self.game.shred_points = 3
        self.game.rubble_points = 1
        self.game.shred_run_gain = 5
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.reset_run()
        self.assertEqual(self.game.shred_points, 3)
        self.assertEqual(self.game.rubble_points, 1)
        self.assertEqual(self.game.shred_run_gain, 0)


    def test_resource_display_counts_pending_run_points(self):
        # While a run is active, points earned this run count toward the next
        # conversion in the display (the reward itself is granted after a run).
        self.game.toolbox.add(main.Component.scorer_component(main.Scorer.RUBBLE, amount=1))
        self.game.run_active = True
        self.game.rubble_run_gain = 0.5
        self.assertEqual(self.game._resource_display(), [(0.5, "block")])
        # A whole point pending reads as a fresh countdown (conversion deferred).
        self.game.rubble_run_gain = 1
        self.assertEqual(self.game._resource_display(), [(1, "block")])




    def test_random_items_entering_mid_run_roll_on_first_use(self):
        # A block placed after the opening roll has no stored result, so it
        # rolls on its first trigger and then keeps that result.
        block = main.Block(2, 2, scorer=main.Scorer.RANDOM, trigger_limit=2)
        self.game.grid[(2, 2)] = block
        self.game.score_chips = 100
        self._touch_block(block, 0.0)  # +35 chips
        self.assertEqual(self.game.score_chips, 135)
        self._touch_block(block, 0.9)  # still chips, not xMult
        self.assertEqual(self.game.score_chips, 170)


    def test_debt_gives_60_chips_and_marks_the_run(self):
        block = main.Block(0, 0, scorer=main.Scorer.DEBT)
        self.game.grid[(0, 0)] = block
        self.game.run_active = True
        self.game.score_chips = 0
        self.assertFalse(self.game.debt_run_triggered)
        marble = self._add_marble()
        marble.collisions_this_tick = [block]

        self.game._handle_block_contacts([block])

        self.assertEqual(self.game.score_chips, 60)
        self.assertTrue(self.game.debt_run_triggered)
        self.assertEqual(block.triggers_left, 0)


    def test_the_rewind_puts_a_marble_back_one_second(self):
        # The rewind is a state restore: the marble returns to the snapshot it
        # took one second ago (the oldest in its history), and the second it
        # left behind is dropped so it can never be replayed twice.
        marble = main.Marble(100, 100)
        marble.position = np.array([300.0, 400.0])
        marble.velocity = np.array([10.0, 20.0])
        marble.angular_velocity = 3.0
        marble.history.append(marble.motion_state())
        # ...then the last second happens, which the rewind undoes:
        marble.position = np.array([500.0, 600.0])
        marble.velocity = np.array([99.0, 99.0])
        marble.sticky_timer = 0.5
        marble.sticky_velocity = np.array([1.0, 1.0])
        marble.history.append(marble.motion_state())
        self.game.marbles = [marble]
        self.game.cards = [main.CardItem(main.Card.PROCRASTINATION, 46)]
        self._seat_cards()

        self.assertTrue(self.game._procrastination_rewind())

        self.assertTrue(np.allclose(marble.position, [300.0, 400.0]))
        self.assertTrue(np.allclose(marble.velocity, [10.0, 20.0]))
        self.assertEqual(marble.angular_velocity, 3.0)
        self.assertEqual(marble.sticky_timer, 0.0)      # the hold never happened
        self.assertIsNone(marble.sticky_velocity)
        self.assertEqual(list(marble.history), [])       # the future is gone
        self.assertEqual(self.game.procrastination_rewinds, 1)


    def test_the_rewind_history_is_exactly_one_second_deep(self):
        # One snapshot per frame, so the oldest one a run keeps is exactly a
        # second back — the rewind span — and never further.
        self.assertAlmostEqual(main.PROCRASTINATION_REWIND_FRAMES * main.DT,
                               main.PROCRASTINATION_REWIND_SECONDS)
        # A run with no Finish block never ends, so it just keeps recording.
        self.game.grid.clear()
        self.game.grid[(5, 1)] = main.Block(5, 1, scorer=main.Scorer.START)
        self.game.reset_run()
        marble = self.game.marbles[0]
        self.assertEqual(marble.history.maxlen,
                         main.PROCRASTINATION_REWIND_FRAMES + 1)
        for _ in range(main.PROCRASTINATION_REWIND_FRAMES + 20):
            self.game.update()
        self.assertFalse(self.game.run_complete)
        self.assertEqual(len(marble.history), marble.history.maxlen)


    def test_a_rewind_with_no_history_leaves_the_marble_alone(self):
        # A marble released this frame has nothing behind it (and a new run's
        # marbles start with an empty history, so a rewind can never reach into
        # the previous run): it stays where it is.
        marble = main.Marble(120, 340)
        marble.velocity = np.array([7.0, 8.0])
        self.game.marbles = [marble]
        self.game.cards = [main.CardItem(main.Card.PROCRASTINATION, 46)]
        self._seat_cards()

        self.assertTrue(self.game._procrastination_rewind())

        self.assertTrue(np.allclose(marble.position, [120.0, 340.0]))
        self.assertTrue(np.allclose(marble.velocity, [7.0, 8.0]))


    @unittest.skipUnless(hasattr(main, "Condition"), CONDITIONS_COMMENTED_OUT)
    def test_wrecking_ball_banks_three_quarters_of_its_own_magnitude(self):
        # A Fragile Breaks +Mult card rolled to 6 banks 0.75 x 6 = +4.5 mult a
        # break (0.75 x 4 = +3 at the average).
        block = main.Block(1, 1, scorer=main.Scorer.NONE, effects=[main.Effect.FRAGILE])
        value = main.condition_scorer_card(main.Condition.FRAGILE_BREAKS,
                                           main.Scorer.MULT_ADD)
        card = main.make_card_item(value, amount=6)
        self.game.cards.append(card)
        self.game.wrecking_run_gain = {main.Scorer.CHIPS_ADD: 0,
                                       main.Scorer.MULT_ADD: 0,
                                       main.Scorer.MULT_MUL: 1.0}
        self.game.score_mult = 1

        main.cards.on_fragile_broken(self.game, block)

        self.assertEqual(card.amount, 6)
        self.assertAlmostEqual(self.game.wrecking_run_gain[main.Scorer.MULT_ADD], 4.5)
        self.assertAlmostEqual(self.game.score_mult, 1)  # no run active


    def test_compute_total_score_is_base_raised_to_linear_exponent(self):
        # base = 300; exponent = (time/2 + dist + uniq) * (4/5), so the total
        # is base ** exponent (chips * mult raised to a linear mix of the
        # run's time, distance, and uniqueness factors).
        marble = self._add_marble()
        marble.distance = main.DISTANCE_SCALE / 2
        self.game.score_chips = 100
        self.game.score_mult = 3
        self.game.run_time = main.TIME_IDEAL  # ideal time -> time_good peaks
        self.game.touched_shapes = {main.Shape.SLOPE}
        self.game.touched_effects = {main.Effect.BOUNCY}
        self.game.touched_scorers = {main.Scorer.CHIPS_ADD}  # 3 unique types

        time_good, dist_good, uniq_good, _ = self.game._score_factors()
        # The exponent is half the three factors plus a flat 0.5, so it runs
        # from 0.5 (nothing) to 2 (everything, all three at their ceiling).
        exponent = 0.5 + (time_good + dist_good + uniq_good) / 2

        # The total keeps its fractional value internally (rounded only on
        # display), so it equals the raw float base ** exponent.
        self.assertEqual(self.game._compute_total_score(), 300 ** exponent)


    def test_a_long_run_pays_half_the_time_curves_penalty(self):
        # User request: "halve the penalty for having time longer than the
        # threshold." Past the ideal window the time factor is
        # 1 - TIME_PENALTY_SHARE * (run_time - ideal) ** 2 / TIME_SCALE, so a run
        # ten seconds over pays half of what the bare quadratic asks for.
        self.assertEqual(main.TIME_PENALTY_SHARE, 0.5)
        self.game.run_time = main.TIME_IDEAL + 10.0
        bare = (10.0 ** 2) / main.TIME_SCALE
        self.assertAlmostEqual(self.game._score_factors()[0],
                               1 - main.TIME_PENALTY_SHARE * bare)
        # Inside the window nothing is charged at all, and a hopelessly slow run
        # still ends up under zero: the penalty is halved, not removed.
        self.game.run_time = main.TIME_IDEAL
        self.assertEqual(self.game._score_factors()[0], 1.0)
        self.game.run_time = main.TIME_IDEAL + 40.0
        self.assertLess(self.game._score_factors()[0], 0)

    def test_compute_total_score_collapses_on_a_hopelessly_slow_run(self):
        # Time is the only factor the run itself can push negative: far past the
        # ideal time the quadratic penalty drags the exponent under 0, so the
        # total collapses toward zero and the run cannot clear any real target.
        self.game.score_chips = 50
        self.game.score_mult = 2
        self.game.run_time = 1e6  # far from the ideal time
        total = self.game._compute_total_score()
        self.assertLess(total, 1.0)
        self.assertGreaterEqual(total, 0.0)


    def test_compute_total_score_guards_zero_base(self):
        # chips * mult = 0 clamps to a base of 1 so 1 ** anything is 1.
        self.game.score_chips = 0
        self.game.score_mult = 1
        self.game.run_time = 0.0
        self.assertEqual(self.game._compute_total_score(), 1)


    def test_compute_total_score_grows_with_better_run(self):
        # A fast, far, varied run scores strictly higher than a slow, sparse one.
        self.game.score_chips = 50
        self.game.score_mult = 3
        self.game.run_time = 1e6
        self.game.touched_shapes = set()
        self.game.touched_effects = set()
        self.game.touched_scorers = set()
        weak = self.game._compute_total_score()

        self.game.run_time = main.TIME_SCALE  # fast: full time bonus
        marble = self._add_marble()
        marble.distance = main.DISTANCE_SCALE
        self.game.touched_shapes = {main.Shape.RECT, main.Shape.SLOPE, main.Shape.CIRCLE}
        self.game.touched_effects = {main.Effect.BOUNCY, main.Effect.PISTON}
        self.game.touched_scorers = {main.Scorer.CHIPS_ADD, main.Scorer.MULT_MUL}
        strong = self.game._compute_total_score()

        self.assertGreater(strong, weak)


    def test_score_factors_are_normalized_zero_to_one(self):
        self.game.run_time = main.TIME_IDEAL  # ideal time -> time_good 1.0
        marble = self._add_marble()
        marble.distance = main.DISTANCE_SCALE * 2
        self.game.touched_shapes = set(main.Shape.ORDER)
        self.game.touched_effects = set(main.Effect.ORDER)
        self.game.touched_scorers = set(main.Scorer.ORDER)

        time_good, dist_good, uniq_good, unique_types = self.game._score_factors()

        self.assertEqual(unique_types,
                         len(main.Shape.ORDER) + len(main.Effect.ORDER) + len(main.Scorer.ORDER))
        # Every factor is normalized to 0..1: time is 1 across its whole
        # ideal window, and distance and uniqueness saturate toward (but never
        # reach) 1.0 via arctan.
        self.assertEqual(time_good, 1.0)
        for value in (time_good, dist_good, uniq_good):
            self.assertGreaterEqual(value, 0.0)
            self.assertLessEqual(value, 1.0)
        self.assertGreater(dist_good, 0.0)
        self.assertGreater(uniq_good, 0.0)
        # A zero-length run counts as the fastest possible run.
        self.game.run_time = 0.0
        time_zero, _, _, _ = self.game._score_factors()
        self.assertAlmostEqual(time_zero, 1.0, places=6)


    def test_marble_accumulates_distance(self):
        marble = self._add_marble()
        marble.velocity = np.array([60.0, 0.0])
        marble.physics.update(marble, main.DT, [])
        self.assertGreater(marble.distance, 0.5)


    def test_rubber_ball_bounces_off_border(self):
        # A rubber-ball marble bounces back off the marble-box border with full
        # energy instead of stopping at the edge.
        marble = main.Marble(main.MARBLE_BOX_COORDS[0] + 5, 300)
        marble.velocity = np.array([-100.0, 0.0])
        marble.bouncy = True
        marble.physics.keep_in_bounds(marble)
        self.assertGreater(marble.velocity[0], 0.0)  # reflected to the right


    def test_marble_spin_angle_advances_when_rolling(self):
        # A moving marble that is grounded (rolling on the bottom border)
        # accumulates its spin angle from its angular velocity.
        marble = self._add_marble()
        marble.position = np.array([500.0, main.MARBLE_BOX_COORDS[1] + main.MARBLE_BOX_COORDS[3] + 10])
        marble.velocity = np.array([50.0, 0.0])
        before = marble.spin_angle
        marble.physics.update(marble, main.DT, [])
        self.assertGreater(marble.spin_angle, before)


    def test_marble_does_not_spin_when_stationary(self):
        marble = self._add_marble()
        marble.position = np.array([500.0, main.MARBLE_BOX_COORDS[1] + main.MARBLE_BOX_COORDS[3] + 10])
        marble.velocity = np.array([0.0, 0.0])
        marble.physics.update(marble, main.DT, [])
        self.assertEqual(marble.spin_angle, 0.0)


    def test_reset_run_applies_marble_type_to_spawned_marbles(self):
        # Spawned marbles inherit the marble the roll loaded (the tray's own
        # marble, or the save's type when the tray is empty); rubber balls get
        # two random (distinct) half-colors and the bouncy flag.
        self.game.marble_type = main.MarbleType.RUBBER_BALL
        self.game.marbles_owned = [main.MarbleType.RUBBER_BALL]
        self.game.grid[(1, 1)] = main.Block(1, 1, scorer=main.Scorer.START)
        self.assertTrue(self.game.reset_run())
        self.assertEqual(len(self.game.marbles), 1)
        m = self.game.marbles[0]
        self.assertEqual(m.marble_type, main.MarbleType.RUBBER_BALL)
        self.assertTrue(m.bouncy)
        self.assertNotEqual(m.color, m.color2)


    def test_reset_run_spawns_light_ping_pong_marble(self):
        # Spawned ping-pong marbles are very light (low mass + slight
        # restitution) and wear two distinct half-colors, but do not use the
        # rubber ball's full bouncy flag.
        self.game.marble_type = main.MarbleType.PING_PONG
        self.game.marbles_owned = [main.MarbleType.PING_PONG]
        self.game.grid[(1, 1)] = main.Block(1, 1, scorer=main.Scorer.START)
        self.assertTrue(self.game.reset_run())
        m = self.game.marbles[0]
        self.assertEqual(m.marble_type, main.MarbleType.PING_PONG)
        self.assertAlmostEqual(m.mass, main.PING_PONG_MASS)
        self.assertAlmostEqual(m.restitution, main.PING_PONG_RESTITUTION)
        self.assertFalse(m.bouncy)  # not the rubber ball's full bounce
        self.assertNotEqual(m.color, m.color2)


    def test_run_cleared_when_score_meets_requirement(self):
        marble = self._add_marble()
        marble.distance = main.DISTANCE_SCALE  # a far run boosts the score
        marble.finished = True
        self.game.run_active = True
        self.game.run_complete = False
        self.game.run_time = main.TIME_IDEAL  # ideal time -> full time factor
        self.game.score_chips = 500
        self.game.score_mult = 20
        self.game.touched_shapes = {main.Shape.SLOPE}
        self.game.touched_effects = {main.Effect.BOUNCY}
        self.game.touched_scorers = {main.Scorer.CHIPS_ADD}
        self.game.required_score = 1000

        self.game._handle_block_contacts([])

        self.assertFalse(self.game.run_active)
        self.assertTrue(self.game.run_complete)
        self.assertTrue(self.game.run_cleared)
        self.assertTrue(self.game.awaiting_after_run)
        # Progression is deferred until the player clicks CONTINUE.
        self.assertEqual(self.game.run_number, 0)
        self.assertEqual(self.game.required_score, 1000)
        self.assertEqual(self.game.run_results, [True])
        self.assertEqual(self.game.runs_cleared, 1)

        self.game._continue_run()

        self.assertEqual(self.game.run_number, 1)
        self.assertEqual(self.game.required_score, main.REQUIRED_SCORES[1])
        self.assertFalse(self.game.run_complete)


    def test_a_level_short_of_its_score_is_not_cleared_while_an_enemy_stands(self):
        # A level is won by clearing its enemies and getting every marble home,
        # or by its score reaching the contract's target (see
        # Game.score_beats_target). This run leaves an enemy alive AND its score
        # short of a target set out of reach, so it is lost.
        marble = self._add_marble()
        marble.distance = 100.0
        marble.finished = True
        self.game.run_active = True
        self.game.run_complete = False
        self.game.run_time = 3.0
        self.game.score_chips = 1000000
        self.game.score_mult = 100
        self.game.required_score = 10 ** 18
        # A level that owes a kill it did not get: the foe is still standing and
        # the debt is unpaid (see Game.enemies_owed).
        self.game.level_enemies_required = self.game.enemies_defeated + 1
        self.game.grid[(1, 1)] = main.Enemy(1, 1)
        # With marbles still in the tray this roll would simply be followed by
        # another (see Game._end_roll), so the loss needs the tray empty.
        self._out_of_marbles()

        self.game._handle_block_contacts([])

        self.assertTrue(self.game.run_complete)
        self.assertFalse(self.game.run_cleared)
        self.assertTrue(self.game.awaiting_after_run)
        # A failed level counts as a fail but doesn't advance until CONTINUE.
        self.assertEqual(self.game.run_results, [False])
        self.assertEqual(self.game.failed_runs, 1)

    def test_a_level_clears_once_its_enemies_are_down(self):
        # The other half: with no enemy left standing, a home marble wins the
        # level however modest its score.
        marble = self._add_marble()
        marble.finished = True
        self.game.run_active = True
        self.game.run_complete = False
        self.game.run_time = 3.0
        self.game.score_chips = 1
        self.game.score_mult = 1

        self.game._handle_block_contacts([])

        self.assertTrue(self.game.run_complete)
        self.assertTrue(self.game.run_cleared)
        self.assertEqual(self.game.run_results, [True])
        self.assertEqual(self.game.runs_cleared, 1)
        self.assertEqual(self.game.failed_runs, 0)


    def test_reset_run_clears_run_cleared_flag(self):
        self.game.run_cleared = True
        self.game.run_complete = True
        # Seed a valid start + finish so the run can begin.
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.grid[(5, 5)] = main.Block(5, 5, scorer=main.Scorer.FINISH)

        self.game.reset_run()

        self.assertFalse(self.game.run_cleared)
        self.assertFalse(self.game.run_complete)
        # The target stays on the current run across resets.
        self.assertEqual(self.game.required_score, main.REQUIRED_SCORES[0])


    def test_run_results_are_native_bools_for_json(self):
        # A cleared run's result must be a native Python bool. The total score
        # is built from numpy score factors, so without coercion it leaks a
        # numpy float -> numpy bool into run_results, which then breaks JSON
        # saves ("Object of type bool is not JSON serializable").
        self.game.marble_type = main.MarbleType.PING_PONG  # any type triggers it
        self._complete_run(1000000)
        self.assertEqual(self.game.run_results, [True])
        self.assertIs(type(self.game.run_results[0]), bool)
        self.assertIs(type(self.game.score_total), float)


    def test_required_score_schedule_grows_monotonically(self):
        # The lazily-grown schedule: every run's target DOUBLES the previous
        # one (REQUIRED_SCORES starts as [1] and grows on demand), so the
        # targets keep rising.
        main.REQUIRED_SCORES[:] = [1]
        prev = main.REQUIRED_SCORES[0]
        for run in range(1, main.TOTAL_RUNS):
            expected = prev * 2
            self.assertEqual(main.get_next_required_score(run), expected)
            self.assertGreater(expected, prev)  # targets keep rising
            prev = expected
        # The grown schedule is exactly the doubling series [1, 2, 4, 8, ...].
        self.assertEqual(main.REQUIRED_SCORES,
                         [2 ** i for i in range(main.TOTAL_RUNS)])
        # Asking for an earlier run never re-grows or changes the schedule.
        self.assertEqual(main.get_next_required_score(1), 2)
        main.REQUIRED_SCORES[:] = [1]  # restore for the tests that follow


    def test_three_failed_runs_means_defeat(self):
        # The 3rd lost run ends the game immediately with a defeat game over.
        # (Required scores are set explicitly so each run's outcome is exact.)
        self._complete_run(1000000)  # run 1: clear
        self.game._continue_run()
        self._complete_run(100, cleared=False)  # run 2: fail (1st loss)
        self.game._continue_run()
        self.assertFalse(self.game.game_over)
        self._complete_run(100, cleared=False)  # run 3: fail (2nd loss)
        self.game._continue_run()
        self.assertFalse(self.game.game_over)
        self._complete_run(100, cleared=False)  # run 4: fail (3rd loss)
        self.game._continue_run()
        self.assertTrue(self.game.game_over)
        self.assertFalse(self.game.game_won)
        self.assertFalse(self.game.game_perfect)
        self.assertEqual(self.game.run_number, 4)
        self.assertEqual(self.game.failed_runs, 3)


    def test_perfect_win_when_all_runs_cleared(self):
        for _ in range(main.TOTAL_RUNS):
            self._complete_run(1000000)
            self.game._continue_run()
        self.assertTrue(self.game.game_over)
        self.assertTrue(self.game.game_won)
        self.assertTrue(self.game.game_perfect)
        self.assertEqual(self.game.runs_cleared, main.TOTAL_RUNS)


    def test_game_won_after_22_runs_met_with_two_fails(self):
        # 2 spread-out fails, 22 clears: reaches run 24, clears the boss run,
        # and wins (not perfect). Failing the final run would end in defeat.
        for run in range(main.TOTAL_RUNS):
            if run in (2, 12):
                self._complete_run(100, cleared=False)  # fail
            else:
                self._complete_run(1000000)  # clear
            self.game._continue_run()
        self.assertTrue(self.game.game_over)
        self.assertTrue(self.game.game_won)
        self.assertFalse(self.game.game_perfect)
        self.assertEqual(self.game.runs_cleared, main.REQUIRED_RUNS_TO_WIN)


    def test_reset_game_starts_fresh_game(self):
        # Play a couple runs, then reset.
        self._play_run(0)
        self.game.score_total = 999
        self.game.reset_game()
        self.assertFalse(self.game.game_over)
        self.assertEqual(self.game.run_number, 0)
        self.assertEqual(self.game.round_index, 0)
        self.assertEqual(self.game.run_in_round, 0)
        self.assertEqual(self.game.run_results, [])
        self.assertEqual(self.game.failed_runs, 0)
        self.assertEqual(self.game.required_score, main.REQUIRED_SCORES[0])
        self.assertEqual(self.game.grid, {})


    def test_sounds_helpers_are_safe_without_audio(self):
        # The sound module loads and its helpers never raise, even headless
        # (where the mixer is unavailable and every sound is None).
        import sounds
        sounds.play_coin()
        sounds.play_mech()
        sounds.play_plop()
        self.assertTrue(sounds.COIN is None or sounds.COIN is not None)


    def test_run_start_and_reset_sounds_are_built(self):
        # A run starting and a run being reset each have their own sound.
        import sounds
        if sounds._mixer_ok:
            self.assertIsNotNone(sounds.RUN_START)
            self.assertIsNotNone(sounds.RESET)
        else:  # no audio device: every sound is a silent None
            self.assertIsNone(sounds.RUN_START)
            self.assertIsNone(sounds.RESET)


    def test_component_sound_helpers_route_through_play(self):
        # Every effect and scorer can be played, plus the two run sounds.
        import sounds
        with mock.patch("sounds.play") as play:
            for effect in main.Effect.ORDER:
                sounds.play_effect(effect)
            for scorer in main.Scorer.ORDER:
                sounds.play_scorer(scorer)
            sounds.play_run_start()
            sounds.play_reset()
        self.assertEqual(play.call_count, len(main.Effect.ORDER)
                         + len(main.Scorer.ORDER) + 2)




    def test_zipper_lets_a_marble_through_only_the_open_way(self):
        # Arrow down (a rotated zipper): a dropped marble falls right through.
        open_block = main.Block(5, 5, effect=main.Effect.ZIPPER,
                                scorer=main.Scorer.NONE)
        open_block.angle = 180
        marble = main.Marble(open_block.rect.centerx, open_block.rect.top - 10)
        for _ in range(60):
            marble.physics.update(marble, main.DT, [open_block])
        self.assertGreater(marble.position[1], open_block.rect.bottom)
        # Arrow up (the default): the same drop is caught on top of it.
        shut_block = main.Block(5, 5, effect=main.Effect.ZIPPER,
                                scorer=main.Scorer.NONE)
        marble = main.Marble(shut_block.rect.centerx, shut_block.rect.top - 10)
        for _ in range(120):
            marble.physics.update(marble, main.DT, [shut_block])
        self.assertLess(marble.position[1], shut_block.rect.bottom)


    def test_marbles_collide_with_each_other(self):
        a = self._add_marble((300.0, 300.0))
        b = self._add_marble((310.0, 300.0))  # overlapping (radius 8 each)
        a.velocity = np.array([50.0, 0.0])
        b.velocity = np.array([-50.0, 0.0])
        a.physics.resolve_marble_collisions(self.game.marbles)
        # Pushed apart along the line between their centers...
        self.assertGreater(b.position[0] - a.position[0], 10.0)
        # ...and their normal speeds swapped (an equal-mass elastic hit).
        self.assertLess(a.velocity[0], 0.0)
        self.assertGreater(b.velocity[0], 0.0)


    def test_a_phasing_marble_passes_through_other_marbles(self):
        a = self._add_marble((300.0, 300.0))
        b = self._add_marble((305.0, 300.0))
        a.phase_timer = 0.5
        a.physics.resolve_marble_collisions(self.game.marbles)
        # Still overlapping: a phasing marble is skipped by the marble-vs-marble
        # separation (the phase effect passes through everything).
        self.assertLess(float(np.linalg.norm(b.position - a.position)),
                        a.radius + b.radius)


    @unittest.skipUnless(hasattr(main, "Condition"), CONDITIONS_COMMENTED_OUT)
    def test_plane_plus_mult_scales_proportionally_with_air_time(self):
        # Air Time (Plane) has ratio 0.5, so +Mult pays half the +4 base = +2
        # mult per air second at the end of the run.
        value = main.condition_scorer_card(main.Condition.AIR_TIME,
                                           main.Scorer.MULT_ADD)
        self.assertEqual(main.Card.name(value), "Plane +Mult")
        self.game.cards.append(main.CardItem(value, 40))
        self.game.air_time = 2.0
        self.game.score_mult = 1
        self.game._apply_cards_on_finish()
        self.assertEqual(self.game.score_mult, 1 + 2 * 2.0)


    def test_score_display_rounds_to_nearest_tenth_only(self):
        # Chips/mult/total stay fractional internally; the UI text rounds them
        # to the nearest tenth (whole values stay plain).
        import ui
        self.assertEqual(ui._fmt_tenth(38.5), "38.5")
        self.assertEqual(ui._fmt_tenth(40.0), "40")
        self.assertEqual(ui._fmt_tenth(38.53), "38.5")
        self.assertEqual(ui._fmt_tenth(3), "3")
        self.assertEqual(ui._fmt_tenth(7.0), "7")
        self.assertEqual(ui._fmt_tenth(0.26), "0.3")


    def test_a_scorers_xmult_lands_with_the_touch(self):
        # A scorer pays its xMult where the marble collides with it (see
        # _apply_xmult_now), so a run that touched a Sharp block PLAYS with that
        # factor already in its multiplier — nothing is left for the run to
        # settle.
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.SHARP)
        self.game.run_active = True
        self.game.score_chips = 100
        self.game.score_mult = 1
        block = self.game.grid[(0, 0)]
        factor = block.scorer_amount
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertAlmostEqual(self.game.score_mult, factor)    # already paid
        self.assertEqual(self.game.run_xmult_pending, 1.0)
        playing_total = self.game._compute_total_score()

        self.game.marbles = [marble]
        marble.finished = True
        self.game.required_score = 1
        self.game._handle_block_contacts([])

        self.assertTrue(self.game.run_complete)
        self.assertAlmostEqual(self.game.score_mult, factor)    # untouched
        self.assertEqual(self.game.run_xmult_pending, 1.0)
        # The run scored its factor while it played, so the total it settles on
        # is the one it was already showing.
        self.assertAlmostEqual(self.game.score_total, playing_total)


    def test_the_xmult_bank_resets_with_the_run(self):
        # (START first: reset_run refuses to start a run without one.)
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.upgrades_enabled = False
        _base_chips, base_mult = self._start_run_base()

        block = main.Block(1, 1, scorer=main.Scorer.SHARP)
        self.game.grid[(1, 1)] = block
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertAlmostEqual(self.game.score_mult,
                               base_mult * block.scorer_amount)
        self.game._apply_xmult(2.0)                  # a card banks for the end
        self.assertAlmostEqual(self.game.run_xmult_pending, 2.0)

        self.assertTrue(self.game.reset_run())

        # A restarted run carries nothing over from the one it replaced: not
        # the card xMult still sitting in the bank, and not the factor the
        # replaced run's Sharp block had already paid into its multiplier.
        self.assertEqual(self.game.run_xmult_pending, 1.0)
        self.assertAlmostEqual(self.game.score_mult, base_mult)


    def test_xmult_rewards_always_multiply(self):
        # A CARD's xMult (and every other run-END payoff) goes through
        # _apply_xmult: it BANKS the factor (and returns it, the figure the
        # particle shows) and the run's finish path multiplies the multiplier by
        # the whole banked product once, so a run's card factors compound no
        # matter how many there were. A SCORER's xMult never takes this path —
        # it lands with the touch (see _apply_xmult_now).
        self.game.score_mult = 2

        self.assertEqual(self.game._apply_xmult(1.25), 1.25)

        self.assertAlmostEqual(self.game.score_mult, 2)       # banked, not yet
        self.assertAlmostEqual(self.game.run_xmult_pending, 1.25)
        self.game._flush_run_xmult()
        self.assertAlmostEqual(self.game.score_mult, 2.5)
        self.assertEqual(self.game.run_xmult_pending, 1.0)
        self.assertFalse(hasattr(self.game, "_xmult_primed"))


    @unittest.skipUnless(hasattr(main.Card, "JOKER"), NAMED_CARDS_GONE)
    def test_wrecking_ball_run_gain_commits_when_continuing(self):
        # The gains earned during a run become permanent only after that run.
        self.game.cards.append(main.CardItem(main.Card.WRECKING_BALL, 30))
        self._seat_cards()
        block = main.Block(0, 0, effect=main.Effect.FRAGILE)
        self.game.run_active = True
        self.game._on_fragile_broken(block)
        self.game._on_fragile_broken(block)  # two breaks this run
        self.assertEqual(self.game.wrecking_run_gain[main.Scorer.MULT_ADD], 20)
        self._complete_run(10000)
        self.game._continue_run()
        self.assertEqual(self.game.wrecking_bonus[main.Scorer.MULT_ADD], 20)
        self.assertEqual(self.game.wrecking_run_gain[main.Scorer.MULT_ADD], 0)


    @unittest.skipUnless(hasattr(main.Card, "JOKER"), NAMED_CARDS_GONE)
    def test_plane_air_time_accumulates_while_marble_airborne(self):
        # A marble with nothing under it stays airborne, so air time grows.
        self.game.cards.append(main.CardItem(main.Card.PLANE, 25))
        self.game.marbles = [main.Marble(360, 120)]
        self.game.run_active = True
        for _ in range(30):
            self.game.update()
        self.assertGreater(self.game.air_time, 0.2)  # ~0.5s of air time


    @unittest.skipUnless(hasattr(main.Card, "JOKER"), NAMED_CARDS_GONE)
    def test_plane_air_time_stays_zero_while_marble_rests(self):
        # A marble resting on a floor block is in contact, so no air time.
        self.game.cards.append(main.CardItem(main.Card.PLANE, 25))
        floor = main.Block(5, 8)
        self.game.grid[(5, 8)] = floor
        marble = main.Marble(floor.rect.centerx, floor.rect.top - main.MARBLE_RADIUS - 1)
        self.game.marbles = [marble]
        self.game.run_active = True
        for _ in range(20):
            self.game.update()
        self.assertLess(self.game.air_time, 0.2)


    def test_black_hole_time_accumulates_while_marble_pulled(self):
        # A marble inside a black hole's range accumulates pull time each frame.
        block = main.Block(5, 5, shape=main.Shape.NONE, effect=main.Effect.BLACK_HOLE)
        self.game.grid[(5, 5)] = block
        marble = main.Marble(block.rect.centerx, block.rect.centery + 60)
        self.game.marbles.append(marble)
        self.game.run_active = True
        self.game.black_hole_time = 0.0
        for _ in range(30):
            self.game.update()
        self.assertGreater(self.game.black_hole_time, 0)


    def test_the_run_records_the_board_units_a_marble_has_been_in(self):
        # Every frame a marble plays, the board unit its body is in is recorded
        # once (the Explorer card's ledger, and the salmon trail it paints — see
        # ui.draw_board). It is a set, so time spent in a unit counts once.
        self.game.visited_cells = set()
        marble = self._add_marble(
            position=(main.MARBLE_BOX_COORDS[0] + 20, main.MARBLE_BOX_COORDS[1] + 20))
        self.game.run_active = True
        self.game.update()
        self.assertIn((0, 0), self.game.visited_cells)
        # It fell clear of that unit in half a second, so more units were
        # recorded — and every one of them is a real board unit.
        for _ in range(29):
            self.game.update()
        self.assertGreater(len(self.game.visited_cells), 1)
        for gx, gy in self.game.visited_cells:
            self.assertTrue(0 <= gx < main.GRID_WIDTH)
            self.assertTrue(0 <= gy < main.GRID_HEIGHT)
        # The unit the marble is in right now is always among them.
        cx = int((marble.position[0] - main.MARBLE_BOX_COORDS[0]) // main.GRID_SIZE)
        cy = int((marble.position[1] - main.MARBLE_BOX_COORDS[1]) // main.GRID_SIZE)
        self.assertIn((cx, cy), self.game.visited_cells)


    def test_visited_units_follow_the_marble_across_every_square(self):
        marble = self._add_marble(
            position=(main.MARBLE_BOX_COORDS[0] + 20, main.MARBLE_BOX_COORDS[1] + 20))
        self.game._note_visited_cell(marble)
        self.assertEqual(self.game.visited_cells, {(0, 0)})
        # The board is infinitely large, so a unit past the window's left edge
        # is a real unit: a marble hanging over the edge records both the unit
        # its body is still in and the one it has just reached.
        marble.position = np.array(
            [main.MARBLE_BOX_COORDS[0] - 5.0, main.MARBLE_BOX_COORDS[1] + 20.0])
        self.game._note_visited_cell(marble)
        self.assertEqual(self.game.visited_cells, {(0, 0), (-1, 0)})
        # However far it is flung, the units it reaches into are recorded.
        marble.position = np.array(
            [main.MARBLE_BOX_COORDS[0] - 3 * main.GRID_SIZE + 20.0,
             main.MARBLE_BOX_COORDS[1] + 20.0])
        self.game._note_visited_cell(marble)
        self.assertIn((-3, 0), self.game.visited_cells)

    def test_visited_units_are_every_unit_the_marble_reaches_into(self):
        # The rule is the user's "any point of the marble inside any point of the
        # unit" (see Game._marble_overlaps_cell), not the unit the marble's
        # CENTRE sits in: a marble rolled onto the boundary between two columns
        # has been in both of them.
        self.game.visited_cells = set()
        boundary = main.MARBLE_BOX_COORDS[0] + main.GRID_SIZE
        marble = self._add_marble((boundary, main.MARBLE_BOX_COORDS[1] + 20))
        self.game._note_visited_cell(marble)
        self.assertEqual(self.game.visited_cells, {(0, 0), (1, 0)})
        # A marble resting exactly one radius clear of a column is NOT in it: it
        # touches the boundary, it does not overlap the column.
        marble.position = np.array(
            [boundary + main.MARBLE_RADIUS, main.MARBLE_BOX_COORDS[1] + 20.0])
        self.game.visited_cells = set()
        self.game._note_visited_cell(marble)
        self.assertEqual(self.game.visited_cells, {(1, 0)})
        # The map is the ROLL's, so a new roll starts with a clean one (user
        # request: "a board unit that no marble has been in for that roll").
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.assertTrue(self.game.reset_run())
        self.assertEqual(self.game.visited_cells, set())

    def test_the_visited_map_starts_over_every_roll(self):
        # User request: "Make the 'explorer' card give +0.2 mult when any marble
        # visits a board unit that no marble has been in for that roll, where 0.2
        # is a magnitude." The roll is the boundary, so the map is forgotten when
        # the next marble is launched — not only when a new level starts.
        self.game.grid[(5, 1)] = main.Block(5, 1, scorer=main.Scorer.START)
        self.game.grid[(5, 9)] = main.Block(5, 9, scorer=main.Scorer.FINISH)
        self.assertTrue(self.game.start_roll())
        self.game.visited_cells = {(0, 0), (1, 1)}
        for marble in self.game.marbles:
            marble.finished = True
        self.game._handle_block_contacts([])

        self.assertTrue(self.game.start_roll())

        self.assertEqual(self.game.visited_cells, set())

        # ...and an R restart of the roll is the same roll beginning again.
        self.game.visited_cells = {(2, 2)}
        self.assertTrue(self.game.reset_roll())
        self.assertEqual(self.game.visited_cells, set())


class ExplorerCardTests(GameTestCase):
    """The Explorer card: +0.2 mult per board unit the ROLL reaches first.

    User request: "Make the 'explorer' card give +0.2 mult when any marble
    visits a board unit that no marble has been in for that roll, where 0.2 is a
    magnitude."
    """

    def _own_explorer(self):
        card = main.CardItem(main.Card.EXPLORER,
                             main.Card.PRICES[main.Card.EXPLORER])
        self.game.cards.append(card)
        self._seat_cards()
        return card

    def _marble_at(self, gx, gy):
        """A marble whose body is inside one board unit only."""
        marble = main.Marble(main.MARBLE_BOX_COORDS[0] + gx * main.GRID_SIZE + 20,
                             main.MARBLE_BOX_COORDS[1] + gy * main.GRID_SIZE + 20)
        return marble

    def test_it_pays_point_two_mult_a_new_unit(self):
        self._own_explorer()
        self.game.score_mult = 1
        marble = self._marble_at(0, 0)

        self.game._note_visited_cell(marble)

        self.assertAlmostEqual(self.game.score_mult,
                               1 + main.MAGNITUDES.EXPLORER_MULT)
        self.assertEqual(self.game.visited_cells, {(0, 0)})
        # The payoff pops at the unit it was earned in, so the player sees it.
        self.assertEqual(len(self.game.score_particles), 1)

    def test_a_unit_already_visited_pays_nothing_more(self):
        self._own_explorer()
        self.game.score_mult = 1
        marble = self._marble_at(0, 0)
        self.game._note_visited_cell(marble)

        # Sitting there for many frames, and coming back to it, is all the same
        # unit: one payment.
        for _ in range(10):
            self.game._note_visited_cell(marble)

        self.assertAlmostEqual(self.game.score_mult,
                               1 + main.MAGNITUDES.EXPLORER_MULT)

    def test_any_marble_counts_and_only_new_units_pay(self):
        # "any marble": the map is shared by the roll, so a second marble
        # entering a unit the first one already covered pays nothing, while a
        # unit neither had reached pays once.
        self._own_explorer()
        self.game.score_mult = 1
        first = self._marble_at(0, 0)
        second = self._marble_at(3, 2)

        self.game._note_visited_cell(first)
        self.game._note_visited_cell(second)

        self.assertAlmostEqual(self.game.score_mult,
                               1 + 2 * main.MAGNITUDES.EXPLORER_MULT)
        # The second marble stepping into the first one's unit is not new.
        second.position = first.position.copy()
        self.game._note_visited_cell(second)
        self.assertAlmostEqual(self.game.score_mult,
                               1 + 2 * main.MAGNITUDES.EXPLORER_MULT)

    def test_without_the_card_the_units_are_still_mapped_but_pay_nothing(self):
        self.game.score_mult = 1

        self.game._note_visited_cell(self._marble_at(0, 0))

        self.assertEqual(self.game.visited_cells, {(0, 0)})
        self.assertAlmostEqual(self.game.score_mult, 1.0)
        self.assertEqual(self.game.score_particles, [])

    def test_a_cut_card_pays_nothing(self):
        # The Card cutter disables a card, and a disabled card does nothing —
        # the same rule ui.draw_board follows when it decides whether to paint
        # the trail (see _has_card).
        card = self._own_explorer()
        self.game.disabled_card = card
        self.game.score_mult = 1

        self.game._note_visited_cell(self._marble_at(0, 0))

        self.assertAlmostEqual(self.game.score_mult, 1.0)


    def test_marble_leaves_trail_while_moving(self):
        # A moving marble drops shrinking trail dots behind it.
        game = main.Game()
        game.title_screen = False
        game.run_active = True
        marble = main.Marble(500, 200)
        marble.velocity = np.array([200.0, 0.0])
        game.marbles.append(marble)
        for _ in range(30):
            game.update()
        self.assertGreater(len(game.trail_particles), 0)


    def test_trails_clear_on_new_run(self):
        self.game.trail_particles.append(
            main.TrailParticle(100, 100, 4.0, main.MARBLE_COLOR))
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.reset_run(False)
        self.assertEqual(self.game.trail_particles, [])


    # --- Difficulty (chosen when a new save begins) -------------------------

    def test_difficulty_levels_are_defined(self):
        # Five levels, each naming itself and spelling its rules out, plus the
        # three knobs the game reads: how many of a round's runs play a trial,
        # how many trials a run plays at once, and the factor the required score
        # grows by each run.
        self.assertEqual(main.Difficulty.ORDER, [1, 2, 3, 4, 5])
        for level in main.Difficulty.ORDER:
            with self.subTest(difficulty=level):
                self.assertTrue(main.Difficulty.name(level))
                self.assertTrue(main.Difficulty.description(level))
                self.assertGreaterEqual(main.Difficulty.trials_per_round(level), 1)
                self.assertLessEqual(main.Difficulty.trials_per_round(level),
                                     main.RUNS_PER_ROUND)
                self.assertGreater(main.Difficulty.score_growth(level), 1.0)
        # The ladder the levels describe: 1.6x targets only on level 1, and a
        # trial on the round's last run for 1-2, its last two for 3, and every
        # run for 4 and 5. Difficulty 5 is the one that plays TWO trials at once
        # (user request: "add a difficulty, difficulty 5, which has 2 trials per
        # level"), every other level one (or none, on a clean run).
        self.assertAlmostEqual(main.Difficulty.score_growth(1), 1.6)
        self.assertEqual([main.Difficulty.score_growth(level) for level in (2, 3, 4, 5)],
                         [2.0, 2.0, 2.0, 2.0])
        self.assertEqual([main.Difficulty.trials_per_round(level)
                          for level in (1, 2, 3, 4, 5)], [1, 1, 2, 3, 3])
        self.assertEqual([main.Difficulty.trials_per_run(level)
                          for level in (1, 2, 3, 4, 5)], [1, 1, 1, 1, 2])
        # A save with no difficulty of its own (an old save, a fresh game) is
        # the game's original balance: a trial for every run, doubling targets.
        self.assertEqual(main.DEFAULT_DIFFICULTY, main.Difficulty.LEVEL_4)


    def test_the_difficulty_sets_how_fast_the_target_grows(self):
        # Difficulty 1 asks 1.6x the last run's target, rounded down but never
        # less than one more than the last (so it can't stall at 1); the other
        # levels double it.
        try:
            main.REQUIRED_SCORES[:] = [1]
            gentle = [main.get_next_required_score(run, 1.6) for run in range(6)]
            main.REQUIRED_SCORES[:] = [1]
            doubled = [main.get_next_required_score(run, 2.0) for run in range(5)]
            # ...and a caller with no difficulty to hand still gets the 2x the
            # rest of the game assumes.
            main.REQUIRED_SCORES[:] = [1]
            default = [main.get_next_required_score(run) for run in range(4)]
        finally:
            main.REQUIRED_SCORES[:] = [1]  # the tests that follow expect this

        self.assertEqual(gentle, [1, 2, 3, 4, 6, 9])
        self.assertEqual(doubled, [1, 2, 4, 8, 16])
        self.assertEqual(default, [1, 2, 4, 8])


    def test_the_difficulty_is_saved(self):
        # The save carries the difficulty (the rules the save plays by), so a
        # loaded game keeps them.
        self.game.difficulty = main.Difficulty.LEVEL_3
        self.game.current_trial = main.Trial.SPEEDRUN

        data = save_system._save_data(self.game)

        self.assertEqual(data["difficulty"], main.Difficulty.LEVEL_3)
        fresh = main.Game()
        save_system._load_save_data(fresh, data, 1)
        self.assertEqual(fresh.difficulty, main.Difficulty.LEVEL_3)
        self.assertEqual(fresh.current_trial, main.Trial.SPEEDRUN)
        # ...and the rules that level stands for are the loaded game's own.
        self.assertEqual(fresh.trials_per_round,
                         main.Difficulty.trials_per_round(main.Difficulty.LEVEL_3))
        self.assertEqual(fresh.score_growth,
                         main.Difficulty.score_growth(main.Difficulty.LEVEL_3))

        # A save written before the difficulty existed reads as the default
        # level (the game's original balance).
        legacy = dict(data)
        legacy.pop("difficulty")
        old = main.Game()
        save_system._load_save_data(old, legacy, 1)
        self.assertEqual(old.difficulty, main.DEFAULT_DIFFICULTY)
        self.assertEqual(old.trials_per_round, main.RUNS_PER_ROUND)


    def test_long_run_doubles_ideal_time(self):
        # With Long run the full-credit window lasts twice as long, so a run at
        # double the normal ideal time still earns the whole time contribution
        # where a normal run has already started to pay for its length.
        self.game.run_time = main.TIME_IDEAL * 2
        normal, _, _, _ = self.game._score_factors()
        self.game.trials_enabled = True
        self.game.current_trial = main.Trial.LONG_RUN
        peak, _, _, _ = self.game._score_factors()
        self.assertEqual(peak, 1.0)
        self.assertGreater(peak, normal)
        # Past the doubled window it pays for its length too, just more slowly.
        self.game.run_time = main.TIME_IDEAL * 3
        long_off_peak, _, _, _ = self.game._score_factors()
        self.assertLess(long_off_peak, peak)
        self.assertGreater(long_off_peak, 0.5)


    def test_repeats_only_counts_types_only_once_touched_twice(self):
        # Under Repeats only, a type contributes to the uniqueness score only
        # after two distinct fresh touches (each qualifying type counts once).
        self.game.trials_enabled = True
        self.game.current_trial = main.Trial.REPEATS_ONLY
        block = main.Block(0, 0, shape=main.Shape.SLOPE, effect=main.Effect.BOUNCY,
                           scorer=main.Scorer.CHIPS_ADD, scorer_amount=10)
        # One fresh touch: nothing qualifies yet.
        self.game._count_fresh_touch(block)
        _, _, _, unique = self.game._score_factors()
        self.assertEqual(unique, 0)
        # A second fresh touch of the same block type qualifies all three types.
        self.game._count_fresh_touch(block)
        _, _, _, unique = self.game._score_factors()
        self.assertEqual(unique, 3)


    def test_empty_pockets_skips_only_score_based_cash(self):
        # Empty pockets drops the score-ratio part of the end-of-run cash, but
        # the flat $20, interest, and Cash-card payouts still land.
        self.game.trials_enabled = True
        self.game.current_trial = main.Trial.EMPTY_POCKETS
        self.game.cash = 50
        self.game.score_total = 100
        self.game.required_score = 10
        self.game.card_cash_run_gain = 7
        self.game._award_cash()
        # 0 (score-ratio skipped) + 20 + 50//10 + 7
        self.assertEqual(self.game.last_run_cash_gained, 20 + 5 + 7)
        self.assertEqual(self.game.cash, 50 + 20 + 5 + 7)
        # Without the trial the score-based bonus is included.
        other = main.Game()
        other.trials_enabled = False
        other.cash = 50
        other.score_total = 100
        other.required_score = 10
        other.card_cash_run_gain = 7
        other._award_cash()
        expected_gain = int(main.CASH_SCALE * (np.log(100) - np.log(10))) + 20 + 5 + 7
        self.assertEqual(other.cash, 50 + expected_gain)






    def test_continue_advances_to_next_run(self):
        self._complete_run(10000)
        self.assertTrue(self.game.awaiting_after_run)

        self.game._continue_run()  # the player CONTINUEs to the next run

        self.assertEqual(self.game.run_number, 1)
        self.assertEqual(self.game.required_score, main.REQUIRED_SCORES[1])
        self.assertFalse(self.game.awaiting_after_run)
        self.assertFalse(self.game.run_complete)


    def test_touched_types_recorded_from_contacts(self):
        b1 = main.Block(0, 0, shape=main.Shape.SLOPE, effect=main.Effect.BOUNCY,
                        scorer=main.Scorer.CHIPS_ADD, scorer_amount=10)
        b2 = main.Block(1, 0, shape=main.Shape.RECT, effect=main.Effect.NONE,
                        scorer=main.Scorer.MULT_ADD, scorer_amount=2)
        marble = self._add_marble()
        marble.collisions_this_tick = [b1, b2]
        self.game.run_active = True

        self.game._handle_block_contacts([b1, b2])

        # Plain/basic parts are excluded from uniqueness: RECT shapes, the NONE
        # effect, and START/FINISH scorers do not count.
        self.assertEqual(self.game.touched_shapes, {main.Shape.SLOPE})
        self.assertEqual(self.game.touched_effects, {main.Effect.BOUNCY})
        self.assertEqual(self.game.touched_scorers, {main.Scorer.CHIPS_ADD, main.Scorer.MULT_ADD})


    def test_award_cash_is_log_difference_of_score_to_required(self):
        self.game.cash = 0
        self.game.score_total = 100
        self.game.required_score = 10

        self.game._award_cash()

        expected = int(main.CASH_SCALE * (np.log(100) - np.log(10))) + 20
        self.assertAlmostEqual(self.game.cash, expected)
        self.assertAlmostEqual(self.game.last_run_cash_gained, expected)


    def test_award_cash_never_logs_zero_score(self):
        # A score_total of 0 (run not yet scored) clamps to 1 so no -inf; only
        # the flat +20 bonus is awarded.
        self.game.cash = 0
        self.game.score_total = 0
        self.game.required_score = 4

        self.game._award_cash()

        self.assertAlmostEqual(self.game.cash, 20.0)
        self.assertAlmostEqual(self.game.last_run_cash_gained, 20.0)


    def test_completed_run_awards_log_difference_cash(self):
        self.game.cash = 0
        b1 = main.Block(0, 0, shape=main.Shape.SLOPE, effect=main.Effect.BOUNCY,
                        scorer=main.Scorer.CHIPS_ADD, scorer_amount=10)
        marble = self._add_marble()
        marble.collisions_this_tick = [b1]
        marble.finished = True
        self.game.run_active = True
        self.game.run_complete = False
        self.game.score_chips = 1000
        self.game.score_mult = 2
        self.game.run_time = main.TIME_IDEAL
        self.game.required_score = 2

        self.game._handle_block_contacts([b1])

        self.assertTrue(self.game.run_cleared)
        # Cash is awarded as a whole number (int) plus a flat 20 bonus; the
        # required score clamps to a minimum of 2.
        expected = int(main.CASH_SCALE * (np.log(self.game.score_total) - np.log(2))) + 20
        self.assertAlmostEqual(self.game.last_run_cash_gained, expected)
        self.assertAlmostEqual(self.game.cash, expected)


    def test_touched_types_reset_each_run(self):
        self.game.touched_shapes = {main.Shape.RECT}
        self.game.touched_effects = {main.Effect.BOUNCY}
        self.game.touched_scorers = {main.Scorer.CHIPS_ADD}
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)

        self.assertTrue(self.game.reset_run())

        # The type bonus counts only the types touched THIS run.
        self.assertEqual(self.game.touched_shapes, set())
        self.assertEqual(self.game.touched_effects, set())
        self.assertEqual(self.game.touched_scorers, set())


    def test_touched_types_reset_on_new_game(self):
        self.game.touched_shapes = {main.Shape.RECT}
        self.game.touched_effects = {main.Effect.BOUNCY}
        self.game.touched_scorers = {main.Scorer.CHIPS_ADD}

        self.game.reset_game()

        self.assertEqual(self.game.touched_shapes, set())
        self.assertEqual(self.game.touched_effects, set())
        self.assertEqual(self.game.touched_scorers, set())


    def test_continue_after_final_run_ends_game(self):
        for _ in range(main.TOTAL_RUNS - 1):
            self._complete_run(1000000)
            self.game._continue_run()
        self.assertFalse(self.game.game_over)
        self.assertEqual(self.game.run_number, main.TOTAL_RUNS - 1)

        self._complete_run(1000000)  # 24th run clears and CONTINUEs
        self.game._continue_run()

        self.assertTrue(self.game.game_over)
        self.assertTrue(self.game.game_won)
        self.assertTrue(self.game.game_perfect)


    # --- Magnitudes: every scaleable value rolls around its average -------

    def test_magnitude_step_is_a_tenth_of_the_average(self):
        # A step is EXACTLY 10% of the average, never rounded to a whole number
        # (rounding 0.4 up to a whole 1 would stretch a +Mult scorer's spread
        # to 12 instead of 7.2).
        self.assertEqual(main.magnitude_step(30), 3)
        self.assertEqual(main.magnitude_step(1500), 150)
        self.assertEqual(main.magnitude_step(20000), 2000)
        self.assertEqual(main.magnitude_step(120), 12)
        self.assertEqual(main.magnitude_step(4), 0.4)    # not a whole 1
        self.assertEqual(main.magnitude_step(15), 1.5)   # not 2
        self.assertEqual(main.magnitude_step(8), 0.8)
        self.assertEqual(main.magnitude_step(2), 0.2)
        self.assertAlmostEqual(main.magnitude_step(1.5), 0.15)
        self.assertAlmostEqual(main.magnitude_step(0.75), 0.075)
        self.assertAlmostEqual(main.magnitude_step(0.4), 0.04)
        self.assertEqual(main.magnitude_step(0), 0)      # no average, no magnitude


    def test_magnitude_precision_is_scale_free(self):
        # A rolled value is written with the decimals a deviation of its size
        # can mean — two past the average's own scale — so a 0.01-average
        # Voyager keeps its 0.00919 as exactly as a 30-chip scorer keeps 28.26,
        # and no arithmetic dust ever reaches a price, a description or a save.
        self.assertEqual(main.magnitude_precision(30), 2)
        self.assertEqual(main.magnitude_precision(1500), 0)
        self.assertEqual(main.magnitude_precision(4), 3)
        self.assertEqual(main.magnitude_precision(0.75), 4)
        self.assertEqual(main.magnitude_precision(0.01), 5)
        self.assertEqual(main.magnitude_precision(0), 0)
        for scorer in (main.Scorer.CHIPS_ADD, main.Scorer.MULT_ADD,
                       main.Scorer.VOYAGER, main.Scorer.DRILL):
            average = main.Scorer.DEFAULT_AMOUNT[scorer]
            precision = main.magnitude_precision(average)
            for _ in range(50):
                amount = main.roll_scorer_amount(scorer)
                self.assertEqual(amount, round(amount, precision),
                                 main.Scorer.name(scorer))
                # The deviation token beside a magnitude is that same rounded
                # difference, so the two always add up on screen.
                token = components.magnitude_deviation(average, amount)
                if not token:
                    continue
                shown = float(token.strip(" ()").replace("+", ""))
                self.assertEqual(shown, round(amount - average, precision))


    def test_rolled_magnitudes_are_continuous(self):
        # A roll is the average plus a CONTINUOUS deviation, so a magnitude is
        # not confined to whole 10% steps: a whole-average scorer rolls onto
        # fractional amounts too, and a value a roll can land on is not one of
        # a handful of fixed points.
        for scorer in (main.Scorer.MULT_ADD, main.Scorer.SUMMIT,
                       main.Scorer.AIRBALL, main.Scorer.DRILL):
            average = main.Scorer.DEFAULT_AMOUNT[scorer]
            rolls = [main.roll_scorer_amount(scorer) for _ in range(200)]
            fractional = [r for r in rolls if not float(r).is_integer()]
            self.assertTrue(fractional, main.Scorer.name(scorer))
            for amount in rolls:
                # Free of arithmetic noise, and finite: a roll may land
                # anywhere at all now (see test_rolls_are_uncapped_and_signed).
                self.assertEqual(amount, round(amount, 9))
                self.assertTrue(math.isfinite(amount))
        # A whole average with a whole step is no longer pinned to whole values
        # (and far more than the 17 values the stepped roll could produce).
        chips = [main.roll_scorer_amount(main.Scorer.CHIPS_ADD) for _ in range(200)]
        self.assertTrue(any(not float(c).is_integer() for c in chips))
        self.assertGreater(len(set(chips)), 100)


    def test_magnitudes_have_no_floor_and_may_roll_negative(self):
        # User request: "remove the cap on magnitudes and allow them to be
        # negative." There is no floor to catch a bad roll any more: the
        # deviation is a Cauchy draw over the whole real line, so about 6.3% of
        # them come out below zero — including a multiplier, which used to be
        # held at 1 and is now allowed under it.
        for scorer in (main.Scorer.CHIPS_ADD, main.Scorer.MULT_ADD,
                       main.Scorer.MULT_MUL, main.Scorer.SHARP,
                       main.Scorer.SATANIC, main.Scorer.VOYAGER):
            with self.subTest(scorer=main.Scorer.name(scorer)):
                rolls = [main.roll_scorer_amount(scorer) for _ in range(4000)]
                self.assertTrue(any(r < 0 for r in rolls),
                                "no roll came out negative")
        # ...and an effect's strength rolls the same way.
        pistons = [main.roll_effect_magnitude(main.Effect.PISTON)
                   for _ in range(4000)]
        self.assertTrue(any(p < 0 for p in pistons))
        # The floor is gone from the catalogue too: a magnitude has no lowest
        # value to ask for.
        for name in ("magnitude_floor", "scorer_magnitude_floor",
                     "effect_magnitude_floor"):
            self.assertFalse(hasattr(main, name), name)


    def test_rolls_are_uncapped_and_signed(self):
        # User request: "remove the cap on magnitudes and allow them to be
        # negative." A magnitude is no longer held inside +/- 80% of its
        # average: the draw is uncapped, so a roll can be far above it and —
        # 6.3% of the time — below zero. What survives is the ROUNDING: a
        # magnitude is still written at the precision a number of its size can
        # mean (see magnitude_precision).
        scorers = [main.Scorer.CHIPS_ADD, main.Scorer.MULT_ADD, main.Scorer.MULT_MUL,
                   main.Scorer.SHARP, main.Scorer.SUMMIT, main.Scorer.COLOSSUS,
                   main.Scorer.PARTS, main.Scorer.SATANIC]
        for scorer in scorers:
            with self.subTest(scorer=main.Scorer.name(scorer)):
                average = main.Scorer.DEFAULT_AMOUNT[scorer]
                precision = main.magnitude_precision(average)
                step = main.magnitude_step(average)
                amounts = [main.roll_scorer_amount(scorer) for _ in range(500)]
                for amount in amounts:
                    self.assertEqual(amount, round(amount, precision))
                    self.assertTrue(math.isfinite(amount))
                # ...and the old +/- 80% cap is really gone: a sample this size
                # certainly holds a roll past it.
                self.assertTrue(any(abs(a - average)
                                    > step * main.MAGNITUDE_MAX_STEPS
                                    for a in amounts),
                                main.Scorer.name(scorer))
                # The deviations are continuous: they do not snap to whole
                # steps of 10%.
                off_step = [(a - average) / step for a in amounts
                            if abs((a - average) / step
                                   - round((a - average) / step)) > 1e-6]
                self.assertTrue(off_step, main.Scorer.name(scorer))
        # A scorer with no magnitude is left exactly alone.
        for scorer in (main.Scorer.NONE, main.Scorer.START, main.Scorer.LUCKY):
            self.assertEqual(main.roll_scorer_amount(scorer), 0)
        # An on/off effect has nothing to roll.
        self.assertEqual(main.roll_effect_magnitude(main.Effect.FRAGILE), 0)
        self.assertEqual(main.roll_effect_amounts([main.Effect.FRAGILE]), {})
        # A PRICE keeps the cap magnitudes lost: it is not a magnitude, and it
        # can never be negative (see rolling.roll_price).
        prices = [main.rolling.roll_price(20) for _ in range(2000)]
        self.assertGreaterEqual(min(prices), 1)
        self.assertLessEqual(max(prices), 36)


    def test_rolls_follow_the_inverse_square_distribution(self):
        # The deviation is continuous with density proportional to
        # 1/(x^2 + MAGNITUDE_SPREAD) over the WHOLE real line (user request:
        # "remove the cap on magnitudes and allow them to be negative"): a roll
        # lands right on the average about 0.16 of the time, one step off about
        # 0.15, two steps off about 0.10. The shape is an untruncated Cauchy
        # distribution, so the chance of landing in the step-wide bucket around
        # x is the SCALED arc tangent swept across it, over the whole range —
        # this asserts the spread really is the one in the density, which is the
        # dial on how wild rolls get. Sampled generously so the tolerance never
        # flakes.
        self.assertEqual(components.MAGNITUDE_SPREAD, 4)
        self.assertAlmostEqual(main.MAGNITUDE_SCALE, math.sqrt(components.MAGNITUDE_SPREAD))
        samples = 30000
        average, step = 30, 3
        counts = {}
        for _ in range(samples):
            x = (main.roll_magnitude(average) - average) / step
            # Half-up bucketing: a deviation that lands exactly on a boundary
            # counts as the upper bucket, as the density integral does.
            bucket = math.floor(x + 0.5)
            counts[bucket] = counts.get(bucket, 0) + 1
        total = sum(counts.values())
        span = math.pi      # uncapped: the angle runs the whole way round
        scale = main.MAGNITUDE_SCALE

        def density_mass(x):
            return (math.atan((x + 0.5) / scale)
                    - math.atan((x - 0.5) / scale)) / span

        for x in (0, 1, -1, 2, -2, 3, 4):
            self.assertAlmostEqual(counts.get(x, 0) / total, density_mass(x),
                                   delta=0.015)
        # The shape of the curve: nearer the average is always likelier.
        self.assertGreater(counts[0], counts[1])
        self.assertGreater(counts[1], counts[2])
        self.assertAlmostEqual(counts[1] / counts[2],
                               (2 ** 2 + components.MAGNITUDE_SPREAD)
                               / (1 ** 2 + components.MAGNITUDE_SPREAD), delta=0.2)
        # The rolls are continuous, not a 17-point grid of whole steps.
        deviations = [round((main.roll_magnitude(average) - average) / step, 3)
                      for _ in range(2000)]
        self.assertTrue(any(d != round(d) for d in deviations))
        self.assertGreater(len(set(deviations)), 200)
        # ...and nothing stays inside the old cap: some roll lands past it.
        self.assertTrue(any(abs(d) > main.MAGNITUDE_MAX_STEPS
                            for d in deviations))
        # About 1 roll in 16 comes out below zero: 1/2 - atan(10 / scale) / pi.
        chance_negative = 0.5 - math.atan(10 / scale) / math.pi
        self.assertAlmostEqual(chance_negative * 100, 6.28, places=1)
        negatives = sum(1 for d in deviations
                        if average + d * step < 0)
        self.assertLessEqual(abs(negatives / len(deviations) - chance_negative), 0.03)


    def test_an_old_save_without_magnitudes_reads_the_averages(self):
        # A save made before magnitudes existed has no effect_amounts key: its
        # blocks come back at the averages (exactly what they used to be).
        data = {"kind": "block", "placed": True, "x": 1, "y": 1,
                "shape": main.Shape.RECT, "effects": [main.Effect.PISTON],
                "scorer": main.Scorer.CHIPS_ADD, "scorer_amount": 30}
        block = save_system._deserialize_item(data)
        self.assertEqual(block.effect_amounts, {})
        self.assertEqual(block.effect_magnitude(main.Effect.PISTON), 1500)
        item = save_system._deserialize_item(
            {"kind": "block", "placed": False, "col": 0, "row": 0,
             "shape": main.Shape.RECT, "effects": [main.Effect.BOUNCY],
             "scorer": main.Scorer.CHIPS_ADD, "scorer_amount": 30, "price": 10})
        self.assertEqual(item.effect_magnitude(main.Effect.BOUNCY), 100)
