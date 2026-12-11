"""A kept spot: the inventory square of an item whose block stands on the board.

User report: "when only one board unit is empty, I can't place items there, but I
can place blocks there." A placed block keeps its item's square (user request:
"when a block is placed on the board, make its spot in the inventory still
occupied with the block"), and nothing is drawn on that square — the item is
standing as its block, somewhere else — so it LOOKS like an empty board unit
while nothing could be laid on it. Building a block there worked, and that was
the whole inconsistency: the board was refusing a square the player could see.

A kept spot is now the LAST claim automatic seating honours and no obstacle to a
deliberate one, which is what these tests pin: the square takes what the player
puts on it, and the block's item trades its spot for the square that was left.
"""

from tests.game_test_case import *  # noqa: F401,F403


class KeptSpotCase(GameTestCase):
    """A full little board whose one empty-looking square is a kept spot."""

    def setUp(self):
        super().setUp()
        self.game.unlocked_cells = {(11 + step, 5) for step in range(7)}
        self.game.grid.clear()
        self.game.shop.items.clear()
        self.game.ensure_board_cells()

    def _free_cells(self):
        occupied = {self.game.item_cell(item)
                    for item in self.game.owned_items()
                    if self.game.item_cell(item) is not None}
        return sorted(self.game.unlocked_cells - occupied - set(self.game.grid))

    def _block_item(self, cell, name="Test Block"):
        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.CHIPS_ADD, 5, 10, name)
        self.game.toolbox.add(item)
        self.game.set_item_cell(item, cell)
        self.game.ensure_board_cells()
        return item

    def _build(self, item, cell):
        self.game._toggle_item_selection(item)
        self.assertTrue(self.game._place_block_at(*cell), (cell, item))
        self.game._clear_toolbox_selection()

    def _fill_the_rest(self, home):
        """Put an item on every empty square but ``home``, the kept spot.

        The fillers are COMPONENTS: an item, not a block, so they lie on their
        square and the tests can move them around without building anything.
        """
        step = 0
        while True:
            free = [cell for cell in self._free_cells() if cell != home]
            if not free:
                break
            step += 1
            filler = main.Component.effect_component(main.Effect.BOUNCY)
            self.game.toolbox.add(filler)
            self.game.set_item_cell(filler, free[0])
            self.game.ensure_board_cells()

    def _one_kept_spot_left(self):
        """Build a block so its item's spot is the only empty-looking square."""
        item = self._block_item((17, 5))
        home = self.game.item_cell(item)
        elsewhere = [cell for cell in self._free_cells() if cell != home]
        self._build(item, elsewhere[0])
        self._fill_the_rest(home)
        self.assertEqual(self.game._item_home(item), home)
        self.assertEqual(self._free_cells(), [home])
        return item, home

    def _board_item(self, exclude=()):
        """A non-block item lying on the board right now.

        A BLOCK item would be built into a block by a click rather than moved
        (see _place_block_at), so the moving tests need an item that only ever
        moves.
        """
        for item in self.game.owned_items():
            if item in exclude or self.game.item_cell(item) is None:
                continue
            if getattr(item, "placed_cell", None) is not None:
                continue
            if getattr(item, "kind", None) == "block":
                continue
            return item
        return None


class TheEmptySquareIsUsableTests(KeptSpotCase):
    """The reported bug: the last empty-looking square took a block, not an item."""

    def test_the_last_empty_square_is_a_kept_spot(self):
        # The premise of the report, made explicit: the square the player sees as
        # empty is the spot a placed block's item keeps.
        item, home = self._one_kept_spot_left()

        self.assertIsNone(self.game.item_at_cell(home),
                          "nothing is drawn on a kept spot")
        self.assertIsNotNone(self.game._home_owner(home))

    def test_an_item_moves_onto_the_kept_spot(self):
        # User report: "when only one board unit is empty, I can't place items
        # there". It can now: the player put it there, so it stays there.
        item, home = self._one_kept_spot_left()
        other = self._board_item(exclude=(item,))

        self.game._toggle_item_selection(other)
        self.assertTrue(self.game._place_block_at(*home))

        self.assertEqual(self.game.item_cell(other), home)
        self.assertIn("Moved", self.game.shop_message)

    def test_the_block_item_trades_its_spot_for_the_one_left_behind(self):
        # Nothing is lost by the trade: the placed block's item comes back to the
        # square the moved item vacated when its block is taken up.
        item, home = self._one_kept_spot_left()
        other = self._board_item(exclude=(item,))
        was = self.game.item_cell(other)

        self.assertTrue(self.game._move_item_to(other, *home))

        self.assertEqual(self.game.item_cell(other), home)
        self.assertEqual(self.game._item_home(item), was)

    def test_a_block_built_on_the_kept_spot_gives_it_up(self):
        # The gesture that always worked: a block goes down on the spot. It must
        # not leave two things keeping one square.
        item, home = self._one_kept_spot_left()
        second = self._block_item(None, "Second Block")

        self._build(second, home)

        self.assertIn(home, self.game.grid)
        self.assertIsNone(self.game._item_home(item))

    def test_a_gained_item_is_seated_on_the_kept_spot(self):
        # Gaining an item used to leave it waiting in the stash while the board
        # showed an empty square it would not take.
        item, home = self._one_kept_spot_left()
        gained = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                                main.Scorer.CHIPS_ADD, 5, 10, "Gained")
        self.game.toolbox.add(gained)

        self.assertEqual(self.game.item_cell(gained), home)
        self.assertNotIn(gained, self.game.toolbox.stash)
        self.assertIsNone(self.game._item_home(item), "the spot must be given up")

    def test_the_drawn_hand_reaches_the_kept_spot(self):
        # The same for a hand dealt from the deck: an item waiting for a square
        # takes the empty-looking one rather than staying in the deck. The first
        # item dealt is the one that needs the square, so it is the one that must
        # be standing there.
        item, home = self._one_kept_spot_left()
        waiting = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                                 main.Scorer.CHIPS_ADD, 5, 10, "Waiting")
        self.game.toolbox.add(waiting)
        self.game.set_item_cell(waiting, None)      # in the deck, to be drawn

        # The draw's own randomness is patched out: the hand is dealt in deck
        # order, so this test neither depends on the seed nor moves the global
        # one the rest of the suite shares.
        with mock.patch("main.random.sample",
                        side_effect=lambda pool, count: list(pool)[:count]):
            drawn = self.game.draw_deck_hand()

        self.assertTrue(drawn)
        self.assertEqual(self.game.item_cell(drawn[0]), home)


class KeptSpotsAreStillPreferredTests(KeptSpotCase):
    """A kept spot is a fallback, not a free-for-all: real squares come first."""

    def test_a_free_square_wins_over_a_kept_spot(self):
        item, home = self._one_kept_spot_left()
        real = (11, 6)
        self.game.unlocked_cells.add(real)          # a genuinely empty square
        self.game.ensure_board_cells()

        self.assertEqual(self.game._first_free_cell(), real)
        self.assertEqual(self.game._home_owner(home), item,
                         "a real square is no reason to give the spot up")

    def test_a_kept_spot_is_taken_only_when_nothing_else_is_left(self):
        item, home = self._one_kept_spot_left()

        self.assertEqual(self.game._first_free_cell(), home)
        self.assertIsNone(self.game._home_owner(home))

    def test_a_blocks_square_is_never_handed_out(self):
        # The seating fallback may take a kept spot, never a square a block
        # stands on.
        self._one_kept_spot_left()
        claimed = set(self.game.unlocked_cells) - set(self.game.grid)

        seat = self.game._free_seat(claimed)

        self.assertNotIn(seat, self.game.grid)


class SeatAsideTests(KeptSpotCase):
    """Being moved off a square resolves into a kept spot when there is no other."""

    def test_a_displaced_item_lands_on_a_kept_spot(self):
        item, home = self._one_kept_spot_left()
        other = self._board_item(exclude=(item,))
        cell = self.game.item_cell(other)

        self.assertTrue(self.game._seat_aside(other, cell))

        self.assertEqual(self.game.item_cell(other), home)
        self.assertIsNone(self.game._item_home(item))

    def test_an_item_is_never_made_to_vanish(self):
        # Whatever happens, the item stays owned and on a square the player can
        # click — a kept spot included.
        item, home = self._one_kept_spot_left()
        other = self._board_item(exclude=(item,))

        self.assertTrue(self.game._seat_aside(other, self.game.item_cell(other)))

        self.assertTrue(self.game.owns_item(other))
        self.assertIsNotNone(self.game.item_cell(other))
        self.assertNotIn(other, self.game.deck_items())
