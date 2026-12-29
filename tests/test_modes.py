"""The two MODES a save can play: Adventure and Endless.

User request: "make saves have 2 different modes: endless and adventure.
adventure mode is the current game. Endless mode has no levels: unlocked board
squares are the same and conserved across runs. all structures are random, and
all enemies are random."

Adventure is what the game has always been (the authored LEVELS, each with its
own shape of board, furniture, structures and cast). Endless has no level at
all: the squares the player unlocked are the board, unchanged from run to run,
and every run rolls a fresh wave of random structures onto it (see
components.Mode / components.EndlessLevel / Game._roll_endless_plan). An
endless wave deals no enemies for now: its run is passed on SCORE, once every
marble is home, rather than by clearing a cast (see Game._handle_block_contacts).
Everything else — the trial, the score target, the three-loss defeat and the
win at the last run — plays exactly as it does in adventure.
"""

import json

from tests.game_test_case import *


class ModeDataTests(GameTestCase):
    """The catalogue entry: two modes, with Adventure as the default."""

    def test_the_two_modes_are_adventure_and_endless(self):
        self.assertEqual(main.Mode.ORDER, [main.Mode.ADVENTURE, main.Mode.ENDLESS])
        self.assertEqual(main.Mode.name(main.Mode.ADVENTURE), "Adventure")
        self.assertEqual(main.Mode.name(main.Mode.ENDLESS), "Endless")
        for value in main.Mode.ORDER:
            self.assertTrue(main.Mode.description(value))

    def test_adventure_is_the_default_mode(self):
        # Every save written before the picker existed is an adventure.
        self.assertEqual(main.DEFAULT_MODE, main.Mode.ADVENTURE)
        self.assertFalse(self.game.is_endless())
        self.assertEqual(self.game.mode, main.Mode.ADVENTURE)

    def test_only_an_endless_wave_is_endless(self):
        self.assertFalse(main.LEVELS[0].is_endless)
        level = main.EndlessLevel(0, (), (), ())
        self.assertTrue(level.is_endless)
        self.assertEqual(level.name, "Endless")
        self.assertEqual(level.props, ())
        self.assertEqual(level.enemy_spawns, ())
        self.assertEqual(level.structure_spawns, ())


class AdventureSaveTests(GameTestCase):
    """Adventure: the authored levels, exactly as they were."""

    def setUp(self):
        super().setUp()
        save_system.start_new_game_in_slot(self.game, 1)
        self.game.title_screen = False
        self.game.trials_enabled = False
        self.game.ensure_board_cells()

    def test_an_adventure_save_plays_its_authored_level(self):
        level = self.game.current_level()
        self.assertIs(level, main.level_for(self.game.run_number))
        self.assertEqual(level.number, 1)
        self.assertEqual(level.name, "Slime Garden")
        self.assertEqual(self.game.level_number, level.number)
        self.assertIsNone(self.game.endless_plan)

    def test_an_adventure_wave_is_not_random(self):
        level = self.game.current_level()
        self.assertEqual(level.structure_spawns,
                         main.LEVELS[0].structure_spawns)
        self.assertEqual(level.enemy_spawns, main.LEVELS[0].enemy_spawns)


class EndlessSaveTests(GameTestCase):
    """Endless: no levels, a conserved board, and a random wave every run."""

    def setUp(self):
        super().setUp()
        self.game.mode = main.Mode.ENDLESS
        save_system.start_new_game_in_slot(self.game, 1)
        self.game.title_screen = False
        self.game.trials_enabled = False
        self.game.ensure_board_cells()

    # --- helpers -----------------------------------------------------------

    def _level(self):
        return self.game.current_level()

    def _plan(self):
        return json.dumps(self.game.endless_plan, sort_keys=True)

    def _advance_run(self):
        """The tail of _continue_run: the next run lays its own level out."""
        self.game.run_number += 1
        self.game._begin_level()
        self.game.ensure_board_cells()

    def _structure_cells(self):
        return {self.game.item_cell(item)
                for item in self.game.level_structures()}

    def _offsets(self, cells):
        cx, cy = main.GRID_WIDTH // 2, main.GRID_HEIGHT // 2
        return frozenset((cell[0] - cx, cell[1] - cy) for cell in cells)

    # --- no levels ---------------------------------------------------------

    def test_an_endless_save_has_no_level(self):
        level = self._level()
        self.assertTrue(self.game.is_endless())
        self.assertTrue(level.is_endless)
        self.assertEqual(level.name, "Endless")
        # No level furniture at all: no walls, bouncers or key/lock.
        self.assertEqual(level.props, ())
        self.assertFalse([block for block in self.game.grid.values()
                          if getattr(block, "is_level_prop", False)])

    def test_the_board_is_exactly_what_the_player_unlocked(self):
        # "unlocked board squares are the same and conserved across runs": the
        # wave opens nothing of its own, so the level's squares ARE the board.
        level = self._level()
        cx, cy = main.GRID_WIDTH // 2, main.GRID_HEIGHT // 2
        self.assertEqual(level.cells,
                         frozenset((cell[0] - cx, cell[1] - cy)
                                   for cell in self.game.unlocked_cells))

    def test_the_board_is_conserved_across_runs(self):
        unlocked = set(self.game.unlocked_cells)
        self._advance_run()
        self.assertEqual(self.game.unlocked_cells, unlocked)
        # ...and a level change neither opens nor closes a square.
        self.assertEqual(self._level().cells,
                         frozenset((cell[0] - main.GRID_WIDTH // 2,
                                    cell[1] - main.GRID_HEIGHT // 2)
                                   for cell in unlocked))

    def test_a_board_unit_still_grows_the_endless_board(self):
        # The only thing that changes an endless board is the player buying a
        # square, and that square is still there next run.
        self.game._grant_board_units(1)
        cell = self.game._locked_adjacent_cells()[0]
        self.assertTrue(self.game._unlock_cell(*cell))
        unlocked = set(self.game.unlocked_cells)
        self._advance_run()
        self.assertEqual(self.game.unlocked_cells, unlocked)
        self.assertIn(next(iter(self._offsets({cell}))), self._level().cells)

    # --- random structures, and no foes for now ----------------------------

    def test_every_run_lays_four_random_structures(self):
        structures = self.game.level_structures()
        self.assertEqual(len(structures), main.STRUCTURES_PER_RUN)
        for item in structures:
            with self.subTest(structure=item.value):
                self.assertIn(item.value, main.Structure.ORDER)
                self.assertIn(self.game.item_cell(item),
                              self.game.unlocked_cells)
        self.assertEqual(len(self._structure_cells()), len(structures))

    def test_an_endless_wave_lays_no_enemies(self):
        # User request: "in endless mode, remove enemies for now and just add up
        # the score when all marbles reach the finish." The wave rolls none, so
        # nothing is owed a kill and the run is passed on its score.
        self.assertEqual(self.game.live_enemies(), [])
        self.assertEqual(self.game.current_level().enemy_spawns, ())
        self.assertEqual(self.game.current_level().enemies, ())
        self.assertEqual(self.game.level_enemies_required, 0)
        self.assertEqual(self.game.enemies_owed(), 0)
        self.assertEqual(self.game.endless_plan["enemies"], [])

    def test_a_saved_wave_with_a_cast_plays_without_foes(self):
        # A save written while waves still dealt foes still carries them in its
        # plan; the plan read back strips the cast and keeps the structures, so
        # an old save plays the same foe-free wave a new one does.
        plan = dict(self.game.endless_plan)
        plan["enemies"] = [[main.EnemyType.SLIME, 0, 0]]
        self.game.endless_plan = plan
        self.game._endless_level_cache = None

        level = self.game.current_level()

        self.assertEqual(level.enemy_spawns, ())
        self.assertEqual(self.game.endless_plan["enemies"], [])
        self.assertEqual(len(level.structure_spawns),
                         len(plan["structures"]))

    def test_the_wave_lands_on_free_ground(self):
        # Structures never share a square.
        cells = self._structure_cells()
        self.assertEqual(len(cells), len(self.game.level_structures()))
        for cell in cells:
            self.assertIn(cell, self.game.unlocked_cells)

    def test_a_new_run_rolls_a_new_wave(self):
        first = self._plan()
        self._advance_run()
        self.assertNotEqual(self._plan(), first)
        self.assertEqual(self.game.level_number, self.game.run_number)

    # --- the run is passed on score ---------------------------------------

    def _settle_run(self, score):
        """Settle a run the way its LAST marble coming home does, at this score.

        The run's moves are its marbles (see Game._rolls_left), so the run only
        settles once the column holds none: the last marble is spent here and
        the run settles on the score.
        """
        self.game.marbles_owned = []
        self.game.hole_marble = None
        self.game.sync_marble_column()
        self.game.marbles = []
        marble = self._add_marble()
        marble.finished = True
        self.game.run_active = True
        self.game.run_complete = False
        self.game.score_chips = score
        self.game.score_mult = 1
        self.game.run_time = main.TIME_IDEAL
        self.game._handle_block_contacts([])

    def test_a_run_that_beats_its_target_passes(self):
        # Exactly ON the target passes: the rule is "reaches the requirement"
        # (score_total >= required_score), the same one _fire_target uses.
        target = self.game.required_score
        self._settle_run(target)
        self.assertTrue(self.game.run_complete)
        self.assertTrue(self.game.run_cleared)
        self.assertEqual(self.game.run_results[-1], True)

    def test_a_run_that_misses_its_target_fails(self):
        target = self.game.required_score
        self._settle_run(1)
        self.assertTrue(self.game.run_complete)
        self.assertFalse(self.game.run_cleared)
        self.assertLess(self.game.score_total, target)
        self.assertEqual(self.game.run_results[-1], False)

    def test_the_run_ends_when_the_column_runs_out(self):
        # The wave's marbles are its moves: with none left the run settles on
        # the score it has, instead of continuing to another marble.
        self.game.required_score = 1
        self._settle_run(10_000)
        self.assertFalse(self.game.run_active)
        self.assertTrue(self.game.awaiting_after_run)

    def test_a_roll_that_comes_home_passes_the_run_on_its_score(self):
        # End to end through the real run: a Start block releases the marble,
        # the Finish sends it home, and the score the settled marbles add up to
        # is what passes the run — no foe is involved anywhere.
        self.game.unlocked_cells = set()
        self.game.grid.clear()      # a bare board, no role blocks but these two
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.grid[(0, 10)] = main.Block(0, 10, scorer=main.Scorer.FINISH)
        self.game.marbles_owned = []
        self.game.hole_marble = main.MarbleType.VANILLA
        self.assertEqual(self.game.live_enemies(), [])
        self.game.required_score = 1
        self.assertTrue(self.game.start_roll())
        marble = self.game.marbles[0]
        marble.chips, marble.mult = 40, 2      # 80 worth, over the target of 1
        marble.finished = True

        self.game._handle_block_contacts([])

        self.assertGreaterEqual(self.game.score_total, self.game.required_score)
        self.assertTrue(self.game.run_complete)
        self.assertTrue(self.game.run_cleared)

    # --- one run, many marbles --------------------------------------------

    def _roll_and_score(self, chips, mult):
        """Roll the column's bottom marble and bring it home at this worth."""
        self.assertTrue(self.game.start_roll())
        marble = self.game.marbles[0]
        marble.chips, marble.mult = chips, mult
        marble.finished = True
        self.game._handle_block_contacts([])

    def _endless_board(self, *marbles):
        """A wave with a Start and a Finish, and these marbles in the column."""
        self.game.unlocked_cells = set()
        self.game.grid.clear()      # a bare wave: the two roles and nothing else
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.grid[(0, 10)] = main.Block(0, 10, scorer=main.Scorer.FINISH)
        self.game.marbles_owned = list(marbles[1:])
        self.game.hole_marble = marbles[0]
        self.game.required_score = 10 ** 9      # the run cannot pass early

    def test_the_next_marble_can_be_released_at_the_finish(self):
        # User request: "when the marble reaches the finish, the player should
        # be able to press t to release a new marble." A wave owes no foes, so a
        # roll that comes home leaves the run running and the marble above it in
        # the bottom slot — T is ready at once.
        self._endless_board(main.MarbleType.EIGHT_BALL, main.MarbleType.VANILLA)

        self._roll_and_score(10, 1)

        self.assertFalse(self.game.run_complete)
        self.assertFalse(self.game.awaiting_after_run)
        self.assertFalse(self.game.run_active)
        # The spent marble's place is taken by the one above it, so the next T
        # releases it without the player doing anything.
        self.assertEqual(self.game.hole_marble, main.MarbleType.VANILLA)
        self.assertTrue(self.game.start_roll())
        self.assertEqual(self.game.marbles[0].marble_type,
                         main.MarbleType.VANILLA)

    def test_each_marble_adds_its_score_to_the_runs(self):
        # User request: "preserve the score of the previous marbles: if one
        # scores 100 pts and this one scores 200, the total score should be 300."
        self._endless_board(main.MarbleType.VANILLA, main.MarbleType.VANILLA,
                            main.MarbleType.VANILLA)
        # A flat exponent of 1 makes a marble worth exactly its chips x mult, so
        # 100 and 200 are what the two rolls are worth.
        with mock.patch.object(main.Game, "_score_factors",
                               return_value=(1 / 3, 1 / 3, 1 / 3, 0.0)):
            self._roll_and_score(100, 1)
            first = self.game.score_total
            self.assertAlmostEqual(first, 100.0)
            self.assertEqual(self.game.score_banked, first)

            self._roll_and_score(200, 1)

        self.assertAlmostEqual(self.game.score_total, 300.0)
        self.assertAlmostEqual(self.game.score_banked, 300.0)
        # The run is not over: the third marble is still in the column.
        self.assertFalse(self.game.run_complete)
        self.assertEqual(self.game.column_marbles(), [main.MarbleType.VANILLA])

    # --- the wave is kept ------------------------------------------------

    def test_a_retry_keeps_the_wave_it_was_dealt(self):
        # R is a do-over of the same run, so the random layout must not reroll
        # (which would let a player farm a kinder wave by pressing R).
        plan = self._plan()
        self.game.reset_run()
        self.game.ensure_board_cells()
        self.assertEqual(self._plan(), plan)
        self.assertEqual(len(self.game.level_structures()),
                         main.STRUCTURES_PER_RUN)

    def test_the_wave_survives_a_save_and_a_load(self):
        plan = self._plan()
        cells = set(self.game.unlocked_cells)
        structures = len(self.game.level_structures())
        save_system.save_game(self.game, announce=False)

        fresh = main.Game()
        fresh.title_screen = False
        save_system.load_slot(fresh, self.game.save_slot)

        self.assertEqual(fresh.mode, main.Mode.ENDLESS)
        self.assertTrue(fresh.is_endless())
        self.assertEqual(json.dumps(fresh.endless_plan, sort_keys=True), plan)
        self.assertEqual(fresh.unlocked_cells, cells)
        self.assertEqual(len(fresh.level_structures()), structures)
        self.assertEqual(fresh.live_enemies(), [])
        self.assertEqual(fresh.enemies_owed(), 0)

    def test_a_save_from_before_the_modes_reads_as_adventure(self):
        save_system.save_game(self.game, announce=False)
        path = save_system._slot_file_path(self.game.save_slot)
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        data.pop("mode", None)
        data.pop("endless_plan", None)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)

        fresh = main.Game()
        fresh.title_screen = False
        save_system.load_slot(fresh, self.game.save_slot)

        self.assertEqual(fresh.mode, main.Mode.ADVENTURE)
        self.assertFalse(fresh.is_endless())
        self.assertFalse(fresh.current_level().is_endless)

    # --- the rest of the game plays the same ------------------------------

    def test_a_picky_structure_may_be_any_structure_endlessly(self):
        # An endless wave is random KINDS by definition, so a Picky structure is
        # not limited to the four this run happened to roll.
        self.assertIsNone(self.game.shop._level_structures())

    def test_the_readout_calls_it_a_run(self):
        # The top bar says RUN (there is no level to number), and the wave is
        # called Endless: drawing it must not fall over.
        self.game.screen.fill(main.BLACK)
        self.game.draw()
        self.assertEqual(self._level().name, "Endless")

    def test_ending_rules_are_the_ones_adventure_plays(self):
        # The user kept the endings: three losses ends the game, the last run
        # wins it. An endless save is not exempt.
        self.assertFalse(self.game.continue_past_game_over)
        self.assertGreater(main.TOTAL_RUNS, 0)
        self.assertGreater(main.REQUIRED_RUNS_TO_WIN, 0)


class ModePickerTests(GameTestCase):
    """The new-save screen offers both modes, and the pick reaches the save."""

    def setUp(self):
        super().setUp()
        save_system.begin_new_game_selection(self.game, 1)
        self.game.trials_enabled = False

    def test_the_picker_starts_on_adventure(self):
        self.assertTrue(self.game.marble_selecting)
        self.assertEqual(self.game.mode, main.Mode.ADVENTURE)

    def test_clicking_endless_picks_it(self):
        self._click(main.MARBLE_MODE_ENDLESS_RECT.center)
        self.assertEqual(self.game.mode, main.Mode.ENDLESS)

        self._click(main.MARBLE_MODE_ADVENTURE_RECT.center)
        self.assertEqual(self.game.mode, main.Mode.ADVENTURE)

    def test_the_screen_draws_both_modes(self):
        self.game.screen.fill(main.BLACK)
        main.ui.draw_marble_select(self.game)
        for rect in (main.MARBLE_MODE_ADVENTURE_RECT,
                     main.MARBLE_MODE_ENDLESS_RECT):
            self.assertNotEqual(
                {tuple(self.game.screen.get_at((rect.centerx + dx,
                                                rect.centery)))[:3]
                 for dx in (-40, -20, 0, 20, 40)},
                {main.BG_COLOR})

    def test_the_screen_no_longer_shows_the_marble_display(self):
        with mock.patch.object(main.ui, "draw_marble") as draw:
            main.ui.draw_marble_select(self.game)
        draw.assert_not_called()
        self.assertFalse(hasattr(main.ui, "_draw_marble_ladder"))

    def test_the_chosen_mode_reaches_the_new_save(self):
        self._click(main.MARBLE_MODE_ENDLESS_RECT.center)
        save_system.start_new_game_with_marble(self.game,
                                               main.MarbleType.VANILLA)

        self.assertEqual(self.game.mode, main.Mode.ENDLESS)
        self.assertTrue(self.game.is_endless())
        self.assertTrue(self.game.current_level().is_endless)
        self.assertEqual(len(self.game.level_structures()),
                         main.STRUCTURES_PER_RUN)

    def test_an_adventure_pick_reaches_the_new_save(self):
        save_system.start_new_game_with_marble(self.game,
                                               main.MarbleType.VANILLA)

        self.assertEqual(self.game.mode, main.Mode.ADVENTURE)
        self.assertFalse(self.game.current_level().is_endless)
        self.assertEqual(self.game.current_level().number, 1)


class AdventurousAcquisitionTests(GameTestCase):
    """ADVENTUROUS cards are only obtainable in Adventure mode.

    User request: "add a keyword, 'adventurous': only obtainable in adventure
    mode. add this keyword to the appropriate items (ex. bounty)."
    """

    ADVENTUROUS = {main.Card.BOUNTY, main.Card.BLUNT_INSTRUMENT,
                   main.Card.ANCHOR}

    def setUp(self):
        self._random_state = random.getstate()
        super().setUp()

    def tearDown(self):
        super().tearDown()
        random.setstate(self._random_state)

    def test_the_catalogue_marks_the_fight_cards_adventurous(self):
        self.assertEqual(set(main.Card.ADVENTUROUS), self.ADVENTUROUS)
        for value in self.ADVENTUROUS:
            with self.subTest(card=main.Card.name(value)):
                self.assertTrue(main.Card.adventurous(value))
                self.assertTrue(main.Card.obtainable(value))
                self.assertFalse(main.Card.obtainable(value, endless=True))
        self.assertTrue(main.Card.obtainable(main.Card.JOKER, endless=True))

    def test_the_card_pools_keep_them_out_of_endless(self):
        self.assertLessEqual(self.ADVENTUROUS,
                             set(main.card_offer_entries()))
        self.assertFalse(self.ADVENTUROUS
                         & set(main.card_offer_entries(endless=True)))
        self.assertLessEqual(self.ADVENTUROUS,
                             set(main.prebuilt_card_pool()))
        self.assertFalse(self.ADVENTUROUS
                         & set(main.prebuilt_card_pool(endless=True)))
        drawn = set(main.random_card_option_values(200, endless=True))
        self.assertFalse(self.ADVENTUROUS & drawn)

    def test_shop_card_offers_never_deal_them_in_endless(self):
        self.game.mode = main.Mode.ENDLESS
        with mock.patch.object(main.rolling, "random_card_option_value",
                               return_value=main.Card.JOKER) as roll:
            self.game.shop._offer_of(main.Pack.CARD, 0, 0)
        self.assertTrue(roll.call_args.kwargs.get("endless"))
        for _ in range(400):
            offer = self.game.shop._offer_of(main.Pack.CARD, 0, 0)
            self.assertNotIn(offer.value, main.Card.ADVENTUROUS)

    def test_card_pack_options_never_deal_them_in_endless(self):
        self.game.mode = main.Mode.ENDLESS
        for _ in range(20):
            pack = self.game.shop._roll_pack(main.Pack.CARD, main.Pack.GIGA)
            for option in pack.options:
                self.assertNotIn(option.value, main.Card.ADVENTUROUS)

    def test_random_grants_and_err404_never_deal_them_in_endless(self):
        self.game.mode = main.Mode.ENDLESS
        original = self.game._card_grant_pool
        seen = []

        def allowed(exclude=()):
            pool = original(exclude)
            seen.append(pool)
            self.assertFalse(self.ADVENTUROUS & set(pool))
            return pool

        with mock.patch.object(self.game, "_card_grant_pool",
                               side_effect=allowed):
            value = self.game._draw_random_card_value()
            replacement = self.game._err_404_replacement(
                main.make_card_item(main.Card.ERR_404))
        self.assertNotIn(value, self.ADVENTUROUS)
        self.assertNotIn(replacement.value, self.ADVENTUROUS)
        self.assertGreaterEqual(len(seen), 2)

    def test_buying_err404_in_endless_never_deals_them(self):
        self.game.mode = main.Mode.ENDLESS
        offer = main.make_card_item(main.Card.ERR_404, col=1,
                                    row=main.SHOP_ITEM_ROW)
        self.game.shop.items = [offer]
        self.game.cash = 1000
        original = self.game._card_grant_pool

        def allowed(exclude=()):
            pool = original(exclude)
            self.assertFalse(self.ADVENTUROUS & set(pool))
            return pool

        with mock.patch.object(self.game, "_card_grant_pool",
                               side_effect=allowed):
            self.game._buy_shop_item(offer)
        self.assertEqual(len(self.game.cards), 1)
        self.assertNotIn(self.game.cards[0].value, self.ADVENTUROUS)
