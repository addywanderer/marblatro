"""The Showman card: 1 in 10 shop and pack options are copies of your own goods.

User request: "Make the 'showman' card do the following: 1 in 10 shop or pack
options are replaced with a random item you own."

The card is a TRANSFORMATION of what the shelf and the packs deal: every option
a shop counter rolls (`Shop.roll_shelf_offer`) and every option a pack deals
(`Shop._roll_pack_option`) asks `Shop._showman_option` first, and with the chance
`MAGNITUDES.SHOWMAN_CHANCE` the option is not rolled at all — it becomes a copy
of one of the player's own items (`Game._showman_copy`).

The same turn removed the one-copy rule the card used to lift (user request:
"remove the one-copy rule"), so the shop and the packs now offer duplicates of
what the player already holds: those tests live where the duplicates do (see
test_shop / test_packs / test_cards).
"""


from tests.game_test_case import *


class ShowmanCase(GameTestCase):
    """A live game with the card to hand and the roll pinned where it matters."""

    def _showman(self):
        card = main.CardItem(main.Card.SHOWMAN,
                             main.Card.PRICES[main.Card.SHOWMAN])
        self.game.cards.append(card)
        self._seat_cards()
        return card

    def _force_swap(self):
        """Pin the 1-in-10 roll to a HIT (below the chance)."""
        return mock.patch("main.random.random",
                          return_value=main.MAGNITUDES.SHOWMAN_CHANCE / 2)

    def _force_miss(self):
        """Pin the roll to a MISS (at the chance, which is a miss)."""
        return mock.patch("main.random.random",
                          return_value=main.MAGNITUDES.SHOWMAN_CHANCE)

    def _own_names(self):
        return {getattr(item, "name", "?") for item in self.game.owned_items()}


class ShowmanDataTests(GameTestCase):
    """The card's line, and the number behind it."""

    def test_the_chance_is_a_magnitude_and_the_line_reads_it_back(self):
        self.assertEqual(main.MAGNITUDES.SHOWMAN_CHANCE, 0.1)
        line = main.Card.description(main.Card.SHOWMAN)
        self.assertIn(f"{main.MAGNITUDES.SHOWMAN_CHANCE:g} shop or pack options",
                      line)
        self.assertIn("a copy of a random item you own", line)
        card = main.CardItem(main.Card.SHOWMAN,
                             main.Card.PRICES[main.Card.SHOWMAN])
        self.assertEqual(main.components.item_magnitude(card, "chance"), 0.1)

    def test_it_is_a_legendary_whole_card(self):
        self.assertEqual(main.Card.rarity_name(main.Card.SHOWMAN), "Legendary")
        self.assertTrue(main.Card.comment(main.Card.SHOWMAN))
        # A whole card: nothing to split, no scorer half, no measured payoff.
        self.assertIsNone(main.components.card_scorer(main.Card.SHOWMAN))


class ShowmanSwapTests(ShowmanCase):
    """The swap itself: when it fires, what it deals, and when it does not."""

    def test_without_the_card_nothing_is_swapped(self):
        with self._force_swap():
            self.assertIsNone(self.game.shop._showman_option())

    def test_a_cut_card_swaps_nothing(self):
        # A Card cutter-disabled card does nothing (see Game._has_card).
        self.game.disabled_card = self._showman()
        with self._force_swap():
            self.assertIsNone(self.game.shop._showman_option())

    def test_the_roll_hits_one_time_in_ten(self):
        self._showman()
        # The chance is the boundary: below it the swap fires, at it the option
        # is dealt as usual. That pins the card's 0.1 magnitude to the roll.
        with mock.patch("main.random.random",
                        return_value=main.MAGNITUDES.SHOWMAN_CHANCE - 1e-9):
            self.assertIsNotNone(self.game.shop._showman_option())
        with mock.patch("main.random.random",
                        return_value=main.MAGNITUDES.SHOWMAN_CHANCE):
            self.assertIsNone(self.game.shop._showman_option())

    def test_a_strengthened_showman_uses_its_new_chance(self):
        card = self._showman()
        self.game.scale_item_magnitudes(card, 1.5, label="Strength")
        self.assertAlmostEqual(card.magnitude("chance"), 0.15)
        with mock.patch("main.random.random", return_value=0.12):
            self.assertIsNotNone(self.game.shop._showman_option())
        with mock.patch("main.random.random", return_value=0.16):
            self.assertIsNone(self.game.shop._showman_option())

    def test_a_hit_deals_a_copy_of_an_item_the_player_owns(self):
        self._showman()
        owned = {getattr(item, "name", "?"): item
                 for item in self.game.owned_items()}
        with self._force_swap():
            swap = self.game.shop._showman_option()

        self.assertIsNotNone(swap)
        source = owned[swap.name]
        self.assertIsNot(swap, source, "the option must be a copy, not the item")
        self.assertEqual(swap.kind, source.kind)
        # A fresh item: it is nobody's yet, and it stands on no square (the
        # shelf or the pack seats it).
        self.assertFalse(self.game.owns_item(swap))
        self.assertIsNone(self.game.item_cell(swap))
        self.assertNotEqual(main.components.item_uid(swap),
                            main.components.item_uid(source))

    def test_a_copy_carries_everything_the_original_does(self):
        # The copy is the game's own "second copy of this offer" door, so a card
        # with a quality and a magnitude comes back as itself rather than as a
        # plain one.
        self._showman()
        jewel = main.make_card_item(main.Card.JOKER, amount=8)
        jewel.quality = main.Quality.GOLDEN
        self.game.cards.append(jewel)
        with mock.patch("main.random.choice", return_value=jewel):
            swap = self.game._showman_copy()

        self.assertEqual(swap.value, main.Card.JOKER)
        self.assertEqual(main.Quality.of(swap), main.Quality.GOLDEN)
        self.assertEqual(swap.amount, 8)
        # ...but it is a new item: no board square and no id of its own.
        self.assertIsNone(self.game.item_cell(swap))
        self.assertIsNone(getattr(swap, "uid", None))

    def test_nothing_is_swapped_when_there_is_nothing_to_offer(self):
        self._showman()
        self.game.toolbox.items.clear()
        self.game.cards = []
        self.game.actions = []
        self.game.tokens = []
        with self._force_swap():
            self.assertIsNone(self.game.shop._showman_option())

    def test_the_level_s_furniture_is_not_offered_back(self):
        # A structure is scenery the level laid out, not shelf stock.
        self._showman()
        door = main.StructureItem(main.Structure.PIT, 0)
        door.is_level_structure = True
        self.game.shop.items.append(door)

        self.assertNotIn(door, self.game._showman_pool())
        with self._force_swap():
            swap = self.game.shop._showman_option()
        self.assertIsNot(swap, door)

    def test_a_unique_item_is_not_offered_back(self):
        # A Start block has no second copy to own (see Game._unique_refusal).
        self._showman()
        start = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.START, 0, 0, "Start Block")
        self.game.toolbox.add(start)
        self.assertIsNotNone(self.game._unique_refusal(start))
        self.assertNotIn(start, self.game._showman_pool())


class ShowmanOfferTests(ShowmanCase):
    """The two places the swap reaches: the shop counter and a pack."""

    def test_a_shop_counter_offer_can_be_a_copy_of_your_own_item(self):
        self._showman()
        with self._force_swap():
            offer = self.game.shop.roll_shelf_offer(3, main.SHOP_ITEM_ROW)

        self.assertIn(offer.name, self._own_names())
        self.assertEqual((offer.col, offer.row),
                         (3, main.SHOP_ITEM_ROW), "the swap takes the cell")
        self.assertFalse(self.game.owns_item(offer))

    def test_a_missed_roll_leaves_the_counter_alone(self):
        self._showman()
        with self._force_miss():
            offer = self.game.shop.roll_shelf_offer(3, main.SHOP_ITEM_ROW)
        # What the counter dealt is its own stock, not a copy of the player's.
        self.assertFalse(self.game.owns_item(offer))

    def test_a_pack_option_can_be_a_copy_of_your_own_item(self):
        self._showman()
        with self._force_swap():
            pack = self.game.shop._roll_pack(main.Pack.CARD, main.Pack.NORMAL)

        self.assertEqual(len(pack.options), main.Pack.SIZE_OPTIONS[
            main.Pack.NORMAL])
        self.assertTrue(pack.options)
        for option in pack.options:
            self.assertIn(option.name, self._own_names())

    def test_a_missed_roll_deals_the_pack_s_own_goods(self):
        self._showman()
        with self._force_miss():
            pack = self.game.shop._roll_pack(main.Pack.CARD, main.Pack.NORMAL)
        self.assertEqual(len(pack.options), main.Pack.SIZE_OPTIONS[
            main.Pack.NORMAL])
        # A card pack deals cards when nothing is swapped in.
        self.assertTrue(all(option.kind == "card" for option in pack.options))

    def test_the_swap_really_happens_about_one_time_in_ten(self):
        # ...and the rate it lands at is the card's, not just its gate: over a
        # pack's worth of options, roughly a tenth are the player's own.
        self._showman()
        random.seed(4242)
        swapped = 0
        options = 0
        for _ in range(400):
            pack = self.game.shop._roll_pack(main.Pack.EFFECT, main.Pack.NORMAL)
            for option in pack.options:
                options += 1
                if self.game.owns_item(option) or option.name in self._own_names():
                    swapped += 1
        share = swapped / options
        self.assertGreater(share, 0.03, share)
        self.assertLess(share, 0.20, share)
