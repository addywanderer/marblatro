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

    def test_each_shadow_is_dropped_once_and_reused(self):
        # Every square is the same size and a shape casts one silhouette, so a
        # shadow is stamped once and blitted from there: the board redraws this
        # every frame.
        square = main.ui._square_shadow()
        self.assertIs(square, main.ui._square_shadow())
        self.assertEqual(square.get_size(),
                         (main.GRID_SIZE + main.ui.SHADOW_DEPTH,
                          main.GRID_SIZE + main.ui.SHADOW_DEPTH))
        first = main.Block(0, 0, shape=main.Shape.CIRCLE, origin=(0, 0))
        second = main.Block(0, 0, shape=main.Shape.CIRCLE, origin=(0, 0))
        self.assertIs(main.ui._shadow_overlay(first),
                      main.ui._shadow_overlay(second))
        self.assertIsNot(main.ui._shadow_overlay(first), square)

    def _square_shades(self):
        """The full square's shadow, read off a white background as alphas."""
        shadow = main.ui._square_shadow()
        surface = pygame.Surface(shadow.get_size())
        surface.fill((255, 255, 255))
        surface.blit(shadow, (0, 0))
        step = main.ui.SHADOW_STEP
        edge = main.GRID_SIZE
        middle = main.GRID_SIZE // 2
        below = [255 - surface.get_at((middle, edge + i * step))[0]
                 for i in range(main.ui.SHADOW_LAYERS)]
        right = [255 - surface.get_at((edge + i * step, middle))[0]
                 for i in range(main.ui.SHADOW_LAYERS)]
        corner = [[255 - surface.get_at((edge + i * step, edge + j * step))[0]
                   for j in range(main.ui.SHADOW_LAYERS)]
                  for i in range(main.ui.SHADOW_LAYERS)]
        return shadow, below, right, corner

    def test_a_full_square_casts_the_plain_band(self):
        # A square has no silhouette to speak of, so what it casts is the band
        # the board always had: five flat steps, darkest nearest, one a step.
        shadow, below, right, _corner = self._square_shades()
        self.assertEqual(below, list(main.ui.SHADOW_ALPHAS))
        self.assertEqual(right, below)
        # ...and it stops: the shadow is exactly the depth of its own fade.
        self.assertEqual(shadow.get_height() - main.GRID_SIZE,
                         main.ui.SHADOW_DEPTH)
        self.assertEqual(
            shadow.get_at((main.GRID_SIZE // 2,
                           shadow.get_height() - 1)).a,
            min(main.ui.SHADOW_ALPHAS))

    def test_the_corner_staircases_the_two_bands_together(self):
        # The bottom band fades DOWNWARDS and the right band fades RIGHTWARDS,
        # so the corner between them is a staircase: each step-square is as dark
        # as the darker of the two bands it joins (step max(i, j)). That is what
        # makes the two shadows read as one turning the corner.
        _shadow, _below, _right, shades = self._square_shades()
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
        # The seating is centred on the Start block (see Game._free_board_cell),
        # and this test's playable region has no Start block in it: the card is
        # put down in the middle of the region so both of its shadow squares are
        # board rather than wall.
        card_cell = (7, 5)
        self.game.set_item_cell(card, card_cell)
        cell = self.game.item_cell(card)
        self.assertEqual(cell, card_cell)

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
        # is the item beside it casting its own shadow, which steps only
        # downwards inside its band.
        self._block(6, 5)
        self._block(7, 5)
        self._draw()

        middle = main.GRID_SIZE // 2
        rows = [[self._pixel(7, 6, middle - 6 + i * 2, j * main.ui.SHADOW_STEP + 1)
                 for i in range(5)]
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


class SilhouetteShadowTests(GameTestCase):
    """The shadow is the ITEM's silhouette, not the square it stands in.

    User requests: "make the shadows of items be based on the item's shape, not
    the edges of the unit it is in" and "make sure the bottom and right edges or
    curved surfaces of an item with any shape have a shadow, and are not just
    reflected over the edges of the unit they are in". So a shadow is the item's
    own art dropped down and to the right in five flat steps, with the art cut
    out of it: a circle casts a crescent under its arc, a shelf casts level with
    the shelf, and a peg — which never reaches its square's edge — still casts
    its own small shadow (see ui._drop_shadow / ui._shadow_overlay).
    """

    def setUp(self):
        super().setUp()
        self.game.unlocked_cells = {(gx, gy)
                                    for gx in range(4, 12)
                                    for gy in range(3, 10)}
        self.game.camera = (0, 0)
        # A bordered block is drawn a few pixels fatter, so its silhouette is a
        # different one: pin the game's own default and leave it as it was found.
        self._borders = main.BLOCK_BORDERS_ON
        main.BLOCK_BORDERS_ON = False

    def tearDown(self):
        main.BLOCK_BORDERS_ON = self._borders
        super().tearDown()

    def _block(self, gx, gy, shape=main.Shape.RECT):
        block = main.Block(gx, gy, shape=shape,
                           scorer=main.Scorer.CHIPS_ADD, scorer_amount=30)
        self.game.grid[(gx, gy)] = block
        return block

    def _draw(self):
        self.game.screen.fill(main.BG_COLOR)
        main.ui.draw_board(self.game)
        main.ui.draw_item_shadows(self.game)

    def _pixel(self, gx, gy, dx=main.GRID_SIZE // 2, dy=main.GRID_SIZE // 2):
        x, y = self.game.cell_to_screen(gx, gy)
        return tuple(self.game.screen.get_at((x + dx, y + dy)))[:3]

    def _shadowed(self, gx, gy, dx, dy):
        return sum(self._pixel(gx, gy, dx, dy)) < sum(main.MARBLE_BOX_COLOR)

    def _shade(self, gx, gy, dx, dy):
        """How dark the shadow at that pixel is (0 for plain board)."""
        return sum(main.MARBLE_BOX_COLOR) - sum(self._pixel(gx, gy, dx, dy))

    # --- the shadow of a shape ---------------------------------------------

    def test_the_shadow_is_the_art_dropped_a_step_at_a_time(self):
        # A square of art: its shadow is that square dropped down and right in
        # flat steps of SHADOW_STEP, one shade each, exactly the depth of the
        # fade and no further.
        mask = pygame.Surface((24, 24), pygame.SRCALPHA)
        mask.fill((255, 255, 255, 255))
        shadow = main.ui._drop_shadow(mask)

        bands = [shade for shade in main.ui.SHADOW_ALPHAS
                 for _ in range(main.ui.SHADOW_STEP)]
        across = [shadow.get_at((24 + d, 12)).a
                  for d in range(main.ui.SHADOW_DEPTH)]
        self.assertEqual(across, bands)
        down = [shadow.get_at((12, 24 + d)).a
                for d in range(main.ui.SHADOW_DEPTH)]
        self.assertEqual(down, bands)

    def test_the_shadow_falls_the_way_the_light_does(self):
        # Never up and never left: a blob in the top-left of its square casts
        # its shadow below and to the right of it, and leaves the rest plain.
        mask = pygame.Surface((24, 24), pygame.SRCALPHA)
        pygame.draw.rect(mask, (255, 255, 255, 255), pygame.Rect(4, 4, 8, 8))
        shadow = main.ui._drop_shadow(mask)

        self.assertEqual([shadow.get_at((x, 12)).a for x in range(4)], [0] * 4)
        self.assertEqual([shadow.get_at((12, y)).a for y in range(4)], [0] * 4)
        self.assertGreater(shadow.get_at((14, 14)).a, 0)
        # Along the diagonal it reaches exactly its own depth past the art, and
        # stops: the farthest step there is the lightest one.
        self.assertEqual(shadow.get_at((21, 21)).a, min(main.ui.SHADOW_ALPHAS))
        self.assertEqual(shadow.get_at((22, 22)).a, 0)

    def test_the_art_is_cut_out_of_its_own_shadow(self):
        # The item stands over its shadow, so nothing is painted where its art
        # already is — the step that hugs it is still there.
        mask = pygame.Surface((24, 24), pygame.SRCALPHA)
        pygame.draw.rect(mask, (255, 255, 255, 255), pygame.Rect(4, 4, 6, 6))
        shadow = main.ui._drop_shadow(mask, around=mask)

        for point in ((6, 6), (9, 9), (4, 8)):
            self.assertEqual(shadow.get_at(point).a, 0, f"over the art {point}")
        self.assertEqual(shadow.get_at((10, 6)).a, main.ui.SHADOW_ALPHAS[0])
        self.assertEqual(shadow.get_at((6, 10)).a, main.ui.SHADOW_ALPHAS[0])

    def test_a_spinning_block_quantises_its_silhouette(self):
        block = main.Block(0, 0, shape=main.Shape.SPIKE, origin=(0, 0))
        first = main.ui._silhouette_key(block)
        self.assertEqual(first, ("block", main.Shape.SPIKE, 0, False))
        block.spin = 7.0                # still inside the first 15-degree step
        block._refresh_geometry()
        self.assertEqual(main.ui._silhouette_key(block), first)
        block.spin = 20.0
        block._refresh_geometry()
        self.assertEqual(main.ui._silhouette_key(block),
                         ("block", main.Shape.SPIKE, 1, False))
        # Cut once per silhouette, however many blocks wear it.
        self.assertIs(main.ui._shadow_overlay(block),
                      main.ui._shadow_overlay(block))

    def test_a_bordered_block_casts_a_bordered_shadow(self):
        # Turning the borders on draws every block a few pixels fatter, so the
        # silhouette is cut again rather than shared with the bare one.
        block = main.Block(0, 0, shape=main.Shape.PLATFORM, origin=(0, 0))
        bare = main.ui._shadow_overlay(block)
        main.BLOCK_BORDERS_ON = True
        bordered = main.ui._shadow_overlay(block)
        self.assertNotEqual(main.ui._silhouette_key(block),
                            ("block", main.Shape.PLATFORM, 0, False))
        self.assertIsNot(bordered, bare)

    def test_a_face_that_is_not_a_shape_keeps_its_square(self):
        # An enemy is drawn as its own face, a start/finish block as a rolled
        # tile and a NONE block as a bare outline: none of them is a shape
        # standing in the square, so all three keep the square's own shadow.
        foe = main.Block(0, 0, shape=main.Shape.CIRCLE,
                         scorer=main.Scorer.ENEMY, origin=(0, 0))
        self.assertIsNone(main.ui._silhouette_key(foe))
        self.assertIsNone(main.ui._shadow_overlay(foe))
        for role in (main.Scorer.START, main.Scorer.FINISH):
            tile = main.Block(0, 0, shape=main.Shape.CIRCLE, scorer=role,
                              origin=(0, 0))
            self.assertIsNone(main.ui._silhouette_key(tile),
                              f"scorer {role}")
        dotted = main.Block(0, 0, shape=main.Shape.NONE, origin=(0, 0))
        self.assertIsNone(main.ui._silhouette_key(dotted))

    # --- the shadow on the board ------------------------------------------

    def test_a_shape_that_fills_its_square_casts_the_plain_band(self):
        # A square block's art covers its own square, so nothing of the shadow
        # shows inside it and the board around it takes the band it always had.
        block = self._block(6, 5)
        self.assertIsNotNone(main.ui._shadow_overlay(block))
        self._draw()
        for across in (2, main.GRID_SIZE // 2, main.GRID_SIZE - 3):
            self.assertTrue(self._shadowed(6, 6, across, 1), f"below {across}")
            self.assertTrue(self._shadowed(7, 5, 1, across), f"right {across}")
        for dx, dy in ((4, 4), (36, 36), (36, 4), (4, 36)):
            self.assertEqual(self._pixel(6, 5, dx, dy), main.MARBLE_BOX_COLOR,
                             f"its own square at {(dx, dy)}")

    def test_a_circle_casts_a_crescent_under_its_arc(self):
        # A circle touches its square only at the middle of each side, so its
        # shadow is a crescent round its bottom-right arc: it shows in the
        # corners of its OWN square (the art does not reach them) and reaches
        # into the square below only where the arc does — not as a band across
        # the square's edge.
        self._block(6, 5, shape=main.Shape.CIRCLE)
        middle = main.GRID_SIZE // 2

        self._draw()
        # Inside its own square the shadow lies all round the arc's bottom and
        # right — the corner the face is cut away from, the gap above the arc's
        # right shoulder, and the gap under its bottom-left...
        self.assertTrue(self._shadowed(6, 5, middle + 16, middle + 16))
        self.assertTrue(self._shadowed(6, 5, main.GRID_SIZE - 4, 4))
        self.assertTrue(self._shadowed(6, 5, 4, main.GRID_SIZE - 4))
        # ...but never across the face itself, nor up-light of it.
        self.assertFalse(self._shadowed(6, 5, middle + 12, middle + 12))
        self.assertFalse(self._shadowed(6, 5, middle, middle))
        self.assertFalse(self._shadowed(6, 5, 4, 4))
        # Below and right, the shadow is where the arc is, not across the edge.
        self.assertTrue(self._shadowed(6, 6, middle, 1))
        self.assertTrue(self._shadowed(6, 6, main.GRID_SIZE - 2, 1))
        self.assertFalse(self._shadowed(6, 6, 2, 1))
        self.assertTrue(self._shadowed(7, 5, 1, middle))
        # Up at the top of the arc the shadow has almost faded out on its way
        # across, where at the arc's widest point it is still dark.
        self.assertLess(sum(self._pixel(7, 5, 1, middle)),
                        sum(self._pixel(7, 5, 1, 2)))

    def test_a_peg_casts_its_own_small_shadow(self):
        # A peg is a small circle in the middle of its cell. It never reaches
        # its square's edge — so under the old edge-based rule it cast nothing —
        # but it is still a thing standing on the board: its shadow sits just
        # down-and-right of it, inside its own square, and reaches no further.
        self._block(6, 5, shape=main.Shape.PEG)
        middle = main.GRID_SIZE // 2

        self._draw()
        self.assertTrue(self._shadowed(6, 5, middle + 4, middle + 4))
        self.assertTrue(self._shadowed(6, 5, middle + 7, middle + 6))
        # Its own shadow's depth away, the board is plain again...
        far = middle + 5 + main.ui.SHADOW_DEPTH
        self.assertFalse(self._shadowed(6, 5, far, far))
        # ...and it never reaches the square below at all.
        for across in range(2, main.GRID_SIZE - 1, 4):
            self.assertFalse(self._shadowed(6, 6, across, 1), f"below {across}")
            self.assertFalse(self._shadowed(7, 5, 1, across), f"right {across}")

    def test_a_shelf_shadows_level_with_itself(self):
        # The platform is a shelf along the bottom of the cell: it reaches the
        # whole bottom edge, so it casts a band downwards, but it only reaches
        # the bottom half of its right edge, so its right-hand shadow is level
        # with the shelf alone.
        self._block(6, 5, shape=main.Shape.PLATFORM)

        self._draw()
        self.assertTrue(self._shadowed(6, 6, main.GRID_SIZE // 2, 1))
        self.assertFalse(self._shadowed(7, 5, 1, 2))
        self.assertTrue(self._shadowed(7, 5, 1, main.GRID_SIZE - 3))
        # Nothing shows above the shelf, inside its own square either.
        self.assertFalse(self._shadowed(6, 5, main.GRID_SIZE // 2, 6))

    def test_a_spike_casts_its_hypotenuse(self):
        # A spike stands on its base, so its bottom edge casts a band, but only
        # the base of its hypotenuse ever reaches the right edge: the shadow on
        # that side is down at the base, exactly where the shape is.
        self._block(6, 5, shape=main.Shape.SPIKE)

        self._draw()
        self.assertTrue(self._shadowed(6, 6, main.GRID_SIZE // 2, 1))
        self.assertFalse(self._shadowed(7, 5, 1, 2))
        self.assertTrue(self._shadowed(7, 5, 1, main.GRID_SIZE - 2))

    def test_a_straight_edge_casts_a_band_that_starts_at_its_own_corner(self):
        # The shadow of a straight edge is one unbroken band: the art is swept
        # down and right along the axes, so the darkest step begins flush with
        # the corner the edge starts at and runs to the corner it ends at (user
        # request: "continuous straight edges should have a continuous shadow.
        # for example, two rects adjacent to each other should have 1 shadow").
        shadow = main.ui._square_shadow()
        edge = main.GRID_SIZE
        self.assertEqual(shadow.get_at((0, edge)).a, main.ui.SHADOW_ALPHAS[0])
        self.assertEqual(shadow.get_at((edge, 0)).a, main.ui.SHADOW_ALPHAS[0])
        # Every column of the band below starts dark against the art...
        self.assertEqual({shadow.get_at((x, edge)).a for x in range(edge)},
                         {main.ui.SHADOW_ALPHAS[0]})
        # ...and every row of the band beside it.
        self.assertEqual({shadow.get_at((edge, y)).a for y in range(edge)},
                         {main.ui.SHADOW_ALPHAS[0]})

    def test_two_blocks_side_by_side_cast_one_shadow(self):
        # Two blocks standing together have one shadow under them, not one each
        # with a seam between: the band is the same shade all the way across.
        self._block(6, 5)
        self._block(7, 5)

        self._draw()
        self.assertEqual(
            {self._shade(6, 6, dx, 2) for dx in range(2, main.GRID_SIZE)},
            {self._shade(6, 6, 2, 2)})
        self.assertEqual(
            {self._shade(7, 6, dx, 2) for dx in range(1, main.GRID_SIZE)},
            {self._shade(6, 6, 2, 2)})

    def test_two_blocks_stacked_cast_one_shadow(self):
        # The same the other way round: the band down the side of a stack does
        # not restart where one block ends and the next begins.
        self._block(6, 5)
        self._block(6, 6)

        self._draw()
        self.assertEqual(
            {self._shade(7, 5, 2, dy) for dy in range(2, main.GRID_SIZE)},
            {self._shade(7, 5, 2, 2)})
        self.assertEqual(
            {self._shade(7, 6, 2, dy) for dy in range(1, main.GRID_SIZE)},
            {self._shade(7, 5, 2, 2)})

    def test_a_card_casts_its_own_face(self):
        # A card is drawn in its whole square, so its shadow is the square's —
        # but it is still cut out of the card itself, and laid on the board
        # around it like any other item's.
        card = main.CardItem(main.Card.JOKER, main.Card.PRICES[main.Card.JOKER])
        self.assertIsNotNone(main.ui._shadow_overlay(card))

        self.game.cards.append(card)
        self.game._on_item_gained(card)
        cell = self.game.item_cell(card)
        self.assertIsNotNone(cell)

        self._draw()
        self.assertFalse(self._shadowed(cell[0], cell[1], 4, 4))
        self.assertTrue(self._shadowed(cell[0], cell[1] + 1,
                                       main.GRID_SIZE // 2, 1))
