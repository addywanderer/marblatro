"""Unplayable cards only act while they are ON THE BOARD.

User request: "make the effects of unplayable cards only apply when they are on
the board." A whole card and a passive item both read "unplayable": they are
never played, they pay on their own. What lets them pay is being one of the
hand's items — lying on a board square rather than waiting in the deck. So every
effect site asks Game._card_live (on the board AND not cut by the Card-cutter
trial): _has_card / _card_count / card_magnitude / _card_activations, the card
loops in cards.py, and — for the passives and the grafts — the same board test
in _apply_passive_items and _buff_carriers.

Ownership is untouched: a card in the deck is still the player's (_owns_card, the
duplicate rules and the deck overlay all read it), it just does not pay.
"""

from tests.game_test_case import *


class UnplayableOnBoardTests(GameTestCase):
    """A card in the deck pays nothing; dealt onto the board, it pays."""

    def _joker(self):
        """A Joker the player OWNS IN THE DECK (an item with no board square)."""
        card = main.CardItem(main.Card.JOKER, main.Card.PRICES[main.Card.JOKER])
        self.game.cards.append(card)
        return card

    def _pillar(self):
        """A Pillar the player OWNS IN THE DECK (an item with no board square).

        A start-of-run card whose payoff is plain mult (+1 a block in the
        fullest column), so the run's own mult says whether it is in play.
        """
        card = main.CardItem(main.Card.PILLAR,
                             main.Card.PRICES[main.Card.PILLAR])
        self.game.cards.append(card)
        return card

    def _three_column(self):
        """Three blocks stacked in one column: a Pillar pays +3 mult for them."""
        for gy in range(3):
            self.game.grid[(1, gy)] = main.Block(1, gy)

    def _start_block(self):
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)

    # --- the whole cards -----------------------------------------------------

    def test_a_whole_card_in_the_deck_pays_nothing_at_the_start_of_a_run(self):
        self._pillar()
        self._three_column()
        self._start_block()

        self.assertTrue(self.game.reset_run(False))

        self.assertEqual(self.game.score_mult, main.RUN_BASE_MULT)

        # ...and the same card, dealt into the hand, pays it (Pillar is +2 mult
        # a block now).
        self._seat_cards()
        self.assertTrue(self.game.reset_run(False))
        self.assertEqual(self.game.score_mult, main.RUN_BASE_MULT + 6)

    def test_the_effect_answers_for_the_board_and_ownership_for_both(self):
        card = self._pillar()

        # Still theirs — but not in play.
        self.assertTrue(self.game._owns_card(main.Card.PILLAR))
        self.assertFalse(self.game._has_card(main.Card.PILLAR))
        self.assertFalse(self.game._card_live(card))
        self.assertEqual(self.game._card_count(main.Card.PILLAR), 0)
        self.assertEqual(self.game.card_magnitude(main.Card.PILLAR, "ratio"), 0)
        self.assertEqual(self.game._card_activations(main.Card.PILLAR), [])

        self._seat_cards()
        self.assertTrue(self.game._has_card(main.Card.PILLAR))
        self.assertTrue(self.game._card_live(card))
        self.assertEqual(self.game._card_count(main.Card.PILLAR), 1)
        self.assertEqual(self.game.card_magnitude(main.Card.PILLAR, "ratio"),
                         main.MAGNITUDES.CARD_RATIOS[main.Card.PILLAR])
        self.assertEqual(self.game._card_activations(main.Card.PILLAR), [0])

        # A card put back in the deck stops paying again...
        self.game._to_deck(card)
        self.assertFalse(self.game._has_card(main.Card.PILLAR))
        self.assertTrue(self.game._owns_card(main.Card.PILLAR))
        # ...and a card dealt out of the deck pays again.
        self.game._on_item_gained(card)
        self.assertTrue(self.game._has_card(main.Card.PILLAR))

    def test_a_decked_card_stops_driving_its_passive_rule(self):
        cases = (
            (main.Card.MINESHAFT, lambda: self.game._board_unit_price(),
             int(main.BOARD_UNIT_PRICE * main.MINESHAFT_BOARD_UNIT_FACTOR + 0.5),
             main.BOARD_UNIT_PRICE),
            (main.Card.COUPON, lambda: self.game._shop_discount(100),
             int(100 * main.COUPON_PRICE_FACTOR), 100),
            (main.Card.MARKET, lambda: self.game._sell_fraction(),
             main.MARKET_SELL_FRACTION, 0.5),
        )
        for value, read, with_card, without_card in cases:
            with self.subTest(card=main.Card.name(value)):
                self.game.cards = [main.CardItem(value, 30)]
                self.assertEqual(read(), without_card)   # waiting in the deck
                self._seat_cards()
                self.assertEqual(read(), with_card)      # on the board

    def test_a_cut_card_is_silent_even_on_the_board(self):
        card = self._joker()
        self._seat_cards()
        self.assertTrue(self.game._card_live(card))

        self.game.current_trial = main.Trial.CARD_CUTTER
        self.game._apply_trial()

        self.assertIs(self.game.disabled_card, card)
        self.assertFalse(self.game._card_live(card))
        self.assertFalse(self.game._has_card(main.Card.JOKER))

    def test_a_blueprint_does_not_copy_a_card_in_the_deck(self):
        pillar = self._pillar()
        self._three_column()
        blueprint = main.CardItem(main.Card.BLUEPRINT,
                                  main.Card.PRICES[main.Card.BLUEPRINT])
        self.game.cards.append(blueprint)
        self.game._on_item_gained(blueprint)     # the Blueprint is in the hand
        self.game.score_mult = main.RUN_BASE_MULT

        self.game._apply_cards()
        self.assertEqual(self.game.score_mult, main.RUN_BASE_MULT)

        # The Pillar joins the hand and the Blueprint copies it again (Pillar is
        # +2 mult a block now — user request: "Pillar: +2 mult instead of +1").
        self.game._on_item_gained(pillar)
        self.game._apply_cards()
        self.assertEqual(self.game.score_mult, main.RUN_BASE_MULT + 6 + 6)

    def test_a_collision_card_in_the_deck_does_not_fire(self):
        value = _group_card(main.match_group_for_shape(main.Shape.PIPE),
                            main.Scorer.CHIPS_ADD)
        self.game.cards.append(main.CardItem(value, 40))
        pipe = main.Block(0, 0, shape=main.Shape.PIPE, scorer=main.Scorer.NONE)
        marble = self._add_marble()
        self.game.run_active = True

        before = self.game.score_chips
        self._card_fire(pipe, marble)
        self.assertEqual(self.game.score_chips, before, "the decked card paid")

        self._seat_cards()
        pipe.triggers_left = 1          # the first collision spent its trigger
        self._card_fire(pipe, marble)
        self.assertEqual(self.game.score_chips, before + 30)

    def test_dealing_the_card_into_the_hand_starts_it_paying(self):
        # The run's draw is what moves a card from the deck to the board.
        self.game.toolbox.items.clear()
        self.game.toolbox.stash.clear()
        self.game.cards = [main.CardItem(main.Card.JOKER, 20)]
        self.assertFalse(self.game._has_card(main.Card.JOKER))

        drawn = self.game.draw_deck_hand()

        self.assertEqual(drawn, self.game.cards)
        self.assertIsNotNone(self.game.item_cell(self.game.cards[0]))
        self.assertTrue(self.game._has_card(main.Card.JOKER))

    # --- passives and grafts: the same board rule ----------------------------

    def test_a_passive_item_pays_only_while_it_is_on_the_board(self):
        concrete = main.PassiveItem(main.Passive.CONCRETE,
                                    main.Passive.PRICES[main.Passive.CONCRETE])
        self.game.toolbox.add(concrete)          # gained: it takes a square
        self._start_block()

        self.assertTrue(self.game.reset_run(False))
        self.assertEqual(self.game.score_chips,
                         main.RUN_BASE_CHIPS
                         + main.MAGNITUDES.CONCRETE_CHIPS)

        self.game._to_deck(concrete)             # in the deck: it pays nothing
        self.assertTrue(self.game.reset_run(False))
        self.assertEqual(self.game.score_chips, main.RUN_BASE_CHIPS)

    def test_a_graft_on_a_decked_card_pays_only_on_the_board(self):
        card = self._joker()
        main.Modifier.add(card, main.Modifier.BUFF_MULT, 1)
        self.game.score_mult = main.RUN_BASE_MULT

        self.game._apply_item_buffs()
        self.assertEqual(self.game.score_mult, main.RUN_BASE_MULT)

        self._seat_cards()
        self.game._apply_item_buffs()
        self.assertEqual(self.game.score_mult,
                         main.RUN_BASE_MULT + main.MAGNITUDES.BUFF_MULT)

    # --- the card that widens the draw ---------------------------------------

    def test_the_dealer_widens_the_hand_it_is_held_in(self):
        # A card only acts while it is on the board, and the hand is swept into
        # the deck just before the new hand is dealt — so the hand size is read
        # while the hand being replaced is still on the board: a Dealer the hand
        # holds widens the hand that replaces it.
        for _ in range(12):
            self.game.toolbox.add(
                main.Component.effect_component(main.Effect.BOUNCY))
        dealer = main.CardItem(main.Card.DEALER,
                               main.Card.PRICES[main.Card.DEALER])
        self.game.cards.append(dealer)
        self._seat_cards()
        self.assertEqual(self.game.hand_size,
                         main.HAND_SIZE + main.MAGNITUDES.DEALER_DRAWS)

        self.game._cycle_deck()

        self.assertEqual(len(self.game.drawn_items()),
                         main.HAND_SIZE + main.MAGNITUDES.DEALER_DRAWS)
