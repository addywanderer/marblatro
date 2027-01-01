"""The board's window: an infinite board, the camera that scrolls it, and the bar.

The board is as large as the player wants it to be — its squares are addressed by
any integer coordinate — and what is drawn is the WINDOW onto it (see
Game.cell_to_screen / Game.pan_board). Dragging empty board space scrolls the
view; the game's furniture lives in a bar along the top of the screen and the
board fills everything under it.
"""

import itertools

from tests.game_test_case import *


class CameraTests(GameTestCase):
    """Screen <-> square conversion, and dragging the board."""

    def _cell_centre(self, gx, gy):
        x, y = self.game.cell_to_screen(gx, gy)
        return (x + main.GRID_SIZE // 2, y + main.GRID_SIZE // 2)

    def _drag(self, start, delta, steps=4):
        """Press at ``start``, move by ``delta`` in steps, and release."""
        self._click(start)
        for step in range(1, steps + 1):
            pos = (start[0] + delta[0] * step // steps,
                   start[1] + delta[1] * step // steps)
            event = mock.Mock()
            event.type = main.pygame.MOUSEMOTION
            event.buttons = (1, 0, 0)
            with mock.patch("main.pygame.mouse.get_pos", return_value=pos), \
                 mock.patch("main.pygame.event.get", return_value=[event]):
                self.game.handle_events()
        event = mock.Mock()
        event.type = main.pygame.MOUSEBUTTONUP
        event.button = 1
        with mock.patch("main.pygame.mouse.get_pos",
                        return_value=(start[0] + delta[0], start[1] + delta[1])), \
             mock.patch("main.pygame.event.get", return_value=[event]):
            self.game.handle_events()

    def _empty_spot(self):
        """A screen position over the board with no item on it, clear of the HUD.

        The bar's panels and the marble column float OVER the board (see
        Game.hud_panel_at), and a press on one belongs to that panel, so the
        scan walks the window from its bottom-right corner inwards and takes
        the first square that has nothing standing or lying on it.
        """
        view = self.game.board_viewport()
        for gy in range(view.height // main.GRID_SIZE - 1, 0, -1):
            for gx in range(view.width // main.GRID_SIZE - 1, 0, -1):
                centre = (view.left + gx * main.GRID_SIZE + main.GRID_SIZE // 2,
                          view.top + gy * main.GRID_SIZE + main.GRID_SIZE // 2)
                if self.game.hud_panel_at(centre) is not None:
                    continue
                cell = self.game.screen_to_cell(centre)
                if cell in self.game.grid:
                    continue
                if self.game.item_at_cell(cell) is not None:
                    continue
                return centre
        raise AssertionError("no empty square on the board to drag from")

    def test_a_new_game_starts_with_the_camera_at_rest(self):
        self.assertEqual(self.game.camera, (0, 0))
        # Square (0, 0) is at the window's top-left corner, and any other square
        # is that many grid steps along.
        self.assertEqual(self.game.cell_to_screen(0, 0),
                         (main.MARBLE_BOX_COORDS[0], main.MARBLE_BOX_COORDS[1]))
        self.assertEqual(self.game.cell_to_screen(3, 2),
                         (main.MARBLE_BOX_COORDS[0] + 3 * main.GRID_SIZE,
                          main.MARBLE_BOX_COORDS[1] + 2 * main.GRID_SIZE))

    def test_screen_and_cell_conversions_agree_under_a_pan(self):
        self.game.pan_board(-120, 75)
        for cell in ((0, 0), (5, 3), (-4, 9)):
            x, y = self.game.cell_to_screen(*cell)
            self.assertEqual(
                self.game.screen_to_cell((x + main.GRID_SIZE // 2,
                                          y + main.GRID_SIZE // 2)), cell)

    def test_a_square_has_one_world_rect_and_one_window_rect(self):
        """The two spaces the game keeps: the board's, and the window's.

        A block on a square stands in the WORLD rect, and so does the marble that
        meets it, while an item lying on the square is DRAWN in the window rect
        (see Game._board_cell_rect / Game._board_item_rect). Only a pan tells the
        two apart, which is why the pair is pinned here: anything physical that
        reached for the drawn rect slid sideways as soon as the board was dragged
        (the bellows' strike zone — user report: "it still works inconsistently,
        not recognizing collision with the bellows every time").
        """
        cell = (0, 0)
        block = main.Block(*cell, shape=main.Shape.RECT)
        self.assertEqual(self.game._board_cell_rect(*cell), block.rect)
        self.assertEqual(self.game._board_cell_rect(*cell),
                         self.game._board_item_rect(*cell))

        self.game.pan_board(-120, 75)
        self.assertNotEqual(self.game._board_cell_rect(*cell),
                            self.game._board_item_rect(*cell))
        block = main.Block(*cell, shape=main.Shape.RECT)
        self.assertEqual(self.game._board_cell_rect(*cell), block.rect,
                         "a pan must not move the square a block stands in")

    def test_dragging_empty_board_space_moves_the_board(self):
        start = self._empty_spot()
        self._drag(start, (-120, -60))
        # The board is grabbed, not scrolled: dragging the cursor left/up pulls
        # the board left/up with it, which moves the CAMERA the other way (user
        # request: "reverse the direction that the board moves").
        self.assertEqual(self.game.camera, (120, 60))
        # The window is what moved: no square of the board changed hands, and the
        # item that was lying on one is still on it — now drawn somewhere else.
        item = self.game.owned_items()[0]
        cell = self.game.item_cell(item)
        self.assertIsNotNone(cell)
        self.assertNotEqual(self.game.cell_to_screen(*cell), self._cell_centre(*cell))

    def test_the_board_follows_the_cursor(self):
        # Grab-and-drag: dragging the cursor right/down carries the board right
        # and down with it (user request: "reverse the direction that the board
        # moves").
        start = self._empty_spot()
        cell = (3, 2)
        was = self.game.cell_to_screen(*cell)

        self._drag(start, (80, 40))

        now = self.game.cell_to_screen(*cell)
        self.assertEqual((now[0] - was[0], now[1] - was[1]), (80, 40))

    def test_the_background_scrolls_with_the_board(self):
        # The trial tessellation behind and around the board moves with it, so
        # dragging the board carries the pattern along instead of sliding the
        # world under a fixed backdrop (user request: "make the background also
        # move, matching the same place the board moves").
        game = self.game
        game.trials_enabled = True
        game.current_trial = main.Trial.SPEEDRUN
        game._reset_board_to_start()      # locked squares wear the pattern too

        def paint():
            game.screen.fill(main.BLACK)
            main.ui.draw_background(game)
            main.ui._draw_locked_backdrop(game, game.board_viewport())

        self.assertEqual(main.ui.background_scroll(game), (0, 0))
        paint()
        reference = game.screen.copy()

        game.pan_board(10, 0)             # the board (and its pattern) moves 10px
        paint()

        self.assertNotEqual(self._pixel_hash(game.screen),
                            self._pixel_hash(reference))
        for point in ((200, 300), (401, 512), (1000, 700)):
            self.assertEqual(
                tuple(game.screen.get_at(point))[:3],
                tuple(reference.get_at((point[0] - 10, point[1])))[:3],
                point)

    def test_a_drag_does_not_move_the_item_in_hand(self):
        # A brand-new game's board is locked down to its start region, which is
        # what gives this test a locked square to drag from.
        self.game._reset_board_to_start()
        item = self.game.owned_items()[0]
        self._click(self._cell_centre(*self.game.item_cell(item)))
        self.assertTrue(self.game.in_hand)
        home = self.game.item_cell(item)

        # A drag that STARTS on a locked square: the press deselects everything
        # (a click on anything that is not an item does, user request) and the
        # drag that follows only scrolls the view — the item stays on its own
        # square. The square has to be one the HUD is not floating over (see
        # Game.hud_panel_at).
        locked = next((gx, gy) for gx in range(main.GRID_WIDTH)
                      for gy in range(main.GRID_HEIGHT)
                      if self.game.is_cell_locked(gx, gy)
                      and self.game.hud_panel_at(self._cell_centre(gx, gy)) is None)
        self.assertTrue(self.game.is_cell_locked(*locked))
        self._drag(self._cell_centre(*locked), (-80, 0))

        self.assertNotEqual(self.game.camera, (0, 0))
        self.assertEqual(self.game.item_cell(item), home)
        self.assertFalse(self.game.in_hand)

    def test_a_click_without_a_drag_still_places_the_item_in_hand(self):
        # The press is a click until it moves: putting an item down still takes
        # one click, and only a DRAG scrolls the view. The square it is put down
        # on is taken from the board itself — the hand is seated around the Start
        # block (see Game._free_board_cell), so no square is "the empty one".
        item = self.game.owned_items()[0]
        self._click(self._cell_centre(*self.game.item_cell(item)))
        free = next(cell for cell in sorted(self.game.unlocked_cells)
                    if cell not in self.game.grid
                    and self.game.item_at_cell(cell) is None
                    and self.game.hud_panel_at(self._cell_centre(*cell)) is None)
        self._click(self._cell_centre(*free))

        self.assertEqual(self.game.camera, (0, 0))
        self.assertIsInstance(self.game.grid.get(free), main.Block)

    def test_an_item_is_clicked_where_the_camera_draws_it(self):
        item = self.game.owned_items()[0]
        cell = self.game.item_cell(item)
        was = self._cell_centre(*cell)
        # A drag of (100, 50) moves the BOARD right/down by that much (see
        # pan_board), so the item stays well inside the window.
        self.game.pan_board(100, 50)
        now = self._cell_centre(*cell)
        self.assertNotEqual(was, now)

        self._click(now)
        self.assertTrue(self.game.is_item_selected(item))

        self.game._clear_toolbox_selection()
        self._click(was)
        self.assertFalse(self.game.is_item_selected(item))


class BlockGeometryUnderTheCameraTests(GameTestCase):
    """A panned board carries every block's ART, not just its rect.

    A block caches the points it is drawn from when it is built (see
    Block._refresh_geometry — the slope's triangle, the drain's walls, the
    corner's legs ...), and the drawing code draws those cached points rather
    than the rect. So drawing a block with only its rect moved left every shape
    that draws from the cache standing at its WORLD square while the board moved
    around it (user report: "some blocks do not move to the position they are
    supposed to be in when the player moves the board around"). The fix is
    Block.translate_geometry, and these tests pin both halves of it: the art
    lands on the square the camera shows, and the cache it is drawn from is
    exactly a rebuild at the moved rect.
    """

    CELL = (3, 2)

    def _art_pixels(self, square, background):
        """The pixels of SQUARE painted over the background colour."""
        patch = self.game.screen.subsurface(square)
        pixels = main.pygame.surfarray.array3d(patch).reshape(-1, 3)
        return int((pixels != background).any(axis=1).sum())

    def test_every_shape_is_drawn_where_the_camera_shows_it(self):
        game = self.game
        background = (1, 2, 3)
        game.pan_board(-96, -64)
        shown = main.pygame.Rect(*game.cell_to_screen(*self.CELL),
                                 main.GRID_SIZE, main.GRID_SIZE)
        world = game._board_cell_rect(*self.CELL)
        self.assertNotEqual(shown.topleft, world.topleft)

        for shape in main.Shape.ORDER:
            with self.subTest(shape=main.Shape.name(shape)):
                block = main.Block(*self.CELL, shape=shape,
                                   scorer=main.Scorer.CHIPS_ADD,
                                   scorer_amount=1)
                game.screen.fill(background)
                main.ui._draw_block_camera(game, block)

                self.assertGreater(self._art_pixels(shown, background), 0,
                                   "nothing was drawn on the square")
                self.assertEqual(self._art_pixels(world, background), 0,
                                 "the art was left standing at its world square")

    def test_every_shape_is_drawn_where_the_camera_shows_it_at_an_angle(self):
        # A rotated shape's points come out of the same cache (rotated about the
        # rect's centre), so a turned block has to follow the board too.
        game = self.game
        background = (1, 2, 3)
        game.pan_board(64, 96)
        shown = main.pygame.Rect(*game.cell_to_screen(*self.CELL),
                                 main.GRID_SIZE, main.GRID_SIZE)
        world = game._board_cell_rect(*self.CELL)

        for shape in main.Shape.ORDER:
            with self.subTest(shape=main.Shape.name(shape)):
                block = main.Block(*self.CELL, shape=shape, angle=90,
                                   effect=main.Effect.ROTATE,
                                   scorer=main.Scorer.CHIPS_ADD,
                                   scorer_amount=1)
                game.screen.fill(background)
                main.ui._draw_block_camera(game, block)

                self.assertGreater(self._art_pixels(shown.inflate(8, 8),
                                                    background), 0)
                self.assertEqual(self._art_pixels(world, background), 0)

    def _built(self, shape):
        return main.Block(*self.CELL, shape=shape, effect=main.Effect.ROTATE,
                          scorer=main.Scorer.CHIPS_ADD, scorer_amount=1)

    @staticmethod
    def _values(block):
        """Every cached geometric value the block carries, by attribute name."""
        return {name: getattr(block, name) for name in dir(block)
                if name.startswith("get_")}

    def _assert_near(self, actual, expected, message):
        """Assert two cached values are the same places (a hair of float slop)."""
        actual, expected = self._flat(actual), self._flat(expected)
        self.assertEqual(len(actual), len(expected), message)
        for got, want in zip(actual, expected):
            self.assertAlmostEqual(got, want, places=6, msg=message)

    @staticmethod
    def _flat(value):
        """A cached value as one list of numbers (a rect, a point, a polygon...)."""
        if isinstance(value, main.pygame.Rect):
            return [value.left, value.top, value.width, value.height]
        if hasattr(value, "ravel"):
            return [float(number) for number in value.ravel()]
        if isinstance(value, (list, tuple)):
            flat = []
            for part in value:
                flat += BlockGeometryUnderTheCameraTests._flat(part)
            return flat
        return [float(value)]

    def test_translating_the_geometry_is_a_rebuild_at_the_moved_rect(self):
        # Rotating about the rect's centre commutes with translating the rect,
        # so shifting the cache has to give exactly what rebuilding it at the
        # moved rect gives — that is what makes the cheap shift safe.
        for shape in main.Shape.ORDER:
            for camera in ((96, 64), (-37, 21)):
                with self.subTest(shape=main.Shape.name(shape), camera=camera):
                    rebuilt = self._built(shape)
                    rebuilt.rect.move_ip(*camera)
                    rebuilt._refresh_geometry()
                    shifted = self._built(shape)
                    shifted.translate_geometry(*camera)

                    want, got = self._values(rebuilt), self._values(shifted)
                    self.assertEqual(sorted(want), sorted(got))
                    for name in want:
                        self._assert_near(got[name], want[name],
                                          f"{name} at camera {camera}")

    def test_every_cached_place_moves_and_the_directions_do_not(self):
        # The completeness guard: whatever a rebuild at a moved rect changes IS
        # a place, so translating has to change it too — a new piece of cached
        # geometry cannot be left behind by a forgotten list entry.
        for shape in main.Shape.ORDER:
            with self.subTest(shape=main.Shape.name(shape)):
                original = self._values(self._built(shape))
                rebuilt = self._built(shape)
                rebuilt.rect.move_ip(48, -32)
                rebuilt._refresh_geometry()
                moved = self._values(rebuilt)
                block = self._built(shape)
                block.translate_geometry(48, -32)
                shifted = self._values(block)

                for name, before in original.items():
                    place = self._flat(before) != self._flat(moved[name])
                    if place:
                        self._assert_near(shifted[name], moved[name],
                                          f"{name} did not move with the rect")
                    else:
                        self._assert_near(shifted[name], before,
                                          f"{name} is a direction, not a place")

    def test_the_cache_comes_back_where_it_was(self):
        # The camera is only a view: drawing a block where the camera shows it
        # must leave every cached point where the simulation put it (to within a
        # float's last bit), so panning can never walk a block's geometry.
        for shape in main.Shape.ORDER:
            with self.subTest(shape=main.Shape.name(shape)):
                block = self._built(shape)
                before = self._values(block)
                for camera in ((96, 64), (-96, -64), (13, 7), (0, 0)):
                    block.translate_geometry(-camera[0], -camera[1])
                    block.translate_geometry(camera[0], camera[1])
                for name, value in before.items():
                    self._assert_near(getattr(block, name), value,
                                      f"{name} drifted")

    @staticmethod
    def _changed(before, after, rect):
        """How many pixels of RECT differ between two frames."""
        first = main.pygame.surfarray.array3d(
            before.subsurface(rect)).reshape(-1, 3)
        second = main.pygame.surfarray.array3d(
            after.subsurface(rect)).reshape(-1, 3)
        return int((first != second).any(axis=1).sum())

    def test_the_whole_frame_carries_a_panned_block_along(self):
        # The end of the story: drawn the way the game draws a frame, the block
        # lands on the square the camera shows and nothing is left at the square
        # it stands on in world pixels.
        game = self.game
        cell = (6, 4)
        game._unlock_cell(*cell)          # already open in some set-ups
        self.assertFalse(game.is_cell_locked(*cell))
        self.assertIsNone(game.item_at_cell(cell))
        self.assertNotIn(cell, game.grid)
        game.pan_board(-96, -64)

        main.ui.draw(game)
        empty = game.screen.copy()
        game.grid[cell] = main.Block(*cell, shape=main.Shape.SAWTOOTH,
                                     scorer=main.Scorer.CHIPS_ADD,
                                     scorer_amount=1)
        main.ui.draw(game)

        shown = main.pygame.Rect(*game.cell_to_screen(*cell),
                                 main.GRID_SIZE, main.GRID_SIZE)
        world = game._board_cell_rect(*cell)
        self.assertGreater(self._changed(empty, game.screen, shown), 0,
                           "the block was not drawn on its square")
        self.assertEqual(self._changed(empty, game.screen, world), 0,
                         "the block was left at its world square")


class InfiniteBoardTests(GameTestCase):
    """The board goes on for ever; the window is only what the player sees."""

    def test_a_square_far_outside_the_window_can_be_unlocked_and_used(self):
        far = (-7, 31)
        self.assertTrue(self.game.is_cell_locked(*far))
        self.assertTrue(self.game._unlock_cell(*far))
        self.assertFalse(self.game.is_cell_locked(*far))
        item = main.Component.shape_component(main.Shape.PIPE)
        self.game.toolbox.add(item)

        self.assertTrue(self.game._move_item_to(item, *far))

        self.assertEqual(self.game.item_cell(item), far)
        self.assertIs(self.game.item_at_cell(far), item)

    def test_an_item_can_lie_on_any_unlocked_square_at_all(self):
        # No range check: the square of a block or an item is any pair of ints.
        block = main.Block(-2, 40, scorer=main.Scorer.CHIPS_ADD)
        self.assertEqual(self.game.item_cell(block), (-2, 40))
        item = main.CardItem(main.Card.GARDEN, 36)
        self.game.set_item_cell(item, (-9, -9))
        self.assertEqual(self.game.item_cell(item), (-9, -9))

    def test_the_walls_are_only_the_locked_frontier(self):
        # An infinite board cannot be walled all at once: the only locked squares
        # a marble can reach are the ones touching the unlocked region.
        walls = self.game._board_wall_blocks()
        self.assertEqual({(w.x, w.y) for w in walls},
                         set(self.game._locked_adjacent_cells()))
        self.assertLess(len(walls), main.GRID_WIDTH * main.GRID_HEIGHT)

    def test_the_marble_is_clamped_to_the_unlocked_region(self):
        self.game.unlocked_cells = {(4, 4)}
        self.game._board_walls_dirty = True
        bounds = self.game.board_pixel_bounds()
        self.assertEqual(bounds[2:], (main.GRID_SIZE, main.GRID_SIZE))
        # The clamp sits outside that: phasing into the wall around it is what
        # the Intangible and Matrix cards pay for.
        padded = self.game.board_pixel_bounds(pad=2)
        self.assertEqual(padded[2:], (5 * main.GRID_SIZE, 5 * main.GRID_SIZE))


class VoidTests(GameTestCase):
    """A marble that gets out of the board falls for ever, until the player says R.

    User report: "When the marble has the phase effect and is falling through
    locked board squares, it stops at a certain point, even though it isn't
    colliding with anything. It shouldn't do this" — and the rule the player
    wants instead: "Nothing should happen. it should keep falling into the void
    indefinitely until the player presses 'r' to restart the roll."

    The void is every LOCKED square (see Game._board_wall_blocks): no block, no
    floor, and — now — no clamp either. An ordinary marble never gets out there
    (the frontier wall is solid); the Phase effect is what carries one through.
    """

    ISLAND = ((5, 5), (5, 6), (6, 5), (6, 6))

    def _island(self):
        """A tiny unlocked region the marble can fall out of."""
        self.game.unlocked_cells = set(self.ISLAND)
        self.game._board_walls_dirty = True
        self.game.run_active = True
        self.game.reset_camera()

    def _drop(self, cell, phase=0.0):
        """A marble at the centre of ``cell``, falling towards the void."""
        x, y = self.game.cell_to_screen(*cell)
        marble = main.Marble(x + main.GRID_SIZE // 2, y + main.GRID_SIZE // 2)
        marble.position = np.array([x + main.GRID_SIZE / 2,
                                    y + main.GRID_SIZE / 2], dtype=float)
        marble.velocity = np.array([0.0, 300.0])
        marble.phase_timer = phase
        self.game.marbles.append(marble)
        return marble

    def test_a_square_outside_the_unlocked_region_is_adrift(self):
        self._island()
        on_board = self._drop((5, 5))
        self.assertFalse(self.game._marble_adrift(on_board))
        # One square below the island is a locked square — the void.
        on_board.position = np.array([on_board.position[0],
                                      self.game.cell_to_screen(0, 8)[1] + 20.0])
        self.assertTrue(self.game._marble_adrift(on_board))

    def test_a_marble_on_the_board_is_still_held_by_its_bounds(self):
        # Nothing changes for a marble still inside the region.
        self._island()
        marble = self._drop((5, 5))
        self.game.update()
        self.assertEqual(tuple(marble.bounds), self.game.board_pixel_bounds(pad=2))

    def test_an_adrift_marble_is_not_clamped_at_all(self):
        # The engine has one answer to "out in the void": leave it alone.
        marble = main.Marble(300, 5000)
        marble.velocity = np.array([12.0, 500.0])
        marble.bounds = main.UNBOUNDED
        marble.physics.keep_in_bounds(marble)
        self.assertEqual(float(marble.position[1]), 5000.0)
        self.assertEqual(float(marble.velocity[1]), 500.0)
        self.assertTrue(np.array_equal(marble.velocity, [12.0, 500.0]))

    def test_a_phasing_marble_keeps_falling_through_the_void(self):
        self._island()
        marble = self._drop((5, 5), phase=main.PHASE_DURATION)
        bounds = self.game.board_pixel_bounds(pad=2)
        for _ in range(90):
            self.game.update()
        self.assertTrue(self.game._marble_adrift(marble))
        self.assertEqual(marble.bounds, main.UNBOUNDED)
        # Past the clamp it used to stop dead at...
        for _ in range(90):
            self.game.update()
        self.assertGreater(marble.position[1], bounds[1] + bounds[3])
        # ...and still going, a second later.
        falling_from = float(marble.position[1])
        for _ in range(60):
            self.game.update()
        self.assertGreater(float(marble.position[1]), falling_from + main.GRID_SIZE)
        self.assertGreater(float(marble.velocity[1]), 0.0)

    def test_the_walls_are_dropped_only_for_a_marble_out_in_the_void(self):
        # The lock is a one-way gate: a marble already out in the void meets no
        # wall, a marble still on the board meets all of them (user request).
        self._island()
        on_board = self._drop((5, 5))
        adrift = self._drop((4, 5))          # a locked square beside the island
        self.assertFalse(self.game._marble_adrift(on_board))
        self.assertTrue(self.game._marble_adrift(adrift))

        def walls(blocks):
            return [b for b in blocks if getattr(b, "is_board_wall", False)]

        kept = self.game._marble_sim_blocks(on_board)
        let_through = self.game._marble_sim_blocks(adrift)

        self.assertTrue(walls(kept))
        self.assertEqual(walls(let_through), [])
        # ...and every other block is still there for it.
        self.assertEqual(walls(kept) + walls(let_through),
                         self.game._board_wall_blocks())
        self.assertEqual(let_through, self.game.board_blocks())

    def test_a_marble_out_in_the_void_comes_back_through_the_wall(self):
        # User request: "the marble can go into an unlocked board square". A
        # marble adrift two squares left of the island — out where the frontier
        # walls do not stand — drifting back at the board is let through the
        # wall and lands on it (without the gate the wall stopped it dead and it
        # fell for ever).
        self._island()
        marble = self._drop((3, 5))
        marble.velocity = np.array([500.0, 0.0])
        self.assertTrue(self.game._marble_adrift(marble))

        for _ in range(12):
            self.game.update()

        self.assertFalse(self.game._marble_adrift(marble))
        # ...and it stays there: the wall is solid again now it is on the board,
        # so it lands on the island's own floor instead of rolling back out.
        for _ in range(120):
            self.game.update()
        self.assertFalse(self.game._marble_adrift(marble))

    def test_a_marble_on_the_board_cannot_leave_through_the_wall(self):
        # The other half of the gate (user request: "but cannot go from an
        # unlocked board square to inside a locked board square (unless it has
        # the phase effect)"): with no phase on it, the wall is solid.
        self._island()
        marble = self._drop((5, 5))
        marble.velocity = np.array([-500.0, 0.0])

        for _ in range(120):
            self.game.update()

        self.assertFalse(self.game._marble_adrift(marble))

    def test_r_is_what_brings_the_roll_back_from_the_void(self):
        self._island()
        self._drop((5, 5), phase=main.PHASE_DURATION)
        self.game._roll_undo = self.game._roll_snapshot()
        self.game._roll_undo_done = False
        for _ in range(90):
            self.game.update()
        self.assertTrue(self.game.marbles)          # still out there...
        self.assertTrue(self.game.run_active)
        self.assertTrue(self.game.reset_roll())     # ...until the player says R
        self.assertEqual(self.game.marbles, [])
        self.assertFalse(self.game.run_active)


class TopBarTests(GameTestCase):
    """The game's furniture floats over the board as plates, not as a bar.

    User request: "Make each part of the top bar an overlay over the board
    instead of a separate section, so each part of the top bar should have a gap
    between it and the edge of the screen."
    """

    def _cell_centre(self, gx, gy):
        x, y = self.game.cell_to_screen(gx, gy)
        return (x + main.GRID_SIZE // 2, y + main.GRID_SIZE // 2)

    def _plates(self):
        """The bar's plates, name -> rect (the bar's three sections, in order)."""
        return {"stats": main.TOP_BAR_LEFT_RECT,
                "score": main.TOP_BAR_MIDDLE_RECT,
                "trial and buttons": main.TOP_BAR_RIGHT_RECT}

    def test_the_board_fills_the_whole_window(self):
        # The bar no longer takes a strip off the top: the board has the whole
        # screen and the plates are drawn over it.
        view = self.game.board_viewport()
        self.assertEqual((view.left, view.top), (0, 0))
        self.assertEqual((view.width, view.height),
                         (main.SCREEN_WIDTH, main.SCREEN_HEIGHT))
        self.assertEqual(main.MARBLE_BOX_COORDS,
                         (0, 0, main.SCREEN_WIDTH, main.SCREEN_HEIGHT))

    def test_the_furniture_sits_on_the_plates(self):
        owners = {
            "trial box": (main.TRIAL_BOX_RECT, "trial and buttons"),
            "main menu": (main.RETURN_TO_MENU_BUTTON_RECT, "trial and buttons"),
            "deck": (main.DECK_BUTTON_RECT, "trial and buttons"),
            "board unit": (main.BOARD_UNIT_BUTTON_RECT, "trial and buttons"),
            "unlock": (main.UNLOCK_BUTTON_RECT, "trial and buttons"),
        }
        plates = self._plates()
        for name, (rect, plate) in owners.items():
            with self.subTest(piece=name):
                self.assertTrue(plates[plate].contains(rect), (name, rect))
        for index, rect in enumerate(main.STAT_BOX_RECTS):
            with self.subTest(stat=index):
                self.assertTrue(plates["stats"].contains(rect), rect)
        for index, rect in enumerate(main.SCORE_BOX_RECTS):
            with self.subTest(score=index):
                self.assertTrue(plates["score"].contains(rect), rect)

    def test_every_plate_keeps_a_gap_to_the_screen_edges(self):
        # "each part of the top bar should have a gap between it and the edge of
        # the screen" — the marble column too, which is the board's own plate in
        # the bottom-right corner.
        plates = dict(self._plates())
        plates["marbles"] = main.MARBLE_COLUMN_RECT
        for name, rect in plates.items():
            with self.subTest(plate=name):
                self.assertGreaterEqual(rect.left, main.PANEL_GAP, rect)
                self.assertGreaterEqual(rect.top, main.PANEL_GAP, rect)
                self.assertLessEqual(rect.right,
                                     main.SCREEN_WIDTH - main.PANEL_GAP, rect)
                self.assertLessEqual(rect.bottom,
                                     main.SCREEN_HEIGHT - main.PANEL_GAP, rect)

    def test_the_three_plates_keep_their_reading_order(self):
        # Left, middle, right across the top of the screen, each clear of the
        # next by the gap the plates keep from the screen's edges.
        left, middle, right = (main.TOP_BAR_LEFT_RECT, main.TOP_BAR_MIDDLE_RECT,
                               main.TOP_BAR_RIGHT_RECT)
        self.assertEqual(left.left, main.PANEL_GAP)
        self.assertEqual(right.right, main.SCREEN_WIDTH - main.PANEL_GAP)
        self.assertLessEqual(left.right + main.PANEL_GAP, middle.left)
        self.assertLessEqual(middle.right + main.PANEL_GAP, right.left)
        for plate in (left, middle, right):
            self.assertEqual(plate.top, main.PANEL_GAP, plate)

    def test_no_two_plates_overlap(self):
        plates = dict(self._plates())
        plates["marbles"] = main.MARBLE_COLUMN_RECT
        plates["action upgrade"] = main.ACTION_UPGRADE_RECT
        plates["home"] = main.HOME_BUTTON_RECT
        plates["roll speed"] = main.ROLL_SPEED_BUTTON_RECT
        for name, rect in plates.items():
            for other, rect2 in plates.items():
                if other == name:
                    continue
                with self.subTest(plate=name, other=other):
                    self.assertFalse(rect.colliderect(rect2), (name, other))

    def test_the_round_box_is_gone(self):
        # User request: "Remove the 'round' box ui." The ROLL box is added in
        # its place (user request: show which roll the player is on).
        self.assertEqual(len(main.ui.STAT_BOXES), 6)
        self.assertEqual([label for _key, label in main.ui.STAT_BOXES],
                         ["CASH", "LAST RUN", "ENERGY", "FAILED", "LEVEL",
                          "ROLL"])

    def test_the_board_has_no_title(self):
        # User request: "Remove the board's label." Nothing draws it any more:
        # the hook that decided whether to show it is gone.
        self.assertFalse(hasattr(self.game, "_show_marble_box_title"))

    def test_a_locked_square_wears_the_backgrounds_pattern(self):
        g = self.game
        g._reset_board_to_start()
        main.ui.draw_background(g)
        behind = g.screen.get_at(self._cell_centre(0, 0))[:3]
        main.ui.draw_board(g)
        self.assertEqual(g.screen.get_at(self._cell_centre(0, 0))[:3], behind)


class ScorePanelTests(GameTestCase):
    """The score panel is the bar's middle plate, and it is always there."""

    def test_the_panel_is_always_drawn(self):
        # The panel used to drop in from above the screen and climb away again
        # when the roll ended; that mechanic is gone (user request: "Remove the
        # scoring display dropping-down mechanic"), so the run's numbers are on
        # screen between rolls as well as during them.
        game = self.game
        self.assertFalse(game.run_active)
        corner = (main.SCORE_PANEL_RECT.x + 4, main.SCORE_PANEL_RECT.y + 4)
        with mock.patch("main.pygame.mouse.get_pos", return_value=(5, 5)):
            game.screen.fill(main.BLACK)
            game.draw()
        self.assertEqual(tuple(game.screen.get_at(corner))[:3], main.BAR_COLOR)
        # ...and the nine boxes are inside it, reading in order.
        self.assertEqual(len(main.SCORE_BOX_RECTS), 9)
        for box in main.SCORE_BOX_RECTS:
            self.assertTrue(main.SCORE_PANEL_RECT.contains(box), box)

    def test_the_four_score_boxes_are_filled_with_visible_text(self):
        expected = {
            "chips": (main.GREEN, main.BLACK),
            "mult": (main.BLUE, main.WHITE),
            "total": (main.WHITE, main.BLACK),
            "required": (main.RED, main.BLACK),
        }
        for index, key in enumerate(
                main.ui.score_box_key(i) for i in range(9)):
            if key not in expected:
                continue
            with self.subTest(box=key):
                background, text_colour = expected[key]
                self.assertEqual(main.ui.score_box_style(key),
                                 (background, text_colour))
                self.game.screen.fill(main.BLACK)
                main.ui.draw_score_box(self.game, index)
                rect = main.SCORE_BOX_RECTS[index]
                self.assertEqual(
                    tuple(self.game.screen.get_at(
                        (rect.left + 3, rect.centery)))[:3],
                    tuple(background)[:3])
                self.assertTrue(any(
                    tuple(self.game.screen.get_at((x, y)))[:3]
                    == tuple(text_colour)[:3]
                    for x in range(rect.left + 2, rect.right - 2)
                    for y in range(rect.top + 2, rect.bottom - 2)))

    def test_the_plate_takes_the_clicks(self):
        game = self.game
        for panel in (main.TOP_BAR_LEFT_RECT, main.SCORE_PANEL_RECT,
                      main.TOP_BAR_RIGHT_RECT, main.MARBLE_COLUMN_RECT):
            with self.subTest(panel=panel):
                self.assertEqual(game.hud_panel_at(panel.center),
                                 main.pygame.Rect(panel))
        # The board between them is the player's.
        self.assertIsNone(game.hud_panel_at((main.SCREEN_WIDTH // 2,
                                             main.SCREEN_HEIGHT - 20)))

    def test_a_click_on_a_panel_never_reaches_the_board(self):
        # A block in hand clicking a panel is not a build: the panel's own
        # widgets get the press and nothing else does.
        game = self.game
        game.toolbox.items.clear()
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 10, 20, "B")
        game.toolbox.add(block)
        game._equip_block(block)
        before = dict(game.grid)

        self._click(main.TOP_BAR_LEFT_RECT.center)

        self.assertEqual(game.grid, before)   # nothing was built on the board


class CompactTopBarTests(GameTestCase):
    """The bar is COMPACT: three sections, a third less tall than it used to be
    (user requests: "make the top bar more compact ... and making the top bar's
    height smaller", "Reorganize the top bar into 3 sections: left, middle, and
    right", "the top bar should be at least 30% less tall after this change")."""

    def _pieces(self):
        """The bar's laid-out pieces, name -> rect (everything but the boxes)."""
        return {"deck": main.DECK_BUTTON_RECT,
                "board unit": main.BOARD_UNIT_BUTTON_RECT,
                "unlock": main.UNLOCK_BUTTON_RECT,
                "main menu": main.RETURN_TO_MENU_BUTTON_RECT,
                "trial": main.TRIAL_BOX_RECT,
                "marble column": main.MARBLE_COLUMN_RECT}

    def test_the_plates_are_a_third_shorter(self):
        # The bar they replaced was 160 px; the plates are shorter still — and
        # they no longer take a strip off the board, which is the whole window
        # (see TopBarTests.test_the_board_fills_the_whole_window).
        self.assertLessEqual(main.TOP_BAR_HEIGHT, 160 * 0.7)
        self.assertEqual(self.game.board_viewport().top, 0)

    def test_every_piece_sits_inside_a_plate(self):
        plates = (main.TOP_BAR_LEFT_RECT, main.TOP_BAR_MIDDLE_RECT,
                  main.TOP_BAR_RIGHT_RECT, main.MARBLE_COLUMN_RECT)
        pieces = dict(self._pieces())
        pieces.update({f"stat {index}": rect
                       for index, rect in enumerate(main.STAT_BOX_RECTS)})
        pieces.update({f"score {index}": rect
                       for index, rect in enumerate(main.SCORE_BOX_RECTS)})
        for name, rect in pieces.items():
            with self.subTest(piece=name):
                self.assertTrue(any(plate.contains(rect) for plate in plates),
                                (name, rect))

    def test_no_two_pieces_overlap(self):
        pieces = dict(self._pieces())
        pieces.update({f"stat {index}": rect
                       for index, rect in enumerate(main.STAT_BOX_RECTS)})
        pieces.update({f"score {index}": rect
                       for index, rect in enumerate(main.SCORE_BOX_RECTS)})
        for name, rect in pieces.items():
            for other, rect2 in pieces.items():
                if other == name:
                    continue
                with self.subTest(piece=name, other=other):
                    self.assertFalse(rect.colliderect(rect2), (name, other))

    def test_the_six_boxes_are_one_row_of_equal_size(self):
        # User request: "Above the marble area, put 6 boxes of equal size ... In
        # order from left to right the boxes should contain: current cash, last
        # run cash gained, [current energy]/[max energy], number of runs failed
        # so far, current level, current round" — five of them now (user request:
        # "Remove the 'round' box ui") plus ROLL, standing in the left plate
        # that floats over the board's top-left corner.
        boxes = [main.pygame.Rect(rect) for rect in main.STAT_BOX_RECTS]
        self.assertEqual(len(boxes), 6)
        self.assertEqual({box.size for box in boxes}, {boxes[0].size})
        self.assertEqual([box.left for box in boxes],
                         sorted(box.left for box in boxes))
        # One row: every box shares its top, and the row sits inside the plate.
        self.assertEqual(len({box.top for box in boxes}), 1)
        for box in boxes:
            self.assertTrue(main.TOP_BAR_LEFT_RECT.contains(box), box)
        self.assertEqual([main.ui.stat_box_key(index) for index in range(6)],
                         ["cash", "last_run", "energy", "failures", "level",
                          "roll"])

    def test_the_nine_score_boxes_are_equal_and_in_reading_order(self):
        # User requests: "separate each part of the display into organized boxes:
        # these are distance, time, chips, mult, total score, required score,
        # distance score, time score, and uniqueness score", and then "Make the
        # top row of the middle section in the top bar have the following order:
        # distance, required score, time. the middle row should have the
        # following order: chips, total score, mult."
        boxes = [main.pygame.Rect(rect) for rect in main.SCORE_BOX_RECTS]
        self.assertEqual(len(boxes), 9)
        self.assertEqual({box.size for box in boxes}, {boxes[0].size})
        self.assertEqual([main.ui.score_box_key(index) for index in range(9)],
                         ["distance", "required", "time",
                          "chips", "total", "mult",
                          "distance_score", "time_score", "unique_score"])
        # Reading order: left to right, then down.
        self.assertEqual([box.top for box in boxes[:3]], [boxes[0].top] * 3)
        self.assertLess(boxes[0].top, boxes[3].top)
        self.assertLess(boxes[3].top, boxes[6].top)
        self.assertEqual([box.left for box in boxes[:3]],
                         sorted(box.left for box in boxes[:3]))
        # ...and the whole display is the middle section.
        for box in boxes:
            self.assertTrue(main.TOP_BAR_MIDDLE_RECT.contains(box), box)

    def test_the_count_sits_beside_the_columns_front_slot(self):
        # The marble count ("9/15") is painted to the LEFT of the vertical tube,
        # level with the marble the next T rolls — the bottom one (see
        # ui.draw_marble_column).
        column = main.MARBLE_COLUMN_RECT
        game = self.game
        front = game.marble_column.slot_rect(0)
        right_edge = column.left - 22            # where the count ends
        self.assertLess(right_edge, column.left)
        self.assertEqual(front.centery, column.bottom - main.MARBLE_COLUMN_PAD
                         - main.MARBLE_COLUMN_SLOT // 2)
        # ...and the count really is painted there, clear of the screen's edge.
        caption = game.tiny_font.render("15/15", True, main.MARBLE_TRAY_COLOR)
        self.assertGreaterEqual(right_edge - caption.get_width(), main.PANEL_GAP)
        with mock.patch("main.pygame.mouse.get_pos", return_value=(5, 5)):
            game.screen.fill(main.BLACK)
            game.draw()
        seen = {tuple(game.screen.get_at((x, y)))[:3]
                for x in range(right_edge - caption.get_width(), right_edge)
                for y in range(front.top, front.bottom)}
        self.assertIn(main.MARBLE_TRAY_COLOR, seen)

    def test_the_right_section_is_the_trial_and_three_rows(self):
        # User request: "the rightmost box contains the trial box and its left
        # half. In its right half, from the top, it contains the main menu
        # button, the deck view button, and the board square button, in that
        # order." The bottom row is the old board-square button split in two
        # (user request: "split the board square button into 2 buttons: one that
        # buys a board square, and the other that unlocks board squares when
        # toggled"), so it is two halves side by side.
        section = main.TOP_BAR_RIGHT_RECT
        trial = main.TRIAL_BOX_RECT
        rows = [[main.RETURN_TO_MENU_BUTTON_RECT],
                [main.DECK_BUTTON_RECT],
                [main.BOARD_UNIT_BUTTON_RECT, main.UNLOCK_BUTTON_RECT]]
        buttons = [rect for row in rows for rect in row]
        self.assertTrue(section.contains(trial), trial)
        self.assertLessEqual(trial.right, rows[0][0].left)
        self.assertGreaterEqual(trial.height, main.TOP_BAR_HEIGHT - 8)
        # Stacked top to bottom, in that order; the top two rows are one button
        # each (same size), the bottom row is two equal halves of that width.
        tops = [row[0].top for row in rows]
        self.assertEqual(tops, sorted(tops))
        self.assertEqual(rows[0][0].size, rows[1][0].size)
        self.assertEqual(rows[2][0].size, rows[2][1].size)
        self.assertEqual(rows[2][0].width * 2 + 4, rows[1][0].width)
        for upper, lower in itertools.pairwise(rows):
            self.assertGreaterEqual(lower[0].top, upper[0].bottom)
        # The two halves share their row, one left of the other, with a gap.
        buy, unlock = rows[2]
        self.assertEqual(buy.top, unlock.top)
        self.assertLess(buy.right, unlock.left)
        self.assertLessEqual(unlock.right, section.right)
        self.assertLessEqual(buttons[-1].bottom, section.bottom)

    def test_the_bar_keeps_its_slot_grid(self):
        # The shelf's logical grid is a slot count, not the bar's height: the
        # bar got shorter, the number of slots a shelf deals into did not.
        self.assertEqual(main.SHOP_GRID_ROWS, 5)
        self.assertEqual(main.SHOP_GRID_COLS, 10)
