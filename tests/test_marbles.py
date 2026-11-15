"""Marbles: their rarity, the ball and marble packs that hand them out, and the
tray a save rolls from.

User request: "instead of the player choosing one marble and sticking with it for
the entire game, replace it with a new system. give each marble a rarity. each
run, a 'ball pack' appears on the board ... ball packs give 1 of 5 options, where
each option is a pack that contains marbles of a different rarity ... legendary
marble packs give 1 copy of the selected marble, epic marble packs give 2 copies,
rare packs give 3 copies, and so on. these marbles are added to an area in the
top bar. players can drag marbles into a hole, then press t to start the 'roll'
with the marble that is in the hole. once the roll ends, the marble is consumed.
pressing r should reset to the last roll, instead of the entire run."
"""

from tests.game_test_case import *  # noqa: F401,F403


class MarbleRarityTests(unittest.TestCase):
    """The rarity tables: one pool per tier, and the copies a pack is worth."""

    def test_every_tier_has_a_pool_of_its_own(self):
        # All five tiers are dealt by SOME pack, so a missing row would make a
        # ball pack's option impossible (see components.MARBLE_POOLS).
        for rarity in main.Rarity.ORDER:
            self.assertTrue(main.marble_pool(rarity), main.Rarity.name(rarity))

    def test_the_new_marbles_sit_in_the_tiers_they_were_asked_for(self):
        # User request: "add splitter ball (epic), gumball (rare), ghost ball
        # (uncommon), steel ball (common), feather ball (epic), glass ball
        # (rare), blunt ball (epic), loaded ball (rare), super ball (legendary),
        # and boulder (common) ... antigravity ball (common)".
        asked = {
            main.MarbleType.STEEL_BALL: main.Rarity.COMMON,
            main.MarbleType.BOULDER: main.Rarity.COMMON,
            main.MarbleType.ANTIGRAVITY_BALL: main.Rarity.COMMON,
            main.MarbleType.GHOST_BALL: main.Rarity.UNUSUAL,
            main.MarbleType.GUM_BALL: main.Rarity.RARE,
            main.MarbleType.GLASS_BALL: main.Rarity.RARE,
            main.MarbleType.LOADED_BALL: main.Rarity.RARE,
            main.MarbleType.SPLITTER_BALL: main.Rarity.EPIC,
            main.MarbleType.FEATHER_BALL: main.Rarity.EPIC,
            main.MarbleType.BLUNT_BALL: main.Rarity.EPIC,
            main.MarbleType.SUPER_BALL: main.Rarity.LEGENDARY,
        }
        for marble_type, rarity in asked.items():
            self.assertEqual(main.marble_rarity(marble_type), rarity,
                             main.MarbleType.name(marble_type))

    def test_every_marble_type_is_in_a_pool_and_named(self):
        # One table of types, one pool per tier: a type nobody deals can never
        # be rolled, and a type with no name or description reads as "Unknown"
        # in the codex and the pack's options.
        dealt = {marble_type for rarity in main.Rarity.ORDER
                 for marble_type in main.marble_pool(rarity)}
        self.assertEqual(dealt, set(main.MarbleType.ORDER))
        self.assertEqual(len(main.MarbleType.ORDER),
                         len(set(main.MarbleType.ORDER)))
        for marble_type in main.MarbleType.ORDER:
            self.assertNotEqual(main.MarbleType.name(marble_type), "Unknown")
            self.assertNotEqual(main.MarbleType.description(marble_type),
                                "Unknown marble.")
            self.assertIn(marble_type, main.MARBLE_STATS)
            self.assertIn(marble_type, main.MARBLE_PALETTE)
            self.assertIn(marble_type, main.ui.MARBLE_ART)

    def test_a_marble_is_named_after_the_lowest_tier_it_is_dealt_in(self):
        # A type in two tiers belongs to the one it enters at.
        self.assertEqual(main.marble_rarity(main.MarbleType.VANILLA),
                         main.Rarity.COMMON)
        self.assertEqual(main.marble_rarity(main.MarbleType.EIGHT_BALL),
                         main.Rarity.UNUSUAL)
        self.assertEqual(main.marble_rarity(main.MarbleType.RUBBER_BALL),
                         main.Rarity.RARE)
        self.assertEqual(main.marble_rarity(main.MarbleType.PING_PONG),
                         main.Rarity.EPIC)

    def test_a_rarer_pack_deals_more_choices_and_fewer_marbles(self):
        counts = [main.marble_pack_option_count(r) for r in main.Rarity.ORDER]
        copies = [main.marble_pack_copies(r) for r in main.Rarity.ORDER]
        self.assertEqual(counts, sorted(counts))          # 3..6, rising
        self.assertEqual(copies, sorted(copies, reverse=True))  # 5..1, falling
        self.assertEqual(counts[0], 3)
        self.assertEqual(counts[-1], 6)
        self.assertEqual(copies[0], 5)
        self.assertEqual(copies[-1], 1)

    def test_a_rarity_owns_its_marbles_name(self):
        self.assertEqual(main.marble_pack_name(main.Rarity.EPIC),
                         "Epic marble pack")
        self.assertEqual(main.marble_name(main.MarbleType.RUBBER_BALL),
                         "Rare Rubber Ball")


class BallPackTests(unittest.TestCase):
    """The packs themselves: what a ball pack and a marble pack deal."""

    def test_a_ball_pack_offers_one_marble_pack_per_rarity(self):
        pack = main.roll_ball_pack()
        self.assertEqual(pack.pack_type, "ball")
        self.assertEqual(pack.keep, 1)
        self.assertEqual([option.rarity for option in pack.options],
                         list(main.Rarity.ORDER))
        self.assertTrue(all(option.pack_type == "marble"
                            for option in pack.options))

    def test_a_marble_pack_deals_only_its_own_tiers_marbles(self):
        for rarity in main.Rarity.ORDER:
            pack = main.roll_marble_pack(rarity)
            self.assertEqual(pack.name, main.marble_pack_name(rarity))
            self.assertEqual(len(pack.options),
                             main.marble_pack_option_count(rarity))
            pool = main.marble_pool(rarity)
            for option in pack.options:
                self.assertIn(option.value, pool)
                self.assertEqual(option.amount,
                                 main.marble_pack_copies(rarity))


class NewMarbleTests(GameTestCase):
    """What each of the new marbles actually does (see components.MARBLE_STATS).

    User request: "add splitter ball (epic), gumball (rare), ghost ball
    (uncommon), steel ball (common), feather ball (epic), glass ball (rare),
    blunt ball (epic), loaded ball (rare), super ball (legendary), and boulder
    (common) ... antigravity ball: gravity does not affect this ball (common)."
    """

    def _marble(self, marble_type, chips=10, mult=2):
        """A marble of the given type on the board, worth the given score."""
        marble = self._add_marble()
        main._configure_marble_type(marble, marble_type)
        marble.chips = chips
        marble.mult = mult
        return marble

    def _score_off(self, marble, block):
        """One fresh scoring contact of ``marble`` with ``block``."""
        self.game.run_active = True
        marble.collisions_this_tick = [block]
        marble.collisions_last_tick = []
        self.game._handle_block_contacts([block])

    def _chip_block(self, cell, amount=10):
        block = main.Block(cell[0], cell[1], shape=main.Shape.RECT,
                           scorer=main.Scorer.CHIPS_ADD, scorer_amount=amount)
        block.triggers_left = 1
        self.game.grid[cell] = block
        return block

    def test_steel_ball_is_heavy_and_dead(self):
        steel = self._marble(main.MarbleType.STEEL_BALL)
        vanilla = self._marble(main.MarbleType.VANILLA)
        self.assertGreater(steel.mass, vanilla.mass)
        self.assertGreater(steel.effect_mass_mult, vanilla.effect_mass_mult)
        self.assertEqual(steel.restitution, 0.0)
        self.assertEqual(steel.radius, main.MARBLE_RADIUS)

    def test_feather_ball_is_light_and_blown_about(self):
        feather = self._marble(main.MarbleType.FEATHER_BALL)
        vanilla = self._marble(main.MarbleType.VANILLA)
        self.assertLess(feather.mass, vanilla.mass)
        self.assertLess(feather.effect_mass_mult, vanilla.effect_mass_mult)
        self.assertGreater(feather.restitution, 0.0)

    def test_boulder_is_half_again_a_marbles_size(self):
        boulder = self._marble(main.MarbleType.BOULDER)
        self.assertAlmostEqual(boulder.radius, main.MARBLE_RADIUS * 1.5)
        self.assertGreater(boulder.mass, 1.0)

    def test_super_ball_gains_speed_on_a_bounce(self):
        super_ball = self._marble(main.MarbleType.SUPER_BALL)
        self.assertGreater(super_ball.restitution, 1.0)

    def test_the_antigravity_ball_ignores_gravity_until_its_field_expires(self):
        marble = self._marble(main.MarbleType.ANTIGRAVITY_BALL)
        self.assertGreater(marble.float_timer, 0.0)
        marble.position = np.array([300.0, 200.0])
        marble.velocity = np.array([0.0, 0.0])
        for _ in range(30):                       # half a second of nothing
            marble.physics.update(marble, 1 / 60, [])
        self.assertAlmostEqual(float(marble.position[1]), 200.0, delta=0.5)
        # Once the field is gone, it falls like any other marble.
        marble.float_timer = 0.0
        for _ in range(30):
            marble.physics.update(marble, 1 / 60, [])
        self.assertGreater(float(marble.position[1]), 200.5)

    def test_the_antigravity_ball_is_thrown_out_of_the_start_block(self):
        # Nothing will ever pull it, so the release has to throw it, or the roll
        # would hang where it spawned.
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.grid[(0, 10)] = main.Block(0, 10, scorer=main.Scorer.FINISH)
        self.game.marbles_owned = [main.MarbleType.ANTIGRAVITY_BALL]
        self.assertTrue(self._roll())
        marble = self.game.marbles[0]
        self.assertGreater(np.linalg.norm(marble.velocity), 100.0)

    def test_the_ghost_ball_starts_phased_and_re_phases_on_a_blow(self):
        marble = self._marble(main.MarbleType.GHOST_BALL)
        self.assertGreater(marble.phase_timer, 0.0)
        marble.phase_timer = 0.0
        enemy = main.Enemy(9, 5)
        self.game.grid[(9, 5)] = enemy
        self.game._damage_enemy(marble, enemy)
        self.assertGreater(marble.phase_timer, 0.0)

    def test_a_phased_marble_still_hits_the_finish_and_its_enemies(self):
        # Phasing gets a marble through the BOARD. It must not get it past the
        # Finish (a roll ends when its marble touches it, so passing through
        # would leave the run active with a marble that can never come home) or
        # past an enemy (a marble's blow is the only way a level is won, so a
        # phased marble would be a spectator in the one fight that matters).
        marble = self._marble(main.MarbleType.GHOST_BALL)
        self.assertGreater(marble.phase_timer, 0.0)
        finish = main.Block(2, 2, scorer=main.Scorer.FINISH)
        enemy = main.Enemy(3, 3, main.EnemyType.SLIME, hp=50)
        block = self._chip_block((4, 4))
        self.game.grid[(2, 2)] = finish
        self.game.grid[(3, 3)] = enemy
        world = [finish, enemy, block]
        for other, expected_in in ((finish, True), (enemy, True), (block, False)):
            marble.position = np.array(other.rect.center, dtype=float)
            marble.velocity = np.array([0.0, 0.0])
            marble.collisions_this_tick = []
            marble.physics.update(marble, 1 / 60, world)
            self.assertGreater(marble.phase_timer, 0.0)      # still phased
            if expected_in:
                self.assertIn(other, marble.collisions_this_tick)
            else:
                self.assertNotIn(other, marble.collisions_this_tick)

    def test_the_gum_ball_sticks_to_the_first_block_it_touches_once(self):
        marble = self._marble(main.MarbleType.GUM_BALL)
        marble.velocity = np.array([300.0, 0.0])
        first = self._chip_block((1, 1))
        self._score_off(marble, first)
        self.assertGreater(marble.sticky_timer, 0.0)
        self.assertIsNotNone(marble.sticky_velocity)
        self.assertLess(np.linalg.norm(marble.sticky_velocity),
                        np.linalg.norm(np.array([300.0, 0.0])))
        # It springs off, and does not stick again this roll.
        marble.sticky_timer = 0.0
        marble.gum_used = True
        second = self._chip_block((2, 1))
        self._score_off(marble, second)
        self.assertEqual(marble.sticky_timer, 0.0)

    def test_the_glass_ball_pays_triple_then_shatters(self):
        marble = self._marble(main.MarbleType.GLASS_BALL, chips=10, mult=2)
        enemy = main.Enemy(9, 5, main.EnemyType.SLIME, hp=1000)
        self.game.grid[(9, 5)] = enemy
        self.game._damage_enemy(marble, enemy)
        self.assertAlmostEqual(enemy.hp, 1000.0 - 10 * 2 * main.GLASS_BALL_DAMAGE_FACTOR)
        self.assertNotIn(marble, self.game.marbles)      # it broke
        self.assertTrue(marble.shattered)

    def test_a_roll_with_no_marble_left_ends_itself(self):
        # A Glass Ball breaking on its last blow (or a muncher eating the last
        # marble) leaves nothing flying. The roll still has to end, or the board
        # would sit there active with an empty marble list and nothing to do.
        self.game.run_active = True
        self.game.marbles = []
        self.game._handle_block_contacts([])
        self.assertFalse(self.game.run_active)

    def test_the_blunt_ball_keeps_its_chips_and_mult(self):
        marble = self._marble(main.MarbleType.BLUNT_BALL, chips=10, mult=2)
        enemy = main.Enemy(9, 5, main.EnemyType.SLIME, hp=1000)
        self.game.grid[(9, 5)] = enemy
        self.game._damage_enemy(marble, enemy)
        self.assertEqual((marble.chips, marble.mult), (10, 2))
        self.assertAlmostEqual(enemy.hp, 1000.0 - 20.0)
        # A vanilla marble is ground down by the same blow.
        vanilla = self._marble(main.MarbleType.VANILLA, chips=10, mult=2)
        self.game._damage_enemy(vanilla, enemy)
        self.assertEqual((vanilla.chips, vanilla.mult), (5.0, 1.0))

    def test_the_loaded_ball_pays_twice_every_third_block(self):
        marble = self._marble(main.MarbleType.LOADED_BALL)
        scores = []
        for cell in ((1, 1), (2, 1), (3, 1)):
            self.game.score_chips = 0
            self._score_off(marble, self._chip_block(cell, 10))
            scores.append(self.game.score_chips)
        # 10, 10, then 10 + 10 on the third: it lands every third time.
        self.assertEqual(scores[:2], [10, 10])
        self.assertEqual(scores[2], 20)

    def test_the_splitter_ball_halves_itself_on_its_first_block(self):
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.grid[(0, 10)] = main.Block(0, 10, scorer=main.Scorer.FINISH)
        self.game.marbles_owned = [main.MarbleType.SPLITTER_BALL]
        self.assertTrue(self._roll())
        self.assertEqual(len(self.game.marbles), 1)
        marble = self.game.marbles[0]
        block = self._chip_block((5, 5))
        marble.velocity = np.array([400.0, 0.0])
        marble.contact_normals = {block: np.array([-1.0, 0.0])}
        marble.contact_incoming = {block: np.array([400.0, 0.0])}
        self._score_off(marble, block)
        self.assertEqual(len(self.game.marbles), 2)      # it split
        self.assertTrue(marble.split_done)
        # ...and only once: a second block does not split it again.
        other = self._chip_block((6, 5))
        self._score_off(marble, other)
        self.assertEqual(len(self.game.marbles), 2)

    def test_every_marble_type_draws_a_look_of_its_own(self):
        # User request: "make each marble have different art that matches its
        # name and is unique from each marble's art today."
        import hashlib
        looks = {}
        for marble_type in main.MarbleType.ORDER:
            surf = pygame.Surface((80, 80))
            surf.fill((18, 20, 26))
            marble = main.Marble(40, 40)
            main._configure_marble_type(marble, marble_type)
            marble.radius = 26.0
            marble.position = np.array([40.0, 40.0])
            marble.velocity = np.array([60.0, 0.0])
            marble.spin_angle = 0.7
            marble.draw(surf)
            digest = hashlib.sha1(pygame.image.tostring(surf, "RGB")).hexdigest()
            self.assertNotIn(digest, looks,
                             f"{main.MarbleType.name(marble_type)} looks like "
                             f"{looks.get(digest)}")
            looks[digest] = main.MarbleType.name(marble_type)
            # ...and its small icon (tray, packs, codex) draws too.
            main.ui.draw_marble_icon(surf, marble_type, pygame.Rect(30, 30, 20, 20))


class BallPackOnTheBoardTests(GameTestCase):
    """A run deals its ball pack, and the picks reach the tray."""

    def setUp(self):
        super().setUp()
        save_system.start_new_game_in_slot(self.game, 1)
        self.game.trials_enabled = False

    def _ball_pack(self):
        packs = [item for item in self.game.owned_items()
                 if getattr(item, "pack_type", None) == "ball"]
        self.assertEqual(len(packs), 1)
        return packs[0]

    def test_every_run_deals_one_ball_pack_on_a_board_square(self):
        pack = self._ball_pack()
        self.assertIsNotNone(self.game.item_cell(pack))
        self.assertFalse(self.game.is_cell_locked(*self.game.item_cell(pack)))

    def _keep_rarity(self, rarity):
        pack = self._ball_pack()
        self.game.set_item_cell(pack, (5, 5))
        self.assertTrue(self.game._open_owned_pack(pack))
        index = [option.rarity for option in self.game.open_pack.options].index(
            rarity)
        self.game._keep_pack_option(index)
        marble_packs = [item for item in self.game.owned_items()
                        if getattr(item, "pack_type", None) == "marble"]
        self.assertEqual(len(marble_packs), 1)
        return marble_packs[0]

    def test_keeping_a_rarity_puts_that_marble_pack_on_the_board(self):
        marble_pack = self._keep_rarity(main.Rarity.LEGENDARY)
        self.assertEqual(marble_pack.name, "Legendary marble pack")
        self.assertIsNotNone(self.game.item_cell(marble_pack))
        # The ball pack is spent: its one pick was made.
        self.assertFalse(any(getattr(item, "pack_type", None) == "ball"
                             for item in self.game.owned_items()))

    def test_keeping_a_marble_adds_its_copies_to_the_tray(self):
        marble_pack = self._keep_rarity(main.Rarity.EPIC)
        before = list(self.game.marbles_owned)
        self.game.set_item_cell(marble_pack, (6, 6))
        self.assertTrue(self.game._open_owned_pack(marble_pack))
        option = self.game.open_pack.options[0]
        self.game._keep_pack_option(0)

        added = self.game.marbles_owned[len(before):]
        self.assertEqual(added, [option.value] * main.MARBLE_PACK_COPIES[
            main.Rarity.EPIC])

    def test_the_tray_starts_with_plain_marbles(self):
        self.assertEqual(self.game.marbles_owned,
                         [main.MarbleType.VANILLA] * main.MARBLE_START_COUNT)


class RollLifecycleTests(GameTestCase):
    """A run is rolled once per marble: T rolls, R rewinds the last roll."""

    def setUp(self):
        super().setUp()
        self.game.grid[(5, 1)] = main.Block(5, 1, scorer=main.Scorer.START)
        self.game.grid[(5, 9)] = main.Block(5, 9, scorer=main.Scorer.FINISH)

    def _finish(self):
        for marble in self.game.marbles:
            marble.finished = True
        self.game._handle_block_contacts([])

    def _roll(self):
        """Load a marble in the hole (the player's gesture), then roll it."""
        self.game._load_hole_marble(0)
        return self.game.start_roll()

    def test_a_marble_loads_into_the_hole_from_the_tray(self):
        self.game.marbles_owned = [main.MarbleType.VANILLA,
                                   main.MarbleType.PING_PONG]
        self.assertTrue(self.game._load_hole_marble(1))
        self.assertEqual(self.game.hole_marble, main.MarbleType.PING_PONG)
        self.assertEqual(self.game.marbles_owned, [main.MarbleType.VANILLA])
        # Loading another one hands the first back, so nothing is ever lost.
        self.assertTrue(self.game._load_hole_marble(0))
        self.assertEqual(self.game.hole_marble, main.MarbleType.VANILLA)
        self.assertEqual(self.game.marbles_owned, [main.MarbleType.PING_PONG])

    def test_the_roll_releases_the_marble_from_the_hole(self):
        self.game.marbles_owned = [main.MarbleType.VANILLA,
                                   main.MarbleType.RUBBER_BALL]
        self.game._load_hole_marble(1)
        self.assertTrue(self.game.start_roll())

        self.assertEqual(len(self.game.marbles), 1)
        self.assertEqual(self.game.marbles[0].marble_type,
                         main.MarbleType.RUBBER_BALL)
        self.assertIsNone(self.game.hole_marble)
        self.assertEqual(self.game.marbles_owned, [main.MarbleType.VANILLA])

    def test_a_roll_that_comes_home_keeps_the_run_going(self):
        # "you roll again with another marble (damage to enemies persists)".
        self.game.grid[(9, 5)] = main.Enemy(9, 5)
        self.game.level_enemies_required = 1
        self.game.marbles_owned = [main.MarbleType.VANILLA,
                                   main.MarbleType.VANILLA]
        self.assertTrue(self._roll())
        self._finish()

        self.assertFalse(self.game.run_complete)
        self.assertFalse(self.game.awaiting_after_run)
        self.assertTrue(self.game.run_started)
        self.assertEqual(self.game.marbles, [])
        # The roll's score is banked, its marble is spent, and the hole is EMPTY:
        # the next roll needs the player to drag a marble into it.
        self.assertEqual(self.game.score_banked, float(self.game.score_total))
        self.assertEqual(self.game.roll_marbles_spent,
                         [main.MarbleType.VANILLA])
        self.assertIsNone(self.game.hole_marble)
        self.assertEqual(self.game.marbles_owned, [main.MarbleType.VANILLA])
        self.assertIn("drag another marble", self.game.shop_message)

    def test_the_damage_a_roll_did_stands_when_it_ends(self):
        enemy = main.Enemy(9, 5)
        self.game.grid[(9, 5)] = enemy
        self.game.level_enemies_required = 1
        self.game.marbles_owned = [main.MarbleType.VANILLA,
                                   main.MarbleType.VANILLA]
        self.assertTrue(self._roll())
        enemy.hp = enemy.max_hp / 2

        self._finish()

        self.assertFalse(self.game.run_complete)
        self.assertEqual(enemy.hp, enemy.max_hp / 2)   # not healed by the roll
        self.assertIn((9, 5), self.game.grid)

    def test_running_out_of_marbles_ends_the_run(self):
        self.game.grid[(9, 5)] = main.Enemy(9, 5)
        self.game.level_enemies_required = 1
        self.game.marbles_owned = [main.MarbleType.VANILLA]
        self.assertTrue(self._roll())
        self.assertEqual(self.game.marbles_owned, [])

        self._finish()

        self.assertTrue(self.game.run_complete)
        self.assertFalse(self.game.run_cleared)
        self.assertTrue(self.game.awaiting_after_run)

    def test_r_rewinds_the_last_roll_and_hands_the_marble_back(self):
        self.game.grid[(9, 5)] = main.Enemy(9, 5)
        self.game.level_enemies_required = 1
        self.game.marbles_owned = [main.MarbleType.VANILLA,
                                   main.MarbleType.RUBBER_BALL]
        self.game._load_hole_marble(1)
        self.assertTrue(self.game.start_roll())
        enemy = self.game.grid[(9, 5)]
        enemy.hp = 1
        self.game.score_chips = 999

        self.assertTrue(self.game.rewind_roll())

        self.assertFalse(self.game.run_active)
        self.assertEqual(self.game.hole_marble, main.MarbleType.RUBBER_BALL)
        self.assertEqual(enemy.hp, enemy.max_hp)      # the damage is undone
        self.assertNotEqual(self.game.score_chips, 999)
        self.assertIn("rewound", self.game.shop_message)

    def test_r_slides_the_drifters_back_to_where_the_roll_found_them(self):
        # User request: "make resetting a roll also reset the positions of
        # drifters." A drifter is a foe wearing a cable car (Effect.GONDOLA), and
        # the car's travel IS its position — so the roll's snapshot has to carry
        # it. Before this, R undid the damage but left the foe where the roll had
        # slid it to.
        self.game.grid[(9, 5)] = main.Enemy(9, 5)
        self.game.level_enemies_required = 1
        drifter = main.Enemy(4, 4, main.EnemyType.DRIFTER)
        self.assertIn(main.Effect.GONDOLA, drifter.effects)
        self.game.grid[(4, 4)] = drifter
        self.game.marbles_owned = [main.MarbleType.VANILLA,
                                   main.MarbleType.RUBBER_BALL]
        self.assertTrue(self._roll())
        home = self.game._gondola_home_rect(drifter)
        self.assertEqual(drifter.rect, home)

        for _ in range(20):                      # the cable car slides along
            self.game.update()
        self.assertNotEqual(drifter.rect, home)
        self.assertGreater(drifter.gondola_travel, 0.0)

        self.assertTrue(self.game.rewind_roll())

        self.assertEqual(drifter.rect, home)     # back where the roll found it
        self.assertEqual(drifter.gondola_travel, 0.0)
        self.assertIsNone(drifter.gondola_dir)

    def test_a_later_roll_rewinds_the_drift_to_that_rolls_start(self):
        # The drift belongs to the ROLL, not to the run: a roll rewinds to where
        # IT started, so the ground a drifter covered in the run's earlier rolls
        # is kept (user request: "make resetting a roll also reset the positions
        # of drifters" — R is still a roll's do-over, not the run's).
        self.game.grid[(9, 5)] = main.Enemy(9, 5)
        self.game.level_enemies_required = 1
        drifter = main.Enemy(4, 4, main.EnemyType.DRIFTER)
        self.game.grid[(4, 4)] = drifter
        self.game.marbles_owned = [main.MarbleType.VANILLA] * 2

        self.assertTrue(self._roll())
        for _ in range(20):
            self.game.update()
        self.game._end_roll()                    # this roll is over, the run is not
        self.assertFalse(self.game.run_active)
        kept = float(drifter.gondola_travel)
        self.assertGreater(kept, 0.0)

        self.assertTrue(self._roll())            # the run's next marble
        for _ in range(10):
            self.game.update()
        self.assertGreater(drifter.gondola_travel, kept)

        self.assertTrue(self.game.rewind_roll())

        self.assertAlmostEqual(drifter.gondola_travel, kept)
        self.assertEqual(drifter.rect, self.game._gondola_rect(drifter, kept))

    def test_a_retry_hands_the_runs_marbles_back(self):
        self.game.grid[(9, 5)] = main.Enemy(9, 5)
        self.game.level_enemies_required = 1
        self.game.marbles_owned = [main.MarbleType.VANILLA]
        self.assertTrue(self._roll())
        self._finish()
        self.assertTrue(self.game.awaiting_after_run)
        self.assertEqual(self.game.marbles_owned, [])

        self.game._retry_run()

        # The run that was undone never happened, its marbles included.
        self.assertEqual(self.game.marbles_owned, [main.MarbleType.VANILLA])


class MarbleAccountingTests(GameTestCase):
    """The marble COUNT never drifts: one marble leaves the tray per roll, once.

    User report: "the number of marbles the player owns changes a lot in buggy
    ways. the game sometimes gives the player a lot of marbles when it shouldn't,
    and the player's marbles are not returned to them when the roll is reset."
    Every marble is in exactly one place — the tray, the hole, or this run's spent
    list — so the three always add up to what the player owns.
    """

    def setUp(self):
        super().setUp()
        self.game.grid[(5, 1)] = main.Block(5, 1, scorer=main.Scorer.START)
        self.game.grid[(5, 9)] = main.Block(5, 9, scorer=main.Scorer.FINISH)
        enemy = main.Enemy(9, 5)
        self.game.grid[(9, 5)] = enemy
        self.game.level_enemies_required = 1
        self.game.marbles_owned = [main.MarbleType.VANILLA,
                                   main.MarbleType.EIGHT_BALL,
                                   main.MarbleType.PING_PONG]
        self.owned = len(self.game.marbles_owned)

    def _counted(self):
        """Every marble the player can account for (see the class docstring)."""
        return (len(self.game.marbles_owned)
                + (1 if self.game.hole_marble is not None else 0)
                + len(self.game.roll_marbles_spent))

    def _roll(self):
        """Roll the way the game needs it: a marble loaded in the hole, then T.

        A roll only starts from a marble the player put in the hole (user
        request: "Make the player actually need to select and drag a marble into
        the hole for the roll to start"), so a loaded hole is part of rolling, not
        something the roll does for itself. The drag gesture itself is covered by
        MarbleBoxTests.
        """
        self.game._load_hole_marble(0)
        self.game.sync_marble_box()
        return self.game.start_roll()

    def _finish(self):
        for marble in self.game.marbles:
            marble.finished = True
        self.game._handle_block_contacts([])

    def test_a_roll_spends_exactly_one_marble(self):
        self.assertTrue(self._roll())

        self.assertEqual(self._counted(), self.owned)
        self.assertEqual(len(self.game.marbles_owned), self.owned - 1)
        self.assertEqual(self.game.roll_marbles_spent,
                         [main.MarbleType.VANILLA])

    def test_a_roll_that_cannot_start_spends_nothing(self):
        # No START block means nothing can be rolled, and the marble the tray
        # loaded for it stays the player's.
        self.game.grid.pop((5, 1))
        self.assertFalse(self.game.start_roll())
        self.assertEqual(self._counted(), self.owned)

    def test_the_roll_ending_spends_its_marble_and_loads_nothing(self):
        self.assertTrue(self._roll())
        self._finish()

        # The roll ended: its marble is spent, and the HOLE is empty — the next
        # roll waits for the player to drag one in.
        self.assertEqual(self._counted(), self.owned)
        self.assertEqual(len(self.game.marbles_owned), self.owned - 1)
        self.assertIsNone(self.game.hole_marble)

    def test_rewinding_a_roll_returns_its_marble(self):
        self.assertTrue(self._roll())
        self._finish()

        self.assertTrue(self.game.rewind_roll())

        self.assertEqual(self._counted(), self.owned)
        self.assertEqual(self.game.roll_marbles_spent, [])
        self.assertEqual(self.game.hole_marble, main.MarbleType.VANILLA)
        self.assertEqual(sorted(self.game.marbles_owned),
                         sorted([main.MarbleType.EIGHT_BALL,
                                 main.MarbleType.PING_PONG]))

    def test_rewinding_over_and_over_neither_mints_nor_burns(self):
        for _ in range(5):
            self.assertTrue(self._roll())
            self._finish()
            self.assertTrue(self.game.rewind_roll())
            self.assertEqual(self._counted(), self.owned)
            self.assertEqual(len(self.game.marbles_owned), self.owned - 1)

    def test_pressing_r_twice_does_not_mint_a_marble(self):
        # The report's "gives the player a lot of marbles": a second R used to
        # hand the same marble to the hole again AND keep the copy in the tray.
        self.assertTrue(self._roll())
        self._finish()
        self.assertTrue(self.game.rewind_roll())
        first = sorted(self.game.marbles_owned)

        for _ in range(3):
            self.assertTrue(self.game.rewind_roll())
            self.assertEqual(self._counted(), self.owned)
            self.assertEqual(sorted(self.game.marbles_owned), first)
        self.assertIn("already back", self.game.shop_message)

    def test_a_retry_hands_back_every_marble_the_run_rolled(self):
        for _ in range(2):
            self.assertTrue(self._roll())
            self._finish()
        self.assertEqual(self._counted(), self.owned)

        self.game.run_complete = True
        self.game.awaiting_after_run = True
        self.game._retry_run()

        self.assertEqual(self._counted(), self.owned)
        self.assertEqual(len(self.game.marbles_owned), self.owned)
        self.assertEqual(self.game.roll_marbles_spent, [])

    def test_a_retry_after_a_rewind_keeps_the_count(self):
        # The bug the report names: rewinding handed the marble to the hole while
        # the retry handed the same marble back again.
        self.assertTrue(self._roll())
        self._finish()
        self.assertTrue(self.game.rewind_roll())

        self.game.run_complete = True
        self.game.awaiting_after_run = True
        self.game._retry_run()

        # The rewound marble is still loaded in the hole, where the player left
        # it: a retry undoes the run, not their hand.
        self.assertEqual(self._counted(), self.owned)
        self.assertEqual(sorted(self.game.marbles_owned + [self.game.hole_marble]),
                         sorted([main.MarbleType.VANILLA,
                                 main.MarbleType.EIGHT_BALL,
                                 main.MarbleType.PING_PONG]))
        self.assertEqual(self.game.hole_marble, main.MarbleType.VANILLA)

    def test_a_board_edit_hands_back_the_runs_marbles(self):
        self.assertTrue(self._roll())
        self._finish()

        self.assertTrue(self.game._reset_run_for_edit())

        self.assertEqual(self._counted(), self.owned)
        self.assertEqual(len(self.game.marbles_owned), self.owned)
        self.assertEqual(self.game.roll_marbles_spent, [])

    def test_giving_up_mid_roll_keeps_the_marble_accounted(self):
        self.assertTrue(self._roll())

        self.assertTrue(self.game._give_up_level())
        self.assertEqual(self._counted(), self.owned)

        self.game._retry_run()
        self.assertEqual(len(self.game.marbles_owned), self.owned)


class MarbleSaveTests(GameTestCase):
    """The tray, the hole and the packs ride through a save."""

    def test_the_tray_and_the_hole_are_saved_and_loaded(self):
        self.game.save_slot = 2
        self.game.marbles_owned = [main.MarbleType.EIGHT_BALL,
                                   main.MarbleType.PING_PONG]
        self.game.hole_marble = main.MarbleType.RUBBER_BALL
        self.game.score_banked = 12.5
        save_system.save_game(self.game)

        fresh = main.Game()
        fresh.title_screen = False
        save_system.load_slot(fresh, 2)

        self.assertEqual(fresh.marbles_owned,
                         [main.MarbleType.EIGHT_BALL, main.MarbleType.PING_PONG])
        self.assertEqual(fresh.hole_marble, main.MarbleType.RUBBER_BALL)
        self.assertEqual(fresh.score_banked, 12.5)

    def test_a_ball_and_a_marble_pack_ride_through_a_save(self):
        self.game.save_slot = 3
        ball = main.roll_ball_pack()
        marble_pack = main.roll_marble_pack(main.Rarity.RARE)
        self.game.toolbox.add(ball)
        self.game.toolbox.add(marble_pack)
        save_system.save_game(self.game)

        fresh = main.Game()
        fresh.title_screen = False
        save_system.load_slot(fresh, 3)

        loaded = {getattr(item, "pack_type", None): item
                  for item in fresh.owned_items()
                  if isinstance(getattr(item, "pack_type", None), str)}
        self.assertEqual(sorted(loaded), ["ball", "marble"])
        self.assertEqual(loaded["ball"].name, "Ball pack")
        self.assertEqual(len(loaded["ball"].options), 5)
        self.assertEqual(loaded["marble"].name, "Rare marble pack")
        self.assertEqual(loaded["marble"].rarity, main.Rarity.RARE)
        self.assertEqual(len(loaded["marble"].options),
                         main.marble_pack_option_count(main.Rarity.RARE))
        for option in loaded["marble"].options:
            self.assertEqual(option.kind, "marble")
            self.assertIn(option.value, main.marble_pool(main.Rarity.RARE))

    def test_an_old_save_without_a_tray_is_dealt_the_starting_marbles(self):
        # A save written before the tray existed owns the one marble the game
        # used to give the whole save (see save_system's load).
        import json
        self.game.save_slot = 4
        save_system.save_game(self.game, announce=False)
        path = save_system._slot_file_path(4)
        with open(path, encoding="utf-8") as handle:
            raw = json.load(handle)
        raw.pop("marbles_owned", None)
        raw.pop("hole_marble", None)
        raw["marble_type"] = main.MarbleType.EIGHT_BALL
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(raw, handle, indent=2)

        fresh = main.Game()
        fresh.title_screen = False
        save_system.load_slot(fresh, 4)

        self.assertEqual(fresh.marbles_owned,
                         [main.MarbleType.EIGHT_BALL] * main.MARBLE_START_COUNT)


class MarbleBoxTests(GameTestCase):
    """The box in the top bar: the marbles fall, pile up, and are dragged out."""

    def test_the_box_holds_one_body_per_marble(self):
        self.game.marbles_owned = [main.MarbleType.VANILLA,
                                   main.MarbleType.EIGHT_BALL,
                                   main.MarbleType.PING_PONG]
        self.game.sync_marble_box()
        self.assertEqual(len(self.game.marble_box.bodies), 3)
        self.assertEqual([b.marble_type for b in self.game.marble_box.bodies],
                         list(self.game.marbles_owned))
        # The box is a VIEW: the tray is what is owned.
        self.assertEqual(self.game.marbles_owned,
                         [main.MarbleType.VANILLA, main.MarbleType.EIGHT_BALL,
                          main.MarbleType.PING_PONG])

    def test_the_marbles_fall_to_the_floor_of_the_box(self):
        self.game.marbles_owned = [main.MarbleType.VANILLA] * 3
        self.game.sync_marble_box()
        box = self.game.marble_box
        for marble in box.bodies:
            marble.position = np.array([float(marble.position[0]),
                                        float(box.ceiling)])
            marble.velocity = np.array([0.0, 0.0])

        for _ in range(240):            # four seconds of falling and settling
            box.update(1 / 60)

        for marble in box.bodies:
            self.assertAlmostEqual(marble.position[1], box.floor, delta=1.5)
            self.assertGreaterEqual(marble.position[0], box.left - 2)
            self.assertLessEqual(marble.position[0], box.right + 2)

    def test_a_pile_settles_side_by_side_on_the_floor(self):
        self.game.marbles_owned = [main.MarbleType.VANILLA] * 5
        self.game.sync_marble_box()
        box = self.game.marble_box
        for _ in range(400):
            box.update(1 / 60)

        # No two marbles are left overlapping, and none has escaped the box.
        for first in range(len(box.bodies)):
            for second in range(first + 1, len(box.bodies)):
                gap = np.linalg.norm(box.bodies[first].position
                                     - box.bodies[second].position)
                self.assertGreaterEqual(gap, 2 * box.radius - 1.0)
        for marble in box.bodies:
            self.assertLessEqual(marble.position[1], box.floor + 1.5)
            self.assertGreaterEqual(marble.position[0], box.left - 2)
            self.assertLessEqual(marble.position[0], box.right + 2)

    def test_a_dragged_marble_follows_the_cursor_and_drops_back(self):
        self.game.marbles_owned = [main.MarbleType.PING_PONG,
                                   main.MarbleType.VANILLA]
        self.game.sync_marble_box()
        box = self.game.marble_box
        for _ in range(120):
            box.update(1 / 60)
        start = self.game.marble_box.bodies[0].position.copy()

        self.assertTrue(self.game.begin_marble_drag((int(start[0]),
                                                     int(start[1]))))
        self.assertEqual(self.game.dragging_marble, ("box", 0))
        self.game.drag_marble_to((600, 40))
        self.assertEqual(int(box.bodies[0].position[0]), 600)
        # A drop away from the hole releases the marble: it is still owned and
        # it falls back into the box.
        self.game.end_marble_drag((600, 40))
        self.assertIsNone(self.game.dragging_marble)
        self.assertEqual(len(self.game.marbles_owned), 2)
        for _ in range(240):
            box.update(1 / 60)
        self.assertLessEqual(box.bodies[0].position[1], box.floor + 1.5)
        self.assertGreaterEqual(box.bodies[0].position[0], box.left - 2)

    def test_dragging_a_marble_into_the_hole_loads_it(self):
        self.game.marbles_owned = [main.MarbleType.EIGHT_BALL,
                                   main.MarbleType.VANILLA]
        self.game.sync_marble_box()
        box = self.game.marble_box
        for _ in range(120):
            box.update(1 / 60)

        index = 0
        pos = box.bodies[index].position
        self.assertTrue(self.game.begin_marble_drag((int(pos[0]), int(pos[1]))))
        self.game.drag_marble_to(main.MARBLE_HOLE_RECT.center)
        self.assertTrue(self.game.end_marble_drag(main.MARBLE_HOLE_RECT.center))

        self.assertEqual(self.game.hole_marble, main.MarbleType.EIGHT_BALL)
        self.assertEqual(self.game.marbles_owned, [main.MarbleType.VANILLA])
        self.assertEqual(len(box.bodies), 1)

    def test_a_roll_needs_a_marble_dragged_into_the_hole(self):
        # User request: "Make the player actually need to select and drag a
        # marble into the hole for the roll to start."
        self.game.grid[(5, 1)] = main.Block(5, 1, scorer=main.Scorer.START)
        self.game.marbles_owned = [main.MarbleType.VANILLA] * 3
        self.game.sync_marble_box()
        self.game.hole_marble = None

        self.assertFalse(self.game.start_roll())
        self.assertIn("Drag a marble", self.game.shop_message)
        self.assertEqual(len(self.game.marbles_owned), 3)

        self.game._load_hole_marble(0)
        self.assertTrue(self.game.start_roll())

    def test_the_hole_marble_can_be_dragged_back_to_the_box(self):
        self.game.marbles_owned = [main.MarbleType.VANILLA]
        self.game.sync_marble_box()
        self.game._load_hole_marble(0)
        self.assertEqual(self.game.hole_marble, main.MarbleType.VANILLA)

        self.assertTrue(self.game.begin_marble_drag(main.MARBLE_HOLE_RECT.center))
        self.game.end_marble_drag(main.MARBLE_BOX_RECT.center)

        self.assertIsNone(self.game.hole_marble)
        self.assertEqual(self.game.marbles_owned, [main.MarbleType.VANILLA])


class MarbleUiTests(GameTestCase):
    """The bar's box and the packs' own wording."""

    def test_a_pack_says_its_own_rule(self):
        ball = main.roll_ball_pack()
        self.assertIn("marble pack", main.ui.pack_rule_text(ball))
        pack = main.roll_marble_pack(main.Rarity.EPIC)
        self.assertIn("2 marbles", main.ui.pack_rule_text(pack))

    def test_the_box_and_the_packs_draw_without_raising(self):
        self.game.marbles_owned = [main.MarbleType.VANILLA,
                                   main.MarbleType.PING_PONG]
        self.game.sync_marble_box()
        self.game.screen.fill(main.BLACK)
        main.ui.draw_marble_tray(self.game)
        ball = main.roll_ball_pack()
        rect = pygame.Rect(0, 0, main.GRID_SIZE, main.GRID_SIZE)
        main.ui.draw_pack(self.game.screen, ball, rect)
        marble = main.MarbleItem(main.MarbleType.PING_PONG, 2)
        main.ui.draw_shop_item(self.game.screen, marble, rect)
        for rarity in main.Rarity.ORDER:
            main.ui.draw_shop_item(
                self.game.screen, main.roll_marble_pack(rarity), rect)

    def test_the_hole_is_a_drain_the_marble_falls_into(self):
        # User requests: "make the hole an actual hole that is connected to the
        # marble area", "the hole should have the diameter of a marble", "since
        # the hole is exactly the diameter of a marble, the hole's sides should be
        # curved in like the 'drain' shape." So the hole is a DRAIN sunk into the
        # box's own floor at its right end: a mouth that flares out at the pile's
        # floor line, sides curving in to a throat one marble across, and a bowl
        # underneath where the marble rests.
        box_rect = main.MARBLE_BOX_RECT
        hole = main.MARBLE_HOLE_RECT
        self.assertTrue(box_rect.contains(hole))
        self.assertGreaterEqual(hole.bottom, box_rect.bottom - 4)
        self.assertGreaterEqual(hole.left, box_rect.centerx)   # the far end
        self.assertLessEqual(box_rect.bottom, main.TOP_BAR_HEIGHT)
        # The THROAT is one marble across; the mouth is wider than it.
        self.assertEqual(hole.width, 2 * main.MARBLE_RADIUS)
        self.assertGreater(hole.height, hole.width)

        box = self.game.marble_box
        mouth = 2 * box.hole_half_width(box.pit.top)
        throat = 2 * box.hole_half_width(box.hole_center[1])
        self.assertGreater(mouth, throat)                     # it flares
        # The throat is EXACTLY one marble across, and under it the profile is
        # the marble's own semicircle — user request: "make the bottom of the
        # hole the shape of a semicircle that holds the marble perfectly."
        self.assertAlmostEqual(box.hole_half_width(box.hole_center[1]),
                               box.radius)
        self.assertEqual(throat, 2 * box.radius)
        equator = box.hole_center[1]
        for drop in range(1, int(box.radius) + 1):
            self.assertAlmostEqual(
                box.hole_half_width(equator + drop),
                (box.radius ** 2 - drop ** 2) ** 0.5)
        # The semicircle is the bottom of the drain, not the bottom of the box:
        # it is still inside the hole.
        self.assertLessEqual(equator + box.radius, box.pit.bottom)
        # The sides curve IN all the way down: narrower at every step, so the
        # silhouette is a drain and not a slot.
        widths = [box.hole_half_width(y)
                  for y in range(box.pit.top, int(box.hole_center[1]) + 1)]
        self.assertEqual(widths, sorted(widths, reverse=True))
        self.assertGreater(len(set(widths)), 3)               # curved, not stepped
        # A marble sitting in the throat is inside the drain at every height it
        # spans — the sides curve around it rather than through it.
        centre_y = int(box.hole_center[1])
        for dy in range(-box.radius, box.radius + 1):
            marble_half = (box.radius ** 2 - dy ** 2) ** 0.5
            self.assertGreaterEqual(box.hole_half_width(centre_y + dy) + 0.5,
                                    marble_half)
        # The pit's floor is BELOW the pile's, and the pile stops clear of the
        # mouth — the hole is an opening, not more shelf.
        self.assertGreater(box.hole_center[1], box.floor)
        self.assertLess(box.right + box.radius,
                        box.pit.centerx - mouth // 2 + 1)
        self.assertGreater(box.right - box.left, 20)           # still a shelf
        # A marble in the hole sits BELOW the mouth, so it reads as being in it.
        self.assertGreater(box.hole_center[1] - box.radius, box.pit.top)
        self.assertTrue(box.pit.collidepoint(int(box.hole_center[0]),
                                             int(box.hole_center[1])))
        self.assertEqual(box.hole_center[0], box.pit.centerx)
        self.assertEqual(box.hole_center[1] + box.radius,
                         box.pit.bottom - main.MARBLE_BOX_PAD)

        for rect in (box_rect, hole):
            self.assertGreaterEqual(rect.top, 0)
            self.assertFalse(rect.colliderect(main.ENERGY_BAR_RECT))
            self.assertFalse(rect.colliderect(main.DECK_BUTTON_RECT))
            self.assertFalse(rect.colliderect(main.BOARD_UNIT_BUTTON_RECT))
            self.assertFalse(rect.colliderect(main.SCORE_PANEL_RECT))

    def test_a_carried_marble_stays_at_the_cursor_all_the_way_into_the_hole(self):
        # User report: "when dragging a marble into the hole, the marble should
        # move continuously into the hole, with the marble always being at the
        # player's cursor." The pile is kept out of the pit, but the marble in the
        # player's HAND is not: nothing confines it until it is let go, or it
        # stopped at the hole's lip and never appeared over the hole.
        self.game.marbles_owned = [main.MarbleType.VANILLA] * 2
        self.game.hole_marble = None
        self.game.sync_marble_box()
        box = self.game.marble_box
        for _ in range(120):
            box.update(1 / 60)

        start = (int(box.bodies[0].position[0]), int(box.bodies[0].position[1]))
        self.assertTrue(self.game.begin_marble_drag(start))
        hole = main.MARBLE_HOLE_RECT.center
        for step in range(1, 9):
            cursor = (start[0] + (hole[0] - start[0]) * step // 8,
                      start[1] + (hole[1] - start[1]) * step // 8)
            self.game.drag_marble_to(cursor)
            self.game.update()          # the box is stepped every frame
            body = box.bodies[0].position
            self.assertEqual((int(body[0]), int(body[1])), cursor)
        # It is physically over the hole, ready to be let go into it.
        self.assertTrue(hole[0] - 1 <= int(box.bodies[0].position[0]))
        self.assertGreaterEqual(int(box.bodies[0].position[1]), box.pit.top)

    def test_a_dropped_marble_falls_into_the_hole_from_the_side_it_was_let_go(self):
        # User request: "the player should be able to literally drop the marble
        # into the hole from the marble area" and "when the player drops a marble
        # over the hole, it should fall into the hole." The drop is loaded where
        # the player let go — down to the drain's mouth — and the marble falls
        # from there, rolling in along the curved side into the throat instead of
        # blinking at the bottom of it.
        self.game.marbles_owned = [main.MarbleType.VANILLA] * 2
        self.game.hole_marble = None
        self.game.sync_marble_box()
        box = self.game.marble_box
        for _ in range(120):
            box.update(1 / 60)

        start = (int(box.bodies[0].position[0]), int(box.bodies[0].position[1]))
        self.assertTrue(self.game.begin_marble_drag(start))
        # Let go in the mouth's LEFT corner, a marble's width off the throat.
        drop = (main.MARBLE_HOLE_RECT.left + 2, main.MARBLE_HOLE_RECT.top - 2)
        self.game.drag_marble_to(drop)
        self.assertTrue(self.game.end_marble_drag(drop))

        self.assertIsNotNone(self.game.hole_marble)
        self.assertEqual(len(self.game.marbles_owned), 1)
        self.assertEqual(len(box.bodies), 1)
        # It starts exactly where it was let go, on the side it was dropped on...
        first = box.hole_draw_center
        self.assertEqual((int(first[0]), int(first[1])), drop)
        self.assertLess(first[0], main.MARBLE_HOLE_RECT.centerx)
        # ...and falls, always inside the drain's own profile, into the throat.
        heights = []
        for _ in range(60):
            box.update(1 / 60)
            x, y = box.hole_draw_center
            heights.append(y)
            # The marble's whole ball stays inside the curved walls.
            self.assertLessEqual(abs(x - box.hole_center[0]) + box.radius,
                                 box.hole_half_width(y) + 0.5)
        self.assertGreater(heights[0], first[1])          # it fell
        self.assertEqual(heights, sorted(heights))        # never bounced back up
        self.assertEqual(box.hole_draw_center, box.hole_center)  # it landed
        self.assertIsNone(box.hole_marble_pos)

    def test_a_marble_dropped_straight_above_the_hole_falls_into_it(self):
        # User report: "when the player drags a marble to the area vertically
        # above the hole, and then releases the marble, the marble should drop
        # into the hole instead of being teleported back to the left, into the
        # marble area." The hole's reach is its whole COLUMN, not just its mouth:
        # there is no shelf above the drain to land on.
        self.game.marbles_owned = [main.MarbleType.VANILLA] * 2
        self.game.hole_marble = None
        self.game.sync_marble_box()
        box = self.game.marble_box
        for _ in range(120):
            box.update(1 / 60)

        above = (main.MARBLE_HOLE_RECT.centerx, main.MARBLE_BOX_RECT.top + 6)
        self.assertTrue(self.game._near_hole(above))
        # ...but just left of that column is the marble area, so a drop there is
        # a drop back into the pile, not into the hole.
        self.assertFalse(self.game._near_hole(
            (main.MARBLE_HOLE_RECT.centerx - main.MARBLE_HOLE_FLARE
             - main.MARBLE_RADIUS - 6, above[1])))

        start = (int(box.bodies[0].position[0]), int(box.bodies[0].position[1]))
        self.assertTrue(self.game.begin_marble_drag(start))
        self.game.drag_marble_to(above)
        self.assertTrue(self.game.end_marble_drag(above))

        self.assertIsNotNone(self.game.hole_marble)
        self.assertEqual(len(self.game.marbles_owned), 1)
        # It falls from the cursor, not from the mouth: no teleport.
        self.assertEqual(int(box.hole_draw_center[1]), above[1])
        ys = []
        for _ in range(120):
            box.update(1 / 60)
            ys.append(box.hole_draw_center[1])
        self.assertEqual(ys, sorted(ys))                       # straight down
        self.assertEqual(box.hole_draw_center, box.hole_center)  # into the bowl

    def test_the_pile_never_spills_into_the_hole(self):
        # Only a marble the player CARRIES there goes in: a jostled pile stops at
        # the pit's lip, so the marble standing in the hole is always the one
        # that was loaded for the roll.
        self.game.marbles_owned = [main.MarbleType.VANILLA] * 10
        self.game.hole_marble = None
        self.game.sync_marble_box()
        box = self.game.marble_box
        # Shove the pile hard at the hole for four seconds.
        for marble in box.bodies:
            marble.velocity = np.array([900.0, 0.0])
        for _ in range(240):
            box.update(1 / 60)
            for marble in box.bodies:
                marble.velocity[0] = 900.0

        for marble in box.bodies:
            self.assertLessEqual(marble.position[0], box.right + 1.0)
            self.assertLessEqual(marble.position[1], box.floor + 1.5)
        self.assertIsNone(self.game.hole_marble)
        self.assertEqual(len(self.game.marbles_owned), 10)


    def test_hovering_a_marble_in_the_box_describes_it(self):
        self.game.marbles_owned = [main.MarbleType.RUBBER_BALL]
        self.game.sync_marble_box()
        body = self.game.marble_box.bodies[0]
        pos = (int(body.position[0]), int(body.position[1]))
        item, source = self.game._info_target_at(pos)
        self.assertIsNotNone(item)
        self.assertEqual(source, "tray")
        _group, rows = self.game._describe_item_rows(item)
        labels = [label for label, _text in rows]
        self.assertTrue(any("Marble" in label for label in labels), labels)
        self.assertIn("Tier", labels)

    def test_a_marker_pack_is_not_mistaken_for_a_shelf_pack(self):
        ball = main.roll_ball_pack()
        _group, rows = self.game._describe_item_rows(ball)
        text = " ".join(f"{label} {value}" for label, value in rows)
        self.assertIn("Ball pack", text)
        self.assertNotIn("Normal", text)   # no shelf size is claimed
