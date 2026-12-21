"""Drawing: the HUD, sidebar, panels, fonts, popups and the CRT filter.

Split out of the old tests/test_run_scoring.py; the shared Game, helpers and
imports live in tests/game_test_case.py.
"""

from tests.game_test_case import *  # noqa: F401,F403


def _flame_pixel(surface, x, y, tol=3):
    """True when a board-fire coloured pixel is within ``tol`` px of (x, y).

    The marble's flames are drawn in the fire's two colours exactly
    (``pygame.draw`` writes them raw), but they flicker and wander, so a sample
    is taken as a small patch rather than a single pixel.
    """
    fire = (main.ui.FIRE_BODY_COLOR, main.ui.FIRE_CORE_COLOR)
    return any(surface.get_at((x + dx, y + dy))[:3] in fire
               for dx in range(-tol, tol + 1)
               for dy in range(-tol, tol + 1))


def _flame_reach(surface, x, y, dx, dy, limit=16):
    """How far a flame reaches from (x, y) along (dx, dy), in pixels."""
    fire = (main.ui.FIRE_BODY_COLOR, main.ui.FIRE_CORE_COLOR)
    reach = 0
    for dist in range(limit + 1):
        if surface.get_at((x + dx * dist, y + dy * dist))[:3] in fire:
            reach = dist
    return reach


class UiTests(GameTestCase):
    """Drawing: the HUD, sidebar, panels, fonts, popups and the CRT filter."""


    def test_none_scorer_block_draws_red_border_after_trigger(self):
        block = main.Block(0, 0, scorer=main.Scorer.NONE, origin=(0, 0))
        block.rect.topleft = (0, 0)
        surface = pygame.Surface([main.GRID_SIZE] * 2)

        # The border is a player toggle, so pin it on for this test.
        prev = main.BLOCK_BORDERS_ON
        main.BLOCK_BORDERS_ON = True
        try:
            block.draw(surface)  # untriggered: white border
            self.assertEqual(surface.get_at((1, main.GRID_SIZE // 2))[:3], main.WHITE)

            block.triggers_left = 0  # triggered during a run
            surface.fill((0, 0, 0))
            block.draw(surface)
            self.assertEqual(surface.get_at((1, main.GRID_SIZE // 2))[:3], main.RED)
        finally:
            main.BLOCK_BORDERS_ON = prev


    def test_no_effect_block_shape_is_scorer_colored(self):
        # A block with no effect has no center icon, so its shape is filled
        # with its scorer's color instead of a plain black interior.
        block = main.Block(0, 0, shape=main.Shape.RECT,
                           scorer=main.Scorer.CHIPS_ADD, origin=(0, 0))
        block.rect.topleft = (0, 0)
        surface = pygame.Surface([main.GRID_SIZE] * 2)
        prev = main.BLOCK_BORDERS_ON
        try:
            main.BLOCK_BORDERS_ON = False
            block.draw(surface)
            expected = main.Scorer.color(main.Scorer.CHIPS_ADD)
            self.assertEqual(surface.get_at(
                (main.GRID_SIZE // 2, main.GRID_SIZE // 2))[:3], expected)
            self.assertEqual(surface.get_at((2, 2))[:3], expected)
        finally:
            main.BLOCK_BORDERS_ON = prev


    def test_a_paired_block_wears_its_id_in_the_bottom_left_corner(self):
        # User request: "For keys, locks, and portals, show their id in their
        # bottom left corner." The pairing number (a portal's, or a key/lock's)
        # is drawn in the block's bottom-left corner, in white, and a block with
        # no pairing shows nothing at all.
        size = main.GRID_SIZE

        def drawn(block):
            surface = pygame.Surface((size, size))
            surface.fill(main.BLACK)
            # The border is a player toggle another test may have thrown on; it
            # is white, so it would read as an id here (see BLOCK_BORDERS_ON).
            previous = main.BLOCK_BORDERS_ON
            main.BLOCK_BORDERS_ON = False
            try:
                block.draw(surface)
            finally:
                main.BLOCK_BORDERS_ON = previous
            return surface

        def glyph_pixels(surface, box):
            return [(x, y) for x in range(box.left, box.right)
                    for y in range(box.top, box.bottom)
                    if surface.get_at((x, y))[:3] == main.WHITE]

        paired = (
            ("portal", main.Block(0, 0, shape=main.Shape.RECT,
                                  scorer=main.Scorer.NONE,
                                  effects=[main.Effect.PORTAL],
                                  portal_number=7, origin=(0, 0))),
            ("key", main.Block(0, 0, shape=main.Shape.KEY,
                               scorer=main.Scorer.NONE, key_number=7,
                               origin=(0, 0))),
            ("lock", main.Block(0, 0, shape=main.Shape.LOCK,
                                scorer=main.Scorer.NONE, key_number=7,
                                origin=(0, 0))),
        )
        corner = pygame.Rect(0, size // 2, size // 2, size // 2)
        for label, block in paired:
            block.rect.topleft = (0, 0)
            surface = drawn(block)
            with self.subTest(block=label):
                self.assertTrue(glyph_pixels(surface, corner),
                                f"the {label}'s id is not in the bottom-left")

        plain = main.Block(0, 0, shape=main.Shape.RECT,
                           scorer=main.Scorer.NONE, origin=(0, 0))
        plain.rect.topleft = (0, 0)
        self.assertFalse(glyph_pixels(drawn(plain), corner),
                         "an unpaired block grew an id")


    def test_no_scorer_line_shapes_draw_black_stroke(self):
        # The thin line shapes draw only a stroke (no fill). A bare no-scorer
        # line block is a plain black wall, matching the black fill of a
        # no-scorer solid shape. A scorer-colored line still paints its
        # scorer's color and a used-up line keeps the red indicator.
        for shape in (main.Shape.LINE, main.Shape.FLAT_LINE,
                      main.Shape.CURVED_SLOPE_LINE, main.Shape.HALF_PIPE):
            block = main.Block(0, 0, shape=shape, scorer=main.Scorer.NONE,
                               origin=(0, 0))
            surface = pygame.Surface([main.GRID_SIZE] * 2)
            surface.fill(main.MARBLE_BOX_COLOR)  # the board behind a wall
            block.draw(surface)
            black_px = [p for p in [(x, y) for x in range(main.GRID_SIZE)
                                    for y in range(main.GRID_SIZE)]
                        if surface.get_at(p)[:3] == main.BLACK]
            self.assertTrue(black_px, f"{shape} no-scorer drew no black stroke")
            # The stroke must be black, never the old white line.
            self.assertFalse(any(surface.get_at(p)[:3] == main.WHITE
                                 for p in black_px),
                             f"{shape} no-scorer line is white")
        # A scorer-colored line keeps its scorer color (not black).
        block = main.Block(0, 0, shape=main.Shape.LINE,
                           scorer=main.Scorer.CHIPS_ADD, origin=(0, 0))
        surface = pygame.Surface([main.GRID_SIZE] * 2)
        surface.fill(main.MARBLE_BOX_COLOR)
        block.draw(surface)
        colored = sum(1 for x in range(main.GRID_SIZE) for y in range(main.GRID_SIZE)
                      if surface.get_at((x, y))[:3]
                      == main.Scorer.color(main.Scorer.CHIPS_ADD))
        self.assertGreater(colored, 0)
        # A used-up line keeps the red used indicator.
        block.triggers_left = 0
        surface.fill(main.BLACK)
        block.draw(surface)
        red = sum(1 for x in range(main.GRID_SIZE) for y in range(main.GRID_SIZE)
                  if surface.get_at((x, y))[:3] == main.RED)
        self.assertGreater(red, 0)


    def test_no_effect_block_draws_no_effect_icon(self):
        # _draw_block_effect_icon draws nothing for a no-effect block (its
        # shape carries the scorer color instead).
        plain = main.Block(0, 0, shape=main.Shape.RECT,
                           scorer=main.Scorer.CHIPS_ADD, origin=(0, 0))
        plain.rect.topleft = (0, 0)
        surface = pygame.Surface([main.GRID_SIZE] * 2)
        plain._draw_effect_icon(surface)
        self.assertTrue(all(surface.get_at((x, y))[:3] == (0, 0, 0)
                            for x in range(0, main.GRID_SIZE, 2)
                            for y in range(0, main.GRID_SIZE, 2)))


    def test_effect_block_shape_is_scorer_colored_with_black_icon(self):
        # A full block (shape + effect + scorer): the shape fills with the
        # scorer's color and the effect glyph is drawn in black on top.
        block = main.Block(0, 0, shape=main.Shape.RECT,
                           effect=main.Effect.BOUNCY,
                           scorer=main.Scorer.CHIPS_ADD, origin=(0, 0))
        block.rect.topleft = (0, 0)
        surface = pygame.Surface([main.GRID_SIZE] * 2)
        prev = main.BLOCK_BORDERS_ON
        try:
            main.BLOCK_BORDERS_ON = False
            block.draw(surface)
            expected = main.Scorer.color(main.Scorer.CHIPS_ADD)
            self.assertEqual(surface.get_at((2, 2))[:3], expected)      # colored shape
            self.assertEqual(surface.get_at((20, 20))[:3], main.BLACK)  # black icon
        finally:
            main.BLOCK_BORDERS_ON = prev


    def test_no_scorer_effect_block_keeps_black_shape_gray_icon(self):
        # A block with no scorer keeps the original look: a black shape with
        # a gray effect icon on top.
        block = main.Block(0, 0, shape=main.Shape.RECT,
                           effect=main.Effect.BOUNCY,
                           scorer=main.Scorer.NONE, origin=(0, 0))
        block.rect.topleft = (0, 0)
        surface = pygame.Surface([main.GRID_SIZE] * 2)
        prev = main.BLOCK_BORDERS_ON
        try:
            main.BLOCK_BORDERS_ON = False
            block.draw(surface)
            self.assertEqual(surface.get_at((2, 2))[:3], main.BLACK)  # black shape
            self.assertEqual(surface.get_at((20, 20))[:3],
                             main.Scorer.color(main.Scorer.NONE))     # gray icon
        finally:
            main.BLOCK_BORDERS_ON = prev


    def test_none_shape_with_effect_dots_are_scorer_colored(self):
        # A Shape.NONE block with an effect draws its dotted square in the
        # scorer's color (the effect icon sits inside the dotted face), and the
        # dots are always drawn even when block borders are turned off. The
        # dotted square is inset 3px so it does not stick out of the cell.
        block = main.Block(0, 0, shape=main.Shape.NONE,
                           effect=main.Effect.BLACK_HOLE,
                           scorer=main.Scorer.CHIPS_ADD, origin=(0, 0))
        block.rect.topleft = (0, 0)
        surface = pygame.Surface([main.GRID_SIZE] * 2)
        prev = main.BLOCK_BORDERS_ON
        try:
            main.BLOCK_BORDERS_ON = False
            block.draw(surface)
            expected = main.Scorer.color(main.Scorer.CHIPS_ADD)
            # The top dashed edge starts 3px in, so (5, 3) is on a dot.
            self.assertEqual(surface.get_at((5, 3))[:3], expected)
            # The inset means the very edge of the cell is not dotted.
            self.assertEqual(surface.get_at((2, 2))[:3], main.BLACK)
        finally:
            main.BLOCK_BORDERS_ON = prev


    def test_none_shape_no_effect_dots_are_scorer_colored(self):
        # A Shape.NONE block with no effect has no icon, so its dotted lines
        # are drawn in the scorer's color (inset 3px inside the cell).
        block = main.Block(0, 0, shape=main.Shape.NONE,
                           scorer=main.Scorer.CHIPS_ADD, origin=(0, 0))
        block.rect.topleft = (0, 0)
        surface = pygame.Surface([main.GRID_SIZE] * 2)
        prev = main.BLOCK_BORDERS_ON
        try:
            main.BLOCK_BORDERS_ON = False
            block.draw(surface)
            expected = main.Scorer.color(main.Scorer.CHIPS_ADD)
            self.assertEqual(surface.get_at((5, 3))[:3], expected)
            # No effect -> no icon at the center (the background shows).
            self.assertEqual(surface.get_at(
                (main.GRID_SIZE // 2, main.GRID_SIZE // 2))[:3], main.BLACK)
        finally:
            main.BLOCK_BORDERS_ON = prev







    def test_the_bar_keeps_the_cash_boxes(self):
        # The two readouts the old shop panel reported — the purse and what the
        # last run earned — are two of the bar's six stat boxes now (user
        # requests: "In order from left to right the boxes should contain:
        # current cash, last run cash gained ...").
        self.game.cash = 321
        self.game.last_run_cash_gained = 45
        self.game.shop_message = ""
        with mock.patch("main.pygame.mouse.get_pos", return_value=(5, 5)):
            self.game.screen.fill(main.BLACK)
            self.game.draw()
        cash = main.ui.cash_caption_rect(self.game)
        gained = main.ui.last_run_cash_rect(self.game)
        self.assertEqual(cash, main.ui.stat_box_rect("cash"))
        self.assertEqual(gained, main.ui.stat_box_rect("last_run"))
        self.assertTrue(self._region_has_color(cash, main.WHITE))
        self.assertTrue(self._region_has_color(gained, main.GREEN))
        # Side by side, in reading order, both inside the bar.
        self.assertLess(cash.right, gained.left)
        self.assertLessEqual(gained.bottom + 1, main.TOP_BAR_HEIGHT)
        self.assertEqual(main.ui.stat_box_value(self.game, "cash"), "$321")
        self.assertEqual(main.ui.stat_box_value(self.game, "last_run"), "$45")

    def _region_has_color(self, rect, color):
        """True when the exact ``color`` appears in the given screen region."""
        return any(self.game.screen.get_at((x, y))[:3] == color
                   for x in range(rect.left, rect.right)
                   for y in range(rect.top, rect.bottom))






    def test_cash_readout_hover_opens_the_breakdown(self):
        # Hovering the shop's "Last run cash gained" readout targets the
        # breakdown, which reads like any other item's info box.
        self.game.last_run_cash_gained = 99
        self.game.last_run_cash_breakdown = {"base": 20, "interest": 4,
                                             "score": 30, "cards": 15,
                                             "scorers": 30}
        rect = main.ui.last_run_cash_rect(self.game)
        target, source = self.game._info_target_at(rect.center)
        self.assertIs(target, main.CASH_BREAKDOWN)
        self.assertEqual(source, "cash")
        self.assertEqual(self.game._item_name(target), "Last run cash gained")
        rows = self.game._describe_item(target)
        self.assertEqual([label for label, _ in rows],
                         ["Base cash", "Interest", "Beat the required score",
                          "Cash cards", "Cash/Lucky scorers", "Essence",
                          "+Cash buffs", "Total"])
        body = " ".join(text for _, text in rows)
        # The Essence line is always shown (a run without the card pays $0),
        # and its prose names the flat amount the card itself would add.
        for amount in ("$20", "$4", "$30", "$15", "$10", "$99"):
            self.assertIn(amount, body)
        # The box lays out and draws like any other hover box.
        width, height, name_lines, desc_lines, hint = self.game._info_layout(
            target, "cash")
        self.assertGreater(width, 0)
        self.assertGreater(height, 0)
        self.assertEqual(name_lines, ["Last run cash gained"])
        self.assertTrue(desc_lines)
        self.assertEqual(hint, [])   # no suggestion line is laid out for anything
        with mock.patch("main.pygame.mouse.get_pos", return_value=rect.center), \
             mock.patch.object(self.game, "_draw_item_info") as draw:
            self.game.draw_sidebar()
        draw.assert_called_once()
        self.assertIs(draw.call_args[0][0], main.CASH_BREAKDOWN)
        self.assertEqual(draw.call_args[0][1], "cash")


    def test_fresh_shows_no_resource_point_line(self):
        # Fresh pays instantly, so owning it adds no points-to-next display.
        self.game.toolbox.add(main.Component.scorer_component(main.Scorer.FRESH, amount=1))
        self.assertEqual(self.game._resource_display(), [])


    def test_picky_resource_display_shows_its_structure_when_owned(self):
        self.game.toolbox.add(main.Component.scorer_component(main.Scorer.PICKY, amount=1))
        self.game.option_points = 1
        self.assertEqual(self.game._resource_display(), [(1, "structure")])


    def test_resource_display_shows_when_scorer_owned(self):
        # No point-banked resource scorer owned -> no lines under cash.
        self.assertEqual(self.game._resource_display(), [])
        # Owning the Shreds scorer as a component shows its points-to-next.
        self.game.toolbox.add(main.Component.scorer_component(main.Scorer.SHREDS, amount=1))
        self.game.shred_points = 1
        self.assertEqual(self.game._resource_display(), [(1, "card")])
        # Owning the Rubble scorer inside a block shows it too.
        self.game.toolbox.add(main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                                             main.Scorer.RUBBLE, 1, 10, "Rubble Rect"))
        self.game.rubble_points = 1
        self.assertEqual(self.game._resource_display(), [(1, "card"), (1, "block")])


    def test_resource_display_shows_for_grid_block(self):
        # Rubble reads as a block reward; the Ideas scorer (its "action" line)
        # is out of the game now (user request: "remove the "ideas" scorer").
        self.game.grid[(1, 1)] = main.Block(1, 1, scorer=main.Scorer.RUBBLE)
        self.game.rubble_points = 3
        self.assertEqual(self.game._resource_display(), [(1, "block")])
        self.assertFalse(any(label == "action"
                             for _points, label in self.game._resource_display()))


    def test_sidebar_describes_a_key_lock_pair(self):
        item = main.BlockItem(0, 0, main.Shape.LOCK, main.Effect.NONE,
                              main.Scorer.NONE, 0, 20, "Lock", key_number=5)
        rows = dict(self.game._describe_item(item))
        self.assertIn("Pair", rows)
        self.assertIn("#5", rows["Pair"])
        self.assertIn("Key", rows["Pair"])
        # A placed half describes its pair too.
        block = main.Block(2, 2, shape=main.Shape.KEY, key_number=5)
        self.assertIn("Pair", dict(self.game._describe_item(block)))
        # A block with no pair has no Pair row.
        plain = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.NONE, 0, 20, "Plain")
        self.assertNotIn("Pair", dict(self.game._describe_item(plain)))


    def test_the_deviation_token_is_coloured_by_its_sign(self):
        # The sidebar colours the deviation token: green above the average, red
        # below, grey for exactly average. Only a bare signed number counts, so
        # the game's other parentheses stay plain.
        self.assertEqual(main.ui._deviation_color("(+2)"), main.GREEN)
        self.assertEqual(main.ui._deviation_color("(-1)"), main.RED)
        self.assertEqual(main.ui._deviation_color("(0)"), main.GRAY)
        # A sentence mark after a token belongs to the sentence, not the token:
        # a resource-point row ends its count with one ("Gives 0.7 rubble point
        # (+0.2). 1 point converts into a random block").
        self.assertEqual(main.ui._deviation_color("(+0.2)."), main.GREEN)
        self.assertEqual(main.ui._deviation_color("(-0.2),"), main.RED)
        self.assertEqual(main.ui._deviation_color("(0);"), main.GRAY)
        for word in ("(including", "itself)", "(8", "px)", "(+35", "chips)",
                     "(both", "(1/4", "(2)", "???"):
            self.assertIsNone(main.ui._deviation_color(word), word)


    def test_the_info_box_states_the_final_magnitude_with_no_deviation_token(self):
        # Every description row states the FINAL number the item gives and
        # nothing beside it (user request: "only show an item's FINAL magnitude
        # that it actually gives when triggered, after all modifiers to the
        # magnitude have been applied"): the "(+15)" token the box used to paint
        # green/red/grey is gone from every row but the Magnitudes chain, which
        # is where the calculation lives.
        token = re.compile(r"\([+-]?\d+(\.\d+)?\)")
        block = main.Block(0, 0, shape=main.Shape.RECT,
                           scorer=main.Scorer.CHIPS_ADD, scorer_amount=45,
                           effects=[main.Effect.PISTON],
                           effect_amounts={main.Effect.PISTON: 1800})
        rows = self.game._describe_item(block)
        for label, text in rows:
            if label == "Magnitudes":
                continue
            self.assertIsNone(token.search(text), (label, text))
        rubble = main.Block(0, 0, scorer=main.Scorer.RUBBLE, scorer_amount=0.6)
        for label, text in self.game._describe_item(rubble):
            if label == "Magnitudes":
                continue
            self.assertIsNone(token.search(text), (label, text))
        # ...and the box still renders, with the green labels it always had.
        with mock.patch("main.pygame.mouse.get_pos", return_value=(5, 5)):
            self.game.screen.fill(main.BLACK)
            main.ui.draw_item_info(self.game, block, "toolbox", (5, 5))
        colors = {self.game.screen.get_at((x, y))[:3]
                  for x in range(self.game.screen.get_width())
                  for y in range(self.game.screen.get_height())}
        self.assertIn(main.GREEN, colors)


    def test_sell_overlay_draws_no_sale_for_role_blocks(self):
        self.game.toolbox.items.clear()
        start = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.START, 0, 0, "Start")
        self.game.toolbox.add(start)
        self.game._equip_block(start)

        self.game.draw()  # the grey NO SALE overlay renders without raising

        self.assertTrue(self.game._unsellable(self.game.selected_toolbox_item))


    def test_a_drawn_role_scorer_becomes_a_plain_rect_block_in_the_shop(self):
        start = self.game.shop._scorer_offer(main.Scorer.START, 2, 1)

        self.assertEqual(start.kind, "block")
        self.assertEqual(start.shape, main.Shape.RECT)
        self.assertEqual(start.effects, [])
        self.assertEqual(start.scorer, main.Scorer.START)
        self.assertEqual(start.price, 109)
        self.assertEqual(start.name, "Start Block")

        finish = self.game.shop._scorer_offer(main.Scorer.FINISH, 2, 1)
        self.assertEqual(finish.kind, "block")
        self.assertEqual(finish.effects, [])
        self.assertEqual(finish.price, 53)
        self.assertEqual(finish.name, "Finish Block")

        # An ordinary scorer is still offered as a scorer component, carrying
        # its OWN rolled magnitude: a continuous deviation from the average.
        chips = self.game.shop._scorer_offer(main.Scorer.CHIPS_ADD, 2, 1)
        self.assertEqual(chips.kind, main.Component.SCORER)
        self.assertEqual(chips.value, main.Scorer.CHIPS_ADD)
        average = main.Scorer.DEFAULT_AMOUNT[main.Scorer.CHIPS_ADD]
        self.assertRolledMagnitude(chips.amount, average)
        self.assertEqual(chips.price,
                         main.scorer_component_price(main.Scorer.CHIPS_ADD))


    def test_every_scorer_color_is_differentiable(self):
        # Every scorer's color must be clearly distinct from every other's:
        # each pair has to differ by at least 50 in at least one RGB channel
        # (e.g. two near-identical grays like old Rubble/Drill, or three
        # same-family blues like +Mult/Random/Summit, would fail this). The
        # ENEMY scorers count too — they are kept out of the player's catalogue
        # but they are scorers all the same, and a block wearing one is drawn in
        # its colour.
        colors = main.Scorer.COLORS
        scorers = list(main.Scorer.ORDER) + list(main.Scorer.ENEMY_SCORERS)
        worst = None
        worst_gap = 256
        for i, a in enumerate(scorers):
            for b in scorers[i + 1:]:
                gap = max(abs(colors[a][0] - colors[b][0]),
                          abs(colors[a][1] - colors[b][1]),
                          abs(colors[a][2] - colors[b][2]))
                if gap < worst_gap:
                    worst_gap = gap
                    worst = (main.Scorer.name(a), main.Scorer.name(b))
        self.assertGreaterEqual(
            worst_gap, 50,
            f"Scorer colors too similar: {worst} differ by only {worst_gap} "
            "in every channel")
        self.assertEqual(len(set(colors.values())), len(scorers))  # all unique


    def test_score_display_draws_with_current_scores(self):
        self.assertGreater(len(main.REQUIRED_SCORES), 0)
        self.game.score_chips = 123
        self.game.score_mult = 4
        self.game.score_total = 492

        # Should render without raising for both below and above the required score.
        self.game.draw()
        self.game.score_total = main.REQUIRED_SCORES[0] + 10
        self.game.draw()


    def test_score_display_draws_unique_count_and_normalized_factors(self):
        # The HUD renders the unique-type count and the D/T/U factor line (each
        # normalized 0..1) without raising.
        self.game.run_time = 2.0
        marble = self._add_marble()
        marble.distance = 500.0
        self.game.touched_shapes = {main.Shape.RECT, main.Shape.SLOPE}
        self.game.touched_effects = {main.Effect.BOUNCY}
        self.game.touched_scorers = {main.Scorer.CHIPS_ADD}
        self.game.draw()


    def test_draw_marble_box_spans_w_and_h_cells_from_topleft(self):
        surface = pygame.Surface((400, 400))
        surface.fill((0, 0, 0))
        x, y, w, h = 12, 20, 3, 2
        main.draw_marble_box(surface, x, y, w, h)
        # Background fills the whole panel interior, inside the border frame.
        self.assertEqual(surface.get_at((x + 8, y + 8))[:3], main.MARBLE_BOX_COLOR)
        self.assertEqual(surface.get_at((x + 8, y + main.GRID_SIZE * h - 8))[:3], main.MARBLE_BOX_COLOR)
        self.assertEqual(surface.get_at((x + main.GRID_SIZE * w - 8, y + 8))[:3], main.MARBLE_BOX_COLOR)
        # ...but nothing is drawn well beyond the panel: the border frame is
        # BORD_WIDTH thick and sits just outside each edge (so sample farther
        # out than the old 5px border test did).
        self.assertEqual(surface.get_at((x - 9, y))[:3], (0, 0, 0))
        self.assertEqual(surface.get_at((x, y - 9))[:3], (0, 0, 0))
        self.assertEqual(surface.get_at((x + main.GRID_SIZE * w + 9, y))[:3], (0, 0, 0))
        self.assertEqual(surface.get_at((x, y + main.GRID_SIZE * h + 9))[:3], (0, 0, 0))


    def test_draw_marble_box_draws_thick_outer_border_and_thin_inner_lines(self):
        surface = pygame.Surface((400, 400))
        surface.fill((0, 0, 0))
        x, y, w, h = 12, 12, 2, 2
        main.draw_marble_box(surface, x, y, w, h)
        grid = (30, 30, 30)
        # The thick outer border is drawn just OUTSIDE the panel's edges: each
        # border line is centered ~4px beyond its edge (a frame around the
        # grid), so sample each line's center along the box's midline.
        mid = main.GRID_SIZE  # halfway across the 2x2 panel
        left = x - main.BORD_WIDTH // 2 - 1
        right = x + w * main.GRID_SIZE + main.BORD_WIDTH // 2
        top = y - main.BORD_WIDTH // 2 - 1
        bottom = y + h * main.GRID_SIZE + main.BORD_WIDTH // 2
        self.assertEqual(surface.get_at((left, y + mid))[:3], grid)
        self.assertEqual(surface.get_at((right, y + mid))[:3], grid)
        self.assertEqual(surface.get_at((x + mid, top))[:3], grid)
        self.assertEqual(surface.get_at((x + mid, bottom))[:3], grid)
        # A single thin interior grid line splits the panel in half.
        self.assertEqual(surface.get_at((x + mid, y + mid))[:3], grid)
        self.assertEqual(surface.get_at((x + mid, y + 2))[:3], grid)
        self.assertEqual(surface.get_at((x + 2, y + mid))[:3], grid)


    def test_fire_draws_flames_when_passing(self):
        self.game.fire_intensity = 1.0
        self.game.draw()  # renders the flames along the bottom edge without raising


    def test_the_fire_burns_up_from_the_bottom_edge(self):
        # User request: "Move the fire, which is currently on the top edge of the
        # screen, to the bottom edge of the screen."
        stub = mock.Mock()
        stub.screen = pygame.Surface((main.SCREEN_WIDTH, main.SCREEN_HEIGHT))
        stub.screen.fill(main.BLACK)
        stub.fire_intensity = main.ui.FIRE_VISUAL_CAP
        # The flames burn along the bottom of the surface the board is drawn
        # into (see Game.render_rect) — the screen itself at rest.
        stub.render_rect = lambda: pygame.Rect(main.MARBLE_BOX_COORDS)
        main.ui.draw_fire(stub)
        width, height = stub.screen.get_size()
        fire = (main.ui.FIRE_BODY_COLOR, main.ui.FIRE_CORE_COLOR)
        # Flames stand on the screen's last row...
        self.assertTrue(any(stub.screen.get_at((x, height - 2))[:3] in fire
                            for x in range(0, width, 8)))
        self.assertTrue(any(stub.screen.get_at((x, height - 20))[:3] in fire
                            for x in range(0, width, 8)))
        # ...and nothing burns along the top edge any more.
        self.assertFalse(any(stub.screen.get_at((x, y))[:3] != main.BLACK
                             for x in range(0, width, 4)
                             for y in range(0, 60)))


    def _flames_along_the_bottom(self):
        """True when the strip above the screen's bottom edge holds fire pixels.

        The flames rise from the screen's BOTTOM edge (user request: "Move the
        fire, which is currently on the top edge of the screen, to the bottom
        edge of the screen"), so they burn UP into the board.
        """
        x = main.MARBLE_BOX_COORDS[0]
        width = main.MARBLE_BOX_COORDS[2]
        y = main.MARBLE_BOX_COORDS[1] + main.MARBLE_BOX_COORDS[3]
        return any(_flame_pixel(self.game.screen, x + dx, y - 12, tol=8)
                   for dx in range(8, width - 8, 8))


    def test_the_board_lights_for_a_run_cleared_by_an_end_of_run_payoff(self):
        # A run can beat its required score only when the xMult it banked lands
        # as the run settles (Stencil's x5, an end-of-run card's measured
        # factor) — the very moment the run stops being active, so no frame of
        # the run itself could have lit the fire. The finish path seeds it for
        # exactly that case, so the frame the player is left looking at really
        # paints the flames along the screen's bottom edge.
        self.game.marbles = []
        marble = self._add_marble()
        marble.finished = True
        self.game.run_active = True
        self.game.run_complete = False
        self.game.run_time = main.TIME_IDEAL
        self.game.score_chips = 30
        self.game.score_mult = 4
        playing_total = self.game._compute_total_score()
        self.game.required_score = int(playing_total) + 1
        self.game.run_xmult_pending = 5.0        # the xMult Stencil banked
        self.game.fire_intensity = 0.0
        self.game.draw()
        # The run is short of its target while it plays, so nothing burns yet.
        self.assertFalse(self._flames_along_the_bottom())
        self.game._handle_block_contacts([])
        self.assertTrue(self.game.run_cleared)
        self.game.draw()
        self.assertTrue(self._flames_along_the_bottom())


    def test_a_large_fire_stays_inside_the_board(self):
        # A strong fire's flames are as wide as they are tall, so the ones at
        # the two ends used to reach past the board's left and right edges and
        # burn over the background beside it. They are narrowed to the room
        # they have now, so even a maximal fire paints nothing outside the
        # board's own width.
        x, y, w, h = main.MARBLE_BOX_COORDS
        # The flames burn up from the screen's bottom edge, so the strip to watch
        # is the whole height a flame can reach, just off each side.
        beside = [(bx, by)
                  for bx in list(range(max(0, x - 70), x))
                  + list(range(x + w, min(main.SCREEN_WIDTH, x + w + 70)))
                  for by in range(max(0, y + h - 140), min(main.SCREEN_HEIGHT,
                                                           y + h + 140))]
        self.game.fire_intensity = 0.0
        self.game.draw()
        cold = {pos: self.game.screen.get_at(pos)[:3] for pos in beside}
        self.game.fire_intensity = main.ui.FIRE_VISUAL_CAP  # the biggest fire
        self.game.draw()
        # Only pixels the fire itself changed count, so any fire-coloured art
        # that happens to sit beside the board is not mistaken for flames.
        burning = [pos for pos in beside
                   if self.game.screen.get_at(pos)[:3] != cold[pos]]
        self.assertFalse(
            burning, f"{len(burning)} fire pixels beside the board, "
                     f"e.g. {burning[:5]}")
        # ...and the fire that is that big is still drawn, on the board.
        self.assertTrue(self._flames_along_the_bottom())


    def test_a_burning_trail_particle_burns_where_it_was_laid(self):
        # The marble's fire trail is the marble's OWN TRAIL PARTICLES: a dot laid
        # while the board is burning carries its own flame (see ui.TrailParticle),
        # standing where the marble was and streaming back the way the marble was
        # travelling THEN. So the fire lies along the path the marble actually
        # took and cannot swing about when the marble bounces — the dots already
        # laid burn on where they are, and only the dots laid afterwards take the
        # new direction.
        right = np.array([200.0, 0.0])
        down = np.array([0.0, 200.0])
        # One burning dot leans BACK the way its marble was going: its flame
        # reaches further behind the dot than in front of it, whether the marble
        # was travelling right or down.
        for velocity, back, front in ((right, (-1, 0), (1, 0)),
                                      (down, (0, -1), (0, 1))):
            single = pygame.Surface(self.game.screen.get_size())
            single.fill((0, 0, 0))
            main.ui.TrailParticle(200, 240, 4.0, main.WHITE, fire=2.0,
                                  velocity=velocity).draw(single)
            self.assertGreater(_flame_reach(single, 200, 240, *back), 2)
            self.assertGreater(_flame_reach(single, 200, 240, *back),
                               _flame_reach(single, 200, 240, *front))
        # A plain dot (the default) draws no fire at all.
        plain = pygame.Surface(self.game.screen.get_size())
        plain.fill((0, 0, 0))
        main.ui.TrailParticle(200, 240, 4.0, main.WHITE).draw(plain)
        self.assertFalse(_flame_pixel(plain, 200, 240, tol=1))
        # A chain of the dots a marble rolling right leaves behind it (4px apart,
        # see main.TRAIL_SPACING): the fire follows the whole path...
        trail = pygame.Surface(self.game.screen.get_size())
        trail.fill((0, 0, 0))
        for i in range(16):
            main.ui.TrailParticle(200 - i * 4, 240, 4.0, main.WHITE, fire=2.0,
                                  velocity=right).draw(trail)
        for dist in range(0, 60, 4):
            self.assertTrue(_flame_pixel(trail, 200 - dist, 240),
                            f"no flame {dist}px along the path")
        # ...and every pixel of it is the board fire's own palette: a burning dot
        # IS its flame, not a marble-coloured dot with a flame painted over it.
        for x in range(200 - 66, 200 + 8):
            for y in range(240 - 8, 240 + 8):
                self.assertIn(trail.get_at((x, y))[:3],
                              ((0, 0, 0), main.ui.FIRE_BODY_COLOR,
                               main.ui.FIRE_CORE_COLOR),
                              f"a stray pixel at {x},{y}")
        # A marble that turns around leaves the fire it has laid where it was:
        # with the marble back at the head of the trail and now travelling the
        # other way, the fire is still BEHIND it along the path it came down,
        # and there is none in the direction it is now heading.
        marble = main.Marble(200, 240)
        marble.velocity = np.array([-200.0, 0.0])  # bounced: heading back left
        main.ui.draw_marble(marble, trail, fire=2.0)
        self.assertTrue(_flame_pixel(trail, 200 - 40, 240))
        self.assertFalse(_flame_pixel(trail, 200 + 12, 240))
        # The halo and the wash are the marble's own (translucent heat, not
        # palette pixels): a warm ring beside it, and its face bluer than cold.
        cold = pygame.Surface(self.game.screen.get_size())
        lit = pygame.Surface(self.game.screen.get_size())
        cold.fill((0, 0, 0))
        lit.fill((0, 0, 0))
        main.ui.draw_marble(marble, lit, fire=2.0)
        main.ui.draw_marble(marble, cold)
        beside = (200, 240 - (int(marble.radius) + 2))
        self.assertEqual(cold.get_at(beside)[:3], (0, 0, 0))
        self.assertNotEqual(lit.get_at(beside)[:3], (0, 0, 0))
        face = (200 + int(marble.radius) // 2, 240)
        self.assertLess(lit.get_at(face)[2], cold.get_at(face)[2])
        # The game lays these particles itself — with the fire's strength at the
        # moment each dot was laid — and paints them, so a marble rolling while
        # the board burns leaves fire behind it.
        self.game.marbles = []
        self.game.run_active = True
        self.game.fire_intensity = 1.0
        rolling = self._add_marble((300, 500))
        rolling.velocity = np.array([300.0, 0.0])
        for _ in range(4):
            self.game.update()
        burning = [p for p in self.game.trail_particles if p.fire > 0]
        self.assertTrue(burning, "the rolling marble laid no burning dots")
        # The newest dot is still under the marble itself; the trail is what it
        # has left behind it and the marble's draw cannot cover.
        behind = [p for p in burning
                  if math.hypot(p.x - rolling.position[0],
                                p.y - rolling.position[1]) > rolling.radius + 2]
        self.assertTrue(behind, "no burning dot was left behind the marble")
        self.game.draw()
        for particle in behind:
            self.assertTrue(
                _flame_pixel(self.game.screen, int(particle.x),
                             int(particle.y)),
                f"the fire at {particle.x},{particle.y} is missing")


    def test_make_icon_draws_a_block_filling_the_surface(self):
        icon = main.make_icon()
        self.assertEqual(icon.get_size(), (main.GRID_SIZE, main.GRID_SIZE))
        # Something is really drawn, whatever random block the icon rolled:
        # at least one opaque pixel exists.
        self.assertTrue(any(icon.get_at((x, y))[3] > 0
                            for x in range(main.GRID_SIZE)
                            for y in range(main.GRID_SIZE)))
        # The "more than one colour" check is done on a FIXED block instead of
        # the random roll: peg + black hole (and any solid shape with borders
        # off) legitimately fills its cell with a single flat colour, which made
        # this test fail whenever the icon happened to roll one of those.
        prev = main.BLOCK_BORDERS_ON
        main.BLOCK_BORDERS_ON = True
        try:
            icon = pygame.Surface([main.GRID_SIZE] * 2, pygame.SRCALPHA)
            main.ui.draw_block(main.Block(0, 0, shape=main.Shape.RECT,
                                          effect=main.Effect.BOUNCY,
                                          scorer=main.Scorer.CHIPS_ADD,
                                          origin=(0, 0)), icon)
        finally:
            main.BLOCK_BORDERS_ON = prev
        colours = {icon.get_at((x, y))[:3] for x in range(main.GRID_SIZE)
                   for y in range(main.GRID_SIZE)}
        self.assertGreater(len(colours), 1)


    def test_make_icon_accepts_all_blocks_without_raising(self):
        # Every shape, effect and scorer must render onto the icon. Each of the
        # three draws through its own branch (the shape's silhouette, the
        # effect's mini, the scorer's mark), so each is rendered against a real
        # partner of the other two rather than against all of them: the full
        # product was 16,000 tiles, and no art branch ever reads a second axis.
        icon = pygame.Surface([main.GRID_SIZE] * 2)

        def render(**parts):
            main.Block(0, 0, origin=(0, 0), **parts).draw(icon)

        for shape in main.Shape.ORDER:
            with self.subTest(shape=main.Shape.name(shape)):
                render(shape=shape, effect=main.Effect.BOUNCY,
                       scorer=main.Scorer.CHIPS_ADD)
        for effect in main.Effect.ORDER:
            with self.subTest(effect=main.Effect.name(effect)):
                render(shape=main.Shape.RECT, effect=effect,
                       scorer=main.Scorer.CHIPS_ADD)
        for scorer in main.Scorer.ORDER:
            with self.subTest(scorer=main.Scorer.name(scorer)):
                render(shape=main.Shape.RECT, effect=main.Effect.BOUNCY,
                       scorer=scorer)


    def test_every_whole_card_match_group_and_action_has_icon_art(self):
        # Every whole card, match group and action must draw SOMETHING onto its
        # icon surface: a new item with no art branch renders as a blank tile
        # (a match-group card falls back to its letter glyph, but an action
        # icon is the only thing on the tile besides the version badge).
        canvas = pygame.Surface((main.GRID_SIZE, main.GRID_SIZE), pygame.SRCALPHA)
        for group in components.MATCH_GROUPS:
            canvas.fill((0, 0, 0, 0))
            label = components.match_group_label(group)
            drawn = main.ui._draw_match_group_mini(
                canvas, group, (main.GRID_SIZE // 2, main.GRID_SIZE // 2),
                main.GRID_SIZE)
            if not drawn:
                # The "No Shape" group has no art of its own: its cards are
                # drawn with the group's letter glyph instead.
                self.assertEqual(group, ("shape", (main.Shape.NONE,)), label)
                continue
            self.assertGreater(canvas.get_bounding_rect().width, 0,
                               f"no icon art for the {label} group")
        for card in main.Card.ORDER:
            art = main.ui._build_whole_card_art(card)
            self.assertGreater(art.get_bounding_rect().width, 0,
                               f"no icon art for card {main.Card.name(card)}")
        for action in main.Action.ORDER:
            art = main.ui._build_action_art(action)
            self.assertGreater(art.get_bounding_rect().width, 0,
                               f"no icon art for action {main.Action.name(action)}")
            # And each action's tile renders its icon (never the letter glyph).
            self.assertTrue(main.ui._draw_action_icon(
                pygame.Surface((main.GRID_SIZE, main.GRID_SIZE), pygame.SRCALPHA),
                action, (main.GRID_SIZE // 2, main.GRID_SIZE // 2),
                main.GRID_SIZE))
        # draw_action draws every action (shop/action area/info box/collection).
        canvas = pygame.Surface((main.GRID_SIZE, main.GRID_SIZE), pygame.SRCALPHA)
        for action in main.Action.ORDER:
            main.ui.draw_action(canvas, main.ActionItem(action, 24),
                                pygame.Rect(0, 0, main.GRID_SIZE, main.GRID_SIZE))


    def test_sidebar_describes_block_components_independently(self):
        item = main.BlockItem(0, 0, main.Shape.CURVED_SLOPE, main.Effect.GRAVITY,
                              main.Scorer.CHIPS_ADD, 10, 20, "Curved Slope +Chips")
        rows = self.game._describe_item(item)
        # ...then the group the whole item is in last (see components.Group).
        # Its TIER is not a row: it is the tag beside the item's name (see
        # ui.draw_rarity_tag). Its keywords are one row, because every block is
        # persistent (user request: "add a keyword, 'persistent': not discarded
        # after each roll. give all blocks this keyword").
        self.assertEqual([label for label, _ in rows],
                         ["Shape - Curved Slope", "Triggers", "Effect - Gravity",
                          "Scorer - +Chips", "Keywords", "Trigger",
                          "Group - Block"])
        self.assertIn("persistent", dict(rows)["Keywords"])
        self.assertIn("arc", main.shape_description(item.shape))
        self.assertIn("gravity", main.effect_description(item.effect).lower())
        self.assertIn("10", main.scorer_description(item.scorer, item.scorer_amount))


    def test_sidebar_describes_component(self):
        # A piece's own row, the pair saying when it fires and what it adds, then
        # the group it belongs to (see components.Group / Trigger); its tier rides
        # as the tag beside the name.
        shape = main.Component.shape_component(main.Shape.SLOPE)
        self.assertEqual([label for label, _ in self.game._describe_item(shape)],
                         ["Shape - Slope", "Triggers", "Group - Part"])
        effect = main.Component.effect_component(main.Effect.BOUNCY)
        self.assertEqual([label for label, _ in self.game._describe_item(effect)],
                         ["Effect - Bouncy", "Triggers", "Group - Part"])
        scorer = main.Component.scorer_component(main.Scorer.MULT_MUL, amount=3)
        self.assertEqual([label for label, _ in self.game._describe_item(scorer)],
                         ["Scorer - xMult", "Triggers", "Group - Part"])


    def test_info_box_targets_hovered_shop_item_without_buying(self):
        self._stock_shelf(3)
        # A shop offer is an item lying on the board now, so the info box finds
        # it by the square it stands on — and hovering never buys it.
        item = self.game.shop.items[0]
        cash_before = self.game.cash
        target, source = self.game._info_target_at(self._item_pos(item))
        self.assertIs(target, item)
        self.assertEqual(source, "shop")
        self.assertEqual(self.game.cash, cash_before)


    def test_info_box_layout_describes_item(self):
        # The hover info box lays out the item's name, price and description
        # rows. The yellow suggestion it used to lay out at the bottom is gone
        # (user request: "remove the yellow helper text at the bottom of the
        # pop-up"), so nothing is measured for one.
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 10, 20, "B")
        width, height, name_lines, desc_lines, hints = self.game._info_layout(
            block, "board")
        self.assertGreater(width, 0)
        self.assertGreater(height, 0)
        self.assertTrue(name_lines)
        self.assertTrue(desc_lines)
        self.assertEqual(hints, [])


    def test_draw_sidebar_is_noop_without_hovered_item(self):
        # The info box only appears when the cursor is over an item; hovering
        # empty space draws nothing.
        with mock.patch("main.pygame.mouse.get_pos", return_value=(5, 5)), \
             mock.patch.object(self.game, "_draw_item_info") as draw:
            self.game.draw_sidebar()
        draw.assert_not_called()


    def test_draw_sidebar_renders_hovered_item(self):
        # Hovering over an owned item (it lies on a board square now) draws its
        # info box.
        self.game.toolbox.items.clear()
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 10, 20, "B")
        self.game.toolbox.add(block)
        pos = self._item_pos(block)
        with mock.patch("main.pygame.mouse.get_pos", return_value=pos), \
             mock.patch.object(self.game, "_draw_item_info") as draw:
            self.game.draw_sidebar()
        draw.assert_called_once()
        self.assertIs(draw.call_args[0][0], block)
        self.assertEqual(draw.call_args[0][1], "board")


    def test_info_box_size_scales_with_description(self):
        # more description text produces a taller (and wider) box.
        short = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 10, 20, "S")
        long = main.BlockItem(0, 0, main.Shape.PIPE, main.Effect.NONE,
                              main.Scorer.CHIPS_ADD, 10, 20, "L",
                              effects=[main.Effect.SLIPPERY, main.Effect.FRAGILE,
                                       main.Effect.GRAVITY, main.Effect.BOUNCY,
                                       main.Effect.ROTATE])
        w1, h1, *_ = self.game._info_layout(short, "board")
        w2, h2, *_ = self.game._info_layout(long, "board")
        self.assertGreater(h2, h1)  # more description rows -> taller box
        self.assertGreaterEqual(w2, w1)


    def test_the_info_box_draws_no_yellow_suggestion(self):
        # User request: "remove the yellow helper text at the bottom of the
        # pop-up." The box is still laid out and drawn, and nothing yellow lands
        # in it — inside it or spilling past its edge.
        self.game.cards.append(main.CardItem(main.Card.HOARD, 50))
        item = self._place_shop_offer(main.Component.SHAPE)
        pos = self._item_pos(item)
        width, height, _names, _desc, hint_lines = self.game._info_layout(item, "shop")
        self.assertEqual(hint_lines, [])
        self.assertGreater(width, 0)
        self.assertGreater(height, 0)
        rect = self.game._info_box_rect(item, "shop")
        self.game.screen.fill((0, 0, 0))
        self.game._draw_item_info(item, "shop", pos)
        yellow = [(px, py)
                  for py in range(max(0, rect.top), min(main.SCREEN_HEIGHT, rect.bottom))
                  for px in range(max(0, rect.left - 200),
                                  min(main.SCREEN_WIDTH, rect.right + 200))
                  if self.game.screen.get_at((px, py))[:3] == main.YELLOW]
        self.assertFalse(yellow, yellow[:4])


    def test_the_box_adds_a_now_row_for_state_dependent_items(self):
        # A scorer or card that pays for the state of something gets one extra
        # row saying what it pays with the game as it stands (see
        # Game._live_payoff_row); a fixed payoff needs none, because its
        # description already states it.
        self.game.unlocked_cells = {(x, 0) for x in range(main.GRID_WIDTH)}
        roomy = main.Component.scorer_component(main.Scorer.ROOMY, amount=2,
                                                col=1, row=1)
        self.game.toolbox.items.append(roomy)
        _w, _h, _names, desc_lines, _hint = self.game._info_layout(roomy, "board")
        self.assertIn("Now", [text for text, kind in desc_lines if kind == "label"])
        body = " ".join(text for text, kind in desc_lines if kind == "body")
        self.assertIn(f"Gives +{2 * len(self.game.unlocked_cells)} chips", body)
        # A card with a measure of its own (Stencil: the free card slots).
        card = main.CardItem(main.Card.STENCIL, 46)
        self.game.cards.append(card)
        _w, _h, _names, desc_lines, _hint = self.game._info_layout(card, "board")
        body = " ".join(text for text, kind in desc_lines if kind == "body")
        self.assertIn("Pays x", body)
        self.assertIn("of 5 card slots free", body)
        # A fixed scorer has no such row.
        flat = main.Component.scorer_component(main.Scorer.CHIPS_ADD, amount=30,
                                               col=1, row=1)
        self.game.toolbox.items.append(flat)
        _w, _h, _names, desc_lines, _hint = self.game._info_layout(flat, "board")
        labels = [text for text, kind in desc_lines if kind == "label"]
        self.assertNotIn("Now", labels)


    def test_the_info_box_sits_in_the_bottom_left_corner(self):
        # User request: "put the info pop-up in the bottom-left corner with a
        # 10px margin." Every item's box is measured to its own content but
        # placed by the same rule, whatever the pointer is doing.
        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.CHIPS_ADD, 10, 20, "B")
        for source in ("toolbox", "board", "shop", "collection"):
            with self.subTest(source=source):
                rect = self.game._info_box_rect(item, source)
                self.assertEqual(rect.left, main.ui.INFO_BOX_MARGIN)
                self.assertEqual(rect.bottom,
                                 main.SCREEN_HEIGHT - main.ui.INFO_BOX_MARGIN)
                self.assertGreater(rect.width, 0)
                self.assertGreater(rect.height, 0)
                self.assertLessEqual(rect.right, main.SCREEN_WIDTH)
                self.assertGreaterEqual(rect.top, main.ui.INFO_BOX_MARGIN)

    def test_the_corner_box_is_the_same_place_for_every_item(self):
        # The corner is the corner: a short item and a long one differ in size
        # only, never in where they are anchored.
        short = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 10, 20, "B")
        self.game.cards.append(main.CardItem(main.Card.HOARD, 50))
        long_item = self._place_shop_offer(main.Component.SHAPE)

        first = self.game._info_box_rect(short, "toolbox")
        second = self.game._info_box_rect(long_item, "shop")

        self.assertEqual(first.left, second.left)
        self.assertEqual(first.bottom, second.bottom)
        self.assertLessEqual(first.top, second.top)   # the taller one reaches up


    def test_the_explorer_paints_the_units_a_marble_has_been_in(self):
        # While Explorer is owned, every board unit a marble has been in this
        # run is repainted in the title screen's own background colour, so the
        # player watches the card's measure fill square by square. draw_board
        # paints it, so it sits under the grid lines and every placed block.
        self.game.visited_cells = {(2, 3)}
        visited = self._grid_pos(2, 3)
        neighbour = self._grid_pos(3, 3)
        self.game.screen.fill(main.BG_COLOR)
        main.ui.draw_board(self.game)
        # Without the card every unit keeps the plain board colour.
        self.assertEqual(tuple(self.game.screen.get_at(visited))[:3],
                         main.MARBLE_BOX_COLOR)
        # The title screen's own background, read off a real title-screen draw.
        self.game.title_screen = True
        self.game.draw()
        title_bg = tuple(self.game.screen.get_at((4, 4)))[:3]
        self.game.title_screen = False
        self.game.cards.append(main.CardItem(main.Card.EXPLORER, 25))
        self._seat_cards()
        self.game.screen.fill(main.BG_COLOR)
        main.ui.draw_board(self.game)
        self.assertEqual(tuple(self.game.screen.get_at(visited))[:3], title_bg)
        # An unvisited unit is untouched, so the trail reads as a trail.
        self.assertEqual(tuple(self.game.screen.get_at(neighbour))[:3],
                         main.MARBLE_BOX_COLOR)
        # A card disabled for the run (Card cutter) applies no effect, so it
        # paints no trail either — see Game._has_card.
        self.game.disabled_card = self.game.cards[-1]
        self.game.screen.fill(main.BG_COLOR)
        main.ui.draw_board(self.game)
        self.assertEqual(tuple(self.game.screen.get_at(visited))[:3],
                         main.MARBLE_BOX_COLOR)


    def test_the_info_box_takes_the_same_colour_as_the_inventory(self):
        # The hover box is a panel like the inventory and the shop, so it is
        # filled with their colour (see panel_fill) — the running trial's own
        # tint — rather than the game's own panel colour, which under a trial
        # left it the only red box on a tinted screen.
        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.CHIPS_ADD, 10, 20, "B")
        pos = (main.SCREEN_WIDTH // 2, main.SCREEN_HEIGHT // 2)
        self.game.trials_enabled = True
        self.game.current_trial = main.Trial.CRUMBLING
        self.game.screen.fill(main.BG_COLOR)
        self.game._draw_item_info(item, "toolbox", pos)
        rect = self.game._info_box_rect(item, "toolbox")
        tint = main.ui.panel_fill(self.game)
        self.assertEqual(tint, main.Trial.panel_color(main.Trial.CRUMBLING))
        self.assertNotEqual(tint, main.MARBLE_BOX_COLOR)
        # Just inside the box's 5px black border, clear of the text (which
        # stops 12px short of the edge, see info_layout).
        inside = (rect.right - 8, rect.centery)
        self.assertEqual(tuple(self.game.screen.get_at(inside))[:3], tint)
        # Without a trial both the inventory and the box go back to the game's
        # own panel colour.
        self.game.current_trial = None
        self.game.screen.fill(main.BG_COLOR)
        self.game._draw_item_info(item, "toolbox", pos)
        self.assertEqual(tuple(self.game.screen.get_at(inside))[:3],
                         main.MARBLE_BOX_COLOR)


    def test_sidebar_describes_placed_block(self):
        block = main.Block(2, 3, shape=main.Shape.CURVED_SLOPE, effect=main.Effect.GRAVITY,
                           scorer=main.Scorer.CHIPS_ADD, scorer_amount=10)
        rows = self.game._describe_item(block)
        self.assertEqual([label for label, _ in rows],
                         ["Shape - Curved Slope", "Triggers", "Effect - Gravity",
                          "Scorer - +Chips", "Keywords", "Trigger",
                          "Group - Block"])
        # The pair says when a block pays and what it pays for.
        self.assertEqual(dict(rows)["Triggers"],
                         "(collision -> +10 chips, gravity)")
        self.assertIn("arc", main.shape_description(block.shape))


    def test_sidebar_shows_trigger_limit_for_placed_block(self):
        block = main.Block(2, 3, shape=main.Shape.RECT, scorer=main.Scorer.CHIPS_ADD, scorer_amount=10)
        block.triggers_left = 0
        rows = self.game._describe_item(block)
        trigger = next(text for label, text in rows if label == "Trigger")
        self.assertIn("once per run", trigger)
        self.assertIn("0 left", trigger)


    def test_sidebar_shows_trigger_limit_for_blockitem(self):
        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE, main.Scorer.CHIPS_ADD, 10, 20, "B")
        labels = [label for label, _ in self.game._describe_item(item)]
        self.assertIn("Trigger", labels)


    def test_item_name_includes_effects_shape_scorer_and_trigger_limit(self):
        # A slippery, fragile pipe that grants +chips twice per run.
        item = main.BlockItem(0, 0, main.Shape.PIPE, main.Effect.NONE, main.Scorer.CHIPS_ADD,
                              10, 20, "Pipe +Chips", trigger_limit=2,
                              effects=[main.Effect.SLIPPERY, main.Effect.FRAGILE])
        self.assertEqual(self.game._item_name(item), "Slippery Fragile Pipe +Chips v2")


    def test_item_name_for_placed_block_uses_parts(self):
        block = main.Block(0, 0, shape=main.Shape.PIPE, scorer=main.Scorer.CHIPS_ADD,
                           scorer_amount=10, trigger_limit=2,
                           effects=[main.Effect.SLIPPERY, main.Effect.FRAGILE])
        self.assertEqual(self.game._item_name(block), "Slippery Fragile Pipe +Chips v2")


    def test_item_name_omits_none_effect_and_shows_v1(self):
        # A block with no real effects reads "Shape Scorer v1".
        block = main.Block(0, 0, shape=main.Shape.RECT, scorer=main.Scorer.CHIPS_ADD, scorer_amount=10)
        self.assertEqual(self.game._item_name(block), "Rect +Chips v1")


    def test_item_name_for_component_keeps_its_name(self):
        comp = main.Component.shape_component(main.Shape.PIPE)
        self.assertEqual(self.game._item_name(comp), "Pipe")


    def test_marble_types_draw_without_raising(self):
        # Every marble type renders (shaded sphere + rolling feature) without
        # raising, at rest and while spinning.
        for mt in main.MarbleType.ORDER:
            marble = main.Marble(400, 300)
            marble.marble_type = mt
            if mt == main.MarbleType.RUBBER_BALL:
                marble.color = (200, 50, 50)
                marble.color2 = (50, 50, 200)
            elif mt == main.MarbleType.PING_PONG:
                marble.color = main.PING_PONG_COLORS[0]
                marble.color2 = main.PING_PONG_COLORS[1]
            marble.spin_angle = 1.0
            marble.velocity = np.array([40.0, 0.0])
            marble.draw(self.game.screen)





    def test_new_shapes_draw_without_raising(self):
        # Both the filled block draw and the outline-only icon draw handle each
        # new shape (borders on and off).
        for shape in self._new_shapes():
            for borders in (True, False):
                prev = main.BLOCK_BORDERS_ON
                main.BLOCK_BORDERS_ON = borders
                try:
                    surface = pygame.Surface([main.GRID_SIZE] * 2)
                    block = main.Block(0, 0, shape=shape,
                                       scorer=main.Scorer.CHIPS_ADD, origin=(0, 0))
                    block.draw(surface)
                    main.ui.draw_block_shape_only(
                        main.Block(0, 0, shape=shape, origin=(0, 0)), surface)
                finally:
                    main.BLOCK_BORDERS_ON = prev


    def test_card_scorer_draw_covers_every_scorer(self):
        # The shop's random card scorers are drawn from the full set, so no
        # scorer is quietly excluded from every card offer. (The per-condition
        # phase pools went with the conditions: there is one pool now.)
        random.seed(20240607)
        rolled = {main._random_card_scorer() for _ in range(400)}
        self.assertEqual(rolled, set(components.CARD_SCORERS))


    def test_xmult_collision_card_particles_are_red(self):
        # xMult rewards always multiply now, so their particle is always RED
        # (the removed add path was the only BLUE one).
        value = _group_card(main.match_group_for_shape(main.Shape.SLOPE),
                            main.Scorer.MULT_MUL)
        self.game.cards = [main.CardItem(value, 40)]
        self._seat_cards()
        self.game.score_mult = 1

        self._card_fire(main.Block(0, 5, shape=main.Shape.SLOPE, scorer=main.Scorer.NONE))

        self.assertEqual(self.game.score_particles[-1].color, main.RED)


    def test_resource_display_shows_for_resource_scorer_card(self):
        # Owning a card built with a point-banked scorer shows its line.
        self.game.toolbox.items.clear()
        self.game.cards.clear()
        self.assertEqual(self.game._resource_display(), [])
        value = _group_card(main.match_group_for_shape(main.Shape.PIPE),
                            main.Scorer.RUBBLE)
        self.game.cards.append(main.CardItem(value, 40))
        self.game.rubble_run_gain = 1
        self.assertEqual(self.game._resource_display(), [(1, "block")])


    def test_shape_effect_cards_draw_their_shape_or_effect_icon(self):
        # Shape/effect cards render the icon of the shape/effect they are
        # based on (instead of a letter glyph) while keeping the card's
        # colored background.
        for value in (_shape_card_value(main.Shape.PIPE, components.Card.SCORE_MULT),
                      _effect_card_value(main.Effect.BOUNCY, components.Card.SCORE_MULT)):
            surf = pygame.Surface((main.GRID_SIZE, main.GRID_SIZE))
            main.ui.draw_card(surf, main.CardItem(value, 18), surf.get_rect())
            bg = main.Card.COLORS[value]
            # A spot left of the centered icon keeps the card's background.
            self.assertEqual(surf.get_at((5, surf.get_height() // 2))[:3], bg)
            # The shape/effect icon is drawn somewhere in the card's interior.
            self.assertTrue(any(
                surf.get_at((x, y))[:3] != bg
                for x in range(8, surf.get_width() - 8)
                for y in range(8, surf.get_height() - 8)))


    # --- CRT screen filter (F2) -----------------------------------------

    def test_the_crt_filter_bends_darkens_and_scanlines_the_frame(self):
        # A flat frame makes the filter's own marks easy to read: the glass
        # curves the picture, the scanlines thin every other row, and the
        # vignette dims the sides and corners.
        width, height = main.SCREEN_WIDTH, main.SCREEN_HEIGHT
        surface = pygame.Surface((width, height))
        surface.fill((200, 200, 200))
        main.crt.apply(surface)
        middle = (width // 2, height // 2)
        # The middle keeps its colour, but on only one of two adjacent rows: the
        # other is a scanline gap.
        rows = [surface.get_at((middle[0], middle[1] + step))[0]
                for step in (0, 1)]
        self.assertGreater(max(rows), 190)
        self.assertLess(min(rows), max(rows) - 20)
        # The screen stays FILLED with the picture: curving the glass crops the
        # picture's own outer part away instead of framing it in black, so not
        # one pixel of the whole frame — corners and edges included — is dark.
        pixels = pygame.surfarray.array3d(surface)
        self.assertGreater(int(pixels.min()), 0)
        # The corners and the top/bottom edges are dimmer than the middle (the
        # vignette), but still clearly lit.
        for point in ((2, 2), (width - 3, 2), (2, height - 3),
                      (width // 2, 1), (width // 2, height - 2)):
            lit = max(surface.get_at((point[0], point[1] + step))[0]
                      for step in (0, 1))
            self.assertGreater(lit, 60, point)
            self.assertLess(lit, max(rows), point)
        # ...and the sides are dimmed the same way.
        side = max(surface.get_at((width - 30, middle[1] + step))[0]
                   for step in (0, 1))
        self.assertGreater(side, 0)
        self.assertLess(side, max(rows))
        # Running it again (a second frame) is harmless.
        main.crt.apply(surface)


    def test_the_crt_filter_magnifies_the_picture_to_fill_the_screen(self):
        # Sampling inwards along the tube's curve magnifies the picture, so
        # content close to an edge is pushed further out — past the edge, where
        # the curve crops it away — rather than pulled inwards and shrunk.
        width, height = main.SCREEN_WIDTH, main.SCREEN_HEIGHT
        surface = pygame.Surface((width, height))
        surface.fill((40, 40, 40))
        surface.fill(main.WHITE, pygame.Rect(0, 30, width, 3))
        main.crt.apply(surface)
        bright = [y for y in range(60)
                  if surface.get_at((width // 2, y))[:3][0] > 150]
        self.assertTrue(bright)
        # The line started at row 30 and has been pulled up the screen.
        self.assertLess(max(bright), 30)
        # Its mirror image near the bottom is pulled down the same way.
        surface.fill((40, 40, 40))
        surface.fill(main.WHITE, pygame.Rect(0, height - 33, width, 3))
        main.crt.apply(surface)
        bright = [y for y in range(height - 60, height)
                  if surface.get_at((width // 2, y))[:3][0] > 150]
        self.assertTrue(bright)
        self.assertGreater(min(bright), height - 33)


    def test_the_icon_crt_filter_scanlines_vignettes_and_bulges_an_icon(self):
        # The icon filter is the screen filter in miniature (see crt.apply_icon;
        # it is what a NEGATIVE item's icon wears): the square it is given is
        # scanlined on every other row, dimmed at the corners (the vignette),
        # and bulged — its rim is squeezed towards the middle, so a line drawn
        # near the edge bows inwards at the top and bottom of the icon while the
        # middle of the picture stays where it was.
        size = 24
        flat = pygame.Surface((size, size), pygame.SRCALPHA)
        flat.fill((200, 200, 200, 255))
        main.crt.apply_icon(flat)
        middle = (size // 2, size // 2)
        rows = [flat.get_at((middle[0], middle[1] + step))[0] for step in (0, 1)]
        self.assertGreater(max(rows), 150)
        self.assertLess(min(rows), max(rows) - 20)          # scanlines
        corner = max(flat.get_at((step, 0))[0] for step in (0, 1))
        self.assertGreater(corner, 20)
        self.assertLess(corner, max(rows) - 40)             # vignette
        # The bands tile the square: not one pixel is left unpainted, and the
        # icon keeps its alpha (-1 for a small square is not filtered at all).
        self.assertTrue(all(flat.get_at((x, y))[3] == 255
                            for x in range(size) for y in range(size)))
        line = pygame.Surface((size, size), pygame.SRCALPHA)
        line.fill((0, 0, 0, 255))
        line.fill((255, 255, 255, 255), pygame.Rect(3, 0, 1, size))
        main.crt.apply_icon(line)

        def brightest(y):
            values = [line.get_at((x, y))[0] for x in range(size)]
            return max(range(size), key=lambda x: values[x])

        self.assertEqual(brightest(size // 2), 3)
        self.assertGreater(brightest(0), 3)
        self.assertGreater(brightest(size - 1), 3)


    def test_f2_toggles_the_crt_filter_and_remembers_it(self):
        # F2 flips the filter on every screen and the choice is stored with the
        # profile's other data, so it survives a relaunch.
        old_path, old_flag = metagame.FILE_PATH, self.game.crt_filter
        metagame.FILE_PATH = os.path.join(tempfile.mkdtemp(), "metagame.json")
        metagame.reset()
        try:
            self._press(pygame.K_F2)
            self.assertNotEqual(self.game.crt_filter, old_flag)
            self.assertEqual(metagame.crt_filter(), self.game.crt_filter)
            self.assertIn("CRT filter", self.game.shop_message)
            # Persisted: a fresh load of the same file agrees.
            metagame.reset()
            self.assertEqual(metagame.crt_filter(), self.game.crt_filter)
            self._press(pygame.K_F2)
            self.assertEqual(self.game.crt_filter, old_flag)
            metagame.reset()
            self.assertEqual(metagame.crt_filter(), old_flag)
        finally:
            metagame.FILE_PATH = old_path
            metagame.reset()
            self.game.crt_filter = old_flag


    def test_present_filters_the_frame_only_while_it_is_on(self):
        # The filter is the last thing done to a finished frame, and only while
        # it is switched on; the finished frame is then blitted to the window in
        # one go, so the window never shows a half-filtered (or unfiltered)
        # frame — that used to make the picture strobe.
        old_flag = self.game.crt_filter
        frame, display = self.game.screen, self.game.display
        try:
            # The game draws off-screen: the frame buffer is not the window.
            self.assertIsNot(frame, display)
            self.assertIs(display, pygame.display.get_surface())
            self.assertEqual(frame.get_size(),
                             (main.SCREEN_WIDTH, main.SCREEN_HEIGHT))
            with mock.patch("main.crt.apply") as apply, \
                    mock.patch("main.pygame.display.flip") as flip:
                self.game.crt_filter = True
                self.game._present()
                apply.assert_called_once_with(frame)
                self.assertTrue(flip.called)
                apply.reset_mock()
                self.game.crt_filter = False
                self.game._present()
                apply.assert_not_called()
                self.assertTrue(flip.called)
            # What the window shows is the FINISHED frame: with the filter off
            # it is the frame as drawn, and with it on it is the filtered one
            # (not the unfiltered one that was just drawn over).
            self.game.crt_filter = False
            frame.fill((10, 20, 30))
            self.game._present()
            self.assertEqual(display.get_at((5, 5))[:3], (10, 20, 30))
            self.game.crt_filter = True
            with mock.patch("main.crt.apply",
                            side_effect=lambda surface: surface.fill((0, 200, 0))):
                self.game._present()
            self.assertEqual(display.get_at((5, 5))[:3], (0, 200, 0))
        finally:
            self.game.crt_filter = old_flag


    def test_drawing_a_screen_does_not_present_it(self):
        # Presenting is _present's job ALONE (see run): a screen's draw function
        # that flipped the window itself would show its unfinished, unfiltered
        # frame for a moment before the filtered one, which is the flicker.
        old_title = self.game.title_screen
        try:
            with mock.patch("main.pygame.display.flip") as flip:
                self.game.title_screen = False
                main.ui.draw(self.game)
                flip.assert_not_called()
                self.game.title_screen = True
                main.ui.draw(self.game)
                flip.assert_not_called()
        finally:
            self.game.title_screen = old_title
        # ...and no screen in ui presents at all (the ones that used to be able
        # to are the menu screens).
        self.assertNotIn("pygame.display.flip", inspect.getsource(main.ui))


    def test_every_font_is_the_shared_garet_heavy_one(self):
        # ui's small labels used to build pygame's EMBEDDED default font inline
        # (Font(None, n)), so they were the one part of the game not drawn in
        # garet-heavy — and one Font per frame. Every module the game is split
        # over is checked: main.py, the drawing/state modules it names, and the
        # mixins the Game is assembled from (see game.py).
        parts = {"main": main, "ui": main.ui, "cards": main.cards,
                 "save_system": main.save_system, "profiles": main.profiles,
                 "achievements": main.achievements, "collection": main.collection,
                 "metagame": main.metagame, "crt": main.crt}
        for cls in type(self.game).__mro__:
            module = sys.modules.get(cls.__module__)
            if module is not None and getattr(module, "__file__", None):
                parts[cls.__name__] = module
        for name, module in parts.items():
            source = inspect.getsource(module)
            self.assertEqual(source.count("Font(None"), 0, name)
            if name != "CoreMixin":  # the mixin that holds __init__'s font table
                self.assertEqual(source.count("pygame.font"), 0, name)
        # The only creation sites are the two lines of the table Game.__init__
        # builds (the garet-heavy roles, then the title face).
        self.assertEqual(
            inspect.getsource(main.Game.__init__).count("pygame.font.Font"), 2)

        # Every role is bound to a garet-heavy font of the size it asks for...
        for role, size in main.FONT_SIZES.items():
            bound = main.ui.font(role)
            self.assertIs(bound, main.ui.FONTS[role])
            wanted = max(1, int(size * main.FONT_SCALE))
            upright = pygame.font.Font(main.GARET_FONT_PATH, wanted)
            if role == "italic":
                # The sidebar's COMMENT face (see Game.__init__): the same
                # garet-heavy at the same size, SLANTED — a pygame italic is a
                # flag on the instance, and it does move the glyph metrics.
                self.assertTrue(bound.get_italic())
                self.assertFalse(upright.get_italic())
                continue
            self.assertEqual(bound.size("Hxg1"), upright.size("Hxg1"))
            # ...which is not what the default font would have drawn for it.
            self.assertNotEqual(bound.size("Hxg1"),
                                pygame.font.Font(None, wanted).size("Hxg1"))
        # The title face is its own typeface, and every named attribute is the
        # very object in the table (so main's own screens and ui agree).
        self.assertEqual(main.ui.FONTS["title"].size("Hxg1"),
                         pygame.font.Font(main.TITLE_FONT_PATH, 90).size("Hxg1"))
        self.assertIs(main.ui.FONTS["tiny"], self.game.tiny_font)
        self.assertIs(main.ui.FONTS["small"], self.game.small_font)
        self.assertIs(main.ui.FONTS["font"], self.game.font)
        self.assertIs(main.ui.FONTS["required"], self.game.required_font)
        self.assertIs(main.ui.FONTS["total"], self.game.total_font)
        self.assertIs(main.ui.FONTS["title"], self.game.main_title_font)
        # Asking for a role nobody bound is a clear error, not a silent
        # fallback to some font built on the spot.
        with self.assertRaises(KeyError):
            main.ui.font("no-such-role")


    def test_drawing_never_builds_a_font(self):
        # The regression itself: each of these draws used to build a throwaway
        # default font of its own — for an 8 ball, one per marble per frame.
        screen = self.game.screen
        rect = pygame.Rect(0, 0, main.GRID_SIZE, main.GRID_SIZE)
        with mock.patch("main.pygame.font.Font") as build:
            key = main.Block(2, 2, shape=main.Shape.KEY, scorer=main.Scorer.CASH,
                             scorer_amount=15, origin=(80, 80))
            key.key_number = 3
            main.ui.draw_block(key, screen)
            portal = main.Block(3, 2, scorer=main.Scorer.CASH, scorer_amount=15,
                                origin=(120, 80),
                                effects=[main.Effect.PORTAL, main.Effect.BOUNCY])
            portal.portal_number = 2       # a pairing number AND the "+" mark
            main.ui.draw_block(portal, screen)
            main.ui.draw_token(screen, _token(main.Scorer.CASH, 15,
                                               runs_left=2), rect)
            main.ui.draw_action(screen, main.ActionItem(main.Action.DEATH, 24,
                                                        version=2), rect)
            # Ids with no art at all fall back to a letter glyph, and a version
            # tag rides on every action tile.
            for item in (main.CardItem(0, 24), main.ActionItem(0, 24)):
                main.ui.draw_card(screen, item, rect)
                main.ui.draw_action(screen, item, rect)
            main.ui._draw_match_group_mini(
                screen, main.match_group_for_shape(main.Shape.PIPE),
                rect.center, 12)
            main.ui._draw_marble_eight_feature(
                main.Marble(20, 20), pygame.Surface((40, 40), pygame.SRCALPHA),
                20, 20, 2 * main.MARBLE_RADIUS)
            build.assert_not_called()

        # The 8 ball's digit is cached per size instead of rebuilt per frame,
        # and a bigger marble gets a bigger digit.
        self.assertIs(main.ui._eight_digit(10), main.ui._eight_digit(10))
        self.assertGreater(main.ui._eight_digit(20).get_width(),
                           main.ui._eight_digit(10).get_width())


    def test_binding_hands_the_ui_the_live_games_fonts(self):
        # The table follows whichever Game is running (a fresh Game rebinds it).
        old = dict(main.ui.FONTS)
        try:
            fresh = main.Game()
            self.assertIs(main.ui.font("tiny"), fresh.tiny_font)
            self.assertIsNot(main.ui.font("tiny"), old["tiny"])
            self.assertIs(main.ui.font("mini"), fresh.fonts["mini"])
        finally:
            main.ui.bind_fonts(old)
        self.assertIs(main.ui.font("tiny"), self.game.tiny_font)


    def test_a_rolled_v2_action_shows_up_in_a_pack_and_in_grants(self):
        def expected(offer):
            """The version a rolled 2 really leaves: a one-version card is clamped."""
            return 2 if main.Action.can_upgrade(offer.value) else 1

        def action_offers(count):
            """Loose tool offers that came up an ACTION (the kind deals both)."""
            offers = []
            for _ in range(count):
                offer = self.game.shop._offer_of(main.Pack.TOOL_KIND, 0, 0)
                if offer.kind == "action":
                    offers.append(offer)
            return offers

        with mock.patch("rolling.random_action_version", return_value=2):
            # Actions come out of the counter's loose TOOL kind now (the shelf
            # sells structures, see Shop._random_offer), so that offer is the
            # one that has to carry the rolled version.
            offers = action_offers(60)
            self.assertTrue(offers)
            self.assertEqual([o.version for o in offers],
                             [expected(o) for o in offers])
            self.assertIn(2, {o.version for o in offers})
            self.game.actions.clear()
            self.assertIsNotNone(self.game._grant_random_tool())
            granted = self.game.actions[-1] if self.game.actions else None
            if granted is not None:
                self.assertEqual(granted.version, expected(granted))

        with mock.patch("rolling.random_action_version", return_value=1):
            versions = [o.version for o in action_offers(60)]
            self.assertTrue(versions)
            self.assertEqual(versions, [1] * len(versions))


    def test_an_upgraded_action_says_so_in_its_name_and_info_box(self):
        v1 = main.ActionItem(main.Action.DEATH, 24)
        v2 = main.ActionItem(main.Action.DEATH, 24, version=2)
        # Only the upgraded one carries its version in its name, so it reads as
        # upgraded in the messages and the info box's title.
        self.assertEqual(self.game._item_name(v1), "Death")
        self.assertEqual(self.game._item_name(v2), "Death v2")
        self.assertEqual(dict(self.game._describe_item(v1))["Version"],
                         "v1 — upgrade to v2 for "
                         f"${self.game._inflated(main.ACTION_UPGRADE_COST)}")
        upgraded_row = dict(self.game._describe_item(v2))["Version"]
        self.assertIn("v2", upgraded_row)
        self.assertIn("fully upgraded", upgraded_row)


    @unittest.skipUnless(hasattr(main.Card, "JOKER"), NAMED_CARDS_GONE)
    def test_pillar_card_particle_appears_near_fullest_column(self):
        # Pillar's start-phase particle pops when it adds mult for the fullest
        # column's blocks.
        self.game.grid[(0, 0)] = main.Block(0, 0)
        self.game.grid[(3, 0)] = main.Block(3, 0)
        self.game.grid[(3, 1)] = main.Block(3, 1)
        self.game.grid[(3, 2)] = main.Block(3, 2)  # column 3 is fullest
        self.game.cards.append(main.CardItem(main.Card.PILLAR, 25))
        self._seat_cards()
        self.game.score_mult = 1
        self.game._apply_cards()
        self.assertEqual(len(self.game.score_particles), 1)
        p = self.game.score_particles[0]
        # Pillar pays +2 mult a block (user request: "Pillar: +2 mult instead
        # of +1"), so three blocks pop "+6".
        self.assertEqual(p.text, "6")
        self.assertEqual(p.color, main.BLUE)


    def test_cards_spawn_one_particle_each_when_affecting_score(self):
        # Each card emits exactly one particle per score-affecting event, so
        # three cards affecting the score yield exactly three particles.
        # (Joker pays no start-of-run total any more: it raises the height bonus
        # every block gets, so Synthesizer pays the mult here instead.)
        self.game.cards.append(main.CardItem(main.Card.SYNTHESIZER, 25))
        self._seat_cards()
        self.game.cards.append(main.CardItem(main.Card.BANKER, 25))
        self._seat_cards()
        self.game.grid[(0, 0)] = main.Block(0, 0)
        self.game.grid[(3, 0)] = main.Block(3, 0)
        self.game.grid[(3, 1)] = main.Block(3, 1)  # fullest column
        self.game.cards.append(main.CardItem(main.Card.PILLAR, 25))
        self._seat_cards()
        self.game.cash = 100
        self.game.score_chips = 1
        self.game.score_mult = 1
        self.game._apply_cards()
        self.assertEqual(len(self.game.score_particles), 3)


    def test_chips_block_spawns_green_particle(self):
        block = main.Block(0, 0, scorer=main.Scorer.CHIPS_ADD, scorer_amount=10)
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game.run_active = True
        self.game._handle_block_contacts([block])
        self.assertEqual(len(self.game.score_particles), 1)
        p = self.game.score_particles[0]
        self.assertEqual(p.text, "10")
        self.assertEqual(p.color, main.GREEN)
        self.assertEqual((p.x, p.y), (block.rect.centerx, block.rect.centery))


    def test_mult_add_block_spawns_blue_particle(self):
        block = main.Block(0, 0, scorer=main.Scorer.MULT_ADD, scorer_amount=2)
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game.run_active = True
        self.game._handle_block_contacts([block])
        p = self.game.score_particles[0]
        self.assertEqual(p.text, "2")
        self.assertEqual(p.color, main.BLUE)


    def test_mult_mul_block_spawns_red_particle(self):
        block = main.Block(0, 0, scorer=main.Scorer.MULT_MUL, scorer_amount=1.5)
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game.run_active = True
        self.game._handle_block_contacts([block])
        p = self.game.score_particles[0]
        self.assertEqual(p.text, "1.5")
        self.assertEqual(p.color, main.RED)


    def test_quick_block_spawns_blue_particle(self):
        # Quick pays MULT now (user request: "make the 'quick' scorer pay mult
        # instead of chips, proportional to the speed of the marble when it hits
        # the block"), so its particle is a blue mult one.
        block = main.Block(0, 0, scorer=main.Scorer.QUICK)
        marble = self._add_marble()
        marble.velocity = np.array([2000.0, 0.0])
        marble.collisions_this_tick = [block]
        self.game.run_active = True
        self.game.score_mult = 0
        self.game._handle_block_contacts([block])
        p = self.game.score_particles[0]
        self.assertEqual(p.text, f"{2000.0 * main.QUICK_SCALE:g}")
        self.assertEqual(p.color, main.BLUE)


    @unittest.skipUnless(hasattr(main.Card, "JOKER"), NAMED_CARDS_GONE)
    def test_a_start_mult_card_spawns_blue_particle_at_its_board_square(self):
        # A start-of-run mult card pops its particle on the card's own board
        # square (Joker pays no start-of-run total any more: see
        # test_height.JokerHeightTests, so Synthesizer stands in here).
        self.game.cards.append(main.CardItem(main.Card.SYNTHESIZER, 25))
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        # The card is only on the BOARD once it is drawn from the deck, so it is
        # dealt a square (see Game._on_item_gained) — after the Start block has
        # its own, so the card cannot be laid out on top of it.
        self.game._on_item_gained(self.game.cards[0])
        self.game.reset_run()
        p = self.game.score_particles[0]
        self.assertEqual(p.text, "3")
        self.assertEqual(p.color, main.BLUE)
        self.game.ensure_board_cells()
        rect = self.game._board_item_rect(*self.game.item_cell(self.game.cards[0]))
        self.assertEqual((p.x, p.y), (rect.centerx, rect.centery))


    @unittest.skipUnless(hasattr(main, "Condition"), CONDITIONS_COMMENTED_OUT)
    def test_explorer_card_spawns_red_particle_at_finish(self):
        self.game.cards.append(main.CardItem(main.Card.EXPLORER, 25))
        block = main.Block(0, 0, shape=main.Shape.SLOPE, scorer=main.Scorer.FINISH)
        marble = self._add_marble()
        # Half the board visited: 2 units, i.e. a x1.5 factor.
        self.game.visited_cells = {(gx, gy) for gx in range(main.GRID_WIDTH // 2)
                                   for gy in range(main.GRID_HEIGHT)}
        marble.collisions_this_tick = [block]
        marble.finished = True
        self.game.run_active = True
        self.game.run_complete = False
        self.game.score_mult = 1
        self.game._handle_block_contacts([block])
        factor = 1.5
        p = self.game.score_particles[0]
        self.assertEqual(p.text, self.game._particle_amount_text(factor))
        self.assertEqual(p.color, main.RED)
        # The popup appears where the run ended (on the marble), so it is
        # visible instead of being lost at the top-of-screen card area.
        self.assertEqual((p.x, p.y), (float(marble.position[0]), float(marble.position[1])))


    def test_score_particles_jump_up_fade_and_get_pruned(self):
        p = main.ScoreParticle(100, 100, "+10", main.GREEN, self.game.font)
        start_y = p.y
        for _ in range(60):
            p.update(main.DT)
        self.assertLess(p.y, start_y)  # jumped upward out of the block
        self.assertGreater(p.age, 0)
        self.assertFalse(p.dead())  # still fading
        self.game.score_particles.append(p)
        for _ in range(240):
            self.game.update()
        self.assertEqual(self.game.score_particles, [])  # faded away and pruned


    def test_score_particles_clear_on_new_game(self):
        self.game.score_particles.append(
            main.ScoreParticle(100, 100, "+10", main.GREEN, self.game.font))
        self.game.reset_game()
        self.assertEqual(self.game.score_particles, [])


    def test_trail_particle_shrinks_fades_and_dies(self):
        p = main.TrailParticle(100, 100, 4.0, main.MARBLE_COLOR)
        self.assertFalse(p.dead())
        # The trail dot is rendered on an SRCALPHA surface so it can fade.
        self.assertTrue(p._surf.get_flags() & main.pygame.SRCALPHA)
        surf = main.pygame.Surface((40, 40))
        p.draw(surf)  # draws without raising
        for _ in range(50):  # 50 frames = 0.83s > life 0.6s
            p.update(main.DT)
        self.assertTrue(p.dead())
        # After death the game prunes it from the trail list.
        game = main.Game()
        game.title_screen = False
        game.trail_particles = [p]
        for _ in range(10):
            game.update()
        self.assertEqual(game.trail_particles, [])


    def test_card_describes_and_draws(self):
        # A match-group card (Pipe x +Mult) has a name and description, draws,
        # and renders in the card area.
        card = _card_item(main.match_group_for_shape(main.Shape.PIPE),
                          main.Scorer.MULT_ADD)
        rows = self.game._describe_item(card)
        self.assertTrue(any("Pipe" in label for label, _ in rows))
        self.assertTrue(any("+4 mult" in text for _, text in rows))
        surface = main.pygame.Surface((main.GRID_SIZE, main.GRID_SIZE))
        main.draw_shop_item(surface, card, surface.get_rect())
        self.game.cards.append(card)
        self.game.draw()  # renders the card area
        self.assertIn("Pipe", self.game._item_name(card))


    def test_only_a_rounds_covered_runs_draw_a_trial(self):
        # A run that plays a trial draws it fresh, run by run (exactly as the
        # game always did), while a run that plays no trial draws nothing.
        self.game.difficulty = main.Difficulty.LEVEL_3  # last two runs only
        with mock.patch.object(main.Game, "_roll_trial",
                               return_value=main.Trial.SPEEDRUN) as roll:
            self.game._choose_trial(0)  # the round's first run: no trial
            self.assertIsNone(self.game.current_trial)
            self.game._choose_trial(1)
            self.assertEqual(self.game.current_trial, main.Trial.SPEEDRUN)
            self.game._choose_trial(2)
            self.assertEqual(self.game.current_trial, main.Trial.SPEEDRUN)
        self.assertEqual(roll.call_count, 2, "one draw per trial run")


    def test_the_new_save_screen_picks_the_difficulty(self):
        # The picker's buttons set the level of the save about to begin (the
        # marble click then starts it with that level), and opening the screen
        # for a new save starts from the default level.
        old_saves = save_system.SAVES_DIR
        save_system.SAVES_DIR = tempfile.mkdtemp()
        try:
            save_system.begin_new_game_selection(self.game, 3)
            self.assertTrue(self.game.marble_selecting)
            self.assertEqual(self.game.difficulty, main.DEFAULT_DIFFICULTY)

            self._click(self.game.difficulty_button_rect(2).center)
            self.assertEqual(self.game.difficulty, main.Difficulty.LEVEL_3)

            # Picking the marble begins the save, and the chosen level (like
            # the upgrade toggle) survives the game reset that does it.
            save_system.start_new_game_with_marble(self.game, main.MarbleType.EIGHT_BALL)
            self.assertFalse(self.game.marble_selecting)
            self.assertEqual(self.game.difficulty, main.Difficulty.LEVEL_3)
            self.assertEqual(self.game.marble_type, main.MarbleType.EIGHT_BALL)
            self.assertEqual(self.game.save_slot, 3)
        finally:
            shutil.rmtree(save_system.SAVES_DIR, ignore_errors=True)
            save_system.SAVES_DIR = old_saves


    def test_trial_box_draws_title_and_description(self):
        # With no trial, the box draws nothing; with a trial it renders the
        # title + description without raising.
        self.game.current_trial = None
        self.game.draw_trial_box()
        self.game.current_trial = main.Trial.HANDS_TIED
        self.game.draw_trial_box()
        self.game.current_trial = main.Trial.CARD_CUTTER
        self.game.draw_trial_box()
        self.game.current_trial = main.Trial.DEAD_ZONE
        self.game.draw_trial_box()
        self.game.current_trial = main.Trial.ALL_FINISHES
        self.game.draw_trial_box()


    def test_the_screen_background_is_a_grid_of_the_running_trials_tile(self):
        # The WHOLE screen is covered in the running trial's tessellation, one
        # tile per lattice cell and nothing else drawn over it: the pattern is
        # the background as it is, with no shading pass on top.
        self.game.trials_enabled = True
        self.game.current_trial = main.Trial.SPEEDRUN
        size = main.ui.TILE_SIZE

        self.game.screen.fill((1, 2, 3))
        main.ui.draw_background(self.game)
        tile = main.ui._tile_art(main.Trial, main.Trial.SPEEDRUN)
        columns = main.SCREEN_WIDTH // size
        rows = main.SCREEN_HEIGHT // size
        for cell_x, cell_y, px, py in ((0, 0, 10, 10),
                                       (columns - 1, 0, size - 10, 10),
                                       (columns // 2, rows // 2, 40, 40),
                                       (0, rows - 1, 10, size - 10),
                                       (columns - 1, rows - 1, size - 10,
                                        size - 10)):
            with self.subTest(cell=(cell_x, cell_y)):
                self.assertEqual(
                    tuple(self.game.screen.get_at((cell_x * size + px,
                                                   cell_y * size + py)))[:3],
                    tuple(tile.get_at((px, py)))[:3],
                    f"cell ({cell_x}, {cell_y}) is not the trial's tile")

        # The whole screen is covered, edge to edge: the very last pixel is a
        # tile pixel too, not a leftover of the old flat fill.
        self.assertEqual(
            tuple(self.game.screen.get_at(
                (main.SCREEN_WIDTH - 1, main.SCREEN_HEIGHT - 1)))[:3],
            tuple(tile.get_at((size - 1, size - 1)))[:3])

        # A different trial paints a different pattern, and the background is
        # built once per trial.
        corner = (10, 10)
        self.game.current_trial = main.Trial.ALL_FINISHES
        main.ui.draw_background(self.game)
        self.assertNotEqual(tuple(self.game.screen.get_at(corner))[:3],
                            tuple(tile.get_at(corner))[:3])
        self.assertEqual(
            tuple(self.game.screen.get_at(corner))[:3],
            tuple(main.ui._tile_art(main.Trial,
                                    main.Trial.ALL_FINISHES).get_at(corner))[:3])
        self.assertIs(main.ui._tile_background(main.Trial, main.Trial.ALL_FINISHES),
                      main.ui._tile_background(main.Trial,
                                               main.Trial.ALL_FINISHES))

    def test_a_running_trials_panels_take_its_own_colour(self):
        # The board is filled with the running trial's tile colour, a little
        # lighter, so the play area takes the run's palette instead of the game's
        # own panel colour. (The shop panel is gone — its offers are items on the
        # board now — and the inventory and trays went the same way: the board
        # carries the items, see Game.ensure_board_cells.)
        self.game.trials_enabled = True
        self.game.unlocked_cells = {(x, y) for x in range(main.GRID_WIDTH)
                                    for y in range(main.GRID_HEIGHT)}
        self.game.screen.fill((1, 2, 3))
        self.game.current_trial = main.Trial.SPEEDRUN
        main.ui.draw(self.game)
        tint = main.Trial.panel_color(main.Trial.SPEEDRUN)
        self.assertEqual(tint, components.shade(main.Trial.COLORS[main.Trial.SPEEDRUN],
                                                main.Trial.PANEL_LIGHT))
        self.assertNotEqual(tint, main.MARBLE_BOX_COLOR)
        # A square no item stands on, so the board's own fill is what is read.
        cell = (2, main.GRID_HEIGHT - 3)
        self.assertIsNone(self.game.item_at_cell(cell))
        x, y = self.game.cell_to_screen(*cell)
        pos = (x + main.GRID_SIZE // 2, y + main.GRID_SIZE // 2)
        self.assertEqual(tuple(self.game.screen.get_at(pos))[:3], tint)

    def test_the_panels_stay_readable_under_every_trial(self):
        # The panels carry white text, so no trial may tint them so light that
        # the text disappears — the near-white all-finishes tile goes the other
        # way and darkens them instead.
        for trial in main.Trial.ORDER:
            with self.subTest(trial=main.Trial.name(trial)):
                tint = main.Trial.panel_color(trial)
                brightness = sum(tint) / 3
                self.assertGreaterEqual(brightness, 40)
                self.assertLessEqual(brightness, main.Trial.PANEL_LIGHT_LIMIT + 40)
                if sum(main.Trial.COLORS[trial]) / 3 > main.Trial.PANEL_LIGHT_LIMIT:
                    self.assertLess(brightness,
                                    sum(main.Trial.COLORS[trial]) / 3,
                                    "a near-white tile darkens its panels")

    def test_locked_squares_show_the_background_while_a_trial_runs(self):
        # A locked board square is painted with the BACKGROUND (its pattern while
        # a trial runs, the flat colour otherwise — see _draw_locked_backdrop),
        # while an unlocked square takes the trial's panel tint. With the trial
        # system switched off there is no tint at all (the same gate panel_fill
        # has: see Game.active_trial).
        self.game.current_trial = main.Trial.SPEEDRUN
        self.game.trials_enabled = False
        self.assertEqual(main.ui.panel_fill(self.game), main.MARBLE_BOX_COLOR)
        self.game.trials_enabled = True
        panel = main.ui.panel_fill(self.game)
        self.assertEqual(panel, main.Trial.panel_color(main.Trial.SPEEDRUN))
        self.game.current_trial = None
        self.assertEqual(main.ui.panel_fill(self.game), main.MARBLE_BOX_COLOR)

    def test_the_background_is_the_plain_colour_without_a_trial(self):
        # No trial running: the screen keeps the game's flat background colour.
        self.game.current_trial = None
        self.game.screen.fill((1, 2, 3))
        main.ui.draw_background(self.game)
        for pos in ((0, 0), (main.SCREEN_WIDTH - 1, 0),
                    (main.SCREEN_WIDTH // 2, main.SCREEN_HEIGHT // 2),
                    (0, main.SCREEN_HEIGHT - 1)):
            self.assertEqual(tuple(self.game.screen.get_at(pos))[:3],
                             main.BG_COLOR)

    def test_the_trial_display_takes_the_same_panel_colour_as_the_shop(self):
        # The display is a panel like the inventory and the shop, so it takes
        # the same fill (see panel_fill) — the trial's own colour while one runs,
        # and the game's own panel colour with none. It never carries the tile
        # itself: the tile is the SCREEN's background (see draw_background).
        box = main.TRIAL_BOX_RECT
        cases = (("trial", main.Trial.SPEEDRUN),
                 ("another trial", main.Trial.SKY_HIGH),
                 ("yet another", main.Trial.SINGULARITY),
                 ("no trial", None))
        for label, trial in cases:
            with self.subTest(case=label):
                self.game.trials_enabled = True
                self.game.current_trial = trial
                self.game.screen.fill(main.BG_COLOR)
                self.game.draw_trial_box()
                fill = main.ui.panel_fill(self.game)
                expected = (main.Trial.panel_color(trial)
                            if trial is not None else main.MARBLE_BOX_COLOR)
                self.assertEqual(fill, expected)
                # A 4px strip down the panel's left edge, clear of the rounded
                # corners: inside the panel, and out of reach of the centred
                # title and description, so a tile painted into the box would
                # show up here immediately.
                for pos in ((box.left + 4, box.top + 10),
                            (box.left + 4, box.top + 40),
                            (box.left + 4, box.bottom - 16)):
                    self.assertEqual(
                        tuple(self.game.screen.get_at(pos))[:3], fill)
        self.game.current_trial = main.Trial.SPEEDRUN

    def test_a_discovered_trials_collection_icon_is_its_tile(self):
        # The collection shows the same tile as the trial's icon...
        collection.discover_trial(main.Trial.SHUFFLED)
        entries = self.game._collection_entries()
        entry = next(e for e in entries
                     if e[0] == "trial" and e[1] == main.Trial.SHUFFLED)
        self.assertTrue(entry[4], "a trial needs an icon in the collection")
        self.assertTrue(entry[5], "the trial was just discovered")

        self.game.screen.fill(main.BG_COLOR)
        icon_rect = pygame.Rect(40, 40, main.GRID_SIZE, main.GRID_SIZE)
        main.ui.draw_collection_icon(self.game, "trial", main.Trial.SHUFFLED,
                                     icon_rect)
        tile = main.ui._tile_art(main.Trial, main.Trial.SHUFFLED)
        for px, py in ((10, 10), (30, 20), (20, 35)):
            self.assertEqual(tuple(self.game.screen.get_at(
                (icon_rect.x + px, icon_rect.y + py)))[:3],
                tuple(tile.get_at((px, py)))[:3])
        # ...while an undiscovered trial still shows the ??? square.
        entry = next(e for e in entries
                     if e[0] == "trial" and e[1] == main.Trial.INFLATION)
        self.assertTrue(entry[4])
        self.assertFalse(entry[5])

    def test_trial_box_shows_no_trial_once_it_is_disabled(self):
        # Buying the trial away leaves the display up (showing NO TRIAL) so the
        # player can still click its halves; with trials switched off for the
        # save, the box disappears entirely.
        self.game.trials_enabled = True
        self.game.current_trial = None
        with mock.patch("main.pygame.mouse.get_pos", return_value=(0, 0)):
            self.game.screen.fill(main.BLACK)
            self.game.draw_trial_box()
        box = main.TRIAL_BOX_RECT
        colors = {self.game.screen.get_at((x, y))[:3]
                  for x in range(box.left, box.right)
                  for y in range(box.top, box.bottom)}
        self.assertIn((255, 215, 0), colors)  # the box border/title
        self.game.trials_enabled = False
        with mock.patch("main.pygame.mouse.get_pos", return_value=(0, 0)):
            self.game.screen.fill(main.BLACK)
            self.game.draw_trial_box()
        colors = {self.game.screen.get_at((x, y))[:3]
                  for x in range(box.left, box.right)
                  for y in range(box.top, box.bottom)}
        self.assertEqual(colors, {(0, 0, 0)})


    def test_trial_display_hover_shows_the_buy_options(self):
        # Hovering the display while building overlays the two options; a run
        # in progress (or the cursor elsewhere) shows none.
        self.game.trials_enabled = True
        self.game.current_trial = main.Trial.LONG_RUN
        self.game.cash = 1000
        with mock.patch("main.pygame.mouse.get_pos",
                        return_value=main.TRIAL_BOX_RECT.center), \
             mock.patch("main.ui.draw_trial_options") as draw:
            self.game.draw_trial_box()
        draw.assert_called_once()
        with mock.patch("main.pygame.mouse.get_pos", return_value=(5, 5)), \
             mock.patch("main.ui.draw_trial_options") as draw:
            self.game.draw_trial_box()
        draw.assert_not_called()
        self.game.run_active = True
        with mock.patch("main.pygame.mouse.get_pos",
                        return_value=main.TRIAL_BOX_RECT.center), \
             mock.patch("main.ui.draw_trial_options") as draw:
            self.game.draw_trial_box()
        draw.assert_not_called()


    def test_trial_display_options_draw_without_raising(self):
        # The overlay renders in every combination (affordable / not, trial
        # running / not) and covers each half of the display.
        self.game.trials_enabled = True
        for trial in (main.Trial.LONG_RUN, None):
            for cash in (0, 1000):
                self.game.current_trial = trial
                self.game.cash = cash
                left, right = main.ui.draw_trial_options(
                    self.game, main.TRIAL_BOX_RECT)
                self.assertEqual(left.width, main.TRIAL_BOX_RECT.width // 2)
                self.assertEqual(right.right, main.TRIAL_BOX_RECT.right)


    def test_the_message_sits_in_the_screen_s_bottom_corner(self):
        # The bar is the three sections and nothing else (the six boxes now reach
        # the marble column), so the game's one line of feedback lives in the
        # bottom-left corner of the screen (see BAR_MESSAGE_RECT).
        lines, rect = main.ui.shop_message_layout(self.game, "Sold")
        self.assertEqual(len(lines), 1)
        self.assertEqual(rect.left, main.BAR_MESSAGE_RECT.left)
        self.assertEqual(rect.top, main.BAR_MESSAGE_RECT.top)
        self.assertGreaterEqual(rect.top, main.MARBLE_BOX_COORDS[1])
        self.assertLessEqual(rect.bottom, main.SCREEN_HEIGHT)
        # ...and a full message fits there too: one line if it fits, two tiny
        # ones when it does not.
        for message in ("Refreshed shop ($20)",
                        "Disassembled Slippery Fragile Pipe +Chips v2 "
                        f"(${main.DISASSEMBLE_COST})"):
            long_lines, long_rect = main.ui.shop_message_layout(self.game, message)
            self.assertIn(len(long_lines), (1, 2))
            self.assertEqual(long_rect.left, main.BAR_MESSAGE_RECT.left)
            self.assertLessEqual(long_rect.bottom, main.SCREEN_HEIGHT)


    def test_shop_message_draws_in_the_bottom_corner(self):
        # Drawing the game with a shop message paints it where the layout puts
        # it, over the board's bottom-left corner — never over the bar.
        self.game.shop_message = "Refreshed shop ($20)"
        _lines, rect = main.ui.shop_message_layout(self.game, self.game.shop_message)
        with mock.patch("main.pygame.mouse.get_pos", return_value=(5, 5)):
            self.game.screen.fill(main.BLACK)
            self.game.draw()
        colors = {self.game.screen.get_at((x, y))[:3]
                  for x in range(rect.left, rect.right)
                  for y in range(rect.top, rect.bottom)}
        self.assertIn(main.YELLOW, colors)
        self.assertGreaterEqual(rect.top, main.TOP_BAR_HEIGHT)


    def test_all_finishes_trial_no_longer_paints_the_border(self):
        # The trial puts finish BLOCKS on the board now (user request: "convert a
        # random 1/4 of locked board squares on the frontier into finish
        # blocks"), so the window's frame is the plain board border whether the
        # trial is playing or not. Sample just inside the window's left edge at
        # mid-height, where no board item is laid out (items are dealt to the
        # free squares nearest the Start block, so they gather round it).
        border_px = (main.MARBLE_BOX_COORDS[0] + main.BORD_WIDTH // 2,
                     main.MARBLE_BOX_COORDS[1] + main.MARBLE_BOX_COORDS[3] // 2)
        self.game.trials_enabled = True
        self.game.current_trial = main.Trial.ALL_FINISHES
        self.game.draw()
        self.assertEqual(self.game.screen.get_at(border_px)[:3], (30, 30, 30))
        self.game.current_trial = main.Trial.HANDS_TIED
        self.game.draw()
        self.assertEqual(self.game.screen.get_at(border_px)[:3], (30, 30, 30))







    def test_disabled_card_draws_dimmed(self):
        joker = _card_item(main.match_group_for_shape(main.Shape.PIPE),
                           main.Scorer.MULT_ADD)
        self.game.cards.append(joker)
        self.game._on_item_gained(joker)
        self.game.disabled_card = joker
        self.game.draw()  # renders the dimmed card without raising

        # A card disabled by the Card cutter trial is dimmed, so the player can
        # see which card got cut. The card lies on a board square.
        cell = self._item_cell(joker)
        rect = self.game._board_item_rect(*cell)

        def brightness():
            return sum(sum(self.game.screen.get_at((x, y))[:3])
                       for x in range(rect.left, rect.right)
                       for y in range(rect.top, rect.bottom))

        self.game.disabled_card = None
        self.game.draw()
        plain = brightness()
        self.game.disabled_card = joker
        self.game.draw()
        cut = brightness()
        self.assertLess(cut, plain)


    def test_title_screen_achievements_button_opens_tab(self):
        # The title screen's ACHIEVEMENTS button opens the achievements tab.
        self.game.title_screen = True
        event = mock.Mock()
        event.type = main.pygame.MOUSEBUTTONDOWN
        event.button = 1
        pos = main.ACHIEVEMENTS_BUTTON_RECT.center
        with mock.patch("main.pygame.mouse.get_pos", return_value=pos), \
             mock.patch("main.pygame.event.get", return_value=[event]):
            self.game.handle_events()
        self.assertFalse(self.game.title_screen)
        self.assertTrue(self.game.achievements_open)


    def test_title_screen_ignores_clicks_away_from_slots(self):
        self.game.title_screen = True
        event = mock.Mock()
        event.type = main.pygame.MOUSEBUTTONDOWN
        event.button = 1
        with mock.patch("main.pygame.mouse.get_pos", return_value=(20, 20)), \
             mock.patch("main.pygame.event.get", return_value=[event]):
            self.game.handle_events()
        self.assertTrue(self.game.title_screen)  # still on the title screen


    def test_title_screen_draws_slots_and_achievements_button(self):
        self.game.title_screen = True
        self.game.draw()  # renders the title + save slots + ACHIEVEMENTS button
        self.assertTrue(main.ACHIEVEMENTS_BUTTON_RECT.collidepoint(main.ACHIEVEMENTS_BUTTON_RECT.center))
        # After starting a game the normal game draws.
        self.game.title_screen = False
        self.game.draw()


    def test_touched_types_are_per_run_and_filtered(self):
        # A SLOPE block records its shape; each game starts with empty sets.
        game1 = main.Game()
        b1 = main.Block(0, 0, shape=main.Shape.SLOPE, effect=main.Effect.BOUNCY,
                        scorer=main.Scorer.CHIPS_ADD, scorer_amount=10)
        marble = main.Marble(300, 300)
        marble.collisions_this_tick = [b1]
        game1.marbles.append(marble)
        game1.run_active = True
        game1._handle_block_contacts([b1])
        self.assertEqual(game1.touched_shapes, {main.Shape.SLOPE})
        self.assertEqual(len(game1.touched_shapes) + len(game1.touched_effects) + len(game1.touched_scorers), 3)

        # A fresh game touching a RECT block records no shape (RECT is excluded
        # by the uniqueness filter), so only its effect and scorer count.
        game2 = main.Game()
        b2 = main.Block(1, 1, shape=main.Shape.RECT, effect=main.Effect.BOUNCY,
                        scorer=main.Scorer.CHIPS_ADD, scorer_amount=10)
        marble2 = main.Marble(300, 300)
        marble2.collisions_this_tick = [b2]
        game2.marbles.append(marble2)
        game2.run_active = True
        game2._handle_block_contacts([b2])
        self.assertEqual(game2.touched_shapes, set())
        self.assertEqual(len(game2.touched_shapes) + len(game2.touched_effects) + len(game2.touched_scorers), 2)


    def test_continuing_past_the_game_over_overlay_sets_up_the_next_run(self):
        # CONTINUE on the game-over screen resumes endless play with the next
        # run's own target (the run that ended there never got the normal
        # advance).
        self.game.run_number = main.TOTAL_RUNS
        self.game.required_score = 12345
        self.game.game_over = True

        self._click(main.GAME_OVER_CONTINUE_BUTTON_RECT.center)

        self.assertFalse(self.game.game_over)
        self.assertTrue(self.game.continue_past_game_over)
        self.assertEqual(self.game.required_score,
                         main.get_next_required_score(main.TOTAL_RUNS))
        self.assertEqual(self.game.round_index,
                         main.TOTAL_RUNS // main.RUNS_PER_ROUND)
        self.assertEqual(self.game.run_in_round,
                         main.TOTAL_RUNS % main.RUNS_PER_ROUND)


    def test_the_five_stat_boxes_read_the_game(self):
        # User request: "In order from left to right the boxes should contain:
        # current cash, last run cash gained, [current energy]/[max energy],
        # number of runs failed so far, current level, current round" — less the
        # round box, which the player asked to be dropped (user request: "Remove
        # the 'round' box ui").
        game = self.game
        game.cash = 321
        game.last_run_cash_gained = 45
        game.energy = 2
        game.failed_runs = 1
        game.round_index = 2
        self.assertEqual(
            [main.ui.stat_box_value(game, key) for key in
             ("cash", "last_run", "energy", "failures", "level")],
            ["$321", "$45", "2/3", "1",
             f"{game.current_level().number}"])

    def test_the_four_bars_measure_against_their_own_caps(self):
        # User request: "... a different number, which in order are: (most cash
        # ever held in this save, most last run cash gained in this save, max
        # energy, and runs that the player can fail before losing)". A bar is
        # 3/5 full when the purse holds 300 of the 500 it once held.
        game = self.game
        game.max_cash_held = 500
        game.cash = 300
        game.max_last_run_cash_gained = 120
        game.last_run_cash_gained = 45
        game.energy = 2
        game.failed_runs = 1
        self.assertEqual(main.ui.stat_box_fraction(game, "cash"), (300, 500))
        self.assertEqual(main.ui.stat_box_fraction(game, "last_run"), (45, 120))
        self.assertEqual(main.ui.stat_box_fraction(game, "energy"),
                         (2, game.max_energy))
        self.assertEqual(main.ui.stat_box_fraction(game, "failures"),
                         (1, main.FAILURES_ALLOWED))
        # The level carries no bar, and the round has no box at all (user
        # request: "Remove the 'round' box ui").
        self.assertIsNone(main.ui.stat_box_fraction(game, "level"))
        self.assertEqual(len(main.ui.STAT_BOXES), 5)
        self.assertEqual([main.ui.stat_box_key(index) for index in range(5)],
                         ["cash", "last_run", "energy", "failures", "level"])
        with self.assertRaises(KeyError):
            main.ui.stat_box_value(game, "round")

    def test_a_filled_bar_paints_its_fraction(self):
        # The cash box's trough is dark where the money has not reached and
        # filled where it has: 300 of a 500 record is three fifths of the bar.
        game = self.game
        game.max_cash_held = 500
        game.cash = 300
        bar = main.ui.stat_bar_rect(main.ui.stat_box_rect("cash"))
        game.screen.fill(main.BLACK)
        main.ui.draw_stat_box(game, 0)
        self.assertEqual(tuple(game.screen.get_at((bar.x + 2, bar.centery)))[:3],
                         main.WHITE)
        self.assertEqual(
            tuple(game.screen.get_at((bar.right - 3, bar.centery)))[:3],
            (24, 24, 30))

    def test_the_cash_record_tracks_the_purse(self):
        # "most cash ever held in this save": the record follows every write to
        # the purse and never comes back down with it.
        game = self.game
        game.cash = 500
        self.assertEqual(game.max_cash_held, 500)
        game.cash = 120
        self.assertEqual(game.max_cash_held, 500)
        game.cash += 80
        self.assertEqual(game.max_cash_held, 500)
        game.cash = 700
        self.assertEqual(game.max_cash_held, 700)

    def test_the_last_run_record_tracks_the_award(self):
        # "most last run cash gained in this save" — the award's own door keeps
        # it (see Game.note_last_run_cash / _award_cash).
        game = self.game
        game.note_last_run_cash(45)
        self.assertEqual(game.max_last_run_cash_gained, 45)
        game.note_last_run_cash(20)
        self.assertEqual(game.max_last_run_cash_gained, 45)
        game.note_last_run_cash(90)
        self.assertEqual(game.max_last_run_cash_gained, 90)

    def test_the_nine_score_boxes_read_the_run(self):
        # User request: "separate each part of the display into organized boxes:
        # these are distance, time, chips, mult, total score, required score,
        # distance score, time score, and uniqueness score."
        game = self.game
        game.score_chips = 240
        game.score_mult = 12
        game.run_time = 4.25
        game.required_score = 250
        values = {key: main.ui.score_box_value(game, key)
                  for key in ("distance", "required", "time", "chips", "total",
                              "mult", "distance_score", "time_score",
                              "unique_score")}
        self.assertEqual(values["time"], "4.2s")
        self.assertEqual(values["chips"], "240")
        self.assertEqual(values["mult"], "12")
        self.assertEqual(values["required"], "250")
        self.assertEqual(values["distance"], "0px")     # no marble has rolled
        time_good, dist_good, _uniq, _types = game._score_factors()
        self.assertEqual(values["distance_score"], f"{dist_good:.2f}")
        self.assertEqual(values["time_score"], f"{time_good:.2f}")

    def test_a_billion_turns_the_big_scores_scientific(self):
        # User request: "If the player's total score, chips, and/or mult cannot
        # fit in its box and is over 1 billion, convert it to scientific
        # notation."
        game = self.game
        game.score_chips = 2_500_000_000
        game.score_mult = 1_000_000_000
        self.assertEqual(main.ui.score_box_value(game, "chips"), "2.50e+09")
        self.assertEqual(main.ui.score_box_value(game, "mult"), "1.00e+09")
        # The total wears the same rule (it is the formula's own product, which
        # is 0 until a marble is scoring).
        self.assertEqual(main.ui.score_box_value(game, "total"),
                         main.ui._fmt_score(game.score_total))
        self.assertEqual(main.ui._fmt_score(3_000_000_000_000), "3.00e+12")
        # Just under the line, the ordinary tenth-form number is kept.
        self.assertEqual(main.ui._fmt_score(999_999_999), "999999999")
        self.assertEqual(main.ui._fmt_score(1_000_000_000), "1.00e+09")
        self.assertEqual(main.ui._fmt_score(12.5), "12.5")

    def test_every_box_is_drawn(self):
        # A drawn frame shows both rows of boxes on the bar, filled and framed.
        with mock.patch("main.pygame.mouse.get_pos", return_value=(5, 5)):
            self.game.screen.fill(main.BLACK)
            self.game.draw()
        for rect in list(main.STAT_BOX_RECTS) + list(main.SCORE_BOX_RECTS):
            with self.subTest(box=rect):
                self.assertEqual(
                    tuple(self.game.screen.get_at((rect.x + 6, rect.y + 6)))[:3]
                    != main.BAR_COLOR, True)

    def test_the_box_draws_a_former_boss_as_an_ordinary_trial(self):
        # Sky High and Singularity are ordinary trials now, so the trial box
        # draws them like any other: its panel takes their own colour, and no
        # FINAL BOSS title is drawn over it (see draw_trial_box).
        self.game.trials_enabled = True
        box = main.TRIAL_BOX_RECT
        gold = (255, 215, 0)  # the title's colour, every trial alike
        for trial in (main.Trial.SKY_HIGH, main.Trial.SINGULARITY):
            with self.subTest(trial=main.Trial.name(trial)):
                self.game.current_trial = trial
                self.game.screen.fill(main.BLACK)
                with mock.patch("main.pygame.mouse.get_pos", return_value=(0, 0)):
                    self.game.draw_trial_box()
                self.assertEqual(
                    tuple(self.game.screen.get_at((box.left + 4,
                                                   box.bottom - 16)))[:3],
                    main.ui.panel_fill(self.game))
                self.assertIn(gold, {tuple(self.game.screen.get_at(
                    (box.left + x, box.top + 13)))[:3] for x in range(box.width)})
        self.game.current_trial = None
        self.game.draw_trial_box()  # nothing to draw


    def test_the_info_box_reports_each_items_own_magnitude(self):
        # The sidebar (the game's only way to read a magnitude) names it for
        # both a placed block and a toolbox piece.
        block = main.Block(0, 0, shape=main.Shape.RECT,
                           effects=[main.Effect.PISTON],
                           effect_amounts={main.Effect.PISTON: 1800},
                           scorer=main.Scorer.CHIPS_ADD, scorer_amount=45)
        rows = dict(self.game._describe_item(block))
        self.assertIn("1800 px/s along its surface.", rows["Effect - Piston"])
        self.assertIn("Adds 45 chips when touched", rows["Scorer - +Chips"])
        piece = main.Component.effect_component(main.Effect.PISTON, magnitude=1800)
        rows = dict(self.game._describe_item(piece))
        self.assertIn("1800 px/s along its surface.", rows["Effect - Piston"])








    def test_sidebar_total_price_includes_trigger_upgrade_cash(self):
        upgraded = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE, main.Scorer.CHIPS_ADD,
                                  10, 50, "Rect +Chips", trigger_paid=120)
        # Total = original price + cash paid for trigger upgrades.
        self.assertEqual(self.game._total_price(upgraded), 170)

        plain = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE, main.Scorer.CHIPS_ADD,
                               10, 50, "Rect +Chips")
        self.assertIsNone(self.game._total_price(plain))  # no upgrades -> no total line

        # The info box renders an upgraded block (price + total) without raising.
        self.game.toolbox.items.clear()
        self.game.toolbox.add(upgraded)
        pos = self._item_pos(upgraded)
        with mock.patch("main.pygame.mouse.get_pos", return_value=pos):
            self.game.draw_sidebar()


    def test_rotate_block_draws_effect_icon_and_geometry(self):
        # A rotating rect draws without raising and its effect icon renders.
        surface = pygame.Surface((main.GRID_SIZE, main.GRID_SIZE))
        block = main.Block(0, 0, shape=main.Shape.RECT, effect=main.Effect.ROTATE,
                           scorer=main.Scorer.NONE, origin=(0, 0))
        block.draw(surface)
        # Geometry carries an effective angle that reflects the spin.
        block.spin = 30.0
        block._refresh_geometry()
        self.assertAlmostEqual(block.effective_angle, 30.0)


    def test_multi_effect_icon_draws_plus_marker(self):
        surface = pygame.Surface((main.GRID_SIZE, main.GRID_SIZE))
        single = main.Block(0, 0, shape=main.Shape.RECT, scorer=main.Scorer.NONE,
                            effects=[main.Effect.BOUNCY])
        single.rect.topleft = (0, 0)  # center = (20, 20); plus would be at (30, 30)
        single._draw_effect_icon(surface)
        self.assertEqual(surface.get_at((30, 30))[:3], (0, 0, 0))  # no + for one effect

        multi = main.Block(0, 0, shape=main.Shape.RECT, scorer=main.Scorer.NONE,
                           effects=[main.Effect.BOUNCY, main.Effect.PISTON])
        multi.rect.topleft = (0, 0)
        multi._draw_effect_icon(surface)
        self.assertNotEqual(surface.get_at((30, 30))[:3], (0, 0, 0))  # + marks >1 effect


    def test_sidebar_describes_portal_block(self):
        block = main.Block(2, 3, shape=main.Shape.RECT, effect=main.Effect.PORTAL,
                           scorer=main.Scorer.NONE, portal_number=4)
        rows = self.game._describe_item(block)
        labels = [label for label, _ in rows]
        self.assertIn("Effect - Portal", labels)
        desc = next(text for label, text in rows if label == "Effect - Portal")
        self.assertIn("portal", desc.lower())


    def test_black_hole_icon_is_filled_circle_with_ring(self):
        surface = main.pygame.Surface((40, 40))
        blk = main.Block(0, 0, shape=main.Shape.RECT, effect=main.Effect.BLACK_HOLE,
                         scorer=main.Scorer.NONE)
        blk.rect.topleft = (0, 0)  # center = (20, 20)

        blk._draw_effect_icon(surface)

        self.assertNotEqual(surface.get_at((20, 20))[:3], (0, 0, 0))  # planet is filled
        # The ring extends left/right beyond the planet (planet radius 6).
        left_band = [surface.get_at((x, 20))[:3] for x in range(7, 14)]
        right_band = [surface.get_at((x, 20))[:3] for x in range(27, 34)]
        self.assertTrue(any(p != (0, 0, 0) for p in left_band))
        self.assertTrue(any(p != (0, 0, 0) for p in right_band))


    def test_the_codex_description_box_holds_five_lines(self):
        # The box grew from three lines to five, so a description that needs the
        # fifth line has it drawn (it used to be cut off after the third).
        # Showman is the entry used here: its description is exactly five lines
        # at the box's width (pinned below, so shortening it is noticed).
        self.assertEqual(main.ui.COLLECTION_DESC_LINES, 5)
        self.assertEqual(main.ui.COLLECTION_DESC_WIDTH,
                         main.ui.COLLECTION_CARD_W - 62)
        index = main.Card.ORDER.index(main.Card.SHOWMAN)
        description = main.Card.description(main.Card.SHOWMAN)
        lines = self.game._wrap_text(description, self.game.tiny_font,
                                    main.ui.COLLECTION_DESC_WIDTH)
        self.assertEqual(len(lines), 5, lines)
        collection.discover_card(main.Card.SHOWMAN)

        main.ui.draw_collection(self.game)

        x = 42 + (index % 5) * 226
        y = 118 + (index // 5) * (main.ui.COLLECTION_CARD_H + 14)
        # The fifth line's band: the lines start 34 px into the cell and step
        # 14 px, so line five sits at +90 (its ink stops well above the rarity
        # tag at +104).
        grey = (210, 210, 210)
        drawn = any(
            all(abs(a - b) <= 20 for a, b in
                zip(tuple(self.game.screen.get_at((px, py)))[:3], grey))
            for px in range(x + 54, x + 190)
            for py in range(y + 88, y + 102))
        self.assertTrue(drawn, "the fifth description line was not drawn")


    def test_every_codex_description_fits_its_box(self):
        # Every description in the codex is written to fit the box, so no
        # revealed entry has its text cut off (see ui.COLLECTION_DESC_LINES).
        self.game._unlock_entire_collection()
        for kind, value, name, desc, has_icon, discovered in self.game._collection_entries():
            with self.subTest(entry=f"{kind}:{name}"):
                lines = self.game._wrap_text(desc, self.game.tiny_font,
                                            main.ui.COLLECTION_DESC_WIDTH)
                self.assertLessEqual(len(lines), main.ui.COLLECTION_DESC_LINES,
                                     "\n".join(lines))


    def test_a_gondola_draws_two_cables_along_its_lane(self):
        # The user's rule: two cables spanning the area a gondola moves, in the
        # same direction as its motion (see ui._draw_gondola_cables). One car
        # sliding left/right and one sliding up/down cover both orientations.
        self.game.unlocked_cells = {(x, y) for x in range(main.GRID_WIDTH)
                                    for y in range(main.GRID_HEIGHT)}
        self.game.grid = {
            (2, 9): main.Block(2, 9, shape=main.Shape.RECT,
                               effect=main.Effect.GONDOLA, angle=90),
            (6, 9): main.Block(6, 9, shape=main.Shape.RECT,
                               effect=main.Effect.GONDOLA, angle=0),
            # A wall above the vertical car's lane, so its cable stops short of
            # the top of the board where its car could never go, and one past
            # the horizontal car, which its cable stops at as well.
            (6, 3): main.Block(6, 3, shape=main.Shape.RECT),
            (8, 9): main.Block(8, 9, shape=main.Shape.RECT),
        }
        with mock.patch("main.pygame.mouse.get_pos", return_value=(5, 5)):
            self.game.draw()
        cable = main.ui.GONDOLA_CABLE_COLOR
        x0, y0 = main.MARBLE_BOX_COORDS[0], main.MARBLE_BOX_COORDS[1]
        size = main.GRID_SIZE

        def pixel(x, y):
            return tuple(self.game.screen.get_at((x, y)))[:3]

        # The horizontal car: two lines along its own row, at the two sides of
        # its cell, reaching from the board's left edge to the wall past it —
        # and NOT stopped by the vertical car sharing its row, which is a car
        # and not an end of anything (see Game._gondola_solids).
        lane = y0 + 9 * size + 3
        for y in (lane, lane + size - 6):
            for x in (x0 + 6, x0 + 6 * size - 6, x0 + 7 * size + 10):
                self.assertEqual(pixel(x, y), cable, (x, y))
            self.assertNotEqual(pixel(x0 + 8 * size + 5, y), cable, y)

        # The vertical car: two lines down its own column, stopping at the wall
        # above it (its car turns around under the wall's cell).
        column = x0 + 6 * size
        reach_top = y0 + 3 * size + size          # the wall's bottom edge
        for x in (column + 3, column + size - 3):
            for y in (reach_top + 1, y0 + 10 * size + 20):
                self.assertEqual(pixel(x, y), cable, (x, y))
            # Above the wall there is no cable: the car cannot get up there.
            self.assertNotEqual(pixel(x, y0 + 2 * size + 20), cable, x)

        # The cables go UNDER the blocks: inside the car's own cell the block
        # covers them, so the car reads as riding along its lane.
        car_middle = (x0 + 2 * size + size // 2, lane)
        self.assertNotEqual(pixel(*car_middle), cable)

        # Without a gondola there is no cable anywhere on the board.
        self.game.grid = {}
        with mock.patch("main.pygame.mouse.get_pos", return_value=(5, 5)):
            self.game.draw()
        on_board = {pixel(x, y)
                    for x in range(x0, x0 + main.MARBLE_BOX_COORDS[2], 5)
                    for y in range(y0, y0 + main.MARBLE_BOX_COORDS[3], 5)}
        self.assertNotIn(cable, on_board)


    def test_an_unbought_shop_offer_wears_a_lock_and_chain(self):
        # The panel that fenced the shelf off is gone, so an unbought offer says
        # "not yours yet" itself: a dark wash, a chain across the tile and a gold
        # padlock (see ui.draw_locked_marker). Buying it in place takes the lock
        # off.
        offer = main.ActionItem(main.Action.DEATH,
                                main.Action.PRICES[main.Action.DEATH])
        self.game.shop.items = [offer]
        rect = self.game._board_item_rect(*self._item_cell(offer))

        def draw():
            with mock.patch("main.pygame.mouse.get_pos", return_value=(5, 5)):
                self.game.screen.fill(main.BLACK)
                self.game.draw()

        draw()
        locked = self._pixel_hash(self.game.screen.subsurface(rect).copy())
        # The padlock's gold body sits in the middle of the tile.
        body = {tuple(self.game.screen.get_at((x, y)))[:3]
                for x in range(rect.centerx - 8, rect.centerx + 8)
                for y in range(rect.centery, rect.centery + 5)}
        self.assertIn((255, 215, 0), body)

        self.game.cash = 5000
        self.game._buy_shop_item(offer)  # an action unlocks where it lies
        self.assertFalse(self.game.is_shop_offer(offer))
        draw()
        self.assertNotEqual(
            self._pixel_hash(self.game.screen.subsurface(rect).copy()), locked)


    def test_a_structure_on_the_shelf_wears_no_padlock(self):
        # Structures are free (user request: "make all structures free (no need
        # to buy them for them to be used)"): a tool opens one where it lies, so
        # the tile wears no padlock and no price — unlike a pack, which is still
        # for sale (see test_an_unbought_shop_offer_wears_a_lock_and_chain).
        structure = main.StructureItem(main.Structure.PIT, 0)
        self.game.shop.items = [structure]
        self.game.ensure_board_cells()
        rect = self.game._board_item_rect(*self._item_cell(structure))

        with mock.patch("main.pygame.mouse.get_pos", return_value=(5, 5)):
            self.game.screen.fill(main.BLACK)
            self.game.draw()

        body = {tuple(self.game.screen.get_at((x, y)))[:3]
                for x in range(rect.centerx - 8, rect.centerx + 8)
                for y in range(rect.centery, rect.centery + 5)}
        self.assertNotIn((255, 215, 0), body)      # no padlock
        self.assertIn("Free", self.game._action_hint(structure, "shop"))

    def test_a_hoarded_structure_says_it_is_hoarded(self):
        self._stock_shelf(3)
        self.game.ensure_board_cells()
        # Hoard's pin is the structure no card pulls down at random. Every
        # unbought offer is padlocked, so the HOARDED state is what the hover
        # hint adds (see Game._action_hint).
        self.game.cards.append(main.CardItem(main.Card.HOARD, 36))
        self._seat_cards()
        held = self.game.shop.items[0]
        before = self.game._action_hint(held, "shop")

        key = self.game.hold_key(held)
        self.assertIsNotNone(key, "the offer stands on no board square")
        self.game.shop.locked = [key]
        after = self.game._action_hint(held, "shop")

        self.assertNotEqual(before, after)
        self.assertIn("hoarded", after.lower())


class ScreenShakeTests(GameTestCase):
    """The screen shakes while the board burns, as hard as the fire burns.

    User request: "Add screen shake with a shake amount proportional to fire
    intensity."
    """

    def test_a_cold_board_does_not_shake(self):
        self.game.fire_intensity = 0.0
        self.game.shake_burst_timer = 0.0
        self.assertEqual(main.ui.shake_amount(0.0), 0.0)
        self.assertEqual(main.ui.shake_offset(self.game), (0, 0))

    def test_a_bomb_s_burst_shakes_a_cold_board(self):
        # User request: "add screen shake when a bomb goes off." The fire's
        # throw follows the score, so a bang needs its own source: the burst
        # hits SHAKE_BURST_PIXELS at the instant of the bang and dies away.
        self.assertEqual(main.SHAKE_BURST_SECONDS > 0, True)
        game = self.game
        game.fire_intensity = 0.0
        game._shake_burst()
        self.assertEqual(game.shake_burst_timer, main.SHAKE_BURST_SECONDS)
        self.assertAlmostEqual(main.ui.burst_amount(main.SHAKE_BURST_SECONDS),
                               main.SHAKE_BURST_PIXELS)
        # Halfway through it is halfway down, and it is gone at the end.
        self.assertAlmostEqual(main.ui.burst_amount(main.SHAKE_BURST_SECONDS / 2),
                               main.SHAKE_BURST_PIXELS / 2)
        self.assertEqual(main.ui.burst_amount(0.0), 0.0)
        with mock.patch("main.pygame.time.get_ticks", return_value=37):
            self.assertNotEqual(main.ui.shake_offset(game), (0, 0))

        # ...and it dies away as the clock runs.
        game._update_shake(main.SHAKE_BURST_SECONDS)
        self.assertEqual(game.shake_burst_timer, 0.0)
        self.assertEqual(main.ui.shake_offset(game), (0, 0))

    def test_the_burst_and_the_fire_take_the_bigger_throw(self):
        game = self.game
        game.fire_intensity = main.FIRE_MAX_INTENSITY
        game.shake_burst_timer = 0.0
        with mock.patch("main.pygame.time.get_ticks", return_value=0):
            fire_only = main.ui.shake_offset(game)
        game.shake_burst_timer = main.SHAKE_BURST_SECONDS
        with mock.patch("main.pygame.time.get_ticks", return_value=0):
            banged = main.ui.shake_offset(game)
        # A bang throws further than a maximal fire, and the fire does not
        # shrink it back down.
        self.assertGreater(main.ui.burst_amount(main.SHAKE_BURST_SECONDS),
                           main.SHAKE_MAX_PIXELS)
        self.assertGreater(max(abs(banged[0]), abs(banged[1])),
                           max(abs(fire_only[0]), abs(fire_only[1])))
        # Once the bang has faded the fire is the only source left, so its own
        # throw is back.
        game.shake_burst_timer = 0.0
        with mock.patch("main.pygame.time.get_ticks", return_value=0):
            self.assertEqual(main.ui.shake_offset(game), fire_only)

    def test_the_burst_scale_is_ahead_of_the_fire_s_own_cap(self):
        # The two sources share `shake_offset` but not a scale: a bang is meant
        # to hit harder than any fire can, so its pixels are its own number
        # rather than a share of the fire's cap (see ui.burst_amount).
        self.assertGreater(main.SHAKE_BURST_PIXELS, main.SHAKE_MAX_PIXELS)
        self.assertGreater(main.SHAKE_BURST_SECONDS, 0.0)

    def test_the_throw_grows_with_the_fire(self):
        # In proportion: half the fire, half the throw ? and the throw stops at
        # SHAKE_MAX_PIXELS where the fire itself stops (FIRE_MAX_INTENSITY).
        self.assertAlmostEqual(
            main.ui.shake_amount(main.FIRE_MAX_INTENSITY / 2),
            main.SHAKE_MAX_PIXELS / 2)
        self.assertAlmostEqual(main.ui.shake_amount(main.FIRE_MAX_INTENSITY),
                               main.SHAKE_MAX_PIXELS)
        self.assertAlmostEqual(
            main.ui.shake_amount(main.FIRE_MAX_INTENSITY * 5),
            main.SHAKE_MAX_PIXELS)
        amounts = [main.ui.shake_amount(value) for value in
                   (0.0, 0.5, 1.0, 2.0, main.FIRE_MAX_INTENSITY)]
        self.assertEqual(amounts, sorted(amounts))

    def test_a_stronger_fire_throws_the_screen_further(self):
        game = self.game
        with mock.patch("main.pygame.time.get_ticks", return_value=37):
            game.fire_intensity = 1.0
            weak = main.ui.shake_offset(game)
            game.fire_intensity = main.FIRE_MAX_INTENSITY
            strong = main.ui.shake_offset(game)
        self.assertNotEqual(weak, (0, 0))
        self.assertGreater(abs(strong[1]) if strong[1] else abs(strong[0]),
                           abs(weak[1]) if weak[1] else abs(weak[0]))

    def test_the_shake_jitters_within_the_throw(self):
        game = self.game
        game.fire_intensity = main.FIRE_MAX_INTENSITY
        seen = set()
        for tick in range(0, 500, 25):
            with mock.patch("main.pygame.time.get_ticks", return_value=tick):
                offset = main.ui.shake_offset(game)
            self.assertLessEqual(max(abs(offset[0]), abs(offset[1])),
                                 int(main.SHAKE_MAX_PIXELS))
            seen.add(offset)
        # It moves about instead of leaning one way.
        self.assertGreater(len(seen), 4)

    def test_present_shakes_the_frame_and_clears_the_exposed_edge(self):
        frame_colour = (10, 20, 30)
        display = self.game.display
        old_filter = self.game.crt_filter
        self.game.crt_filter = False     # present the frame as drawn
        try:
            with mock.patch("main.pygame.display.flip"):
                # A cold board presents the frame where it lies.
                with mock.patch("main.ui.shake_offset", return_value=(0, 0)):
                    self.game.screen.fill(frame_colour)
                    self.game._present()
                self.assertEqual(display.get_at((5, 5))[:3], frame_colour)
                self.assertEqual(display.get_at((main.SCREEN_WIDTH - 5,
                                                 main.SCREEN_HEIGHT - 5))[:3],
                                 frame_colour)
                # On fire the picture lands off-centre, and the strip it leaves
                # bare is cleared rather than smeared with the last frame.
                display.fill((0, 200, 0))
                with mock.patch("main.ui.shake_offset", return_value=(6, -4)):
                    self.game.screen.fill(frame_colour)
                    self.game._present()
        finally:
            self.game.crt_filter = old_filter
        self.assertEqual(display.get_at((6 + 5, 0))[:3], frame_colour)
        self.assertEqual(display.get_at((0, 0))[:3], main.BLACK)
        self.assertEqual(display.get_at((6 + 5, main.SCREEN_HEIGHT - 1))[:3],
                         main.BLACK)
