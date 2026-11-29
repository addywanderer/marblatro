"""The board's shadows: an item (and a locked square) lifts off the open board.

User request: "add a shadow under and on the right sides of each item and locked
square if there is an empty, unlocked board square there. if there is a shadow on
both the bottom and right edges of an item, the bottom-right corner of the item
should have a shadow too to connect the shadows on the two sides. make the shadow
simple, geometric, and composed of 5 shade layers instead of continuous
gradient."

So a shadow is cast DOWN and to the RIGHT, only onto a square that is unlocked
board with nothing standing on it (see ui.draw_item_shadows), and it is five flat
steps rather than a gradient.
"""

from tests.game_test_case import *  # noqa: F401,F403


class ShadowGeometryTests(GameTestCase):
    """The shadow's own shape: five flat steps, and the corner that joins them."""

    def test_the_shadow_is_five_flat_steps(self):
        self.assertEqual(main.ui.SHADOW_LAYERS, 5)
        self.assertEqual(len(main.ui.SHADOW_ALPHAS), main.ui.SHADOW_LAYERS)
        self.assertEqual(main.ui.SHADOW_DEPTH,
                         main.ui.SHADOW_LAYERS * main.ui.SHADOW_STEP)
        # Five SHADES, not five numbers: each step is its own flat alpha.
        self.assertEqual(len(set(main.ui.SHADOW_ALPHAS)), main.ui.SHADOW_LAYERS)
        # The darkest step sits against the item, and each one past it is
        # lighter, so the shadow fades in bands instead of a gradient.
        self.assertEqual(list(main.ui.SHADOW_ALPHAS),
                         sorted(main.ui.SHADOW_ALPHAS, reverse=True))
        self.assertGreaterEqual(main.ui.SHADOW_STEP, 1)

    def test_the_bands_are_built_once_and_reused(self):
        # Every square is the same size, so a band is drawn once and blitted:
        # the board redraws this every frame.
        row = main.ui._shadow_band(main.GRID_SIZE, "row")
        self.assertIs(row, main.ui._shadow_band(main.GRID_SIZE, "row"))
        self.assertEqual(row.get_size(),
                         (main.GRID_SIZE, main.ui.SHADOW_DEPTH))
        column = main.ui._shadow_band(main.GRID_SIZE, "column")
        self.assertIs(column, main.ui._shadow_band(main.GRID_SIZE, "column"))
        self.assertIsNot(column, row)
        self.assertEqual(column.get_size(),
                         (main.ui.SHADOW_DEPTH, main.GRID_SIZE))
        corner = main.ui._shadow_corner()
        self.assertIs(corner, main.ui._shadow_corner())
        self.assertEqual(corner.get_size(),
                         (main.ui.SHADOW_DEPTH, main.ui.SHADOW_DEPTH))

    def _corner_shades(self):
        """The corner's step-squares, read off a white background (0-255)."""
        corner = main.ui._shadow_corner()
        surface = pygame.Surface(corner.get_size())
        surface.fill((255, 255, 255))
        surface.blit(corner, (0, 0))
        step = main.ui.SHADOW_STEP
        return [[255 - surface.get_at((i * step + 1, j * step + 1))[0]
                 for j in range(main.ui.SHADOW_LAYERS)]
                for i in range(main.ui.SHADOW_LAYERS)]

    def test_the_corner_staircases_the_two_bands_together(self):
        # The bottom band fades DOWNWARDS and the right band fades RIGHTWARDS,
        # so the corner between them is a staircase: each step-square is as dark
        # as the darker of the two bands it joins (step max(i, j)). That is what
        # makes the two shadows read as one turning the corner.
        shades = self._corner_shades()
        for i in range(main.ui.SHADOW_LAYERS):
            for j in range(main.ui.SHADOW_LAYERS):
                with self.subTest(row=i, column=j):
                    self.assertEqual(shades[i][j], shades[max(i, j)][0])
                    self.assertEqual(shades[i][j], shades[0][max(i, j)])
        # Fully dark in the corner itself, lightest in the far one.
        self.assertEqual(shades[0][0], max(main.ui.SHADOW_ALPHAS))
        self.assertEqual(shades[-1][-1], min(main.ui.SHADOW_ALPHAS))
        # ...and it fades both ways, which is what the staircase is for.
        for k in range(1, main.ui.SHADOW_LAYERS):
            self.assertLess(shades[k][0], shades[k - 1][0])
            self.assertLess(shades[0][k], shades[0][k - 1])


class ShadowOnTheBoardTests(GameTestCase):
    """What gets a shadow, where it lands, and what it is drawn over."""

    def setUp(self):
        super().setUp()
        # A known playable region so "locked" is decided by this test alone.
        self.game.unlocked_cells = {(gx, gy)
                                    for gx in range(4, 12)
                                    for gy in range(3, 10)}
        self.game.camera = (0, 0)

    def _block(self, gx, gy):
        block = main.Block(gx, gy, shape=main.Shape.RECT,
                           scorer=main.Scorer.CHIPS_ADD, scorer_amount=30)
        self.game.grid[(gx, gy)] = block
        return block

    def _draw(self):
        """The board and its shadows only: no blocks, so a square shows it all."""
        self.game.screen.fill(main.BG_COLOR)
        main.ui.draw_board(self.game)
        main.ui.draw_item_shadows(self.game)

    def _pixel(self, gx, gy, dx=main.GRID_SIZE // 2, dy=main.GRID_SIZE // 2):
        x, y = self.game.cell_to_screen(gx, gy)
        return tuple(self.game.screen.get_at((x + dx, y + dy)))[:3]

    def _steps(self, gx, gy, down):
        """A shadow band in that square: one sample per step, nearest first."""
        step = main.ui.SHADOW_STEP
        return [self._pixel(gx, gy, dy=k * step + 1) if down
                else self._pixel(gx, gy, dx=k * step + 1)
                for k in range(main.ui.SHADOW_LAYERS)]

    def _staircase(self, gx, gy):
        """The step-squares of a corner: [column][row], nearest first."""
        step = main.ui.SHADOW_STEP
        return [[self._pixel(gx, gy, dx=i * step + 1, dy=j * step + 1)
                 for j in range(main.ui.SHADOW_LAYERS)]
                for i in range(main.ui.SHADOW_LAYERS)]

    def test_a_block_casts_below_and_to_its_right(self):
        self._block(6, 5)
        self._draw()

        below = self._steps(6, 6, down=True)
        right = self._steps(7, 5, down=False)

        # Five steps, all darker than the open board and lighter going out.
        fill = main.MARBLE_BOX_COLOR
        for band in (below, right):
            self.assertEqual(len(band), main.ui.SHADOW_LAYERS)
            self.assertEqual(len(set(band)), main.ui.SHADOW_LAYERS)
            for shade in band:
                self.assertLess(sum(shade), sum(fill))
            self.assertEqual(band, sorted(band))      # darkest nearest
        self.assertEqual(below, right)                # the same shadow both ways
        # ...and it stops: the rest of the square is plain board again.
        self.assertEqual(self._pixel(6, 6, dy=main.ui.SHADOW_DEPTH + 1), fill)
        self.assertEqual(self._pixel(7, 5, dx=main.ui.SHADOW_DEPTH + 1), fill)

    def test_the_shadow_never_lies_on_the_item_itself(self):
        self._block(6, 5)
        self._draw()

        # The block draws nothing in this pass, so its whole square is
        # untouched board: the shadow only falls on the squares around it.
        for dx, dy in ((2, 2), (2, main.GRID_SIZE - 3),
                       (main.GRID_SIZE - 3, 2),
                       (main.GRID_SIZE - 3, main.GRID_SIZE - 3)):
            self.assertEqual(self._pixel(6, 5, dx, dy), main.MARBLE_BOX_COLOR)

    def test_two_items_standing_together_cast_nothing_on_each_other(self):
        self._block(6, 5)
        self._block(6, 6)      # directly below
        self._block(7, 5)      # directly to the right
        self._draw()

        # A square with an item on it is not open board, so it takes no shadow.
        self.assertEqual(self._pixel(6, 6, dy=1), main.MARBLE_BOX_COLOR)
        self.assertEqual(self._pixel(7, 5, dx=1), main.MARBLE_BOX_COLOR)

    def test_nothing_is_cast_into_a_locked_square(self):
        # The region's bottom row has locked squares below it and its last
        # column has them to the right, so neither edge casts anything: what is
        # there is exactly what the board drew on its own (the locked boundary
        # sits in the void, so the two draws differ only if a shadow landed).
        self._draw()
        below = [self._pixel(11, 10, dx, dy)
                 for dx in range(2, main.GRID_SIZE, 5)
                 for dy in range(2, main.GRID_SIZE, 5)]
        right = [self._pixel(12, 9, dx, dy)
                 for dx in range(2, main.GRID_SIZE, 5)
                 for dy in range(2, main.GRID_SIZE, 5)]

        self._block(11, 9)
        self._draw()

        self.assertEqual([self._pixel(11, 10, dx, dy)
                          for dx in range(2, main.GRID_SIZE, 5)
                          for dy in range(2, main.GRID_SIZE, 5)], below)
        self.assertEqual([self._pixel(12, 9, dx, dy)
                          for dx in range(2, main.GRID_SIZE, 5)
                          for dy in range(2, main.GRID_SIZE, 5)], right)

    def test_a_locked_square_casts_onto_the_open_board(self):
        # The locked region around the playable one lifts off it too, so the
        # region reads as a platform sunk into the void.
        self._draw()

        # (6, 2) is locked with empty board below it; (3, 6) is locked with
        # empty board to its right.
        below = self._steps(6, 3, down=True)
        right = self._steps(4, 6, down=False)
        for band in (below, right):
            self.assertEqual(len(set(band)), main.ui.SHADOW_LAYERS)
            self.assertEqual(band, sorted(band))
        # Past the band the board is plain again.
        self.assertEqual(self._pixel(6, 3, dy=main.ui.SHADOW_DEPTH + 1),
                         main.MARBLE_BOX_COLOR)

    def test_a_locked_square_does_not_cast_over_an_item(self):
        self._block(6, 3)
        self._draw()

        # The block stands where the locked square's shadow would have landed.
        self.assertEqual(self._pixel(6, 3, dy=1), main.MARBLE_BOX_COLOR)

    def test_an_item_that_is_not_a_block_casts_too(self):
        card = main.CardItem(main.Card.JOKER, main.Card.PRICES[main.Card.JOKER])
        self.game.cards.append(card)
        self.game._on_item_gained(card)
        cell = self.game.item_cell(card)
        self.assertIsNotNone(cell)

        self._draw()

        for band in (self._steps(cell[0] + 1, cell[1], down=False),
                     self._steps(cell[0], cell[1] + 1, down=True)):
            self.assertEqual(len(set(band)), main.ui.SHADOW_LAYERS)

    def test_a_block_casts_from_where_it_actually_is(self):
        # A cable car rides along its lane, so the shadow is cast by the pixel
        # rect the block is DRAWN at, not by the square it belongs to.
        block = self._block(6, 5)
        block.rect.move_ip(0, 5)

        self._draw()

        # The shadow slid down with the block: the top of the square below is
        # open board, and the band starts five pixels further in.
        self.assertEqual(self._pixel(6, 6, dy=4), main.MARBLE_BOX_COLOR)
        self.assertLess(sum(self._pixel(6, 6, dy=6)), sum(main.MARBLE_BOX_COLOR))

    def test_the_corner_is_filled_when_both_edges_are_shadowed(self):
        self._block(6, 5)
        self._draw()

        corner = self._staircase(7, 6)
        # The diagonal square's corner joins the two bands: darkest against the
        # block's own corner and lightest at the far one.
        self.assertEqual(corner[0][0], self._pixel(7, 5, dx=1))
        self.assertEqual(corner[-1][-1], self._steps(7, 5, down=False)[-1])
        self.assertEqual(len({shade for row in corner for shade in row}),
                         main.ui.SHADOW_LAYERS)
        # It is a staircase, not a flat patch: it steps BOTH ways out from the
        # block's bottom-right corner, getting lighter as it goes.
        for i in range(1, main.ui.SHADOW_LAYERS):
            self.assertGreater(sum(corner[i][0]), sum(corner[i - 1][0]))
        for j in range(1, main.ui.SHADOW_LAYERS):
            self.assertGreater(sum(corner[0][j]), sum(corner[0][j - 1]))

    def test_one_shadowed_edge_alone_leaves_no_corner(self):
        # Only the bottom edge is shadowed (an item stands to the right), so
        # there is no second band to join: whatever lands in the diagonal square
        # is that item's own top band, flat ACROSS and stepping only downwards.
        self._block(6, 5)
        self._block(7, 5)
        self._draw()

        corner = self._staircase(7, 6)              # [column][row]
        rows = [[corner[i][j] for i in range(main.ui.SHADOW_LAYERS)]
                for j in range(main.ui.SHADOW_LAYERS)]
        for j, row in enumerate(rows):
            self.assertEqual(len(set(row)), 1, f"row {j} steps sideways")
        self.assertEqual([row[0] for row in rows],
                         self._steps(7, 6, down=True))

    def test_the_window_frame_stays_crisp(self):
        # The locked squares just outside the window cast inwards, and a shadow
        # may not paint over the board's own border: the frame stays one flat
        # colour all the way round (see the clip in draw_item_shadows).
        self.game.unlocked_cells = {(gx, gy) for gx in range(0, 4)
                                    for gy in range(0, 4)}
        self._draw()

        frame_x = main.MARBLE_BOX_COORDS[0] + main.BORD_WIDTH // 2
        y = self.game.cell_to_screen(0, 2)[1] + main.GRID_SIZE // 2
        self.assertEqual(tuple(self.game.screen.get_at((frame_x, y)))[:3],
                         (30, 30, 30))
        # ...and the square just inside the frame does take the shadow.
        inside = self.game.cell_to_screen(0, 2)[0] + main.BORD_WIDTH + 1
        self.assertLess(sum(tuple(self.game.screen.get_at((inside, y)))[:3]),
                        sum(main.MARBLE_BOX_COLOR))

    def test_drawing_the_game_casts_the_shadows(self):
        self._block(10, 5)
        self.game.draw()

        self.assertLess(sum(self._pixel(10, 6, dy=1)),
                        sum(main.MARBLE_BOX_COLOR))

    def test_the_shadows_are_drawn_under_the_items(self):
        # draw() paints the shadows straight after the board, so an item's own
        # art covers the shadow its neighbour casts where the two meet.
        self._block(10, 5)
        self._block(11, 5)
        self.game.draw()
        over_shadow = [self._pixel(11, 5, dx, dy)
                       for dx in range(1, main.GRID_SIZE, 4)
                       for dy in range(1, main.GRID_SIZE, 4)]

        self.game.grid.pop((10, 5))          # with nothing casting beside it
        self.game.draw()
        alone = [self._pixel(11, 5, dx, dy)
                 for dx in range(1, main.GRID_SIZE, 4)
                 for dy in range(1, main.GRID_SIZE, 4)]

        self.assertEqual(over_shadow, alone)
