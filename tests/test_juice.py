"""The juice sprint: bursts, trigger flashes, the shake kick, the score roll and
the drifting dust.

User request: "Start on the juice sprint, but make sure ui effects don't get in
the way of the player being able to understand where the marble is going and
what is getting triggered. don't include hit-stop."

Every scoring event in the game comes through Game._spawn_score_particle, so
that is where the juice hangs off: the popup itself, then a burst of sparks, a
ring (and shards, for a destroyed block) in the number's own colour, a short
outline flash on the block that fired, and a small bounded screen kick. The
tests below pin both halves of the request: that the juice is THERE, and that
it stays out of the way — drawn under the marble, bounded, and brief.
"""

from tests.game_test_case import *


class ScoreBurstTests(GameTestCase):
    """A scoring hit throws a burst in its own colour, and only a scoring hit."""

    def _chips_block(self, gx=2, gy=2):
        block = main.Block(gx, gy, scorer=main.Scorer.CHIPS_ADD,
                           scorer_amount=10)
        self.game.grid[(gx, gy)] = block
        return block

    def test_a_scored_block_throws_a_burst(self):
        block = self._chips_block()
        self.game.fx_particles = []
        self._touch_block(block)

        kinds = {type(particle).__name__ for particle in self.game.fx_particles}
        self.assertIn("Spark", kinds)
        self.assertIn("Ring", kinds)
        # The burst is its own list: the score popup is still the one particle
        # it always was (the whole suite counts score_particles).
        self.assertEqual(len(self.game.score_particles), 1)

    def test_the_burst_is_the_colour_of_the_number(self):
        block = self._chips_block()
        self.game.fx_particles = []
        self._touch_block(block)

        sparks = [p for p in self.game.fx_particles if type(p).__name__ == "Spark"]
        self.assertTrue(sparks)
        for spark in sparks:
            self.assertEqual(spark.color, main.GREEN)

    def test_the_score_colours_name_their_bursts(self):
        game = self.game
        self.assertEqual(game._score_fx_kind(main.GREEN), "chips")
        self.assertEqual(game._score_fx_kind(main.BLUE), "mult")
        self.assertEqual(game._score_fx_kind(main.RED), "xmult")
        self.assertEqual(game._score_fx_kind(main.YELLOW), "cash")
        self.assertEqual(game._score_fx_kind(main.ORANGE), "points")
        self.assertEqual(game._score_fx_kind((1, 2, 3)), "generic")

    def test_a_plain_block_that_scores_nothing_throws_nothing(self):
        block = main.Block(3, 3, scorer=main.Scorer.NONE)
        self.game.grid[(3, 3)] = block
        self.game.fx_particles = []
        self._touch_block(block)

        self.assertEqual(self.game.fx_particles, [])
        self.assertEqual(block.trigger_flash, 0.0)

    def test_the_burst_dies_on_its_own(self):
        block = self._chips_block()
        self.game.fx_particles = []
        self._touch_block(block)
        self.assertTrue(self.game.fx_particles)
        life = max(main.juice.SPARK_LIFE, main.juice.RING_LIFE,
                   main.juice.SHARD_LIFE)
        for particle in self.game.fx_particles:
            particle.update(life + 1.0)
        self.assertTrue(all(p.dead() for p in self.game.fx_particles))

    def test_an_xmult_hit_throws_more_than_a_chips_hit(self):
        chips = len(main.juice.burst("chips", 0, 0))
        xmult = len(main.juice.burst("xmult", 0, 0))
        self.assertGreater(xmult, chips)

    def test_a_busy_board_never_grows_past_the_cap(self):
        # A board that fires dozens of things in one frame keeps at most
        # juice.MAX_PARTICLES live particles: the oldest bursts go first.
        game = self.game
        game.fx_particles = []
        for _ in range(200):
            game._emit_fx("xmult", 10, 10)
        self.assertEqual(len(game.fx_particles), main.juice.MAX_PARTICLES)
        self.assertGreater(len(game.fx_particles), 0)

    def test_the_bursts_never_draw_from_the_global_random_stream(self):
        # The bursts are noise: they must not shift the game's own draws, which
        # a test (or a replay) can pin with random.seed.
        random.seed(1234)
        expected = [random.random() for _ in range(5)]
        random.seed(1234)
        main.juice.burst("xmult", 0, 0)
        main.juice.burst("destroy", 0, 0)
        self.assertEqual([random.random() for _ in range(5)], expected)


class TriggerFlashTests(GameTestCase):
    """The block that fired wears a short outline flash and then lets it go."""

    def _chips_block(self, gx=2, gy=2):
        block = main.Block(gx, gy, scorer=main.Scorer.CHIPS_ADD,
                           scorer_amount=10)
        self.game.grid[(gx, gy)] = block
        return block

    def test_the_block_that_scored_flashes(self):
        block = self._chips_block()
        self.assertEqual(block.trigger_flash, 0.0)
        self._touch_block(block)
        self.assertEqual(block.trigger_flash, main.juice.BLOCK_FLASH_SECONDS)

    def test_the_flash_is_counted_down_every_frame(self):
        block = self._chips_block()
        self._touch_block(block)
        half = main.juice.BLOCK_FLASH_SECONDS / 2
        self.game._decay_block_flashes(half)
        self.assertAlmostEqual(block.trigger_flash, half)
        self.game._decay_block_flashes(1.0)
        self.assertEqual(block.trigger_flash, 0.0)

    def test_a_flash_never_goes_negative(self):
        block = self._chips_block()
        block.trigger_flash = 0.01
        self.game._decay_block_flashes(5.0)
        self.assertEqual(block.trigger_flash, 0.0)

    def test_the_flash_is_drawn_and_fades_out(self):
        # It is drawn with the blocks, under the marble (see _draw_block_camera);
        # here: it draws at every stage of its life and goes away at the end.
        game = self.game
        block = self._chips_block()
        block.trigger_flash = main.juice.BLOCK_FLASH_SECONDS
        main.ui.draw_block(block, game.screen)
        main.ui._draw_block_flash(game.screen, block)
        block.trigger_flash = 0.0
        main.ui._draw_block_flash(game.screen, block)


class DrawingOrderTests(GameTestCase):
    """Nothing the juice draws is ever over the marble."""

    def test_the_burst_is_drawn_under_the_marble(self):
        order = []

        class Recorder:
            def draw(self, screen, camera=(0, 0)):
                order.append("fx")

        self.game.fx_particles = [Recorder()]
        self._add_marble()
        self.game.run_active = True

        def record_marble(game, marble):
            order.append("marble")

        with mock.patch.object(main.ui, "_draw_marble_camera", record_marble):
            main.ui._draw_world_contents(self.game, (0, 0), False)
        self.assertEqual(order, ["fx", "marble"])

    def test_the_juice_changes_nothing_where_the_marble_is(self):
        # The set-piece of the request: with a whole burst in the air (and the
        # block still flashing) the frame is PIXEL FOR PIXEL the frame without
        # either of them wherever the marble is — because both are drawn under
        # it (see ui._draw_world_contents).
        game = self.game
        game.run_active = True
        block = main.Block(2, 2, scorer=main.Scorer.MULT_MUL, scorer_amount=2)
        game.grid[(2, 2)] = block
        marble = self._add_marble((block.rect.centerx, block.rect.centery))
        marble.collisions_this_tick = [block]
        game._handle_block_contacts([block])
        self.assertTrue(game.fx_particles)
        self.assertGreater(block.trigger_flash, 0.0)
        for particle in game.fx_particles:
            particle.update(0.06)      # part-way through its life

        cam = game.camera
        inner = int(marble.radius) - 3
        rect = pygame.Rect(0, 0, inner * 2, inner * 2)
        rect.center = (int(marble.position[0] - cam[0]),
                       int(marble.position[1] - cam[1]))

        game.draw()
        with_fx = pygame.image.tostring(game.screen.subsurface(rect), "RGB")

        game.fx_particles = []
        block.trigger_flash = 0.0
        game.draw()
        without_fx = pygame.image.tostring(game.screen.subsurface(rect), "RGB")
        self.assertEqual(with_fx, without_fx)

    def test_the_burst_does_move_pixels_somewhere(self):
        # ...and the same frame DOES differ away from the marble, so the pair of
        # tests above is not passing because nothing was drawn at all.
        game = self.game
        game.run_active = True
        block = main.Block(4, 4, scorer=main.Scorer.MULT_MUL, scorer_amount=2)
        game.grid[(4, 4)] = block
        marble = self._add_marble((block.rect.centerx, block.rect.centery))
        marble.collisions_this_tick = [block]
        game._handle_block_contacts([block])
        for particle in game.fx_particles:
            particle.update(0.06)

        cam = game.camera
        reach = int(main.juice.RING_END) + 4
        rect = pygame.Rect(0, 0, reach * 2, reach * 2)
        rect.center = (int(block.rect.centerx - cam[0]),
                       int(block.rect.centery - cam[1]))
        game.draw()
        with_fx = pygame.image.tostring(game.screen.subsurface(rect), "RGB")
        game.fx_particles = []
        block.trigger_flash = 0.0
        game.draw()
        without_fx = pygame.image.tostring(game.screen.subsurface(rect), "RGB")
        self.assertNotEqual(with_fx, without_fx)

    def test_a_spark_starts_clear_of_the_marble(self):
        # Sparks start a marble's width out from the hit, not at its middle: a
        # burst can never be mistaken for the ball itself.
        self.assertGreaterEqual(main.juice.SPARK_OFFSET, main.MARBLE_RADIUS)
        spark = main.juice.Spark(0, 0, 0.0, 100.0, main.GREEN)
        self.assertGreaterEqual(abs(spark.x), main.MARBLE_RADIUS)

    def test_a_ring_is_an_outline_not_a_disc(self):
        # A ring marks the block it rings without covering it: the ring it
        # reaches is about a cell across, so the block stays readable.
        self.assertLessEqual(main.juice.RING_END, main.GRID_SIZE)
        ring = main.juice.Ring(0, 0, main.GREEN)
        self.assertEqual(ring.radius(), main.juice.RING_START)
        ring.update(main.juice.RING_LIFE)
        self.assertAlmostEqual(ring.radius(), main.juice.RING_END)


class ShakeKickTests(GameTestCase):
    """A scoring hit nudges the screen, a bounded amount and no more."""

    def test_a_scoring_hit_sets_the_kick(self):
        game = self.game
        game.fire_intensity = 0.0
        game.shake_burst_timer = 0.0
        game.shake_kick_timer = 0.0
        game.shake_kick_pixels = 0.0
        game.run_active = True

        block = main.Block(2, 2, scorer=main.Scorer.MULT_ADD, scorer_amount=4)
        game.grid[(2, 2)] = block
        self._touch_block(block)

        self.assertGreater(game.shake_kick_timer, 0.0)
        self.assertGreater(game.shake_kick_pixels, 0.0)
        with mock.patch("main.pygame.time.get_ticks", return_value=37):
            self.assertNotEqual(main.ui.shake_offset(game), (0, 0))

    def test_the_kick_is_bounded_and_smaller_than_the_fire_s(self):
        self.assertLess(main.juice.SHAKE_KICK_MAX_PIXELS, main.SHAKE_MAX_PIXELS)
        self.assertLess(main.juice.SHAKE_KICK_MAX_PIXELS,
                        main.SHAKE_BURST_PIXELS)
        game = self.game
        game._shake_kick(1000.0)
        self.assertEqual(game.shake_kick_pixels,
                         main.juice.SHAKE_KICK_MAX_PIXELS)

    def test_a_chips_hit_does_not_kick_at_all(self):
        self.assertNotIn("chips", main.juice.SHAKE_KICKS)
        game = self.game
        game.shake_kick_timer = 0.0
        game.shake_kick_pixels = 0.0
        game._shake_kick(main.juice.SHAKE_KICKS.get("chips", 0.0))
        self.assertEqual(game.shake_kick_timer, 0.0)

    def test_a_weaker_kick_does_not_replace_a_harder_one(self):
        game = self.game
        game._shake_kick(1.8)
        game._shake_kick(0.5)
        self.assertEqual(game.shake_kick_pixels, 1.8)

    def test_the_kick_is_a_straight_line_down_to_nothing(self):
        self.assertAlmostEqual(
            main.ui.kick_amount(main.juice.SHAKE_KICK_SECONDS, 2.0), 2.0)
        self.assertAlmostEqual(
            main.ui.kick_amount(main.juice.SHAKE_KICK_SECONDS / 2, 2.0), 1.0)
        self.assertEqual(main.ui.kick_amount(0.0, 2.0), 0.0)
        self.assertEqual(main.ui.kick_amount(1.0, 0.0), 0.0)

    def test_the_kick_dies_away_with_the_other_shakes(self):
        game = self.game
        game.fire_intensity = 0.0
        game.shake_burst_timer = 0.0
        game._shake_kick(2.0)
        game._update_shake(main.juice.SHAKE_KICK_SECONDS)
        self.assertEqual(game.shake_kick_timer, 0.0)
        self.assertEqual(main.ui.shake_offset(game), (0, 0))

    def test_a_cold_game_with_no_hit_still_does_not_shake(self):
        game = self.game
        game.fire_intensity = 0.0
        game.shake_burst_timer = 0.0
        self.assertEqual(game.shake_kick_timer, 0.0)
        self.assertEqual(main.ui.shake_offset(game), (0, 0))


class DestroyAndFinishTests(GameTestCase):
    """A bomb and the finish throw their own bursts."""

    def test_a_bomb_going_off_throws_shards(self):
        game = self.game
        game.unlocked_cells = {(x, y) for x in range(main.GRID_WIDTH)
                               for y in range(main.GRID_HEIGHT)}
        game.grid[(4, 4)] = main.Block(4, 4, scorer=main.Scorer.BOMB)
        game.fx_particles = []
        game._blast_bomb(4, 4)
        kinds = {type(p).__name__ for p in game.fx_particles}
        self.assertIn("Shard", kinds)
        self.assertIn("Spark", kinds)

    def test_the_finish_throws_a_gold_burst_once_per_marble(self):
        game = self.game
        finish = main.Block(0, 0, scorer=main.Scorer.FINISH)
        marble = self._add_marble()
        marble.collisions_this_tick = [finish]
        game.run_active = True
        game.fx_particles = []

        game._handle_block_contacts([finish])
        first = len(game.fx_particles)
        self.assertGreater(first, 0)
        self.assertTrue(all(type(p).__name__ != "Shard"
                            for p in game.fx_particles))

        # A marble resting on the finish does not re-throw the burst every
        # tick: the run is over and the marble is already finished.
        game.run_active = True
        game._handle_block_contacts([finish])
        self.assertEqual(len(game.fx_particles), first)


class ScoreRollTests(GameTestCase):
    """The bar's three big numbers roll up to what the run really has."""

    def _play(self):
        game = self.game
        game.run_active = True
        game._tick_score_display(0.016)   # the bar starts where the run does
        return game

    def test_the_bar_rolls_up_to_a_new_score(self):
        game = self._play()
        self.assertEqual(game.score_display["chips"], 0)
        game.score_chips = 100.0
        game._tick_score_display(0.016)

        # The run's own number is already the new one...
        self.assertEqual(game.score_chips, 100.0)
        # ...and the bar is on its way to it.
        self.assertGreater(game.score_display["chips"], 0.0)
        self.assertLess(game.score_display["chips"], 100.0)

        for _ in range(120):
            game._tick_score_display(0.016)
        self.assertEqual(game.score_display["chips"], 100.0)

    def test_the_roll_is_a_display_only(self):
        game = self._play()
        game.score_chips = 500.0
        game._tick_score_display(0.016)

        main.ui.draw_score_panel(game)   # the real draw, with the roll on it
        # The reading the game uses is the true number, the box shows the roll.
        self.assertEqual(main.ui.score_box_value(game, "chips"), "500")
        self.assertNotIn(main.ui._score_box_text(game, "chips"), ("500", "0"))

    def test_the_other_boxes_are_drawn_as_they_are(self):
        game = self._play()
        game.score_chips = 500.0
        game._tick_score_display(0.016)
        for key in ("required", "distance", "time", "distance_score",
                    "time_score", "unique_score"):
            self.assertEqual(main.ui._score_box_text(game, key),
                             main.ui.score_box_value(game, key))

    def test_a_dropped_score_snaps_instead_of_rolling_down(self):
        game = self._play()
        game.score_display["chips"] = 500.0
        game.score_chips = 100.0
        game._tick_score_display(0.016)
        self.assertEqual(game.score_display["chips"], 100.0)

    def test_a_run_that_is_not_being_played_shows_the_true_number(self):
        game = self._play()
        game.score_display["chips"] = 10.0
        game.score_chips = 100.0
        game.run_active = False
        game._tick_score_display(0.016)
        self.assertEqual(game.score_display["chips"], 100.0)

    def test_the_total_and_the_mult_roll_too(self):
        game = self._play()
        game.score_mult = 50.0
        game.score_total = 5000.0
        game._tick_score_display(0.016)
        self.assertLess(game.score_display["mult"], 50.0)
        self.assertLess(game.score_display["total"], 5000.0)

    def test_a_new_game_carries_no_stale_roll(self):
        game = self.game
        game.score_display = {"chips": 5.0}
        game.fx_particles = [object()]
        game.shake_kick_timer = 1.0
        game.score_particles = [object()]
        game.trail_particles = [object()]
        game.reset_game()
        self.assertEqual(game.score_display, {})
        self.assertEqual(game.fx_particles, [])
        self.assertEqual(game.score_particles, [])
        self.assertEqual(game.trail_particles, [])
        self.assertEqual(game.shake_kick_timer, 0.0)


class PopTests(GameTestCase):
    """A score number pops as it leaves the block."""

    def test_the_number_swells_and_settles(self):
        particle = main.ScoreParticle(0, 0, "+10", main.GREEN, self.game.font)
        self.assertAlmostEqual(particle.scale(), main.ScoreParticle.SHRINK)
        particle.age = main.ScoreParticle.POP
        self.assertAlmostEqual(particle.scale(), main.ScoreParticle.SWELL)
        particle.age = main.ScoreParticle.POP + main.ScoreParticle.SETTLE
        self.assertAlmostEqual(particle.scale(), 1.0)
        particle.age = 0.6
        self.assertAlmostEqual(particle.scale(), 1.0)

    def test_the_pop_never_enlarges_the_number_by_much(self):
        self.assertLess(main.ScoreParticle.SWELL, 1.25)

    def test_a_popping_number_draws(self):
        particle = main.ScoreParticle(100, 100, "+10", main.GREEN, self.game.font)
        screen = self.game.screen
        for age in (0.0, main.ScoreParticle.POP, 0.3, 1.05):
            particle.age = age
            particle.draw(screen)
        particle.age = 0.0
        particle.draw(screen, (5, 5))


class DustTests(GameTestCase):
    """The board is no longer a flat sheet of colour: motes drift over it."""

    def test_the_motes_are_the_same_field_every_time(self):
        view = self.game.render_rect()
        first = main.ui._dust_motes(view, 1.5, (0, 0))
        second = main.ui._dust_motes(view, 1.5, (0, 0))
        self.assertEqual(first, second)
        self.assertEqual(len(first), main.ui.DUST_MOTES)

    def test_the_motes_drift_and_stay_on_screen(self):
        view = self.game.render_rect()
        first = main.ui._dust_motes(view, 0.0, (0, 0))
        later = main.ui._dust_motes(view, 4.0, (0, 0))
        self.assertNotEqual(first, later)
        for x, y, _radius, _shade in first + later:
            self.assertGreaterEqual(x, view.left)
            self.assertLessEqual(x, view.right)
            self.assertGreaterEqual(y, view.top)
            self.assertLessEqual(y, view.bottom)

    def test_the_motes_take_a_little_of_the_camera(self):
        view = self.game.render_rect()
        still = main.ui._dust_motes(view, 1.0, (0, 0))
        panned = main.ui._dust_motes(view, 1.0, (40, 0))
        self.assertNotEqual(still, panned)

    def test_the_dust_draws(self):
        main.ui._draw_dust(self.game)

    def test_the_dust_runs_on_the_game_s_clock_not_the_wall_clock(self):
        # A screen that is merely redrawn stands still; only a frame that was
        # PLAYED moves the dust on (so a pixel comparison of two draws of the
        # same board is still exact).
        game = self.game
        self.assertEqual(game.dust_time, 0.0)
        game.draw()
        self.assertEqual(game.dust_time, 0.0)
        game.update()
        self.assertGreater(game.dust_time, 0.0)


class BarButtonFxTests(GameTestCase):
    """The bar's buttons answer the pointer: they lift on hover and sink on press.

    User request: "add hover/press on bar buttons ..."
    """

    def _over(self, pos, pressed=(0, 0, 0)):
        """Patch the mouse over ``pos`` with the button in the given state."""
        return (mock.patch("main.pygame.mouse.get_pos", return_value=pos),
                mock.patch("main.pygame.mouse.get_pressed",
                           return_value=pressed))

    def _state(self, rect, pos, pressed=(0, 0, 0)):
        over, held = self._over(pos, pressed)
        with over, held:
            return main.ui.button_state(rect)

    def test_a_button_is_idle_hovered_and_pressed(self):
        rect = main.DECK_BUTTON_RECT
        away = (rect.x - 40, rect.y - 40)
        self.assertEqual(self._state(rect, away), (False, False))
        self.assertEqual(self._state(rect, rect.center), (True, False))
        self.assertEqual(self._state(rect, rect.center, (1, 0, 0)), (True, True))
        # A click held DOWN somewhere else never presses the button.
        self.assertEqual(self._state(rect, away, (1, 0, 0)), (False, False))

    def test_the_three_states_are_three_different_fills(self):
        rect = pygame.Rect(10, 10, 90, 24)
        idle, hover, pressed = (10, 20, 30), (40, 50, 60), (2, 4, 6)
        seen = {}
        for label, pos, held in (("idle", (0, 0), (0, 0, 0)),
                                 ("hover", rect.center, (0, 0, 0)),
                                 ("press", rect.center, (1, 0, 0))):
            over, mask = self._over(pos, held)
            with over, mask:
                self.game.screen.fill((0, 0, 0))
                main.ui.draw_button(self.game, rect, "X", idle, hover,
                                        pressed)
            seen[label] = tuple(
                self.game.screen.get_at((rect.x + 6, rect.centery)))[:3]
        self.assertEqual(seen["idle"], idle)
        self.assertEqual(seen["hover"], hover)
        self.assertEqual(seen["press"], pressed)

    def test_a_held_label_sits_a_pixel_lower_and_a_hovered_one_higher(self):
        self.assertEqual(main.ui.BUTTON_HOVER_LIFT, 1)
        self.assertEqual(main.ui.BUTTON_PRESS_DROP, 1)
        rect = pygame.Rect(10, 10, 90, 24)
        rows = {}
        for label, pos, held in (("idle", (0, 0), (0, 0, 0)),
                                 ("hover", rect.center, (0, 0, 0)),
                                 ("press", rect.center, (1, 0, 0))):
            over, mask = self._over(pos, held)
            with over, mask:
                self.game.screen.fill((0, 0, 0))
                main.ui.draw_button(self.game, rect, "XXXX", (10, 20, 30),
                                        (10, 20, 30), (10, 20, 30),
                                        text_color=(255, 255, 255))
            lit = [y for y in range(rect.top + 4, rect.bottom - 4)
                   if any(tuple(self.game.screen.get_at((x, y)))[:3]
                          == (255, 255, 255)
                          for x in range(rect.left + 8, rect.right - 8))]
            rows[label] = (min(lit), max(lit))
        self.assertEqual(rows["hover"][0], rows["idle"][0] - 1)
        self.assertEqual(rows["press"][0], rows["idle"][0] + 1)

    def test_every_bar_button_draws_its_hover_and_pressed_state(self):
        game = self.game
        buttons = (
            ("MAIN MENU", main.RETURN_TO_MENU_BUTTON_RECT,
             lambda: main.ui.draw_bar_buttons(game)),
            ("DECK", main.DECK_BUTTON_RECT,
             lambda: main.ui.draw_deck_button(game)),
            ("BUY", main.BOARD_UNIT_BUTTON_RECT,
             lambda: main.ui.draw_board_unit_button(game)),
            ("UNLOCK", main.UNLOCK_BUTTON_RECT,
             lambda: main.ui.draw_unlock_button(game)),
            ("HOME", main.HOME_BUTTON_RECT,
             lambda: main.ui.draw_home_button(game)),
            ("SPEED", main.ROLL_SPEED_BUTTON_RECT,
             lambda: main.ui.draw_roll_speed_button(game)),
        )
        for name, rect, draw in buttons:
            with self.subTest(button=name):
                seen = {}
                for label, pos, held in (("idle", (0, 0), (0, 0, 0)),
                                         ("hover", rect.center, (0, 0, 0)),
                                         ("press", rect.center, (1, 0, 0))):
                    over, mask = self._over(pos, held)
                    with over, mask:
                        game.screen.fill((0, 0, 0))
                        draw()
                    seen[label] = tuple(game.screen.get_at(
                        (rect.x + 6, rect.centery)))[:3]
                self.assertEqual(len(set(seen.values())), 3, seen)

    def test_the_trial_options_answer_the_press_too(self):
        game = self.game
        game.cash = 100000
        box = main.TRIAL_BOX_RECT
        rects = main.ui.draw_trial_options(game, box)
        left = rects[0]
        seen = {}
        for label, held in (("hover", (0, 0, 0)), ("press", (1, 0, 0))):
            over, mask = self._over(left.center, held)
            with over, mask:
                game.screen.fill((0, 0, 0))
                main.ui.draw_trial_options(game, box)
            seen[label] = tuple(game.screen.get_at(
                (left.x + 4, left.centery)))[:3]
        self.assertNotEqual(seen["hover"], seen["press"])


class PackDealTests(GameTestCase):
    """The open pack deals its options in like cards turning face-up.

    User request: "add hover/press on bar buttons and pack opening animations."
    """

    def _open(self):
        pack = self.game.shop._roll_pack(main.Pack.CARD, main.Pack.NORMAL, 1,
                                         main.SHOP_PACK_ROW)
        self.game.shop.items = [pack]
        self.game.cash = 100000
        self._buy_pack(pack)
        self.assertIs(self.game.open_pack, pack)
        return pack

    def test_a_pack_nobody_has_ticked_draws_fully_dealt(self):
        self.assertEqual(self.game.pack_anim, main.ui.PACK_ANIM_DONE)

    def test_opening_a_pack_starts_the_clock(self):
        self._open()
        self.game.update()
        self.assertEqual(self.game.pack_anim, 0.0)
        self.game.update()
        self.assertGreater(self.game.pack_anim, 0.0)

    def test_the_options_deal_in_one_after_the_next(self):
        self._open()
        game = self.game
        game.pack_anim = 0.0
        self.assertEqual(main.ui.pack_option_progress(game, 0), 0.0)
        game.pack_anim = main.ui.PACK_FADE_SECONDS * 0.5
        self.assertEqual(main.ui.pack_option_progress(game, 0), 0.0)

        game.pack_anim = (main.ui.PACK_FADE_SECONDS
                          + main.ui.PACK_DEAL_SECONDS * 0.5)
        self.assertGreater(main.ui.pack_option_progress(game, 0), 0.0)
        self.assertLess(main.ui.pack_option_progress(game, 0), 1.0)
        self.assertEqual(main.ui.pack_option_progress(game, 3), 0.0)

        game.pack_anim = 5.0
        for index in range(len(game.open_pack.options)):
            self.assertEqual(main.ui.pack_option_progress(game, index), 1.0)

    def _cell_pixel(self, index, anim):
        game = self.game
        game.pack_anim = anim
        game.screen.fill((0, 0, 0))
        main.ui.draw_pack_overlay(game)
        rect = main.ui.pack_option_rects(game)[index]
        return tuple(game.screen.get_at((rect.x + 10, rect.y + 10)))[:3]

    def test_a_card_is_an_empty_socket_then_dealt(self):
        self._open()
        socket = self._cell_pixel(0, 0.0)
        dealt = self._cell_pixel(0, 5.0)
        self.assertNotEqual(socket, dealt)
        # The socket is the empty cell (see draw_pack_overlay); the dealt card
        # is the option cell itself.
        self.assertEqual(socket, (34, 34, 40))
        self.assertEqual(dealt, (46, 46, 54))

    def test_the_last_card_waits_for_its_turn(self):
        self._open()
        game = self.game
        last = len(game.open_pack.options) - 1
        # As the first card lands the last one has not finished — it started
        # later — and just after the fade it has not started at all.
        game.pack_anim = main.ui.PACK_FADE_SECONDS + main.ui.PACK_DEAL_SECONDS
        self.assertEqual(main.ui.pack_option_progress(game, 0), 1.0)
        self.assertLess(main.ui.pack_option_progress(game, last), 1.0)
        game.pack_anim = main.ui.PACK_FADE_SECONDS
        self.assertEqual(main.ui.pack_option_progress(game, last), 0.0)
        self.assertEqual(main.ui.pack_option_progress(game, 0), 0.0)

    def test_the_overlay_is_the_same_once_everything_has_landed(self):
        self._open()
        game = self.game
        game.screen.fill((0, 0, 0))
        game.pack_anim = 5.0
        main.ui.draw_pack_overlay(game)
        settled = pygame.image.tostring(game.screen, "RGB")
        game.screen.fill((0, 0, 0))
        game.pack_anim = 500.0
        main.ui.draw_pack_overlay(game)
        later = pygame.image.tostring(game.screen, "RGB")
        self.assertEqual(settled, later)

    def test_the_backdrop_fades_up_as_the_pack_opens(self):
        self._open()
        game = self.game
        game.pack_anim = 0.0
        self.assertEqual(main.ui.pack_fade(game), 0.0)
        game.pack_anim = main.ui.PACK_FADE_SECONDS / 2
        self.assertAlmostEqual(main.ui.pack_fade(game), 0.5)
        game.pack_anim = main.ui.PACK_FADE_SECONDS
        self.assertEqual(main.ui.pack_fade(game), 1.0)

    def test_a_reroll_deals_the_new_options_again(self):
        pack = self._open()
        game = self.game
        game.pack_anim = 5.0
        game._pack_anim_pack = pack
        game.cash = 100000
        game._reroll_open_pack()
        self.assertIsNone(game._pack_anim_pack)
        game.update()
        self.assertEqual(game.pack_anim, 0.0)

    def test_closing_the_pack_puts_the_clock_back(self):
        self._open()
        game = self.game
        game.pack_anim = 5.0
        game._pack_anim_pack = game.open_pack
        game._close_pack()
        game.update()
        self.assertEqual(game.pack_anim, 0.0)
        self.assertIsNone(game._pack_anim_pack)


class HoverSpreadTests(GameTestCase):
    """Hover/press spread past the bar: pack options, codex entries, the menus.

    User request: "spread the button hover/press code to pack options,
    collection entries, and every button in the start menu."
    """

    def _over(self, pos, pressed=(0, 0, 0)):
        """Patch the mouse over ``pos`` with the button in the given state."""
        return (mock.patch("main.pygame.mouse.get_pos", return_value=pos),
                mock.patch("main.pygame.mouse.get_pressed",
                           return_value=pressed))

    def _states(self, draw, rect, probe):
        """The pixel at ``probe`` when the pointer is away, over and held."""
        seen = {}
        for label, pos, held in (("idle", (0, 0), (0, 0, 0)),
                                 ("hover", rect.center, (0, 0, 0)),
                                 ("press", rect.center, (1, 0, 0))):
            over, mask = self._over(pos, held)
            with over, mask:
                self.game.screen.fill((0, 0, 0))
                draw()
            seen[label] = tuple(self.game.screen.get_at(probe))[:3]
        return seen

    def _open_pack(self):
        game = self.game
        pack = game.shop._roll_pack(main.Pack.CARD, main.Pack.NORMAL, 1,
                                    main.SHOP_PACK_ROW)
        game.shop.items = [pack]
        game.cash = 100000
        self._buy_pack(pack)
        game.pack_anim = main.ui.PACK_ANIM_DONE
        return pack

    def test_a_pack_option_lights_up_under_the_pointer(self):
        self._open_pack()
        game = self.game
        rect = main.ui.pack_option_rects(game)[0]
        seen = self._states(lambda: main.ui.draw_pack_overlay(game), rect,
                            (rect.x + 6, rect.centery))
        self.assertEqual(seen["idle"], (46, 46, 54))
        self.assertEqual(seen["hover"], (60, 60, 72))
        self.assertEqual(seen["press"], (34, 34, 42))

    def test_a_collection_entry_lights_up_under_the_pointer(self):
        game = self.game
        game.collection_scroll = 0
        rect = main.ui.collection_entry_rect(0)
        # Probe the thin strip of cell fill between the border and the icon
        # (the icon only rides vertically, so this side pixel stays clear).
        seen = self._states(lambda: main.ui.draw_collection(game), rect,
                            (rect.left + 3, rect.centery))
        self.assertIn(seen["idle"], ((30, 32, 46), (20, 20, 28)))
        self.assertIn(seen["hover"], ((46, 50, 74), (32, 32, 44)))
        self.assertIn(seen["press"], ((20, 22, 32), (14, 14, 20)))

    def test_the_start_menu_buttons_answer_the_pointer(self):
        game = self.game
        game.title_screen = True
        for name, rect in (("UPGRADES", main.UPGRADES_BUTTON_RECT),
                           ("ACHIEVEMENTS", main.ACHIEVEMENTS_BUTTON_RECT),
                           ("COLLECTION", main.COLLECTION_BUTTON_RECT),
                           ("PROFILE", main.PROFILE_BUTTON_RECT),
                           ("save slot",
                            main.save_system.slot_rect(0))):
            with self.subTest(button=name):
                seen = self._states(lambda: main.ui.draw_title_screen(game),
                                    rect, (rect.x + 6, rect.centery))
                self.assertEqual(len(set(seen.values())), 3, seen)

    def test_the_tab_back_buttons_answer_the_pointer(self):
        game = self.game
        tabs = (("achievements", main.ACHIEVEMENTS_RETURN_BUTTON_RECT,
                 lambda: main.ui.draw_achievements(game)),
                ("collection", main.COLLECTION_BACK_BUTTON_RECT,
                 lambda: main.ui.draw_collection(game)))
        for name, rect, draw in tabs:
            with self.subTest(tab=name):
                seen = self._states(draw, rect,
                                    (rect.x + 6, rect.centery))
                self.assertEqual(len(set(seen.values())), 3, seen)


class ParallaxTests(GameTestCase):
    """The pointer slides the world, a little the bar, and never the pack.

    User request: "add a parallax effect that moves every element on the screen
    when the player's mouse is in different positions, as if the background,
    board, and its items are in the far back of the screen, with the top bar and
    marble area hovers over the background (meaning that they move less than the
    background as the player moves their mouse). If a pack is open, its pop-up
    should be shown as in the very front of the screen."
    """

    def _pointer(self, pos, focused=True):
        return (mock.patch("main.pygame.mouse.get_pos", return_value=pos),
                mock.patch("main.pygame.mouse.get_focused",
                           return_value=focused))

    def test_a_fresh_game_sits_at_no_parallax(self):
        self.assertEqual(self.game.parallax, (0.0, 0.0))
        self.assertEqual(self.game.view_camera(), self.game.camera)
        self.assertEqual(self.game.hud_parallax(), (0, 0))

    def test_the_middle_of_the_window_asks_for_no_shift(self):
        over, focus = self._pointer((main.SCREEN_WIDTH // 2,
                                     main.SCREEN_HEIGHT // 2))
        with over, focus:
            self.assertEqual(self.game.parallax_target(), (0.0, 0.0))

    def test_a_corner_asks_for_the_whole_throw(self):
        over, focus = self._pointer((0, 0))
        with over, focus:
            x, y = self.game.parallax_target()
        self.assertAlmostEqual(x, -main.PARALLAX_WORLD_PIXELS)
        self.assertAlmostEqual(y, -main.PARALLAX_WORLD_PIXELS)
        over, focus = self._pointer((main.SCREEN_WIDTH - 1,
                                     main.SCREEN_HEIGHT - 1))
        with over, focus:
            x, y = self.game.parallax_target()
        self.assertGreater(x, main.PARALLAX_WORLD_PIXELS * 0.9)
        self.assertGreater(y, main.PARALLAX_WORLD_PIXELS * 0.9)

    def test_an_unfocused_window_or_a_pointer_outside_it_rests(self):
        # The headless driver's pointer, a test's, a screenshot's: a game nobody
        # is pointing at draws exactly as it always did.
        over, focus = self._pointer((0, 0), focused=False)
        with over, focus:
            self.assertEqual(self.game.parallax_target(), (0.0, 0.0))
        over, focus = self._pointer((-40, 20))
        with over, focus:
            self.assertEqual(self.game.parallax_target(), (0.0, 0.0))

    def test_the_world_slides_and_the_pan_itself_does_not_move(self):
        game = self.game
        game.camera = (100, 60)
        still = game.cell_to_screen(3, 4)
        game.parallax = (6.0, -4.0)
        self.assertEqual(game.camera, (100, 60))
        self.assertEqual(game.view_camera(), (94, 64))
        moved = game.cell_to_screen(3, 4)
        self.assertEqual((moved[0] - still[0], moved[1] - still[1]), (6, -4))

    def test_the_bar_moves_less_than_the_world(self):
        game = self.game
        game.parallax = (main.PARALLAX_WORLD_PIXELS, 0.0)
        self.assertEqual(game.view_camera(), (0 - round(main.PARALLAX_WORLD_PIXELS), 0))
        self.assertEqual(game.hud_parallax(),
                         (round(main.PARALLAX_HUD_PIXELS), 0))
        self.assertLess(abs(game.hud_parallax()[0]),
                        abs(game.view_camera()[0] - game.camera[0]))

    def test_the_frame_glides_after_the_pointer(self):
        game = self.game
        game.parallax = (0.0, 0.0)
        over, focus = self._pointer((0, 0))
        with over, focus:
            game._tick_parallax(main.DT)
            first = game.parallax
            for _ in range(200):
                game._tick_parallax(main.DT)
            settled = game.parallax
        # It moves the way the pointer is, a step at a time, then lands.
        self.assertLess(first[0], 0.0)
        self.assertGreater(first[0], -main.PARALLAX_WORLD_PIXELS)
        self.assertAlmostEqual(settled[0], -main.PARALLAX_WORLD_PIXELS)
        self.assertAlmostEqual(settled[1], -main.PARALLAX_WORLD_PIXELS)

    def test_the_frame_ticks_the_parallax_every_update(self):
        # The wiring: it is Game.update that moves it, so a played frame glides
        # and a redrawn one does not.
        game = self.game
        over, focus = self._pointer((0, 0))
        with over, focus:
            game.update()
        self.assertNotEqual(game.parallax, (0.0, 0.0))

    def test_a_redraw_does_not_move_the_parallax(self):
        game = self.game
        game.parallax = (4.0, -3.0)
        with mock.patch.object(main.pygame.time, "get_ticks", return_value=0):
            game.draw()
            self.assertEqual(game.parallax, (4.0, -3.0))
            # ...and the frame really is the shifted one: drawing it twice draws
            # the same pixels both times.
            first = pygame.image.tostring(game.screen, "RGB")
            game.draw()
            self.assertEqual(first, pygame.image.tostring(game.screen, "RGB"))

    def test_the_background_scrolls_with_the_world(self):
        game = self.game
        game.camera = (0, 0)
        still = main.ui.background_scroll(game)
        game.parallax = (5.0, 0.0)
        self.assertNotEqual(main.ui.background_scroll(game), still)

    def _bar_frame(self, parallax):
        game = self.game
        game.parallax = parallax
        game.screen.fill((0, 0, 0))
        main.ui._draw_hud_bar(game)
        return game.screen.copy()

    def test_the_bar_is_drawn_a_little_off_centre(self):
        over, focus = self._pointer((main.SCREEN_WIDTH // 2 + 400,
                                     main.SCREEN_HEIGHT // 2 + 300))
        with over, focus:
            plain = self._bar_frame((0.0, 0.0))
            shifted = self._bar_frame((main.PARALLAX_WORLD_PIXELS,
                                       main.PARALLAX_WORLD_PIXELS))
        dx, dy = self.game.hud_parallax()
        self.assertNotEqual((dx, dy), (0, 0))
        inner = main.TOP_BAR_LEFT_RECT.inflate(-20, -20)
        self.assertEqual(
            pygame.image.tostring(shifted.subsurface(inner.move(dx, dy)), "RGB"),
            pygame.image.tostring(plain.subsurface(inner), "RGB"))

    def test_the_pack_pop_up_never_moves(self):
        game = self.game
        pack = game.shop._roll_pack(main.Pack.CARD, main.Pack.NORMAL, 1,
                                    main.SHOP_PACK_ROW)
        game.shop.items = [pack]
        game.cash = 100000
        self._buy_pack(pack)
        game.pack_anim = main.ui.PACK_ANIM_DONE
        panel = main.ui.pack_panel_rect(game).inflate(-12, -12)
        frames = {}
        for label, parallax in (("still", (0.0, 0.0)),
                                ("shifted", (main.PARALLAX_WORLD_PIXELS,
                                             main.PARALLAX_WORLD_PIXELS))):
            game.parallax = parallax
            game.screen.fill((0, 0, 0))
            main.ui._draw_hud(game)
            frames[label] = pygame.image.tostring(
                game.screen.subsurface(panel), "RGB")
        self.assertEqual(frames["still"], frames["shifted"])

