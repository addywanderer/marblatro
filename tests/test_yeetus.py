"""The YEETUS effect: a block that chases the marble that touched it.

User request: "add an effect, "yeetus": when touched, moves towards the marble
that touched it at 200 px/s for 0.5 seconds, where 200 and 0.5 are its
magnitudes."

It is the second moving block (a gondola slides along its lane — see
Effect.GONDOLA), but it leaves its own square for the marble rather than a rail:
a fresh touch arms it (see PhysicsEngine.update, which stores WHICH marble
touched it and the clock it has) and the game walks it after that marble once a
frame (see Game._update_yeetus). The speed is the effect's ordinary magnitude
(MAGNITUDES.EFFECTS) and the seconds are its SECOND one (Effect.MAGNITUDES), so
a Strength aimed at the block moves both.
"""

from tests.game_test_case import *  # noqa: F401,F403


class YeetusCatalogueTests(GameTestCase):
    """The effect's own row: its name, its two magnitudes, its price and tier."""

    def _yeetus(self, gx, gy):
        self.game.unlocked_cells = {(x, y) for x in range(main.GRID_WIDTH)
                                    for y in range(main.GRID_HEIGHT)}
        block = main.Block(gx, gy, shape=main.Shape.RECT,
                           effect=main.Effect.YEETUS,
                           scorer=main.Scorer.NONE)
        self.game.grid[(gx, gy)] = block
        self.game.run_active = True
        return block

    def test_yeetus_data_lives_in_components(self):
        self.assertIn(main.Effect.YEETUS, main.Effect.ORDER)
        self.assertIn(main.Effect.YEETUS, main.Effect.REAL_ORDER)
        self.assertEqual(main.Effect.name(main.Effect.YEETUS), "Yeetus")
        text = main.effect_description(main.Effect.YEETUS)
        self.assertIn("Chases", text)
        self.assertIn("200 px/s", text)
        self.assertIn("0.5 second", text)
        self.assertGreater(
            main.COMPONENT_PRICES[(main.Component.EFFECT, main.Effect.YEETUS)], 0)

    def test_both_numbers_are_its_magnitudes(self):
        # "where 200 and 0.5 are its magnitudes": the speed is the effect's own
        # magnitude (rolled per block like every other scaleable effect) and the
        # seconds are a second slot of the block's (see Effect.MAGNITUDES).
        self.assertEqual(main.MAGNITUDES.EFFECTS[main.Effect.YEETUS], 200)
        self.assertEqual(main.Effect.magnitude(main.Effect.YEETUS), 200)
        self.assertEqual(main.Effect.MAGNITUDE_UNIT[main.Effect.YEETUS], "px/s")
        self.assertEqual(main.MAGNITUDES.YEETUS_TIME, 0.5)
        block = self._yeetus(4, 7)
        self.assertEqual(block.effect_magnitude(main.Effect.YEETUS), 200)
        self.assertEqual(block.effect_time(main.Effect.YEETUS), 0.5)
        keys = [slot.key for slot in main.components.item_magnitude_slots(block)]
        self.assertIn(main.components.effect_time_key(main.Effect.YEETUS), keys)

    def test_a_strength_moves_both_the_speed_and_the_clock(self):
        block = self._yeetus(4, 7)
        key = main.components.effect_time_key(main.Effect.YEETUS)
        main.components.set_item_magnitude(block, key, 1.0)
        self.assertEqual(block.effect_time(main.Effect.YEETUS), 1.0)
        # ...and the height bonus scales the clock exactly as it scales the
        # speed (user request: "multiply all of its magnitudes").
        block.height_factor = 1.5
        self.assertEqual(block.effective_effect_time(main.Effect.YEETUS), 1.5)

    def test_it_was_appended_to_the_effect_order(self):
        # Effects are appended, never inserted (see
        # test_new_effects_were_appended_to_the_effect_order), so Yeetus is the
        # last id and the Mime before it keeps its own.
        self.assertEqual(main.Effect.ORDER[-1], main.Effect.YEETUS)
        self.assertEqual(main.Effect.REAL_ORDER[-1], main.Effect.YEETUS)
        self.assertEqual(main.Effect.ORDER[-2], main.Effect.MIME)

    def test_it_is_priced_just_under_the_other_moving_block(self):
        # The gondola slides for a whole run; a chase lasts half a second, so it
        # is the cheaper of the two — and dearer than a static effect.
        self.assertLess(
            main.COMPONENT_PRICES[(main.Component.EFFECT, main.Effect.YEETUS)],
            main.COMPONENT_PRICES[(main.Component.EFFECT, main.Effect.GONDOLA)])
        self.assertGreater(
            main.COMPONENT_PRICES[(main.Component.EFFECT, main.Effect.YEETUS)],
            main.COMPONENT_PRICES[(main.Component.EFFECT, main.Effect.REPULSOR)])
        self.assertEqual(main.Rarity.of_kind(main.Component.EFFECT,
                                             main.Effect.YEETUS),
                         main.Rarity.RARE)


class YeetusChaseTests(GameTestCase):
    """The chase itself: who arms it, how far it goes, and what stops it."""

    def _yeetus(self, gx, gy, angle=0):
        self.game.unlocked_cells = {(x, y) for x in range(main.GRID_WIDTH)
                                    for y in range(main.GRID_HEIGHT)}
        block = main.Block(gx, gy, shape=main.Shape.RECT,
                           effect=main.Effect.YEETUS,
                           scorer=main.Scorer.NONE, angle=angle)
        self.game.grid[(gx, gy)] = block
        self.game.run_active = True
        return block

    def _chase(self, frames):
        for _ in range(frames):
            self.game._update_yeetus(main.DT)

    def test_a_fresh_touch_arms_it_with_the_marble_and_the_clock(self):
        block = self._yeetus(4, 7)
        marble = self._add_marble((block.rect.centerx, block.rect.top - 1))
        for _ in range(30):
            marble.physics.update(marble, main.DT, [block])
        self.assertEqual(block.yeetus_target, marble)
        self.assertGreater(block.yeetus_timer, 0.0)
        self.assertEqual(block.yeetus_timer, 0.5)

    def test_it_chases_at_its_own_speed_for_its_own_time(self):
        # Pin both numbers: 120 px/s is 2 px a frame, and half a second is 30
        # frames, so the block travels 60 px after the marble it touched.
        block = self._yeetus(4, 7)
        block.effect_amounts[main.Effect.YEETUS] = 120
        marble = self._add_marble((block.rect.centerx, block.rect.top - 40))
        block.yeetus_timer = block.effect_time(main.Effect.YEETUS)
        block.yeetus_target = marble
        start = block.rect.top
        self._chase(30)
        self.assertEqual(start - block.rect.top, 60)
        self.assertEqual(block.yeetus_timer, 0.0)
        # Its cell never changes: the rect moves, the key it is stored under
        # does not (so erasing, scoring and rebuilding all still find it).
        self.assertEqual((block.x, block.y), (4, 7))
        self.assertIn((4, 7), self.game.grid)
        # The clock has run out, so the next frames leave it where it stopped.
        self._chase(30)
        self.assertEqual(start - block.rect.top, 60)

    def test_it_homes_in_on_the_marble_wherever_it_is(self):
        # The chase is not the block's arrow: a Yeetus block pointed away from
        # the marble still goes after it (unlike a gondola, which obeys its
        # arrow — see _gondola_axis).
        block = self._yeetus(4, 7, angle=0)
        marble = self._add_marble((block.rect.centerx + 80,
                                   block.rect.centery + 60))
        marble.velocity = np.array([0.0, 0.0])
        block.yeetus_timer = block.effect_time(main.Effect.YEETUS)
        block.yeetus_target = marble
        self._chase(30)
        self.assertGreater(block.rect.centerx, 4 * main.GRID_SIZE
                           + main.MARBLE_BOX_COORDS[0])
        self.assertGreater(block.rect.centery,
                           block.y * main.GRID_SIZE + main.MARBLE_BOX_COORDS[1])
        # It never flies past the marble it is after: it stops on its doorstep.
        self.assertLessEqual(block.rect.centerx, marble.position[0] + 1)
        self.assertLessEqual(block.rect.centery, marble.position[1] + 1)

    def test_it_stops_at_anything_solid(self):
        block = self._yeetus(4, 7)
        home = block.rect.top
        wall = main.Block(4, 5, shape=main.Shape.RECT, scorer=main.Scorer.NONE)
        self.game.grid[(4, 5)] = wall
        marble = self._add_marble((block.rect.centerx,
                                   wall.rect.top - main.GRID_SIZE))
        block.yeetus_timer = block.effect_time(main.Effect.YEETUS)
        block.yeetus_target = marble
        self._chase(120)
        # It closed on the wall and stopped at its foot, never inside it and
        # never past it — however much clock it had left.
        self.assertGreaterEqual(block.rect.top, wall.rect.bottom)
        self.assertLess(block.rect.top, home)
        self.assertEqual(block.yeetus_timer, 0.0)

    def test_it_stops_when_the_marble_it_chased_is_gone(self):
        block = self._yeetus(4, 7)
        marble = self._add_marble((block.rect.centerx, block.rect.top - 40))
        block.yeetus_timer = block.effect_time(main.Effect.YEETUS)
        block.yeetus_target = marble
        self._chase(5)
        moved = block.rect.top
        self.game.marbles.remove(marble)
        self._chase(30)
        self.assertEqual(block.rect.top, moved)
        self.assertEqual(block.yeetus_timer, 0.0)
        self.assertIsNone(block.yeetus_target)

    def test_it_really_chases_in_the_real_frame_loop(self):
        # The chase has to run in the game's own frame loop, not only when
        # _update_yeetus is called by hand: this drives the real update() and
        # measures what the player would see on screen.
        self.game.grid = {}
        block = self._yeetus(4, 7)
        block.effect_amounts[main.Effect.YEETUS] = 120
        self.game.grid[(9, 14)] = main.Block(9, 14, scorer=main.Scorer.START)
        self.assertTrue(self.game.reset_run())
        marble = self.game.marbles[0]
        marble.position = np.array([block.rect.centerx,
                                    block.rect.top - 40.0], dtype=float)
        marble.velocity = np.array([0.0, 0.0])
        marble.finished = False
        start = block.rect.top
        for _ in range(40):
            self.game.update()
        self.assertLess(block.rect.top, start)   # it went after the marble
        self.assertTrue(self.game.run_active)

    def test_a_run_starts_every_block_back_on_its_own_cell(self):
        block = self._yeetus(4, 7)
        home = block.rect.topleft
        marble = self._add_marble((block.rect.centerx, block.rect.top - 40))
        block.yeetus_timer = block.effect_time(main.Effect.YEETUS)
        block.yeetus_target = marble
        self._chase(15)
        self.assertNotEqual(block.rect.topleft, home)
        self.game.grid[(9, 9)] = main.Block(9, 9, scorer=main.Scorer.START)

        self.assertTrue(self.game.reset_run())

        self.assertEqual(block.rect.topleft, home)
        self.assertEqual(block.yeetus_timer, 0.0)
        self.assertIsNone(block.yeetus_target)
        self.assertEqual((block.yeetus_dx, block.yeetus_dy), (0.0, 0.0))

    def test_the_rewind_puts_the_block_back_where_the_roll_found_it(self):
        # R undoes the ground a roll gave away, a chaser's included (see
        # ROLL_PLACE_FIELDS): its travel is a block's position like a cable
        # car's.
        block = self._yeetus(4, 7)
        home = block.rect.topleft
        marble = self._add_marble((block.rect.centerx, block.rect.top - 40))
        self.game._roll_undo = self.game._roll_snapshot()
        block.yeetus_timer = block.effect_time(main.Effect.YEETUS)
        block.yeetus_target = marble
        self._chase(15)
        self.assertNotEqual(block.rect.topleft, home)
        self.game._restore_roll(self.game._roll_undo)
        self.assertEqual(block.rect.topleft, home)
        self.assertEqual(block.yeetus_timer, 0.0)
        self.assertEqual((block.yeetus_dx, block.yeetus_dy), (0.0, 0.0))
