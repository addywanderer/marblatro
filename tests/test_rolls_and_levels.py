"""A LEVEL is what one Y press ends; a ROLL is one marble rolled.

User request: "Define a 'level' to be separated by when the player presses y.
There is one trial per level, for example. Define a 'roll' to be separated by
each marble rolled. When a new, different marble is rolled, that counts as a
separation between a previous roll and a new one. Instead of blocks not resetting
each LEVEL as is currently implemented, do not reset blocks each ROLL. Reset
everything on the board, excluding the start and finish blocks, each level.
Between each roll, discard all items except for blocks and draw new ones equal to
hand size. After each level, discard all items INCLUDING blocks and draw new ones
equal to hand size."

So the game has two nested boundaries, and each one re-deals the hand
differently:

* a ROLL — one marble (Game.start_roll / _end_roll) — keeps the BUILD exactly as
  the roll left it (spent triggers spent, foes damaged) and re-deals the hand's
  non-blocks (Game._cycle_hand_between_rolls);
* a LEVEL — one trial, any number of rolls, ended by Y — clears the board but for
  the START and FINISH blocks, puts every item INCLUDING the blocks back in the
  deck and deals a fresh hand (Game._cycle_deck, from _continue_run).

These tests drive the real doors: T for a roll, the roll coming home for its end,
and Y for the level boundary. A level's FIRST roll lays the level out and refills
every block's triggers (see reset_run), so the tests that care about the state a
roll leaves behind take a setup roll first — that is the level's opening, and
everything after it is a roll's business.
"""

from tests.game_test_case import *  # noqa: F401,F403


class BoundaryCase(GameTestCase):
    """A live level with a Start block, a Finish block and one foe to clear."""

    def setUp(self):
        super().setUp()
        self.game.grid[(5, 1)] = main.Block(5, 1, scorer=main.Scorer.START)
        self.game.grid[(5, 9)] = main.Block(5, 9, scorer=main.Scorer.FINISH)
        enemy = main.Enemy(9, 5)
        self.game.grid[(9, 5)] = enemy
        self.enemy = enemy
        self.game.level_enemies_required = 1
        # These tests play more than one ROLL of a level, and a level's SCORE now
        # clears it (see Game.score_beats_target): a run's base pair alone would
        # end the level on its opening roll, so the target is put out of reach.
        # The enemy above keeps the HP it was built with — only the CLEAR check
        # reads this number.
        self.game.required_score = 10 ** 9
        self._seat(main.MarbleType.VANILLA, main.MarbleType.EIGHT_BALL,
                   main.MarbleType.PING_PONG)

    def _seat(self, *types):
        """Fill the column with these marbles, BOTTOM FIRST (slot 0 is loaded)."""
        self.game.marbles_owned = list(types)
        self.game.hole_marble = None
        self.game.sync_marble_column()

    def _roll(self):
        """Roll the way the game asks for it: the bottom marble, then T."""
        self.assertTrue(self.game.start_roll())

    def _finish_roll(self):
        """The roll in flight comes home: every marble finished."""
        for marble in self.game.marbles:
            marble.finished = True
        self.game._handle_block_contacts([])

    def _open_level(self):
        """The level's FIRST roll: it lays the level out and refills triggers."""
        self._roll()
        self._finish_roll()
        self.assertTrue(self.game.run_started)
        self.assertFalse(self.game.run_complete)

    def _own(self, count=12):
        """Own ``count`` spare components, so a draw has a deck to deal."""
        items = []
        for _ in range(count):
            item = main.Component.effect_component(main.Effect.BOUNCY)
            self.game.toolbox.add(item)
            items.append(item)
        self.game.ensure_board_cells()
        return items

    def _block_item(self):
        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.CHIPS_ADD, 10, 20, "Wall")
        self.game.toolbox.add(item)
        self.game.ensure_board_cells()
        return item

    def _place(self, item, cell):
        """Build ``item`` on ``cell`` and return the BLOCK that stands there."""
        self.game._equip_block(item)
        self.assertTrue(self.game._place_block_at(*cell))
        return self.game.grid[cell]

    def _end_level(self):
        """Y: give up on the level and continue past it."""
        self.assertTrue(self.game._give_up_level())
        self.assertTrue(self.game.awaiting_after_run)
        self.game._continue_run()


class RollBoundaryTests(BoundaryCase):
    """What a ROLL separates: one marble, and a fresh hand — nothing more."""

    def test_a_roll_is_one_marble_and_a_level_is_the_y_press(self):
        self._roll()
        self._finish_roll()
        level = self.game.level_number
        trial = self.game.current_trial
        self.assertEqual(len(self.game.roll_marbles_spent), 1)
        self.assertIsNotNone(level)

        self._roll()
        self._finish_roll()

        # A NEW, different marble was rolled — that is the next ROLL, and the
        # level it belongs to is unchanged, trial and all.
        self.assertEqual(len(self.game.roll_marbles_spent), 2)
        self.assertEqual(self.game.level_number, level)
        self.assertEqual(self.game.current_trial, trial)
        self.assertFalse(self.game.run_active)
        self.assertFalse(self.game.run_complete)

        # ...and Y is what ends the LEVEL.
        self._end_level()
        self.assertNotEqual(self.game.level_number, level)

    def test_the_build_stands_between_rolls_with_its_triggers_still_spent(self):
        self._own(6)
        self._open_level()
        wall = self._place(self._block_item(), (7, 7))
        wall.triggers_left = 0          # the level's first roll spent its trigger

        self._roll()
        self._finish_roll()

        # The block is the same block, standing where it stood...
        self.assertIs(self.game.grid[(7, 7)], wall)
        # ...and nothing about it was handed back: a roll is not a level, so its
        # spent trigger stays spent (user request: "do not reset blocks each
        # ROLL").
        self.assertEqual(self.game.grid[(7, 7)].triggers_left, 0)

    def test_an_enemys_damage_is_kept_between_rolls(self):
        self._open_level()
        self.enemy.hp = 25

        self._roll()
        self._finish_roll()

        self.assertEqual(self.enemy.hp, 25)
        self.assertIs(self.game.grid[(9, 5)], self.enemy)

    def test_the_hand_is_re_dealt_between_rolls(self):
        self._own(14)
        self._open_level()
        before = [item for item in self.game.hand_items()
                  if not self.game._stays_out_of_the_deck(item)]

        self._roll()
        self._finish_roll()

        # A full hand of the player's hand size, drawn from the deck.
        drawn = self.game.drawn_items()
        self.assertEqual(len(drawn), self.game.hand_size)
        # The last hand's non-blocks went back into the DECK rather than being
        # destroyed: the player still owns every item they owned before.
        for item in before:
            self.assertTrue(self.game.owns_item(item))
        # Nothing is in two places at once.
        self.assertEqual(
            len(drawn) + len(self.game.deck_items()),
            len([item for item in self.game.owned_items()
                 if not self.game._stays_out_of_the_deck(item)]))

    def test_the_roll_boundary_keeps_the_blocks_and_takes_the_rest(self):
        self._own(10)
        self._open_level()
        item = self._block_item()
        wall = self._place(item, (7, 7))
        card = main.CardItem(main.Card.JOKER, main.Card.PRICES[main.Card.JOKER])
        self.game._adopt_card(card)
        tool = main.ToolItem(main.Tool.SHOVEL, 0)
        self.game.toolbox.add(tool)
        self.game.ensure_board_cells()
        self.assertIsNotNone(self.game.item_cell(card))
        self.assertIsNotNone(self.game.item_cell(tool))

        # The re-draw is held back so the DISCARD itself is what is being read:
        # a fresh hand could deal the same item straight back, and then the board
        # would say nothing about where it had been.
        with mock.patch.object(self.game, "draw_deck_hand", return_value=[]):
            self._roll()
            self._finish_roll()

            # The block and its ITEM both stayed on their square...
            self.assertIs(self.game.grid[(7, 7)], wall)
            self.assertEqual(self.game.item_cell(item), (7, 7))
            # ...and so did the CARD: every card is persistent now (user request:
            # "make all cards with the unplayable keyword also have the persistent
            # keyword"), so a roll leaves the card standing where the hand dealt
            # it, exactly as it leaves the build.
            self.assertIsNotNone(self.game.item_cell(card))
            self.assertNotIn(card, self.game.deck_items())
            # ...while the tool was put back in the deck (user request: "Between
            # each roll, discard all items except for blocks").
            self.assertTrue(self.game.owns_item(tool))
            self.assertIsNone(self.game.item_cell(tool))
            self.assertIn(tool, self.game.deck_items())


    def test_a_roll_boundary_neither_duplicates_nor_loses_an_item(self):
        self._own(12)
        self._open_level()
        owned = {id(item) for item in self.game.owned_items()}

        self._roll()
        self._finish_roll()

        # Re-dealing the hand is a MOVE, not a copy: the same items are owned, on
        # one square each, and the draw is the hand size it was before.
        self.assertEqual({id(item) for item in self.game.owned_items()}, owned)
        self.assertEqual(len(self.game.drawn_items()), self.game.hand_size)
        cells = [self.game.item_cell(item) for item in self.game.hand_items()]
        self.assertEqual(len(cells), len(set(cells)))


class LevelBoundaryTests(BoundaryCase):
    """What a LEVEL separates: the whole board but the role blocks."""

    def test_the_level_end_clears_the_board_but_for_the_role_blocks(self):
        self._own(10)
        item = self._block_item()
        self._place(item, (7, 7))

        # The re-draw is held back so what is read is the SWEEP: a fresh hand
        # could deal the wall's item straight back, and then the deck would say
        # nothing about where it had been.
        with mock.patch.object(self.game, "draw_deck_hand", return_value=[]):
            self._end_level()

            # Everything but START and FINISH is off the board (user request:
            # "Reset everything on the board, excluding the start and finish
            # blocks, each level").
            self.assertNotIn((7, 7), self.game.grid)
            self.assertEqual(self.game.grid[(5, 1)].scorer, main.Scorer.START)
            self.assertEqual(self.game.grid[(5, 9)].scorer, main.Scorer.FINISH)
            standing = [block for block in self.game.board_blocks()
                        if not getattr(block, "is_level_prop", False)
                        and not main.Scorer.is_enemy(block.scorer)]
            self.assertEqual(sorted(block.scorer for block in standing),
                             sorted([main.Scorer.START, main.Scorer.FINISH]))
            # The block was DISCARDED, not destroyed: its item is in the deck.
            self.assertTrue(self.game.owns_item(item))
            self.assertIn(item, self.game.deck_items())

    def test_the_level_end_draws_a_fresh_hand_including_the_blocks(self):
        # "After each level, discard all items INCLUDING blocks and draw new
        # ones equal to hand size": a block item is dealt like any other, so the
        # wall the player built can come straight back as something to build.
        item = self._block_item()
        for other in list(self.game.owned_items()):
            if other is not item and not self.game._stays_out_of_the_deck(other):
                self.game.toolbox.remove(other)
        self._place(item, (7, 7))

        self._end_level()

        drawn = self.game.drawn_items()
        self.assertIn(item, drawn)
        self.assertIsNotNone(self.game.item_cell(item))
        self.assertEqual(len(self.game.deck_items()), 0)

    def test_a_level_plays_one_trial_however_many_rolls_it_takes(self):
        self._open_level()
        trial = self.game.current_trial
        level = self.game.level_number

        self._roll()
        self._finish_roll()

        # "There is one trial per level": a second roll does not draw another.
        self.assertEqual(self.game.current_trial, trial)
        self.assertEqual(self.game.level_number, level)

    def test_a_new_level_hands_the_build_back_fresh(self):
        self._own(10)
        self._open_level()
        item = self._block_item()
        wall = self._place(item, (7, 7))
        wall.triggers_left = 0

        self._end_level()

        # The level reset handed every block back, so a block the player REBUILDS
        # from that item starts the new level with its triggers (see reset_run) —
        # spending them is a ROLL's business, not the build's.
        rebuilt = self._place(item, (7, 7))
        self._roll()
        self.assertEqual(rebuilt.triggers_left,
                         self.game._trigger_limit(rebuilt))

    def test_the_next_level_puts_its_cast_back_at_full_health(self):
        self._open_level()
        self.enemy.hp = 3

        self._end_level()

        # The damaged foe was the finished level's: the next level lays out its
        # own cast at full health (see _begin_level / _place_level_enemies).
        for block in self.game.board_blocks():
            if main.Scorer.is_enemy(getattr(block, "scorer", None)):
                self.assertEqual(block.hp, block.max_hp)
