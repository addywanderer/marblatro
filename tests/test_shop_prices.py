"""Randomized shop prices, per-shop reroll costs, and their deviation tokens.

User request: "for each shop, make each offer have a randomized price in the same
way that effect magnitudes are randomized. Also make that shop's reroll cost
random in the same way. The reroll cost should stay the same for an individual
shop, but may change across shops. Display the increase/decrease of the cost of
an item or reroll below the item/reroll's original cost in the same way an effect
does: red if it increases, green if it is lower than normal."

So a price is rolled by the same draw a magnitude is (see rolling.roll_price),
each offer remembers the catalogue price it rolled from as ``base_price``, the
counter rolls its OWN reroll cost once when it opens, and both differences are
printed under the price they belong to — red dearer, green cheaper, the opposite
colour rule to a magnitude's (see ui._price_deviation_color).
"""

from tests.game_test_case import *


class ShopPriceTests(GameTestCase):
    """A shop's offers and its reroll cost are priced by the magnitude draw."""

    def _open(self):
        """Open the counter on a run with cash and no trial in the way."""
        self.game.trials_enabled = False
        self.game.reroll_discount = 1.0
        self.game.cash = 500
        self.game.open_shop()
        return self.game.shop_offers

    def _priced_offers(self, offers=None):
        """The counter's offers that actually cost something."""
        offers = self.game.shop_offers if offers is None else offers
        return [offer for offer in offers if getattr(offer, "price", 0) > 0]

    def _card(self):
        """A card item with a catalogue price, for the info box's price row."""
        return main.CardItem(main.Card.HOARD, 50)


class RollPriceTests(GameTestCase):
    """rolling.roll_price is the magnitude draw applied to whole dollars."""

    def test_it_rolls_around_the_catalogue_price(self):
        rolls = [main.rolling.roll_price(20) for _ in range(400)]

        self.assertGreater(len(set(rolls)), 5, "the price never varied")
        # One step is a tenth of the price and a wide roll stays inside +/-80%,
        # exactly as a magnitude's does (see rolling.roll_magnitude).
        self.assertGreaterEqual(min(rolls), 1)
        self.assertLessEqual(max(rolls), 36)
        # ...and the bulk of them land near the catalogue price.
        near = [roll for roll in rolls if 14 <= roll <= 26]
        self.assertGreater(len(near), len(rolls) * 0.6)

    def test_a_free_thing_stays_free(self):
        self.assertEqual(main.rolling.roll_price(0), 0)

    def test_it_never_rolls_below_one_dollar(self):
        rolls = [main.rolling.roll_price(1) for _ in range(200)]

        self.assertEqual(min(rolls), 1)
        self.assertTrue(all(isinstance(roll, int) for roll in rolls))

    def test_it_is_a_whole_number_of_dollars(self):
        rolls = [main.rolling.roll_price(15) for _ in range(50)]

        self.assertTrue(all(isinstance(roll, int) for roll in rolls), rolls[:5])
        self.assertTrue(all(float(roll).is_integer() for roll in rolls))


class CounterPriceTests(ShopPriceTests):
    """Every counter offer is priced afresh from its catalogue price."""

    def test_every_priced_offer_rolls_and_remembers_its_catalogue_price(self):
        offers = self._priced_offers(self._open())

        self.assertTrue(offers)
        for offer in offers:
            self.assertGreaterEqual(offer.price, 1, offer.name)
            self.assertGreater(offer.base_price, 0, offer.name)
            # The documented band: a wide roll stays inside +/-80% of the price
            # it was rolled from (see rolling.roll_price).
            self.assertLessEqual(offer.price, offer.base_price * 1.8 + 0.5)

    def test_a_free_offer_stays_free(self):
        # A structure is a free offer, so it has nothing to roll and nothing to
        # compare against: the draw never invents a price for it.
        free = main.PassiveItem(main.Passive.CONCRETE, 0)
        self.assertEqual(free.price, 0)

        self.game._roll_offer_prices([free])

        self.assertEqual(free.price, 0)
        self.assertEqual(free.base_price, 0)
        self.assertEqual(self.game.offer_price_deviation(free), "")

    def test_the_base_price_is_recorded_once_and_never_compounds(self):
        offers = self._priced_offers(self._open())
        bases = [offer.base_price for offer in offers]
        prices = set()
        for _ in range(25):
            for offer in offers:
                self.game._roll_offer_prices([offer])
            prices.add(tuple(offer.price for offer in offers))

        self.assertEqual([offer.base_price for offer in offers], bases)
        self.assertGreater(len(prices), 1, "a re-roll never changed a price")

    def test_rerolling_the_counter_prices_the_new_offers(self):
        self._open()
        self.assertTrue(self.game._reroll_shop_overlay())

        offers = self._priced_offers()
        self.assertTrue(offers)
        self.assertTrue(all(offer.base_price for offer in offers))

    def test_the_discount_and_inflation_still_apply_on_top(self):
        offer = self._priced_offers(self._open())[0]
        self.assertEqual(self.game._buy_price(offer), offer.price)

        self.game.trials_enabled = True
        self.game.current_trial = main.Trial.INFLATION
        self.assertEqual(self.game._buy_price(offer),
                         int(offer.price * 1.5 + 0.5))

    def test_buying_charges_the_rolled_price(self):
        offers = self._open()
        index = next(index for index, offer in enumerate(offers)
                     if getattr(offer, "price", 0) > 0)
        offer = offers[index]
        offer.base_price = offer.price - 5      # $5 dearer than the catalogue
        cash = self.game.cash
        price = self.game._buy_price(offer)

        self.assertTrue(self.game._buy_shop_offer(index))

        self.assertEqual(self.game.cash, cash - price)
        self.assertTrue(self.game.owns_item(offer))

    def test_a_rolled_price_is_what_the_tile_and_the_till_both_read(self):
        offer = self._priced_offers(self._open())[0]
        offer.base_price = offer.price - 4      # the price rolled $4 dearer

        self.assertEqual(self.game.offer_price_deviation(offer), "(+4)")
        # The counter charges the rolled price, not the catalogue one, so the
        # tile's `$price` and the till agree.
        self.assertEqual(self.game._buy_price(offer), offer.price)


class OfferDeviationTests(ShopPriceTests):
    """The token under an offer's price."""

    def test_a_price_on_the_catalogue_value_shows_nothing(self):
        offer = self._priced_offers(self._open())[0]
        offer.price = offer.base_price

        self.assertEqual(self.game.offer_price_deviation(offer), "")

    def test_a_dearer_price_is_a_plus_and_a_cheaper_one_a_minus(self):
        offer = self._priced_offers(self._open())[0]
        offer.price = offer.base_price + 7
        self.assertEqual(self.game.offer_price_deviation(offer), "(+7)")

        offer.price = offer.base_price - 3
        self.assertEqual(self.game.offer_price_deviation(offer), "(-3)")

    def test_an_unrolled_offer_has_no_deviation(self):
        # Anything that was never sold through the counter (a shelf item, a
        # structure) has no base to compare against and says nothing.
        self.assertEqual(self.game.offer_price_deviation(self._card()), "")

    def test_the_deviation_is_a_whole_number_of_dollars(self):
        # The token is rounded to the precision of the number beside it ($20 is
        # written with no decimals), so it always adds up with the price.
        offer = self._priced_offers(self._open())[0]
        offer.base_price = 17
        offer.price = 23

        self.assertEqual(self.game.offer_price_deviation(offer), "(+6)")


class RerollCostTests(ShopPriceTests):
    """The counter's reroll price is rolled once per shop and kept."""

    def test_opening_a_shop_rolls_its_reroll_price(self):
        self._open()

        self.assertGreaterEqual(self.game.shop_reroll_cost, 1)
        self.assertEqual(self.game.refresh_cost(), self.game.shop_reroll_cost)

    def test_the_price_stays_the_same_for_the_whole_shop(self):
        self._open()
        cost = self.game.refresh_cost()
        for _ in range(6):
            self.assertTrue(self.game._reroll_shop_overlay())
            self.assertEqual(self.game.refresh_cost(), cost)

        # ...and it is the price the button names, and what a reroll charges.
        self.assertEqual(self.game.reroll_price_label(), f"REROLL ${cost}")
        cash = self.game.cash
        self.assertTrue(self.game._reroll_shop_overlay())
        self.assertEqual(self.game.cash, cash - cost)

    def test_two_shops_can_price_their_rerolls_differently(self):
        # Enough shops that the catalogue price is one of the rolls whatever the
        # dice happen to be seeded with: the roll is a wide one, so the exact
        # average comes up rarely.
        random.seed(11)
        costs = []
        for _ in range(48):
            self._open()
            costs.append(self.game.shop_reroll_cost)
            self.game.close_shop()

        self.assertGreater(len(set(costs)), 3, costs)
        self.assertIn(main.SHOP_REFRESH_COST, costs)

    def test_with_the_counter_shut_the_ordinary_price_is_charged(self):
        self._open()
        self.game.close_shop()

        self.assertEqual(self.game.refresh_cost(), main.SHOP_REFRESH_COST)
        self.assertEqual(self.game.shop_reroll_deviation(), "")

    def test_a_pack_reroll_costs_the_ordinary_price(self):
        # Only the counter carries a rolled price (see Game.refresh_cost), so a
        # pack opened away from it is charged the catalogue's.
        self._open()
        self.game.shop_reroll_cost = main.SHOP_REFRESH_COST + 6
        self.game.close_shop()

        self.assertEqual(self.game.refresh_cost(), main.SHOP_REFRESH_COST)
        pack = main.ItemPack(main.Pack.RANDOM, main.Pack.SIZE_ORDER[0],
                             [main.ActionItem(main.Action.GRACE, 10)], 10)
        self.game.open_pack = pack
        cash = self.game.cash
        self.assertTrue(self.game._reroll_open_pack())
        self.assertEqual(self.game.cash, cash - main.SHOP_REFRESH_COST)
        self.game.open_pack = None

    def test_the_reroll_deviation_token_follows_the_roll(self):
        self._open()
        self.game.shop_reroll_cost = main.SHOP_REFRESH_COST + 5
        self.assertEqual(self.game.shop_reroll_deviation(), "(+5)")

        self.game.shop_reroll_cost = main.SHOP_REFRESH_COST - 4
        self.assertEqual(self.game.shop_reroll_deviation(), "(-4)")

        self.game.shop_reroll_cost = main.SHOP_REFRESH_COST
        self.assertEqual(self.game.shop_reroll_deviation(), "")

    def test_the_free_reroll_and_the_discount_still_work(self):
        self._open()
        self.game.shop_reroll_cost = 40
        self.game.reroll_discount = 0.5
        self.assertEqual(self.game.refresh_cost(), 20)

        self.game.free_rerolls = 1
        cash = self.game.cash
        self.assertTrue(self.game._reroll_shop_overlay())
        self.assertEqual(self.game.cash, cash)


class PriceDeviationColourTests(GameTestCase):
    """A price's deviation is coloured the other way round from a magnitude's."""

    def test_a_dearer_price_is_red_and_a_cheaper_one_green(self):
        self.assertIs(main.ui._price_deviation_color("(+5)"), main.RED)
        self.assertIs(main.ui._price_deviation_color("(-5)"), main.GREEN)

    def test_nothing_to_show_has_no_colour(self):
        self.assertIsNone(main.ui._price_deviation_color(""))
        self.assertIsNone(main.ui._price_deviation_color(None))

    def test_a_magnitude_keeps_the_opposite_rule(self):
        # The magnitude's own rule is untouched: more mult is better, so a gain is
        # green there (see ui._deviation_color).
        self.assertIs(main.ui._deviation_color("(+2)"), main.GREEN)
        self.assertIs(main.ui._deviation_color("(-2)"), main.RED)


class PriceDeviationDrawingTests(ShopPriceTests):
    """The tokens are really painted, under the price they belong to."""

    def _drawn_deviations(self, draw):
        """Every deviation token ``draw`` asked for a colour for."""
        asked = []
        original = main.ui._price_deviation_color

        def spy(text):
            asked.append(text)
            return original(text)

        with mock.patch.object(main.ui, "_price_deviation_color", spy):
            draw()
        return asked

    def test_the_shop_tile_prints_the_offer_deviation(self):
        offer = self._priced_offers(self._open())[0]
        offer.base_price = offer.price - 6      # $6 dearer than the catalogue

        asked = self._drawn_deviations(
            lambda: main.ui.draw_shop_overlay(self.game))

        self.assertIn("(+6)", asked)

    def test_the_footer_prints_this_shops_reroll_deviation(self):
        self._open()
        self.game.shop_reroll_cost = main.SHOP_REFRESH_COST + 8

        asked = self._drawn_deviations(
            lambda: main.ui.draw_shop_overlay(self.game))

        self.assertIn("(+8)", asked)

    def test_the_tile_prints_its_token_under_the_price(self):
        # The request is that the difference sits BELOW the price it belongs to,
        # so the token must be painted under the last pixel of the price's own
        # line rather than beside or over it.
        offer = self._priced_offers(self._open())[0]
        offer.base_price = offer.price + 5       # cheaper: a green token
        tile = main.ui.shop_offer_rects(self.game)[0]

        self.game.screen.fill((0, 0, 0))
        main.ui.draw_shop_overlay(self.game)

        def pixels(colour):
            return [(px, py)
                    for px in range(tile.left, tile.right)
                    for py in range(tile.top, tile.bottom)
                    if tuple(self.game.screen.get_at((px, py)))[:3]
                    == tuple(colour)[:3]]

        price = pixels(main.YELLOW)
        token = pixels(main.GREEN)
        self.assertTrue(price, "the offer's price was not painted")
        self.assertTrue(token, "the offer's deviation was not painted")
        # The green rolled-magnitude signs sit in the tile's top-right corner;
        # the price's own token is the green ink below the price.
        price_bottom = max(py for _px, py in price)
        below = [(px, py) for px, py in token if py > price_bottom]
        self.assertTrue(below, "the offer's deviation was not below its price")
        self.assertLessEqual(max(py for _px, py in below), tile.bottom)

    def test_an_exact_roll_paints_no_token(self):
        self._open()
        self.game.shop_reroll_cost = main.SHOP_REFRESH_COST
        for offer in self.game.shop_offers:
            if getattr(offer, "price", 0):
                offer.price = offer.base_price

        asked = self._drawn_deviations(
            lambda: main.ui.draw_shop_overlay(self.game))

        self.assertEqual(asked, [])

    def test_a_free_reroll_button_paints_no_token(self):
        # A banked free reroll means the button costs nothing, so there is no
        # price for a deviation to sit under.
        self._open()
        for offer in self.game.shop_offers:
            if getattr(offer, "price", 0):
                offer.price = offer.base_price
        self.game.shop_reroll_cost = main.SHOP_REFRESH_COST + 8
        self.game.free_rerolls = 1

        asked = self._drawn_deviations(
            lambda: main.ui.draw_shop_overlay(self.game))

        self.assertEqual(asked, [])


class InfoBoxPriceRowTests(ShopPriceTests):
    """The info box shows the deviation under the price it belongs to."""

    def test_the_box_grows_by_one_deviation_line(self):
        item = self._card()
        item.base_price = item.price
        flat = main.ui.info_layout(self.game, item, "shop")[1]

        item.base_price = item.price + 5
        tall = main.ui.info_layout(self.game, item, "shop")[1]

        self.assertEqual(tall, flat + 16)

    def test_the_description_rows_start_below_the_deviation(self):
        item = self._card()
        item.base_price = item.price
        rect = pygame.Rect(0, 0, 400, 600)
        flat = main.ui.info_description_rows(self.game, item, rect, "shop")

        item.base_price = item.price - 5
        tall = main.ui.info_description_rows(self.game, item, rect, "shop")

        self.assertEqual([row[2] for row in tall],
                         [row[2] + 16 for row in flat])

    def test_the_token_is_painted_in_the_box(self):
        item = self._card()
        item.base_price = item.price - 3        # $3 dearer than the catalogue
        rect = self.game._info_box_rect(item, "shop")

        self.game.screen.fill((0, 0, 0))
        self.game._draw_item_info(item, "shop", pygame.mouse.get_pos())

        red = [(px, py)
               for py in range(max(0, rect.top), min(main.SCREEN_HEIGHT, rect.bottom))
               for px in range(max(0, rect.left), min(main.SCREEN_WIDTH, rect.right))
               if tuple(self.game.screen.get_at((px, py)))[:3] == main.RED[:3]]
        self.assertTrue(red, "no red price deviation was drawn")


class ShopPriceSaveTests(ShopPriceTests):
    """A bought item keeps the price it was sold at, deviation and all."""

    def test_a_rolled_price_and_its_base_survive_a_save(self):
        self.game.save_slot = 1
        offers = self._open()
        index = next(index for index, offer in enumerate(offers)
                     if getattr(offer, "price", 0) > 0)
        offer = offers[index]
        offer.base_price = offer.price - 9      # $9 dearer than the catalogue
        self.assertTrue(self.game._buy_shop_offer(index))
        self.game.close_shop()
        uid = main.components.item_uid(offer)

        save_system.save_game(self.game, announce=False)
        fresh = main.Game()
        fresh.title_screen = False
        save_system.load_slot(fresh, self.game.save_slot)

        loaded = [item for item in fresh.owned_items()
                  if main.components.item_uid(item) == uid]
        self.assertEqual(len(loaded), 1, "the bought item did not load back")
        self.assertEqual(loaded[0].price, offer.price)
        self.assertEqual(loaded[0].base_price, offer.base_price)
        self.assertEqual(fresh.offer_price_deviation(loaded[0]), "(+9)")

    def test_an_item_never_sold_has_no_base_price(self):
        item = save_system._deserialize_item(save_system._serialize_item(self._card()))

        self.assertIsNone(getattr(item, "base_price", None))
