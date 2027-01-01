"""The ten cards that reach the systems the catalogue had nothing for.

The whole-card catalogue covered scores, cash, energy, packs, trials and the
board, but four systems had no card at all: the MARBLES (the tray, the ball pack
a run deals, the marbles a run burns, the rarity ladder), the level's STRUCTURES
and the TOOL ENERGY they are opened with, the new pack SIZE ladder and the Shop
structure's counter, and the hand a run draws. This module covers the ten cards
that fill those gaps — Prospector, Dealer, Contractor, Marble Bag, Attrition,
Tinkerer, Wholesaler, Shopkeeper, Connoisseur and Anchor.

Every number they carry lives in components.py (MAGNITUDES.PROSPECTOR_SIZE_BONUS,
DEALER_DRAWS, CONTRACTOR_STRUCTURES, MARBLE_BAG_COPIES, ATTRITION_MULT,
TINKERER_FREE_USES, WHOLESALER_DISCOUNT, SHOPKEEPER_OFFERS, SHOPKEEPER_REROLLS and
CONNOISSEUR_XMULT), so these tests read the catalogue's own figures rather than
typing them again.
"""

from tests.game_test_case import *


def _own(*values):
    """Card items for the given whole cards, at their catalog prices."""
    return [main.CardItem(value, main.Card.PRICES[value]) for value in values]


def _pack(pack_type, size, options):
    return main.ItemPack(pack_type, size, list(options), 10)


class CatalogueTests(GameTestCase):
    """The ten cards are in the catalogue, priced and tiered like the rest."""

    def test_the_whole_cards_are_in_the_catalogue(self):
        for value in (main.Card.PROSPECTOR, main.Card.DEALER,
                      main.Card.CONTRACTOR, main.Card.MARBLE_BAG,
                      main.Card.ATTRITION, main.Card.TINKERER,
                      main.Card.WHOLESALER, main.Card.SHOPKEEPER,
                      main.Card.CONNOISSEUR, main.Card.ANCHOR):
            with self.subTest(card=main.Card.name(value)):
                self.assertIn(value, main.Card.ORDER)
                self.assertTrue(main.Card.name(value))
                self.assertTrue(main.Card.description(value))
                self.assertTrue(main.Card.comment(value))
                self.assertGreater(main.Card.PRICES[value], 0)
                self.assertIn(value, main.Card.GLYPHS)
                self.assertIn(value, main.Card.COLORS)
                self.assertIsNotNone(main.Card.rarity(value))
                # A whole card: nothing to split it into, nothing to roll.
                self.assertIsNone(components.card_scorer(value))
                self.assertIsNone(components.match_group_card_meta(value))

    def test_their_tiers_are_the_bands_their_prices_put_them_in(self):
        for value in (main.Card.PROSPECTOR, main.Card.DEALER,
                      main.Card.CONTRACTOR, main.Card.MARBLE_BAG,
                      main.Card.ATTRITION, main.Card.TINKERER,
                      main.Card.WHOLESALER, main.Card.SHOPKEEPER,
                      main.Card.CONNOISSEUR, main.Card.ANCHOR):
            with self.subTest(card=main.Card.name(value)):
                self.assertEqual(main.Card.rarity(value),
                                 components.Rarity.from_price(
                                     main.Card.PRICES[value]))

    def test_prospector_dealer_and_contractor_are_underlined_ones(self):
        # User request: "items like prospector, dealer, and contractor should
        # all have magnitudes of 1. if this is already implemented, make sure
        # that in their info boxes, their magnitude is underlined."
        for value in (main.Card.PROSPECTOR, main.Card.DEALER,
                      main.Card.CONTRACTOR):
            with self.subTest(card=main.Card.name(value)):
                item = main.CardItem(value, main.Card.PRICES[value])
                slots = main.components.item_magnitude_slots(item)
                self.assertEqual(len(slots), 1)
                self.assertEqual(main.components.item_magnitude(item,
                                                               slots[0].key), 1)
                line = self.game._describe_item(item)[0][1]
                texts = main.components.magnitude_number_texts(item)
                self.assertTrue(any(
                    main.ui._is_magnitude_word(word, texts)
                    and main.ui._is_magnitude_word(word, {"1"})
                    for word in line.split()), line)

    def test_their_lines_state_the_numbers_from_magnitudes(self):
        self.assertIn("one size bigger",
                      main.Card.description(main.Card.PROSPECTOR))
        self.assertIn(f"{main.MAGNITUDES.DEALER_DRAWS:g} more item",
                      main.Card.description(main.Card.DEALER))
        self.assertIn(f"{main.MAGNITUDES.CONTRACTOR_STRUCTURES:g} more structure",
                      main.Card.description(main.Card.CONTRACTOR))
        self.assertIn(f"{main.MAGNITUDES.MARBLE_BAG_COPIES:g} extra marble",
                      main.Card.description(main.Card.MARBLE_BAG))
        self.assertIn(f"{main.MAGNITUDES.ATTRITION_MULT:g} mult",
                      main.Card.description(main.Card.ATTRITION))
        self.assertIn("first tool use",
                      main.Card.description(main.Card.TINKERER))
        self.assertIn(f"{main.MAGNITUDES.WHOLESALER_DISCOUNT:g}",
                      main.Card.description(main.Card.WHOLESALER))
        self.assertIn(f"{main.MAGNITUDES.SHOPKEEPER_OFFERS:g} more offer",
                      main.Card.description(main.Card.SHOPKEEPER))
        self.assertIn(f"{main.MAGNITUDES.CONNOISSEUR_XMULT:g} xMult",
                      main.Card.description(main.Card.CONNOISSEUR))
        self.assertIn("cannot move",
                      main.Card.description(main.Card.ANCHOR))

    def test_the_measured_ratios_are_the_magnitudes(self):
        # A measured card's ratio IS its magnitude in card units, so the two
        # tables cannot disagree (see MAGNITUDES.CARD_RATIOS).
        self.assertAlmostEqual(
            main.MAGNITUDES.CARD_RATIOS[main.Card.ATTRITION],
            main.MAGNITUDES.ATTRITION_MULT / main.MAGNITUDES.MULT_PER_UNIT)
        self.assertAlmostEqual(
            main.MAGNITUDES.CARD_RATIOS[main.Card.CONNOISSEUR],
            main.MAGNITUDES.CONNOISSEUR_XMULT / main.MAGNITUDES.XMULT_PER_UNIT)
        self.assertEqual(components.named_card_meta(main.Card.ATTRITION)[3],
                         "marbles_spent")
        self.assertEqual(components.named_card_meta(main.Card.CONNOISSEUR)[3],
                         "marble_rarities")

    def test_every_one_of_them_has_its_own_icon_art(self):
        drawings = set()
        for value in (main.Card.PROSPECTOR, main.Card.DEALER,
                      main.Card.CONTRACTOR, main.Card.MARBLE_BAG,
                      main.Card.ATTRITION, main.Card.TINKERER,
                      main.Card.WHOLESALER, main.Card.SHOPKEEPER,
                      main.Card.CONNOISSEUR, main.Card.ANCHOR):
            art = main.ui._whole_card_art(value)
            self.assertGreater(art.get_bounding_rect().width, 0,
                               main.Card.name(value))
            drawings.add(pygame.image.tobytes(art, "RGBA"))
        self.assertEqual(len(drawings), 10)


class ProspectorTests(GameTestCase):
    """Prospector deals the run's ball pack one rung up its ladder."""

    def _ball_pack(self):
        pack = next((item for item in self.game.toolbox.items
                     if getattr(item, "pack_type", None) == "ball"), None)
        self.assertIsNotNone(pack)
        return pack

    def test_the_run_s_ball_pack_is_a_size_bigger(self):
        before = main.BALL_PACK_BASE_SIZE + main.MAGNITUDES.PROSPECTOR_SIZE_BONUS
        self.game.cards = _own(main.Card.PROSPECTOR)
        self._seat_cards()

        pack = self.game._place_ball_pack()

        self.assertEqual(pack.size, before)
        self.assertEqual(len(pack.options), before)
        self.assertEqual(pack.keep, main.BALL_PACK_KEEP)
        # A ball pack's options are the marbles themselves, of any rarity.
        for option in pack.options:
            self.assertEqual(option.kind, "marble")
            self.assertIn(option.value, main.MarbleType.ORDER)

    def test_without_it_the_pack_is_dealt_at_the_base_size(self):
        pack = self.game._place_ball_pack()

        self.assertEqual(pack.size, main.BALL_PACK_BASE_SIZE)
        self.assertEqual(len(pack.options), main.BALL_PACK_BASE_SIZE)

    def test_it_never_deals_past_the_top_of_the_ladder(self):
        # The bonus is clamped, so a card cannot deal a size the ladder has no
        # rung for.
        self.game.cards = _own(main.Card.PROSPECTOR)

        pack = self.game._place_ball_pack()

        self.assertLessEqual(pack.size, main.BALL_PACK_MAX_SIZE)


class DealerTests(GameTestCase):
    """Dealer draws one more item each run."""

    def _own_items(self, count):
        for _ in range(count):
            self.game.toolbox.add(
                main.Component.effect_component(main.Effect.BOUNCY))

    def test_the_hand_is_one_item_wider(self):
        self._own_items(12)
        plain = self.game.hand_size

        self.game.cards = _own(main.Card.DEALER)
        self._seat_cards()

        self.assertEqual(self.game.hand_size,
                         plain + main.MAGNITUDES.DEALER_DRAWS)

    def test_the_draw_really_deals_the_extra_item(self):
        self._own_items(12)
        self.game.cards = _own(main.Card.DEALER)
        self._seat_cards()

        self.game._cycle_deck()

        self.assertEqual(len(self.game.drawn_items()),
                         main.HAND_SIZE + main.MAGNITUDES.DEALER_DRAWS)

    def test_it_stacks_with_foresight(self):
        self._own_items(12)
        self.game.cards = _own(main.Card.DEALER)
        self._seat_cards()
        self.game.foresight_draws = 1

        self.assertEqual(self.game.hand_size,
                         main.HAND_SIZE + 1
                         + main.MAGNITUDES.DEALER_DRAWS)


class ContractorTests(GameTestCase):
    """Contractor lays out one more structure every run."""

    def _level(self):
        self.game.unlocked_cells = set()
        self.game.run_number = 0
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.grid[(0, 10)] = main.Block(0, 10, scorer=main.Scorer.FINISH)
        self.assertTrue(self.game.reset_run(False))
        return self.game

    def test_one_more_structure_than_the_level_authored(self):
        self._level()
        plain = len(self.game.level_structures())

        self.game.cards = _own(main.Card.CONTRACTOR)
        self._seat_cards()
        self.game._place_level_structures(self.game.current_level(), keep=False)

        self.assertEqual(len(self.game.level_structures()),
                         plain + main.MAGNITUDES.CONTRACTOR_STRUCTURES)

    def test_the_extra_structure_is_one_of_the_level_s_own_kinds(self):
        self._level()
        self.game.cards = _own(main.Card.CONTRACTOR)
        self._seat_cards()
        self.game._place_level_structures(self.game.current_level(), keep=False)

        level = self.game.current_level()
        values = [item.value for item in self.game.level_structures()]
        self.assertEqual(len(values), len(level.structures)
                         + main.MAGNITUDES.CONTRACTOR_STRUCTURES)
        for value in values:
            self.assertIn(value, level.structures)

    def test_a_later_layout_pass_does_not_add_another(self):
        # The extra structure is part of the PLAN, so re-laying the level (a
        # run start, an R, a board edit) keeps it instead of adding a second.
        self._level()
        self.game.cards = _own(main.Card.CONTRACTOR)
        self.game._place_level_structures(self.game.current_level(), keep=False)
        counted = len(self.game.level_structures())

        self.game._place_level_structures(self.game.current_level(), keep=True)

        self.assertEqual(len(self.game.level_structures()), counted)

    def test_without_the_card_the_level_lays_out_its_own_four(self):
        self._level()

        self.assertEqual(len(self.game.level_structures()),
                         main.STRUCTURES_PER_RUN)


class MarbleBagTests(GameTestCase):
    """Marble Bag hands over marbles of the rarest type owned, once a level."""

    def _start_level(self, deal=True):
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.grid[(0, 10)] = main.Block(0, 10, scorer=main.Scorer.FINISH)
        self.game.run_number += 1
        self.game._begin_level(deal_pack=deal)
        return self.game

    def test_the_bag_hands_over_the_copies_of_the_rarest_marble(self):
        self.game.cards = _own(main.Card.MARBLE_BAG)
        self._seat_cards()
        self.game.marbles_owned = [main.MarbleType.VANILLA,
                                   main.MarbleType.GLASS_BALL]
        self.game.hole_marble = None
        self.game.sync_marble_column()

        self._start_level()

        copies = main.MAGNITUDES.MARBLE_BAG_COPIES
        self.assertEqual(self.game.marbles_owned.count(main.MarbleType.GLASS_BALL),
                         1 + copies)
        # The tray, the bottom slot and the spent list still add up.
        self.assertEqual(len(self.game.marbles_owned) + (self.game.hole_marble
                                                         is not None),
                         2 + copies)

    def test_without_the_card_nothing_is_handed_over(self):
        self.game.marbles_owned = [main.MarbleType.VANILLA]

        self._start_level()

        self.assertEqual(self.game.marbles_owned, [main.MarbleType.VANILLA])

    def test_an_empty_tray_gets_vanilla(self):
        self.game.cards = _own(main.Card.MARBLE_BAG)
        self._seat_cards()
        self.game.marbles_owned = []

        self._start_level()

        self.assertEqual(self.game.marbles_owned,
                         [main.MarbleType.VANILLA]
                         * main.MAGNITUDES.MARBLE_BAG_COPIES)

    def test_a_full_column_withholds_the_bags_marbles(self):
        # The column's CAPACITY holds on this door too: a bag that cannot fit is
        # withheld rather than spilled (user answer: extras are not handed over).
        self.game.cards = _own(main.Card.MARBLE_BAG)
        self.game.marbles_owned = ([main.MarbleType.VANILLA]
                                   * (main.MARBLE_COLUMN_CAPACITY - 1))
        self.game.hole_marble = main.MarbleType.GLASS_BALL
        self.game.sync_marble_column()

        self._start_level()

        self.assertEqual(self.game._deal_marble_bag(), [])
        self.assertEqual(len(self.game.column_marbles()),
                         main.MARBLE_COLUMN_CAPACITY)

    def test_a_board_edit_does_not_deal_the_bag_again(self):
        # The bag is dealt with the BALL PACK, in the once-per-level block of
        # _begin_level: a board edit and a load both leave it alone, so
        # the card cannot mint marbles by being reset.
        self.game.cards = _own(main.Card.MARBLE_BAG)
        self.game.marbles_owned = [main.MarbleType.VANILLA]
        self._start_level()
        dealt = len(self.game.marbles_owned)

        self.game._begin_level()                # a load / R pass
        self.game._reset_roll_for_edit()        # ...and the edit that follows

        self.assertEqual(len(self.game.marbles_owned), dealt)


class AttritionTests(GameTestCase):
    """Attrition pays mult at the end for the marbles the run has spent."""

    def _finish(self, *values):
        self.game.cards = _own(*values)
        self._seat_cards()
        self.game._apply_cards_on_finish()
        self.game._flush_run_xmult()

    def test_each_spent_marble_pays_its_mult(self):
        self.game.score_mult = 1
        self.game.roll_marbles_spent = [main.MarbleType.VANILLA] * 3

        self._finish(main.Card.ATTRITION)

        self.assertEqual(self.game.score_mult,
                         1 + 3 * main.MAGNITUDES.ATTRITION_MULT)

    def test_a_run_that_spent_nothing_pays_nothing(self):
        self.game.score_mult = 1
        self.game.roll_marbles_spent = []

        self._finish(main.Card.ATTRITION)

        self.assertEqual(self.game.score_mult, 1)

    def test_the_runs_own_spend_is_what_it_counts(self):
        # roll_marbles_spent is the one record of what a run burned (see
        # _spend_roll_marble), and a reset roll takes its marble back out of it.
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.grid[(0, 10)] = main.Block(0, 10, scorer=main.Scorer.FINISH)
        self.game.marbles_owned = [main.MarbleType.VANILLA] * 2
        self.game._load_hole_marble(0)

        self.assertTrue(self.game.start_roll())
        self.assertEqual(main.cards._named_card_units(self.game,
                                                      "marbles_spent"), 1)

        self.assertTrue(self.game.reset_roll())

        self.assertEqual(main.cards._named_card_units(self.game,
                                                      "marbles_spent"), 0)


class TinkererTests(GameTestCase):
    """Tinkerer makes the first tool use of a run free."""

    def _level(self):
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.grid[(0, 10)] = main.Block(0, 10, scorer=main.Scorer.FINISH)
        self.assertTrue(self.game.reset_run(False))
        return self.game

    def _structure(self, cell, value=main.Structure.PIT):
        item = main.StructureItem(value, main.Structure.PRICES[value])
        self.game.toolbox.add(item)
        self.game.ensure_board_cells()
        self.game.set_item_cell(item, cell)
        return item

    def _use(self, tool, structure):
        """Use ``tool`` on ``structure`` the way S does (see _apply_tool)."""
        self.game.toolbox.add(tool)
        self.game.ensure_board_cells()
        self.game.selected_tool = tool
        self.game.selection = [tool, structure]
        return self.game._apply_tool()

    def _shovel(self):
        return main.ToolItem(main.Tool.SHOVEL, main.Tool.PRICES[main.Tool.SHOVEL])

    def test_the_first_tool_use_costs_no_energy(self):
        self._level()
        self.game.cards = _own(main.Card.TINKERER)
        self._seat_cards()
        self.assertEqual(self.game.energy, main.MAX_ENERGY)

        self.assertTrue(self._use(self._shovel(),
                                  self._structure((4, 5))))
        self.assertEqual(self.game.energy, main.MAX_ENERGY)   # it was free

        self.assertTrue(self._use(self._shovel(),
                                  self._structure((6, 5))))
        self.assertEqual(self.game.energy, main.MAX_ENERGY - 1)  # and now it is not

    def test_without_the_card_every_use_costs(self):
        self._level()

        self.assertTrue(self._use(self._shovel(), self._structure((4, 5))))

        self.assertEqual(self.game.energy, main.MAX_ENERGY - 1)

    def test_a_board_edit_does_not_hand_the_free_use_back(self):
        # The same rule the energy bar follows: a board edit is not a new run —
        # it resets the ROLL it invalidated and nothing else (see
        # _reset_roll_for_edit) — so it neither refills the bar nor re-arms the
        # free use.
        self._level()
        self.game.cards = _own(main.Card.TINKERER)
        self._seat_cards()
        self.assertTrue(self._use(self._shovel(), self._structure((4, 5))))
        self.assertTrue(self.game.tinkerer_used)

        self.game._reset_roll_for_edit()

        self.assertTrue(self.game.tinkerer_used)
        self.assertTrue(self._use(self._shovel(), self._structure((6, 5))))
        self.assertEqual(self.game.energy, main.MAX_ENERGY - 1)

    def test_a_new_run_arms_it_again(self):
        # A fresh run lays the level out from the top (reset_run).
        self._level()
        self.game.cards = _own(main.Card.TINKERER)
        self._seat_cards()
        self.assertTrue(self._use(self._shovel(), self._structure((4, 5))))
        self.assertTrue(self.game.tinkerer_used)

        self.assertTrue(self.game.reset_run(False))

        self.assertFalse(self.game.tinkerer_used)
        self.assertEqual(self.game.energy, self.game.max_energy)

    def test_a_brick_that_costs_nothing_does_not_spend_the_free_use(self):
        self._level()
        self.game.cards = _own(main.Card.TINKERER)
        brick = main.ToolItem(main.Tool.BRICK, main.Tool.PRICES[main.Tool.BRICK])
        self.assertEqual(getattr(brick, "energy", 1), 0)

        self.assertTrue(self._use(brick, self._structure((4, 5))))

        self.assertFalse(self.game.tinkerer_used)
        self.assertEqual(self.game.energy, main.MAX_ENERGY)

    def test_the_free_use_rides_through_a_save(self):
        # A load is not a new run, so it must not hand the free use back (the
        # flag rides with the energy bar).
        self._level()
        self.game.cards = _own(main.Card.TINKERER)
        self._seat_cards()
        self.assertTrue(self._use(self._shovel(), self._structure((4, 5))))
        self.assertTrue(self.game.tinkerer_used)

        fresh = main.Game()
        save_system._load_save_data(fresh, save_system._save_data(self.game), 1)

        self.assertTrue(fresh.tinkerer_used)


class WholesalerTests(GameTestCase):
    """Wholesaler takes its discount off every pack size upgrade."""

    def test_a_ball_pack_step_costs_a_quarter_less(self):
        pack = main.roll_ball_pack(size=main.BALL_PACK_BASE_SIZE)
        self.game.toolbox.add(pack)
        self.game.ensure_board_cells()
        self.game.selected_toolbox_item = pack
        plain = main.BALL_PACK_UPGRADE_COSTS[main.BALL_PACK_BASE_SIZE]
        self.assertEqual(self.game.pack_upgrade_cost(pack), plain)

        self.game.cards = _own(main.Card.WHOLESALER)
        self._seat_cards()

        self.assertEqual(
            self.game.pack_upgrade_cost(pack),
            int(plain * (1 - main.MAGNITUDES.WHOLESALER_DISCOUNT)))

    def test_an_item_pack_step_is_discounted_too(self):
        pack = _pack(main.Pack.SHAPE, main.Pack.NORMAL, [])
        self.game.toolbox.add(pack)
        self.game.ensure_board_cells()
        self.game.selected_toolbox_item = pack
        plain = self.game.pack_upgrade_cost(pack)

        self.game.cards = _own(main.Card.WHOLESALER)
        self._seat_cards()

        self.assertEqual(
            self.game.pack_upgrade_cost(pack),
            int(plain * (1 - main.MAGNITUDES.WHOLESALER_DISCOUNT)))

    def test_the_top_of_a_ladder_still_costs_nothing_to_climb(self):
        pack = _pack(main.Pack.CARD, main.Pack.GIGA, [])
        self.game.toolbox.add(pack)
        self.game.ensure_board_cells()
        self.game.cards = _own(main.Card.WHOLESALER)

        self.assertIsNone(self.game.pack_upgrade_cost(pack))


class ShopkeeperTests(GameTestCase):
    """Shopkeeper deals more counter offers, and the first reroll is free."""

    def test_the_counter_deals_the_extra_offers(self):
        self.game.open_shop()
        plain = len(self.game.shop_offers)
        self.game.close_shop()

        self.game.cards = _own(main.Card.SHOPKEEPER)
        self._seat_cards()
        self.game.open_shop()

        self.assertEqual(len(self.game.shop_offers),
                         plain + main.MAGNITUDES.SHOPKEEPER_OFFERS)

    def test_it_hands_over_a_free_reroll(self):
        self.game.cards = _own(main.Card.SHOPKEEPER)
        self._seat_cards()
        self.game.free_rerolls = 0

        self.game.open_shop()

        self.assertEqual(self.game.free_rerolls,
                         main.MAGNITUDES.SHOPKEEPER_REROLLS)
        # The credit is run state, so it is taken back at the next run rather
        # than carried into it (see reset_run).
        self.assertEqual(self.game.free_rerolls_run_gain,
                         main.MAGNITUDES.SHOPKEEPER_REROLLS)
        before = self.game.cash
        self.assertTrue(self.game._reroll_shop_overlay())
        self.assertEqual(self.game.cash, before)      # free

    def test_without_the_card_the_reroll_costs_cash(self):
        self.game.cash = 500
        self.game.open_shop()
        cost = self.game.refresh_cost()
        before = self.game.cash

        self.assertTrue(self.game._reroll_shop_overlay())

        self.assertEqual(self.game.cash, before - cost)

    def test_the_panel_grows_to_hold_them(self):
        # A twelve-offer counter needs a third row: the panel is measured from
        # what was dealt, not from the size of a fresh counter.
        self.game.cards = _own(main.Card.SHOPKEEPER)
        self._seat_cards()
        self.game.open_shop()
        tall = main.ui.shop_panel_rect(self.game)
        tall_rects = main.ui.shop_offer_rects(self.game)
        self.assertEqual(len(tall_rects),
                         main.SHOP_STRUCTURE_OFFERS
                         + main.MAGNITUDES.SHOPKEEPER_OFFERS)
        self.game.close_shop()

        self.game.cards = []
        self.game.open_shop()
        short = main.ui.shop_panel_rect(self.game)
        short_rects = main.ui.shop_offer_rects(self.game)

        self.assertGreater(tall.height, short.height)
        self.assertEqual(len(short_rects), main.SHOP_STRUCTURE_OFFERS)
        # Every offer of either counter is inside its own panel, so none can
        # spill past the overlay.
        for rect in short_rects:
            self.assertTrue(short.contains(rect))
        for rect in tall_rects:
            self.assertTrue(tall.contains(rect))


class ConnoisseurTests(GameTestCase):
    """Connoisseur pays xMult for the marble rarity tiers the player holds."""

    def _start(self, *values):
        """Own the cards, fire the end of the run, and settle the xMult.

        Connoisseur is an xMult card, and an xMult a card pays is a run-end
        calculation (user request: "make all unplayable cards that give xmult
        apply their xmult at the end of the run"), so it pays with the other end
        cards and the bank lands when the run settles (see Game._apply_xmult /
        _flush_run_xmult) — the same two steps Stencil's tests take.
        """
        self.game.cards = _own(*values)
        self._seat_cards()
        self.game.score_mult = 1
        self.game._apply_cards()
        self.game._apply_cards_on_finish()
        self.game._flush_run_xmult()

    def test_each_rarity_tier_adds_its_xmult(self):
        self.game.marbles_owned = [main.MarbleType.VANILLA,        # Common
                                   main.MarbleType.EIGHT_BALL,     # Unusual
                                   main.MarbleType.GLASS_BALL,     # Rare
                                   main.MarbleType.VANILLA]        # Common again

        self._start(main.Card.CONNOISSEUR)

        # Three tiers, one of them twice: the tiers count, the copies do not.
        self.assertAlmostEqual(
            self.game.score_mult,
            1 + 3 * main.MAGNITUDES.CONNOISSEUR_XMULT)

    def test_the_hole_counts_as_owned(self):
        self.game.marbles_owned = [main.MarbleType.VANILLA]
        self.game.hole_marble = main.MarbleType.GLASS_BALL

        self.assertEqual(main.cards.marble_rarity_count(self.game), 2)

    def test_an_empty_tray_pays_nothing(self):
        self.game.marbles_owned = []
        self.game.hole_marble = None

        self._start(main.Card.CONNOISSEUR)

        self.assertEqual(self.game.score_mult, 1)

    def test_every_tier_at_once_is_the_whole_card(self):
        # One marble of every rung of the ladder: five tiers, which is the most
        # the card can ever pay.
        tiers = [main.MarbleType.VANILLA,       # Common
                 main.MarbleType.EIGHT_BALL,    # Unusual
                 main.MarbleType.GLASS_BALL,    # Rare
                 main.MarbleType.FEATHER_BALL,  # Epic
                 main.MarbleType.SUPER_BALL]    # Legendary
        self.game.marbles_owned = list(tiers)
        self.assertEqual(main.cards.marble_rarity_count(self.game),
                         len(main.Rarity.ORDER))

        self._start(main.Card.CONNOISSEUR)

        self.assertAlmostEqual(
            self.game.score_mult,
            1 + len(main.Rarity.ORDER) * main.MAGNITUDES.CONNOISSEUR_XMULT)


class AnchorTests(GameTestCase):
    """Anchor stops every enemy moving: no drifting, no fleeing."""

    def _level(self):
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.grid[(0, 10)] = main.Block(0, 10, scorer=main.Scorer.FINISH)
        self.game.run_active = True
        return self.game

    def test_a_drifter_stays_put(self):
        self._level()
        drifter = main.Enemy(4, 4, main.EnemyType.DRIFTER)
        self.game.grid[(4, 4)] = drifter
        self.game.cards = _own(main.Card.ANCHOR)
        self._seat_cards()
        before = drifter.rect.copy()

        for _ in range(30):
            self.game._update_gondolas(0.05)

        self.assertEqual(drifter.rect, before)
        self.assertEqual(drifter.gondola_travel, 0.0)

    def test_without_it_the_drifter_slides(self):
        self._level()
        drifter = main.Enemy(4, 4, main.EnemyType.DRIFTER)
        self.game.grid[(4, 4)] = drifter
        before = drifter.rect.copy()

        for _ in range(30):
            self.game._update_gondolas(0.05)

        self.assertNotEqual(drifter.rect, before)

    def test_a_coward_cannot_flee(self):
        self._level()
        coward = main.Enemy(4, 4, main.EnemyType.COWARD)
        self.game.grid[(4, 4)] = coward
        marble = self._add_marble()
        marble.position = np.array([coward.rect.centerx - 30.0,
                                    float(coward.rect.centery)])
        before = coward.rect.copy()

        self.game.cards = _own(main.Card.ANCHOR)
        self._seat_cards()
        for _ in range(10):
            self.game._update_enemies(0.5)

        self.assertEqual(coward.rect, before)

    def test_without_it_the_coward_runs(self):
        self._level()
        coward = main.Enemy(4, 4, main.EnemyType.COWARD)
        self.game.grid[(4, 4)] = coward
        marble = self._add_marble()
        marble.position = np.array([coward.rect.centerx - 30.0,
                                    float(coward.rect.centery)])
        before = coward.rect.copy()

        for _ in range(10):
            self.game._update_enemies(0.5)

        self.assertNotEqual(coward.rect, before)
