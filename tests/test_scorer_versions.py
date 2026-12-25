"""Scorer pieces carry block-style versions, and pass them to assembled blocks."""

from tests.game_test_case import *


class ScorerVersionRollTests(GameTestCase):
    """The version a dealt scorer piece arrives with."""

    def test_the_roll_is_the_same_probability_function_as_a_block(self):
        random.seed(4321)
        blocks = [main.rolling.random_block_extra_triggers() for _ in range(500)]
        random.seed(4321)
        scorers = [main.rolling.random_scorer_extra_triggers() for _ in range(500)]
        self.assertEqual(scorers, blocks)

    def test_a_shop_scorer_piece_takes_the_rolled_tier(self):
        for extra in (0, 1, 2, 3):
            with self.subTest(extra=extra):
                with mock.patch.object(main.rolling,
                                       "random_block_extra_triggers",
                                       return_value=extra):
                    piece = self.game.shop._scorer_offer(
                        main.Scorer.CHIPS_ADD, 0, 0)
                self.assertEqual(piece.kind, main.Component.SCORER)
                self.assertEqual(piece.trigger_limit, 1 + extra)
                self.assertEqual(piece.version, 1 + extra)

    def test_scorer_pack_options_can_come_out_upgraded(self):
        random.seed(2468)
        versions = set()
        pieces = 0
        for _ in range(200):
            option = self.game.shop._offer_of(main.Pack.SCORER, 0, 0)
            self.assertIn(option.kind, (main.Component.SCORER, "block"))
            if option.kind != main.Component.SCORER:
                continue
            pieces += 1
            versions.add(option.trigger_limit)
        self.assertGreater(pieces, 20)
        self.assertIn(1, versions)
        self.assertTrue(any(version >= 2 for version in versions), versions)

    def test_a_versioned_piece_reads_its_version_and_trigger(self):
        piece = main.Component.scorer_component(main.Scorer.CHIPS_ADD,
                                                amount=30, trigger_limit=3)
        self.assertEqual(piece.trigger_limit, 3)
        self.assertEqual(piece.version, 3)
        self.assertIn("v3", self.game._item_name(piece))
        rows = dict(self.game._describe_item(piece))
        self.assertIn("v3", rows["Trigger"])
        self.assertIn(main.Modifier.description(main.Modifier.RETRIGGERABLE),
                      rows["Modifier - Retriggerable"])


class ScorerVersionAssemblyTests(GameTestCase):
    """What a versioned scorer piece builds."""

    def _assemble(self, piece, shape=None):
        self.game.toolbox.items.clear()
        if shape is not None:
            shape_piece = main.Component.shape_component(shape)
            self.game.toolbox.add(shape_piece)
            self.game._use_component(shape_piece)
        self.game.toolbox.add(piece)
        self.game._use_component(piece)
        self.game._assemble_block()
        return next((block for block in self.game.grid.values()
                     if getattr(block, "scorer", None) == piece.value), None)

    def _block_item(self):
        return next(item for item in self.game.toolbox.every_item()
                    if getattr(item, "kind", None) == "block")

    def test_a_v3_scorer_piece_assembles_a_v3_block(self):
        piece = main.Component.scorer_component(main.Scorer.CHIPS_ADD,
                                                amount=30, trigger_limit=3)
        placed = self._assemble(piece, shape=main.Shape.RECT)

        block_item = self._block_item()
        self.assertEqual(block_item.trigger_limit, 3)
        if placed is not None:
            self.assertEqual(placed.trigger_limit, 3)
            self.assertEqual(placed.triggers_left, 3)

    def test_a_v1_scorer_piece_assembles_a_v1_block(self):
        piece = main.Component.scorer_component(main.Scorer.CHIPS_ADD,
                                                amount=30)
        self._assemble(piece, shape=main.Shape.RECT)
        self.assertEqual(self._block_item().trigger_limit, 1)

    def test_a_versioned_piece_keeps_its_tier_on_a_portal_pair(self):
        piece = main.Component.scorer_component(main.Scorer.CHIPS_ADD,
                                                amount=30, trigger_limit=4)
        portal = main.Component.effect_component(main.Effect.PORTAL)
        self.game.toolbox.items.clear()
        for part in (piece, portal):
            self.game.toolbox.add(part)
            self.game._use_component(part)
        self.game._assemble_block()

        blocks = [item for item in self.game.toolbox.every_item()
                  if getattr(item, "kind", None) == "block"]
        self.assertEqual(len(blocks), 2)
        self.assertEqual([block.trigger_limit for block in blocks], [4, 4])

    def test_disassembling_a_block_preserves_the_scorer_tier(self):
        self.game.toolbox.items.clear()
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 30, 20, "Rect +Chips",
                               trigger_limit=3)
        self.game.toolbox.add(block)
        self.game._equip_block(block)
        self.game._disassemble_block()

        scorer = next(item for item in self.game.toolbox.every_item()
                      if getattr(item, "kind", None) == main.Component.SCORER)
        self.assertEqual(scorer.trigger_limit, 3)

    def test_a_versioned_piece_survives_a_save(self):
        piece = main.Component.scorer_component(main.Scorer.CHIPS_ADD,
                                                amount=30, trigger_limit=3)
        loaded = save_system._deserialize_item(
            save_system._serialize_item(piece))
        self.assertEqual(loaded.trigger_limit, 3)
        self.assertEqual(loaded.version, 3)
