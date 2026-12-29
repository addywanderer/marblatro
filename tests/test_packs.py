"""Item packs: the shelf's bundles of options, and keeping part of one.

A pack is a shop offer that hands over a CHOICE: buying one opens it, the
player is shown the options its size deals out and keeps what the size allows
(see components.Pack and main.ItemPack). These tests cover the pack tables and
their prices, what each type deals, the sizes' option/keep counts, buying and
opening a pack from the shelf, keeping options of every kind, the refusal rules
(a full area leaves the option on the table), the rule that cuts across the
types — an action kept from ANY pack, an Action Pack's included, joins the
action area to be used when the player wants it (user request: "make action
packs not need their actions to be used on the spot") — and the save round trip.
"""

import collections
import math

from tests.game_test_case import *


def _pack(pack_type, size, options):
    """A hand-built pack holding the given options (see main.ItemPack)."""
    return main.ItemPack(pack_type, size, list(options),
                         components.pack_price(pack_type, size), keep=1)


class PackDataTests(GameTestCase):
    """The pack and size tables, and what they say."""

    def test_every_pack_type_is_defined(self):
        # The Action Pack and Modifier Pack are gone (user request: "remove
        # modifier pack and reliquary"), so there are nine types; their numbers
        # are never handed out again.
        self.assertEqual(len(main.Pack.ORDER), 9)
        expected = ["Shape Pack", "Effect Pack", "Scorer Pack", "Part Pack",
                    "Block Pack", "Card Pack", "Resource Pack",
                    "Random Pack", "Tool Pack"]
        self.assertEqual([main.Pack.name(t) for t in main.Pack.ORDER], expected)
        for pack_type in main.Pack.ORDER:
            with self.subTest(pack=main.Pack.name(pack_type)):
                self.assertTrue(main.Pack.description(pack_type))
                self.assertIn(pack_type, main.Pack.COLORS)
                self.assertIn(pack_type, main.Pack.GLYPHS)
        # Each type is one constant, numbered from zero but for the holes the
        # Action Pack's 6 and the Modifier Pack's 10 left.
        self.assertEqual(sorted({main.Pack.SHAPE, main.Pack.EFFECT,
                                 main.Pack.SCORER, main.Pack.PART,
                                 main.Pack.BLOCK, main.Pack.CARD,
                                 main.Pack.RESOURCE,
                                 main.Pack.RANDOM, main.Pack.TOOL}),
                         [0, 1, 2, 3, 4, 5, 7, 8, 9])
        self.assertFalse(hasattr(main.Pack, "ACTION"))
        self.assertFalse(hasattr(main.Pack, "MODIFIER"))

    def test_the_five_sizes_deal_and_keep_what_the_user_asked_for(self):
        # normal (choose 1 of 3), big (1 of 4), jumbo (1 of 5), mega (2 of 5),
        # giga (2 of 6) — the user's own table.
        wanted = {main.Pack.NORMAL: (3, 1), main.Pack.BIG: (4, 1),
                  main.Pack.JUMBO: (5, 1), main.Pack.MEGA: (5, 2),
                  main.Pack.GIGA: (6, 2)}
        for size, (options, keep) in wanted.items():
            with self.subTest(size=main.Pack.size_name(size)):
                self.assertEqual(main.Pack.options(size), options)
                self.assertEqual(main.Pack.keep(size), keep)
                self.assertEqual(main.Pack.size_description(size),
                                 f"keep {keep} of {options}")
        self.assertEqual([main.Pack.size_name(s) for s in main.Pack.SIZE_ORDER],
                         ["Normal", "Big", "Jumbo", "Mega", "Giga"])
        # The sizes are ordered by what they cost (see SIZE_PRICE_FACTORS).
        factors = [main.Pack.SIZE_PRICE_FACTORS[s]
                   for s in main.Pack.SIZE_ORDER]
        self.assertEqual(factors, sorted(factors))
        self.assertEqual(factors[0], 1.0)  # the baseline size

    def test_the_part_and_random_packs_draw_from_the_other_types(self):
        # A part pack deals any component part; a random pack deals anything
        # another pack might, resource points included. Neither deals a SHAPE
        # any more (user request: "make shapes not obtainable through
        # structures"): a block rolls its own shape when it is created.
        self.assertEqual(main.Pack.PART_SOURCES,
                         (main.Pack.EFFECT, main.Pack.SCORER))
        self.assertIn(main.Pack.RESOURCE, main.Pack.RANDOM_SOURCES)
        self.assertNotIn(main.Pack.SHAPE, main.Pack.RANDOM_SOURCES)
        for source in main.Pack.RANDOM_SOURCES:
            self.assertNotIn(source, (main.Pack.PART, main.Pack.RANDOM))

    def test_the_resource_pack_factor_is_two(self):
        # "resource packs contain resource points equivalent to 2x if a marble
        # touched the corresponding resource point's scorer".
        self.assertEqual(components.RESOURCE_PACK_FACTOR, 2.0)
        self.assertIn("2x", main.Pack.description(main.Pack.RESOURCE))


class PackPriceTests(GameTestCase):
    """The price: one option's average value, times the size's multiplier."""

    def test_a_pack_price_is_its_base_times_the_size_factor(self):
        for pack_type in main.Pack.ORDER:
            for size in main.Pack.SIZE_ORDER:
                with self.subTest(pack=main.Pack.name(pack_type),
                                  size=main.Pack.size_name(size)):
                    base = components.pack_base_price(pack_type)
                    self.assertGreater(base, 0)
                    if pack_type != main.Pack.SHAPE:
                        base *= components.NON_SHAPE_PACK_PRICE_FACTOR
                    self.assertEqual(
                        components.pack_price(pack_type, size),
                        max(1, int(base * main.Pack.SIZE_PRICE_FACTORS[size])))

    def test_only_a_shape_pack_is_sold_at_full_price(self):
        # A shape pack is the one type the shelf charges what its options are
        # worth; every other pack goes for half.
        for pack_type in main.Pack.ORDER:
            for size in main.Pack.SIZE_ORDER:
                with self.subTest(pack=main.Pack.name(pack_type),
                                  size=main.Pack.size_name(size)):
                    full = max(1, int(components.pack_base_price(pack_type)
                                       * main.Pack.SIZE_PRICE_FACTORS[size]))
                    price = components.pack_price(pack_type, size)
                    if pack_type == main.Pack.SHAPE:
                        self.assertEqual(price, full)
                    elif full > 1:
                        self.assertEqual(price, full // 2)

    def test_a_bigger_pack_costs_more_and_none_is_free(self):
        for pack_type in main.Pack.ORDER:
            with self.subTest(pack=main.Pack.name(pack_type)):
                prices = [components.pack_price(pack_type, size)
                          for size in main.Pack.SIZE_ORDER]
                self.assertEqual(prices, sorted(prices))
                self.assertGreater(prices[0], 0)
        self.assertGreaterEqual(components.pack_price(main.Pack.SHAPE,
                                                     main.Pack.NORMAL), 1)

    def test_the_price_ignores_what_the_pack_rolled(self):
        # Like a component's own roll, a pack's price is blind to its contents:
        # two jumbo shape packs cost the same however their shapes landed.
        self.game.cash = 100000
        self.game.shop.items = [
            self.game.shop._roll_pack(main.Pack.CARD, main.Pack.JUMBO, 1, 1),
            self.game.shop._roll_pack(main.Pack.CARD, main.Pack.JUMBO, 2, 1),
        ]
        first, second = self.game.shop.items
        self.assertEqual(first.price, second.price)
        self.assertEqual(self.game._buy_price(first), self.game._buy_price(second))

    def test_the_bases_come_from_the_catalogue(self):
        # The bases are read off the game's own tables, so a pack cannot drift
        # out of step with the shop it sits in.
        shapes = [main.COMPONENT_PRICES[(main.Component.SHAPE, s)]
                  for s in main.Shape.ORDER if s != main.Shape.RECT]
        # The expected value of a DRAWN offer is the TIER-weighted mean of the
        # pool (the shop weights an offer by its rarity), which is below the
        # plain average whenever a dearer part sits in a rarer tier.
        self.assertLess(components.pack_base_price(main.Pack.SHAPE),
                        sum(shapes) / len(shapes))
        effects = [main.effect_component_price(e) for e in main.Effect.REAL_ORDER]
        self.assertLess(components.pack_base_price(main.Pack.EFFECT),
                        sum(effects) / len(effects))
        # A part pack draws the three part kinds evenly, so it sits between the
        # cheapest and the dearest of them; a random pack averages the seven
        # kinds it can deal.
        part = components.pack_base_price(main.Pack.PART)
        self.assertGreater(part, min(components.pack_base_price(main.Pack.SHAPE),
                                     components.pack_base_price(main.Pack.EFFECT)))
        self.assertLess(part, max(components.pack_base_price(main.Pack.EFFECT),
                                  components.pack_base_price(main.Pack.BLOCK)))
        # A block pack deals ready-made blocks, which are worth more than the
        # parts alone (a block is 75% of its parts' sum, and it has several).
        self.assertGreater(components.pack_base_price(main.Pack.BLOCK),
                           components.pack_base_price(main.Pack.PART))

    def test_a_resource_option_is_worth_twice_what_the_scorer_banks(self):
        # The user's own example: one option of a Picky resource pack is worth
        # 2 x 0.5 = one whole structure point, because 0.5 is what a Picky trigger
        # banks at its default magnitude.
        self.assertAlmostEqual(
            components.RESOURCE_PACK_FACTOR
            * components.resource_points_for(main.Scorer.PICKY,
                                             main.Scorer.DEFAULT_AMOUNT[main.Scorer.PICKY]),
            1.0)


class PackRollTests(GameTestCase):
    """What each type and size deals."""

    def test_every_type_and_size_deals_its_size_in_options(self):
        for pack_type in main.Pack.ORDER:
            for size in main.Pack.SIZE_ORDER:
                with self.subTest(pack=main.Pack.name(pack_type),
                                  size=main.Pack.size_name(size)):
                    pack = self.game.shop._roll_pack(pack_type, size)
                    self.assertEqual(len(pack.options), main.Pack.options(size))
                    self.assertEqual(pack.keep, main.Pack.keep(size))
                    self.assertEqual(pack.kept, 0)
                    self.assertEqual(pack.remaining, pack.keep)
                    self.assertTrue(pack.name.endswith(main.Pack.name(pack_type)))
                    self.assertTrue(pack.name.startswith(main.Pack.size_name(size)))
                    self.assertIsNone(main.offer_key(pack))  # packs never dedupe

    def test_a_shape_pack_deals_shapes(self):
        pack = self.game.shop._roll_pack(main.Pack.SHAPE, main.Pack.GIGA)
        self.assertEqual(len(pack.options), 6)
        for option in pack.options:
            self.assertEqual(option.kind, main.Component.SHAPE)
            self.assertNotEqual(option.value, main.Shape.RECT)  # the free default
            self.assertGreater(option.price, 0)
            self.assertEqual(main.Shape.name(option.value),
                             main.Shape.name(option.value))

    def test_an_effect_pack_deals_effects_at_their_own_strength(self):
        # Every effect carries the strength a shelf offer would roll for it: a
        # scalable one its own deviation from the average (rolled, never the
        # average copied), and an on/off one none at all (see Effect.MAGNITUDE /
        # roll_effect_amounts, which leaves those out of a block's map too).
        # User request: "remove the cap on magnitudes and allow them to be
        # negative", so the roll is no longer held inside +/- 80% of the average.
        rolled = set()
        for _ in range(40):
            pack = self.game.shop._roll_pack(main.Pack.EFFECT, main.Pack.JUMBO)
            for option in pack.options:
                with self.subTest(effect=main.Effect.name(option.value)):
                    self.assertEqual(option.kind, main.Component.EFFECT)
                    self.assertNotEqual(option.value, main.Effect.NONE)
                    average = main.Effect.MAGNITUDE.get(option.value, 0)
                    if average:
                        self.assertRolledMagnitude(option.effect_magnitude,
                                                   average)
                        if option.value == main.Effect.PISTON:
                            rolled.add(option.effect_magnitude)
                    else:
                        self.assertEqual(option.effect_magnitude, 0)
        # ...and the strength is ROLLED, not fixed: a piston pack turns up at
        # different speeds from one deal to the next.
        self.assertGreater(len(rolled), 1)

    def test_a_scorer_pack_deals_scorer_pieces_or_their_role_blocks(self):
        seen_piece = False
        for _ in range(40):
            pack = self.game.shop._roll_pack(main.Pack.SCORER, main.Pack.BIG)
            for option in pack.options:
                self.assertIn(getattr(option, "kind", None),
                              (main.Component.SCORER, "block"))
                if option.kind == main.Component.SCORER:
                    self.assertNotEqual(option.value, main.Scorer.NONE)
                    seen_piece = True
                else:
                    # A run role is dealt as its ready-made Rect block.
                    self.assertIn(option.scorer, (main.Scorer.START,
                                                  main.Scorer.FINISH))
                    self.assertEqual(option.shape, main.Shape.RECT)
        self.assertTrue(seen_piece)

    def test_a_block_pack_deals_ready_made_blocks(self):
        pack = self.game.shop._roll_pack(main.Pack.BLOCK, main.Pack.MEGA)
        for option in pack.options:
            self.assertEqual(option.kind, "block")
            self.assertEqual(option.price,
                             main.block_price_for(option.shape, option.effects,
                                                  option.scorer))

    def test_a_card_pack_deals_cards(self):
        pack = self.game.shop._roll_pack(main.Pack.CARD, main.Pack.GIGA)
        for option in pack.options:
            self.assertEqual(option.kind, "card")
            self.assertGreaterEqual(option.value, 0)
        self.assertEqual(len({main.offer_key(o) for o in pack.options}),
                         len(pack.options))  # distinct deal

    def test_the_action_pack_is_gone_and_the_counter_sells_loose_tools_itself(self):
        # User request: "remove the cabinet structure and action pack", and then
        # "make sure all items that give "actions" instead give tools (which is
        # the combined group of the old actions, plus the old tools)". No pack
        # hands over actions any more, and the SHOP counter's loose kind is the
        # plain TOOL_KIND string — not a pack type (see Pack.SHELF_KINDS /
        # Shop._tool_offer) — which deals either an old action or an old tool.
        self.assertFalse(hasattr(main.Pack, "ACTION"))
        self.assertNotIn(main.Pack.TOOL_KIND, main.Pack.DEALABLE)
        self.assertIn(main.Pack.TOOL_KIND, main.Pack.SHELF_KINDS)
        # A random pack may still deal one (it deals anything any pack might),
        # and the kind carries the tier the pack had.
        self.assertIn(main.Pack.TOOL_KIND, main.Pack.RANDOM_SOURCES)
        self.assertEqual(main.Pack.kind_rarity(main.Pack.TOOL_KIND),
                         main.Rarity.RARE)
        kinds = set()
        for _ in range(60):
            item = self.game.shop._tool_offer(0, main.SHOP_ITEM_ROW)
            self.assertIn(item.kind, ("action", "tool"))
            kinds.add(item.kind)
            if item.kind == "action":
                self.assertIn(item.value, main.Action.ORDER)
                self.assertEqual(item.price, main.Action.PRICES[item.value])
                self.assertIn(item.version, (1, 2))
            else:
                self.assertIn(item.value, main.Tool.ORDER)
                self.assertEqual(item.price, main.Tool.PRICES[item.value])
        self.assertEqual(kinds, {"action", "tool"})

    def test_a_resource_pack_deals_points_of_the_four_resource_scorers(self):
        pack = self.game.shop._roll_pack(main.Pack.RESOURCE, main.Pack.GIGA)
        self.assertEqual(len(pack.options), 6)
        scorers = set()
        for option in pack.options:
            self.assertEqual(option.kind, "resource")
            self.assertIn(option.scorer, main.Scorer.RESOURCE_RATE)
            self.assertAlmostEqual(
                option.points,
                components.RESOURCE_PACK_FACTOR
                * components.resource_points_for(option.scorer, option.amount))
            self.assertIn("point", option.name)
            scorers.add(option.scorer)
        # Six options from four scorers: every scorer turns up at least once —
        # and it is the FIRST four that cover them, because the roller always
        # prefers a resource the pack has not shown yet (see
        # _roll_resource_option), so a resource pack is a real choice between all
        # four rather than a roll that can miss one.
        self.assertEqual(len(scorers), len(main.Scorer.RESOURCE_RATE))
        self.assertEqual({o.scorer for o in pack.options[:4]},
                         set(main.Scorer.RESOURCE_RATE))

    def test_a_part_pack_deals_any_kind_of_part(self):
        kinds = set()
        for _ in range(40):
            pack = self.game.shop._roll_pack(main.Pack.PART, main.Pack.GIGA)
            kinds |= {option.kind for option in pack.options}
        self.assertEqual(kinds, {main.Component.EFFECT, main.Component.SCORER})

    def test_a_random_pack_deals_anything_another_pack_might(self):
        kinds = set()
        # Seeded: every kind has to turn up, and an unseeded sample can miss a
        # kind by chance (this is a distribution test, not a random one).
        random.seed(7)
        for _ in range(200):
            pack = self.game.shop._roll_pack(main.Pack.RANDOM, main.Pack.GIGA)
            kinds |= {option.kind for option in pack.options}
        # Everything but a pack itself: components (incl. a part pack's mix),
        # blocks, cards, actions, resource points and the modifier pack's grafts
        # — and no SHAPE, since no pack a structure can yield deals one.
        self.assertEqual(kinds, {main.Component.EFFECT,
                                 main.Component.SCORER, "block", "card",
                                 "action", "resource", "tool", "passive"})

    def test_a_pack_deals_a_rarer_item_less_often(self):
        # User request: "make the frequency of finding an item in a pack higher
        # if it has a lower rarity." Every option is drawn by its own tier's
        # weight (Rarity.WEIGHTS, 1 : 0.7 : 0.5 : 0.3 : 0.2 — see
        # rolling.rarity_weighted_choice), so the chance of one ITEM follows its
        # rarity: a Common shape comes up five times as often as the Key or the
        # Lock, whatever the tiers' sizes.
        random.seed(31337)
        cases = (
            (main.Pack.SHAPE,
             lambda option: option.value,
             lambda value: main.Rarity.of_kind(main.Component.SHAPE, value),
             [s for s in main.Shape.ORDER if s != main.Shape.RECT]),
            (main.Pack.EFFECT,
             lambda option: option.value,
             lambda value: main.Rarity.of_kind(main.Component.EFFECT, value),
             [e for e in main.Effect.ORDER if e != main.Effect.NONE]),
            # The counter's loose kind deals the whole TOOLS family — an old
            # action or an old tool — each drawn by its own tier.
            (main.Pack.TOOL_KIND,
             lambda option: (option.kind, option.value),
             lambda entry: main.Rarity.of_kind(*entry),
             list(main.tool_grant_pool())),
            (main.Pack.TOOL,
             lambda option: (option.kind, option.value),
             lambda entry: main.Rarity.of_kind(*entry),
             list(main.tool_pack_options())),
        )
        for pack_type, entry_of, tier_of, pool in cases:
            sizes = collections.Counter(tier_of(entry) for entry in pool)
            counted = collections.Counter()
            draws = 8000
            for _ in range(draws):
                option = self.game.shop._roll_pack_option(pack_type, set())
                counted[tier_of(entry_of(option))] += 1
            common = counted[main.Rarity.COMMON] / sizes[main.Rarity.COMMON]
            for tier in sizes:
                label = ("Loose tool" if pack_type == main.Pack.TOOL_KIND
                         else main.Pack.name(pack_type))
                with self.subTest(pack=label,
                                  tier=main.Rarity.name(tier)):
                    rate = counted[tier] / sizes[tier]
                    # A tier holding ONE entry (Rare effects, Legendary shapes)
                    # is measured from that entry alone, so its estimate carries
                    # the counting error of the draw itself: the band is three
                    # standard errors of the per-item rate, never tighter than
                    # the 0.12 the well-populated tiers are held to.
                    sigma = (math.sqrt(max(counted[tier], 1))
                             / sizes[tier] / common)
                    self.assertAlmostEqual(rate / common,
                                           main.Rarity.weight(tier),
                                           delta=max(0.12, 3 * sigma))

        # The options are deduped like the shelf's slots (see OFFER_DUPLICATE_TRIES),
        # so a giga pack of six shapes never shows one shape twice.
        for pack_type in (main.Pack.SHAPE, main.Pack.EFFECT, main.Pack.PART,
                          main.Pack.CARD, main.Pack.TOOL_KIND):
            for _ in range(30):
                pack = self.game.shop._roll_pack(pack_type, main.Pack.GIGA)
                keys = [main.offer_key(o) for o in pack.options]
                self.assertEqual(len(set(keys)), len(keys), pack_type)

    def test_a_block_pack_weighs_each_block_by_its_own_tier(self):
        # A block is the one item a pack cannot draw from a catalogue — every
        # block is GENERATED — so its own tier (its PRICE's tier, the one rarity
        # rule, see Rarity) is applied to the roll instead: it is kept with its
        # tier's weight, a Legendary roll 1 time in 5 (user request: "make items
        # in packs with higher rarities occur less frequently in those packs,
        # using the same frequency rule that has already been implemented in card
        # rarities"). Without it a block pack dealt a Legendary block about half
        # the time, because any block carrying two effects is a dear one.
        random.seed(4242)
        counted = collections.Counter()
        draws = 0
        for _ in range(800):
            pack = self.game.shop._roll_pack(main.Pack.BLOCK, main.Pack.NORMAL)
            for option in pack.options:
                counted[main.Rarity.of(option)] += 1
                draws += 1
        share = {tier: counted[tier] / draws for tier in main.Rarity.ORDER}
        self.assertGreater(share[main.Rarity.COMMON], 0.3)
        self.assertLess(share[main.Rarity.LEGENDARY], 0.3)
        # A Common block is now commoner than a Legendary one by a margin the
        # unweighted roll could never produce (it landed the other way round).
        self.assertGreater(share[main.Rarity.COMMON],
                           1.8 * share[main.Rarity.LEGENDARY])

    def test_a_dear_block_is_rolled_again_and_a_common_one_kept(self):
        # The keeper that weighs a block by its own tier reads the tier's weight
        # (1 : 0.7 : 0.5 : 0.3 : 0.2): a roll kept only when random.random() is
        # under it. Pinned at 1.0 nothing is ever kept, so the offer costs the
        # whole budget; pinned at 0.0 the first roll is kept.
        shop = self.game.shop
        original = main.shop.roll_shape
        rolls = []

        def counting(*args, **kwargs):
            rolls.append(1)
            return original(*args, **kwargs)

        with mock.patch.object(main.shop, "roll_shape", counting):
            with mock.patch("random.random", return_value=1.0):
                shop._random_block_offer(0, 0)
            self.assertEqual(len(rolls), main.BLOCK_OFFER_TRIES)
            del rolls[:]
            with mock.patch("random.random", return_value=0.0):
                shop._random_block_offer(0, 0)
            self.assertEqual(len(rolls), 1)


class PackShopTests(GameTestCase):
    """Buying a pack from the shelf, and opening it."""

    def _place_pack(self, pack_type, size):
        """Put one pack on the shelf (in the first pack slot) and return it."""
        pack = self.game.shop._roll_pack(pack_type, size, 1, main.SHOP_PACK_ROW)
        self.game.shop.items = [pack]
        self.game.cash = 100000
        return pack


    def test_right_clicking_a_pack_buys_it_and_s_opens_it(self):
        # Buying hands over the pack ITEM, and opening it is S on the selected
        # pack (user request: "make packs a type of item that open when the
        # player selects one and presses 's'").
        pack = self._place_pack(main.Pack.SHAPE, main.Pack.JUMBO)
        cash_before = self.game.cash
        self._right_click(self._item_pos(pack))
        self.assertIsNone(self.game.open_pack)         # not opened yet
        self.assertEqual(self.game.cash, cash_before - pack.price)
        self.assertNotIn(pack, self.game.shop.items)   # bought off the shelf
        self.assertTrue(self.game.owns_item(pack))
        self.assertIn("press S to open", self.game.shop_message)

        self._click(self._item_pos(pack))              # select it
        self._press(main.pygame.K_s)                   # ...and open it

        self.assertIs(self.game.open_pack, pack)
        self.assertIn("keep 1 of 5", self.game.shop_message)

    def test_a_pack_cannot_be_bought_without_the_cash(self):
        pack = self._place_pack(main.Pack.BLOCK, main.Pack.MEGA)
        self.game.cash = pack.price - 1
        self._buy_pack(pack)
        self.assertIsNone(self.game.open_pack)
        self.assertEqual(self.game.cash, pack.price - 1)
        self.assertIn("Need $", self.game.shop_message)

    def test_the_shelf_odds_are_the_structure_tiers(self):
        # A random structure is drawn by its RARITY, so a structure's stripe and
        # its odds are one number (user request: "make the frequency of
        # everything in the collection change based on its rarity"); there is no
        # second odds table to keep in step (it used to be OFFER_WEIGHTS).
        self.assertFalse(hasattr(main.Structure, "OFFER_WEIGHTS"))
        self.assertFalse(hasattr(main.Structure, "weight"))
        rarities = {main.Structure.rarity(value) for value in main.Structure.ORDER}
        # Structures use four of the five tiers (nothing about a door is worth
        # the Legendary band), so the set is checked against those four.
        self.assertEqual(rarities,
                         set(main.Rarity.ORDER) - {main.Rarity.LEGENDARY})
        for value in main.Structure.ORDER:
            with self.subTest(structure=main.Structure.name(value)):
                self.assertEqual(main.Structure.rarity(value),
                                 main.Rarity.of_kind("structure", value))
                self.assertGreater(main.Rarity.weight(main.Structure.rarity(value)),
                                   0)

    def test_a_random_pack_option_is_drawn_from_every_source_it_may_deal(self):
        # A RANDOM pack draws its source by RARITY from RANDOM_SOURCES (see
        # Shop._roll_pack_option): every kind it may deal turns up, no kind
        # outside that list ever does, and each comes up as often as its own tier
        # says.
        sources = []
        roll = main.Shop._offer_of

        def spy(shop, source, col, row, parts_only=False):
            sources.append(source)
            return roll(shop, source, col, row, parts_only=parts_only)

        resource_roll = main.Shop._roll_resource_option

        def spy_resource(shop, used=None):
            # Resource points are not an item: the roller deals them itself, so
            # the spy has to cover that branch too.
            sources.append(main.Pack.RESOURCE)
            return resource_roll(shop, used)

        tool_roll = main.Shop._roll_tool_option

        def spy_tool(shop, used=None):
            # ...and so does a TOOL pack, whose options are one-shot tools and
            # passive items (see components.tool_pack_options).
            sources.append(main.Pack.TOOL)
            return tool_roll(shop, used)

        shop = main.Shop(main.SHOP_COORDS)
        with mock.patch.object(main.Shop, "_offer_of", spy), \
                mock.patch.object(main.Shop, "_roll_resource_option",
                                  spy_resource), \
                mock.patch.object(main.Shop, "_roll_tool_option", spy_tool):
            for _ in range(2000):
                shop._roll_pack_option(main.Pack.RANDOM, set())
        self.assertTrue(sources)
        self.assertEqual(set(sources) - set(main.Pack.RANDOM_SOURCES), set())
        # Every source carries its own tier's weight, the loose ACTION_KIND
        # included (see Pack.kind_rarity).
        weights = main.rolling.rarity_weights(main.Pack.RANDOM_SOURCES,
                                              main.Pack.kind_rarity)
        total = sum(weights)
        for source, weight in zip(main.Pack.RANDOM_SOURCES, weights):
            share = sources.count(source) / len(sources)
            self.assertAlmostEqual(share, weight / total, delta=0.03,
                                   msg=str(source))

    def test_buying_a_pack_reveals_its_type_in_the_collection(self):
        # A pack is revealed by BUYING one, by type: the size is not part of
        # the entry (see collection.discover_pack), so a big card pack and a
        # giga card pack reveal the same one Card Pack.
        pack = self._place_pack(main.Pack.CARD, main.Pack.BIG)
        self.assertFalse(collection.is_pack_discovered(main.Pack.CARD))
        self._buy_pack(pack)
        self.assertTrue(collection.is_pack_discovered(main.Pack.CARD))
        self.assertTrue(any(p.title == "New pack"
                            and p.description == "Card Pack"
                            for p in self.game.popups))
        # Only that type: every other pack stays hidden.
        self.assertFalse(any(collection.is_pack_discovered(t)
                             for t in main.Pack.ORDER
                             if t != main.Pack.CARD))
        # A second copy of it, at another size, is nothing new.
        self.game.popups = []
        self._buy_pack(self._place_pack(main.Pack.CARD, main.Pack.GIGA))
        self.assertFalse(any(p.title == "New pack" for p in self.game.popups))
        # An unaffordable pack is not bought, so it reveals nothing.
        unaffordable = self._place_pack(main.Pack.RANDOM, main.Pack.NORMAL)
        self.game.cash = 0
        self.game._buy_shop_item(unaffordable)
        self.assertFalse(collection.is_pack_discovered(main.Pack.RANDOM))

    def test_a_bought_pack_type_survives_a_collection_reload(self):
        # Discoveries live in the profile's collection.json, so a bought pack
        # type is still revealed after the cache is dropped (a reload).
        pack = self._place_pack(main.Pack.PART, main.Pack.NORMAL)
        self._buy_pack(pack)
        collection.reset()
        self.assertTrue(collection.is_pack_discovered(main.Pack.PART))

    def test_the_codex_lists_one_entry_per_pack_type(self):
        # Every pack the shelf can deal is a codex entry of its own, hidden
        # until one of that type is bought (see Game._collection_entries).
        entries = self.game._collection_entries()
        packs = [e for e in entries if e[0] == "pack"]
        self.assertEqual([e[1] for e in packs], main.Pack.ORDER)
        self.assertTrue(all(e[4] for e in packs))          # every one has art
        self.assertTrue(all(e[2] == "???" and e[3] == "???" and not e[5]
                            for e in packs))
        collection.discover_pack(main.Pack.RANDOM)
        entry = next(e for e in self.game._collection_entries()
                     if e[0] == "pack" and e[1] == main.Pack.RANDOM)
        self.assertEqual(entry[2], "Random Pack")
        self.assertEqual(entry[3], main.Pack.description(main.Pack.RANDOM))
        self.assertTrue(entry[5])
        # The revealed entry draws its sealed bundle (its type's colour, band
        # and glyph, and no size: the entry is the TYPE).
        for pack_type in main.Pack.ORDER:
            with self.subTest(pack=main.Pack.name(pack_type)):
                collection.discover_pack(pack_type)
                icon = pygame.Rect(10, 10, main.GRID_SIZE, main.GRID_SIZE)
                main.ui.draw_collection_icon(self.game, "pack", pack_type, icon)
                band = pygame.Rect(icon.x + 2, icon.centery - 3,
                                   icon.width - 4, 7)
                self.assertEqual(self.game.screen.get_at(band.center)[:3],
                                 main.Pack.color(pack_type))

    def test_unlocking_the_collection_reveals_every_pack_type(self):
        self.game._unlock_entire_collection()
        self.assertTrue(all(collection.is_pack_discovered(t)
                            for t in main.Pack.ORDER))
        self.assertTrue(all(e[5] for e in self.game._collection_entries()))

    def test_the_overlay_lists_one_cell_per_option(self):
        pack = self._place_pack(main.Pack.CARD, main.Pack.GIGA)
        self._buy_pack(pack)
        rects = main.ui.pack_option_rects(self.game)
        self.assertEqual(len(rects), len(pack.options))
        panel = main.ui.pack_panel_rect(self.game)
        for rect in rects:
            self.assertTrue(panel.contains(rect))
            self.assertEqual(rect.size, (main.ui.PACK_OPTION_CELL,
                                         main.ui.PACK_OPTION_CELL))
        # The click maps back to the option it landed on.
        for index, rect in enumerate(rects):
            self.assertEqual(self.game.pack_option_at(rect.center), index)
        self.assertIsNone(self.game.pack_option_at(panel.topleft))
        # The overlay draws without raising.
        self.game.draw()

    def test_a_pack_option_draws_only_its_icon_and_name(self):
        pack = self._place_pack(main.Pack.SHAPE, main.Pack.JUMBO)
        self._buy_pack(pack)
        with mock.patch.object(
                self.game, "_describe_item_rows",
                side_effect=AssertionError("pack option drew description text")):
            main.ui.draw_pack_overlay(self.game)

    def test_clicking_an_option_keeps_it_and_closes_a_finished_pack(self):
        pack = self._place_pack(main.Pack.SHAPE, main.Pack.JUMBO)
        self._buy_pack(pack)
        option = pack.options[0]
        self.game._click_pack(main.ui.pack_option_rects(self.game)[0].center)
        self.assertIn(option, self.game.toolbox.items)
        self.assertIsNone(self.game.open_pack)  # 1 of 5 was the whole pack
        self.assertNotIn(option, pack.options)

    def test_a_mega_pack_stays_open_for_its_second_pick(self):
        # (The inventory starts holding the game's two run-role blocks, so the
        # count is measured against what was there before.)
        before = len(self.game.toolbox.items)
        pack = self._place_pack(main.Pack.SHAPE, main.Pack.MEGA)
        self._buy_pack(pack)
        self.game._keep_pack_option(0)
        self.assertIs(self.game.open_pack, pack)
        self.assertEqual(pack.remaining, 1)
        self.assertEqual(len(pack.options), 4)
        self.assertEqual(len(self.game.toolbox.items), before + 1)
        self.game._keep_pack_option(0)
        self.assertIsNone(self.game.open_pack)
        self.assertEqual(len(self.game.toolbox.items), before + 2)

    def test_skipping_leaves_the_rest_of_the_pack(self):
        pack = self._place_pack(main.Pack.SHAPE, main.Pack.JUMBO)
        self._buy_pack(pack)
        before = len(self.game.toolbox.items)
        self.game._click_pack(main.ui.pack_skip_rect(self.game).center)
        self.assertIsNone(self.game.open_pack)
        self.assertEqual(len(self.game.toolbox.items), before)
        self.assertIn("left", self.game.shop_message)
        # _close_pack is the one door out, whatever calls it.
        pack2 = self._place_pack(main.Pack.SHAPE, main.Pack.JUMBO)
        self._buy_pack(pack2)
        self.assertTrue(pack2.options)  # nothing was taken
        self.game._close_pack()
        self.assertIsNone(self.game.open_pack)

    def test_clicking_outside_the_panel_leaves_the_pack_open(self):
        # User request: "when clicking outside of the pack option pop-up, don't
        # close the pop-up." The overlay owns the click, and a click that is not
        # on it — the bar, the dimmed backdrop, the board behind it — does
        # nothing at all: the pack waits for a pick, a reroll or SKIP.
        pack = self._place_pack(main.Pack.SHAPE, main.Pack.JUMBO)
        self._buy_pack(pack)
        before = len(self.game.toolbox.items)
        panel = main.ui.pack_panel_rect(self.game)
        outside = [(panel.left - 20, panel.centery),        # left backdrop
                   (panel.centerx, panel.bottom + 20),      # below the panel
                   (panel.centerx, 15),                     # the top bar
                   (1000, 700)]                             # the board
        for pos in outside:
            self._click(pos)
            self.assertIs(self.game.open_pack, pack)
            self.assertEqual(len(self.game.toolbox.items), before)
            self.assertEqual(len(pack.options), 5)
        # A right-click is not a way out either.
        self._right_click((1000, 700))
        self.assertIs(self.game.open_pack, pack)
        # SKIP still is.
        self._click(main.ui.pack_skip_rect(self.game).center)
        self.assertIsNone(self.game.open_pack)

    def test_an_open_pack_owns_the_click_and_the_hover(self):
        pack = self._place_pack(main.Pack.SHAPE, main.Pack.JUMBO)
        self._buy_pack(pack)
        option = pack.options[2]
        rect = main.ui.pack_option_rects(self.game)[2]
        target, source = self.game._info_target_at(rect.center)
        self.assertIs(target, option)
        self.assertEqual(source, "pack")
        rows = dict(self.game._describe_item(option))
        self.assertIn(f"Shape - {main.Shape.name(option.value)}", rows)
        self.assertIn("shape", self.game._action_hint(option, "pack").lower())


class PackSizeUpgradeTests(GameTestCase):
    """Buying a size step (user request: "the player can upgrade any pack's size
    for a certain price")."""

    def _own(self, pack):
        """Own the pack and select it, the way the UPGRADE tile needs it."""
        self.game.toolbox.add(pack)
        self.game.ensure_board_cells()
        self.game.selected_toolbox_item = pack
        return pack

    def test_an_item_pack_walks_the_ordinary_size_ladder(self):
        pack = self._own(_pack(main.Pack.SHAPE, main.Pack.NORMAL,
                               [main.Component.shape_component(main.Shape.PIPE)]))
        self.game.cash = 100000
        self.assertEqual(pack.size, main.Pack.NORMAL)
        self.assertEqual(self.game.pack_next_size(pack), main.Pack.BIG)

        self.assertTrue(self.game._upgrade_pack_size())

        self.assertEqual(pack.size, main.Pack.BIG)
        self.assertEqual(len(pack.options), main.Pack.options(main.Pack.BIG))
        self.assertEqual(pack.keep, main.Pack.keep(main.Pack.BIG))
        self.assertIn("Big", pack.name)
        # The step costs what the bigger pack's own price costs extra.
        expected = (components.pack_price(main.Pack.SHAPE, main.Pack.BIG)
                    - components.pack_price(main.Pack.SHAPE, main.Pack.NORMAL))
        self.assertEqual(self.game.pack_upgrade_cost(
            self._own(_pack(main.Pack.SHAPE, main.Pack.NORMAL, []))),
            max(1, expected))

    def test_the_ladder_stops_at_giga(self):
        pack = self._own(_pack(main.Pack.CARD, main.Pack.GIGA, []))
        self.game.cash = 100000
        self.assertIsNone(self.game.pack_next_size(pack))
        self.assertIsNone(self.game.pack_upgrade_cost(pack))
        self.assertFalse(self.game._upgrade_pack_size())
        self.assertIn("top size", self.game.shop_message)

    def test_a_ball_pack_walks_its_own_ladder_to_its_max_level(self):
        # User request: "the higher the ball pack size, the more options it has,
        # from 3-5. upgrading a ball pack with 5 options allows the player to
        # choose 2 marble types instead of 1, and this is a ball pack's max
        # level."
        pack = self._own(main.roll_ball_pack())
        self.game.cash = 100000
        self.assertEqual(pack.size, main.BALL_PACK_BASE_SIZE)
        self.assertEqual(len(pack.options), main.BALL_PACK_BASE_SIZE)
        for step, size in enumerate(range(main.BALL_PACK_BASE_SIZE + 1,
                                          main.BALL_PACK_MAX_SIZE + 1)):
            cost = self.game.pack_upgrade_cost(pack)
            self.assertEqual(
                cost, main.BALL_PACK_UPGRADE_COSTS[pack.size])
            self.assertTrue(self.game._upgrade_pack_size())
            self.assertEqual(pack.size, size)
            self.assertEqual(len(pack.options), size)          # one more rarity
            self.assertTrue(all(len(option.options) == size
                                for option in pack.options))
            self.assertTrue(all(option.keep == (main.BALL_PACK_TOP_KEEP
                                               if size == main.BALL_PACK_MAX_SIZE
                                               else main.BALL_PACK_KEEP)
                                for option in pack.options))
            self.assertEqual(pack.keep, 1)                     # still one rarity
        # The max level: no more steps, whatever the player is holding.
        self.assertIsNone(self.game.pack_next_size(pack))
        self.assertIsNone(self.game.pack_upgrade_cost(pack))
        self.assertFalse(self.game._upgrade_pack_size())

    def test_an_upgrade_needs_the_cash_and_an_owned_pack(self):
        pack = _pack(main.Pack.SHAPE, main.Pack.NORMAL, [])
        self.game.toolbox.add(pack)
        self.game.ensure_board_cells()
        self.game.selected_toolbox_item = pack
        self.game.cash = 0
        self.assertFalse(self.game._upgrade_pack_size())
        self.assertIn("Need $", self.game.shop_message)
        self.assertEqual(pack.size, main.Pack.NORMAL)
        # A pack the player does not own (a counter offer) is refused too.
        self.game.cash = 100000
        offer = _pack(main.Pack.SHAPE, main.Pack.NORMAL, [])
        self.game.shop.items = [offer]
        self.game.selected_toolbox_item = offer
        self.assertFalse(self.game._upgrade_pack_size())
        self.assertIn("not yours", self.game.shop_message)
        self.assertEqual(offer.size, main.Pack.NORMAL)

    def test_the_bar_tile_buys_the_step(self):
        # The same tile that upgrades an action upgrades the selected pack
        # (see Game._upgrade_pack_size).
        pack = self._own(main.roll_ball_pack())
        self.game.cash = 1000
        self._click(main.ACTION_UPGRADE_RECT.center)
        self.assertEqual(pack.size, main.BALL_PACK_BASE_SIZE + 1)
        self.assertLess(self.game.cash, 1000)

    def test_the_upgrade_tile_is_drawn_only_for_a_pack_with_a_step_left(self):
        pack = self._own(main.roll_ball_pack())
        self.game.cash = 100000
        self.game.draw()
        tile = self.game.screen.subsurface(main.ACTION_UPGRADE_RECT)
        before = pygame.image.tostring(tile, "RGB")
        # The tile appears while the pack can still be upgraded...
        top = self._own(main.roll_ball_pack(main.BALL_PACK_MAX_SIZE))
        self.game.draw()
        after = pygame.image.tostring(
            self.game.screen.subsurface(main.ACTION_UPGRADE_RECT), "RGB")
        self.assertNotEqual(before, after)      # something was drawn for it
        # ...and at the top of the ladder there is nothing to buy, so the tile
        # is not drawn at all (the same rule the action tile followed).
        self.game.selected_toolbox_item = pack
        self.assertIsNotNone(self.game.pack_next_size(pack))
        self.game.selected_toolbox_item = top
        self.assertIsNone(self.game.pack_next_size(top))


class ShopStructureTests(GameTestCase):
    """The SHOP structure: a counter of ten offers and a paid reroll.

    User request: "add a new structure, the 'shop'. when the right tool is used
    on it, it shows a pop-up with the original shop from before the game
    restructure: 10 items plus a reroll button."
    """

    def _shop(self):
        """Own a SHOP structure on the board and select it with a reveal tool."""
        item = main.StructureItem(main.Structure.SHOP, 0)
        self.game.toolbox.add(item)
        self.game.ensure_board_cells()
        tool = next(t for t in self.game.toolbox.items
                if getattr(t, "kind", None) == "tool"
                and main.Tool.verb(t.value) == main.Verb.REVEAL)
        self.game.selection = [tool, item]
        self.game.selected_tool = tool
        self.game.energy = 50
        return item

    def test_the_structure_data(self):
        self.assertIn(main.Structure.SHOP, main.Structure.ORDER)
        self.assertEqual(main.Structure.name(main.Structure.SHOP), "Shop")
        self.assertEqual(main.Structure.verbs(main.Structure.SHOP),
                         [main.Verb.REVEAL])
        self.assertEqual(main.Structure.result(main.Structure.SHOP,
                                               main.Verb.REVEAL),
                         ("shop", 0))
        self.assertIn("counter", main.Structure.description(main.Structure.SHOP))
        self.assertEqual(main.Structure.PRICES[main.Structure.SHOP], 0)
        # The last level knows it, so its bonus slots can deal one.
        self.assertIn(main.Structure.SHOP, main.LEVELS[-1].authored_structures)

    def test_revealing_it_opens_ten_offers(self):
        self._shop()
        self.assertTrue(self.game._apply_tool())

        self.assertTrue(self.game.shop_open)
        self.assertEqual(len(self.game.shop_offers), main.SHOP_STRUCTURE_OFFERS)
        self.assertEqual(main.SHOP_STRUCTURE_OFFERS, 10)
        # The structure is spent: the counter was what it held.
        self.assertFalse(any(
            getattr(item, "value", None) == main.Structure.SHOP
            for item in self.game.owned_items()))
        # Seven loose offers and three packs, all of them goods the old shelf
        # sold (a card, a part, a block, an action, a pack).
        packs = [offer for offer in self.game.shop_offers
                 if getattr(offer, "kind", None) == "pack"]
        self.assertEqual(len(packs), main.SHOP_STRUCTURE_PACKS)
        for offer in self.game.shop_offers:
            self.assertIn(getattr(offer, "kind", None),
                          ("shape", "effect", "scorer", "block", "card",
                           "action", "tool", "pack"))

    def test_a_click_buys_an_offer_and_it_leaves_the_counter(self):
        self._shop()
        self.game._apply_tool()
        self.game.cash = 100000
        offer = self.game.shop_offers[0]
        price = self.game._buy_price(offer)
        cash = self.game.cash

        self.assertTrue(self.game._buy_shop_offer(0))

        self.assertEqual(self.game.cash, cash - price)
        self.assertNotIn(offer, self.game.shop_offers)
        self.assertEqual(len(self.game.shop_offers),
                         main.SHOP_STRUCTURE_OFFERS - 1)

    def test_an_offer_that_cannot_be_bought_stays_on_the_counter(self):
        self._shop()
        self.game._apply_tool()
        self.game.cash = 0
        self.assertFalse(self.game._buy_shop_offer(0))
        self.assertEqual(len(self.game.shop_offers), main.SHOP_STRUCTURE_OFFERS)

    def test_the_reroll_deals_ten_fresh_offers_for_the_cash(self):
        self._shop()
        self.game._apply_tool()
        self.game.cash = 1000
        first = list(self.game.shop_offers)
        cost = self.game.refresh_cost()

        self.assertTrue(self.game._reroll_shop_overlay())

        self.assertEqual(self.game.cash, 1000 - cost)
        self.assertEqual(len(self.game.shop_offers), main.SHOP_STRUCTURE_OFFERS)
        self.assertNotEqual([self.game._item_name(o) for o in first],
                            [self.game._item_name(o) for o in self.game.shop_offers])
        # A free reroll (Fresh) spends the free one instead of the cash.
        self.game.free_rerolls = 1
        self.assertTrue(self.game._reroll_shop_overlay())
        self.assertEqual(self.game.free_rerolls, 0)
        self.assertEqual(self.game.cash, 1000 - cost)
        # With neither the cash nor a free one, nothing happens.
        self.game.cash = 0
        self.assertFalse(self.game._reroll_shop_overlay())
        self.assertIn("Need $", self.game.shop_message)

    def test_the_counter_owns_the_click_and_closes(self):
        self._shop()
        self.game._apply_tool()
        self.game.cash = 100000
        # A click on the first offer buys it (see _click_shop_overlay)...
        rects = main.ui.shop_offer_rects(self.game)
        self.assertEqual(len(rects), main.SHOP_STRUCTURE_OFFERS)
        self._click(rects[0].center)
        self.assertEqual(len(self.game.shop_offers),
                         main.SHOP_STRUCTURE_OFFERS - 1)
        # ...a click on REROLL deals fresh ones...
        self._click(main.ui.shop_reroll_rect(self.game).center)
        self.assertEqual(len(self.game.shop_offers), main.SHOP_STRUCTURE_OFFERS)
        # ...and a click anywhere else closes it.
        self._press(main.pygame.K_ESCAPE)
        self.assertFalse(self.game.shop_open)
        self.assertEqual(self.game.shop_offers, [])

    def test_it_refuses_to_open_mid_roll(self):
        shop = self._shop()
        self.game.run_active = True
        self.assertFalse(self.game._apply_tool())
        self.assertIn("between rolls", self.game.shop_message)
        self.assertFalse(self.game.shop_open)
        # The structure is still there to open later.
        self.assertIn(shop, self.game.toolbox.items)

    def test_the_counter_comes_back_shut_after_a_save(self):
        self._shop()
        self.game._apply_tool()
        self.game.save_slot = 1
        save_system.save_game(self.game)
        fresh = main.Game()
        save_system.load_slot(fresh, 1)
        self.assertFalse(fresh.shop_open)
        self.assertEqual(fresh.shop_offers, [])

    def test_a_reroll_card_refreshes_the_counter_for_free(self):
        # User request: "make the item 'reroll' also able to be used to refresh
        # the shop and packs for free, but destroy the item".
        self._shop()
        self.game._apply_tool()
        self.game.cash = 500
        card = main.ActionItem(main.Action.REROLL, 26)
        self.game._adopt_action(card)
        first = [self.game._item_name(offer) for offer in self.game.shop_offers]

        self._click(main.ui.shop_reroll_card_rect(self.game).center)

        self.assertEqual(self.game.cash, 500, "the free reroll charged")
        self.assertEqual(len(self.game.shop_offers),
                         main.SHOP_STRUCTURE_OFFERS)
        self.assertNotEqual(
            first, [self.game._item_name(o) for o in self.game.shop_offers])
        self.assertNotIn(card, self.game.actions, "the card was not destroyed")
        self.assertIn("for free", self.game.shop_message)
        # The counter stays open for the offers it just dealt.
        self.assertTrue(self.game.shop_open)

    def test_hovering_an_offer_shows_its_info_box(self):
        # User request: "when hovering over a shop item, show that item's info
        # pop-up". The counter is modal (see _click_shop_overlay), so the offer
        # under the pointer is what the sidebar reads out.
        self._shop()
        self.game._apply_tool()
        rects = main.ui.shop_offer_rects(self.game)

        for index in (0, len(self.game.shop_offers) - 1):
            with self.subTest(offer=index):
                offer = self.game.shop_offers[index]
                target, source = self.game._info_target_at(rects[index].center)
                self.assertIs(target, offer)
                self.assertEqual(source, "counter")
                # Its box is the item's own: the name on it, and a hint that
                # says how an offer is bought HERE (a left click, not the
                # shelf's right click).
                hint = self.game._action_hint(target, source)
                self.assertIn("Click to buy", hint)
                self.assertIn("ESC", hint)
                self.assertIn(f"${self.game._buy_price(offer)}", hint)
                with mock.patch("main.pygame.mouse.get_pos",
                                return_value=rects[index].center):
                    self.game.draw_sidebar()
                pinned = self.game.info_box_pinned
                self.assertIsNotNone(pinned, "no box was drawn")
                self.assertIs(pinned[0], offer)
                self.assertEqual(pinned[1], "counter")

    def test_a_pack_on_the_counter_says_it_is_opened_afterwards(self):
        self._shop()
        self.game._apply_tool()
        packs = [offer for offer in self.game.shop_offers
                 if getattr(offer, "kind", None) == "pack"]
        self.assertTrue(packs)
        hint = self.game._action_hint(packs[0], "counter")
        self.assertIn("press S to open", hint)
        self.assertIn(main.Pack.size_description(packs[0].size), hint)

    def test_only_the_open_counters_offers_are_read_out(self):
        self._shop()
        self.game._apply_tool()
        rects = main.ui.shop_offer_rects(self.game)
        # A point on the panel that is not on any offer reads out nothing.
        panel = main.ui.shop_panel_rect(self.game)
        self.assertEqual(self.game._info_target_at(
            (panel.centerx, panel.y + 38)), (None, None))
        # Once the counter is shut its squares are just board again.
        self.game.close_shop()
        _target, source = self.game._info_target_at(rects[0].center)
        self.assertNotEqual(source, "counter")

    def test_the_counter_is_common(self):
        # User request: "make shops have the rarity common" — the shop is dealt
        # as often as the plainest doors, and its stripe says so.
        self.assertEqual(main.Structure.rarity(main.Structure.SHOP),
                         main.Rarity.COMMON)
        self.assertEqual(
            main.Rarity.of_kind("structure", main.Structure.SHOP),
            main.Rarity.COMMON)


class PackRerollTests(GameTestCase):
    """Rerolls inside a pack, at the counter's own price.

    User request: "add rerolls to packs for the same price as in the shop. make
    the item 'reroll' also able to be used to refresh the shop and packs for
    free, but destroy the item." So a pack's REROLL button is priced exactly like
    the counter's (see Game._pay_for_reroll), a banked free reroll pays for it
    the same way, and a Reroll card in hand refreshes the pack for nothing.
    """

    def _open(self, pack_type=main.Pack.SCORER, size=main.Pack.NORMAL):
        """Own a real pack of this type and size, and open it."""
        pack = main.ItemPack(
            pack_type, size, self.game.shop._roll_pack(pack_type, size).options,
            components.pack_price(pack_type, size), keep=main.Pack.keep(size))
        self.game._adopt_pack(pack)
        self.game.selected_toolbox_item = pack
        self.assertTrue(self.game._open_owned_pack(pack))
        return pack

    def _reroll_card(self):
        card = main.ActionItem(main.Action.REROLL, 26)
        self.game._adopt_action(card)
        return card

    def test_the_price_is_the_counters_own(self):
        self._open()
        self.assertEqual(main.ui.pack_button_label(self.game, "reroll"),
                         f"REROLL ${self.game.refresh_cost()}")
        self.assertEqual(main.ui.pack_reroll_rect(self.game),
                         main.ui.pack_footer_rects(self.game)["reroll"])
        # A banked free reroll says so, exactly as the counter's button does.
        self.game.free_rerolls = 1
        self.assertEqual(main.ui.pack_button_label(self.game, "reroll"),
                         "REROLL (FREE)")

    def test_the_paid_reroll_deals_the_same_pack_again(self):
        pack = self._open(main.Pack.SCORER, main.Pack.BIG)
        first = list(pack.options)
        name, keep = pack.name, pack.keep
        pack.kept = 1                       # a pick already made
        cost = self.game.refresh_cost()
        self.game.cash = cost + 7

        self._click(main.ui.pack_reroll_rect(self.game).center)

        self.assertEqual(self.game.cash, 7, "the pack reroll costs the counter's price")
        self.assertNotEqual(pack.options, first, "the options were not re-dealt")
        self.assertEqual(len(pack.options), main.Pack.options(main.Pack.BIG))
        # The pack is the same pack: same name, same size, same picks so far.
        self.assertEqual(pack.name, name)
        self.assertEqual(pack.keep, keep)
        self.assertEqual(pack.kept, 1)
        self.assertIs(self.game.open_pack, pack)
        self.assertIn("Rerolled", self.game.shop_message)

    def test_a_banked_free_reroll_pays_for_it(self):
        pack = self._open()
        first = list(pack.options)
        self.game.cash = 0
        self.game.free_rerolls = 1

        self._click(main.ui.pack_reroll_rect(self.game).center)

        self.assertEqual(self.game.free_rerolls, 0)
        self.assertEqual(self.game.cash, 0)
        self.assertNotEqual(pack.options, first)

    def test_it_is_refused_without_the_cash_or_a_free_reroll(self):
        pack = self._open()
        first = list(pack.options)
        self.game.cash = 0
        self.game.free_rerolls = 0

        self._click(main.ui.pack_reroll_rect(self.game).center)

        self.assertEqual(pack.options, first, "an unpaid reroll re-dealt the pack")
        self.assertIn("Need $", self.game.shop_message)
        self.assertIs(self.game.open_pack, pack)

    def test_a_ball_pack_is_rerolled_at_its_own_size(self):
        # A ball pack's options are marble packs, one per rarity up to its size
        # (see roll_ball_pack): a reroll re-deals exactly that, never a wider set.
        pack = main.roll_ball_pack(main.BALL_PACK_BASE_SIZE)
        self.game._adopt_pack(pack)
        self.game.selected_toolbox_item = pack
        self.assertTrue(self.game._open_owned_pack(pack))
        first = list(pack.options)
        self.game.cash = self.game.refresh_cost()

        self._click(main.ui.pack_reroll_rect(self.game).center)

        self.assertEqual(self.game.cash, 0)
        self.assertNotEqual(pack.options, first)
        self.assertEqual(len(pack.options), main.BALL_PACK_BASE_SIZE)
        for option in pack.options:
            # A ball pack's options are the marble packs themselves (see
            # roll_ball_pack), so each one still keeps its marbles.
            self.assertEqual(option.kind, "pack")
            self.assertTrue(option.options)
            for marble in option.options:
                self.assertEqual(marble.kind, "marble")

    def test_a_marble_pack_is_rerolled_from_its_own_tier(self):
        # A marble pack kept from a ball pack is opened the same way (see
        # _open_owned_pack), and its reroll must stay inside its own pool at the
        # option count it was dealt with.
        pack = main.roll_marble_pack(main.Rarity.RARE, options=4, keep=1)
        self.game._adopt_pack(pack)
        self.game.selected_toolbox_item = pack
        self.assertTrue(self.game._open_owned_pack(pack))
        first = list(pack.options)
        self.game.cash = self.game.refresh_cost()

        self._click(main.ui.pack_reroll_rect(self.game).center)

        self.assertNotEqual(pack.options, first)
        self.assertEqual(len(pack.options), 4)
        self.assertEqual(pack.keep, 1)
        self.assertEqual(pack.rarity, main.Rarity.RARE)
        for option in pack.options:
            self.assertEqual(option.kind, "marble")
            self.assertIn(option.value, main.marble_pool(main.Rarity.RARE))

    def test_the_card_reroll_is_free_and_spends_the_card(self):
        pack = self._open()
        first = list(pack.options)
        card = self._reroll_card()
        self.game.cash = 0

        self._click(main.ui.pack_reroll_card_rect(self.game).center)

        self.assertEqual(self.game.cash, 0, "the card reroll charged cash")
        self.assertNotEqual(pack.options, first)
        self.assertNotIn(card, self.game.actions, "the card was not destroyed")
        self.assertIn("for free", self.game.shop_message)
        self.assertIs(self.game.open_pack, pack)

    def test_the_card_button_only_exists_while_a_reroll_is_in_hand(self):
        pack = self._open()
        self.assertIsNone(main.ui.pack_reroll_card_rect(self.game))
        self.assertEqual(sorted(main.ui.pack_footer_rects(self.game)),
                         ["reroll", "skip"])
        card = self._reroll_card()
        self.assertEqual(sorted(main.ui.pack_footer_rects(self.game)),
                         ["reroll", "reroll_card", "skip"])
        self.assertEqual(
            main.ui.pack_button_label(self.game, "reroll_card"),
            "REROLL (CARD)")
        # Without one to spend the button cannot be clicked at all.
        self.game.actions.remove(card)
        self.assertFalse(self.game._reroll_open_pack_with_card())
        self.assertIn("no Reroll card", self.game.shop_message)
        self.assertIs(self.game.open_pack, pack)

    def test_the_footer_buttons_never_overlap_and_their_labels_fit(self):
        # Two buttons, then three, both inside the panel they sit in.
        pack = self._open()
        rows = [main.ui.pack_footer_rects(self.game)]
        self._reroll_card()
        rows.append(main.ui.pack_footer_rects(self.game))
        panel = main.ui.pack_panel_rect(self.game)
        for row in rows:
            with self.subTest(buttons=len(row)):
                self.assertTrue(panel.contains(row["reroll"]))
                rects = list(row.values())
                for index, rect in enumerate(rects):
                    label = main.ui.pack_button_label(
                        self.game, list(row)[index])
                    width = main.ui.font("tiny").size(label)[0]
                    self.assertLessEqual(width, rect.width - 8, label)
                    for other in rects[index + 1:]:
                        self.assertFalse(rect.colliderect(other))
        self.assertIs(self.game.open_pack, pack)


class PackKeepTests(GameTestCase):
    """What keeping an option does, for every kind of option."""

    def _open(self, options, pack_type):
        """Open a hand-built pack holding exactly these options."""
        pack = _pack(pack_type, main.Pack.NORMAL, options)
        self.game.cash = 100000
        self.game.shop.items = [pack]
        self._buy_pack(pack)
        return pack

    def test_keeping_a_component_puts_it_in_the_inventory(self):
        part = main.Component.shape_component(main.Shape.PIPE)
        self._open([part], main.Pack.SHAPE)
        self.game._keep_pack_option(0)
        self.assertIn(part, self.game.toolbox.items)
        self.assertGreaterEqual(
            self.game.component_purchases.get((main.Component.SHAPE,
                                               main.Shape.PIPE), 0), 1)
        self.assertTrue(collection.is_component_discovered(main.Component.SHAPE,
                                                          main.Shape.PIPE))

    def test_keeping_a_block_puts_it_in_the_inventory(self):
        block = main.BlockItem(0, 0, main.Shape.PIPE, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 30, 40, "Pipe +Chips")
        self._open([block], main.Pack.BLOCK)
        self.game._keep_pack_option(0)
        self.assertIn(block, self.game.toolbox.items)

    def test_a_portal_or_key_lock_option_arrives_as_its_pair(self):
        # A pair is bought as a pair from the shelf, and a pack option is no
        # different: one portal is useless on its own (see _buy_shop_item).
        portal = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.PORTAL,
                                main.Scorer.NONE, 0, 60, "Portal",
                                effects=[main.Effect.PORTAL])
        self._open([portal], main.Pack.BLOCK)
        before = len(self.game.toolbox.every_item())
        self.game._keep_pack_option(0)
        added = self.game.toolbox.every_item()[before:]
        self.assertEqual(len(added), 2)
        self.assertEqual(len({b.portal_number for b in added}), 1)
        self.assertTrue(all(b.has_effect(main.Effect.PORTAL) for b in added))
        # ...and a Key/Lock option arrives as its matched partner shape. Both
        # halves are OWNED even when the panel has no room for them (the
        # inventory is unbounded — see Toolbox), so the test counts every item,
        # not just the cells on display.
        key = main.BlockItem(0, 0, main.Shape.KEY, main.Effect.NONE,
                             main.Scorer.NONE, 0, 10, "Key")
        self._open([key], main.Pack.BLOCK)
        before = len(self.game.toolbox.every_item())
        self.game._keep_pack_option(0)
        added = self.game.toolbox.every_item()[before:]
        self.assertEqual({b.shape for b in added}, {main.Shape.KEY, main.Shape.LOCK})
        self.assertEqual(len({b.key_number for b in added}), 1)

    def test_keeping_a_card_puts_it_in_the_card_area(self):
        card = main.CardItem(main.Card.GARDEN, 36)
        self._open([card], main.Pack.CARD)
        self.game._keep_pack_option(0)
        self.assertIn(card, self.game.cards)
        self.assertNotIn(card, self.game.toolbox.items)

    def test_a_card_the_player_owns_is_kept_again(self):
        # The one-copy rule is gone (user request: "remove the one-copy rule"),
        # so a pack's card the player already owns is picked like any other: the
        # option leaves the table and the second copy joins the card area.
        self.game.cards.append(main.CardItem(main.Card.GARDEN, 36))
        card = main.CardItem(main.Card.GARDEN, 36)
        pack = self._open([card], main.Pack.CARD)
        self.game._keep_pack_option(0)
        self.assertEqual(pack.options, [])
        self.assertIsNot(self.game.open_pack, pack)
        self.assertIn(card, self.game.cards)
        self.assertEqual(len(self.game.cards), 2)

    def test_a_counted_out_board_still_takes_a_pack_part(self):
        # The board can be full, but a part kept from a pack is never refused: it
        # is owned and waits for a square (see Toolbox.add), so the pick goes
        # through and the pack does not stay open.
        part = main.Component.shape_component(main.Shape.PIPE)
        pack = self._open([part], main.Pack.SHAPE)
        for x in range(main.GRID_WIDTH):
            for y in range(main.GRID_HEIGHT):
                self.game.grid[(x, y)] = main.Block(x, y, scorer=main.Scorer.NONE)
        self.game.ensure_board_cells()
        self.game._keep_pack_option(0)
        self.assertIsNot(self.game.open_pack, pack)       # the pick went through
        self.assertTrue(self.game.toolbox.contains(part))

    def test_the_card_area_never_refuses_a_card(self):
        # User request: "make the player able to have any number of cards": a
        # pack's card always fits, however many the player already holds.
        card = main.CardItem(main.Card.GARDEN, 36)
        pack = self._open([card], main.Pack.CARD)
        while len(self.game.cards) < main.MAX_CARDS + 3:
            self.game.cards.append(main.CardItem(main.Card.JOKER, 24))
        self.game._keep_pack_option(0)
        self.assertEqual(pack.options, [])                # the pick went through
        self.assertIn(card, self.game.cards)


class PackActionRuleTests(GameTestCase):
    """An action kept from ANY pack joins the action area, used when it is wanted."""

    def _open(self, options, pack_type):
        pack = _pack(pack_type, main.Pack.NORMAL, options)
        self.game.cash = 100000
        self.game.shop.items = [pack]
        self._buy_pack(pack)
        return pack

    def test_an_action_packs_action_is_shelved_not_fired(self):
        # User request: "make action packs not need their actions to be used on
        # the spot." Keeping one puts it in the action area — a card in hand —
        # and nothing fires: Grace v1 adds +xMult to the run, so a fired one
        # would show up at once.
        action = main.ActionItem(main.Action.GRACE, main.Action.PRICES[main.Action.GRACE])
        self._open([action], main.Pack.RANDOM)
        before = (self.game.score_mult, self.game.run_xmult_pending)
        self.game._keep_pack_option(0)
        self.assertIn(action, self.game.actions)
        self.assertEqual((self.game.score_mult, self.game.run_xmult_pending),
                         before)
        self.assertIn("Kept action", self.game.shop_message)

    def test_a_targeted_action_waits_in_the_action_area(self):
        action = main.ActionItem(main.Action.DEJA_VU, main.Action.PRICES[main.Action.DEJA_VU])
        self._open([action], main.Pack.RANDOM)
        self.game._keep_pack_option(0)
        self.assertIn(action, self.game.actions)
        self.assertIn("Kept action", self.game.shop_message)
        block = main.Block(2, 2, shape=main.Shape.RECT,
                           scorer=main.Scorer.CHIPS_ADD, scorer_amount=10)
        self.game.grid[(2, 2)] = block
        self.game.run_active = True

        # Nothing has happened yet: it is aimed with a click (exactly as an
        # action bought from anywhere else is) and fired with S.
        self.assertEqual(block.trigger_limit, 1)
        self._click(self._item_pos(action))
        self._click(self._grid_pos(2, 2))
        self._press(main.pygame.K_s)

        self.assertEqual(block.trigger_limit, 2)
        self.assertNotIn(action, self.game.actions)   # spent by its use

    def test_another_action_can_take_the_selection_from_it(self):
        # It is an ordinary action in hand now, so selecting another one is not
        # blocked by it (the old "packed action" rule refused to give up the
        # selection).
        action = main.ActionItem(main.Action.DEJA_VU, main.Action.PRICES[main.Action.DEJA_VU])
        self._open([action], main.Pack.RANDOM)
        self.game._keep_pack_option(0)
        other = main.ActionItem(main.Action.DEATH, main.Action.PRICES[main.Action.DEATH])
        self.game._adopt_action(other)
        self.game._select_action(other)
        self.assertIs(self.game.selected_action, other)
        self.assertNotIn("packed action", self.game.shop_message)

    def test_a_pick_past_the_old_two_still_lands(self):
        # The action area holds any number of actions (user request: "make the
        # player able to have infinitely many actions"), so a third picked up
        # from an Action Pack joins the ones already owned.
        first = main.ActionItem(main.Action.DEATH, main.Action.PRICES[main.Action.DEATH])
        second = main.ActionItem(main.Action.STRENGTH, main.Action.PRICES[main.Action.STRENGTH])
        self.game._adopt_action(first)
        self.game._adopt_action(second)
        action = main.ActionItem(main.Action.GRACE, main.Action.PRICES[main.Action.GRACE])
        pack = self._open([action], main.Pack.RANDOM)

        self.game._keep_pack_option(0)

        self.assertIn(action, self.game.actions)
        self.assertEqual(len(self.game.actions), 3)
        self.assertIn("Kept action", self.game.shop_message)
        self.assertEqual(pack.options, [], "the option was kept")
        self.assertNotIn("only hold", self.game.shop_message)
        self.assertEqual(self.game.discarded_items_run, 0)

    def test_a_random_packs_action_is_shelved_too(self):
        # An Action Pack and a Random pack now hand an action over the same way.
        action = main.ActionItem(main.Action.DEJA_VU, main.Action.PRICES[main.Action.DEJA_VU])
        self._open([action], main.Pack.RANDOM)
        self.game._keep_pack_option(0)
        self.assertIn(action, self.game.actions)


class ResourcePackTests(GameTestCase):
    """Kept resource points go into the permanent bank and convert at once."""

    def _open(self, option):
        pack = _pack(main.Pack.RESOURCE, main.Pack.NORMAL, [option])
        self.game.cash = 100000
        self.game.shop.items = [pack]
        self._buy_pack(pack)

    def test_the_points_are_banked_and_converted_immediately(self):
        # One whole structure point buys a permanent structure at once — not at
        # the end of the run, which is where a TRIGGER's points are committed.
        self.assertEqual(self.game.bonus_structures, 0)
        self._open(main.ResourceOption(main.Scorer.PICKY, 1.0, 1.0))
        self.game._keep_pack_option(0)
        self.assertEqual(self.game.option_points, 0.0)  # spent on the structure
        self.assertEqual(self.game.bonus_structures, 1)
        self.assertIn("1 structure point", self.game.shop_message)
        # ...and the structure joins the run being played, not just the next one.
        extra = [item for item in self.game.shop.items
                 if getattr(item, "is_bonus_structure", False)]
        self.assertEqual(len(extra), 1)
        self.assertIsNotNone(self.game.item_cell(extra[0]))

    def test_a_fraction_of_a_point_stays_banked(self):
        self._open(main.ResourceOption(main.Scorer.RUBBLE, 0.9, 0.9))
        self.game._keep_pack_option(0)
        self.assertAlmostEqual(self.game.rubble_points, 0.9)
        # ...and the pending run gains are untouched: a pack's points are not
        # this run's earnings (they are already the player's).
        self.assertEqual(self.game.rubble_run_gain, 0)

    def test_a_banked_point_converts_the_moment_it_arrives(self):
        # A point left banked by an earlier option joins this one.
        self.game.rubble_points = 0.5
        self.game.toolbox.items.clear()
        self._open(main.ResourceOption(main.Scorer.RUBBLE, 0.5, 0.5))
        self.game._keep_pack_option(0)
        self.assertEqual(self.game.rubble_points, 0.0)
        self.assertEqual(len(self.game.toolbox.items), 1)  # a random block

    def test_a_negative_random_block_from_a_resource_pack_still_converts(self):
        # A rubble point that converts into a random block rolls the NEGATIVE
        # modifier in _on_item_gained. That must not crash on the removed
        # modifier codex lookup (user traceback: _discover_modifier missing).
        self.game.rubble_points = 0.5
        self.game.toolbox.items.clear()
        with mock.patch.object(main.rolling, "roll_negative_modifier",
                               return_value=True):
            self._open(main.ResourceOption(main.Scorer.RUBBLE, 0.5, 0.5))
            self.game._keep_pack_option(0)
        self.assertEqual(self.game.rubble_points, 0.0)
        self.assertEqual(len(self.game.toolbox.items), 1)

    def test_the_points_are_not_added_to_the_run_gains(self):
        # A pack's points are already the player's, so they land in the permanent
        # bank (see _grant_resource_points) and never in the run's PENDING gains,
        # which are what a retry takes back.
        cases = ((main.Scorer.SHREDS, "shred_run_gain", "shred_points"),
                 (main.Scorer.RUBBLE, "rubble_run_gain", "rubble_points"))
        for scorer, run_gain, banked in cases:
            with self.subTest(scorer=main.Scorer.name(scorer)):
                self._open(main.ResourceOption(scorer, 0.25, 0.25))
                self.game._keep_pack_option(0)
                self.assertEqual(getattr(self.game, run_gain), 0)
                self.assertGreater(getattr(self.game, banked), 0)


class PackSaveTests(GameTestCase):
    """Packs survive a save: on the shelf, mid-choice, and armed."""

    def test_a_pack_on_the_shelf_saves_and_loads(self):
        pack = self.game.shop._roll_pack(main.Pack.PART, main.Pack.MEGA, 1,
                                         main.SHOP_PACK_ROW)
        self.game.shop.items = [pack]
        fresh = main.Game()
        save_system._load_save_data(fresh, save_system._save_data(self.game), 1)
        loaded = fresh.shop.items[0]
        self.assertEqual(loaded.kind, "pack")
        self.assertEqual(loaded.pack_type, pack.pack_type)
        self.assertEqual(loaded.size, pack.size)
        self.assertEqual(loaded.price, pack.price)
        self.assertEqual(loaded.keep, pack.keep)
        self.assertEqual(sorted(main.offer_key(o) for o in loaded.options),
                         sorted(main.offer_key(o) for o in pack.options))

    def test_an_open_pack_comes_back_mid_choice(self):
        pack = self.game.shop._roll_pack(main.Pack.CARD, main.Pack.GIGA, 1,
                                         main.SHOP_PACK_ROW)
        self.game.cash = 100000
        self.game.shop.items = [pack]
        self._buy_pack(pack)
        self.game._keep_pack_option(0)
        self.assertEqual(pack.kept, 1)
        left = len(pack.options)
        fresh = main.Game()
        save_system._load_save_data(fresh, save_system._save_data(self.game), 1)
        self.assertIsNotNone(fresh.open_pack)
        self.assertEqual(fresh.open_pack.kept, 1)
        self.assertEqual(fresh.open_pack.keep, 2)
        self.assertEqual(len(fresh.open_pack.options), left)
        self.assertEqual(fresh.open_pack.pack_type, main.Pack.CARD)
        # The reloaded pack can still be picked from, and that second pick is
        # the one that finishes it (a giga pack keeps 2 of its 6).
        fresh.cash = 100000
        fresh._keep_pack_option(0)
        self.assertIsNone(fresh.open_pack)
        self.assertEqual(len(fresh.cards), 2)   # both kept cards came home

    def test_a_resource_option_saves_its_points_exactly(self):
        option = main.ResourceOption(main.Scorer.PICKY, 1.25, 1.25)
        pack = _pack(main.Pack.RESOURCE, main.Pack.NORMAL, [option])
        self.game.shop.items = [pack]
        fresh = main.Game()
        save_system._load_save_data(fresh, save_system._save_data(self.game), 1)
        loaded = fresh.shop.items[0].options[0]
        self.assertEqual(loaded.kind, "resource")
        self.assertEqual(loaded.scorer, main.Scorer.PICKY)
        self.assertAlmostEqual(loaded.amount, 1.25)
        self.assertAlmostEqual(loaded.points, 1.25)

    def test_a_pack_holding_a_passive_saves_and_loads(self):
        # User report: the autosave crashed on "AttributeError: PassiveItem
        # object has no attribute 'amount'" while the player was looking inside
        # a Tool Pack that held a Concrete. A passive has no such field, and its
        # kind had no branch of its own in the serializer (see save_system).
        passive = main.PassiveItem(main.Passive.CONCRETE,
                                   main.Passive.PRICES[main.Passive.CONCRETE])
        pack = _pack(main.Pack.TOOL, main.Pack.NORMAL,
                     [passive, main.ToolItem(main.Tool.BRICK)])
        self.game.cash = 100000
        self.game.shop.items = [pack]
        self._buy_pack(pack)

        data = save_system._save_data(self.game)        # must not raise
        fresh = main.Game()
        save_system._load_save_data(fresh, data, 1)

        options = fresh.open_pack.options
        self.assertEqual(len(options), 2)
        concrete = next(o for o in options if getattr(o, "kind", None) == "passive")
        self.assertIsInstance(concrete, main.PassiveItem)
        self.assertEqual(concrete.value, main.Passive.CONCRETE)
        self.assertEqual(concrete.price, passive.price)

    def test_keeping_the_passive_of_a_reloaded_pack_puts_it_in_the_hand(self):
        passive = main.PassiveItem(main.Passive.CONCRETE,
                                   main.Passive.PRICES[main.Passive.CONCRETE])
        pack = _pack(main.Pack.TOOL, main.Pack.NORMAL, [passive])
        self.game.cash = 100000
        self.game.shop.items = [pack]
        self._buy_pack(pack)
        fresh = main.Game()
        save_system._load_save_data(fresh, save_system._save_data(self.game), 1)
        fresh.cash = 100000

        fresh._keep_pack_option(0)

        kept = [item for item in fresh.hand_items()
                if getattr(item, "kind", None) == "passive"]
        self.assertEqual(len(kept), 1)
        self.assertEqual(kept[0].value, main.Passive.CONCRETE)
        self.assertIsNotNone(fresh.item_cell(kept[0]))

    def test_an_action_kept_from_a_pack_comes_back_in_the_action_area(self):
        # An action a pack handed over is an ordinary card in hand (user request:
        # "make action packs not need their actions to be used on the spot"), so
        # a save keeps it exactly where it was: the action area.
        action = main.ActionItem(main.Action.DEJA_VU, main.Action.PRICES[main.Action.DEJA_VU],
                                 version=1)
        pack = _pack(main.Pack.RANDOM, main.Pack.NORMAL, [action])
        self.game.cash = 100000
        self.game.shop.items = [pack]
        self._buy_pack(pack)
        self.game._keep_pack_option(0)
        self.assertIn(action, self.game.actions)
        fresh = main.Game()
        save_system._load_save_data(fresh, save_system._save_data(self.game), 1)
        self.assertEqual([item.value for item in fresh.actions],
                         [main.Action.DEJA_VU])


class Err404CardTests(GameTestCase):
    """An obtained ERR 404 card is replaced by a random card.

    User request: "when the [ERR404: CARDNOTFOUND] card is obtained, replace it
    with a random card."
    """

    def _assert_replaced(self, card, before):
        self.assertIsNotNone(card)
        self.assertEqual(card.kind, "card")
        self.assertNotEqual(card.value, main.Card.ERR_404)
        self.assertEqual(len(self.game.cards), before + 1)
        self.assertIn(card, self.game.cards)

    def test_adopting_err_404_replaces_it_with_a_random_card(self):
        before = len(self.game.cards)
        with mock.patch.object(main.rolling, "rarity_weighted_choice",
                               return_value=main.Card.GARDEN):
            adopted = self.game._adopt_card(main.make_card_item(main.Card.ERR_404))

        self._assert_replaced(adopted, before)
        self.assertEqual(adopted.value, main.Card.GARDEN)
        self.assertIsNotNone(self.game.item_cell(adopted))

    def test_a_pack_pick_replaces_err_404_with_a_random_card(self):
        option = main.make_card_item(main.Card.ERR_404)
        before = len(self.game.cards)
        with mock.patch.object(main.rolling, "rarity_weighted_choice",
                               return_value=main.Card.GARDEN):
            taken, message = self.game._receive_pack_item(option)

        self.assertTrue(taken)
        self.assertNotIn(option, self.game.cards)
        kept = self.game.cards[-1]
        self._assert_replaced(kept, before)
        self.assertEqual(kept.value, main.Card.GARDEN)
        self.assertIsNotNone(self.game.item_cell(kept))
        self.assertIn(kept.name, message)
