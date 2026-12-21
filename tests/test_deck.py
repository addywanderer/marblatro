"""The DECK: every item the player owns, and the hand drawn from it.

The board shows a HAND of the player's hand size (`Game.hand_size`, HAND_SIZE at
the start) drawn from the deck (user
request: "create a deck ... when a new run begins, draw 4 random cards from the
deck onto the board, along with the shop's offers"), so what the player owns is
split in two: the items lying on board squares, and the deck behind them. These
tests cover the split, the draw at the end of a committed run, buying into the
deck, and the DECK button that shows the whole thing.
"""

from tests.game_test_case import *  # noqa: F401,F403


class DeckTests(GameTestCase):
    """The deck, the hand, and the draw between runs."""

    def _component(self, shape=main.Shape.PIPE):
        return main.Component.shape_component(shape)

    def _own(self, count=6):
        """Own ``count`` items (they join the hand through Toolbox.add)."""
        items = [self._component()]
        for _ in range(count - 1):
            items.append(main.Component.effect_component(main.Effect.BOUNCY))
        for item in items:
            self.game.toolbox.add(item)
        return items

    def _start_block_item(self):
        return next(item for item in self.game.owned_items()
                    if getattr(item, "scorer", None) == main.Scorer.START)

    def test_a_new_game_draws_a_full_hand(self):
        # User request: "make sure the player always draws 4 items, besides the
        # start and finish" (six a run now — see HAND_SIZE). A brand-new
        # game used to keep the four tools on the squares they were built on,
        # which left the deck empty and dealt a hand of nothing: the tools go
        # into the deck first now, and the opening hand is a real draw. A new
        # game only OWNS four items, so that is the whole hand.
        main.save_system.start_new_game_in_slot(self.game, 5)

        drawn = self.game.drawn_items()
        # The run's SUPPLY is handed over AFTER the opening draw (see
        # _place_ball_pack / Game._reset_board_to_start), so the ball pack is on
        # the board without being one of the items the hand drew.
        supply = [item for item in self.game.hand_items()
                  if getattr(item, "pack_type", None) == "ball"]
        self.assertEqual(len(supply), 1)
        self.assertNotIn(supply[0], drawn)
        playable = [item for item in self.game.owned_items()
                    if not self.game._stays_out_of_the_deck(item)
                    and getattr(item, "pack_type", None) != "ball"]
        self.assertEqual(len(drawn), min(main.HAND_SIZE, len(playable)))
        self.assertEqual(len([item for item in drawn
                              if self.game.item_cell(item) is not None]),
                         len(drawn))
        # The START and FINISH blocks are on the board AND not part of the draw.
        roles = [item for item in self.game.hand_items()
                 if getattr(item, "scorer", None) in (main.Scorer.START,
                                                     main.Scorer.FINISH)]
        self.assertEqual(len(roles), 2)
        self.assertFalse([item for item in drawn
                          if getattr(item, "scorer", None) in (main.Scorer.START,
                                                               main.Scorer.FINISH)])

    def test_every_run_opens_with_a_full_hand(self):
        # The end-of-run cycle hands everything back and deals a fresh hand of
        # HAND_SIZE: what the player owns is split into exactly that many
        # items on the board and the rest waiting in the deck.
        self._own(12)
        playable = [item for item in self.game.owned_items()
                    if not self.game._stays_out_of_the_deck(item)]

        self.game._cycle_deck()

        self.assertEqual(len(self.game.drawn_items()), main.HAND_SIZE)
        self.assertEqual(len(self.game.deck_items()),
                         len(playable) - main.HAND_SIZE)

    def test_a_new_game_has_the_two_role_blocks_on_the_board_and_an_empty_deck(self):
        # The Start and Finish blocks are what a run is built around, so they are
        # never dealt: they live on the board, outside the deck (user request).
        self.game.ensure_board_cells()
        scorers = sorted(
            item.scorer for item in self.game.hand_items()
            if getattr(item, "kind", None) == "block"
            and item.scorer in (main.Scorer.START, main.Scorer.FINISH))
        self.assertEqual(scorers, sorted([main.Scorer.START, main.Scorer.FINISH]))
        self.assertEqual(self.game.deck_items(), [])

    def test_buying_a_shop_item_unlocks_it_in_place_and_deletes_the_offer(self):
        self._stock_shelf(2, 1)  # a pack is on sale
        # "Buying anything in the shop unlocks it and deletes the locked shop
        # item ... it should become unlocked, stay in the same place on the board
        # as where it was bought, and no locked ... shop item should exist
        # anymore" (user request). A structure needs no buying (it is free), so
        # the thing on sale here is a PACK.
        self.game.cash = 100000
        self.game.ensure_board_cells()   # the offers are laid out on the board
        offer = next(o for o in self.game.shop.items
                     if getattr(o, "kind", None) == "pack")
        home = self.game.item_cell(offer)
        self.assertIsNotNone(home)

        self.game._buy_shop_item(offer)

        # The very tile the player clicked is now theirs: same square, unlocked.
        self.assertTrue(self.game.owns_item(offer))
        self.assertEqual(self.game.item_cell(offer), home)
        self.assertIn(offer, self.game.hand_items())
        # ...and no locked copy of it is left anywhere.
        self.assertNotIn(offer, self.game.shop.items)
        self.assertIsNone(self.game.shop.offer_at_cell(home))

        # A second, separate offer of the same kind is a second item, with a
        # square of its own.
        second = self.game.shop._roll_pack(offer.pack_type, main.Pack.SIZE_ORDER[0])
        self.game.shop.items = [second]
        self.game._buy_shop_item(second)
        self.assertTrue(self.game.owns_item(second))
        self.assertIsNot(second, offer)
        self.assertNotEqual(self.game.item_cell(second), home)

    def test_the_start_and_finish_blocks_stay_out_of_the_deck(self):
        # Even when everything else is in the deck, the role blocks are on the
        # board: a run can always begin. The TOOLS are items like any other (user
        # request: "shovel, flashlight, screwdriver, hammer all count as items"),
        # so they go into the deck with everything else.
        self._own(6)
        for item in list(self.game.owned_items()):
            if self.game._stays_out_of_the_deck(item):
                continue
            self.game._to_deck(item)

        stuck = [item for item in self.game.hand_items()
                 if self.game._stays_out_of_the_deck(item)]
        self.assertEqual(len(stuck), 2)   # the 2 role blocks
        self.assertEqual(len(self.game.deck_items()), 10)   # 6 owned + 4 tools

    def test_the_end_of_a_run_puts_the_hand_away_and_draws_a_full_hand(self):
        # "After all marbles reach the finish, discard all items that are not
        # blocks and draw new items equal to the player's hand size." The four
        # TOOLS are non-blocks, so they go back in too, and the draw may deal one
        # of them again.
        items = self._own(8)
        self.game.cash = 100000
        owned = len(self.game.owned_items())

        self.game._cycle_deck()

        self.assertEqual(len(self.game.owned_items()), owned)   # nothing lost
        hand = self.game.hand_items()
        # + the two role blocks, which never leave the board.
        self.assertEqual(len(hand), main.HAND_SIZE + 2)
        roles = [item for item in hand
                 if getattr(item, "scorer", None) in (main.Scorer.START,
                                                      main.Scorer.FINISH)]
        self.assertEqual(len(roles), 2)
        drawn = [item for item in hand if item not in roles]
        self.assertEqual(len(drawn), main.HAND_SIZE)
        self.assertEqual(sorted(self.game.drawn_items(), key=id),
                         sorted(drawn, key=id))
        # Every drawn item had a board square dealt to it, and the rest waited.
        for item in drawn:
            self.assertIn(item, items + [i for i in self.game.owned_items()
                                         if getattr(i, "kind", None) == "tool"])
            self.assertIsNotNone(self.game.item_cell(item))
        self.assertEqual(len(self.game.deck_items()),
                         owned - 2 - main.HAND_SIZE)
        # No two items share a square.
        cells = [self.game.item_cell(item) for item in hand]
        self.assertEqual(len(cells), len(set(cells)))

    def test_a_placed_block_stays_standing_between_rolls(self):
        # User request: "Between each roll, discard all items except for blocks
        # and draw new ones equal to hand size." A roll is one marble, so what
        # separates two rolls is the HAND: a wall the player put down stays
        # exactly where they put it — with the triggers the roll spent, not
        # refilled — while only the hand's non-blocks are put away.
        self.game.cash = 100000
        self._own(4)
        start = self._start_block_item()
        self.game._equip_block(start)
        self.game._place_block_at(3, 3)
        wall = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.CHIPS_ADD, 10, 20, "B")
        self.game.toolbox.add(wall)
        self.game._equip_block(wall)
        self.game._place_block_at(5, 5)
        placed_wall = self.game.grid[(5, 5)]
        placed_wall.triggers_left = 0

        self.game._cycle_hand_between_rolls()

        # Both blocks are still standing on the squares they were built on...
        self.assertEqual(self.game.grid[(3, 3)].scorer, main.Scorer.START)
        self.assertIs(self.game.grid[(5, 5)], placed_wall)
        # ...with the trigger the roll spent still spent: a roll is not a level,
        # so nothing about the build is reset here.
        self.assertEqual(self.game.grid[(5, 5)].triggers_left, 0)
        # The block's ITEM still stands for that block: it is not in the deck and
        # it is not a second copy in the hand.
        self.assertEqual(self.game.item_cell(wall), (5, 5))
        self.assertNotIn(wall, self.game.deck_items())
        self.assertNotIn(wall, self.game.drawn_items())

    def test_the_level_end_clears_the_board_but_for_the_role_blocks(self):
        # User request: "Reset everything on the board, excluding the start and
        # finish blocks, each level" and "After each level, discard all items
        # INCLUDING blocks and draw new ones equal to hand size". Y ends a level,
        # so the level's door takes the BUILD with it: the wall comes off the
        # board and its item goes back into the deck, while the Start block stays
        # where the player put it and a fresh hand is dealt.
        self.game.cash = 100000
        self._own(8)
        start = self._start_block_item()
        self.game._equip_block(start)
        self.game._place_block_at(3, 3)
        wall = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.CHIPS_ADD, 10, 20, "B")
        self.game.toolbox.add(wall)
        self.game._equip_block(wall)
        self.game._place_block_at(5, 5)
        self.assertIn((5, 5), self.game.grid)

        # The draw is stubbed out so the deck can be read: a real deal may hand
        # the wall's item straight back, which says nothing about the sweep (see
        # test_the_run_end_draws_the_players_hand_size for the draw itself).
        with mock.patch.object(main.Game, "draw_deck_hand", autospec=True,
                               return_value=[]):
            self.game._cycle_deck()

        # The build is gone; only the role blocks are left standing.
        self.assertNotIn((5, 5), self.game.grid)
        self.assertEqual(self.game.grid[(3, 3)].scorer, main.Scorer.START)
        self.assertTrue(all(block.scorer in (main.Scorer.START, main.Scorer.FINISH)
                            for block in self.game.board_blocks()))
        # ...and the block's ITEM is still the player's: it went into the DECK,
        # where a later draw can deal it again (nothing is destroyed).
        self.assertTrue(self.game.owns_item(wall))
        self.assertIsNone(self.game.item_cell(wall))
        self.assertIn(wall, self.game.deck_items())

    def test_the_roll_end_discards_the_hands_non_blocks_into_the_deck(self):
        # User request: "Between each roll, discard all items except for blocks
        # and draw new ones equal to hand size." The actions, tools and parts the
        # hand was holding are put away — back into the DECK, where the next draw
        # can deal them again, not destroyed. A CARD is not: it is PERSISTENT now
        # (user request: "make all cards with the unplayable keyword also have
        # the persistent keyword"), so it stands where the hand dealt it.
        hand_card = main.CardItem(main.Card.JOKER, main.Card.PRICES[main.Card.JOKER])
        self.game._adopt_card(hand_card)
        hand_tool = main.ToolItem(main.Tool.SHOVEL, 0)
        self.game.toolbox.add(hand_tool)
        parts = self._own(2)
        self.game.ensure_board_cells()
        self.game._equip_block(self._start_block_item())
        self.game._place_block_at(3, 3)

        card_cell = self.game.item_cell(hand_card)
        moved = self.game._return_hand_cards_to_deck()

        for item in (hand_tool,) + tuple(parts):
            with self.subTest(item=self.game._item_name(item)):
                self.assertTrue(self.game.owns_item(item))          # not destroyed
                self.assertIsNone(self.game.item_cell(item))        # back in the deck
                self.assertIn(item, self.game.deck_items())
                self.assertIn(item, moved)
        # The card is the build now, not the hand: the roll leaves it standing.
        self.assertEqual(self.game.item_cell(hand_card), card_cell)
        self.assertNotIn(hand_card, moved)
        self.assertNotIn(hand_card, self.game.deck_items())
        # The block standing on the board is not part of the hand: it is not
        # moved, and neither is its item.
        block = self.game.grid[(3, 3)]
        self.assertNotIn(block.source_item, moved)
        self.assertEqual(self.game.item_cell(block.source_item), (3, 3))

    def test_a_card_is_persistent_between_rolls(self):
        # User request: "make all cards with the unplayable keyword also have the
        # persistent keyword": the roll boundary leaves a card standing on the
        # square the hand dealt it, exactly as it leaves a block, so the card is
        # still in play for the next roll (see Game._card_live). A roll still
        # takes the rest of the hand — a tool the hand held goes back to the deck.
        card = main.CardItem(main.Card.COUPON, main.Card.PRICES[main.Card.COUPON])
        self.game._adopt_card(card)
        tool = main.ToolItem(main.Tool.SHOVEL, 0)
        self.game.toolbox.add(tool)
        self.game.ensure_board_cells()
        cell = self.game.item_cell(card)
        self.assertIsNotNone(cell)
        self.assertIsNotNone(self.game.item_cell(tool))

        # The draw is held back so the ROLL boundary's own discard is what is
        # read: a fresh hand could deal the card's square to something else.
        with mock.patch.object(self.game, "draw_deck_hand", return_value=[]):
            self.game._cycle_hand_between_rolls()

        self.assertEqual(self.game.item_cell(card), cell)
        self.assertTrue(self.game._card_live(card))
        self.assertTrue(self.game._has_card(main.Card.COUPON))
        self.assertIsNone(self.game.item_cell(tool))
        self.assertIn(tool, self.game.deck_items())
        # ...and the LEVEL boundary still takes it: a card is persistent across
        # rolls, not across levels (see _cycle_deck).
        with mock.patch.object(self.game, "draw_deck_hand", return_value=[]):
            self.game._cycle_deck()
        self.assertIsNone(self.game.item_cell(card))
        self.assertIn(card, self.game.deck_items())

    def test_an_unopened_ball_pack_is_discarded_like_any_other_item(self):
        # User request: "Currently, ball packs are never discarded. remove this
        # mechanic." The ball pack a run is dealt is an ordinary item: leaving a
        # roll or a level with it unopened puts it back into the DECK, where the
        # next draw can deal it, instead of pinning it to the board for ever (one
        # more every run, piled up beside the run's own).
        main.save_system.start_new_game_in_slot(self.game, 1)
        ball = next(item for item in self.game.hand_items()
                    if getattr(item, "pack_type", None) == "ball")

        self.assertFalse(self.game._stays_out_of_the_deck(ball))
        # The ROLL boundary's door takes it, like any card the hand held.
        self.assertIn(ball, self.game._return_hand_cards_to_deck())
        self.assertIsNone(self.game.item_cell(ball))
        self.assertIn(ball, self.game.deck_items())
        self.assertIn(ball, self.game.drawable_deck_items())
        # ...and so does the LEVEL boundary's.
        self.game.set_item_cell(ball, self.game._first_free_cell())
        self.assertIsNotNone(self.game.item_cell(ball))
        self.assertIn(ball, self.game._sweep_board_into_deck())
        self.assertIsNone(self.game.item_cell(ball))
        # A run is still SUPPLIED with a ball pack standing on the board (see
        # _place_ball_pack): it is a NEW one, and the unopened pack is left in
        # the deck rather than pinned beside it.
        fresh = self.game._place_ball_pack()
        self.assertIsNot(fresh, ball)
        self.assertIsNotNone(self.game.item_cell(fresh))
        self.assertIsNone(self.game.item_cell(ball))
        self.assertIn(ball, self.game.deck_items())

    def test_the_marble_pack_a_ball_pack_dealt_is_still_never_dealt(self):
        # Only the ball pack lost its exemption: the marble pack it was opened
        # FOR is the player's pick and stands where it was kept until they open
        # it, however many levels go by (see _stays_out_of_the_deck).
        marble = main.roll_marble_pack(main.Rarity.COMMON)
        self.game.toolbox.add(marble)
        self.game.ensure_board_cells()
        cell = self.game.item_cell(marble)
        self.assertIsNotNone(cell)
        self.assertTrue(self.game._stays_out_of_the_deck(marble))

        self.game._cycle_deck()

        self.assertTrue(self.game.owns_item(marble))
        self.assertEqual(self.game.item_cell(marble), cell)
        self.assertNotIn(marble, self.game.deck_items())

    def test_the_run_end_draws_the_players_hand_size(self):
        # "draw new items equal to the player's hand size, which starts at 6":
        # the draw is the hand size, and the hand size is a number the game reads
        # (HAND_SIZE, widened by Foresight and the Dealer card).
        self._own(12)
        self.assertEqual(self.game.hand_size, main.HAND_SIZE)

        self.game._cycle_deck()

        self.assertEqual(len(self.game.drawn_items()), self.game.hand_size)
        self.game.foresight_draws = 2
        self.game._cycle_deck()
        self.assertEqual(len(self.game.drawn_items()), main.HAND_SIZE + 2)


    def test_fewer_items_than_the_draw_size_deals_the_whole_deck(self):
        self.game.toolbox.items.clear()
        self.game.toolbox.stash.clear()
        self.game.toolbox.add(self._component())
        self.game.toolbox.add(self._component(main.Shape.SLOPE))

        self.game._cycle_deck()

        self.assertEqual(len(self.game.deck_items()), 0)

    def test_the_hand_and_the_deck_ride_through_a_save(self):
        self._own(6)
        self.game._cycle_deck()

        def hand_cells(game):
            # The player's own HAND. The level's structures stand on the board
            # too and are the player's items (see Game.owned_structures), but a
            # save does not hold them: the level it restores lays its cast out
            # again where its plan puts them.
            return sorted(game.item_cell(item) for item in game.hand_items()
                          if not getattr(item, "is_level_structure", False))

        hand = hand_cells(self.game)
        deck = len(self.game.deck_items())
        self.game.save_slot = 5
        save_system.save_game(self.game)

        fresh = main.Game()
        fresh.title_screen = False
        fresh.trials_enabled = False
        save_system.load_slot(fresh, 5)

        fresh.ensure_board_cells()
        self.assertEqual(hand_cells(fresh), hand)
        self.assertEqual(len(fresh.deck_items()), deck)
        self.assertIsNotNone(save_system._save_data(fresh))

    def test_the_deck_button_shows_and_closes_the_overlay(self):
        # The button in the top bar is the way into the deck (user request: "add
        # a button in the top bar that shows the player's whole deck").
        self._own(5)
        self.game.cycle_note = ""
        self.assertFalse(self.game.deck_open())

        self._click(main.DECK_BUTTON_RECT.center)

        self.assertTrue(self.game.deck_open())
        with mock.patch("main.pygame.mouse.get_pos", return_value=(5, 5)):
            self.game.screen.fill(main.BLACK)
            self.game.draw()          # the overlay draws over the play screen

        self._click((5, 5))           # any click closes it
        self.assertFalse(self.game.deck_open())

    def test_the_bar_button_counts_the_whole_deck(self):
        self._own(5)
        label = main.ui.deck_button_label(self.game)
        self.assertIn(str(len(self.game.owned_items())), label)
        self.assertIn(f"{len(self.game.drawn_items())} drawn", label)

    def test_only_four_items_are_drawn_from_the_deck_each_run(self):
        # "make sure that only 4 items are drawn from the player's deck each run"
        # (user request). The board also holds the two role blocks, the four
        # tools and whatever the run gained, so the DRAW is what the button
        # reports (see Game.drawn_items / ui.deck_button_label).
        self._own(10)
        for run in range(3):
            self.game._cycle_deck()
            drawn = self.game.drawn_items()
            self.assertEqual(len(drawn), main.HAND_SIZE, run)
            # Everything else on the board is an item that never leaves it.
            for item in self.game.hand_items():
                if item not in drawn:
                    self.assertTrue(self.game._stays_out_of_the_deck(item), item)
            # No item is in two places at once: what was not drawn waits.
            self.assertEqual(
                len(drawn) + len(self.game.deck_items()),
                len([item for item in self.game.owned_items()
                     if not self.game._stays_out_of_the_deck(item)]))
        self.assertIn(f"{main.HAND_SIZE} drawn",
                      main.ui.deck_button_label(self.game))

    def test_a_new_game_draws_all_four_of_its_starting_items(self):
        # The four TOOLS are items like any other (user request: "shovel,
        # flashlight, screwdriver, hammer all count as items, meaning they are
        # part of the condition that only 4 items can be drawn"), so a brand-new
        # game deals them through the same HAND_SIZE draw a run uses — all
        # four, because four is all it owns (the draw is six a run now).
        save_system.start_new_game_in_slot(self.game, 1)

        drawn = self.game.drawn_items()
        self.assertEqual(len(drawn), 4)
        self.assertEqual(sorted(item.kind for item in drawn), ["tool"] * 4)
        # What is on the board but was never DEALT: the two role blocks, the
        # run's BALL PACK (user request: "each run, a 'ball pack' appears on the
        # board") and the level's STRUCTURES, which are the player's persistent
        # items standing where their level put them (see Game.owned_structures).
        leftovers = [item for item in self.game.hand_items()
                     if item not in drawn]
        self.assertEqual(
            sorted(str(getattr(item, "scorer",
                               getattr(item, "pack_type",
                                       "structure" if getattr(
                                           item, "is_level_structure", False)
                                       else "")))
                   for item in leftovers),
            sorted([str(main.Scorer.START), str(main.Scorer.FINISH), "ball"]
                   + ["structure"] * len(self.game.owned_structures())))
        self.assertTrue(self.game.owned_structures())

    def test_a_tool_goes_back_in_the_deck_at_the_end_of_a_run(self):
        # Tools are not always on the board any more: the run's draw is what
        # deals them, and the ones it does not deal wait in the deck.
        self._own(8)
        for _ in range(12):
            self.game._cycle_deck()
            self.assertLessEqual(len(self.game.drawn_items()), main.HAND_SIZE)
            self.assertEqual(
                len(self.game.deck_items()),
                len(self.game.owned_items()) - 2 - len(self.game.drawn_items()))

    def test_a_short_deck_draws_only_what_it_has(self):
        # A deck with fewer items than the draw deals hands over fewer. (The
        # tools are in the deck now, so they are cleared out for this one.)
        for tool in [item for item in self.game.owned_items()
                     if getattr(item, "kind", None) == "tool"]:
            self.game.toolbox.remove(tool)
        self._own(2)
        for item in list(self.game.owned_items()):
            if not self.game._stays_out_of_the_deck(item):
                self.game._to_deck(item)
        self.assertEqual(len(self.game.deck_items()), 2)
        drawn = self.game.draw_deck_hand()
        self.assertEqual(len(drawn), 2)
        self.assertEqual(len(self.game.drawn_items()), 2)

    def test_the_overlay_lists_every_item_once(self):
        items = self._own(5)
        self.game.ensure_board_cells()
        drawn = self.game.hand_items()
        self.assertEqual(len(drawn) + len(self.game.deck_items()),
                         len(self.game.owned_items()))
        rects = [main.ui.deck_item_rect(i) for i in range(len(items) + 2)]
        self.assertEqual(len(rects), len(set(map(tuple, rects))))


class CentredSeatingTests(GameTestCase):
    """Everything the player gains is seated AROUND the start block.

    User request: "Make anything, including items, packs, and structures, the
    player gets or draws, be centered around the start block (instead of the top
    row from left to right)."
    """

    def _region(self, start=(15, 8)):
        """A known playable rectangle with the START block in its middle."""
        g = self.game
        g.grid.clear()
        g.unlocked_cells = {(x, y) for x in range(10, 21) for y in range(4, 13)}
        block = main.Block(start[0], start[1], scorer=main.Scorer.START)
        g.grid[start] = block
        return g, block

    @staticmethod
    def _ring(cell, start):
        """How many squares out from the Start a square sits."""
        return max(abs(cell[0] - start[0]), abs(cell[1] - start[1]))

    def test_the_seat_is_the_nearest_square_to_the_start_block(self):
        g, start = self._region()

        cell = g._free_board_cell(set(g.grid))

        # One ring out — touching the Start block — and NOT the reading order's
        # own answer, which is the region's top-left corner.
        self.assertEqual(self._ring(cell, (start.x, start.y)), 1)
        self.assertNotEqual(cell, (10, 4))

    def test_a_gained_item_lands_around_the_start_block(self):
        g, start = self._region()
        card = main.CardItem(main.Card.JOKER, main.Card.PRICES[main.Card.JOKER])
        g.cards.append(card)

        g._on_item_gained(card)

        self.assertEqual(self._ring(g.item_cell(card), (start.x, start.y)), 1)

    def test_the_seating_fills_rings_before_it_wanders(self):
        g, start = self._region()

        cells = [g._free_board_cell(set(g.grid) | set(rings))
                 for rings in (set(), {(14, 7)}, {(14, 7), (15, 7)})]

        rings = [self._ring(cell, (start.x, start.y)) for cell in cells]
        self.assertEqual(rings[0], 1)
        # With ring 1 taken, ring 1 again; the third free square is still ring 1.
        self.assertTrue(all(ring <= 2 for ring in rings), rings)

    def test_the_whole_hand_gathers_around_the_start_block(self):
        # A brand-new game: the level is laid out and its hand dealt, and every
        # item of it stands within a few squares of the Start block rather than
        # along the top row of the level.
        save_system.start_new_game_in_slot(self.game, 1)
        g = self.game
        g.title_screen = False
        g.trials_enabled = False
        start = next(block for block in g.board_blocks()
                     if block.scorer == main.Scorer.START)
        cells = [g.item_cell(item) for item in g.hand_items()
                 if g.item_cell(item) is not None
                 and getattr(item, "scorer", None) not in (main.Scorer.START,
                                                           main.Scorer.FINISH)
                 # A LEVEL structure keeps the square its level planned for it,
                 # and those squares are the rings NEAREST the Start as well (see
                 # components.Level._structure_spawns), so the hand begins where
                 # they leave off.
                 and not getattr(item, "is_level_structure", False)]
        self.assertTrue(cells)
        rings = [self._ring(cell, (start.x, start.y)) for cell in cells]
        self.assertLessEqual(max(rings), 3, cells)
        # ...and the nearest free square really was used, not just "somewhere
        # close": ring 1 is the level's structures' now, so the hand starts in
        # ring 2 at the latest.
        self.assertLessEqual(min(rings), 2, cells)

    def test_the_levels_structures_take_the_rings_by_the_start(self):
        # User request: "Make structures that spawn in also centered around the
        # start block." A new game's level structures stand in the rings around
        # the Start block, not spread across the level.
        save_system.start_new_game_in_slot(self.game, 1)
        g = self.game
        g.title_screen = False
        g.trials_enabled = False
        start = next(block for block in g.board_blocks()
                     if block.scorer == main.Scorer.START)
        structures = [item for item in g.level_structures()]
        self.assertTrue(structures)
        rings = [self._ring(g.item_cell(item), (start.x, start.y))
                 for item in structures]
        self.assertLessEqual(max(rings), 2, rings)

    def test_the_levels_own_furniture_keeps_its_squares(self):
        # An item is SCENERY: it is seated off the squares the level planned for
        # its props, its cast and its structures, and one that ends up on such a
        # square anyway steps aside rather than pushing the level about (see
        # Game._level_planned_cells / _claim_level_square).
        save_system.start_new_game_in_slot(self.game, 1)
        g = self.game
        g.title_screen = False
        g.trials_enabled = False
        level = g.current_level()
        planned = {(g._level_cell(dx, dy))
                   for _type, dx, dy in level.enemy_spawns}
        self.assertTrue(planned)
        # The full cast is dealt, and no item stands on a foe's square.
        self.assertEqual(len(g.live_enemies()), len(planned))
        self.assertFalse(planned & {g.item_cell(item)
                                    for item in g.owned_items()
                                    if g.item_cell(item) is not None})


class StartBlockSeatingTests(CentredSeatingTests):
    """A spare START block stands beside the one the board already has.

    User request: "make start blocks that the player obtains be placed either to
    the left or right of an existing start block."
    """

    def _spare_start(self):
        return main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.START, 0, 0, "Start")

    def test_a_gained_start_block_stands_to_the_left_of_the_existing_one(self):
        g, start = self._region()
        spare = self._spare_start()

        g.toolbox.add(spare)

        self.assertEqual(g.item_cell(spare), (start.x - 1, start.y))

    def test_a_second_spare_takes_the_other_side(self):
        g, start = self._region()
        left, right = self._spare_start(), self._spare_start()

        g.toolbox.add(left)
        g.toolbox.add(right)

        self.assertEqual(g.item_cell(left), (start.x - 1, start.y))
        self.assertEqual(g.item_cell(right), (start.x + 1, start.y))

    def test_both_sides_taken_falls_back_to_the_usual_seating(self):
        g, start = self._region()
        g.grid[(start.x - 1, start.y)] = main.Block(start.x - 1, start.y)
        g.grid[(start.x + 1, start.y)] = main.Block(start.x + 1, start.y)
        spare = self._spare_start()

        g.toolbox.add(spare)

        cell = g.item_cell(spare)
        self.assertIsNotNone(cell)
        self.assertNotEqual(cell, (start.x - 1, start.y))
        self.assertNotEqual(cell, (start.x + 1, start.y))

    def test_a_board_with_no_start_block_seats_it_the_usual_way(self):
        g = self.game
        g.grid.clear()
        g.unlocked_cells = {(x, y) for x in range(10, 21) for y in range(4, 13)}
        spare = self._spare_start()

        g.toolbox.add(spare)

        self.assertIsNotNone(g.item_cell(spare))

    def test_a_bought_start_block_moves_beside_the_existing_one(self):
        g, start = self._region()
        offer = self._spare_start()
        offer.col, offer.row = 1, main.SHOP_ITEM_ROW
        g.shop.items.append(offer)
        # Offered far from the Start, the way the shelf deals it.
        g.set_item_cell(offer, (18, 11))
        g.cash = 999

        g._buy_shop_item(offer)

        self.assertTrue(g.owns_item(offer))
        self.assertEqual(g.item_cell(offer), (start.x - 1, start.y))

    def test_an_assembled_start_block_stands_beside_the_existing_one(self):
        g, start = self._region()
        piece = main.Component.scorer_component(main.Scorer.START, amount=0)
        g.toolbox.add(piece)
        g.ensure_board_cells()
        g._use_component(piece)
        # The parts lie two squares away; the block is built beside the Start.
        g.set_item_cell(piece, (17, 11))

        g._assemble_block(shape=main.Shape.RECT)

        starts = [block for block in g.board_blocks()
                  if block.scorer == main.Scorer.START]
        self.assertEqual(sorted((block.x, block.y) for block in starts),
                         sorted([(start.x, start.y),
                                 (start.x - 1, start.y)]))
