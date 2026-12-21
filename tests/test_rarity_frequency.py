"""Every random draw of a rarity-bearing pool follows the tier's frequency.

User request: "for everything that has a rarity, make things with higher
rarities occur less frequently. These include but are not limited to trials,
structures, etc." — using the rules already in the items (see components.Rarity
and rolling.rarity_weighted_choice): an entry of a pool is drawn with its own
tier's weight, 1 : 0.7 : 0.5 : 0.3 : 0.2 from Common up to Legendary, so a
Common entry comes up five times as often as a Legendary one, item for item.

Most pools already obeyed that rule when this module was written (a pack's
options, the shop's kinds, the packs and structures it deals, the parts inside a
random block, a conversion's grant, a run's trial — see tests/test_shop.py,
tests/test_packs.py, tests/test_trials.py, tests/test_modifier_packs.py and
tests/test_card_rarity.py). Two draws did NOT, and both are covered here:

* the SCORER half of a card offer was drawn flat (rolling._random_card_scorer),
  so the Rare half turned up as often as any Common one;
* a randomly GAINED effect was dealt by a flat shuffle
  (Game._random_new_effects), so a Legendary effect turned up at four times the
  share its tier allows.

The last class is the guard against a second odds table creeping back in: a kind
that "has a rarity" must read Rarity.WEIGHTS like everything else.
"""

import collections
import itertools

from tests.game_test_case import *

# How many draws a distribution check makes, and how far a share may sit from
# its theoretical value. 12000 draws put every tested share within ~0.01 of the
# rule, so 0.03 is a comfortable band that still catches a flat draw (a flat
# draw misses by 0.05 and more on the tiers with few entries).
DRAWS = 12000
TOLERANCE = 0.03


def _tier_of_scorer(value):
    return main.Rarity.of_kind(main.Component.SCORER, value)


def _tier_of_effect(value):
    return main.Rarity.of_kind(main.Component.EFFECT, value)


def _tier_of_shape(value):
    return main.Rarity.of_kind(main.Component.SHAPE, value)


def _shares(tiers, count):
    """The fraction of ``count`` draws each tier took."""
    counted = collections.Counter(tiers)
    return {tier: amount / count for tier, amount in counted.items()}


def _expected_shares(pool, tier_of):
    """The share each tier takes when every entry is drawn by its own weight."""
    weights = [(tier_of(entry), main.Rarity.weight(tier_of(entry)))
               for entry in pool]
    total = sum(weight for _tier, weight in weights)
    expected = collections.Counter()
    for tier, weight in weights:
        expected[tier] += weight / total
    return dict(expected)


class RarityFrequencyRuleTests(GameTestCase):
    """The one frequency rule every draw reads (see components.Rarity)."""

    def test_a_dearer_tier_is_always_weighted_lower(self):
        weights = [main.Rarity.weight(tier) for tier in main.Rarity.ORDER]
        self.assertEqual(weights[0], 1.0)
        for commoner, rarer in itertools.pairwise(weights):
            self.assertLess(rarer, commoner)
        self.assertEqual(main.Rarity.weight(main.Rarity.LEGENDARY),
                         main.Rarity.WEIGHTS[main.Rarity.LEGENDARY])

    def test_an_unknown_tier_is_weighted_as_common(self):
        # A pool entry whose tier cannot be read still has to be drawable, and
        # Rarity.weight falls back to Common rather than dropping it or
        # crashing the draw.
        self.assertEqual(main.Rarity.weight(None),
                         main.Rarity.WEIGHTS[main.Rarity.COMMON])

    def test_no_kind_keeps_an_odds_table_of_its_own(self):
        # The tier IS the frequency (user request: "use existing rules that
        # relate rarity to frequency that are already implemented in items"), so
        # no kind may grow a second, hand-written table that could drift away
        # from Rarity.WEIGHTS.
        for owner, tables in ((main.Card, ("WEIGHTS", "OFFER_WEIGHTS")),
                              (main.Pack, ("WEIGHTS", "OFFER_WEIGHTS",
                                           "SHELF_WEIGHTS")),
                              (main.Structure, ("WEIGHTS", "OFFER_WEIGHTS")),
                              (main.Trial, ("WEIGHTS", "OFFER_WEIGHTS")),
                              (main.Modifier, ("WEIGHTS", "OFFER_WEIGHTS")),
                              (main.Shape, ("WEIGHTS",)),
                              (main.Effect, ("WEIGHTS",)),
                              (main.Scorer, ("WEIGHTS",))):
            for table in tables:
                with self.subTest(kind=owner.__name__, table=table):
                    self.assertFalse(hasattr(owner, table))


class PartDrawFrequencyTests(GameTestCase):
    """A part a random draw hands over comes up as often as its tier says."""

    def _assert_tiered(self, label, pool, tier_of, draw):
        random.seed(90210)
        observed = _shares([tier_of(draw()) for _ in range(DRAWS)], DRAWS)
        expected = _expected_shares(pool, tier_of)
        for tier in main.Rarity.ORDER:
            with self.subTest(pool=label, tier=main.Rarity.name(tier)):
                self.assertAlmostEqual(observed.get(tier, 0.0),
                                       expected.get(tier, 0.0),
                                       delta=TOLERANCE)

    def test_a_built_blocks_shape_follows_its_tier(self):
        self._assert_tiered("shape", main.Shape.ORDER, _tier_of_shape,
                            main.roll_shape)

    def test_a_built_blocks_effects_follow_their_tiers(self):
        self._assert_tiered("effect", main.Effect.REAL_ORDER, _tier_of_effect,
                            lambda: main.effect_sample(1)[0])

    def test_a_handed_out_scorer_follows_its_tier(self):
        self._assert_tiered(
            "scorer", list(main.Scorer.SHOP_ORDER), _tier_of_scorer,
            lambda: main.component_choice(main.Component.SCORER,
                                          main.Scorer.SHOP_ORDER))

    def test_a_card_offers_scorer_half_follows_its_tier(self):
        # The half a group card pays used to be drawn flat, so Whistle (the one
        # Rare half) turned up as often as +Chips. It is a PART, so it now
        # follows its own tier like every other part.
        self._assert_tiered("card scorer", list(main.CARD_SCORERS),
                            _tier_of_scorer, main._random_card_scorer)
        random.seed(4242)
        halves = collections.Counter(main._random_card_scorer()
                                     for _ in range(DRAWS))
        whistle = halves[main.Scorer.WHISTLE] / DRAWS
        ratio = (main.Rarity.weight(main.Rarity.COMMON)
                 / main.Rarity.weight(main.Rarity.RARE))
        for common in (main.Scorer.CHIPS_ADD, main.Scorer.MULT_ADD):
            with self.subTest(common=main.Scorer.name(common)):
                self.assertAlmostEqual((halves[common] / DRAWS) / whistle,
                                       ratio, delta=0.6)

    def test_a_match_group_is_drawn_through_the_weighted_rule(self):
        # Every group is Common, so the odds are flat TODAY — but the draw goes
        # through rarity_weighted_choice, so a tiered group would be rarer
        # without touching this path.
        with mock.patch("rolling.rarity_weighted_choice",
                        return_value=main.MATCH_GROUPS[0]) as weighted:
            self.assertEqual(main.random_match_group(), main.MATCH_GROUPS[0])
        self.assertTrue(weighted.called)
        self.assertEqual(list(weighted.call_args[0][0]),
                         list(main.MATCH_GROUPS))
        random.seed(1234)
        counts = collections.Counter(main.random_match_group()
                                     for _ in range(DRAWS))
        self.assertEqual(len(counts), len(main.MATCH_GROUPS))
        average = DRAWS / len(main.MATCH_GROUPS)
        for group, count in counts.items():
            with self.subTest(group=main.match_group_label(group)):
                self.assertLess(abs(count - average), 4 * math.sqrt(average))


class RandomEffectGainTests(GameTestCase):
    """A blessing hands effects over by tier, never the same one twice."""

    def _block(self):
        return main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.NONE, 0, 0, "Test Block",
                              effects=[main.Effect.NONE])

    def test_a_gained_effect_follows_its_tier(self):
        pool = [e for e in main.Effect.REAL_ORDER if e != main.Effect.PORTAL]
        random.seed(5150)
        observed = _shares(
            [_tier_of_effect(self.game._random_new_effects(self._block(), 1)[0])
             for _ in range(DRAWS)], DRAWS)
        expected = _expected_shares(pool, _tier_of_effect)
        for tier in main.Rarity.ORDER:
            with self.subTest(tier=main.Rarity.name(tier)):
                self.assertAlmostEqual(observed.get(tier, 0.0),
                                       expected.get(tier, 0.0),
                                       delta=TOLERANCE)

    def test_a_gained_effect_is_new_and_never_a_portal(self):
        item = self._block()
        item.effects.append(main.Effect.GONDOLA)
        for _ in range(200):
            effects = self.game._random_new_effects(item, 2)
            self.assertEqual(len(effects), 2)
            self.assertEqual(len(set(effects)), 2)
            self.assertNotIn(main.Effect.PORTAL, effects)
            self.assertNotIn(main.Effect.GONDOLA, effects)

    def test_a_block_wearing_every_effect_gains_none(self):
        # Real effects minus the Portal: once a block has them all there is
        # nothing left to bless it with, and the action says so.
        item = self._block()
        item.effects = [main.Effect.NONE] + list(main.Effect.REAL_ORDER)
        self.assertEqual(self.game._random_new_effects(item, 2), [])
