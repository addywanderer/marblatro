"""The three payoff cards that FINISH the +BUFF family: +xMult, +Reroll, +Cash.

User request: "add part (A) of modifiers to add: finish the payoff family. These
are  +xMult, +reroll, and +cash."

The family was two units wide (+Chips and +Mult, both paid at the start of a
run), which left the strongest unit a run can pay in (the multiplier itself),
the resource every engine wants (a reroll) and money entirely without a graft.
These three fill it, and each pays where its unit BELONGS:

* **+xMult** (`Modifier.BUFF_XMULT`, `MAGNITUDES.BUFF_XMULT` = 0.25 a stack)
  banks a factor at the start of every run, so it lands with every other start
  multiplier when the run settles (see Game._apply_xmult);
* **+Reroll** (`Modifier.BUFF_REROLL`, one card a stack) really deals the Reroll
  card, through the one door every reroll mechanic uses
  (see Game._spawn_reroll_cards);
* **+Cash** (`Modifier.BUFF_CASH`, $2 a stack) pays at the END of the run, in the
  cash award, because money is counted when a run settles (see Game._award_cash).

All three are MODIFIERS, so they ride through a save, print in the item's box and
carry the same stacks-equal-magnitude rule as the six they join.
"""

from tests.game_test_case import *  # noqa: F401,F403

NEW_BUFFS = (main.Action.PLUS_XMULT, main.Action.PLUS_REROLL,
             main.Action.PLUS_CASH)

ALL_BUFFS = NEW_BUFFS + (main.Action.PLUS_CHIPS, main.Action.PLUS_MULT,
                         main.Action.PLUS_BREAK, main.Action.PLUS_FIX,
                         main.Action.PLUS_DIG, main.Action.PLUS_REVEAL)


def _gift(modifier, stacks=1):
    """The one sentence a payoff graft is described with (see components)."""
    return main.components.buff_payoff_text(modifier, stacks)


class PayoffBuffCase(GameTestCase):
    """A live game with the cards and the things they buff to hand."""

    def _buff(self, value, amount=None):
        item = main.ActionItem(value, main.Action.PRICES[value],
                               **({} if amount is None else {"amount": amount}))
        self.game._adopt_action(item)
        return item

    def _block_item(self):
        """A loose block of the player's, standing on the board."""
        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.CHIPS_ADD, 10, 20, "Rect")
        self.game.toolbox.add(item)
        self.game.ensure_board_cells()
        return item

    def _card(self):
        item = main.CardItem(main.Card.JOKER, main.Card.PRICES[main.Card.JOKER])
        self.game.cards.append(item)
        self.game._on_item_gained(item)
        return item

    def _use(self, action, *subjects):
        self.game.selection = [action] + list(subjects)
        self.game._refresh_actor()
        return self.game._apply_action()


class PayoffCatalogueTests(PayoffBuffCase):
    """The three cards read like the six they join."""

    def test_each_is_a_free_one_target_buff_card(self):
        for value in NEW_BUFFS:
            with self.subTest(card=main.Action.name(value)):
                self.assertIn(value, main.Action.ORDER)
                self.assertIn(value, main.Action.GLYPHS)
                self.assertIn(value, main.Action.COLORS)
                self.assertTrue(main.Action.comment(value))
                self.assertGreater(main.Action.PRICES[value], 0)
                self.assertEqual(main.Action.energy(value), 0)
                self.assertTrue(main.Action.needs_target(value))
                self.assertFalse(main.Action.optional_target(value))
                self.assertTrue(main.Action.states_fate(value))
                self.assertIn(value, main.Action.BUFF_TARGET)

    def test_the_names_are_the_ones_asked_for(self):
        self.assertEqual(main.Action.name(main.Action.PLUS_XMULT), "+xMult")
        self.assertEqual(main.Action.name(main.Action.PLUS_REROLL), "+Reroll")
        self.assertEqual(main.Action.name(main.Action.PLUS_CASH), "+Cash")

    def test_each_pours_the_modifier_of_its_own_unit(self):
        self.assertEqual(main.Action.BUFFS[main.Action.PLUS_XMULT],
                         main.Modifier.BUFF_XMULT)
        self.assertEqual(main.Action.BUFFS[main.Action.PLUS_REROLL],
                         main.Modifier.BUFF_REROLL)
        self.assertEqual(main.Action.BUFFS[main.Action.PLUS_CASH],
                         main.Modifier.BUFF_CASH)
        # ...and each modifier is a real row of the modifier table.
        for modifier in (main.Modifier.BUFF_XMULT, main.Modifier.BUFF_REROLL,
                         main.Modifier.BUFF_CASH):
            self.assertIn(modifier, main.Modifier.ORDER)
            self.assertTrue(main.Modifier.name(modifier))
            self.assertTrue(main.Modifier.description(modifier))
            self.assertIn(modifier, main.Modifier.COLORS)

    def test_the_figures_are_the_ones_asked_for(self):
        self.assertEqual(main.MAGNITUDES.BUFF_XMULT, 0.25)
        self.assertEqual(main.MAGNITUDES.BUFF_REROLL, 1)
        self.assertEqual(main.MAGNITUDES.BUFF_CASH, 2)
        self.assertIn("+0.25 xMult",
                      main.Action.description(main.Action.PLUS_XMULT, 1))
        self.assertIn("Reroll card",
                      main.Action.description(main.Action.PLUS_REROLL, 1))
        self.assertIn("+$2", main.Action.description(main.Action.PLUS_CASH, 1))

    def test_they_are_priced_into_the_tier_they_belong_in(self):
        # The one rarity rule is the price band (see Rarity.from_price): a reroll
        # every run is worth more than cash, and a slice of the multiplier more
        # than either.
        self.assertEqual(main.Rarity.of_kind("action", main.Action.PLUS_CASH),
                         main.Rarity.UNUSUAL)
        self.assertEqual(main.Rarity.of_kind("action", main.Action.PLUS_REROLL),
                         main.Rarity.RARE)
        self.assertEqual(main.Rarity.of_kind("action", main.Action.PLUS_XMULT),
                         main.Rarity.EPIC)

    def test_the_magnitude_is_the_stacks_it_pours(self):
        for value in NEW_BUFFS:
            with self.subTest(card=main.Action.name(value)):
                self.assertEqual(main.Action.MAGNITUDE[value],
                                 main.MAGNITUDES.BUFF_STACKS)
                self.assertTrue(main.Action.can_upgrade(value))
                # v2 doubles the stacks, so it pours two of whatever it pours.
                self.assertIn("2 stack", main.Action.upgrade_text(value, 1))

    def test_every_line_fits_the_codex_box(self):
        for value in NEW_BUFFS:
            with self.subTest(card=main.Action.name(value)):
                line = main.Action.description(value, 1)
                lines = self.game._wrap_text(line, self.game.tiny_font,
                                             main.ui.COLLECTION_DESC_WIDTH)
                self.assertLessEqual(len(lines), main.ui.COLLECTION_DESC_LINES,
                                     "\n".join(lines))

    def test_each_one_draws_its_own_icon_art(self):
        for value in NEW_BUFFS:
            with self.subTest(card=main.Action.name(value)):
                art = main.ui._build_action_art(value)
                self.assertEqual(art.get_size(), (main.GRID_SIZE, main.GRID_SIZE))
                self.assertTrue(art.get_bounding_rect().width)

    def test_the_gift_reads_the_same_wherever_it_is_quoted(self):
        # One sentence for a payoff (see components.buff_payoff_text), so the
        # card's line, the tile's row and a use's message cannot disagree.
        self.assertEqual(_gift(main.Modifier.BUFF_XMULT),
                         "+0.25 xMult at the start of every run")
        self.assertEqual(_gift(main.Modifier.BUFF_XMULT, 2),
                         "+0.5 xMult at the start of every run")
        self.assertEqual(_gift(main.Modifier.BUFF_REROLL),
                         "1 Reroll card at the start of every run")
        self.assertEqual(_gift(main.Modifier.BUFF_REROLL, 2),
                         "2 Reroll cards at the start of every run")
        self.assertEqual(_gift(main.Modifier.BUFF_CASH),
                         "+$2 at the end of every run")
        self.assertEqual(_gift(main.Modifier.BUFF_CASH, 3),
                         "+$6 at the end of every run")
        # A verb is not a number, so it has no sentence of its own.
        self.assertEqual(_gift(main.Modifier.VERB_BREAK), "")


class XMultPayoffTests(PayoffBuffCase):
    """+xMult banks a factor at the start of every run."""

    def test_it_banks_a_quarter_per_stack(self):
        block = self._block_item()
        card = self._buff(main.Action.PLUS_XMULT)

        self.assertTrue(self._use(card, block))
        self.assertEqual(main.Modifier.stacks(block, main.Modifier.BUFF_XMULT), 1)

        self.game.run_xmult_pending = 1.0
        self.game._apply_item_buffs()

        self.assertAlmostEqual(self.game.run_xmult_pending, 1.25)

    def test_two_stacks_bank_three_quarters(self):
        block = self._block_item()
        card = self._buff(main.Action.PLUS_XMULT, amount=2)
        self.assertTrue(self._use(card, block))

        self.game.run_xmult_pending = 1.0
        self.game._apply_item_buffs()

        self.assertAlmostEqual(self.game.run_xmult_pending, 1.5)

    def test_two_grafts_compound_like_two_cards(self):
        # Each grafted item is its own multiplier, exactly as two xMult cards are
        # (see Game._apply_xmult): 1.25 x 1.25, not 1.5.
        for _ in range(2):
            self.assertTrue(self._use(self._buff(main.Action.PLUS_XMULT),
                                      self._block_item()))

        self.game.run_xmult_pending = 1.0
        self.game._apply_item_buffs()

        self.assertAlmostEqual(self.game.run_xmult_pending, 1.5625)

    def test_it_lands_when_the_run_settles(self):
        block = self._block_item()
        self.assertTrue(self._use(self._buff(main.Action.PLUS_XMULT), block))
        self.game.run_xmult_pending = 1.0
        self.game._apply_item_buffs()
        self.game.score_mult = 10

        self.game._flush_run_xmult()

        self.assertAlmostEqual(self.game.score_mult, 12.5)

    def test_a_whole_card_can_carry_it(self):
        card = self._buff(main.Action.PLUS_XMULT)
        joker = self._card()

        self.assertTrue(self._use(card, joker))

        self.game.run_xmult_pending = 1.0
        self.game._apply_item_buffs()
        self.assertAlmostEqual(self.game.run_xmult_pending, 1.25)


class RerollPayoffTests(PayoffBuffCase):
    """+Reroll deals a Reroll card at the start of every run."""

    def _reroll_cards(self):
        return [item for item in self.game.actions
                if getattr(item, "value", None) == main.Action.REROLL]

    def test_it_deals_a_reroll_card_per_stack(self):
        block = self._block_item()
        card = self._buff(main.Action.PLUS_REROLL, amount=2)

        self.assertTrue(self._use(card, block))
        self.assertEqual(self._reroll_cards(), [])

        self.game._apply_item_buffs()

        self.assertEqual(len(self._reroll_cards()), 2)

    def test_the_cards_are_run_granted(self):
        # They are the RUN's, like a Fresh hit's: a retry or restart takes them
        # back rather than handing them over for free (see _take_back_run_rerolls).
        block = self._block_item()
        self.assertTrue(self._use(self._buff(main.Action.PLUS_REROLL), block))

        self.game._apply_item_buffs()
        made = list(self.game.reroll_cards_run_gain)

        self.assertEqual(len(made), 1)
        self.game._take_back_run_rerolls()

        self.assertEqual(self._reroll_cards(), [])
        self.assertFalse(self.game.owns_item(made[0]))

    def test_a_real_run_start_deals_it(self):
        # The graft pays at the start of EVERY run, from the deck as readily as
        # from the hand (a run needs a START block to release from — see
        # reset_run).
        block = self._block_item()
        self.assertTrue(self._use(self._buff(main.Action.PLUS_REROLL), block))
        self.game._to_deck(block)
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)

        self.assertTrue(self.game.reset_run(False))

        self.assertEqual(len(self._reroll_cards()), 1)


class CashPayoffTests(PayoffBuffCase):
    """+Cash pays in the run's award, at the END of every run."""

    def _award(self):
        self.game.score_total = 10
        self.game.required_score = 10
        self.game.card_cash_run_gain = 0
        self.game.run_cash_gained = 0
        self.game._award_cash()

    def test_it_pays_two_dollars_a_stack(self):
        block = self._block_item()
        self.assertTrue(self._use(self._buff(main.Action.PLUS_CASH, amount=3),
                                  block))
        self.game.cash = 0

        self._award()

        self.assertEqual(self.game.last_run_cash_breakdown["buff"], 6)
        self.assertGreaterEqual(self.game.cash, 6)
        self.assertGreaterEqual(self.game.last_run_cash_gained, 6)

    def test_without_the_buff_the_row_is_empty(self):
        self.game.cash = 0

        self._award()

        self.assertEqual(self.game.last_run_cash_breakdown["buff"], 0)

    def test_it_is_part_of_the_award_a_retry_takes_back(self):
        block = self._block_item()
        self.assertTrue(self._use(self._buff(main.Action.PLUS_CASH), block))
        self.game.cash = 0

        self._award()

        # Every dollar of the award is what a RETRY hands back (see _retry_run),
        # so the buff's share has to be inside it rather than paid on the side.
        self.assertEqual(self.game.last_run_cash_breakdown["buff"], 2)
        self.assertEqual(self.game.last_run_cash_gained, self.game.cash)
        self.assertEqual(self.game.last_run_cash_gained,
                         self.game.cash)

    def test_the_breakdown_row_says_where_it_came_from(self):
        block = self._block_item()
        self.assertTrue(self._use(self._buff(main.Action.PLUS_CASH), block))
        self.game.cash = 0
        self._award()

        rows = dict(self.game._cash_breakdown_rows())

        self.assertIn("+Cash buffs", rows)
        self.assertIn("+Cash buff", rows["+Cash buffs"])

    def test_a_graft_on_a_PLACED_block_pays_in_the_award(self):
        # The same rule as the start-of-run payoffs: a graft on a block standing
        # on the board pays once, through the item it was built from (see
        # Game._buff_carriers). User report: "+mult doesn't work ... on a pipe
        # splitter +mult block".
        item = self._block_item()
        cell = self.game.item_cell(item)
        self.game.selection = [item]
        self.game._refresh_actor()
        self.game._place_block_at(*cell)
        block = self.game.grid[cell]
        self.assertTrue(self._use(self._buff(main.Action.PLUS_CASH), block))
        self.game.cash = 0

        self._award()

        self.assertEqual(self.game.last_run_cash_breakdown["buff"],
                         int(main.MAGNITUDES.BUFF_CASH))


class PayoffBuffRuleTests(PayoffBuffCase):
    """What the three will take, and that their gift rides a save."""

    def test_an_action_can_carry_one(self):
        target = self._buff(main.Action.GRACE)
        card = self._buff(main.Action.PLUS_XMULT)

        self.assertTrue(self.game.is_action_target(target, card))
        self.assertTrue(self._use(card, target))
        self.assertEqual(main.Modifier.stacks(target, main.Modifier.BUFF_XMULT), 1)

    def test_every_gift_rides_through_a_save(self):
        block = self._block_item()
        self.assertTrue(self._use(self._buff(main.Action.PLUS_XMULT), block))
        self.assertTrue(self._use(self._buff(main.Action.PLUS_REROLL), block))
        self.assertTrue(self._use(self._buff(main.Action.PLUS_CASH), block))
        uid = main.components.item_uid(block)

        save_system.save_game(self.game, announce=False)
        fresh = main.Game()
        fresh.title_screen = False
        save_system.load_slot(fresh, self.game.save_slot)

        loaded = [item for item in fresh.owned_items()
                  if main.components.item_uid(item) == uid]
        self.assertEqual(len(loaded), 1, "the buffed item did not load back")
        for modifier in (main.Modifier.BUFF_XMULT, main.Modifier.BUFF_REROLL,
                         main.Modifier.BUFF_CASH):
            self.assertEqual(main.Modifier.stacks(loaded[0], modifier), 1)

    def test_the_family_is_now_nine_units_wide(self):
        # Two start payoffs, four verbs, and the three that finish it: every one
        # of them is a row of Action.BUFFS, so nothing pours a gift the table
        # does not know about.
        self.assertEqual(len(ALL_BUFFS), 9)
        for value in ALL_BUFFS:
            with self.subTest(card=main.Action.name(value)):
                self.assertIn(value, main.Action.BUFFS)
                self.assertIn(value, main.Action.BUFF_TARGET)
                self.assertTrue(main.Action.MAGNITUDE.get(value))
