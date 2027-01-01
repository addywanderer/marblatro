"""The roll-speed toggle under the HOME button."""

from tests.game_test_case import *


class RollSpeedTests(GameTestCase):
    def test_the_toggle_sits_under_home_and_defaults_to_normal_speed(self):
        self.assertEqual(self.game.roll_speed, main.DEFAULT_ROLL_SPEED)
        self.assertEqual(main.DEFAULT_ROLL_SPEED, 1.0)
        self.assertEqual(main.ROLL_SPEED_BUTTON_RECT.x, main.HOME_BUTTON_RECT.x)
        self.assertEqual(main.ROLL_SPEED_BUTTON_RECT.top,
                         main.HOME_BUTTON_RECT.bottom + 4)
        self.assertFalse(main.ROLL_SPEED_BUTTON_RECT.colliderect(
            main.HOME_BUTTON_RECT))

    def test_clicking_cycles_through_025_05_1_2_3(self):
        self.assertEqual(self.game.roll_speed, 1.0)
        seen = [self.game.roll_speed]
        for _ in range(len(main.ROLL_SPEED_VALUES)):
            self._click(main.ROLL_SPEED_BUTTON_RECT.center)
            seen.append(self.game.roll_speed)
        self.assertEqual(seen, [1.0, 2.0, 3.0, 0.25, 0.5, 1.0])

    def test_the_roll_simulation_step_scales_with_the_toggle(self):
        marble = self._add_marble((300, 300))
        self.game.run_active = True
        self.game.run_time = 0.0
        self.game.roll_speed = 2.0
        with mock.patch.object(marble.physics, "update") as update:
            self.game.update()

        update.assert_called_once()
        self.assertAlmostEqual(update.call_args.args[1], main.DT * 2.0)
        self.assertAlmostEqual(self.game.run_time, main.DT * 2.0)

    def test_slower_rolls_advance_the_roll_clock_slower(self):
        marble = self._add_marble((300, 300))
        self.game.run_active = True
        self.game.run_time = 0.0
        self.game.roll_speed = 0.25
        with mock.patch.object(marble.physics, "update"):
            self.game.update()

        self.assertAlmostEqual(self.game.run_time, main.DT * 0.25)

    def test_the_button_label_shows_the_current_speed(self):
        self.assertEqual(main.ui.roll_speed_label(self.game), "SPEED 1x")
        self.game.roll_speed = 0.25
        self.assertEqual(main.ui.roll_speed_label(self.game), "SPEED 0.25x")
        self.game.roll_speed = 3.0
        self.assertEqual(main.ui.roll_speed_label(self.game), "SPEED 3x")

    def test_every_speed_runs_a_real_roll_frame(self):
        marble = self._add_marble((300, 300))
        self.game.run_active = True
        for speed in main.ROLL_SPEED_VALUES:
            self.game.roll_speed = speed
            marble.position = np.array([300.0, 300.0])
            marble.velocity = np.array([0.0, 0.0])
            self.game.update()
            self.assertTrue(np.isfinite(marble.position).all())
