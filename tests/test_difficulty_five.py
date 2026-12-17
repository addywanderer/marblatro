"""Difficulty 5: every run plays TWO trials at once.

User request: "add a difficulty, difficulty 5, which has 2 trials per level. For
their backgrounds, combine the background of each one such that the tile's
background color is the average of the two trials, and each trial's shapes are
included in the new background so that the player can see each of the individual
shapes and be able to tell which trials the new background tile originated
from."

A run's second trial lives beside the first (see Game.active_trials), both of
them rule the run (see Game._has_trial / _apply_trial) and the screen wears one
merged tile (see ui._build_combined_tile).
"""

from tests.game_test_case import *  # noqa: F401,F403


class TwoTrialRunTests(GameTestCase):
    """A difficulty-5 run is played under two trials instead of one."""

    def setUp(self):
        super().setUp()
        self.game.title_screen = False
        self.game.trials_enabled = True
        self.game.difficulty = main.Difficulty.LEVEL_5

    def _pair(self, first, second):
        """Play this run under exactly these two trials."""
        self.game.current_trial = first
        self.game.second_trial = second
        self.game.trial_decision = None

    def test_a_difficulty_five_run_draws_two_different_trials(self):
        for _ in range(20):
            self.game._choose_trial(0)
            self.assertIsNotNone(self.game.current_trial)
            self.assertIsNotNone(self.game.second_trial)
            self.assertNotEqual(self.game.current_trial,
                                self.game.second_trial)
            self.assertEqual(self.game.active_trials,
                             (self.game.current_trial, self.game.second_trial))

    def test_every_lower_difficulty_plays_one_trial_a_run(self):
        for level in (1, 2, 3, 4):
            with self.subTest(difficulty=level):
                self.game.difficulty = level
                self.assertEqual(self.game.trials_per_run, 1)
                self.game._choose_trial(main.RUNS_PER_ROUND - 1)
                self.assertIsNone(self.game.second_trial)

    def test_both_trials_rule_the_run(self):
        # Hands tied debuffs cells and Crumbling makes cells fragile: a run
        # playing both gets both marks, not just the first trial's.
        for x in range(4):
            self.game.grid[(x, 0)] = main.Block(x, 0, scorer=main.Scorer.QUICK)
        self._pair(main.Trial.HANDS_TIED, main.Trial.CRUMBLING)

        self.game._apply_trial()

        self.assertTrue(self.game.trial_debuffed_blocks,
                        "the first trial did not apply")
        self.assertTrue(self.game.trial_fragile_blocks,
                        "the second trial did not apply")
        # Both picks are decided once and kept apart in the trial decision.
        self.assertEqual(sorted(self.game.trial_decision),
                         ["cells", "second", "trial"])
        self.assertEqual(self.game.trial_decision["second"]["trial"],
                         main.Trial.CRUMBLING)

    def test_the_second_trials_card_cut_is_the_disabled_card(self):
        card = main.CardItem(main.Card.JOKER, 24)
        self.game.cards.append(card)
        self.game._on_item_gained(card)
        self._pair(main.Trial.MARBLE_WEIGHT, main.Trial.CARD_CUTTER)

        self.game._apply_trial()

        self.assertEqual(self.game.disabled_card, card)
        self.assertNotEqual(self.game.trial_marble_weight, 1.0)

    def test_has_trial_sees_either_of_them(self):
        self._pair(main.Trial.REPEATS_ONLY, main.Trial.SKY_HIGH)

        self.assertTrue(self.game._has_trial(main.Trial.REPEATS_ONLY))
        self.assertTrue(self.game._has_trial(main.Trial.SKY_HIGH))
        self.assertFalse(self.game._has_trial(main.Trial.VERTIGO))
        self.assertEqual(self.game.active_trial, main.Trial.REPEATS_ONLY)

    def test_buying_a_change_deals_a_new_pair(self):
        self.game.cash = 1000
        self._pair(main.Trial.LONG_RUN, main.Trial.SKY_HIGH)

        with mock.patch.object(main.Game, "_random_other_trial",
                               return_value=main.Trial.VERTIGO):
            self.assertTrue(self.game._click_trial_display(
                main.TRIAL_BOX_RECT.topleft))

        self.assertEqual(self.game.current_trial, main.Trial.VERTIGO)
        self.assertIsNotNone(self.game.second_trial)
        self.assertNotEqual(self.game.second_trial, main.Trial.VERTIGO)

    def test_buying_the_trial_away_clears_both(self):
        self.game.cash = 1000
        self._pair(main.Trial.LONG_RUN, main.Trial.SKY_HIGH)

        box = main.TRIAL_BOX_RECT
        self.assertTrue(self.game._click_trial_display(
            (box.right - 1, box.top)))

        self.assertIsNone(self.game.current_trial)
        self.assertIsNone(self.game.second_trial)
        self.assertEqual(self.game.active_trials, ())
        self.assertEqual(self.game.tile_source, (None, None))

    def test_a_clean_run_has_no_second_trial_either(self):
        # Difficulty 3 leaves a round's first run trial-free; the second trial
        # goes with the first.
        self.game.difficulty = main.Difficulty.LEVEL_3

        self.game._choose_trial(0)

        self.assertIsNone(self.game.current_trial)
        self.assertIsNone(self.game.second_trial)
        self.assertEqual(self.game.active_trials, ())


class MergedTileTests(GameTestCase):
    """The two trials' tiles are merged into the one the screen wears."""

    def setUp(self):
        super().setUp()
        self.game.title_screen = False
        self.game.trials_enabled = True
        self.game.difficulty = main.Difficulty.LEVEL_5

    def _average(self, first, second):
        one = main.Trial.COLORS[first]
        two = main.Trial.COLORS[second]
        return tuple((a + b) // 2 for a, b in zip(one, two))

    def test_the_merged_tiles_colour_is_the_average_of_the_two(self):
        first, second = main.Trial.HANDS_TIED, main.Trial.VERTIGO
        self.game.current_trial = first
        self.game.second_trial = second

        self.assertEqual(self.game.tile_source, (main.Trial, (first, second)))
        colour = main.Trial.base_color((first, second))

        self.assertEqual(colour, self._average(first, second))

    def test_the_merged_tile_carries_both_trials_shapes(self):
        # Both trials' tessellations are on the merged tile, so it is a tile of
        # its own rather than a copy of either one.
        first, second = main.Trial.HANDS_TIED, main.Trial.CRUMBLING
        merged = main.ui._tile_art(main.Trial, (first, second))
        one = main.ui._tile_art(main.Trial, first)
        two = main.ui._tile_art(main.Trial, second)

        self.assertNotEqual(self._pixels(merged), self._pixels(one))
        self.assertNotEqual(self._pixels(merged), self._pixels(two))
        # Its field is the averaged colour, and it is no flat rectangle: the
        # shapes cover a good share of it.
        base = main.Trial.base_color((first, second))
        drawn = sum(1 for colour in self._pixels(merged) if colour != base)
        self.assertGreater(drawn, len(self._pixels(merged)) // 4)
        # Both diagonals of the checkerboard carry their own trial's shapes
        # (see _build_combined_tile).
        size = main.ui.TILE_SIZE // 2
        self.assertNotEqual(self._pixels(merged.subsurface(
            main.pygame.Rect(0, 0, size, size))),
            self._pixels(merged.subsurface(
                main.pygame.Rect(size, 0, size, size))))

    def _pixels(self, surface):
        width, height = surface.get_size()
        return [tuple(surface.get_at((x, y)))[:3]
                for x in range(0, width, 5) for y in range(0, height, 5)]

    def test_the_screen_is_tiled_with_the_merged_tile(self):
        first, second = main.Trial.HANDS_TIED, main.Trial.SPEEDRUN
        self.game.current_trial = first
        self.game.second_trial = second

        self.game.screen.fill((1, 2, 3))
        main.ui.draw_background(self.game)

        size = main.ui.TILE_SIZE
        merged = main.ui._tile_art(main.Trial, (first, second))
        for px, py in ((10, 10), (size - 10, 10), (40, 40)):
            with self.subTest(pixel=(px, py)):
                self.assertEqual(self.game.screen.get_at((px, py)),
                                 merged.get_at((px, py)))

    def test_the_trial_box_names_both_trials(self):
        # Each trial's name is written in its own tier's colour, so the box
        # says which two rules the run plays (see ui._draw_trial_pair).
        self.game.current_trial = main.Trial.SKY_HIGH   # legendary
        self.game.second_trial = main.Trial.HANDS_TIED  # common

        self.game.screen.fill((0, 0, 0))
        main.ui.draw_trial_box(self.game)

        box = main.TRIAL_BOX_RECT
        for tier in (main.Rarity.LEGENDARY, main.Rarity.COMMON):
            colour = main.Rarity.color(tier)
            found = any(
                all(abs(a - b) <= 30 for a, b in
                    zip(tuple(self.game.screen.get_at((px, py)))[:3], colour))
                for px in range(box.left + 4, box.right - 4)
                for py in range(box.top + 2, box.bottom - 2))
            self.assertTrue(found, f"{main.Rarity.name(tier)} missing")

    def test_the_collection_still_shows_the_single_trial_tiles(self):
        # Only a RUN's tile is merged: a trial's own collection entry wears its
        # own tile (see Game.tile_source and collection).
        self.assertEqual(main.Trial.base_color(main.Trial.HANDS_TIED),
                         main.Trial.COLORS[main.Trial.HANDS_TIED])


class TwoTrialScoreTests(GameTestCase):
    """The run-scoped trial rules see both trials."""

    def setUp(self):
        super().setUp()
        self.game.title_screen = False
        self.game.trials_enabled = True

    def test_long_run_and_speedrun_cancel_each_other(self):
        # Long run doubles the ideal time and Speedrun halves it, so a run
        # playing both is scored as an ordinary
        # one (see Game._score_factors).
        self.game.run_time = main.TIME_IDEAL * 2
        self.game.current_trial = None
        self.game.second_trial = None
        plain = self.game._score_factors()[0]
        self.game.current_trial = main.Trial.LONG_RUN
        long_run = self.game._score_factors()[0]
        self.game.second_trial = main.Trial.SPEEDRUN
        both = self.game._score_factors()[0]

        self.assertGreater(long_run, plain)
        self.assertAlmostEqual(both, plain)

    def test_the_second_trials_repeats_only_rule_applies(self):
        self.game.current_trial = main.Trial.LONG_RUN
        self.game.second_trial = main.Trial.REPEATS_ONLY
        self.game.touched_shapes = {main.Shape.RECT, main.Shape.PIPE}
        self.game.touch_shape_counts = {main.Shape.RECT: 2, main.Shape.PIPE: 1}
        self.game.touched_effects = set()
        self.game.touch_effect_counts = {}
        self.game.touched_scorers = set()
        self.game.touch_scorer_counts = {}

        # Only the shape touched twice counts (see Game._score_factors).
        self.assertEqual(self.game._score_factors()[3], 1)


class TwoTrialSaveTests(GameTestCase):
    """Both trials, and both trials' picks, ride through a save."""

    def setUp(self):
        super().setUp()
        self.game.title_screen = False
        self.game.trials_enabled = True
        self.game.difficulty = main.Difficulty.LEVEL_5

    def test_the_pair_and_its_picks_survive_a_save(self):
        for x in range(4):
            self.game.grid[(x, 0)] = main.Block(x, 0, scorer=main.Scorer.QUICK)
        self.game.current_trial = main.Trial.HANDS_TIED
        self.game.second_trial = main.Trial.CRUMBLING
        self.game.trial_decision = None
        self.game._apply_trial()
        debuffed = set(self.game.trial_decision["cells"])
        fragile = set(self.game.trial_decision["second"]["cells"])
        self.assertTrue(debuffed and fragile)

        fresh = main.Game()
        save_system._load_save_data(fresh, save_system._save_data(self.game), 1)

        self.assertEqual(fresh.difficulty, main.Difficulty.LEVEL_5)
        self.assertEqual(fresh.current_trial, main.Trial.HANDS_TIED)
        self.assertEqual(fresh.second_trial, main.Trial.CRUMBLING)
        self.assertEqual(fresh.active_trials,
                         (main.Trial.HANDS_TIED, main.Trial.CRUMBLING))
        self.assertEqual(set(fresh.trial_decision["cells"]), debuffed)
        self.assertEqual(set(fresh.trial_decision["second"]["cells"]), fragile)

    def test_a_single_trial_save_writes_no_second_trial(self):
        self.game.current_trial = main.Trial.LONG_RUN
        self.game.second_trial = None
        self.game.trial_decision = None
        self.game._apply_trial()

        data = save_system._save_data(self.game)

        self.assertIsNotNone(data["trial_decision"])

        self.assertIsNone(data["second_trial"])
        self.assertNotIn("second", data["trial_decision"])


class OpeningLevelTrialTests(GameTestCase):
    """A brand-new save's first level plays the trials its difficulty deals.

    User request: "the first level on difficulty 5 has 1 trial, not 2 so fix
    that". A new save was reset at the DEFAULT difficulty and its opening run's
    trials drawn there, so the level-5 pick arrived after the draw and the first
    level played one trial (and a level 3 pick played a trial where a clean
    opening run belongs). start_new_game_in_slot puts the difficulty back before
    drawing them again.
    """

    def test_a_difficulty_five_new_save_opens_on_two_trials(self):
        self.game.trials_enabled = True
        self.game.difficulty = main.Difficulty.LEVEL_5

        save_system.start_new_game_in_slot(self.game, 1)

        self.assertEqual(self.game.difficulty, main.Difficulty.LEVEL_5)
        self.assertEqual(len(self.game.active_trials), 2)
        self.assertNotEqual(self.game.current_trial, self.game.second_trial)

    def test_a_difficulty_three_new_save_opens_on_a_clean_run(self):
        # Difficulty 3 gives a round only its last two runs a trial, so run 0 is
        # played clean: the opening run must not be dealt one at all.
        self.game.trials_enabled = True
        self.game.difficulty = main.Difficulty.LEVEL_3

        save_system.start_new_game_in_slot(self.game, 1)

        self.assertEqual(self.game.difficulty, main.Difficulty.LEVEL_3)
        self.assertEqual(self.game.active_trials, ())

    def test_the_restored_difficulty_reaches_the_opening_trial(self):
        # The trials are drawn at the difficulty the save was created with, not
        # the default: every draw the reset makes happens with the pick already
        # in place.
        self.game.trials_enabled = True
        self.game.difficulty = main.Difficulty.LEVEL_5
        seen = []
        roll = self.game._roll_trial

        def spy(game):
            seen.append(game.difficulty)
            return roll()

        with mock.patch.object(main.Game, "_roll_trial", spy):
            save_system.start_new_game_in_slot(self.game, 1)

        self.assertTrue(seen)
        self.assertEqual(set(seen), {main.Difficulty.LEVEL_5})
