"""The board's zoom, and the HOME button that puts the view back.

User requests: "allow the player to zoom in and out of the board", "add a home
button below the board square button that sets the position and zoom to what it
was when the save was created" and "make zoom continuous instead of discrete.
When you zoom in, pixels become very grainy, so fix this."

The zoom is the run's own view setting (Game.zoom): the mouse wheel multiplies it
through the continuous range (see Game.zoom_by), the board is drawn at 1:1 into a
surface of Game.render_size() and smoothly scaled to the window (see
ui._draw_world), so the whole board zooms together while the HUD keeps its own
size.
"""

from tests.game_test_case import *  # noqa: F401,F403

# A spread of zooms to test the range with: the two ends and a few values that no
# ladder would ever have offered (the zoom is continuous).
SOME_ZOOMS = (main.ZOOM_MIN, 0.73, 1.0, 1.1, 1.37, main.ZOOM_MAX)


class ZoomTests(GameTestCase):
    """Zooming the board in and out, and what the board's coordinates mean."""

    def _wheel(self, notches, pos=None):
        """Turn the mouse wheel ``notches`` at ``pos`` (the play screen)."""
        pos = pos if pos is not None else (main.SCREEN_WIDTH // 2,
                                           main.SCREEN_HEIGHT // 2)
        event = mock.Mock()
        event.type = main.pygame.MOUSEWHEEL
        event.y = notches
        with mock.patch("main.pygame.mouse.get_pos", return_value=pos), \
             mock.patch("main.pygame.event.get", return_value=[event]):
            self.game.handle_events()

    def _screen_of(self, cell):
        """The screen point at the CENTRE of a board square, at this zoom."""
        x, y = self.game.cell_to_screen(*cell)
        half = max(1, round(main.GRID_SIZE * self.game.zoom / 2))
        return (x + half, y + half)

    def test_a_new_game_opens_at_the_default_zoom(self):
        self.assertEqual(self.game.zoom, main.ZOOM_DEFAULT)
        self.assertEqual(main.ZOOM_DEFAULT, 1.0)
        self.assertGreater(main.ZOOM_DEFAULT, main.ZOOM_MIN)
        self.assertLess(main.ZOOM_DEFAULT, main.ZOOM_MAX)
        # ...and an unzoomed board is drawn into the window itself.
        self.assertEqual(self.game.render_size(),
                         (main.SCREEN_WIDTH, main.SCREEN_HEIGHT))
        self.assertEqual(self.game.render_rect(), main.pygame.Rect(main.MARBLE_BOX_COORDS))

    def test_the_wheel_zooms_the_board_in_and_out(self):
        self._wheel(1)
        self.assertAlmostEqual(self.game.zoom, main.ZOOM_STEP, places=4)
        self._wheel(-1)
        self.assertAlmostEqual(self.game.zoom, 1.0, places=4)
        # Zooming out is the same factor the other way...
        self._wheel(-1)
        self.assertAlmostEqual(self.game.zoom, 1.0 / main.ZOOM_STEP, places=4)
        # ...and the range stops at both ends rather than wrapping or overrunning.
        for _ in range(40):
            self._wheel(-1)
        self.assertEqual(self.game.zoom, main.ZOOM_MIN)
        for _ in range(40):
            self._wheel(1)
        self.assertEqual(self.game.zoom, main.ZOOM_MAX)

    def test_the_zoom_is_continuous(self):
        # User request: "make zoom continuous instead of discrete." There is no
        # ladder of levels to snap to: the wheel multiplies the zoom by
        # ZOOM_STEP, so every notch lands somewhere new, and set_zoom keeps the
        # number it is handed.
        self.game.set_zoom(1.37)
        self.assertEqual(self.game.zoom, 1.37)
        self.game.set_zoom(0.6125)
        self.assertEqual(self.game.zoom, 0.6125)
        # A run of notches gives a run of different zooms, none of them a stop
        # on any fixed ladder.
        self.game.set_zoom(1.0, anchor=(0, 0))
        seen = []
        for _ in range(4):
            self.game.zoom_by(1, anchor=(0, 0))
            seen.append(self.game.zoom)
        self.assertEqual(len(set(seen)), 4, seen)
        self.assertAlmostEqual(seen[-1], 1.0 * main.ZOOM_STEP ** 4, places=3)
        # The range clamps whatever set_zoom is handed.
        self.game.set_zoom(main.ZOOM_MIN - 1)
        self.assertEqual(self.game.zoom, main.ZOOM_MIN)
        self.game.set_zoom(main.ZOOM_MAX + 1)
        self.assertEqual(self.game.zoom, main.ZOOM_MAX)

    def test_the_render_surface_follows_any_zoom(self):
        # The board is drawn at 1:1 and scaled to the window (see _draw_world),
        # so the surface it is drawn into is the window divided by the zoom —
        # whole pixels, whatever zoom the wheel stopped at.
        for zoom in SOME_ZOOMS:
            with self.subTest(zoom=zoom):
                self.game.set_zoom(zoom)
                self.assertEqual(
                    self.game.render_size(),
                    (max(1, round(main.SCREEN_WIDTH / zoom)),
                     max(1, round(main.SCREEN_HEIGHT / zoom))))

    def test_zooming_keeps_the_square_under_the_cursor_still(self):
        anchor = (main.SCREEN_WIDTH // 3, main.SCREEN_HEIGHT // 3)
        # The world point the cursor is over, in board pixels.
        def under_cursor():
            return (self.game.camera[0] + anchor[0] / self.game.zoom,
                    self.game.camera[1] + anchor[1] / self.game.zoom)

        before = under_cursor()
        self.game.zoom_by(1, anchor=anchor)
        after = under_cursor()
        # ...within the pixel the camera is rounded to.
        self.assertAlmostEqual(before[0], after[0], delta=1)
        self.assertAlmostEqual(before[1], after[1], delta=1)

    def test_screen_and_cell_conversions_agree_at_every_zoom(self):
        for zoom in SOME_ZOOMS:
            with self.subTest(zoom=zoom):
                self.game.set_zoom(zoom)
                self.game.camera = (0, 0)
                for cell in ((0, 0), (5, 3), (-4, 9)):
                    self.assertEqual(
                        self.game.screen_to_cell(self._screen_of(cell)), cell)

    def test_an_item_is_clicked_where_the_zoomed_board_draws_it(self):
        self.game.set_zoom(2.0, anchor=(0, 0))
        self.game.camera = (0, 0)
        item, pos = next(
            (item, self._screen_of(self.game.item_cell(item)))
            for item in self.game.owned_items()
            if self.game.item_cell(item) is not None
            and self.game.board_viewport().collidepoint(
                self._screen_of(self.game.item_cell(item)))
            and self.game.hud_panel_at(
                self._screen_of(self.game.item_cell(item))) is None)

        self._click(pos)

        self.assertTrue(self.game.is_item_selected(item))

    def test_dragging_a_zoomed_board_moves_it_by_the_screen_delta(self):
        for zoom in (2.0, 0.5):
            with self.subTest(zoom=zoom):
                self.game.set_zoom(zoom, anchor=(0, 0))
                self.game.camera = (0, 0)
                was = self.game.cell_to_screen(2, 2)
                self.game.pan_board(120, 60)
                now = self.game.cell_to_screen(2, 2)
                # The board follows the cursor 1:1 on screen whatever the zoom:
                # a screen pixel of drag moves the board by a screen pixel.
                self.assertEqual((now[0] - was[0], now[1] - was[1]), (120, 60))

    def test_visible_cells_cover_a_zoomed_out_board(self):
        # A zoomed-out board shows more squares than the window holds, so the
        # cells the board is drawn on come from the view's own size.
        self.game.set_zoom(0.5, anchor=(0, 0))
        self.game.camera = (0, 0)
        cells = self.game.visible_cells()
        width, height = self.game.render_size()
        self.assertEqual(len(cells), (width // main.GRID_SIZE + 2)
                         * (height // main.GRID_SIZE + 2))
        self.assertIn((0, 0), cells)
        self.assertIn((width // main.GRID_SIZE,
                       height // main.GRID_SIZE), cells)

    def test_the_home_view_is_the_default_view_of_a_new_game(self):
        self.assertEqual(self.game.home_camera, (0, 0))
        self.assertEqual(self.game.home_zoom, main.ZOOM_DEFAULT)
        self.assertTrue(self.game.at_home())


class ZoomedDrawingTests(GameTestCase):
    """A zoomed board really is drawn at its zoom, and the HUD is not."""

    CELL = (6, 6)

    def _draw_at(self, zoom):
        """Draw the frame at ``zoom`` with the camera at rest, and return it."""
        self.game.set_zoom(zoom, anchor=(0, 0))
        self.game.camera = (0, 0)
        self.game.screen.fill((0, 0, 0))
        with mock.patch("main.pygame.mouse.get_pos", return_value=(5, 5)):
            self.game.draw()
        return self.game.screen.copy()

    def _own_block(self):
        """One block of the player's own on a square clear of the HUD."""
        self.game.grid.clear()
        block = main.Block(*self.CELL, shape=main.Shape.SLOPE,
                           scorer=main.Scorer.CHIPS_ADD, scorer_amount=10)
        self.game.grid[self.CELL] = block
        return block

    def test_a_zoomed_in_board_is_scaled_smoothly_not_grainy(self):
        # User report: "When you zoom in, pixels become very grainy, so fix
        # this." The board is rendered at one pixel per world pixel and smoothly
        # scaled to the window (see ui._draw_world), so a zoomed-in block is a
        # blend of its colours rather than enlarged square pixels.
        self._own_block()
        one = self._draw_at(1.0)
        x, y = self.game.cell_to_screen(*self.CELL)
        art = one.subsurface(main.pygame.Rect(x, y, main.GRID_SIZE,
                                              main.GRID_SIZE))
        for zoom in (2.0, 1.37):
            with self.subTest(zoom=zoom):
                frame = self._draw_at(zoom)
                px, py = self.game.cell_to_screen(*self.CELL)
                size = round(main.GRID_SIZE * zoom)
                drawn = frame.subsurface(main.pygame.Rect(px, py, size, size))
                blocky = main.pygame.transform.scale(art, (size, size))
                self.assertNotEqual(
                    main.pygame.image.tostring(drawn, "RGB"),
                    main.pygame.image.tostring(blocky, "RGB"),
                    "the zoomed block was enlarged pixel by pixel")
                self.assertGreater(self._colours(drawn), self._colours(art),
                                   "no blended shades were drawn")

    def test_a_zoomed_out_board_is_a_smooth_shrink(self):
        self._own_block()
        one = self._draw_at(1.0)
        x, y = self.game.cell_to_screen(*self.CELL)
        art = one.subsurface(main.pygame.Rect(x, y, main.GRID_SIZE,
                                              main.GRID_SIZE))
        frame = self._draw_at(0.5)
        px, py = self.game.cell_to_screen(*self.CELL)
        size = round(main.GRID_SIZE * 0.5)
        drawn = frame.subsurface(main.pygame.Rect(px, py, size, size))
        expect = main.pygame.transform.smoothscale(art, (size, size))
        self.assertEqual(main.pygame.image.tostring(drawn, "RGB"),
                         main.pygame.image.tostring(expect, "RGB"))

    def _colours(self, surface):
        """How many distinct colours a surface holds."""
        width, height = surface.get_size()
        return len({tuple(surface.get_at((x, y)))[:3]
                    for x in range(width) for y in range(height)})

    def test_the_blocks_own_square_is_where_the_zoom_puts_it(self):
        self._own_block()
        self._draw_at(2.0)
        px, py = self.game.cell_to_screen(*self.CELL)
        size = 2 * main.GRID_SIZE
        # The block covers the doubled square...
        inside = {tuple(self.game.screen.get_at((px + dx, py + dy)))[:3]
                  for dx in range(2, size - 2, 4)
                  for dy in range(2, size - 2, 4)}
        self.assertTrue(inside)
        # ...and the square next to it is still the board's own fill.
        board = main.ui.panel_fill(self.game)
        self.assertEqual(tuple(self.game.screen.get_at((px - 2, py + 4)))[:3],
                         tuple(board))

    def test_the_hud_keeps_its_own_size_at_any_zoom(self):
        # The bar is drawn over the board, not with it: the score panel's plate
        # is the same rect and colour however far the board is zoomed.
        corner = (main.SCORE_PANEL_RECT.x + 4, main.SCORE_PANEL_RECT.y + 4)
        for zoom in (1.0, 2.0, 0.5):
            with self.subTest(zoom=zoom):
                self._draw_at(zoom)
                self.assertEqual(tuple(self.game.screen.get_at(corner))[:3],
                                 main.BAR_COLOR)

    def test_a_zoomed_board_still_draws_a_frame(self):
        # Nothing about the zoomed pass raises, and it paints the whole window:
        # the screen is filled with a colour of its own first, and none of that
        # colour is left showing around the scaled view. A locked board under a
        # trial is the biggest thing the pass paints (its pattern covers the
        # whole view), so it is the one that would show a gap.
        self.game.trials_enabled = True
        self.game.current_trial = main.Trial.SPEEDRUN
        self.game._reset_board_to_start()
        for zoom in SOME_ZOOMS:
            with self.subTest(zoom=zoom):
                self.game.set_zoom(zoom, anchor=(0, 0))
                self.game.camera = (0, 0)
                self.game.screen.fill((1, 2, 3))
                with mock.patch("main.pygame.mouse.get_pos",
                                return_value=(5, 5)):
                    self.game.draw()
                untouched = [
                    (x, y)
                    for x in range(0, main.SCREEN_WIDTH, 17)
                    for y in range(0, main.SCREEN_HEIGHT, 13)
                    if tuple(self.game.screen.get_at((x, y)))[:3] == (1, 2, 3)]
                self.assertEqual(untouched, [])


class HomeButtonTests(GameTestCase):
    """HOME: the view the save was created with, on a click."""

    def _away_from_home(self):
        self.game.pan_board(-240, -160)
        self.game.set_zoom(1.25, anchor=(0, 0))

    def test_a_click_puts_the_camera_and_the_zoom_back(self):
        self.game.title_screen = False
        self._away_from_home()
        self.assertNotEqual(self.game.camera, self.game.home_camera)
        self.assertNotEqual(self.game.zoom, self.game.home_zoom)
        self.assertFalse(self.game.at_home())

        self._click(main.HOME_BUTTON_RECT.center)

        self.assertEqual(self.game.camera, self.game.home_camera)
        self.assertEqual(self.game.zoom, self.game.home_zoom)
        self.assertTrue(self.game.at_home())

    def test_the_home_view_is_what_the_save_was_created_with(self):
        self.game.title_screen = False
        old_saves = save_system.SAVES_DIR
        save_system.SAVES_DIR = tempfile.mkdtemp()
        try:
            save_system.start_new_game_in_slot(self.game, 1)
            # A save begins at the default view, and that IS its home.
            self.assertEqual(self.game.camera, (0, 0))
            self.assertEqual(self.game.zoom, main.ZOOM_DEFAULT)
            self.assertEqual(self.game.home_camera, (0, 0))
            self.assertEqual(self.game.home_zoom, main.ZOOM_DEFAULT)

            self._away_from_home()
            self._click(main.HOME_BUTTON_RECT.center)

            self.assertEqual(self.game.camera, (0, 0))
            self.assertEqual(self.game.zoom, main.ZOOM_DEFAULT)
        finally:
            shutil.rmtree(save_system.SAVES_DIR, ignore_errors=True)
            save_system.SAVES_DIR = old_saves

    def test_the_home_view_rides_through_a_save(self):
        # Whatever the save was created with is what the loaded save's HOME
        # button goes back to.
        self.game.home_camera = (80, 40)
        self.game.home_zoom = 1.6
        self._away_from_home()

        fresh = main.Game()
        save_system._load_save_data(fresh, save_system._save_data(self.game), 1)

        self.assertEqual(fresh.home_camera, (80, 40))
        self.assertEqual(fresh.home_zoom, 1.6)
        # ...and the load opens on that view.
        self.assertEqual(fresh.camera, (80, 40))
        self.assertEqual(fresh.zoom, 1.6)
        fresh.set_zoom(0.5, anchor=(0, 0))
        fresh.go_home()
        self.assertEqual(fresh.camera, (80, 40))
        self.assertEqual(fresh.zoom, 1.6)

    def test_an_old_save_without_a_home_view_reads_as_the_default_one(self):
        data = save_system._save_data(self.game)
        data.pop("home_camera", None)
        data.pop("home_zoom", None)
        fresh = main.Game()

        save_system._load_save_data(fresh, data, 1)

        self.assertEqual(fresh.home_camera, (0, 0))
        self.assertEqual(fresh.home_zoom, main.ZOOM_DEFAULT)

    def test_the_button_sits_under_the_board_square_row(self):
        row = main.UNLOCK_BUTTON_RECT
        home = main.HOME_BUTTON_RECT
        self.assertGreaterEqual(home.top, row.bottom)
        self.assertLessEqual(home.right, main.SCREEN_WIDTH - main.PANEL_GAP)
        # It hangs outside the bar's right panel (which is full) and clear of
        # the tile that shares that strip of board.
        self.assertGreaterEqual(home.top, main.TOP_BAR_RIGHT_RECT.bottom)
        self.assertFalse(home.colliderect(main.ACTION_UPGRADE_RECT))
        self.assertFalse(home.colliderect(main.TOP_BAR_RIGHT_RECT))

    def test_the_button_says_the_zoom_it_goes_back_to(self):
        self.assertEqual(main.ui.home_button_label(self.game), "HOME 1x")
        self.game.home_zoom = 1.25
        self.assertEqual(main.ui.home_button_label(self.game), "HOME 1.25x")
        self.game.home_zoom = 0.8
        self.assertEqual(main.ui.home_button_label(self.game), "HOME 0.8x")
        # The zoom is continuous, so the button rounds what it prints.
        self.game.home_zoom = 1.331
        self.assertEqual(main.ui.home_button_label(self.game), "HOME 1.33x")

    def test_the_button_is_drawn(self):
        self.game.title_screen = False
        self._away_from_home()
        self.game.screen.fill(main.BLACK)
        with mock.patch("main.pygame.mouse.get_pos", return_value=(5, 5)):
            self.game.draw()
        # The lit button is gold: its frame, in the HOME button's own rect.
        rect = main.HOME_BUTTON_RECT
        found = any(
            all(abs(a - b) <= 30 for a, b in
                zip(tuple(self.game.screen.get_at((x, y)))[:3], main.YELLOW))
            for x in range(rect.left + 1, rect.right - 1)
            for y in range(rect.top + 1, rect.bottom - 1))
        self.assertTrue(found, "the HOME button was not drawn")


class ZoomedResetTests(GameTestCase):
    """Starting a fresh game puts the view (and its zoom) back at rest."""

    def test_a_new_game_resets_the_zoom(self):
        self.game.set_zoom(2.0, anchor=(0, 0))
        self.game.pan_board(-100, -100)
        self.assertNotEqual(self.game.zoom, 1.0)

        self.game._reset_board_to_start()

        self.assertEqual(self.game.zoom, main.ZOOM_DEFAULT)
        self.assertEqual(self.game.camera, (0, 0))
