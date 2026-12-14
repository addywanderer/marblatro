"""Rule 1 — effect resonance: a block's own effects scale its scorer.

User request: "make effects scale the scorers of the block they are on based on
their magnitude". One conversion does it, in the payoff door:

    factor = 1 + RESONANCE_SHARE * sum(rolled / average - 1)

summed over the block's SCALABLE effects (the ones with a magnitude in
``components.Effect.MAGNITUDE`` — a piston's launch, a conveyor's belt, a black
hole's pull, ...). An effect rolled at its average contributes 0, so a block
built with plain parts pays exactly what its scorer says — which is also what
every block from before magnitudes existed still pays (an unrolled effect reads
the average — see Block.effect_magnitude). A strong roll pays more, a weak one
less, and several strong effects add up. The factor never falls below
RESONANCE_MIN, so a pile of weak parts makes a block weak, never silent.

What the factor SCALES is the scorer's own magnitude, and only for the scorers
whose payoff IS that magnitude (see Scorer.RESONANT): a Parts block still banks
one component and a Fresh block still deals one card however strong its effects
are.
"""

from tests.game_test_case import *  # noqa: F401,F403


class ResonanceFactorTests(GameTestCase):
    """The multiplier itself: what the rolled effects do to the payoff."""

    PISTON = main.Effect.PISTON
    CONVEYOR = main.Effect.CONVEYOR
    REPULSOR = main.Effect.REPULSOR

    def _block(self, effects=(), amounts=None, scorer=main.Scorer.CHIPS_ADD,
               amount=30):
        return main.Block(2, 3, shape=main.Shape.RECT, scorer=scorer,
                          scorer_amount=amount, effects=list(effects),
                          effect_amounts=dict(amounts or {}))

    def _average(self, effect):
        return main.Effect.MAGNITUDE[effect]

    def test_the_rule_reads_its_two_numbers_from_the_config(self):
        # The share is the dial (0 would switch resonance off) and the floor is
        # what keeps a pile of weak effects from turning a payoff negative.
        self.assertGreater(main.RESONANCE_SHARE, 0)
        self.assertLessEqual(main.RESONANCE_SHARE, 1)
        self.assertGreaterEqual(main.RESONANCE_MIN, 0)
        self.assertLessEqual(main.RESONANCE_MIN, 1)

    def test_a_plain_block_resonates_at_exactly_one(self):
        # No effects, an average roll, or an on/off effect all leave the payoff
        # alone: this is what keeps every existing block paying what it says.
        self.assertEqual(self.game._effect_resonance(self._block()), 1.0)
        self.assertEqual(
            self.game._effect_resonance(self._block([self.PISTON])), 1.0)
        self.assertEqual(
            self.game._effect_resonance(
                self._block([main.Effect.FRAGILE])), 1.0)
        # ...and an UNROLLED block reads the average by definition (see
        # Block.effect_magnitude), so an old save resonates at 1.0 too.
        unrolled = self._block([self.PISTON])
        unrolled.effect_amounts = {}
        self.assertEqual(self.game._effect_resonance(unrolled), 1.0)

    def test_a_strong_roll_scales_the_payoff_up_by_its_deviation(self):
        strong = self._block([self.PISTON],
                             {self.PISTON: self._average(self.PISTON) * 1.5})
        self.assertAlmostEqual(
            self.game._effect_resonance(strong),
            1 + main.RESONANCE_SHARE * 0.5)
        self.assertAlmostEqual(self.game._resonant_amount(strong),
                               30 * (1 + main.RESONANCE_SHARE * 0.5))

    def test_a_weak_roll_scales_it_down(self):
        weak = self._block([self.PISTON],
                           {self.PISTON: self._average(self.PISTON) * 0.6})
        self.assertAlmostEqual(
            self.game._effect_resonance(weak),
            1 + main.RESONANCE_SHARE * -0.4)

    def test_several_effects_add_their_deviations_up(self):
        one = self._block([self.PISTON],
                          {self.PISTON: self._average(self.PISTON) * 1.5})
        two = self._block(
            [self.PISTON, self.CONVEYOR],
            {self.PISTON: self._average(self.PISTON) * 1.5,
             self.CONVEYOR: self._average(self.CONVEYOR) * 1.5})
        self.assertGreater(self.game._effect_resonance(two),
                           self.game._effect_resonance(one))
        # A strong one and a weak one cancel out, exactly.
        mixed = self._block(
            [self.PISTON, self.CONVEYOR],
            {self.PISTON: self._average(self.PISTON) * 1.5,
             self.CONVEYOR: self._average(self.CONVEYOR) * 0.5})
        self.assertAlmostEqual(self.game._effect_resonance(mixed), 1.0)

    def test_the_factor_never_falls_below_the_floor(self):
        effects = [self.PISTON, self.CONVEYOR, self.REPULSOR]
        amounts = {effect: self._average(effect) * 0.2 for effect in effects}
        block = self._block(effects, amounts)
        self.assertEqual(self.game._effect_resonance(block), main.RESONANCE_MIN)

    def test_an_on_off_effect_cannot_help_or_hurt(self):
        # Fragile/Portal/Slippery/Zipper/Growing/Shrinking/Splitter/Gravity have
        # no magnitude to compare, so they simply do not enter the sum.
        strong = self._block([self.PISTON],
                             {self.PISTON: self._average(self.PISTON) * 1.5})
        with_fragile = self._block(
            [self.PISTON, main.Effect.FRAGILE],
            {self.PISTON: self._average(self.PISTON) * 1.5})
        self.assertEqual(self.game._effect_resonance(with_fragile),
                         self.game._effect_resonance(strong))


class ResonancePayoffTests(GameTestCase):
    """The factor landing in the payoff the collision actually pays."""

    PISTON = main.Effect.PISTON

    def setUp(self):
        super().setUp()
        self.game.score_chips = 0
        self.game.score_mult = 0
        self.marble = main.Marble(0, 0)

    def _block(self, scorer=main.Scorer.CHIPS_ADD, amount=30, rolled=1.5):
        amounts = {}
        if rolled is not None:
            amounts = {self.PISTON: main.Effect.MAGNITUDE[self.PISTON] * rolled}
        return main.Block(2, 3, shape=main.Shape.RECT, scorer=scorer,
                          scorer_amount=amount, effects=[self.PISTON],
                          effect_amounts=amounts)

    def _fire(self, block, marble=None):
        """Trigger the block once, as a collision does (see the payoff door)."""
        marble = marble or self.marble
        chips, mult = self.game.score_chips, self.game.score_mult
        self.assertTrue(self.game._apply_block_score_effect(marble, block))
        return self.game.score_chips - chips, self.game.score_mult - mult

    def test_chips_scale(self):
        chips, _mult = self._fire(self._block())
        factor = 1 + main.RESONANCE_SHARE * 0.5
        self.assertAlmostEqual(chips, 30 * factor)
        # ...and an average roll still pays the plain 30.
        self.assertEqual(self._fire(self._block(rolled=None))[0], 30)

    def test_mult_scales(self):
        _chips, mult = self._fire(self._block(main.Scorer.MULT_ADD, 4))
        factor = 1 + main.RESONANCE_SHARE * 0.5
        self.assertAlmostEqual(mult, 4 * factor)

    def test_cash_scales_as_whole_dollars(self):
        self.game.cash = 0
        self._fire(self._block(main.Scorer.CASH, 15))
        factor = 1 + main.RESONANCE_SHARE * 0.5
        self.assertEqual(self.game.cash, round(15 * factor))

    def test_an_xmult_scorer_multiplies_by_the_resonant_factor(self):
        # The multiplier lives on the scoring MARBLE (see Game.score_mult), so it
        # is set there: the block multiplies what the marble already holds.
        self.marble.mult = 4
        self._fire(self._block(main.Scorer.MULT_MUL, 1.5))
        factor = 1 + main.RESONANCE_SHARE * 0.5
        self.assertAlmostEqual(self.game.score_mult, 4 * 1.5 * factor)

    def test_a_per_unit_scorer_scales_its_rate(self):
        # Cluster pays its magnitude per adjacent block, so a strong piston
        # raises the rate AND therefore the payoff (see _cluster_units).
        for dx, dy in ((1, 0), (-1, 0)):
            self.game.grid[(2 + dx, 3 + dy)] = main.Block(
                2 + dx, 3 + dy, shape=main.Shape.RECT, scorer=main.Scorer.CHIPS_ADD,
                scorer_amount=10)
        factor = 1 + main.RESONANCE_SHARE * 0.5
        _chips, mult = self._fire(self._block(main.Scorer.CLUSTER, 3))
        self.assertAlmostEqual(mult, 3 * factor * 2)

    def test_a_count_payoff_is_left_alone(self):
        # Parts banks ONE component a trigger whatever the block's effects are:
        # a count is not a magnitude, so resonance cannot touch it.
        before = self.game.parts_run_gain
        self._fire(self._block(main.Scorer.PARTS, 1))
        self.assertEqual(self.game.parts_run_gain, before + 1)

    def test_the_payoff_is_never_negative(self):
        block = main.Block(2, 3, shape=main.Shape.RECT,
                           scorer=main.Scorer.CHIPS_ADD, scorer_amount=30,
                           effects=[self.PISTON, main.Effect.CONVEYOR,
                                    main.Effect.REPULSOR],
                           effect_amounts={
                               self.PISTON: main.Effect.MAGNITUDE[self.PISTON] * 0.2,
                               main.Effect.CONVEYOR: main.Effect.MAGNITUDE[
                                   main.Effect.CONVEYOR] * 0.2,
                               main.Effect.REPULSOR: main.Effect.MAGNITUDE[
                                   main.Effect.REPULSOR] * 0.2})
        chips, _mult = self._fire(block)
        self.assertGreater(chips, 0)
        self.assertAlmostEqual(chips, 30 * main.RESONANCE_MIN)


class ResonanceCatalogueTests(GameTestCase):
    """Which scorers can resonate, and what the sidebar says about it."""

    def test_the_magnitude_scorers_are_the_resonant_ones(self):
        for scorer in (main.Scorer.CHIPS_ADD, main.Scorer.MULT_ADD,
                       main.Scorer.MULT_MUL, main.Scorer.SHARP,
                       main.Scorer.SATANIC, main.Scorer.EFFECTIVE,
                       main.Scorer.CASH, main.Scorer.CLUSTER,
                       main.Scorer.SUMMIT, main.Scorer.SEED,
                       # Gilded's magnitude is the rate it gilds at (user
                       # request: "make 0.2 its magnitude").
                       main.Scorer.GILDED):
            with self.subTest(scorer=main.Scorer.name(scorer)):
                self.assertIn(scorer, main.Scorer.RESONANT)
        # The count-payers and the fixed-reward ones pay something that is not
        # their magnitude, so nothing about an effect can scale them.
        for scorer in (main.Scorer.NONE, main.Scorer.START, main.Scorer.FINISH,
                       main.Scorer.PARTS, main.Scorer.FRESH, main.Scorer.DRILL,
                       main.Scorer.PACKED, main.Scorer.WHISTLE,
                       main.Scorer.QUICK, main.Scorer.RANDOM,
                       main.Scorer.LUCKY, main.Scorer.BOMB, main.Scorer.ECHO):
            with self.subTest(scorer=main.Scorer.name(scorer)):
                self.assertNotIn(scorer, main.Scorer.RESONANT)
        # ...and no enemy resonates: it never pays the player anything.
        for scorer in main.Scorer.ENEMY_SCORERS:
            self.assertNotIn(scorer, main.Scorer.RESONANT)

    def _row(self, block):
        return dict(self.game._describe_item(block)).get("Resonance")

    def _block(self, scorer=main.Scorer.CHIPS_ADD, amount=30, rolled=1.5,
               effects=None):
        piston = main.Effect.PISTON
        effects = [piston] if effects is None else effects
        amounts = {} if rolled is None else {
            piston: main.Effect.MAGNITUDE[piston] * rolled}
        return main.Block(2, 3, shape=main.Shape.RECT, scorer=scorer,
                          scorer_amount=amount, effects=effects,
                          effect_amounts=amounts)

    def test_a_resonant_block_says_what_its_effects_do(self):
        row = self._row(self._block())
        self.assertIsNotNone(row)
        factor = 1 + main.RESONANCE_SHARE * 0.5
        self.assertIn(f"x{self.game._particle_amount_text(factor)}", row)
        self.assertIn("30 -> ", row)
        self.assertIn(f"{self.game._particle_amount_text(30 * factor)}", row)

    def test_an_average_block_says_nothing(self):
        # Nothing to explain: the payoff is exactly what the Scorer row states.
        self.assertIsNone(self._row(self._block(rolled=None)))
        self.assertIsNone(self._row(self._block(effects=[])))

    def test_a_count_scorer_says_nothing_even_with_strong_effects(self):
        self.assertIsNone(self._row(self._block(main.Scorer.PARTS, 1)))
        self.assertIsNone(self._row(self._block(main.Scorer.FRESH, 1)))

    def test_a_token_says_it_too(self):
        # A kept block fires exactly like a collision, so it reads the same.
        token = main.ScorerToken(self._block(), runs_left=None)
        row = dict(self.game._describe_item(token)).get("Resonance")
        self.assertIsNotNone(row)
        self.assertIn("x", row)
