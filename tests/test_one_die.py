"""The One Die: every reroll gained costs two, every one lost hands two back.

User request: "add a card, 'The One Die' (epic): 'When you gain a reroll, lose
two rerolls. When you lose a reroll, gain two rerolls if you have 10 rerolls or
less. At run start, gain +1 mult for each reroll you have.' (unplayable).
Comment: 'rerolling dice since 13,800,000,000 BCE.'".

The card answers the two doors every reroll already goes through — a card is
GAINED through Game._adopt_action and LOST through Game._discard_item — so no
reroll door can be left out of either rule, and it pays at the start of a run
where every other start-of-run card pays (cards.apply_cards).
"""

from tests.game_test_case import *  # noqa: F401,F403


class OneDieCatalogueTests(GameTestCase):
    """Its row in the catalogue, and the way it reads."""

    def test_the_card_is_in_the_catalogue(self):
        value = main.Card.THE_ONE_DIE
        self.assertEqual(main.Card.name(value), "The One Die")
        self.assertEqual(main.Card.comment(value),
                         "rerolling dice since 13,800,000,000 BCE.")
        self.assertIn(value, main.Card.ORDER)
        self.assertGreater(main.Card.PRICES[value], 0)
        self.assertIn(value, main.Card.GLYPHS)
        self.assertIn(value, main.Card.COLORS)
        # A whole card: nothing to split it into and no hidden scorer.
        self.assertIsNone(components.card_scorer(value))
        self.assertIsNone(components.match_group_card_meta(value))

    def test_it_is_epic_by_its_own_price(self):
        value = main.Card.THE_ONE_DIE
        self.assertEqual(main.Card.rarity(value), components.Rarity.EPIC)
        self.assertEqual(main.Card.rarity(value),
                         components.Rarity.from_price(main.Card.PRICES[value]))

    def test_its_line_states_all_three_rules_from_their_own_numbers(self):
        line = main.Card.description(main.Card.THE_ONE_DIE)
        for figure in (main.MAGNITUDES.ONE_DIE_GAIN_COST,
                       main.MAGNITUDES.ONE_DIE_LOSS_GAIN,
                       main.MAGNITUDES.ONE_DIE_REROLL_CAP,
                       main.MAGNITUDES.ONE_DIE_MULT_PER_REROLL):
            with self.subTest(figure=figure):
                self.assertIn(f"{figure:g}", line)
        self.assertIn("reroll", line)
        self.assertIn("Run start", line)
        # ...and it still fits the codex box (see ui.COLLECTION_DESC_LINES).
        lines = self.game._wrap_text(line, self.game.tiny_font,
                                     main.ui.COLLECTION_DESC_WIDTH)
        self.assertLessEqual(len(lines), main.ui.COLLECTION_DESC_LINES, line)
        # It is unplayable like every whole card: it pays by being owned.
        item = main.CardItem(main.Card.THE_ONE_DIE, 0)
        self.assertIn(main.Keyword.UNPLAYABLE, main.Keyword.of(item))

    def test_it_has_icon_art_of_its_own(self):
        art = main.ui._build_whole_card_art(main.Card.THE_ONE_DIE)
        self.assertGreater(art.get_bounding_rect().width, 0)
        self.assertGreater(art.get_bounding_rect().height, 0)

    def test_the_pair_says_it_is_always_on(self):
        # Its rules answer everything that happens while it is owned, and its
        # start payoff is stated in the effect half (so nothing is stripped).
        card = main.CardItem(main.Card.THE_ONE_DIE, 0)
        self.assertEqual(main.Trigger.of(card), main.Trigger.ALWAYS)
        pair = main.Trigger.line(card)
        self.assertTrue(pair.startswith("(always -> "), pair)
        self.assertIn("Run start", pair)
        self.assertNotIn(main.Card.THE_ONE_DIE, main.Card.DRAWN)


class OneDieGainTests(GameTestCase):
    """When you gain a reroll, lose two rerolls."""

    def _own_die(self):
        card = main.CardItem(main.Card.THE_ONE_DIE,
                             main.Card.PRICES[main.Card.THE_ONE_DIE])
        self.game.cards.append(card)
        self.game._on_item_gained(card)
        return card

    def _rerolls(self):
        """The Reroll cards the player holds."""
        return [item for item in self.game.actions
                if getattr(item, "value", None) == main.Action.REROLL]

    def test_a_deal_of_three_costs_two(self):
        self._own_die()

        self.game._spawn_reroll_cards(3)

        self.assertEqual(self.game.reroll_card_count(), 1)
        self.assertIn(main.Card.name(main.Card.THE_ONE_DIE),
                      self.game.shop_message)

    def test_one_deal_is_answered_once_however_many_it_deals(self):
        # Three cards are one GAIN, not three: six dealt is four kept.
        self._own_die()

        self.game._spawn_reroll_cards(6)

        self.assertEqual(self.game.reroll_card_count(), 4)

    def test_it_takes_what_is_there_and_no_more(self):
        # Gaining a reroll while holding none costs only that one: the die does
        # not reach into a card that does not exist.
        self._own_die()

        made = self.game._spawn_reroll_cards(1)

        self.assertEqual(len(made), 1)
        self.assertEqual(self.game.reroll_card_count(), 0)

    def test_a_single_card_gained_any_other_way_costs_two_as_well(self):
        # A pack (or a shelf) hands one action over through _adopt_action, which
        # is the one door every gain comes through.
        self._own_die()
        self.game._spawn_reroll_cards(4)
        self.assertEqual(self.game.reroll_card_count(), 2)

        self.game._adopt_action(
            main.ActionItem(main.Action.REROLL,
                            main.Action.PRICES[main.Action.REROLL]))

        self.assertEqual(self.game.reroll_card_count(), 1)

    def test_without_the_card_nothing_is_taken(self):
        self.game._spawn_reroll_cards(3)

        self.assertEqual(self.game.reroll_card_count(), 3)

    def test_the_die_does_not_answer_itself(self):
        # A gain costs two, and that loss must NOT hand two back: the card would
        # otherwise undo itself for ever (a hang, not a rule).
        self._own_die()

        self.game._spawn_reroll_cards(2)
        self.assertEqual(self.game.reroll_card_count(), 0)
        self.assertFalse(getattr(self.game, "one_die_busy", False),
                         "the die stayed busy after its own swing")

    def test_a_second_copy_is_another_die(self):
        # The die stacks like every other whole card (see Game._card_count): two
        # copies take four back.
        self._own_die()
        self._own_die()

        self.game._spawn_reroll_cards(5)

        self.assertEqual(self.game.reroll_card_count(), 1)

    def test_a_silenced_copy_takes_nothing(self):
        die = self._own_die()
        self.game.disabled_card = die
        self.game._spawn_reroll_cards(3)
        self.assertEqual(self.game.reroll_card_count(), 3)

        self.game.disabled_card = None
        self.game._spawn_reroll_cards(3)
        self.assertEqual(self.game.reroll_card_count(), 4)

    def test_the_deal_still_hands_back_what_it_dealt(self):
        # What the die takes back does not change the spawner's own answer.
        self._own_die()

        made = self.game._spawn_reroll_cards(3)

        self.assertEqual(len(made), 3)
        self.assertEqual(self.game.reroll_card_count(), 1)

    def test_it_answers_a_gamblers_deal_once_and_says_so(self):
        # The Compulsive Gambler deals its whole hand of rerolls as ONE deal, so
        # the die takes two back once — and both cards are named.
        self._own_die()
        gambler = main.CardItem(main.Card.COMPULSIVE_GAMBLER,
                                main.Card.PRICES[main.Card.COMPULSIVE_GAMBLER])
        self.game.cards.append(gambler)
        self.game._to_deck(gambler)

        self.game.draw_deck_hand()

        self.assertEqual(self.game.reroll_card_count(),
                         self.game.max_energy
                         - main.MAGNITUDES.ONE_DIE_GAIN_COST)
        self.assertIn(main.Card.name(main.Card.COMPULSIVE_GAMBLER),
                      self.game.shop_message)
        self.assertIn("takes 2 back", self.game.shop_message)


class OneDieLossTests(GameTestCase):
    """When you lose a reroll, gain two rerolls if you have 10 rerolls or less."""

    def _own_die(self):
        card = main.CardItem(main.Card.THE_ONE_DIE,
                             main.Card.PRICES[main.Card.THE_ONE_DIE])
        self.game.cards.append(card)
        self.game._on_item_gained(card)
        return card

    def _rerolls(self):
        return [item for item in self.game.actions
                if getattr(item, "value", None) == main.Action.REROLL]

    def _hold(self, count):
        """Hold ``count`` Reroll cards WITHOUT the die answering the deal."""
        self.game.one_die_busy = True
        try:
            self.game._spawn_reroll_cards(count)
        finally:
            self.game.one_die_busy = False
        self.assertEqual(self.game.reroll_card_count(), count)

    def test_a_loss_at_ten_or_fewer_hands_two_back(self):
        self._hold(5)
        self._own_die()

        self.game._discard_used_card(self._rerolls()[0])

        self.assertEqual(self.game.reroll_card_count(), 6)
        self.assertIn(main.Card.name(main.Card.THE_ONE_DIE),
                      self.game.shop_message)

    def test_exactly_ten_still_hands_two_back(self):
        self._hold(10)
        self._own_die()

        self.game._discard_item(self._rerolls()[0])

        self.assertEqual(self.game.reroll_card_count(), 11)

    def test_above_ten_hands_nothing_back(self):
        self._hold(12)
        self._own_die()

        self.game._discard_item(self._rerolls()[0])

        self.assertEqual(self.game.reroll_card_count(), 11)

    def test_a_second_copy_hands_four_back(self):
        self._hold(4)
        self._own_die()
        self._own_die()

        self.game._discard_item(self._rerolls()[0])

        self.assertEqual(self.game.reroll_card_count(), 3
                         + 2 * main.MAGNITUDES.ONE_DIE_LOSS_GAIN)

    def test_without_the_card_a_loss_hands_nothing_back(self):
        self._hold(4)

        self.game._discard_item(self._rerolls()[0])

        self.assertEqual(self.game.reroll_card_count(), 3)

    def test_a_reroll_used_up_is_a_loss(self):
        # A used card leaves through the ordinary discard door, which is the
        # door the rule watches (see _discard_used_card).
        self._hold(3)
        self._own_die()
        card = self._rerolls()[0]

        self.assertTrue(self.game._discard_used_card(card))

        self.assertEqual(self.game.reroll_card_count(), 4)

    def test_a_retry_taking_the_runs_cards_back_is_not_a_loss(self):
        # A retry undoes the run; it must not mint rerolls (the cards come back
        # with the next deal instead — see _take_back_run_rerolls).
        self._hold(3)
        self._own_die()
        self.game.reroll_cards_run_gain = list(self._rerolls())

        self.game._take_back_run_rerolls()

        self.assertEqual(self.game.reroll_card_count(), 0)

    def test_selling_one_is_a_trade_not_a_loss(self):
        self._hold(4)
        self._own_die()
        self.game.selected_action = self._rerolls()[0]

        self.game._sell_selected_action()

        self.assertEqual(self.game.reroll_card_count(), 3)

    def test_throwing_away_something_else_is_not_a_loss(self):
        self._hold(4)
        self._own_die()
        lantern = main.ActionItem(main.Action.LANTERN,
                                  main.Action.PRICES[main.Action.LANTERN])
        self.game._adopt_action(lantern)

        self.game._discard_item(lantern)

        self.assertEqual(self.game.reroll_card_count(), 4)


class OneDieRunStartTests(GameTestCase):
    """At run start, gain +1 mult for each reroll you have."""

    def _own_die(self):
        card = main.CardItem(main.Card.THE_ONE_DIE,
                             main.Card.PRICES[main.Card.THE_ONE_DIE])
        self.game.cards.append(card)
        self.game._on_item_gained(card)
        return card

    def _start_run(self):
        """Lay a run out from a START block (see reset_run)."""
        self.game.run_active = False
        self.game.run_complete = False
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.assertTrue(self.game.reset_run())
        return self.game.score_mult

    def _hold(self, count):
        self.game.one_die_busy = True
        try:
            self.game._spawn_reroll_cards(count)
        finally:
            self.game.one_die_busy = False

    def test_it_pays_one_mult_for_each_reroll_held(self):
        base = self._start_run()
        self._own_die()
        self._hold(6)

        self.assertEqual(self._start_run(),
                         base + 6 * main.MAGNITUDES.ONE_DIE_MULT_PER_REROLL)

    def test_no_rerolls_pays_nothing(self):
        base = self._start_run()
        self._own_die()

        self.assertEqual(self._start_run(), base)

    def test_it_pays_once_per_run_and_pops_a_particle(self):
        self._own_die()
        self._hold(3)
        self.game.score_particles = []

        self._start_run()

        self.assertEqual(len(self.game.score_particles), 1)

    def test_a_silenced_copy_pays_nothing(self):
        base = self._start_run()
        die = self._own_die()
        self._hold(5)
        self.game.disabled_card = die

        self.assertEqual(self._start_run(), base)

    def test_each_copy_pays_its_own_mult(self):
        base = self._start_run()
        self._own_die()
        self._own_die()
        self._hold(3)

        self.assertEqual(
            self._start_run(),
            base + 2 * 3 * main.MAGNITUDES.ONE_DIE_MULT_PER_REROLL)

    def test_a_reroll_waiting_in_the_deck_still_counts(self):
        # The deck is the player's collection: a reroll in it is one they have
        # (and one the die will hand back for, see reroll_card_count).
        base = self._start_run()
        self._own_die()
        self._hold(2)
        card = [item for item in self.game.actions
                if item.value == main.Action.REROLL][0]
        self.game._to_deck(card)
        self.assertIsNone(self.game.item_cell(card))
        self.assertEqual(self.game.reroll_card_count(), 2)

        self.assertEqual(self._start_run(), base + 2)
