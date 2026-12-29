"""The helper-text character and the first-profile tutorial."""

from tests.game_test_case import *


class TutorialCase(GameTestCase):
    def setUp(self):
        super().setUp()
        self._tutorial_tmp = tempfile.mkdtemp()
        self._old_profiles_dir = profiles.PROFILES_DIR
        self._old_game_dir = profiles.GAME_DIR
        self._old_last_profile = profiles._last_profile
        self._old_tutorial_file = main.tutorial.FILE_PATH
        profiles.PROFILES_DIR = os.path.join(self._tutorial_tmp, "profiles")
        profiles.GAME_DIR = self._tutorial_tmp
        profiles._last_profile = None
        main.tutorial.reset()

    def tearDown(self):
        profiles.PROFILES_DIR = self._old_profiles_dir
        profiles.GAME_DIR = self._old_game_dir
        profiles._last_profile = self._old_last_profile
        main.tutorial.FILE_PATH = self._old_tutorial_file
        main.tutorial.reset()
        shutil.rmtree(self._tutorial_tmp, ignore_errors=True)
        super().tearDown()


class TutorialStartTests(TutorialCase):
    def test_creating_a_profile_starts_pips_tutorial(self):
        created = profiles.create_profile("Newbie")
        self.assertTrue(main.tutorial.is_active())
        self.assertEqual(main.tutorial.current_step_id(), "welcome")
        self.assertIn("Pip", main.tutorial.current_text())
        self.assertTrue(os.path.exists(os.path.join(
            profiles.profile_dir(created), "tutorial.json")))

    def test_creating_a_profile_from_the_title_screen_shows_pips_greeting(self):
        self.game.title_screen = True
        self.game._begin_profile_naming()
        self.game.profile_name_text = "Guided"
        self.game._confirm_profile_name()
        self.assertTrue(main.tutorial.is_active())
        self.assertEqual(self.game.shop_message, main.tutorial.current_text())
        self.assertIn("Pip", self.game.shop_message)

    def test_existing_profiles_are_not_given_the_tutorial(self):
        os.makedirs(profiles.profile_dir("Old"), exist_ok=True)
        profiles.switch_to("Old")
        self.assertFalse(main.tutorial.is_active())
        self.assertFalse(main.tutorial.is_completed())

    def test_tutorial_progress_is_remembered_per_profile(self):
        profiles.create_profile("Fresh")
        self.assertTrue(main.tutorial.is_active())
        for _ in range(len(main.tutorial.STEPS) - 1):
            self.assertTrue(main.tutorial.is_active())
            main.tutorial.advance()
        self.assertEqual(main.tutorial.current_step_id(), "farewell")
        main.tutorial.advance()
        self.assertFalse(main.tutorial.is_active())
        self.assertTrue(main.tutorial.is_completed())

        main.tutorial.reset()
        self.assertFalse(main.tutorial.is_active())
        self.assertTrue(main.tutorial.is_completed())

        os.makedirs(profiles.profile_dir("Other"), exist_ok=True)
        profiles.switch_to("Other")
        self.assertFalse(main.tutorial.is_active())
        self.assertFalse(main.tutorial.is_completed())


class TutorialLessonTests(TutorialCase):
    def _lessons(self):
        return dict(main.tutorial.STEPS)

    def test_pip_explains_how_score_is_evaluated(self):
        lessons = self._lessons()
        self.assertIn("CHIPS x MULT", lessons["score"])
        for factor in ("DIST SCORE", "TIME SCORE", "UNIQUE", "TOTAL"):
            self.assertIn(factor, lessons["score"])
        self.assertIn("0.5 + half their sum", lessons["score_power"])
        self.assertIn("REQUIRED", lessons["score_power"])

    def test_pip_explains_every_info_bar_box(self):
        text = " ".join(self._lessons().values())
        for label in ("CASH", "LAST RUN", "ENERGY", "FAILED", "LEVEL", "ROLL",
                      "DISTANCE", "REQUIRED", "TIME", "CHIPS", "TOTAL", "MULT",
                      "DIST SCORE", "TIME SCORE", "UNIQUE"):
            with self.subTest(label=label):
                self.assertIn(label, text)
        self.assertIn("right box is this level's trial", text)

    def test_pip_has_lessons_for_each_modifier(self):
        lessons = main.tutorial.MODIFIER_LESSONS
        self.assertIn("Golden doubles", lessons["golden"])
        self.assertIn("quadruple", lessons["diamond"])
        self.assertIn("Negative", lessons["negative"])
        self.assertIn("x-6", lessons["negative"])
        self.assertIn("double", lessons["negative"])


class TutorialModifierLessonTests(TutorialCase):
    def _obtain(self, modifier):
        card = main.CardItem(main.Card.GARDEN, 36)
        if modifier is not None:
            main.Modifier.add(card, modifier, 1)
        self.game._adopt_card(card)
        return card

    def test_modifier_lessons_are_not_in_the_linear_tutorial(self):
        ids = [step_id for step_id, _text in main.tutorial.STEPS]
        self.assertNotIn("modifiers", ids)
        self.assertNotIn("negative", ids)

    def test_golden_is_only_introduced_when_a_golden_item_is_obtained(self):
        profiles.create_profile("Golden")
        self.assertNotEqual(main.tutorial.current_step_id(), "modifier_golden")
        self._obtain(main.Modifier.GOLDEN)
        self.assertEqual(main.tutorial.current_step_id(), "modifier_golden")
        self.assertEqual(main.tutorial.current_text(),
                         main.tutorial.MODIFIER_LESSONS["golden"])
        main.tutorial.advance()
        self.assertEqual(main.tutorial.current_step_id(), "welcome")
        # The same modifier is introduced only once.
        self._obtain(main.Modifier.GOLDEN)
        self.assertEqual(main.tutorial.current_step_id(), "welcome")

    def test_diamond_and_negative_are_introduced_separately_on_obtaining(self):
        profiles.create_profile("Modifiers")
        diamond = self._obtain(main.Modifier.DIAMOND)
        self.assertEqual(main.tutorial.current_step_id(), "modifier_diamond")
        main.tutorial.advance()
        self.assertNotEqual(main.tutorial.current_step_id(), "modifier_negative")
        self._obtain(main.Modifier.NEGATIVE)
        self.assertEqual(main.tutorial.current_step_id(), "modifier_negative")
        self.assertNotIn(main.Modifier.NEGATIVE, diamond.modifiers())

    def test_an_item_with_two_modifiers_queues_them_one_at_a_time(self):
        profiles.create_profile("Stacked")
        self._obtain(main.Modifier.GOLDEN)
        self._obtain(main.Modifier.NEGATIVE)
        self.assertEqual(main.tutorial.current_step_id(), "modifier_golden")
        main.tutorial.advance()
        self.assertEqual(main.tutorial.current_step_id(), "modifier_negative")
        main.tutorial.advance()
        self.assertEqual(main.tutorial.current_step_id(), "welcome")

    def test_an_item_with_every_modifier_never_introduces_all_three_at_once(self):
        profiles.create_profile("All")
        card = main.CardItem(main.Card.GARDEN, 36)
        main.Modifier.add(card, main.Modifier.GOLDEN, 1)
        main.Modifier.add(card, main.Modifier.NEGATIVE, 1)
        self.game._adopt_card(card)
        self._obtain(main.Modifier.DIAMOND)
        seen = []
        while main.tutorial.current_step_id() != "welcome":
            seen.append(main.tutorial.current_step_id())
            main.tutorial.advance()
        self.assertEqual(seen,
                         ["modifier_golden", "modifier_negative",
                          "modifier_diamond"])

    def test_existing_profiles_are_not_taught_modifiers(self):
        os.makedirs(profiles.profile_dir("Old"), exist_ok=True)
        profiles.switch_to("Old")
        self._obtain(main.Modifier.GOLDEN)
        self.assertFalse(main.tutorial.is_active())
        self.assertIsNone(main.tutorial.current_step_id())


class TutorialControlsTests(TutorialCase):
    def test_enter_and_clicking_the_character_advance_the_tutorial(self):
        profiles.create_profile("Listener")
        self.game.title_screen = True
        self.assertEqual(main.tutorial.current_step_id(), "welcome")
        self._press(main.pygame.K_RETURN)
        self.assertEqual(main.tutorial.current_step_id(), "slot")
        self._click(main.ui.character_box_rect(self.game).center)
        self.assertEqual(main.tutorial.current_step_id(), "setup")

    def test_game_milestones_move_the_tutorial_forward(self):
        profiles.create_profile("Player")
        save_system.begin_new_game_selection(self.game, 1)
        self.assertEqual(main.tutorial.current_step_id(), "setup")
        save_system.start_new_game_with_marble(self.game, main.MarbleType.VANILLA)
        # A random negative structure in the opening level may have queued its
        # modifier lesson ahead of the linear tutorial; clear it to check the
        # milestone itself.
        while (main.tutorial.current_step_id() or "").startswith("modifier_"):
            main.tutorial.advance()
        self.assertEqual(main.tutorial.current_step_id(), "roll")

    def test_the_tutorial_remembers_when_the_player_skips_ahead(self):
        profiles.create_profile("Speedy")
        self.assertTrue(main.tutorial.ensure_reached("tools"))
        self.assertEqual(main.tutorial.current_step_id(), "tools")
        self.assertFalse(main.tutorial.ensure_reached("roll"))


class CharacterHelperTextTests(TutorialCase):
    def test_the_helper_line_is_the_characters_dialogue(self):
        self.assertEqual(main.character.NAME, "Pip")
        self.assertEqual(main.character.line("Hello"), "Pip: Hello")
        self.game.shop_message = "A normal helper message"
        self.assertEqual(main.ui.character_line(self.game),
                         "A normal helper message")
        profiles.create_profile("Speaker")
        self.game.shop_message = ""
        self.assertEqual(main.ui.character_line(self.game),
                         main.tutorial.current_text())

    def test_every_tutorial_line_fits_the_character_bubble(self):
        profiles.create_profile("Fits")
        self.game.title_screen = False
        box = main.ui.character_box_rect(self.game)
        lines_to_check = list(main.tutorial.STEPS)
        lines_to_check += [
            (f"modifier_{key}", text)
            for key, text in main.tutorial.MODIFIER_LESSONS.items()]
        for step_id, text in lines_to_check:
            with self.subTest(step=step_id):
                lines, rect = main.ui.shop_message_layout(self.game, text)
                self.assertLessEqual(len(lines), main.CHARACTER_MAX_LINES)
                self.assertLessEqual(rect.bottom,
                                     box.bottom - main.CHARACTER_BOX_PAD)

    def test_the_character_speech_bubble_draws_bottom_left(self):
        profiles.create_profile("Drawer")
        self.game.title_screen = True
        self.game.draw()
        box = main.ui.character_box_rect(self.game)
        self.assertTrue(self.game.screen.get_rect().contains(box))
        self.assertFalse(box.colliderect(main.PROFILE_BUTTON_RECT))

        self.game.title_screen = False
        box = main.ui.character_box_rect(self.game)
        self.game.screen.fill((0, 0, 0))
        main.ui.draw_shop_message(self.game)
        portrait_x = (box.x + main.CHARACTER_BOX_PAD
                      + main.CHARACTER_PORTRAIT_SIZE // 2 + 12)
        portrait_y = (box.y + (box.height - main.CHARACTER_PORTRAIT_SIZE) // 2
                      + main.CHARACTER_PORTRAIT_SIZE // 2 + 10)
        self.assertEqual(tuple(self.game.screen.get_at((portrait_x,
                                                        portrait_y)))[:3],
                         main.character.COLOR)
