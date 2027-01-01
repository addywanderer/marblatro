"""The board's zoom, and the HOME button that puts the view back.

User requests: "allow the player to zoom in and out of the board", "add a home
button below the board square button that sets the position and zoom to what it
was when the save was created", "make zoom continuous instead of discrete.
When you zoom in, pixels become very grainy, so fix this.", and "instead of
rendering the board at a normal size and then resizing it, render the board at
the intended size so that the board does not look grainy and made of pixels when
zoomed in, or blurry when zoomed out. then, remove the zoom in/out limits
(infinite zoom in or out)."

The zoom is the run's own view setting (Game.zoom): the mouse wheel multiplies it
with NO zoom-in or zoom-out limit (see Game.zoom_by), and the board is drawn at
the zoom's own resolution straight onto the window through ui.ScaledCanvas (see
ui._draw_world) — every shape rasterised at the zoom it is shown at, every icon
and line of text rebuilt at that size — while the HUD drawn after it keeps its
own size.
"""

from tests.game_test_case import *

# A spread of zooms to test the range with: values far past the old 0.5..2.0
# stops either way, and ones no ladder would ever have offered (the zoom is
# continuous and unlimited). The very small end is kept to a zoom at which a
# square is still several pixels wide, so screen<->square round trips are exact.
SOME_ZOOMS = (0.12, 0.37, 0.73, 1.0, 1.1, 1.37, 2.0, 6.5, 25.0)
# Zooms at the extremes the wheel really can reach: the board is still drawn.
EXTREME_ZOOMS = (0.01, 60.0)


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
        # ...and an unzoomed board is drawn straight onto the window itself.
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

    def test_the_wheel_has_no_zoom_limit_either_way(self):
        # User request: "remove the zoom in/out limits (infinite zoom in or
        # out)." Zooming in never stops: 40 notches go far past the old 2.0 stop
        # and the board is still zooming.
        for _ in range(40):
            self._wheel(1)
        zoomed_in = self.game.zoom
        self.assertGreater(zoomed_in, 2.0)
        self.assertAlmostEqual(zoomed_in, main.ZOOM_STEP ** 40, places=2)
        self._wheel(1)
        self.assertGreater(self.game.zoom, zoomed_in)
        # ...and zooming out never stops either, far below the old 0.5 stop.
        for _ in range(80):
            self._wheel(-1)
        zoomed_out = self.game.zoom
        self.assertLess(zoomed_out, 0.5)
        self._wheel(-1)
        self.assertLess(self.game.zoom, zoomed_out)
        # Kept to a handful of significant figures rather than drifting by the
        # last bits of a float every notch (the zoom is saved with the view).
        self.assertEqual(zoomed_out, float(f"{zoomed_out:.6g}"))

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
        # Any positive zoom is kept, however far outside the old 0.5..2.0 range.
        self.game.set_zoom(0.05)
        self.assertEqual(self.game.zoom, 0.05)
        self.game.set_zoom(42.0)
        self.assertEqual(self.game.zoom, 42.0)
        # A value that is not a positive number at all is refused rather than
        # breaking the view.
        for bad in (0, -1, float("nan"), float("inf")):
            self.game.set_zoom(bad)
            self.assertEqual(self.game.zoom, 42.0)

    def test_the_view_size_follows_any_zoom(self):
        # The board is drawn at the zoom's own resolution, so what the view
        # holds is the window divided by the zoom in world pixels.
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
        # A zoomed-out board shows more squares than the window holds; what the
        # board is drawn on is the squares the player has OPENED and the window
        # shows. The zoom has no limit, so the list is taken from the opened
        # region rather than from the (unbounded) rectangle of squares in view.
        self.game.set_zoom(0.5, anchor=(0, 0))
        self.game.camera = (0, 0)
        view = self.game.render_rect()
        cells = self.game.visible_cells()
        self.assertTrue(cells)
        for cell in cells:
            self.assertIn(cell, self.game.unlocked_cells)
            x, y = self.game.cell_to_screen(*cell)
            self.assertTrue(view.colliderect(
                main.pygame.Rect(x, y, main.GRID_SIZE, main.GRID_SIZE)))
        # Far past any old stop, the list is still the opened squares only.
        self.game.set_zoom(0.01, anchor=(0, 0))
        self.game.camera = (0, 0)
        self.assertLessEqual(len(self.game.visible_cells()),
                             len(self.game.unlocked_cells))
        self.assertTrue(self.game.visible_cells())

    def test_the_home_view_is_the_default_view_of_a_new_game(self):
        self.assertEqual(self.game.home_camera, (0, 0))
        self.assertEqual(self.game.home_zoom, main.ZOOM_DEFAULT)
        self.assertTrue(self.game.at_home())


class ZoomedDrawingTests(GameTestCase):
    """A zoomed board really is drawn at its zoom, and the HUD is not."""

    CELL = (6, 6)
    PLAIN_CELL = (2, 2)

    def _draw_at(self, zoom, cell=None):
        """Draw the frame at ``zoom`` and return it.

        With no ``cell`` the camera rests at (0, 0); with one, the camera is
        stood so that square sits in the middle of the window, clear of the HUD.
        """
        self.game.set_zoom(zoom, anchor=(0, 0))
        if cell is None:
            self.game.camera = (0, 0)
        else:
            world_x = (cell[0] + 0.5) * main.GRID_SIZE
            world_y = (cell[1] + 0.5) * main.GRID_SIZE
            self.game.camera = (
                round(world_x - (main.SCREEN_WIDTH / 2) / zoom),
                round(world_y - (main.SCREEN_HEIGHT / 2) / zoom))
        self.game.screen.fill((0, 0, 0))
        with mock.patch("main.pygame.mouse.get_pos", return_value=(5, 5)):
            self.game.draw()
        return self.game.screen.copy()

    def _own_block(self, cell=None, shape=main.Shape.SLOPE):
        """One block of the player's own on a square clear of the HUD."""
        cell = cell or self.CELL
        self.game.grid.clear()
        block = main.Block(*cell, shape=shape,
                           scorer=main.Scorer.CHIPS_ADD, scorer_amount=10)
        self.game.grid[cell] = block
        return block

    def test_a_zoomed_board_is_drawn_at_its_own_size_not_resampled(self):
        # User request: "instead of rendering the board at a normal size and
        # then resizing it, render the board at the intended size so that the
        # board does not look grainy and made of pixels when zoomed in, or
        # blurry when zoomed out." A plain tile is one flat fill, so drawn at
        # the zoom's own size its zoomed square holds that colour and nothing
        # else — where a board rendered at 1:1 and resized would carry the
        # blended shades of the resample along every edge of the tile.
        self._own_block(self.PLAIN_CELL, shape=main.Shape.RECT)
        fill = tuple(main.Scorer.color(main.Scorer.CHIPS_ADD))
        board = tuple(main.ui.panel_fill(self.game))
        for zoom in (0.25, 0.5, 1.0, 2.0, 4.0):
            with self.subTest(zoom=zoom):
                frame = self._draw_at(zoom, cell=self.PLAIN_CELL)
                px, py = self.game.cell_to_screen(*self.PLAIN_CELL)
                size = round(main.GRID_SIZE * zoom)
                inside = {tuple(frame.get_at((px + dx, py + dy)))[:3]
                          for dx in range(size) for dy in range(size)}
                self.assertEqual(inside, {fill},
                                 "the zoomed tile was resampled, not redrawn")
                # ...and the square beside it is still the board's own fill.
                self.assertEqual(
                    tuple(frame.get_at((px - size // 2,
                                        py + size // 2)))[:3], board)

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

    def test_the_trial_background_is_drawn_at_the_zoom_s_tile_size(self):
        # A zoomed board's patterned background is built from a tile the size
        # the zoom shows it at (see ui._draw_scaled_tiles), so the locked region
        # holds the trial's own palette colours only: a background that had been
        # drawn as 80px tiles and resized would carry blended shades.
        self.game.trials_enabled = True
        self.game.current_trial = main.Trial.SPEEDRUN
        self.game._reset_board_to_start()
        source, value = self.game.tile_source
        self.assertIsNotNone(source)
        palette = {tuple(colour) for colour in source.palette(value).values()}
        for zoom in (0.25, 0.6):
            with self.subTest(zoom=zoom):
                with mock.patch.object(main.ui, "DUST_MOTES", 0):
                    frame = self._draw_at(zoom)
                # A patch of the locked region: past the opened board (cells
                # 0..29 x 0..19) and clear of the HUD.
                patch = {tuple(frame.get_at((x, y)))[:3]
                         for x in range(20, 90) for y in range(300, 340)}
                self.assertTrue(patch)
                self.assertLessEqual(patch, palette, patch - palette)

    def test_the_hud_keeps_its_own_size_at_any_zoom(self):
        # The bar is drawn over the board, not with it: the score panel's plate
        # is the same rect and colour however far the board is zoomed.
        corner = (main.SCORE_PANEL_RECT.x + 4, main.SCORE_PANEL_RECT.y + 4)
        for zoom in (1.0, 2.0, 0.5):
            with self.subTest(zoom=zoom):
                self._draw_at(zoom)
                self.assertEqual(tuple(self.game.screen.get_at(corner))[:3],
                                 main.BAR_COLOR)

    def test_a_tile_bigger_than_the_window_is_painted_piece_by_piece(self):
        # Zoomed in far enough that one background tile is bigger than the
        # whole window, the tessellation is painted straight onto the window a
        # visible piece of the tile at a time (see ui._paint_scaled_tiles) — and
        # a merged (difficulty-5) tile still paints both trials' shapes.
        source = main.Trial
        for value in (main.Trial.SPEEDRUN,
                      (main.Trial.SPEEDRUN, main.Trial.DEAD_ZONE)):
            with self.subTest(value=value):
                palette = {tuple(colour)
                           for colour in source.palette(value).values()}
                surface = main.pygame.Surface((200, 150))
                main.ui._paint_scaled_tiles(surface, source, value, 320, 40, 25)
                colours = {tuple(surface.get_at((x, y)))[:3]
                           for x in range(0, 200, 5) for y in range(0, 150, 5)}
                self.assertTrue(colours)
                self.assertLessEqual(colours, palette, colours - palette)

    def test_a_zoomed_board_still_draws_a_frame(self):
        # Nothing about the zoomed pass raises, and it paints the whole window:
        # the screen is filled with a colour of its own first, and none of that
        # colour is left showing around the view. A locked board under a trial
        # is the biggest thing the pass paints (its pattern covers the whole
        # view), so it is the one that would show a gap.
        self.game.trials_enabled = True
        self.game.current_trial = main.Trial.SPEEDRUN
        self.game._reset_board_to_start()
        for zoom in SOME_ZOOMS + EXTREME_ZOOMS:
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

    def test_the_board_still_draws_at_zooms_past_any_limit(self):
        # The zoom has no limit, so the board is drawn at whatever zoom the
        # wheel reaches — far past the old 0.5 and 2.0 stops either way.
        self._own_block()
        for zoom in EXTREME_ZOOMS:
            with self.subTest(zoom=zoom):
                frame = self._draw_at(zoom)
                # Nothing of the fill colour the frame was cleared with is left.
                self.assertEqual(
                    [point for point in
                     ((x, y) for x in range(0, main.SCREEN_WIDTH, 53)
                      for y in range(0, main.SCREEN_HEIGHT, 47))
                     if tuple(frame.get_at(point))[:3] == (0, 0, 0)],
                    [])


class ScaledCanvasTests(GameTestCase):
    """What a zoomed board draws through: the canvas, its icons and its text."""

    def _canvas(self, size, scale):
        target = main.pygame.Surface(size)
        target.fill((0, 0, 0))
        return target, main.ui.scaled_canvas.ScaledCanvas(target, scale)

    def test_a_canvas_draws_shapes_at_the_window_s_own_resolution(self):
        target, canvas = self._canvas((100, 80), 2.0)
        main.pygame.draw.rect(canvas, (255, 0, 0), main.pygame.Rect(10, 10, 20, 20))
        # The 20px square lands on (20, 20)-(60, 60) in whole window pixels:
        # its edge is one sharp step, not a blend.
        self.assertEqual(tuple(target.get_at((21, 21)))[:3], (255, 0, 0))
        self.assertEqual(tuple(target.get_at((58, 58)))[:3], (255, 0, 0))
        self.assertEqual(tuple(target.get_at((19, 40)))[:3], (0, 0, 0))
        self.assertEqual(tuple(target.get_at((60, 40)))[:3], (0, 0, 0))

    def test_a_canvas_scales_fills_and_clips_to_world_pixels(self):
        target, canvas = self._canvas((100, 80), 2.0)
        canvas.fill((10, 20, 30), main.pygame.Rect(5, 5, 10, 10))
        self.assertEqual(tuple(target.get_at((11, 11)))[:3], (10, 20, 30))
        self.assertEqual(tuple(target.get_at((9, 11)))[:3], (0, 0, 0))
        previous = canvas.get_clip()
        canvas.set_clip(main.pygame.Rect(0, 0, 10, 40))
        canvas.fill((40, 50, 60))
        canvas.set_clip(previous)
        self.assertEqual(tuple(target.get_at((19, 5)))[:3], (40, 50, 60))
        self.assertEqual(tuple(target.get_at((21, 5)))[:3], (0, 0, 0))

    def test_a_zoomed_icon_is_rebuilt_at_the_size_it_is_shown(self):
        # Icons are small drawings, so a zoomed board rebuilds them at the size
        # the window shows them instead of enlarging the 40px art — which is
        # what used to make a zoomed-in icon grainy.
        art = main.ui._tool_art(main.Tool.SHOVEL)
        pixels = main.ui._icon_art_at(art, 4 * main.GRID_SIZE)
        self.assertEqual(pixels.get_size(),
                         (4 * main.GRID_SIZE, 4 * main.GRID_SIZE))
        rebuilt = main.ui._build_tool_art(main.Tool.SHOVEL, 4.0)
        self.assertEqual(main.pygame.image.tostring(pixels, "RGBA"),
                         main.pygame.image.tostring(rebuilt, "RGBA"))
        enlarged = main.pygame.transform.smoothscale(
            art, (4 * main.GRID_SIZE, 4 * main.GRID_SIZE))
        self.assertNotEqual(main.pygame.image.tostring(pixels, "RGBA"),
                            main.pygame.image.tostring(enlarged, "RGBA"),
                            "the icon was enlarged from its 40px art")

    def test_a_zoomed_board_s_font_renders_at_the_zoom_s_resolution(self):
        base = main.ui.font("tiny")
        target, canvas = self._canvas((100, 100), 3.0)
        previous = main.ui.scaled_canvas.ACTIVE
        main.ui.scaled_canvas.ACTIVE = canvas
        try:
            run = main.ui.font("tiny").render("A", True, main.WHITE)
        finally:
            main.ui.scaled_canvas.ACTIVE = previous
        self.assertIsInstance(run, main.ui.scaled_canvas.CrispText)
        plain = base.render("A", True, main.WHITE)
        # Rendered at the zoom's pixel size...
        self.assertGreater(run.surface.get_height(), 2 * plain.get_height())
        # ...while still measured in world pixels, so tile layouts are unchanged.
        self.assertAlmostEqual(run.get_height(), plain.get_height(), delta=2)
        self.assertAlmostEqual(run.get_width(), plain.get_width(), delta=2)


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

    def test_the_button_prints_zooms_past_any_limit(self):
        # The zoom has no zoom-in or zoom-out limit, so HOME has to print a view
        # as far out or as far in as the wheel can leave it.
        self.game.home_zoom = 0.004
        self.assertEqual(main.ui.home_button_label(self.game), "HOME 0.004x")
        self.game.home_zoom = 0.05
        self.assertEqual(main.ui.home_button_label(self.game), "HOME 0.05x")
        self.game.home_zoom = 64.0
        self.assertEqual(main.ui.home_button_label(self.game), "HOME 64x")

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
