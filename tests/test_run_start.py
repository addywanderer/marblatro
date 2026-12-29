"""When a run starts, and when its level is loaded.

Two user requests:
  "create a marble only when the player presses t to start the run. delete the
   marble when the run is reset."
  "load the level beforehand instead of when the game updates so that the level
   does not appear to change randomly."

The first is about the marble's lifetime: one exists exactly while a run is
being PLAYED, so the build phase never shows one. The second is about the
level's lifetime: it is laid out when it becomes the current level (a brand-new
game, and the CONTINUE between runs) and every later layout only puts that same
one back, so pressing T cannot move the board the player has been building on.
"""

import save_system
from tests.game_test_case import *


class RunStartCase(GameTestCase):
    """Helpers: a start block to run from, and the level's own layout."""

    def _start_block(self):
        """Put a Start block on a free unlocked square, so a run can start.

        A NEW SAVE stands one already (see Game._stand_role_blocks), so this only
        adds one when the board has none.
        """
        g = self.game
        existing = [block for block in g.board_blocks()
                    if block.scorer == main.Scorer.START]
        if existing:
            return existing[0]
        cell = next(c for c in sorted(g.unlocked_cells)
                    if g.item_at_cell(c) is None and c not in g.grid)
        block = main.Block(cell[0], cell[1], scorer=main.Scorer.START)
        g.grid[cell] = block
        return block

    def _level_layout(self, game=None):
        """Where the level's own things stand: (props, structures, enemies)."""
        game = game or self.game
        props = sorted(
            (cell, int(block.shape))
            for cell, block in game.grid.items()
            if getattr(block, "is_level_prop", False))
        structures = sorted(
            (item.value, game.item_cell(item))
            for item in game.shop.items
            if getattr(item, "is_level_structure", False))
        enemies = sorted(
            (cell, block.enemy_type)
            for cell, block in game.grid.items()
            if getattr(block, "is_enemy", False))
        return props, structures, enemies

    def _level_with_props(self):
        """A level whose own furniture is on the board, laid out."""
        g = self.game
        level = next(level for level in main.LEVELS if level.props)
        g.run_number = level.number - 1
        g._refresh_run_target()
        g._begin_level()
        return level


class MarbleLifetimeTests(RunStartCase):
    """A marble exists only while the run it plays is in flight."""

    def test_the_build_phase_has_no_marble(self):
        # GameTestCase starts a game and leaves it in the build phase.
        self.assertFalse(self.game.run_active)
        self.assertEqual(self.game.marbles, [])

    def test_pressing_t_releases_exactly_one_marble(self):
        self._start_block()

        # A roll starts from a marble the player dragged into the hole.
        self.game._load_hole_marble(0)
        self._press(main.pygame.K_t)

        self.assertTrue(self.game.run_active)
        self.assertEqual(len(self.game.marbles), 1)

    def test_pressing_r_takes_the_marble_away(self):
        self._start_block()
        self.game._load_hole_marble(0)
        self._press(main.pygame.K_t)
        self.assertEqual(len(self.game.marbles), 1)

        self._press(main.pygame.K_r)

        # A restart is a reset: back to building, with no marble on the board.
        self.assertEqual(self.game.marbles, [])
        self.assertFalse(self.game.run_active)
        self.assertFalse(self.game.run_complete)

    def test_a_finished_run_keeps_its_marble_until_the_next_one(self):
        # The run that was just played still shows where it ended; it is the
        # NEXT run that starts without one (see _cycle_deck).
        self._start_block()
        self.game._load_hole_marble(0)
        self._press(main.pygame.K_t)
        marble = self.game.marbles[0]
        marble.finished = True
        self.game.run_time = main.TIME_IDEAL
        self.game.score_chips = 0
        self.game.score_mult = 1
        # The tray is empty, so this roll is the run's last one and coming home
        # ends the run (see Game._end_roll).
        self._out_of_marbles()
        self.game._handle_block_contacts([])

        self.assertTrue(self.game.awaiting_after_run)
        self.assertIn(marble, self.game.marbles)


class RollNumberDisplayTests(RunStartCase):
    """The top bar's ROLL box shows which roll of the run the player is on."""

    def test_the_roll_box_starts_on_the_first_roll(self):
        self.assertEqual(self.game.current_roll_number(), 1)
        self.assertEqual(main.ui.stat_box_value(self.game, "roll"), "1")

    def test_a_reset_roll_keeps_its_number(self):
        self._start_block()
        g = self.game
        g._load_hole_marble(0)
        self._press(main.pygame.K_t)
        self.assertEqual(main.ui.stat_box_value(g, "roll"), "1")
        self._press(main.pygame.K_r)
        self.assertEqual(main.ui.stat_box_value(g, "roll"), "1")

    def test_the_next_build_phase_is_the_next_roll(self):
        self._start_block()
        g = self.game
        g._load_hole_marble(0)
        self._press(main.pygame.K_t)
        g._end_roll()
        self.assertEqual(main.ui.stat_box_value(g, "roll"), "2")
        self._press(main.pygame.K_t)
        self.assertEqual(main.ui.stat_box_value(g, "roll"), "2")



class LevelLoadedBeforehandTests(RunStartCase):
    """The level is on the board before the run, and laying it out again keeps it."""

    def _brand_new_game(self):
        # Trials are switched off BEFORE the save is started: the level is laid
        # out as the save is created, and a trial that changes what the level
        # hands out would make these counts depend on a random draw.
        self.game.trials_enabled = False
        save_system.start_new_game_in_slot(self.game, 1)
        self.game.title_screen = False
        self.game.trials_enabled = False
        return self.game

    def test_a_brand_new_game_already_has_its_level(self):
        g = self._brand_new_game()
        level = g.current_level()
        _props, structures, enemies = self._level_layout(g)

        self.assertEqual(g.level_number, level.number)
        # The level's own squares are open before the first frame...
        self.assertTrue({g._level_cell(dx, dy) for dx, dy in level.cells}
                        <= g.unlocked_cells)
        # ...and its structures and its cast are already standing on it.
        self.assertEqual(len(structures), main.STRUCTURES_PER_RUN)
        self.assertEqual(sorted(kind for _cell, kind in enemies),
                         sorted(level.enemies))

    def test_starting_the_run_does_not_change_the_level(self):
        g = self._brand_new_game()
        self._start_block()
        before = self._level_layout(g)

        g._load_hole_marble(0)
        self._press(main.pygame.K_t)

        self.assertTrue(g.run_active)
        self.assertEqual(self._level_layout(g), before)

    def test_building_on_the_board_cannot_push_the_level_about(self):
        g = self._brand_new_game()
        self._start_block()
        before = self._level_layout(g)
        # The player builds in the build phase, then starts the run.
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 10, 20, "Rect +Chips")
        g.toolbox.add(block)
        g.ensure_board_cells()
        cell = next(c for c in sorted(g.unlocked_cells)
                    if g.item_at_cell(c) is None and c not in g.grid)
        g._equip_block(block)
        g._place_block_at(*cell)

        g.reset_run()

        self.assertEqual(self._level_layout(g), before)

    def test_a_reset_puts_the_enemies_back_at_full_health(self):
        g = self._brand_new_game()
        self._start_block()
        g.reset_run()
        enemy = g.live_enemies()[0]
        cell = (enemy.x, enemy.y)
        enemy.hp = 1
        enemy.float_x += 12.0          # a drifter that has slid along its row

        g.reset_run()

        back = g.grid.get(cell)
        self.assertIsNotNone(back)
        self.assertTrue(back.is_enemy)
        self.assertEqual(back.enemy_type, enemy.enemy_type)
        self.assertEqual(back.hp, back.max_hp)
        self.assertEqual(back.float_x, float(back.home_x))

    def test_a_destroyed_prop_comes_back_on_its_own_square(self):
        self._level_with_props()
        self._start_block()
        prop_cell = next(cell for cell, block in self.game.grid.items()
                         if getattr(block, "is_level_prop", False))
        self.game.grid.pop(prop_cell)

        self.game.reset_run()

        self.assertIn(prop_cell, self.game.grid)
        self.assertTrue(getattr(self.game.grid[prop_cell], "is_level_prop", False))

    def test_the_structures_keep_the_squares_they_stand_on(self):
        g = self._brand_new_game()
        self._start_block()

        def squares():
            return sorted(g.item_cell(item) for item in g.shop.items
                          if getattr(item, "is_level_structure", False))

        first = squares()
        g.reset_run()
        g.reset_run()

        self.assertEqual(squares(), first)
        self.assertEqual(len(first), main.STRUCTURES_PER_RUN)

    def test_the_higher_levels_are_laid_out_the_same_way(self):
        # A run deep into the game (a different level shape and cast) is stable
        # too: CONTINUE lays the next level out once, and the run start puts it
        # back unchanged.
        g = self.game
        self._level_with_props()
        self._start_block()
        before = self._level_layout(g)

        g.reset_run()

        self.assertEqual(self._level_layout(g), before)


class StartBlockPlacementTests(RunStartCase):
    """Where the START block stands, in both modes.

    User requests: "In endless mode, make the board start with a 5x5 grid of
    unlocked board units, and make the start block start in the center of this
    square. In adventure, make the start block be fixed in a different part of
    the level map for each level."
    """

    def _brand_new_game(self):
        # Trials are switched off BEFORE the save is started: the level is laid
        # out as the save is created, and a trial that changes what the level
        # hands out would make these counts depend on a random draw.
        self.game.trials_enabled = False
        save_system.start_new_game_in_slot(self.game, 1)
        self.game.title_screen = False
        self.game.trials_enabled = False
        return self.game

    def _start_cell(self, game=None):
        game = game or self.game
        block = next(block for block in game.board_blocks()
                     if block.scorer == main.Scorer.START)
        return (block.x, block.y)

    def _start_patch(self, game=None):
        """The patch a brand-new game opens: (width, height, corner)."""
        game = game or self.game
        xs = [c[0] for c in game.unlocked_cells]
        ys = [c[1] for c in game.unlocked_cells]
        return (max(xs) - min(xs) + 1, max(ys) - min(ys) + 1,
                (min(xs), min(ys)))

    def test_endless_opens_a_five_by_five_patch(self):
        self.game.mode = main.Mode.ENDLESS
        g = self._brand_new_game()
        width, height, corner = self._start_patch(g)

        self.assertEqual((width, height),
                         (main.ENDLESS_BOARD_START, main.ENDLESS_BOARD_START))
        self.assertEqual(g.unlocked_cells,
                         {(corner[0] + dx, corner[1] + dy)
                          for dx in range(width) for dy in range(height)})

    def test_the_endless_start_block_stands_in_the_centre(self):
        self.game.mode = main.Mode.ENDLESS
        g = self._brand_new_game()
        _width, _height, corner = self._start_patch(g)

        self.assertEqual(self._start_cell(g),
                         (corner[0] + main.ENDLESS_BOARD_START // 2,
                          corner[1] + main.ENDLESS_BOARD_START // 2))

    def test_an_adventure_level_fixes_the_start_in_its_own_map(self):
        g = self._brand_new_game()
        level = g.current_level()

        self.assertIn(self._start_cell(g),
                      {g._level_cell(dx, dy) for dx, dy in level.cells},
                      "the Start block stands outside the level's own map")

    def test_each_adventure_level_fixes_the_start_somewhere_else(self):
        # A run is cleared by its SCORE (see Game.score_beats_target), so each
        # turn of the loop settles one and advances to the next level.
        g = self._brand_new_game()
        seen = []
        for _ in range(len(main.Level.START_ANCHORS)):
            level = g.current_level()
            cell = self._start_cell(g)
            self.assertIn(cell, {g._level_cell(dx, dy)
                                 for dx, dy in level.cells})
            seen.append(cell)
            g.run_complete = True
            g.awaiting_after_run = True
            g._continue_run()

        self.assertEqual(len(set(seen)), len(seen),
                         "two levels fixed their Start block in the same place")

    def test_the_anchor_cycles_through_the_level_number(self):
        anchors = main.Level.START_ANCHORS
        self.assertEqual(len(anchors), 8)
        for number in range(1, 9):
            level = main.LEVELS[number - 1]
            self.assertEqual(level.start_offset, anchors[number % len(anchors)])

    def test_a_retry_keeps_the_start_block_where_it_is(self):
        # Only a LEVEL CHANGE moves the Start block: a retry, an R and a load
        # re-lay the same level and leave it exactly where it stands.
        g = self._brand_new_game()
        first_level = g.current_level().number
        cell = self._start_cell(g)
        g.run_complete = True
        g.awaiting_after_run = True
        g._continue_run()
        moved = self._start_cell(g)
        self.assertNotEqual(moved, cell)
        self.assertNotEqual(g.current_level().number, first_level)

        g.reset_run(False)

        self.assertEqual(self._start_cell(g), moved)


class DoppelgangerTests(RunStartCase):
    """Doppelganger releases extra marbles instead of drifting a second one."""

    def _run_with(self, magnitude=None):
        g = self.game
        g.grid = {(5, 1): main.Block(5, 1, scorer=main.Scorer.START)}
        card = main.CardItem(main.Card.DOPPELGANGER,
                             main.Card.PRICES[main.Card.DOPPELGANGER])
        if magnitude is not None:
            card.set_magnitude("marbles", magnitude)
        g.cards = [card]
        self._seat_cards()
        self.assertTrue(g.reset_run(False))
        return card

    def test_its_magnitude_is_one_extra_marble(self):
        card = self._run_with()
        self.assertEqual(card.magnitude("marbles"), 1)
        self.assertEqual(len(self.game.marbles), 2)
        # No x-velocity drift is applied to the extra marble any more.
        for marble in self.game.marbles:
            self.assertEqual(marble.velocity[0], 0.0)
        self.assertIn("extra marble", main.Card.description(main.Card.DOPPELGANGER))

    def test_a_higher_magnitude_releases_more_marbles(self):
        self._run_with(magnitude=3)
        self.assertEqual(len(self.game.marbles), 4)

    def test_without_the_card_one_marble_is_released(self):
        g = self.game
        g.grid = {(5, 1): main.Block(5, 1, scorer=main.Scorer.START)}
        self.assertTrue(g.reset_run(False))
        self.assertEqual(len(g.marbles), 1)
