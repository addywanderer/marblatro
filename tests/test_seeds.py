"""Seeded runs: the new-save seed field and deterministic RNG state."""

from tests.game_test_case import *


class SeedTests(GameTestCase):
    def _key(self, key, unicode=""):
        event = mock.Mock()
        event.type = main.pygame.KEYDOWN
        event.key = key
        event.unicode = unicode
        with mock.patch("main.pygame.mouse.get_pos", return_value=(0, 0)), \
             mock.patch("main.pygame.event.get", return_value=[event]):
            self.game.handle_events()

    def _type(self, text):
        for ch in text:
            self._key(main.pygame.K_a, ch)

    def _begin_new_save(self):
        save_system.begin_new_game_selection(self.game, 1)
        self.game.trials_enabled = True
        self.game.difficulty = main.Difficulty.LEVEL_4

    def _start_new_save(self, seed_text=None):
        self._begin_new_save()
        if seed_text is None:
            self._click(main.MARBLE_START_BUTTON_RECT.center)
        else:
            self.game.seed_text = seed_text
            self._click(main.MARBLE_START_BUTTON_RECT.center)
        return self.game.seed

    def test_the_seed_field_is_on_the_new_save_screen(self):
        rects = [main.MARBLE_SEED_INPUT_RECT,
                 main.MARBLE_MODE_ADVENTURE_RECT,
                 main.MARBLE_MODE_ENDLESS_RECT,
                 main.MARBLE_UPGRADES_TOGGLE_RECT,
                 main.MARBLE_START_BUTTON_RECT,
                 main.MARBLE_BACK_BUTTON_RECT]
        for index, rect in enumerate(rects):
            for other in rects[index + 1:]:
                self.assertFalse(rect.colliderect(other), (rect, other))
        self._begin_new_save()
        with mock.patch("main.pygame.mouse.get_pos", return_value=(0, 0)):
            self.game.draw()
        self.assertTrue(self.game.marble_selecting)

    def test_typing_and_backspacing_seeds_the_new_save(self):
        self._begin_new_save()
        self._type("abc")
        self._key(main.pygame.K_BACKSPACE)
        self._type("de")
        self.assertEqual(self.game.seed_text, "abde")
        self._click(main.MARBLE_START_BUTTON_RECT.center)

        self.assertEqual(self.game.seed, "abde")
        self.assertFalse(self.game.marble_selecting)

    def test_a_blank_seed_generates_a_random_seed(self):
        first = self._start_new_save(None)
        second = self._start_new_save(None)
        self.assertTrue(first)
        self.assertTrue(second)
        self.assertTrue(first.isdigit())
        self.assertTrue(second.isdigit())
        self.assertNotEqual(first, second)

    def test_the_seed_is_saved_and_loaded(self):
        self._start_new_save("hello-seed")
        self.game.save_slot = 1
        save_system.save_game(self.game)
        data = save_system._read_slot(1)
        self.assertEqual(data["seed"], "hello-seed")
        expected_global = random.random()
        expected_run = self.game.run_rng.random()

        fresh = main.Game()
        fresh.title_screen = False
        save_system.load_slot(fresh, 1)

        self.assertEqual(fresh.seed, "hello-seed")
        self.assertEqual(fresh.run_seed, self.game.run_seed)
        self.assertEqual(random.random(), expected_global)
        self.assertEqual(fresh.run_rng.random(), expected_run)

    def test_same_seed_replays_the_opening_state(self):
        first = self._start_new_save("replay-me")
        self.assertEqual(first, "replay-me")
        first_state = (self.game.run_seed, self.game.current_trial,
                       self.game.second_trial, random.getstate(),
                       self.game.run_rng.getstate())

        second = self._start_new_save("replay-me")
        self.assertEqual(second, "replay-me")
        second_state = (self.game.run_seed, self.game.current_trial,
                        self.game.second_trial, random.getstate(),
                        self.game.run_rng.getstate())

        self.assertEqual(first_state, second_state)

    def test_different_seeds_change_the_opening_state(self):
        self._start_new_save("seed-one")
        first = (self.game.run_seed, self.game.current_trial,
                 random.getstate())
        self._start_new_save("seed-two")
        second = (self.game.run_seed, self.game.current_trial,
                  random.getstate())
        self.assertNotEqual(first, second)

    def test_the_seed_field_truncates_at_the_limit(self):
        self._begin_new_save()
        self._type("x" * (main.SEED_MAX_LENGTH + 5))
        self.assertEqual(len(self.game.seed_text), main.SEED_MAX_LENGTH)

    def test_editing_and_typing_do_not_crash(self):
        self._begin_new_save()
        self._type("12345")
        self._key(main.pygame.K_RETURN)
        self.assertEqual(self.game.seed_text, "12345")

    def test_an_unseeded_game_keeps_its_standard_behavior(self):
        game = main.Game()
        game.title_screen = False
        game.trials_enabled = False
        self.assertIsNone(game.seed)
        game.reset_run()
        self.assertIsNotNone(game.run_seed)

    def test_a_seeded_game_keeps_the_seed_across_runs(self):
        self._start_new_save("keep-seed")
        seed_value = self.game.seed
        self.game._choose_trial(self.game.run_number + 1)
        self.assertEqual(self.game.seed, seed_value)
        self.assertEqual(self.game.run_seed,
                         random.Random(
                             f"{seed_value}:run:{self.game.run_number + 1}"
                         ).randrange(1 << 31))
