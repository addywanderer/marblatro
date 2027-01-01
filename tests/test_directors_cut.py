"""Director's Cut: after its delay, send every marble to the nearest finish.

User request: "add an unplayable card, 'Director's Cut' (rare): teleports all
marbles to the nearest finish 1 second after starting the roll, where 1 is its
magnitude (nonnegative, positive)."
"""

from tests.game_test_case import *


class DirectorsCutTests(GameTestCase):
    def setUp(self):
        super().setUp()
        self.game.grid.clear()
        self.game.grid[(5, 1)] = main.Block(5, 1, scorer=main.Scorer.START)
        self.game.grid[(5, 9)] = main.Block(5, 9, scorer=main.Scorer.FINISH)
        # Keep the run's base score from clearing the level mid-test.
        self.game.required_score = 10 ** 9

    def _card(self, live=True):
        card = main.CardItem(main.Card.DIRECTORS_CUT,
                             main.Card.PRICES[main.Card.DIRECTORS_CUT])
        self.game.cards = [card]
        if live:
            self._seat_cards()
        return card

    def _start_roll(self, marbles=1):
        self.game.hole_marble = None
        self.game.marbles_owned = [main.MarbleType.VANILLA] * marbles
        self.game.sync_marble_column()
        self.assertTrue(self.game.start_roll())
        return self.game.marbles[0]

    def test_the_catalogue_row(self):
        value = main.Card.DIRECTORS_CUT
        self.assertEqual(main.Card.name(value), "Director's Cut")
        self.assertEqual(main.Card.rarity(value), components.Rarity.RARE)
        self.assertEqual(main.Card.PRICES[value], 42)
        self.assertIn(value, main.Card.ORDER)
        self.assertIn("1 second", main.Card.description(value))

        card = main.CardItem(value, main.Card.PRICES[value])
        self.assertEqual(card.magnitude("seconds"), 1)
        self.assertEqual(
            [slot.key for slot in card.magnitude_slots()], ["seconds"])
        keywords = main.Keyword.of(card)
        self.assertIn(main.Keyword.UNPLAYABLE, keywords)
        self.assertIn(main.Keyword.PERSISTENT, keywords)
        self.assertIn(main.Keyword.POSITIVE, keywords)
        self.assertIn(main.Keyword.NONNEGATIVE, keywords)

        # Nonnegative: a negative copy doubles its delay instead of turning it
        # into -6 seconds.
        negative = main.CardItem(value, main.Card.PRICES[value])
        self.assertTrue(main.negate_item_magnitudes(negative))
        self.assertAlmostEqual(
            main.components.item_magnitude(negative, "seconds"), 2)

    def test_no_teleport_before_its_delay_then_every_marble_lands(self):
        self._card()
        marble = self._start_roll()
        finish = self.game.grid[(5, 9)]
        self.assertFalse(marble.finished)

        self.game._update_directors_cut(0.9)
        self.assertNotEqual(
            (float(marble.position[0]), float(marble.position[1])),
            (finish.rect.centerx, finish.rect.centery))
        self.assertFalse(self.game.directors_cut_fired)

        self.game._update_directors_cut(0.1)
        self.assertTrue(self.game.directors_cut_fired)
        self.assertEqual(
            (float(marble.position[0]), float(marble.position[1])),
            (finish.rect.centerx, finish.rect.centery))
        self.assertIn(finish, marble.collisions_this_tick)

        self.game._handle_block_contacts(self.game.board_blocks())
        self.assertTrue(marble.finished)

    def test_the_delay_is_the_cards_magnitude(self):
        card = self._card()
        card.set_magnitude("seconds", 2)
        marble = self._start_roll()
        finish = self.game.grid[(5, 9)]

        self.game._update_directors_cut(1.5)
        self.assertFalse(self.game.directors_cut_fired)
        self.assertNotEqual(
            (float(marble.position[0]), float(marble.position[1])),
            (finish.rect.centerx, finish.rect.centery))

        self.game._update_directors_cut(0.5)
        self.assertTrue(self.game.directors_cut_fired)

    def test_the_frame_update_runs_the_delay_and_finishes_the_marble(self):
        self._card()
        marble = self._start_roll()
        self.game.directors_cut_timer = 1.0 - main.DT / 2
        with mock.patch.object(marble.physics, "update"):
            self.game.update()
        self.assertTrue(self.game.directors_cut_fired)
        self.assertTrue(marble.finished)

    def test_each_marble_goes_to_its_nearest_finish(self):
        self._card()
        first = self._start_roll()
        self.game.grid.pop((5, 9), None)
        near_a = main.Block(1, 1, scorer=main.Scorer.FINISH)
        near_b = main.Block(9, 9, scorer=main.Scorer.FINISH)
        self.game.grid[(1, 1)] = near_a
        self.game.grid[(9, 9)] = near_b
        second = self._add_marble((near_b.rect.centerx, near_b.rect.centery))
        first.position = np.array(
            [near_a.rect.centerx + 5.0, near_a.rect.centery], dtype=float)

        self.game._update_directors_cut(1.0)

        self.assertEqual(
            (float(first.position[0]), float(first.position[1])),
            (near_a.rect.centerx, near_a.rect.centery))
        self.assertEqual(
            (float(second.position[0]), float(second.position[1])),
            (near_b.rect.centerx, near_b.rect.centery))
        self.assertIn(near_a, first.collisions_this_tick)
        self.assertIn(near_b, second.collisions_this_tick)

    def test_the_rolls_timer_restarts_on_the_next_roll(self):
        self._card()
        self.game.grid[(9, 5)] = main.Enemy(9, 5)
        self.game.level_enemies_required = 1
        first = self._start_roll(marbles=2)
        finish = self.game.grid[(5, 9)]

        self.game._update_directors_cut(1.0)
        self.assertTrue(self.game.directors_cut_fired)
        self.game._handle_block_contacts(self.game.board_blocks())
        self.assertTrue(first.finished)
        self.assertFalse(self.game.run_complete)

        self.assertTrue(self.game.start_roll())
        marble = self.game.marbles[0]
        self.assertEqual(self.game.directors_cut_timer, 0.0)
        self.assertFalse(self.game.directors_cut_fired)
        self.game._update_directors_cut(0.9)
        self.assertFalse(self.game.directors_cut_fired)
        self.assertNotEqual(
            (float(marble.position[0]), float(marble.position[1])),
            (finish.rect.centerx, finish.rect.centery))

    def test_a_card_off_the_board_does_nothing(self):
        self._card(live=False)
        marble = self._start_roll()
        finish = self.game.grid[(5, 9)]
        start = (float(marble.position[0]), float(marble.position[1]))

        self.game._update_directors_cut(2.0)

        self.assertFalse(self.game.directors_cut_fired)
        self.assertEqual(
            (float(marble.position[0]), float(marble.position[1])), start)
        self.assertNotIn(finish, marble.collisions_this_tick)
