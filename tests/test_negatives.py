"""The NEGATIVE modifier, and magnitudes that may roll below zero.

User request: "remove the cap on magnitudes and allow them to be negative. Then,
make all items have a 3% chance to have the "negative" modifier: all of that
item's magnitudes are multiplied by -2, unless it would break that item (ex.
don't multiply the "lucky" scorer's probability of giving +20 mult by -2 because
that would make no sense, and don't multiply the "satoru gojo"s magnitude of 2x
every marble obtained by -2 because multiplying every marble by -4 makes no
sense, instead just multiply it by 2).

The idea of this is that if the player has both negative chips and mult, they
will multiply to a positive number and the game will still function, creating
tension because the player needs either both or neither of them to be negative."

Two halves: the ROLL (an uncapped magnitude may land below zero at all — see
tests/test_runs.py for the distribution) and the MODIFIER (an item born
negative has its score payoffs turned round and everything else doubled).
"""

import random

from tests.game_test_case import *


class NegativeChanceTests(GameTestCase):
    """The 3% roll, and the line between 'paid backwards' and 'doubled'."""

    def test_the_chance_is_three_percent(self):
        # User request: "make all items have a 3% chance to have the "negative"
        # modifier". (The generic suite rolls it never — see game_test_case —
        # so this puts the real chance back for itself.)
        self.assertAlmostEqual(main.NEGATIVE_CHANCE, 0.03)
        random.seed(2024)
        rolling = main.rolling
        old = rolling.NEGATIVE_CHANCE
        rolling.NEGATIVE_CHANCE = main.NEGATIVE_CHANCE
        try:
            items = [main.PassiveItem(main.Passive.CONCRETE,
                                      main.Passive.PRICES[main.Passive.CONCRETE])
                     for _ in range(2000)]
            hits = sum(1 for item in items if rolling.roll_negative_modifier(item))
        finally:
            rolling.NEGATIVE_CHANCE = old
        self.assertGreater(hits / len(items), 0.02)
        self.assertLess(hits / len(items), 0.045)
        # Every hit is a Concrete paid the other way (-60 chips) and every miss
        # is a Concrete left exactly as it was rolled.
        hit = [item for item in items
               if main.Modifier.has(item, main.Modifier.NEGATIVE)]
        miss = [item for item in items
                if not main.Modifier.has(item, main.Modifier.NEGATIVE)]
        self.assertEqual(len(hit), hits)
        self.assertTrue(all(item.amount == main.components.scale_magnitude(
            main.MAGNITUDES.CONCRETE_CHIPS, main.NEGATIVE_FACTOR)
                            for item in hit))
        self.assertTrue(all(item.amount == main.MAGNITUDES.CONCRETE_CHIPS
                            for item in miss))

    def test_the_factors_are_the_balanced_ones(self):
        # User request: "set NEGATIVE_FACTOR to -6, keep NEGATIVE_DOUBLE_FACTOR
        # the same". Six is what makes a pivot to two negatives pay: the score
        # is the PRODUCT of chips and mult, so a pivot only beats playing the
        # same items positive once the flipped magnitudes have cancelled the
        # base (30 chips / 4 mult) ? and at 6x one negative block each side
        # leaves 150 chips and 20 mult, where two positive blocks leave 60 and 8.
        self.assertEqual(main.NEGATIVE_FACTOR, -6.0)
        self.assertEqual(main.NEGATIVE_DOUBLE_FACTOR, 2.0)
        self.assertEqual(main.NEGATIVE_CHANCE, 0.03)
        # What the player is told follows the same two numbers.
        text = main.Modifier.description(main.Modifier.NEGATIVE)
        self.assertIn(f"{main.NEGATIVE_FACTOR:g}", text)
        self.assertIn(f"{main.NEGATIVE_DOUBLE_FACTOR:g}", text)

    def test_the_roll_is_made_once_per_item(self):
        # An item that has been rolled keeps what it rolled: the 3% is spent the
        # moment the item is made (see Shop._offer_of / Game._on_item_gained),
        # and a second pass over the same item is a no-op.
        rolling = main.rolling
        old = rolling.NEGATIVE_CHANCE
        rolling.NEGATIVE_CHANCE = 1.0        # every item comes out negative
        try:
            item = main.PassiveItem(main.Passive.CONCRETE,
                                    main.Passive.PRICES[main.Passive.CONCRETE])
            self.assertTrue(rolling.roll_negative_modifier(item))
            once = item.amount
            self.assertFalse(rolling.roll_negative_modifier(item))
        finally:
            rolling.NEGATIVE_CHANCE = old
        self.assertEqual(item.amount, once)
        self.assertEqual(main.Modifier.stacks(item, main.Modifier.NEGATIVE), 1)

    def test_an_item_with_no_magnitude_is_never_negative(self):
        # There is nothing on a shape, a structure or a pack for the modifier to
        # do, so it is never written on one.
        rolling = main.rolling
        old = rolling.NEGATIVE_CHANCE
        rolling.NEGATIVE_CHANCE = 1.0
        try:
            for item in (main.Component.shape_component(main.Shape.PIPE),
                         main.StructureItem(main.Structure.PIT, 0),
                         main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                                        main.Scorer.START, 0, 50, "Start Block",
                                        effects=[])):
                self.assertFalse(rolling.roll_negative_modifier(item),
                                 type(item).__name__)
                self.assertFalse(main.Modifier.has(item, main.Modifier.NEGATIVE))
        finally:
            rolling.NEGATIVE_CHANCE = old


    def test_a_shelf_offer_is_rolled_when_it_is_dealt(self):
        # Shop._offer_of is the one door every shelf offer and pack option comes
        # through, so the roll is made there: with the chance forced to 1 every
        # offer that HAS a magnitude comes out negative and marked.
        rolling = main.rolling
        old = rolling.NEGATIVE_CHANCE
        rolling.NEGATIVE_CHANCE = 1.0
        offers = []
        try:
            for source in (main.Pack.SCORER, main.Pack.BLOCK, main.Pack.EFFECT,
                           main.Pack.CARD, main.Pack.TOOL_KIND):
                for _ in range(30):
                    offers.append(self.game.shop._offer_of(source, 0, 0))
        finally:
            rolling.NEGATIVE_CHANCE = old
        marked = [offer for offer in offers
                  if main.Modifier.has(offer, main.Modifier.NEGATIVE)]
        self.assertTrue(marked, "no shelf offer was rolled")


class NegativeMagnitudeTests(GameTestCase):
    """What the modifier does to the numbers an item carries."""

    def _negative(self, item):
        """Make ``item`` negative by hand (the roll is off in this suite)."""
        self.assertTrue(main.negate_item_magnitudes(item))
        main.Modifier.add(item, main.Modifier.NEGATIVE, 1)
        return item

    def _card(self, value):
        """A whole card at its CATALOGUE magnitudes.

        Built as a CardItem rather than through make_card_item: a card a door
        deals rolls its magnitudes now (see rolling.roll_item_magnitudes), and
        these tests pin the negation rule to the catalogue's own numbers.
        """
        return main.CardItem(value, main.Card.PRICES.get(value, 20))

    def _block(self, scorer, amount, effects=(), effect_amounts=None):
        return main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE, scorer,
                              amount, 20, "Block", effects=list(effects),
                              effect_amounts=dict(effect_amounts or {}))

    def test_a_score_payoff_is_paid_the_other_way(self):
        # +Chips and +Mult are the numbers the run's total is built from, so a
        # negative block SUBTRACTS what a positive one adds, several times over:
        # 30 chips becomes NEGATIVE_FACTOR x 30, 4 mult NEGATIVE_FACTOR x 4.
        chips = self._negative(self._block(main.Scorer.CHIPS_ADD, 30))
        mult = self._negative(self._block(main.Scorer.MULT_ADD, 4))
        self.assertEqual(chips.scorer_amount,
                         main.components.scale_magnitude(30, main.NEGATIVE_FACTOR))
        self.assertEqual(mult.scorer_amount,
                         main.components.scale_magnitude(4, main.NEGATIVE_FACTOR))
        self.assertLess(chips.scorer_amount, 0)
        self.assertLess(mult.scorer_amount, 0)
        # ...and the same for a rate: a Quick block pays its mult a px/s the
        # other way.
        quick = self._negative(self._block(main.Scorer.QUICK, 0.01))
        self.assertAlmostEqual(quick.scorer_amount, -0.01 * abs(main.NEGATIVE_FACTOR))

    def test_a_chance_or_a_count_is_doubled_instead(self):
        # "unless it would break that item": a Parts block that handed over -2
        # components, a Fresh block that dealt -2 cards or a Drill block that
        # unlocked -4 board units is not an item any more — those numbers are
        # DOUBLED instead (2, 2 and 4).
        parts = self._negative(self._block(main.Scorer.PARTS, 1))
        fresh = self._negative(self._block(main.Scorer.FRESH, 1))
        drill = self._negative(self._block(main.Scorer.DRILL, 2))
        double = main.NEGATIVE_DOUBLE_FACTOR
        self.assertEqual(parts.scorer_amount, main.components.scale_magnitude(1, double))
        self.assertEqual(fresh.scorer_amount, main.components.scale_magnitude(1, double))
        self.assertEqual(drill.scorer_amount, main.components.scale_magnitude(2, double))

    def test_luckys_chances_double_while_its_payoffs_flip(self):
        # The request's own example: "don't multiply the "lucky" scorer's
        # probability of giving +20 mult by -2 because that would make no
        # sense". The two CHANCES double (0.33 -> 0.66, 0.11 -> 0.22) while the
        # two PAYOFFS are paid the other way (20 mult and $40 times
        # NEGATIVE_FACTOR).
        lucky = self._negative(self._block(main.Scorer.LUCKY, 0))
        self.assertAlmostEqual(
            main.components.item_magnitude(lucky, "mult"),
            main.components.scale_magnitude(main.MAGNITUDES.LUCKY_MULT, main.NEGATIVE_FACTOR))
        self.assertAlmostEqual(
            main.components.item_magnitude(lucky, "cash"),
            main.components.scale_magnitude(main.MAGNITUDES.LUCKY_CASH, main.NEGATIVE_FACTOR))
        self.assertAlmostEqual(
            main.components.item_magnitude(lucky, "chance_mult"),
            main.components.scale_magnitude(main.MAGNITUDES.LUCKY_MULT_CHANCE,
                                 main.NEGATIVE_DOUBLE_FACTOR))
        self.assertAlmostEqual(
            main.components.item_magnitude(lucky, "chance_cash"),
            main.components.scale_magnitude(main.MAGNITUDES.LUCKY_CASH_CHANCE,
                                 main.NEGATIVE_DOUBLE_FACTOR))

    def test_a_multiplier_on_a_count_is_doubled(self):
        # The other example in the request: "don't multiply the "satoru gojo"s
        # magnitude of 2x every marble obtained by -2 because multiplying every
        # marble by -4 makes no sense, instead just multiply it by 2".
        gojo = self._negative(self._card(main.Card.SATORU_GOJO))
        self.assertEqual(main.components.item_magnitude(gojo, "multiplier"), 4)
        # A price fraction and the total-score exponent are structural too: the
        # inverse price factor is divided by the negative's doubling (0.6 -> 0.3).
        mineshaft = self._negative(self._card(main.Card.MINESHAFT))
        self.assertAlmostEqual(
            main.components.item_magnitude(mineshaft, "price"), 0.3)
        inferno = self._negative(self._card(main.Card.INFERNO))
        self.assertAlmostEqual(
            main.components.item_magnitude(inferno, "exponent"), 0.14)

    def test_an_effect_strength_is_doubled_never_negated(self):
        # A piston at -3000 px/s or a portal good for -20 rows is not a weaker
        # item, it is nonsense: EVERY effect strength doubles instead (and an
        # effect's second magnitude — a Yeetus chase clock — with it).
        piston = self._negative(self._block(
            main.Scorer.CHIPS_ADD, 30, effects=[main.Effect.PISTON],
            effect_amounts={main.Effect.PISTON: 1500}))
        self.assertEqual(piston.scorer_amount,      # the scorer still flips
                         main.components.scale_magnitude(30, main.NEGATIVE_FACTOR))
        self.assertEqual(piston.effect_amounts[main.Effect.PISTON], 3000)
        yeetus = self._negative(self._block(
            main.Scorer.CHIPS_ADD, 30, effects=[main.Effect.YEETUS],
            effect_amounts={main.Effect.YEETUS: 200}))
        self.assertEqual(yeetus.effect_amounts[main.Effect.YEETUS], 400)
        self.assertAlmostEqual(
            main.components.item_magnitude(
                yeetus, main.components.effect_time_key(main.Effect.YEETUS)), 1.0)

    def test_a_passive_and_a_payoff_card_flip_their_score_numbers(self):
        # A Concrete pays chips at the start of every run, so it is a payoff
        # (-60 chips); a Bounty pays cash, so it is one too (-$24).
        concrete = self._negative(main.PassiveItem(
            main.Passive.CONCRETE, main.Passive.PRICES[main.Passive.CONCRETE]))
        self.assertEqual(concrete.amount, main.components.scale_magnitude(
            main.MAGNITUDES.CONCRETE_CHIPS, main.NEGATIVE_FACTOR))
        bounty = self._negative(self._card(main.Card.BOUNTY))
        self.assertEqual(
            main.components.item_magnitude(bounty, "cash"),
            main.components.scale_magnitude(main.MAGNITUDES.BOUNTY_CASH,
                                 main.NEGATIVE_FACTOR))

    def test_the_line_is_drawn_by_what_a_magnitude_is(self):
        # One function answers for every slot: a score payoff is signed, an
        # effect strength is not, an override list names the cards whose unit
        # only reads like one (see magnitude_is_signed).
        chips = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 30, 20, "Block")
        slots = {slot.key: slot for slot in
                 main.components.item_magnitude_slots(chips)}
        self.assertTrue(main.magnitude_is_signed(chips, slots["amount"]))
        piston = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                                main.Scorer.CHIPS_ADD, 30, 20, "Block",
                                effects=[main.Effect.PISTON],
                                effect_amounts={main.Effect.PISTON: 1500})
        slots = {slot.key: slot for slot in
                 main.components.item_magnitude_slots(piston)}
        self.assertFalse(main.magnitude_is_signed(
            piston, slots[f"effect:{main.Effect.PISTON}"]))


class NegativePlayTests(GameTestCase):
    """The tension the request asks for: negative chips x negative mult."""

    def _run_start(self):
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.grid[(5, 9)] = main.Block(5, 9, scorer=main.Scorer.FINISH)
        self.assertTrue(self.game.start_roll())
        return self.game.marbles[0]

    def _touch(self, marble, block):
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])

    def test_both_negative_multiplies_to_a_positive_score(self):
        # User request: "if the player has both negative chips and mult, they
        # will multiply to a positive number and the game will still function".
        marble = self._run_start()
        chips = main.Block(5, 5, scorer=main.Scorer.CHIPS_ADD, scorer_amount=-90)
        mult = main.Block(5, 6, scorer=main.Scorer.MULT_ADD, scorer_amount=-8)
        self.game.grid[(5, 5)] = chips
        self.game.grid[(5, 6)] = mult

        self._touch(marble, chips)
        self._touch(marble, mult)

        self.assertLess(marble.chips, 0)
        self.assertLess(marble.mult, 0)
        self.assertGreater(marble.chips * marble.mult, 0)
        self.assertGreater(self.game._compute_total_score(), 1.0)

    def test_one_negative_alone_sinks_the_run(self):
        # ...and either one on its own drives the score under water. A negative
        # product cannot be raised to the fractional score exponent, so its
        # magnitude is raised and its sign restored:
        # -|chips * mult|^exponent (user request).
        marble = self._run_start()
        chips = main.Block(5, 5, scorer=main.Scorer.CHIPS_ADD, scorer_amount=-90)
        self.game.grid[(5, 5)] = chips

        self._touch(marble, chips)

        self.assertLess(marble.chips, 0)
        self.assertGreater(marble.mult, 0)
        product = marble.chips * marble.mult
        self.assertLess(product, 0)
        # time/dist/uniq all 0 gives the minimum 0.5 exponent — a fractional
        # power, exactly the case where plain base ** exponent would fail.
        with mock.patch.object(main.Game, "_score_factors",
                               return_value=(0.0, 0.0, 0.0, 0.0)):
            self.assertAlmostEqual(self.game._compute_total_score(),
                                   -(abs(product) ** 0.5))
            self.assertLess(self.game._compute_total_score(), 0.0)

    def test_a_negative_chooser_never_fires(self):
        # A chance that rolled negative ("literally every magnitude may roll
        # negative, chances and counts included") never comes up: a roll is
        # always at least 0, so `roll < chance` is false for good — the Lucky
        # block simply pays nothing.
        block = main.Block(0, 0, scorer=main.Scorer.LUCKY, scorer_amount=0)
        block._magnitudes = {"chance_mult": -0.66, "chance_cash": -0.22}
        self.game.run_active = True
        self.game.score_mult = 1
        self.assertEqual(self.game._roll_random_output(main.Scorer.LUCKY, block),
                         {"mult": False, "cash": False})
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertEqual(self.game.score_mult, 1)

    def test_an_ended_run_still_settles_with_negative_numbers(self):
        # A run whose marble ends negative (chips and mult both, or just one)
        # still settles: two negatives multiply positive and one negative
        # produces a negative total, and the cash and run's end payoffs run
        # through without a crash.
        marble = self._run_start()
        marble.chips = -120.0
        marble.mult = -2.0
        for _ in range(3):
            self.game.update()
        self.assertGreaterEqual(self.game._compute_total_score(), 0.0)


class NegativeCodexTests(GameTestCase):
    """The NEGATIVE modifier is a tool now, not a collection modifier item."""

    def test_it_is_a_tool_not_a_modifier_entry(self):
        self.assertEqual(main.Modifier.name(main.Modifier.NEGATIVE), "negative")
        self.assertTrue(main.Modifier.description(main.Modifier.NEGATIVE))
        self.assertTrue(main.Modifier.title(main.Modifier.NEGATIVE))
        self.assertNotIn(main.Modifier.NEGATIVE, main.Modifier.CODEX)
        self.assertNotIn(main.Modifier.NEGATIVE, main.Modifier.PACKABLE)
        self.assertIsNotNone(main.Modifier.color(main.Modifier.NEGATIVE))
        self.assertIn(main.Tool.NEGATIVE, main.Tool.ORDER)
        self.assertEqual(main.Tool.name(main.Tool.NEGATIVE), "Negative")
        self.assertEqual(main.Tool.modifies(main.Tool.NEGATIVE),
                         (main.Modifier.NEGATIVE, 1))

    def test_collection_tracks_no_modifier_items(self):
        self.game._unlock_entire_collection()
        kinds = {entry[0] for entry in self.game._collection_entries()}
        self.assertNotIn("modifier", kinds)
        self.assertIn("tool", kinds)

    def test_the_mark_rides_from_the_item_onto_its_block(self):
        # A placed block and the item behind it are one existence, so a negative
        # item puts down a block that wears the same mark (see
        # Modifier.BLOCK_TRANSFER).
        self.assertIn(main.Modifier.NEGATIVE, main.Modifier.BLOCK_TRANSFER)


class NegativeLookTests(GameTestCase):
    """The look: the tile's colours inverted, and the icon on a CRT.

    User request: "make negative items have inverted colors, and crt on their
    icon so that they can be easily differentiated from normal items."
    """

    def _sample_items(self):
        """One item of every kind that can be born NEGATIVE, and its icon."""
        return [
            ("card", main.CardItem(main.Card.BOUNTY, 50),
             main.ui.card_icon_rect),
            ("action", main.ActionItem(main.Action.LANTERN, 24),
             main.ui.action_icon_rect),
            ("tool", main.ToolItem(main.Tool.CHISEL, 10),
             lambda box: main.ui.tool_icon_rect(box, True)),
            ("passive", main.PassiveItem(main.Passive.CONCRETE, 30),
             lambda box: main.ui.passive_icon_rect(box, True)),
            ("scorer", main.Component.scorer_component(main.Scorer.CHIPS_ADD, 30),
             main.ui.scorer_icon_rect),
            ("effect", main.Component.effect_component(main.Effect.BOUNCY,
                                                       magnitude=200),
             main.ui.block_icon_rect),
        ]

    def _tile(self, item):
        """ITEM drawn as a tile of its own on a blank surface."""
        rect = pygame.Rect(0, 0, main.GRID_SIZE, main.GRID_SIZE)
        surface = pygame.Surface(rect.size, pygame.SRCALPHA)
        main.ui.draw_shop_item(surface, item, rect)
        return surface

    def _made_negative(self, item):
        """A NEGATIVE copy of ITEM (this suite never rolls the curse itself)."""
        negative = main.owned_copy(item)
        self.assertTrue(main.negate_item_magnitudes(negative))
        main.Modifier.add(negative, main.Modifier.NEGATIVE, 1)
        return negative

    def test_a_negative_tile_is_the_plain_tile_colour_inverted(self):
        # Every pixel of the tile that is not the icon is the exact inverse of
        # the ordinary tile's: 255 minus each channel, the same alpha. The
        # icon's own square is the one part that is not (see the next test).
        for name, item, icon_of in self._sample_items():
            with self.subTest(kind=name):
                rect = pygame.Rect(0, 0, main.GRID_SIZE, main.GRID_SIZE)
                icon = icon_of(rect)
                plain = self._tile(item)
                negative = self._tile(self._made_negative(item))
                outside = 0
                for x in range(rect.width):
                    for y in range(rect.height):
                        if icon.collidepoint(x, y):
                            continue
                        r, g, b, a = plain.get_at((x, y))
                        self.assertEqual(negative.get_at((x, y)),
                                         (255 - r, 255 - g, 255 - b, a),
                                         (name, x, y))
                        outside += 1
                self.assertGreater(outside, 0)

    def test_the_icon_square_is_run_through_the_crt_filter(self):
        # The icon's square is NOT a plain inversion: the CRT filter (see
        # crt.apply_icon) scanlines and vignettes it, so it comes out darker
        # than the inverted picture it was painted from.
        for name, item, icon_of in self._sample_items():
            with self.subTest(kind=name):
                rect = pygame.Rect(0, 0, main.GRID_SIZE, main.GRID_SIZE)
                icon = icon_of(rect)
                plain = self._tile(item)
                negative = self._tile(self._made_negative(item))
                scanned = [sum(negative.get_at((x, y))[:3])
                           for y in range(icon.top, icon.bottom)
                           for x in range(icon.left, icon.right)]
                inverted = [sum(255 - channel
                                for channel in plain.get_at((x, y))[:3])
                            for y in range(icon.top, icon.bottom)
                            for x in range(icon.left, icon.right)]
                self.assertLess(sum(scanned), sum(inverted))

    def test_the_icon_square_sits_inside_its_tile(self):
        # One icon square per kind, square and inside the tile, so the CRT
        # covers the item's own art and nothing else.
        rect = pygame.Rect(0, 0, main.GRID_SIZE, main.GRID_SIZE)
        for name, _item, icon_of in self._sample_items():
            icon = icon_of(rect)
            self.assertEqual(icon.width, icon.height, name)
            self.assertTrue(rect.contains(icon), name)

    def test_a_negative_block_and_a_block_item_wear_the_look(self):
        # A placed block is marked by the modifier that rode from its item (see
        # Modifier.BLOCK_TRANSFER), and the item's own tile in the shop wears
        # the same look: the face is the plain block's colour inverted, and the
        # effect icon's square has been through the CRT.
        rect = pygame.Rect(0, 0, main.GRID_SIZE, main.GRID_SIZE)
        icon = main.ui.block_icon_rect(rect)
        plain = main.Block(0, 0, shape=main.Shape.RECT, effect=main.Effect.BOUNCY,
                           scorer=main.Scorer.CHIPS_ADD, scorer_amount=30,
                           origin=(0, 0))
        marked = main.Block(0, 0, shape=main.Shape.RECT, effect=main.Effect.BOUNCY,
                            scorer=main.Scorer.CHIPS_ADD, scorer_amount=30,
                            origin=(0, 0))
        marked.set_modifier_stacks(main.Modifier.NEGATIVE, 1)
        before = pygame.Surface(rect.size, pygame.SRCALPHA)
        after = pygame.Surface(rect.size, pygame.SRCALPHA)
        main.ui.draw_block(plain, before)
        main.ui.draw_block(marked, after)
        self.assertEqual(after.get_at((2, 2))[:3],
                         tuple(255 - channel
                               for channel in before.get_at((2, 2))[:3]))
        scanned = [sum(after.get_at((x, y))[:3])
                   for y in range(icon.top, icon.bottom)
                   for x in range(icon.left, icon.right)]
        inverted = [sum(255 - channel for channel in before.get_at((x, y))[:3])
                    for y in range(icon.top, icon.bottom)
                    for x in range(icon.left, icon.right)]
        self.assertLess(sum(scanned), sum(inverted))
        # ...and the block ITEM's own tile in the shop is drawn negative too.
        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.BOUNCY,
                              main.Scorer.CHIPS_ADD, 30, 12, "Rect Bouncy")
        plain_tile = self._tile(item)
        negative_tile = self._tile(self._made_negative(item))
        self.assertEqual(negative_tile.get_at((2, 2))[:3],
                         tuple(255 - channel
                               for channel in plain_tile.get_at((2, 2))[:3]))

    def test_drawing_a_negative_block_leaves_it_where_it_stands(self):
        # The negative look draws the block on a scratch surface of its own,
        # which moves it there for the length of the call: the block's square
        # and every cached bit of its geometry have to be put back afterwards.
        block = main.Block(3, 2, shape=main.Shape.SLOPE, effect=main.Effect.NONE,
                           scorer=main.Scorer.CHIPS_ADD, scorer_amount=30,
                           origin=(0, 0))
        block.set_modifier_stacks(main.Modifier.NEGATIVE, 1)
        points = repr(block.get_slope_points)
        surface = pygame.Surface((400, 400), pygame.SRCALPHA)
        main.ui.draw_block(block, surface)
        self.assertEqual(block.rect.topleft, (3 * main.GRID_SIZE,
                                              2 * main.GRID_SIZE))
        self.assertEqual(repr(block.get_slope_points), points)

    def test_a_piece_is_an_item_and_carries_the_negative_mark(self):
        # A component piece was the one kind of item with nowhere to keep a
        # modifier, so a piece the shop rolled NEGATIVE was paid the wrong way
        # round with nothing on it to say so — and no look to show it. A piece
        # is a Modifiable item like every other now.
        rolling = main.rolling
        old = rolling.NEGATIVE_CHANCE
        rolling.NEGATIVE_CHANCE = 1.0
        try:
            scorer = main.Component.scorer_component(main.Scorer.CHIPS_ADD, 30)
            effect = main.Component.effect_component(main.Effect.BOUNCY,
                                                     magnitude=200)
            self.assertTrue(rolling.roll_negative_modifier(scorer))
            self.assertTrue(rolling.roll_negative_modifier(effect))
        finally:
            rolling.NEGATIVE_CHANCE = old
        self.assertTrue(main.Modifier.has(scorer, main.Modifier.NEGATIVE))
        self.assertEqual(scorer.amount, main.components.scale_magnitude(30,
                                                            main.NEGATIVE_FACTOR))
        self.assertTrue(main.Modifier.has(effect, main.Modifier.NEGATIVE))
        self.assertEqual(effect.amount, 400)
        self.assertIn(main.Modifier.NEGATIVE,
                      [modifier for modifier, _stacks in main.Modifier.of(scorer)])
        # The tier a golem leaves a piece at is held the same way.
        piece = main.Component.scorer_component(main.Scorer.CHIPS_ADD, 30)
        piece.quality = main.Quality.GOLDEN
        self.assertEqual(main.Quality.of(piece), main.Quality.GOLDEN)
        self.assertTrue(main.Modifier.has(piece, main.Modifier.GOLDEN))

class NegativePopupTests(GameTestCase):
    """A NEGATIVE item's pop-up states the numbers it really has.

    User request: "for negative items, show the final magnitude of the item in
    its info pop-up after the negative modifier's effects are applied." The
    modifier rewrites the item's magnitudes when it is rolled (see
    components.negate_item_magnitudes), so the info box has to read THEM and not
    the catalogue's: a negative block's scorer row and (collision -> ...) pair
    name its own numbers, and a negative whole card's sentence does too.
    """

    def _negative(self, item):
        """Make ``item`` negative by hand (the roll is off in this suite)."""
        self.assertTrue(main.negate_item_magnitudes(item))
        main.Modifier.add(item, main.Modifier.NEGATIVE, 1)
        return item

    def _rows(self, item):
        return dict(self.game._describe_item(item))

    def _block(self, scorer, amount):
        return main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE, scorer,
                              amount, 20, "Block")

    def test_a_negative_score_block_states_its_final_number(self):
        block = self._negative(self._block(main.Scorer.CHIPS_ADD, 30))
        rows = self._rows(block)
        self.assertIn("-180 chips", rows["Scorer - +Chips"])
        self.assertNotIn("Triggers", rows)
        self.assertIn("-180 chips", main.Trigger.line(block))

    def test_a_negative_lucky_block_states_the_numbers_it_rolls_with(self):
        # Lucky is the request's own example: its two CHANCES double while both
        # PAYOFFS flip, and the pop-up used to print the catalogue's 0.33 /
        # +20 / 0.11 / $40 whatever the block held.
        block = self._negative(self._block(main.Scorer.LUCKY, 0))
        text = self._rows(block)["Scorer - Lucky"]
        self.assertIn(f"{main.NEGATIVE_DOUBLE_FACTOR * main.MAGNITUDES.LUCKY_MULT_CHANCE:g} chance", text)
        self.assertIn("-120 mult", text)          # 20 x NEGATIVE_FACTOR
        self.assertIn(f"${main.NEGATIVE_FACTOR * main.MAGNITUDES.LUCKY_CASH:g}", text)
        self.assertNotIn("+20 mult", text)
        self.assertIn("-120 mult", main.Trigger.line(block))

    def test_a_negative_random_block_states_the_rewards_it_pays(self):
        block = self._negative(self._block(main.Scorer.RANDOM, 0))
        text = self._rows(block)["Scorer - Random"]
        self.assertIn(f"{main.NEGATIVE_FACTOR * main.MAGNITUDES.RANDOM_CHIPS:g} chips", text)
        self.assertIn(f"{main.NEGATIVE_FACTOR * main.MAGNITUDES.RANDOM_MULT:g} mult", text)
        self.assertIn("xMult", text)
        self.assertNotIn("+35 chips", text)

    def test_a_negative_sharp_block_states_the_break_chance_it_has(self):
        block = self._negative(self._block(main.Scorer.SHARP, 2))
        text = self._rows(block)["Scorer - Sharp"]
        self.assertIn(f"{main.NEGATIVE_DOUBLE_FACTOR * main.MAGNITUDES.SHARP_BREAK_CHANCE:g} chance", text)
        self.assertNotIn(f"{main.MAGNITUDES.SHARP_BREAK_CHANCE:g} chance", text)

    def test_a_negative_whole_card_states_its_final_numbers(self):
        # A whole card's sentence states its own numbers, so a negative Bounty
        # reads the dollars it really pays, in the row and in the (always -> ...)
        # pair alike.
        bounty = self._negative(
            main.CardItem(main.Card.BOUNTY, main.Card.PRICES[main.Card.BOUNTY]))
        rows = self._rows(bounty)
        owed = main.NEGATIVE_FACTOR * main.MAGNITUDES.BOUNTY_CASH
        self.assertIn(f"${owed:g}", rows[f"Card - {main.Card.name(main.Card.BOUNTY)}"])
        self.assertNotIn("Triggers", rows)
        self.assertIn(f"${owed:g}", main.Trigger.line(bounty))
        self.assertNotIn("$12", main.Trigger.line(bounty))
        # ...and an xMult payoff flips like any other, with its sign kept in the
        # words: "-0.6 xMult", never "+-0.6".
        tesseract = self._negative(main.CardItem(
            main.Card.TESSERACT, main.Card.PRICES[main.Card.TESSERACT]))
        flipped = main.components.scale_magnitude(
            main.MAGNITUDES.TESSERACT_REROLL_XMULT, main.NEGATIVE_FACTOR)
        text = self._rows(tesseract)[f"Card - {main.Card.name(main.Card.TESSERACT)}"]
        self.assertIn(f"{flipped:g} xMult", text)
        self.assertNotIn("+-", text)

    def test_an_untouched_card_reads_exactly_its_catalogue_text(self):
        # Every template is the catalogue sentence with its numbers left out, so
        # an item that never rolled says what the codex says, word for word.
        self.assertTrue(main.Card.TEXT_TEMPLATES)
        for value in main.Card.TEXT_TEMPLATES:
            with self.subTest(card=main.Card.name(value)):
                self.assertEqual(main.card_text(value),
                                 main.Card.description(value))
                card = main.CardItem(value, main.Card.PRICES.get(value, 20))
                self.assertEqual(
                    self._rows(card)[f"Card - {main.Card.name(value)}"],
                    main.Card.description(value))

    def test_the_codex_keeps_the_catalogue_numbers(self):
        # The codex entry describes the CARD, not a copy of it, so it is never
        # rewritten by what one copy rolled.
        self.assertIn("$12", main.Card.description(main.Card.BOUNTY))
        self.assertEqual(main.Card.description(main.Card.BOUNTY),
                         main.components.card_text(main.Card.BOUNTY))


# The colour the screen is filled with before an icon is drawn in a test, so a
# pixel that is still CANVAS is one the tile never painted.
CANVAS = (7, 11, 13)


class CollectionNegativeViewTests(GameTestCase):
    """N in the codex swaps every entry that has one for its NEGATIVE copy.

    User request: "when the collection is open, allow the player to press "n" to
    show the negative version of every entry in the collection (if
    applicable)."
    """

    def _entry(self, kind, value):
        """The codex entry for VALUE of KIND (the collection unlocked)."""
        self.game._unlock_entire_collection()
        for entry in self.game._collection_entries():
            if entry[0] == kind and entry[1] == value:
                return entry
        self.fail(f"no {kind} entry for {value!r}")

    def test_n_swaps_the_page_and_n_swaps_it_back(self):
        self.game.collection_open = True
        self.assertFalse(self.game.collection_negative)
        self._press(main.pygame.K_n)
        self.assertTrue(self.game.collection_negative)
        self._press(main.pygame.K_n)
        self.assertFalse(self.game.collection_negative)

    def test_opening_the_collection_puts_the_plain_entries_back(self):
        self.game.collection_negative = True
        self.game.collection_open = False
        self.game.title_screen = True
        self._click(main.ui.COLLECTION_BUTTON_RECT.center)
        self.assertTrue(self.game.collection_open)
        self.assertFalse(self.game.collection_negative)

    def test_an_entry_with_no_magnitude_has_no_negative_version(self):
        # A shape, a marble, a trial and a match group declare no number to
        # turn round, so the curse has nothing to do on them (see
        # components.negate_item_magnitudes). Packs and structures are negative
        # now — their curse rides on what they hand over (see
        # Game._apply_pack_modifiers).
        self.game._unlock_entire_collection()
        for kind in ("shape", "marble", "trial", "match_group"):
            entries = [entry for entry in self.game._collection_entries()
                       if entry[0] == kind]
            self.assertTrue(entries, kind)
            for entry in entries:
                with self.subTest(kind=kind, name=entry[2]):
                    self.assertIsNone(
                        self.game._collection_negative_item(entry))

    def test_every_entry_that_can_be_negative_has_a_copy(self):
        for kind, value in (("card", main.Card.BOUNTY),
                            (main.Component.SCORER, main.Scorer.CHIPS_ADD),
                            ("effect", main.Effect.BOUNCY),
                            ("passive", main.Passive.CONCRETE),
                            ("tool", main.Tool.CHISEL)):
            with self.subTest(kind=kind, value=value):
                entry = self._entry(kind, value)
                item = self.game._collection_negative_item(entry)
                self.assertIsNotNone(item)
                self.assertTrue(main.Modifier.has(item,
                                                  main.Modifier.NEGATIVE))

    def test_the_negative_entry_states_the_numbers_it_is_left_with(self):
        chips = self._entry(main.Component.SCORER, main.Scorer.CHIPS_ADD)
        text = self.game._collection_negative_description(
            chips, self.game._collection_negative_item(chips))
        owed = main.NEGATIVE_FACTOR * main.Scorer.DEFAULT_AMOUNT[
            main.Scorer.CHIPS_ADD]
        self.assertIn(f"{owed:g} chips", text)
        # ...an effect piece doubles its strength instead of flipping it...
        bouncy = self._entry("effect", main.Effect.BOUNCY)
        text = self.game._collection_negative_description(
            bouncy, self.game._collection_negative_item(bouncy))
        # Bouncy keeps whole percent points and states them as a decimal.
        self.assertIn("%g" % (main.NEGATIVE_DOUBLE_FACTOR
                              * main.Effect.MAGNITUDE[main.Effect.BOUNCY] / 100),
                      text)
        # ...and a whole card reads its own payoffs, paid the other way.
        bounty = self._entry("card", main.Card.BOUNTY)
        text = self.game._collection_negative_description(
            bounty, self.game._collection_negative_item(bounty))
        self.assertIn("$%g" % (main.NEGATIVE_FACTOR
                               * main.MAGNITUDES.BOUNTY_CASH), text)

    def test_the_plain_entries_keep_the_catalogue_numbers(self):
        # Only the N key's copy is rewritten: the ordinary page still reads the
        # numbers the catalogue states.
        bounty = self._entry("card", main.Card.BOUNTY)
        self.assertEqual(bounty[3], main.Card.description(main.Card.BOUNTY))
        self.assertIn("$12", bounty[3])

    def _drawn_icon(self, kind, value, item=None, size=40):
        """The cell's icon drawn on its own, and the pixels it painted."""
        rect = pygame.Rect(200, 300, size, size)
        self.game.screen.fill(CANVAS, rect)
        main.ui.draw_collection_icon(self.game, kind, value, rect, item=item)
        return rect, [[tuple(self.game.screen.get_at((x, y)))[:3]
                       for x in range(rect.left, rect.right)]
                      for y in range(rect.top, rect.bottom)]

    def test_a_negative_icon_wears_the_inverted_tile(self):
        # Outside its icon square the tile is the plain tile's colours inverted,
        # exactly as it is in a game (see NegativeLookTests): the pixels the
        # plain tile painted are the cursed tile's, turned over.
        for kind, value, icon_of in (
                ("card", main.Card.BOUNTY, main.ui.card_icon_rect),
                (main.Component.SCORER, main.Scorer.CHIPS_ADD,
                 main.ui.scorer_icon_rect),
                ("action", main.Action.LANTERN, main.ui.action_icon_rect),
                ("tool", main.Tool.CHISEL,
                 lambda box: main.ui.tool_icon_rect(box, False)),
                ("passive", main.Passive.CONCRETE,
                 lambda box: main.ui.passive_icon_rect(box, False))):
            with self.subTest(kind=kind):
                entry = self._entry(kind, value)
                negative = self.game._collection_negative_item(entry)
                rect, plain = self._drawn_icon(kind, value)
                _, cursed = self._drawn_icon(kind, value, item=negative)
                icon = icon_of(pygame.Rect(0, 0, rect.width, rect.height))
                painted = [(x, y) for x in range(rect.width)
                           for y in range(rect.height)
                           if not icon.collidepoint(x, y)
                           and plain[y][x] != CANVAS]
                self.assertTrue(painted, "the plain tile painted nothing")
                for x, y in painted:
                    self.assertEqual(cursed[y][x],
                                     tuple(255 - channel
                                           for channel in plain[y][x]),
                                     (kind, x, y))

    def test_a_negative_effect_icon_is_redrawn_as_the_cursed_copy(self):
        # An effect piece's entry draws the effect's own art and nothing else,
        # so the whole of it sits inside the icon square: the cursed copy is a
        # different picture there (the art through the CRT filter), not the
        # plain one.
        entry = self._entry("effect", main.Effect.BOUNCY)
        negative = self.game._collection_negative_item(entry)
        rect, plain = self._drawn_icon("effect", main.Effect.BOUNCY)
        _, cursed = self._drawn_icon("effect", main.Effect.BOUNCY,
                                     item=negative)
        icon = main.ui.block_icon_rect(pygame.Rect(0, 0, rect.width,
                                                   rect.height))
        inside = [(x, y) for x in range(rect.width)
                  for y in range(rect.height) if icon.collidepoint(x, y)]
        self.assertTrue(inside)
        art = [pos for pos in inside
               if plain[pos[1]][pos[0]] != CANVAS]
        self.assertTrue(art, "the plain effect icon drew nothing")
        self.assertNotEqual([plain[y][x] for x, y in art],
                            [cursed[y][x] for x, y in art])

    def _cell_pixels(self, index, negative_view):
        """The codex's ``index``th cell drawn, as one pixel grid."""
        cell = main.ui.collection_entry_rect(index)
        self.game.collection_scroll = max(0, cell.top - 200)
        self.game.collection_open = True
        self.game.collection_negative = negative_view
        with mock.patch.object(main.pygame.time, "get_ticks", return_value=0):
            main.ui.draw_collection(self.game)
        cell = cell.move(0, -self.game.collection_scroll)
        return [[tuple(self.game.screen.get_at((x, y)))[:3]
                 for x in range(cell.left, cell.right)]
                for y in range(cell.top, cell.bottom)]

    def test_an_entry_with_no_negative_version_is_drawn_the_same(self):
        self.game._unlock_entire_collection()
        entries = self.game._collection_entries()
        for kind, value in (("shape", main.Shape.RECT),
                            ("marble", main.MarbleType.VANILLA)):
            with self.subTest(kind=kind):
                index = next(i for i, entry in enumerate(entries)
                             if entry[0] == kind and entry[1] == value)
                self.assertEqual(self._cell_pixels(index, False),
                                 self._cell_pixels(index, True))

    def test_a_negative_entrys_cell_changes_on_the_page(self):
        # ...while one that HAS a negative version is repainted: the icon alone
        # is enough to tell the two pages apart.
        self.game._unlock_entire_collection()
        entries = self.game._collection_entries()
        index = next(i for i, entry in enumerate(entries)
                     if entry[0] == "card" and entry[1] == main.Card.BOUNTY)
        self.assertNotEqual(self._cell_pixels(index, False),
                            self._cell_pixels(index, True))


class StackedModifierTests(GameTestCase):
    """NEGATIVE stacked ON TOP of another modifier, and the stages it adds.

    User request: "make sure that stacking different modifiers (ex. having a
    scorer with both the golden and negative modifiers) makes that item work as
    intended, and still show each stage of calculation as mentioned above."
    """

    def _piece(self, seed=17, scorer=main.Scorer.CHIPS_ADD):
        random.seed(seed)
        piece = main.Component.scorer_component(scorer)
        main.roll_item_magnitudes(piece)
        self.game.toolbox.add(piece)
        self.game.ensure_board_cells()
        return piece

    def _pour(self, modifier, subject):
        """Pour a graft of ``modifier`` onto ``subject`` through the real door."""
        graft = main.ModifierItem(modifier,
                                  main.Modifier.PRICES.get(modifier, 0))
        self.game.toolbox.add(graft)
        self.game.ensure_board_cells()
        self.game.selection = [graft, subject]
        self.game._refresh_actor()
        self.assertTrue(self.game._apply_modifier_item(graft))
        return subject

    def _curse(self, item):
        """Give ``item`` the NEGATIVE modifier (this suite never rolls it)."""
        self.assertTrue(main.negate_item_magnitudes(item))
        main.Modifier.add(item, main.Modifier.NEGATIVE, 1)
        return item

    def _number(self, value):
        return main.components._stage_number(value)

    def _rows(self, item):
        return dict(self.game._describe_item(item))

    def test_a_golden_negative_scorer_doubles_then_flips(self):
        piece = self._piece()
        rolled = piece.amount
        self._pour(main.Modifier.GOLDEN, piece)
        self.assertEqual(piece.amount,
                         main.components.scale_magnitude(rolled, 2))
        self.assertTrue(self._curse(piece))
        self.assertEqual(
            piece.amount,
            main.components.scale_magnitude(
                main.components.scale_magnitude(rolled, 2),
                main.NEGATIVE_FACTOR))
        self.assertTrue(main.Modifier.has(piece, main.Modifier.GOLDEN))
        self.assertTrue(main.Modifier.has(piece, main.Modifier.NEGATIVE))

    def test_the_box_lists_both_stages_in_the_order_they_landed(self):
        piece = self._piece()
        rolled = piece.amount
        self._pour(main.Modifier.GOLDEN, piece)
        self._curse(piece)

        row = self._rows(piece)["Magnitudes"]

        delta = self._number(rolled - 30)
        signed = delta if delta.startswith("-") else f"+{delta}"
        signs = main.components.magnitude_roll_signs(30, rolled - 30)
        grade = f" ({signs})" if signs else ""
        self.assertIn(f"30 {signed} rolled{grade} +{self._number(rolled)} golden"
                      f" \u00d7-6 negative"
                      f" = {self._number(piece.amount)}", row)
        self.assertLess(row.index("rolled"), row.index("golden"))
        self.assertLess(row.index("golden"), row.index("negative"))
        self.assertTrue(row.endswith(f"= {self._number(piece.amount)}"))

    def test_the_other_order_reads_the_other_way_round(self):
        # Curse first, then golden: the fold adds the cursed copy's worth, so
        # the stages swap — and the chain still lands on the number it holds.
        piece = self._piece(seed=23)
        self._curse(piece)
        cursed = piece.amount
        self._pour(main.Modifier.GOLDEN, piece)

        self.assertEqual(piece.amount,
                         main.components.scale_magnitude(cursed, 2))
        row = self._rows(piece)["Magnitudes"]
        self.assertLess(row.index("negative"), row.index("golden"))
        self.assertTrue(row.endswith(f"= {self._number(piece.amount)}"))

    def test_strength_stacks_on_top_of_both(self):
        piece = self._piece(seed=29)
        self._pour(main.Modifier.GOLDEN, piece)
        self._curse(piece)
        before = piece.amount
        self.game.scale_item_magnitudes(piece, 1.5, label="Strength")

        self.assertAlmostEqual(piece.amount,
                               main.components.scale_magnitude(before, 1.5),
                               places=2)
        row = self._rows(piece)["Magnitudes"]
        for stage in ("golden", "negative", "Strength"):
            self.assertIn(stage, row)
        self.assertLess(row.index("golden"), row.index("negative"))
        self.assertLess(row.index("negative"), row.index("Strength"))
        self.assertTrue(row.endswith(f"= {self._number(piece.amount)}"))

    def _roll_curse(self, item, chance=1.0):
        rolling = main.rolling
        old = rolling.NEGATIVE_CHANCE
        rolling.NEGATIVE_CHANCE = chance
        try:
            return rolling.roll_negative_modifier(item)
        finally:
            rolling.NEGATIVE_CHANCE = old

    def test_a_cursed_item_is_never_cursed_a_second_time(self):
        # The curse stacks with every OTHER modifier, never with itself: a
        # second -6 on a number that is already negative would pay it back the
        # right way round and quietly un-curse the item.
        piece = main.Component.scorer_component(main.Scorer.CHIPS_ADD)
        main.roll_item_magnitudes(piece)
        # Keep the base positive so the curse has something to flip: an
        # unfettered roll may land below zero and the curse would flip it back.
        piece.amount = 30
        self.assertTrue(self._roll_curse(piece))
        cursed = piece.amount
        self.assertLess(cursed, 0)
        self.assertFalse(self._roll_curse(piece))
        self.assertEqual(piece.amount, cursed)
        self.assertEqual(main.Modifier.stacks(piece, main.Modifier.NEGATIVE), 1)
        # ...and the roll only ever runs once per item, whatever it rolled.
        plain = main.Component.scorer_component(main.Scorer.CHIPS_ADD)
        main.roll_item_magnitudes(plain)
        self.assertFalse(self._roll_curse(plain, chance=0.0))
        self.assertFalse(self._roll_curse(plain, chance=1.0))
        self.assertFalse(main.Modifier.has(plain, main.Modifier.NEGATIVE))

    def test_the_curse_is_not_rolled_again_after_a_save(self):
        # The roll is made ONCE per item, so the flag that says so rides the
        # save with the curse it wrote (see rolling.roll_negative_modifier).
        random.seed(41)
        piece = main.Component.scorer_component(main.Scorer.CHIPS_ADD)
        main.roll_item_magnitudes(piece)
        self.assertTrue(self._roll_curse(piece))    # before it joins the deck
        cursed = piece.amount
        self.game.toolbox.add(piece)
        self.game.ensure_board_cells()
        self.game.save_slot = 7
        save_system.save_game(self.game)
        fresh = main.Game()
        fresh.title_screen = False
        save_system.load_slot(fresh, 7)

        restored = next(item for item in fresh.toolbox.items
                        if getattr(item, "kind", None) == main.Component.SCORER
                        and item.value == main.Scorer.CHIPS_ADD)
        self.assertTrue(main.Modifier.has(restored,
                                          main.Modifier.NEGATIVE))
        self.assertEqual(restored.amount, cursed)
        self.assertFalse(self._roll_curse(restored))
        self.assertEqual(restored.amount, cursed)

    def test_two_cursed_copies_fold_into_a_cursed_golden_item(self):
        first = self._piece(seed=43)
        second = self._piece(seed=47)
        self._curse(first)
        self._curse(second)
        total = first.amount + second.amount
        self.game._combine_items(first, [second])

        self.assertEqual(first.amount, round(total, 2))
        self.assertEqual(main.Quality.of(first), main.Quality.GOLDEN)
        self.assertTrue(main.Modifier.has(first, main.Modifier.NEGATIVE))
        row = self._rows(first)["Magnitudes"]
        self.assertIn("negative", row)
        self.assertIn("golden", row)
        self.assertTrue(row.endswith(f"= {self._number(first.amount)}"))

    def test_a_modifier_put_on_a_placed_block_comes_back_up_with_it(self):
        # A placed block and its item are one existence (see _place_block_at), so
        # a Strength and the curse applied on the board are still on the item
        # when the block is erased back into the hand — and still in its chain.
        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.CHIPS_ADD, 30, 10, "Rect +Chips")
        main.roll_item_magnitudes(item)
        self.game.toolbox.add(item)
        self.game._equip_block(item)
        self.game.set_item_cell(item, (3, 3))
        self.game._place_block_at(3, 3)
        block = self.game.grid[(3, 3)]
        self.game.scale_item_magnitudes(block, 1.5, label="Strength")
        self._curse(block)
        cursed = block.scorer_amount
        self.game._erase_block_at(3, 3)

        self.assertEqual(item.scorer_amount, cursed)
        row = self._rows(item)["Magnitudes"]
        self.assertIn("rolled", row)
        self.assertIn("\u00d71.5 Strength", row)
        self.assertIn("\u00d7-6 negative", row)
        self.assertTrue(row.endswith(f"= {self._number(cursed)}"))

    def test_a_golden_negative_block_still_pays_its_own_numbers(self):
        # The tension the curse makes is untouched by the tier: a golden
        # negative +Chips block and a negative +Mult block still multiply to a
        # positive score, at the numbers their boxes state.
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.grid[(5, 9)] = main.Block(5, 9, scorer=main.Scorer.FINISH)
        self.assertTrue(self.game.start_roll())
        marble = self.game.marbles[0]
        chips = main.Block(5, 5, scorer=main.Scorer.CHIPS_ADD,
                           scorer_amount=-90)
        chips.set_modifier_stacks(main.Modifier.GOLDEN, 1)
        chips.set_modifier_stacks(main.Modifier.NEGATIVE, 1)
        mult = main.Block(5, 6, scorer=main.Scorer.MULT_ADD, scorer_amount=-8)
        mult.set_modifier_stacks(main.Modifier.NEGATIVE, 1)
        self.game.grid[(5, 5)] = chips
        self.game.grid[(5, 6)] = mult
        for block in (chips, mult):
            marble.collisions_this_tick = [block]
            self.game._handle_block_contacts([block])

        self.assertLess(marble.chips, 0)
        self.assertLess(marble.mult, 0)
        self.assertGreater(self.game._compute_total_score(), 1.0)
