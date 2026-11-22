"""The two MODES a save can play: Adventure and Endless.

User request: "make saves have 2 different modes: endless and adventure.
adventure mode is the current game. Endless mode has no levels: unlocked board
squares are the same and conserved across runs. all structures are random, and
all enemies are random."

Adventure is what the game has always been (the authored LEVELS, each with its
own shape of board, furniture, structures and cast). Endless has no level at
all: the squares the player unlocked are the board, unchanged from run to run,
and every run rolls a fresh wave of random structures and random enemies onto
it (see components.Mode / components.EndlessLevel / Game._roll_endless_plan).
Everything else — the trial, the score target, the three-loss defeat and the
win at the last run — plays exactly as it does in adventure.
"""

from tests.game_test_case import *  # noqa: F401,F403

import json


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

    # --- random structures and enemies -------------------------------------

    def test_every_run_lays_four_random_structures(self):
        structures = self.game.level_structures()
        self.assertEqual(len(structures), main.STRUCTURES_PER_RUN)
        for item in structures:
            with self.subTest(structure=item.value):
                self.assertIn(item.value, main.Structure.ORDER)
                self.assertIn(self.game.item_cell(item),
                              self.game.unlocked_cells)
        self.assertEqual(len(self._structure_cells()), len(structures))

    def test_every_run_lays_random_enemies(self):
        enemies = self.game.live_enemies()
        low, high = main.ENDLESS_ENEMY_COUNT
        # The wave rolls between those bounds and gives up LEVEL_ENEMY_CUT of
        # them, exactly as an authored level does (user request: "remove 1 enemy
        # from each level for both adventure and endless"). A wave that rolls the
        # lowest count still keeps a foe.
        self.assertGreaterEqual(len(enemies), max(1, low - main.LEVEL_ENEMY_CUT))
        self.assertLessEqual(len(enemies), high - main.LEVEL_ENEMY_CUT)
        for enemy in enemies:
            self.assertIn(enemy.enemy_type, main.EnemyType.ORDER)
            self.assertIn((enemy.x, enemy.y), self.game.unlocked_cells)
        # The debt is the cast the wave laid out, so killing them all clears it.
        self.assertEqual(self.game.level_enemies_required, len(enemies))
        self.assertEqual(self.game.enemies_owed(), len(enemies))

    def test_the_wave_lands_on_free_ground(self):
        # Structures and enemies never share a square.
        cells = set(self._structure_cells())
        for enemy in self.game.live_enemies():
            self.assertNotIn((enemy.x, enemy.y), cells)

    def test_a_new_run_rolls_a_new_wave(self):
        first = self._plan()
        self._advance_run()
        self.assertNotEqual(self._plan(), first)
        self.assertEqual(self.game.level_number, self.game.run_number)

    def test_a_foe_whose_square_is_taken_moves_instead_of_vanishing(self):
        # A run is owed a kill for every foe the wave rolled, so a foe whose
        # square the player built on steps to the nearest free square rather
        # than being dropped (a dropped foe would make the run unwinnable).
        self.game.ensure_board_cells()
        enemies = self.game.live_enemies()
        self.assertTrue(enemies)
        cell = (enemies[0].x, enemies[0].y)
        del self.game.grid[cell]
        self.game.grid[cell] = main.Block(cell[0], cell[1],
                                          scorer=main.Scorer.CHIPS_ADD)

        self.game._begin_level()          # the layout pass, as a load runs it
        self.game.ensure_board_cells()

        self.assertEqual(len(self.game.live_enemies()), len(enemies))
        self.assertEqual(self.game.enemies_owed(), len(enemies))
        for enemy in self.game.live_enemies():
            self.assertIn((enemy.x, enemy.y), self.game.unlocked_cells)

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
        enemies = len(self.game.live_enemies())
        save_system.save_game(self.game, announce=False)

        fresh = main.Game()
        fresh.title_screen = False
        save_system.load_slot(fresh, self.game.save_slot)

        self.assertEqual(fresh.mode, main.Mode.ENDLESS)
        self.assertTrue(fresh.is_endless())
        self.assertEqual(json.dumps(fresh.endless_plan, sort_keys=True), plan)
        self.assertEqual(fresh.unlocked_cells, cells)
        self.assertEqual(len(fresh.level_structures()), structures)
        self.assertEqual(len(fresh.live_enemies()), enemies)
        self.assertEqual(fresh.enemies_owed(), enemies)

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
