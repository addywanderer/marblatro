"""Packs and structures can be negative, golden and diamond.

User request: "make packs and structures able to be negative, golden, and
diamond ... unlocking a structure with a modifier creates a pack with the same
modifier. Opening a negative pack makes all of its contents negative, opening a
golden pack makes all of its contents golden, etc. there is a 3% chance for a
pack/structure to be negative, 3% for golden, and 1% for diamond." Golden and
diamond exclude each other; negative may ride on either.
"""

from unittest import mock

from tests.game_test_case import *


def _pack(options=(), quality=None):
    pack = main.ItemPack(main.Pack.CARD, main.Pack.NORMAL, list(options), 10)
    if quality is not None:
        pack.quality = quality
    return pack


def _concrete(amount=main.MAGNITUDES.CONCRETE_CHIPS):
    return main.PassiveItem(main.Passive.CONCRETE, 16, amount=amount)


class PackStructureChanceTests(GameTestCase):
    """The 3% negative, 3% golden and 1% diamond rolls."""

    def test_the_chances_are_three_three_and_one_percent(self):
        self.assertEqual(main.rolling.PACK_STRUCTURE_NEGATIVE_CHANCE, 0.03)
        self.assertEqual(main.rolling.PACK_STRUCTURE_GOLDEN_CHANCE, 0.03)
        self.assertEqual(main.rolling.PACK_STRUCTURE_DIAMOND_CHANCE, 0.01)

    def test_the_roll_lands_one_tier_and_negative_can_stack(self):
        cases = [
            (0.01, 0.005, True, main.Quality.DIAMOND),
            (0.50, 0.005, False, main.Quality.DIAMOND),
            (0.01, 0.020, True, main.Quality.GOLDEN),
            (0.50, 0.020, False, main.Quality.GOLDEN),
            (0.50, 0.500, False, main.Quality.NORMAL),
        ]
        for negative_roll, quality_roll, cursed, quality in cases:
            with self.subTest(negative=negative_roll, quality=quality_roll):
                pack = _pack()
                with mock.patch.object(main.rolling.random, "random",
                                       side_effect=[negative_roll,
                                                    quality_roll]):
                    main.rolling.roll_pack_structure_modifiers(pack)
                self.assertEqual(main.Quality.of(pack), quality)
                self.assertEqual(
                    main.Modifier.has(pack, main.Modifier.NEGATIVE), cursed)
                self.assertFalse(
                    main.Modifier.has(pack, main.Modifier.GOLDEN)
                    and main.Modifier.has(pack, main.Modifier.DIAMOND))

    def test_the_roll_happens_once_per_pack_or_structure(self):
        pack = _pack()
        with mock.patch.object(main.rolling.random, "random",
                               return_value=0.005):
            self.assertTrue(main.rolling.roll_pack_structure_modifiers(pack))
            self.assertFalse(main.rolling.roll_pack_structure_modifiers(pack))

    def test_generated_packs_and_structures_take_the_roll(self):
        with mock.patch.object(main.rolling.random, "random",
                               return_value=0.005):
            item_pack = self.game.shop._roll_pack(main.Pack.CARD,
                                                  main.Pack.NORMAL)
            structure = self.game.shop._random_offer(0, 0)
            ball = main.roll_ball_pack()
            marble = main.roll_marble_pack(main.Rarity.COMMON)
        for item in (item_pack, structure, ball, marble):
            with self.subTest(kind=getattr(item, "kind", None)):
                self.assertEqual(main.Quality.of(item), main.Quality.DIAMOND)
                self.assertTrue(main.Modifier.has(
                    item, main.Modifier.NEGATIVE))
        for option in ball.options:
            with self.subTest(ball_option=option.name):
                self.assertEqual(main.Quality.of(option), main.Quality.DIAMOND)
                self.assertTrue(main.Modifier.has(
                    option, main.Modifier.NEGATIVE))

    def test_golden_and_diamond_never_share_an_item(self):
        pack = _pack()
        main.Modifier.add(pack, main.Modifier.GOLDEN, 1)
        main.Modifier.add(pack, main.Modifier.DIAMOND, 1)
        self.assertEqual(main.Quality.of(pack), main.Quality.DIAMOND)
        self.assertFalse(main.Modifier.has(pack, main.Modifier.GOLDEN))
        main.Modifier.add(pack, main.Modifier.GOLDEN, 1)
        self.assertEqual(main.Quality.of(pack), main.Quality.GOLDEN)
        self.assertFalse(main.Modifier.has(pack, main.Modifier.DIAMOND))


class PackContentsModifierTests(GameTestCase):
    """Opening a modified pack passes its modifier onto every option."""

    def test_a_golden_pack_makes_its_contents_golden(self):
        option = _concrete()
        pack = _pack([option], main.Quality.GOLDEN)
        self.game._open_pack(pack, 0)
        self.assertEqual(main.Quality.of(option), main.Quality.GOLDEN)
        self.assertEqual(option.amount, main.MAGNITUDES.CONCRETE_CHIPS * 2)

    def test_a_diamond_pack_makes_its_contents_diamond(self):
        option = _concrete()
        pack = _pack([option], main.Quality.DIAMOND)
        self.game._open_pack(pack, 0)
        self.assertEqual(main.Quality.of(option), main.Quality.DIAMOND)
        self.assertEqual(option.amount, main.MAGNITUDES.CONCRETE_CHIPS * 4)

    def test_a_negative_pack_makes_its_contents_negative(self):
        option = _concrete()
        shape = main.Component.shape_component(main.Shape.PIPE)
        pack = _pack([option, shape])
        main.Modifier.add(pack, main.Modifier.NEGATIVE, 1)
        self.game._open_pack(pack, 0)
        self.assertTrue(main.Modifier.has(option, main.Modifier.NEGATIVE))
        self.assertAlmostEqual(
            option.amount,
            main.components.scale_magnitude(main.MAGNITUDES.CONCRETE_CHIPS,
                                            main.NEGATIVE_FACTOR))
        # A shape has no magnitude, so it cannot be negative (user request:
        # "Make items without a magnitude unable to be golden, diamond, or
        # negative unless otherwise specified").
        self.assertFalse(main.Modifier.has(shape, main.Modifier.NEGATIVE))

    def test_a_golden_negative_pack_turns_both_on(self):
        option = _concrete()
        pack = _pack([option], main.Quality.GOLDEN)
        main.Modifier.add(pack, main.Modifier.NEGATIVE, 1)
        self.game._open_pack(pack, 0)
        self.assertEqual(main.Quality.of(option), main.Quality.GOLDEN)
        self.assertTrue(main.Modifier.has(option, main.Modifier.NEGATIVE))
        self.assertAlmostEqual(
            option.amount,
            main.components.scale_magnitude(
                main.MAGNITUDES.CONCRETE_CHIPS * 2,
                main.NEGATIVE_FACTOR))

    def test_a_golden_ball_pack_makes_its_marble_packs_golden(self):
        with mock.patch.object(main.rolling.random, "random", return_value=0.5):
            ball = main.roll_ball_pack()
        ball.quality = main.Quality.GOLDEN
        self.game._open_pack(ball, 0)
        self.assertTrue(ball.options)
        for marble_pack in ball.options:
            self.assertEqual(main.Quality.of(marble_pack),
                             main.Quality.GOLDEN)
        marble_pack = ball.options[0]
        before = [option.amount for option in marble_pack.options]
        self.game.open_pack = None
        self.game._open_pack(marble_pack, 0)
        for option, copies in zip(marble_pack.options, before):
            self.assertEqual(main.Quality.of(option), main.Quality.GOLDEN)
            self.assertEqual(option.amount, copies * 2)

    def test_opening_the_same_pack_twice_does_not_double_twice(self):
        option = _concrete()
        pack = _pack([option], main.Quality.GOLDEN)
        self.game._apply_pack_modifiers(pack)
        self.game._apply_pack_modifiers(pack)
        self.assertEqual(main.Quality.of(option), main.Quality.GOLDEN)
        self.assertEqual(option.amount, main.MAGNITUDES.CONCRETE_CHIPS * 2)

    def test_a_golden_pack_scales_a_resource_options_points(self):
        option = main.ResourceOption(main.Scorer.PICKY, 1.0, 1.0)
        pack = _pack([option], main.Quality.GOLDEN)
        self.game._open_pack(pack, 0)
        self.assertEqual(main.Quality.of(option), main.Quality.GOLDEN)
        self.assertAlmostEqual(option.amount, 2.0)
        self.assertAlmostEqual(option.points, 2.0)

    def test_a_golden_pack_marks_both_halves_of_a_paired_block(self):
        option = main.BlockItem(0, 0, main.Shape.KEY, main.Effect.NONE,
                                main.Scorer.CHIPS_ADD, 30, 10, "Key +Chips")
        pack = _pack([option], main.Quality.GOLDEN)
        self.game._open_pack(pack, 0)
        taken, _message = self.game._receive_pack_item(pack.options[0])
        self.assertTrue(taken)
        halves = [item for item in self.game.toolbox.items
                  if getattr(item, "kind", None) == "block"
                  and item.shape in (main.Shape.KEY, main.Shape.LOCK)]
        self.assertEqual(len(halves), 2)
        for half in halves:
            self.assertEqual(main.Quality.of(half), main.Quality.GOLDEN)
            self.assertEqual(half.scorer_amount, 60)


class StructureModifierTests(GameTestCase):
    """Opening a modified structure hands over a pack with the same modifier."""

    def test_a_golden_structure_creates_a_golden_pack(self):
        structure = main.StructureItem(main.Structure.PIT, 0)
        structure.quality = main.Quality.GOLDEN
        reward = self.game._structure_rewards("pack", main.Pack.PART,
                                              structure=structure)[0]
        self.assertEqual(main.Quality.of(reward), main.Quality.GOLDEN)
        self.assertFalse(main.Modifier.has(reward, main.Modifier.NEGATIVE))

    def test_a_diamond_structure_creates_a_diamond_pack(self):
        structure = main.StructureItem(main.Structure.PIT, 0)
        structure.quality = main.Quality.DIAMOND
        reward = self.game._structure_rewards("pack", main.Pack.PART,
                                              structure=structure)[0]
        self.assertEqual(main.Quality.of(reward), main.Quality.DIAMOND)

    def test_a_negative_structure_creates_a_negative_pack(self):
        structure = main.StructureItem(main.Structure.PIT, 0)
        main.Modifier.add(structure, main.Modifier.NEGATIVE, 1)
        reward = self.game._structure_rewards("pack", main.Pack.PART,
                                              structure=structure)[0]
        self.assertTrue(main.Modifier.has(reward, main.Modifier.NEGATIVE))
        self.assertEqual(main.Quality.of(reward), main.Quality.NORMAL)

    def test_a_golden_negative_structure_creates_the_same_pack(self):
        structure = main.StructureItem(main.Structure.PIT, 0)
        structure.quality = main.Quality.DIAMOND
        main.Modifier.add(structure, main.Modifier.NEGATIVE, 1)
        reward = self.game._structure_rewards("pack", main.Pack.PART,
                                              structure=structure)[0]
        self.assertEqual(main.Quality.of(reward), main.Quality.DIAMOND)
        self.assertTrue(main.Modifier.has(reward, main.Modifier.NEGATIVE))

    def test_opening_a_negative_structure_pack_makes_its_options_negative(self):
        structure = main.StructureItem(main.Structure.PIT, 0)
        main.Modifier.add(structure, main.Modifier.NEGATIVE, 1)
        reward = self.game._structure_rewards("pack", main.Pack.PART,
                                              structure=structure)[0]
        self.game._open_pack(reward, 0)
        self.assertTrue(reward.options)
        eligible = [option for option in reward.options
                    if main.components.can_take_quality_or_curse(option)]
        self.assertTrue(eligible)
        for option in eligible:
            self.assertTrue(main.Modifier.has(option,
                                              main.Modifier.NEGATIVE))
        for option in reward.options:
            if not main.components.can_take_quality_or_curse(option):
                self.assertFalse(main.Modifier.has(
                    option, main.Modifier.NEGATIVE))


class NonPackStructureModifierTests(GameTestCase):
    """Negative structures that pay in things other than packs.

    User request: "make negative structures that do not give packs (ex. chest,
    dice tower) give negative versions of what they normally give, or 2x what
    they normally give. ex. a negative chest would give 2 x 30$ = 60$, and a
    negative dice tower would give negative rerolls."
    """

    def _structure(self, value):
        return main.StructureItem(value, main.Structure.PRICES[value])

    def test_a_negative_chest_doubles_its_cash(self):
        structure = self._structure(main.Structure.CHEST)
        main.Modifier.add(structure, main.Modifier.NEGATIVE, 1)
        start = self.game.cash
        with mock.patch.object(main.random, "randint", return_value=30):
            made = self.game._pay_structure_reward(structure, main.Verb.BREAK)
        self.assertEqual(self.game.cash - start, 60)
        self.assertIn("$60", made)
        self.assertEqual(self.game.run_cash_gained, 0)

    def test_a_negative_dice_tower_gives_negative_reroll_cards(self):
        structure = self._structure(main.Structure.DICE_TOWER)
        main.Modifier.add(structure, main.Modifier.NEGATIVE, 1)
        with mock.patch.object(main.random, "randint", return_value=3):
            made = self.game._pay_structure_reward(structure, main.Verb.REVEAL)
        cards = [card for card in self.game.actions
                 if getattr(card, "value", None) == main.Action.REROLL]
        self.assertEqual(len(cards), 3)
        for card in cards:
            self.assertTrue(main.Modifier.has(card, main.Modifier.NEGATIVE))
            self.assertTrue(card.negative_rolled)
        self.assertIn("negative Reroll", made)

    def test_a_negative_survey_stone_doubles_its_board_squares(self):
        structure = self._structure(main.Structure.SURVEY_STONE)
        main.Modifier.add(structure, main.Modifier.NEGATIVE, 1)
        with mock.patch.object(main.random, "randint", return_value=5), \
                mock.patch.object(self.game, "_grant_locked_units",
                                  return_value=10) as grant:
            made = self.game._pay_structure_reward(structure, main.Verb.REVEAL)
        grant.assert_called_once_with(10, announce=False)
        self.assertIn("10 board squares", made)

    def test_a_negative_mirror_gives_a_negative_action(self):
        structure = self._structure(main.Structure.MIRROR)
        main.Modifier.add(structure, main.Modifier.NEGATIVE, 1)
        reward = self.game._structure_rewards(
            "action", main.Action.RECOGNITION, structure=structure)[0]
        self.assertTrue(main.Modifier.has(reward, main.Modifier.NEGATIVE))


class PackStructureSaveTests(GameTestCase):
    """Modifiers on packs and structures ride the save like any other item's."""

    def test_level_structure_modifiers_are_replayed_on_load(self):
        # User report: "when I closed a save and then reopened it, one of the
        # structures in the save turned from its normal version into its
        # diamond version." The level's structures are not saved as items, so
        # their born modifiers must be saved apart and replayed by the layout.
        g = self.game
        g.trials_enabled = False
        g._begin_level(deal_pack=False)
        structures = [item for item in g.shop.items
                      if getattr(item, "plan_index", None) is not None
                      and not getattr(item, "is_bonus_structure", False)]
        self.assertGreaterEqual(len(structures), 2)
        diamond, normal = structures[0], structures[1]
        diamond.quality = main.Quality.DIAMOND
        diamond.negative_rolled = True
        normal.quality = main.Quality.NORMAL
        main.Modifier.set_stacks(normal, main.Modifier.NEGATIVE, 0)
        normal.negative_rolled = True
        data = main.save_system._save_data(g)

        fresh = main.Game()
        fresh.trials_enabled = False

        def force_diamond(item):
            main.Modifier.set_stacks(item, main.Modifier.DIAMOND, 1)
            item.negative_rolled = True
            return True

        with mock.patch.object(main.rolling, "roll_pack_structure_modifiers",
                               side_effect=force_diamond):
            main.save_system._load_save_data(fresh, data, 1)
        loaded = {item.plan_index: item for item in fresh.shop.items
                  if getattr(item, "plan_index", None) is not None
                  and not getattr(item, "is_bonus_structure", False)}
        self.assertEqual(main.Quality.of(loaded[diamond.plan_index]),
                         main.Quality.DIAMOND)
        self.assertEqual(main.Quality.of(loaded[normal.plan_index]),
                         main.Quality.NORMAL)

    def test_pack_and_structure_modifiers_round_trip(self):
        option = _concrete()
        pack = _pack([option], main.Quality.DIAMOND)
        main.Modifier.add(pack, main.Modifier.NEGATIVE, 1)
        self.game._apply_pack_modifiers(pack)
        structure = main.StructureItem(main.Structure.PIT, 0)
        structure.quality = main.Quality.GOLDEN
        main.Modifier.add(structure, main.Modifier.NEGATIVE, 1)
        for item in (pack, structure):
            with self.subTest(kind=item.kind):
                data = main.save_system._serialize_item(item)
                restored = main.save_system._deserialize_item(data)
                self.assertEqual(main.Quality.of(restored),
                                 main.Quality.of(item))
                self.assertTrue(main.Modifier.has(restored,
                                                  main.Modifier.NEGATIVE))
                if item is pack:
                    self.assertEqual(main.Quality.of(restored.options[0]),
                                     main.Quality.DIAMOND)
                    self.assertTrue(main.Modifier.has(
                        restored.options[0], main.Modifier.NEGATIVE))


class PackStructureCollectionTests(GameTestCase):
    """The collection's N view can show negative packs and structures."""

    def test_packs_and_structures_have_negative_codex_copies(self):
        self.game._unlock_entire_collection()
        for kind, value in (("pack", main.Pack.CARD),
                            ("structure", main.Structure.PIT)):
            with self.subTest(kind=kind):
                entry = next(entry for entry in self.game._collection_entries()
                             if entry[0] == kind and entry[1] == value)
                item = self.game._collection_negative_item(entry)
                self.assertIsNotNone(item)
                self.assertTrue(main.Modifier.has(item,
                                                  main.Modifier.NEGATIVE))


class PackStructureArtTests(GameTestCase):
    """Negative packs and structures wear the NEGATIVE look on their tiles."""

    def _tile(self, item):
        rect = pygame.Rect(100, 100, main.GRID_SIZE, main.GRID_SIZE)
        self.game.screen.fill((0, 0, 0), rect)
        main.ui.draw_shop_item(self.game.screen, item, rect)
        return [[tuple(self.game.screen.get_at((x, y)))[:3]
                 for x in range(rect.left, rect.right)]
                for y in range(rect.top, rect.bottom)]

    def test_a_negative_pack_and_structure_differ_from_the_plain_ones(self):
        pack = _pack()
        structure = main.StructureItem(main.Structure.PIT, 0)
        for item in (pack, structure):
            with self.subTest(kind=item.kind):
                plain = self._tile(item)
                main.Modifier.add(item, main.Modifier.NEGATIVE, 1)
                negative = self._tile(item)
                self.assertNotEqual(plain, negative)
