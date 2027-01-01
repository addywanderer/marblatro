"""Mimic Ball: copy every effect of the first block it touches for the roll.

User request: "add 1. **Mimic Ball** *(Legendary)* — copies ALL effects of the
first block it touches for the rest of the roll, e.g. becoming bouncy after
touching a Bouncy block or phasing after a Ghost block."
"""

from tests.game_test_case import *


class MimicBallTests(GameTestCase):
    def _marble(self, marble_type):
        marble = self._add_marble()
        main._configure_marble_type(marble, marble_type)
        return marble

    def _touch(self, marble, block):
        self.game.run_active = True
        marble.collisions_this_tick = [block]
        marble.collisions_last_tick = []
        self.game._handle_block_contacts([block])

    def _block(self, cell=(1, 1), effects=()):
        block = main.Block(cell[0], cell[1], effects=list(effects))
        block.triggers_left = 1
        self.game.grid[cell] = block
        return block

    def test_the_catalogue_row(self):
        value = main.MarbleType.MIMIC_BALL
        self.assertEqual(main.MarbleType.name(value), "Mimic Ball")
        self.assertEqual(main.marble_rarity(value), main.Rarity.LEGENDARY)
        self.assertIn(value, main.MarbleType.ORDER)
        self.assertTrue(main.marble_stats(value)["mimic"])
        self.assertIn("effects",
                      main.MarbleType.description(value).lower())

    def test_it_copies_every_effect_of_the_first_block(self):
        marble = self._marble(main.MarbleType.MIMIC_BALL)
        block = self._block(effects=(
            main.Effect.BOUNCY, main.Effect.PHASE, main.Effect.SLIPPERY))

        self._touch(marble, block)

        self.assertTrue(marble.mimic_done)
        self.assertEqual(marble.mimic_effects,
                         {main.Effect.BOUNCY, main.Effect.PHASE,
                          main.Effect.SLIPPERY})
        self.assertTrue(marble.bouncy)
        self.assertEqual(marble.phase_timer, float("inf"))

    def test_it_becomes_bouncy_after_a_bouncy_block(self):
        marble = self._marble(main.MarbleType.MIMIC_BALL)
        self._touch(marble, self._block(effects=[main.Effect.BOUNCY]))
        self.assertIn(main.Effect.BOUNCY, marble.mimic_effects)
        self.assertTrue(marble.bouncy)
        self.assertAlmostEqual(marble.mimic_bouncy, 1.0)

    def test_it_keeps_phasing_after_a_phase_block(self):
        marble = self._marble(main.MarbleType.MIMIC_BALL)
        self._touch(marble, self._block(effects=[main.Effect.PHASE]))
        self.assertIn(main.Effect.PHASE, marble.mimic_effects)
        self.assertEqual(marble.phase_timer, float("inf"))
        with mock.patch.object(marble.physics, "update"):
            self.game.update()
        self.assertEqual(marble.phase_timer, float("inf"))

    def test_only_the_first_block_is_copied(self):
        marble = self._marble(main.MarbleType.MIMIC_BALL)
        self._touch(marble, self._block((1, 1)))
        self.assertTrue(marble.mimic_done)
        self.assertEqual(marble.mimic_effects, set())

        self._touch(marble, self._block((2, 1), effects=[main.Effect.BOUNCY]))
        self.assertEqual(marble.mimic_effects, set())
        self.assertFalse(marble.bouncy)

    def test_a_later_block_does_not_replace_the_first_blocks_effects(self):
        marble = self._marble(main.MarbleType.MIMIC_BALL)
        self._touch(marble, self._block(
            (1, 1), effects=[main.Effect.BOUNCY]))
        self._touch(marble, self._block((2, 1), effects=[main.Effect.PHASE]))
        self.assertEqual(marble.mimic_effects, {main.Effect.BOUNCY})
        self.assertTrue(marble.bouncy)
        self.assertEqual(marble.phase_timer, 0.0)

    def test_it_copies_gravity_and_sticky_values_too(self):
        marble = self._marble(main.MarbleType.MIMIC_BALL)
        gravity = self._block((1, 1), effects=[main.Effect.GRAVITY])
        gravity.angle = 90
        self._touch(marble, gravity)
        self.assertIn(main.Effect.GRAVITY, marble.mimic_effects)
        self.assertTrue(np.allclose(marble.gravity_dir_override,
                                    gravity.get_gravity_direction))
        self.assertEqual(marble.gravity_timer, float("inf"))

        sticky = self._marble(main.MarbleType.VANILLA)
        sticky.mimic = True
        sticky_block = self._block((3, 1), effects=[main.Effect.STICKY])
        sticky_block.effect_amounts[main.Effect.STICKY] = 3.0
        self._touch(sticky, sticky_block)
        self.assertIn(main.Effect.STICKY, sticky.mimic_effects)
        self.assertEqual(sticky.mimic_magnitudes[main.Effect.STICKY], 3.0)
        self.assertGreater(sticky.mimic_sticky_eject, 0.0)
