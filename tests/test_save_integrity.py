"""Saves that cannot lose a run: atomic writes, a backup copy, honest reads.

User report: "every so often some of my save files are replaced with older save
files." A slot is written IN PLACE on every autosave, in a folder a cloud sync
client is watching, so a write that is interrupted half-way (a crash, a value
that will not serialize) left a truncated file where the run was — and a file
the sync client replaced with a version it still had is a run that rewinds with
no warning. So a slot now keeps the save AND the one before it, the write is
atomic, and the read takes whichever copy was written last (see
save_system._write_slot / _read_slot).

The same report has a second, sneakier cause: the profile pointer. A launch that
could not read ``profiles/current.txt`` fell back to the DEFAULT profile and
then WROTE that fallback down, so the player's newer saves came back as another
profile's older ones (see profiles.activate_saved_profile).
"""

from tests.game_test_case import *


class SaveIntegrityCase(unittest.TestCase):
    """A game whose saves live in a throwaway folder."""

    def setUp(self):
        self._tmp = tempfile.mkdtemp()
        self._old_saves_dir = save_system.SAVES_DIR
        self._old_slot_cache = dict(save_system._slot_cache)
        save_system.SAVES_DIR = os.path.join(self._tmp, "saves")
        save_system._slot_cache.clear()
        self._old_ach_file = achievements.FILE_PATH
        achievements.FILE_PATH = os.path.join(self._tmp, "achievements.json")
        achievements.reset()
        self._old_meta_file = metagame.FILE_PATH
        metagame.FILE_PATH = os.path.join(self._tmp, "metagame.json")
        metagame.reset()
        self._old_collection_file = collection.FILE_PATH
        collection.FILE_PATH = os.path.join(self._tmp, "collection.json")
        collection.reset()
        self.game = main.Game()
        self.game.title_screen = False
        self.game.trials_enabled = False

    def tearDown(self):
        save_system.SAVES_DIR = self._old_saves_dir
        save_system._slot_cache.clear()
        save_system._slot_cache.update(self._old_slot_cache)
        achievements.FILE_PATH = self._old_ach_file
        achievements.reset()
        metagame.FILE_PATH = self._old_meta_file
        metagame.reset()
        collection.FILE_PATH = self._old_collection_file
        collection.reset()
        shutil.rmtree(self._tmp, ignore_errors=True)

    # -- helpers ---------------------------------------------------------
    def _save(self, slot, cash, announce=False):
        self.game.save_slot = slot
        self.game.cash = cash
        return save_system.save_game(self.game, announce=announce)

    def _path(self, slot):
        return save_system._slot_file_path(slot)

    def _backup(self, slot):
        return save_system._slot_backup_path(slot)

    def _write_raw(self, path, text):
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def _fresh_game(self):
        fresh = main.Game()
        fresh.title_screen = False
        fresh.trials_enabled = False
        return fresh


class AtomicWriteTests(SaveIntegrityCase):
    """The write: all of the new save, none of the old one in between."""

    def test_a_save_lands_whole_and_leaves_no_temp_file(self):
        self.assertTrue(self._save(1, 500))

        with open(self._path(1), encoding="utf-8") as f:
            data = json.load(f)
        self.assertEqual(data["cash"], 500)
        self.assertFalse(os.path.exists(self._path(1) + ".tmp"),
                         "the temp file of an atomic write was left behind")

    def test_the_save_before_it_is_kept_as_the_backup(self):
        self._save(1, 500)
        self._save(1, 900)

        self.assertEqual(save_system._read_slot(1)["cash"], 900)
        with open(self._backup(1), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["cash"], 500)

    def test_a_save_is_stamped_with_when_it_was_written(self):
        self._save(1, 500)
        first = save_system._read_slot(1)[save_system.SAVE_STAMP_KEY]
        self._save(1, 900)
        second = save_system._read_slot(1)[save_system.SAVE_STAMP_KEY]

        self.assertGreater(second, first)
        self.assertGreater(save_system._save_stamp(save_system._read_slot(1)), 0)

    def test_a_value_that_will_not_serialize_leaves_the_save_alone(self):
        # The JSON used to be streamed straight into the open file, so a value
        # json cannot write truncated the save before it raised.
        self._save(1, 500)
        with open(self._path(1), encoding="utf-8") as f:
            before = f.read()

        self.game.save_slot = 1
        # A set inside a saved list: not something json can write, and not
        # something the purse's own record needs to understand.
        self.game.run_results = [{1, 2, 3}]
        self.assertFalse(save_system.save_game(self.game, announce=False))

        with open(self._path(1), encoding="utf-8") as f:
            self.assertEqual(f.read(), before)
        self.assertEqual(save_system._read_slot(1)["cash"], 500)

    def test_a_failed_save_says_so(self):
        self._save(1, 500)
        self.game.save_slot = 1
        with mock.patch.object(save_system, "_write_slot", return_value=False):
            self.assertFalse(save_system.save_game(self.game))
        self.assertIn("Could not write slot 1", self.game.shop_message)

    def test_a_game_with_no_slot_writes_nothing(self):
        # It used to fall back to slot 1, overwriting a run the player never
        # asked to replace.
        self._save(1, 500)
        self.game.save_slot = None
        self.game.cash = 123

        self.assertFalse(save_system.save_game(self.game))

        self.assertEqual(save_system._read_slot(1)["cash"], 500)
        self.assertIn("No save slot chosen", self.game.shop_message)

    def test_a_locked_file_is_retried_and_then_written(self):
        # Windows (and the sync client) can hold a file open for a moment.
        real_replace = os.replace
        calls = []

        def flaky(source, target):
            calls.append(target)
            if len(calls) == 1:
                raise PermissionError("held open")
            return real_replace(source, target)

        self._save(1, 500)
        with mock.patch.object(save_system.os, "replace", side_effect=flaky):
            self.assertTrue(self._save(1, 900))

        self.assertGreater(len(calls), 2,
                           "the locked replace was not retried")
        self.assertEqual(save_system._read_slot(1)["cash"], 900)

    def test_a_save_that_cannot_be_written_at_all_says_so(self):
        self._save(1, 500)
        with mock.patch.object(save_system.os, "replace",
                               side_effect=PermissionError("held open")):
            self.assertFalse(self._save(1, 900, announce=True))
        self.assertIn("Could not write slot 1", self.game.shop_message)
        self.assertEqual(save_system._read_slot(1)["cash"], 500,
                         "the save that was there was lost")
        self.assertFalse(os.path.exists(self._path(1) + ".tmp"))


class NewestCopyTests(SaveIntegrityCase):
    """The read: the newest good copy of the slot wins, whatever happened to it."""

    def test_a_reverted_save_file_is_answered_by_the_newer_backup(self):
        # A sync client hands back an OLDER version of save1.txt while the
        # backup still holds the save that came after it.
        self._save(1, 500)
        self._save(1, 900)
        with open(self._backup(1), encoding="utf-8") as f:
            old = json.load(f)
        old["cash"] = 400
        old[save_system.SAVE_STAMP_KEY] = (
            save_system._save_stamp(old) - 60.0)  # written a minute earlier
        self._write_raw(self._path(1), json.dumps(old))

        self.assertEqual(save_system._read_slot(1)["cash"], 500,
                         "the newer backup did not win")

    def test_a_half_written_save_file_is_answered_by_the_backup(self):
        self._save(1, 500)
        self._save(1, 900)
        self._write_raw(self._path(1), '{"cash": 90')  # cut off mid-write

        self.assertEqual(save_system._read_slot(1)["cash"], 500)

        fresh = self._fresh_game()
        self.assertTrue(save_system.load_slot(fresh, 1))
        self.assertEqual(fresh.cash, 500)

    def test_a_save_file_that_vanished_is_answered_by_the_backup(self):
        # The sync client deleted the file but the backup is still there.
        self._save(1, 500)
        self._save(1, 900)
        os.remove(self._path(1))
        save_system._forget_slot(1)

        self.assertTrue(save_system._slot_has_save(1))
        self.assertEqual(save_system._read_slot(1)["cash"], 500)

    def test_the_slot_placeholder_never_stands_in_for_a_backup(self):
        # ensure_saves writes a placeholder into a slot whose save went missing;
        # the backup is what makes that slot occupied, so no placeholder is put
        # there at all.
        self._save(1, 500)
        self._save(1, 900)
        os.remove(self._path(1))
        save_system._forget_slot(1)

        save_system.ensure_saves()

        self.assertFalse(os.path.exists(self._path(1)))
        self.assertEqual(save_system._read_slot(1)["cash"], 500)

    def test_an_old_save_without_a_stamp_never_beats_a_backup(self):
        # Every save from before the stamp existed has none; it must count as
        # the oldest, not as the newest.
        self.assertLess(save_system._save_stamp({}), save_system._save_stamp(
            {save_system.SAVE_STAMP_KEY: 1.0}))

    def test_a_missing_slot_is_still_empty(self):
        save_system.ensure_saves()
        self.assertEqual(save_system._slot_status(1), save_system.SLOT_EMPTY)
        self.assertIsNone(save_system._read_slot(1))


class DamagedSaveTests(SaveIntegrityCase):
    """A file that will not parse is kept, never silently started over."""

    def test_a_damaged_slot_draws_without_crashing(self):
        # The slot box and the confirm panel both have a damaged state (see
        # _draw_slot_box / _draw_slot_confirm); the title screen is drawn every
        # frame, so it must survive one.
        self._save(2, 500)
        save_system.ensure_saves()
        self._write_raw(self._path(1), "not a save at all")
        self.game.title_screen = True

        self.game.draw()
        self.game.slot_confirm_index = 0
        self.game.draw()

    def test_a_damaged_file_makes_the_slot_occupied(self):
        save_system.ensure_saves()
        self._write_raw(self._path(1), "not a save at all")

        self.assertEqual(save_system._slot_status(1), save_system.SLOT_DAMAGED)
        self.assertFalse(save_system._slot_has_save(1),
                         "it holds no run, so it is not a save")

    def test_clicking_a_damaged_slot_does_not_delete_it(self):
        save_system.ensure_saves()
        self._write_raw(self._path(1), "not a save at all")
        self.game.title_screen = True

        save_system.handle_slot_click(self.game, save_system.slot_rect(0).center)

        self.assertEqual(self.game.slot_confirm_index, 0,
                         "a damaged slot must open its panel, not a new game")
        self.assertFalse(self.game.marble_selecting)
        self.assertTrue(os.path.exists(self._path(1)))
        with open(self._path(1), encoding="utf-8") as f:
            self.assertEqual(f.read(), "not a save at all")

    def test_loading_a_damaged_slot_refuses_and_keeps_the_panel_open(self):
        save_system.ensure_saves()
        self._write_raw(self._path(1), "not a save at all")
        self.game.title_screen = True
        self.game.slot_confirm_index = 0
        cash = self.game.cash

        save_system.handle_slot_click(
            self.game, save_system.slot_load_button_rect().center)

        self.assertTrue(self.game.title_screen, "the load did not refuse")
        self.assertEqual(self.game.slot_confirm_index, 0)
        self.assertEqual(self.game.cash, cash, "a fresh game was started over it")
        self.assertIn("damaged", self.game.shop_message)
        self.assertTrue(os.path.exists(self._path(1)))

    def test_a_damaged_save_with_a_good_backup_is_a_save(self):
        self._save(1, 500)
        self._save(1, 900)
        self._write_raw(self._path(1), "not a save at all")

        self.assertEqual(save_system._slot_status(1), save_system.SLOT_SAVED)
        self.assertEqual(save_system._read_slot(1)["cash"], 500)


class WipeTests(SaveIntegrityCase):
    """Wiping a slot wipes the backup too, or the wipe does not stick."""

    def test_wiping_removes_the_backup_as_well(self):
        self._save(1, 500)
        self._save(1, 900)
        self.assertTrue(os.path.exists(self._backup(1)))

        save_system.wipe_slot(self.game, 1)

        self.assertFalse(os.path.exists(self._path(1)))
        self.assertFalse(os.path.exists(self._backup(1)))
        self.assertFalse(save_system._slot_has_save(1))

    def test_starting_a_new_game_removes_the_backup_as_well(self):
        self._save(2, 500)
        self._save(2, 900)

        save_system.begin_new_game_selection(self._fresh_game(), 2)

        self.assertEqual(save_system._slot_status(2), save_system.SLOT_EMPTY)


class SlotCacheTests(SaveIntegrityCase):
    """The per-frame slot reads: cached, but never stale."""

    def test_a_save_is_seen_the_moment_it_is_written(self):
        save_system.ensure_saves()
        self.assertIsNone(save_system._read_slot(1))

        self._save(1, 777)

        self.assertEqual(save_system._read_slot(1)["cash"], 777)

    def test_a_file_changed_behind_the_game_is_seen(self):
        # The player (or the sync client) puts a save in by hand.
        self._save(1, 500)
        self.assertEqual(save_system._read_slot(1)["cash"], 500)
        data = dict(save_system._read_slot(1), cash=1234)
        self._write_raw(self._path(1), json.dumps(data) + "\n")

        self.assertEqual(save_system._read_slot(1)["cash"], 1234)


class ProfilePointerTests(SaveIntegrityCase):
    """The pointer that decides WHOSE saves the slots show."""

    def setUp(self):
        super().setUp()
        self._old_profiles_dir = profiles.PROFILES_DIR
        self._old_last_profile = profiles._last_profile
        self._old_tutorial_file = main.tutorial.FILE_PATH
        profiles._last_profile = None
        profiles.PROFILES_DIR = os.path.join(self._tmp, "profiles")
        os.makedirs(profiles.PROFILES_DIR, exist_ok=True)
        os.makedirs(profiles.profile_dir("Dev"), exist_ok=True)
        os.makedirs(profiles.profile_dir("Other"), exist_ok=True)
        self._write_raw(profiles.current_file(), "Dev")

    def tearDown(self):
        profiles.PROFILES_DIR = self._old_profiles_dir
        profiles._last_profile = self._old_last_profile
        main.tutorial.FILE_PATH = self._old_tutorial_file
        main.tutorial.reset()
        super().tearDown()

    def test_the_pointer_names_the_profile(self):
        self.assertEqual(profiles.current_profile(), "Dev")
        self.assertEqual(profiles._read_pointer(), "Dev")

    def test_a_pointer_that_cannot_be_read_is_not_another_profile(self):
        # A launch that gave up here used to come up on profile_1 — another
        # profile's, older, saves.
        with mock.patch.object(profiles, "_read_pointer", return_value=None), \
             mock.patch.object(profiles, "_last_profile", "Dev"):
            self.assertEqual(profiles.current_profile(), "Dev")

    def test_a_fresh_launch_with_an_unreadable_pointer_creates_no_profile(self):
        # Regression: a transient pointer read failure on a new process used
        # to fall back to the default profile and CREATE profile_1 beside the
        # player's real profiles.
        profiles._last_profile = None
        with mock.patch.object(profiles, "_read_pointer", return_value=None):
            name = profiles.activate_saved_profile()

        self.assertIn(name, ("Dev", "Other"))
        self.assertFalse(os.path.exists(
            profiles.profile_dir(profiles.DEFAULT_PROFILE)),
            "a launch created a stray profile_1")
        self.assertEqual(sorted(profiles.list_profiles()), ["Dev", "Other"])
        self.assertEqual(profiles._read_pointer(), "Dev")
        self.assertEqual(save_system.SAVES_DIR,
                         profiles.profile_saves_dir(name))

    def test_a_launch_gives_the_pointer_more_patient_retries(self):
        profiles._last_profile = None

        def flaky(attempts=3):
            return "Dev" if attempts >= 10 else None

        with mock.patch.object(profiles, "_read_pointer", side_effect=flaky):
            name = profiles.activate_saved_profile()

        self.assertEqual(name, "Dev")
        self.assertFalse(os.path.exists(
            profiles.profile_dir(profiles.DEFAULT_PROFILE)))

    def test_a_pointer_to_a_missing_folder_falls_back_to_an_existing_profile(self):
        self._write_raw(profiles.current_file(), "Gone")
        profiles._last_profile = None
        name = profiles.activate_saved_profile()

        self.assertIn(name, ("Dev", "Other"))
        self.assertFalse(os.path.exists(profiles.profile_dir("Gone")))
        self.assertFalse(os.path.exists(
            profiles.profile_dir(profiles.DEFAULT_PROFILE)))
        self.assertEqual(profiles._read_pointer(), "Gone",
                         "a launch wrote the profile pointer")

    def test_an_unreadable_pointer_prefers_the_most_recently_active_profile(self):
        os.utime(profiles.profile_dir("Dev"), (1_000_000, 1_000_000))
        os.utime(profiles.profile_dir("Other"), (2_000_000, 2_000_000))
        profiles._last_profile = None
        with mock.patch.object(profiles, "_read_pointer", return_value=None):
            self.assertEqual(profiles.current_profile(), "Other")

    def test_the_last_profile_beats_the_default_when_the_folder_is_missing(self):
        os.rmdir(profiles.profile_dir("Dev"))
        profiles._last_profile = "Dev"
        with mock.patch.object(profiles, "_read_pointer", return_value="Dev"):
            os.makedirs(profiles.profile_dir("Dev"))
            self.assertEqual(profiles.current_profile(), "Dev")

    def test_one_profile_folder_is_that_player(self):
        # No pointer at all, but there is exactly one profile: that one is the
        # player, not whatever the default happens to be called.
        os.rmdir(profiles.profile_dir("Other"))
        os.remove(profiles.current_file())

        self.assertEqual(profiles.current_profile(), "Dev")

    def test_a_launch_never_moves_the_pointer(self):
        # activate_saved_profile is main's startup call: it must not write the
        # pointer, so a fallback can never become the player's recorded choice.
        with mock.patch.object(profiles, "current_profile", return_value="Other"):
            profiles.activate_saved_profile()

        self.assertEqual(profiles._read_pointer(), "Dev",
                         "a launch wrote the profile pointer")

    def test_switching_does_move_the_pointer(self):
        profiles.switch_to("Other")
        self.assertEqual(profiles._read_pointer(), "Other")


class QuitKeepsTheNewestTests(SaveIntegrityCase):
    """The paths that save on the way out land the newest state, not an old one."""

    def test_closing_the_window_keeps_the_newest_state_in_the_backup_chain(self):
        self._save(1, 500)
        self.game.save_slot = 1
        self.game.cash = 321
        event = mock.Mock()
        event.type = main.pygame.QUIT
        with mock.patch("main.pygame.mouse.get_pos", return_value=(0, 0)), \
             mock.patch("main.pygame.event.get", return_value=[event]):
            self.game.handle_events()

        self.assertEqual(save_system._read_slot(1)["cash"], 321)
        with open(self._backup(1), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["cash"], 500)

    def test_the_autosave_leaves_the_save_before_it_behind(self):
        self._save(1, 500)
        self.game.save_slot = 1
        self.game.cash = 640
        self.game.autosave_timer = main.AUTOSAVE_INTERVAL

        self.game._tick_autosave(0)

        self.assertEqual(save_system._read_slot(1)["cash"], 640)
        with open(self._backup(1), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["cash"], 500)
