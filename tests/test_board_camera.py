"""The board's window: an infinite board, the camera that scrolls it, and the bar.

The board is as large as the player wants it to be — its squares are addressed by
any integer coordinate — and what is drawn is the WINDOW onto it (see
Game.cell_to_screen / Game.pan_board). Dragging empty board space scrolls the
view; the game's furniture lives in a bar along the top of the screen and the
board fills everything under it.
"""

from tests.game_test_case import *  # noqa: F401,F403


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
        """A screen position over the board with no item on it."""
        view = self.game.board_viewport()
        return (view.right - 12, view.bottom - 12)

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
        # square.
        locked = (0, 0)
        self.assertTrue(self.game.is_cell_locked(*locked))
        self._drag(self._cell_centre(*locked), (-80, 0))

        self.assertNotEqual(self.game.camera, (0, 0))
        self.assertEqual(self.game.item_cell(item), home)
        self.assertFalse(self.game.in_hand)

    def test_a_click_without_a_drag_still_places_the_item_in_hand(self):
        # The press is a click until it moves: putting an item down still takes
        # one click, and only a DRAG scrolls the view.
        item = self.game.owned_items()[0]
        self._click(self._cell_centre(*self.game.item_cell(item)))
        self._click(self._cell_centre(16, 8))

        self.assertEqual(self.game.camera, (0, 0))
        self.assertIsInstance(self.game.grid.get((16, 8)), main.Block)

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


class TopBarTests(GameTestCase):
    """The game's furniture lives in a bar along the top; the board has the rest."""

    def _cell_centre(self, gx, gy):
        x, y = self.game.cell_to_screen(gx, gy)
        return (x + main.GRID_SIZE // 2, y + main.GRID_SIZE // 2)

    def test_the_board_fills_everything_under_the_bar(self):
        view = self.game.board_viewport()
        self.assertEqual(view.top, main.TOP_BAR_HEIGHT)
        self.assertEqual(view.left, 0)
        self.assertEqual(view.width, main.SCREEN_WIDTH)
        self.assertEqual(view.bottom, main.SCREEN_HEIGHT)

    def test_the_furniture_is_in_the_bar(self):
        bar = main.pygame.Rect(0, 0, main.SCREEN_WIDTH, main.TOP_BAR_HEIGHT)
        pieces = {
            "trial box": main.TRIAL_BOX_RECT,
            "main menu": main.RETURN_TO_MENU_BUTTON_RECT,
            "score": main.SCORE_PANEL_RECT,
            "action upgrade": main.ACTION_UPGRADE_RECT,
            "deck": main.DECK_BUTTON_RECT,
            "board unit": main.BOARD_UNIT_BUTTON_RECT,
        }
        for name, rect in pieces.items():
            with self.subTest(piece=name):
                self.assertTrue(bar.contains(rect), (name, rect))
        # The cash readouts and the shop's messages share the bar's left corner:
        # the shop BOX is gone, and its offers lie on the board (see
        # ui.draw_bar_readouts).
        readout = main.pygame.Rect(main.BAR_TEXT_X, main.BAR_TEXT_Y,
                                   main.BAR_TEXT_WIDTH,
                                   main.TOP_BAR_HEIGHT - main.BAR_TEXT_Y)
        self.assertTrue(bar.contains(readout), readout)
        # ...and so does the run/round display (RUN_DOT_GRID is the first dot).
        x0, y0 = main.RUN_DOT_GRID
        self.assertLess(y0 + 2 * main.RUN_DOT_DY, main.TOP_BAR_HEIGHT)
        self.assertGreater(x0, readout.right)

    def test_a_locked_square_wears_the_backgrounds_pattern(self):
        g = self.game
        g._reset_board_to_start()
        main.ui.draw_background(g)
        behind = g.screen.get_at(self._cell_centre(0, 0))[:3]
        main.ui.draw_board(g)
        self.assertEqual(g.screen.get_at(self._cell_centre(0, 0))[:3], behind)


class CompactTopBarTests(GameTestCase):
    """The bar is COMPACT (user request: "make the top bar more compact by moving
    the energy bar, board square and deck buttons, and main menu button up and
    making the top bar's height smaller")."""

    def _pieces(self):
        """The bar's laid-out pieces, name -> rect."""
        x0, y0 = main.RUN_DOT_GRID
        dots = main.pygame.Rect(
            x0 - main.RUN_DOT_RADIUS, y0 - main.RUN_DOT_RADIUS,
            7 * main.RUN_DOT_DX + 2 * main.RUN_DOT_RADIUS,
            2 * main.RUN_DOT_DY + 2 * main.RUN_DOT_RADIUS)
        return {"energy": main.ENERGY_BAR_RECT,
                "deck": main.DECK_BUTTON_RECT,
                "board unit": main.BOARD_UNIT_BUTTON_RECT,
                "main menu": main.RETURN_TO_MENU_BUTTON_RECT,
                "trial": main.TRIAL_BOX_RECT,
                "upgrade": main.ACTION_UPGRADE_RECT,
                "run dots": dots}

    def test_the_bar_is_short(self):
        # Smaller than it was (200), and the board takes everything freed.
        self.assertLessEqual(main.TOP_BAR_HEIGHT, 170)
        self.assertEqual(main.MARBLE_BOX_COORDS[1], main.TOP_BAR_HEIGHT)
        self.assertEqual(self.game.board_viewport().top, main.TOP_BAR_HEIGHT)

    def test_every_piece_is_up_off_the_bars_bottom_edge(self):
        # "Move them up": every piece except the score panel (which is defined to
        # fill the bar) ends with room to spare above the board.
        for name, rect in self._pieces().items():
            with self.subTest(piece=name):
                self.assertLessEqual(rect.bottom, main.TOP_BAR_HEIGHT - 8, rect)
        self.assertLessEqual(main.SCORE_PANEL_RECT.bottom, main.TOP_BAR_HEIGHT)

    def test_no_two_pieces_overlap(self):
        pieces = self._pieces()
        for name, rect in pieces.items():
            for other, rect2 in pieces.items():
                if other == name:
                    continue
                with self.subTest(piece=name, other=other):
                    self.assertFalse(rect.colliderect(rect2), (name, other))

    def test_the_buttons_share_the_bars_lower_row(self):
        # The DECK and BOARD UNIT buttons stack in their own column, and the
        # MAIN MENU button lines up with the lower one across the bar.
        deck, unit = main.DECK_BUTTON_RECT, main.BOARD_UNIT_BUTTON_RECT
        menu = main.RETURN_TO_MENU_BUTTON_RECT
        self.assertGreaterEqual(unit.top, deck.bottom)
        self.assertEqual(unit.bottom, menu.bottom)
        # ...and they sit under the run/round display, which is above them.
        self.assertLessEqual(main.RUN_DOT_GRID[1] + 2 * main.RUN_DOT_DY
                             + main.RUN_DOT_RADIUS, deck.top)

    def test_the_energy_bar_sits_under_the_readouts_in_the_bars_left_column(self):
        energy = main.ENERGY_BAR_RECT
        self.assertGreater(energy.y, main.ui.last_run_cash_rect(self.game).bottom)
        self.assertLessEqual(energy.bottom, main.TOP_BAR_HEIGHT - 8)
        # A two-line message still clears the bar's caption above the pips.
        lines, rect = main.ui.shop_message_layout(self.game, "x " * 120)
        self.assertEqual(len(lines), 2)
        self.assertLess(rect.bottom, energy.y - 16)

    def test_the_run_round_display_is_actually_drawn(self):
        # The display was painted BEFORE the bar's backplate, which then covered
        # it: the dots, their caption and the round/run count were invisible.
        # A drawn frame shows the dots on the bar.
        with mock.patch("main.pygame.mouse.get_pos", return_value=(5, 5)):
            self.game.draw()
        x0, y0 = main.RUN_DOT_GRID
        self.assertEqual(tuple(self.game.screen.get_at((x0, y0)))[:3], main.GRAY)
        # ...and the caption sits above them, inside the bar.
        heading_top = y0 - self.game.tiny_font.get_height() - 6
        self.assertGreaterEqual(heading_top, 0)
        self.assertLess(heading_top, y0)

    def test_the_score_readout_fits_the_shorter_bar(self):
        # Its five lines were pulled together to fit, and the resource-point
        # lines still have room for three rows under them (their own ink, not
        # their 16px line boxes, is what has to clear the bar's bottom edge).
        region = main.SCORE_PANEL_RECT
        self.assertLessEqual(region.bottom, main.TOP_BAR_HEIGHT)
        resource_start = region.top + 100
        ink_bottom = self.game.tiny_font.render(
            "0.5 shred point to next card", True, main.WHITE).get_bounding_rect().bottom
        third_row_ink = resource_start + 2 * 16 + ink_bottom
        self.assertLessEqual(third_row_ink, main.TOP_BAR_HEIGHT - 4)

    def test_the_bar_keeps_its_slot_grid(self):
        # The shelf's logical grid is a slot count, not the bar's height: the
        # bar got shorter, the number of slots a shelf deals into did not.
        self.assertEqual(main.SHOP_GRID_ROWS, 5)
        self.assertEqual(main.SHOP_GRID_COLS, 10)
