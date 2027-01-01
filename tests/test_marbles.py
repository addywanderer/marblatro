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

from tests.game_test_case import *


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

    def test_a_ball_pack_offers_marbles_of_any_rarity_directly(self):
        # User request: "make ball packs give marbles of any marble rarity as
        # options, with marble rarities not affecting their frequency, instead
        # of having marble packs as options. the ball pack should have a pack
        # size of 4, keep 1."
        pack = main.roll_ball_pack()
        self.assertEqual(pack.pack_type, "ball")
        self.assertEqual(pack.keep, 1)
        self.assertEqual(pack.size, 4)
        self.assertEqual(pack.size, main.BALL_PACK_BASE_SIZE)
        self.assertEqual(len(pack.options), 4)
        self.assertTrue(all(option.kind == "marble"
                            for option in pack.options))
        self.assertEqual(len({option.value for option in pack.options}), 4)
        for option in pack.options:
            self.assertEqual(option.amount,
                             main.marble_pack_copies(
                                 main.marble_rarity(option.value)))

    def test_rarity_does_not_weight_the_ball_pack_options(self):
        # Every marble TYPE is in the pool once, so a rare marble comes up
        # exactly as often as a common one.
        with mock.patch("main.random.sample",
                        return_value=list(main.MarbleType.ORDER[:4])) as sample:
            main.roll_ball_pack()
        pool, count = sample.call_args.args
        self.assertEqual(list(pool), list(main.MarbleType.ORDER))
        self.assertEqual(len(set(pool)), len(main.MarbleType.ORDER))
        self.assertEqual(count, main.BALL_PACK_BASE_SIZE)

    def test_every_marble_type_can_appear_in_a_ball_pack(self):
        seen = set()
        for _ in range(300):
            seen |= {option.value
                     for option in main.roll_ball_pack().options}
        self.assertEqual(seen, set(main.MarbleType.ORDER))

    def test_a_ball_pack_at_every_size_still_keeps_one(self):
        for size in range(main.BALL_PACK_MIN_SIZE, main.BALL_PACK_MAX_SIZE + 1):
            with self.subTest(size=size):
                pack = main.roll_ball_pack(size)
                self.assertEqual(pack.size, size)
                self.assertEqual(len(pack.options), size)
                self.assertEqual(pack.keep, 1)
                self.assertTrue(all(option.kind == "marble"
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

    def test_every_marble_in_a_pool_can_be_dealt(self):
        # User report: "I cannot obtain the antigravity ball through common
        # marble packs." A pack's options used to be the pool's FIRST few types
        # in table order, and a Common pack offers 3 of its 4 kinds — so the
        # fourth one (the Antigravity Ball, last in the pool) could never come
        # up. The options are a DRAW from the tier's pool now (see
        # items.roll_marble_pack).
        for rarity in main.Rarity.ORDER:
            pool = set(main.marble_pool(rarity))
            dealt = set()
            for _ in range(200):
                pack = main.roll_marble_pack(rarity)
                dealt |= {option.value for option in pack.options}
            self.assertEqual(dealt, pool, main.Rarity.name(rarity))

    def test_a_common_pack_offers_three_different_kinds(self):
        # Four kinds in the pool, three options in the pack: they are drawn
        # WITHOUT replacement, so the pack is a real choice rather than the same
        # marble three times.
        for _ in range(100):
            values = [option.value for option
                      in main.roll_marble_pack(main.Rarity.COMMON).options]
            self.assertEqual(len(values), len(set(values)))

    def test_a_short_pool_repeats_its_types_evenly(self):
        # The Legendary pool holds two kinds and its pack deals six options, so
        # the repeats are what there is to choose from — but which kind is
        # repeated is a draw, not always the same one.
        seen_first = set()
        for _ in range(100):
            pack = main.roll_marble_pack(main.Rarity.LEGENDARY)
            seen_first.add(pack.options[0].value)
        self.assertEqual(seen_first, set(main.marble_pool(main.Rarity.LEGENDARY)))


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

    def test_the_blunt_ball_only_shaves_a_tenth_off_its_chips_and_mult(self):
        # User request: "Make the 'blunt' marble multiply the chips and mult by
        # 0.9 instead of 1." Its blow lands for everything it was worth, and
        # the marble keeps 90% of what it had built (instead of all of it, which
        # is what the marble used to do, and instead of the half every other
        # marble keeps).
        self.assertEqual(main.MARBLE_STATS[main.MarbleType.BLUNT_BALL]["keeps"],
                         0.9)
        marble = self._marble(main.MarbleType.BLUNT_BALL, chips=10, mult=2)
        enemy = main.Enemy(9, 5, main.EnemyType.SLIME, hp=1000)
        self.game.grid[(9, 5)] = enemy
        self.game._damage_enemy(marble, enemy)
        self.assertAlmostEqual(marble.chips, 9.0)
        self.assertAlmostEqual(marble.mult, 1.8)
        self.assertAlmostEqual(enemy.hp, 1000.0 - 20.0)
        # A vanilla marble is ground down by the same blow.
        vanilla = self._marble(main.MarbleType.VANILLA, chips=10, mult=2)
        self.game._damage_enemy(vanilla, enemy)
        self.assertEqual((vanilla.chips, vanilla.mult), (5.0, 1.0))

    def test_blunt_instrument_also_leaves_the_blunt_ball_at_ninety_percent(self):
        # The card's own loss is 0.1x too, so a Blunt Ball holding it still
        # keeps 90% of its chips and mult rather than all of them.
        self.game.cards.append(main.CardItem(
            main.Card.BLUNT_INSTRUMENT,
            main.Card.PRICES[main.Card.BLUNT_INSTRUMENT]))
        self._seat_cards()
        marble = self._marble(main.MarbleType.BLUNT_BALL, chips=10, mult=2)
        enemy = main.Enemy(9, 5, main.EnemyType.SLIME, hp=1000)
        self.game.grid[(9, 5)] = enemy

        self.game._damage_enemy(marble, enemy)

        self.assertAlmostEqual(marble.chips, 9.0)
        self.assertAlmostEqual(marble.mult, 1.8)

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

    def test_every_painted_design_is_on_both_opposite_sides(self):
        # User request: "make marble designs be on both sides of a marble
        # instead of just 1 side (ex. instead of 8-ball having an 8 on only one
        # side, make the 8 be on both opposite sides of the ball.)" A half turn
        # (spin_angle pi) therefore paints the same design as the front face.
        for marble_type in main.MarbleType.ORDER:
            _style, feature = main.ui.MARBLE_ART[marble_type]
            if feature is None:
                continue  # a two-tone base already paints both halves
            pictures = []
            for angle in (0.0, math.pi):
                surf = pygame.Surface((80, 80))
                surf.fill((18, 20, 26))
                marble = main.Marble(40, 40)
                main._configure_marble_type(
                    marble, marble_type,
                    colors=main.marble_display_colors(marble_type))
                marble.radius = 26.0
                marble.position = np.array([40.0, 40.0])
                marble.velocity = np.array([60.0, 0.0])
                marble.spin_angle = angle
                marble.draw(surf)
                pictures.append(pygame.image.tostring(surf, "RGB"))
            with self.subTest(marble=main.MarbleType.name(marble_type)):
                self.assertEqual(pictures[0], pictures[1])


class DisplayedMarbleTests(GameTestCase):
    """A marble on show keeps ONE colour, and turns slowly instead of flickering.

    User report: "when marbles are displayed, they flicker because their color
    changes each frame. instead, make them rotate slowly when displayed, with a
    fixed color." The cause was a fresh preview body per draw: BUILDING a marble
    draws its colours from its type's palette at random (see
    marble._configure_marble_type), so a marble redrawn every frame changed
    colour every frame. One body per type is kept now (marble.display_marble),
    wearing the head of its palette, and its spin comes from the clock.
    """

    def _draw(self, surface, marble_type, ticks):
        """Draw one icon with the clock reading ``ticks`` milliseconds."""
        surface.fill((0, 0, 0))
        with mock.patch.object(main.pygame.time, "get_ticks",
                               return_value=ticks):
            main.ui.draw_marble_icon(surface, marble_type, surface.get_rect())
        return surface.copy()

    def _body_colour(self, surface):
        """The commonest colour inside the sphere — the ball's body colour."""
        from collections import Counter
        rect = surface.get_rect()
        cx, cy = rect.center
        radius = min(rect.width, rect.height) / 2 - 5
        counts = Counter()
        for x in range(rect.left, rect.right):
            for y in range(rect.top, rect.bottom):
                if (x - cx) ** 2 + (y - cy) ** 2 <= radius ** 2:
                    counts[tuple(surface.get_at((x, y)))[:3]] += 1
        return counts.most_common(1)[0][0]

    def test_a_displayed_marble_wears_its_types_display_colours(self):
        for value in main.MarbleType.ORDER:
            with self.subTest(marble=main.MarbleType.name(value)):
                display = main.display_marble(value)
                self.assertEqual((display.color, display.color2),
                                 main.marble_display_colors(value))

    def test_the_display_colours_are_the_head_of_the_palette(self):
        # Stable from frame to frame AND from session to session, which a random
        # draw from the palette was not.
        for value in main.MarbleType.ORDER:
            with self.subTest(marble=main.MarbleType.name(value)):
                palette = main.MARBLE_PALETTE[value]
                self.assertEqual(main.marble_display_colors(value)[0], palette[0])
                self.assertEqual(main.marble_display_colors(value)[1],
                                 next((c for c in palette if c != palette[0]),
                                      palette[0]))

    def test_a_type_is_shown_by_one_marble(self):
        # One body, not a fresh one per frame: that is what re-picked the colours.
        for value in main.MarbleType.ORDER:
            with self.subTest(marble=main.MarbleType.name(value)):
                self.assertIs(main.display_marble(value),
                              main.display_marble(value))

    def test_a_displayed_marble_turns_with_the_clock(self):
        value = main.MarbleType.RUBBER_BALL
        with mock.patch.object(main.pygame.time, "get_ticks", return_value=0):
            self.assertEqual(main.display_marble(value).spin_angle, 0.0)
        with mock.patch.object(main.pygame.time, "get_ticks", return_value=1000):
            after_a_second = main.display_marble(value).spin_angle
        self.assertGreater(after_a_second, 0.0)
        # One full turn per MARBLE_DISPLAY_TURN_SECONDS — a slow turn, not a spin.
        self.assertGreater(main.MARBLE_DISPLAY_TURN_SECONDS, 2.0)
        self.assertAlmostEqual(after_a_second * main.MARBLE_DISPLAY_TURN_SECONDS,
                               2 * math.pi, places=6)

    def test_the_icon_keeps_its_colour_frame_after_frame(self):
        # The flicker itself: the body colour used to be a fresh palette pick on
        # every frame. A single-coloured ball shows it plainly.
        surface = pygame.Surface((60, 60))
        for value in (main.MarbleType.VANILLA, main.MarbleType.LOADED_BALL):
            with self.subTest(marble=main.MarbleType.name(value)):
                body = main.marble_display_colors(value)[0]
                first = self._draw(surface, value, 0)
                later = self._draw(surface, value, 1500)
                self.assertEqual(self._body_colour(first), body)
                self.assertEqual(self._body_colour(later), body)
                # ...and it TURNS: the painted face is somewhere else a moment on.
                self.assertNotEqual(pygame.image.tostring(first, "RGB"),
                                    pygame.image.tostring(later, "RGB"))

    def test_a_marble_preview_uses_the_shared_display_body(self):
        # A preview draws the shared display body, so it cannot flicker either.
        value = main.MarbleType.GUM_BALL
        self.assertIs(self.game._marble_preview(value),
                      main.display_marble(value))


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

    def test_keeping_a_marble_adds_its_copies_directly_to_the_tray(self):
        pack = self._ball_pack()
        self.assertEqual(pack.size, 4)
        self.assertEqual(len(pack.options), 4)
        self.assertTrue(all(option.kind == "marble"
                            for option in pack.options))
        self.game.set_item_cell(pack, (5, 5))
        self.assertTrue(self.game._open_owned_pack(pack))
        option = self.game.open_pack.options[0]
        before = list(self.game.marbles_owned)

        self.game._keep_pack_option(0)

        added = self.game.marbles_owned[len(before):]
        self.assertEqual(added, [option.value] * option.amount)
        self.assertEqual(option.amount,
                         main.marble_pack_copies(
                             main.marble_rarity(option.value)))
        # The ball pack is spent and no marble pack was handed over.
        self.assertFalse(any(getattr(item, "pack_type", None) == "ball"
                             for item in self.game.owned_items()))
        self.assertFalse(any(getattr(item, "pack_type", None) == "marble"
                             for item in self.game.owned_items()))

    def test_the_tray_starts_with_plain_marbles(self):
        # The column holds every starting marble: the bottom one is loaded for
        # the first roll and the rest stand above it.
        self.assertEqual(self.game.column_marbles(),
                         [main.MarbleType.VANILLA] * main.MARBLE_START_COUNT)
        self.assertEqual(self.game.hole_marble, main.MarbleType.VANILLA)
        self.assertEqual(len(self.game.marbles_owned),
                         main.MARBLE_START_COUNT - 1)


class EndlessMarblePackTests(GameTestCase):
    """An endless save's marble packs are worth half as many marbles, rounded up.

    User request: "In endless mode, make marble packs give half as many marbles,
    rounded up." One door answers it — Game.marble_pack_grant — and the pick, the
    pack's rule line, its Copies row, the marble's own Copies row and the
    overlay's lost-marble warning all read it, so the figure stated is the figure
    handed over.
    """

    def setUp(self):
        super().setUp()
        save_system.start_new_game_in_slot(self.game, 1)
        self.game.title_screen = False
        self.game.trials_enabled = False

    def _become_endless(self):
        self.game.mode = main.Mode.ENDLESS
        self.assertTrue(self.game.is_endless())

    def test_the_tiers_halve_upwards_and_keep_the_rarest_whole(self):
        # 5->3, 4->2, 3->2, 2->1, 1->1: a round of half, and the rarest pack is
        # still worth its one marble rather than none.
        self._become_endless()
        for rarity in main.Rarity.ORDER:
            copies = main.marble_pack_copies(rarity)
            with self.subTest(rarity=rarity):
                self.assertEqual(self.game.marble_pack_grant(copies),
                                 -(-copies // 2))
        self.assertEqual(
            [self.game.marble_pack_grant(main.marble_pack_copies(rarity))
             for rarity in main.Rarity.ORDER], [3, 2, 2, 1, 1])

    def test_an_adventure_pack_hands_over_its_whole_tier(self):
        self.assertFalse(self.game.is_endless())
        for rarity in main.Rarity.ORDER:
            copies = main.marble_pack_copies(rarity)
            with self.subTest(rarity=rarity):
                self.assertEqual(self.game.marble_pack_grant(copies), copies)

    def test_an_endless_pick_really_hands_over_half(self):
        # An Epic pack is 2 marbles in an adventure and 1 here, and the tray
        # grows by exactly that (nothing else in the pick is halved).
        self._become_endless()
        before = list(self.game.marbles_owned)
        option = main.MarbleItem(main.MarbleType.PING_PONG,
                                 main.marble_pack_copies(main.Rarity.EPIC))
        taken, message = self.game._receive_pack_item(option)
        self.assertTrue(taken, message)
        self.assertEqual(self.game.marbles_owned[len(before):],
                         [main.MarbleType.PING_PONG] * 1)

    def test_the_same_pick_in_an_adventure_hands_over_the_tier(self):
        option = main.MarbleItem(main.MarbleType.PING_PONG,
                                 main.marble_pack_copies(main.Rarity.EPIC))
        before = list(self.game.marbles_owned)
        self.assertTrue(self.game._receive_pack_item(option)[0])
        self.assertEqual(self.game.marbles_owned[len(before):],
                         [main.MarbleType.PING_PONG] * 2)

    def test_gojo_doubles_what_the_halved_pack_gives(self):
        # The card doubles what is OBTAINED, so the endless half is taken first:
        # a Common pack's 5 is 3 in endless, and 6 with the card.
        self._become_endless()
        self.game.cards.append(main.CardItem(main.Card.SATORU_GOJO, 60))
        self._seat_cards()
        copies = main.marble_pack_copies(main.Rarity.COMMON)
        self.assertEqual(self.game.marble_pack_grant(copies), 3)
        option = main.MarbleItem(main.MarbleType.VANILLA, copies)
        before = list(self.game.marbles_owned)
        self.assertTrue(self.game._receive_pack_item(option)[0])
        self.assertEqual(self.game.marbles_owned[len(before):],
                         [main.MarbleType.VANILLA] * 6)

    def test_every_surface_states_the_halved_figure(self):
        self._become_endless()
        rarity = main.Rarity.COMMON           # 3 options, 5 copies -> 3
        copies = self.game.marble_pack_grant(main.marble_pack_copies(rarity))
        self.assertEqual(copies, 3)
        pack = main.roll_marble_pack(rarity)
        # The overlay's rule line under the pack's name.
        self.assertIn(f"{copies} marbles",
                      main.ui.pack_rule_text(self.game, pack))
        # The pack's own info box, and the option's Copy row.
        rows = dict(self.game._describe_item(pack))
        self.assertIn(f"{copies} marbles", rows["Copies"])
        option = pack.options[0]
        self.assertEqual(dict(self.game._describe_item(option))["Copies"],
                         f"{copies} per pick")
        # The overlay's lost-marble warning counts the same copies.
        self.game.hole_marble = None
        self.game.marbles_owned = [main.MarbleType.VANILLA] * 13
        self.game.sync_marble_column()
        self.assertEqual(self.game.marble_column_free(), 2)
        self.assertEqual(main.ui.marble_pick_loss(self.game, option), 1)

    def test_the_packs_picks_are_not_halved(self):
        # What halves is the copies a pick is worth, not how many picks a pack
        # holds: the ball pack keeps one marble.
        self._become_endless()
        top = main.roll_ball_pack(main.BALL_PACK_MAX_SIZE)
        self.assertEqual(self.game.pack_keep(top), main.BALL_PACK_KEEP)
        self.assertEqual(self.game.pack_keep(top), 1)
        self.assertTrue(all(option.kind == "marble"
                            for option in top.options))
        for option in top.options:
            self.assertEqual(
                dict(self.game._describe_item(option))["Copies"],
                f"{self.game.marble_pack_grant(option.amount)} per pick")


class RollLifecycleTests(GameTestCase):
    """A run is rolled once per marble: T rolls, R resets the roll, E the run."""

    def setUp(self):
        super().setUp()
        self.game.grid[(5, 1)] = main.Block(5, 1, scorer=main.Scorer.START)
        self.game.grid[(5, 9)] = main.Block(5, 9, scorer=main.Scorer.FINISH)
        # A run is rolled more than once here, and the SCORE clears a level now
        # (see Game.score_beats_target): the target is put out of reach so the
        # rolls these tests play are not cut short by the run's base pair alone.
        self.game.required_score = 10 ** 9

    def _seat(self, *types):
        """Fill the column with these marbles, BOTTOM FIRST (slot 0 is loaded)."""
        self.game.marbles_owned = list(types)
        self.game.hole_marble = None
        self.game.sync_marble_column()

    def _finish(self):
        for marble in self.game.marbles:
            marble.finished = True
        self.game._handle_block_contacts([])

    def _roll(self):
        """The run's next roll: T on the marble at the bottom of the column."""
        return self.game.start_roll()

    def test_a_marble_loads_onto_the_bottom_slot_from_the_tray(self):
        self.game.hole_marble = None
        self.game.marbles_owned = [main.MarbleType.VANILLA,
                                   main.MarbleType.PING_PONG]
        self.game.sync_marble_column()
        self.assertEqual(self.game.hole_marble, main.MarbleType.VANILLA)
        self.assertTrue(self.game._load_hole_marble(1))
        self.assertEqual(self.game.hole_marble, main.MarbleType.PING_PONG)
        self.assertEqual(self.game.marbles_owned, [main.MarbleType.VANILLA])
        # Loading another one hands the first back to the tray's bottom, so
        # nothing is ever lost.
        self.assertTrue(self.game._load_hole_marble(0))
        self.assertEqual(self.game.hole_marble, main.MarbleType.VANILLA)
        self.assertEqual(self.game.marbles_owned, [main.MarbleType.PING_PONG])

    def test_the_roll_releases_the_marble_from_the_bottom_slot(self):
        self._seat(main.MarbleType.VANILLA, main.MarbleType.RUBBER_BALL)
        self.game._load_hole_marble(1)
        self.assertTrue(self._roll())

        self.assertEqual(len(self.game.marbles), 1)
        self.assertEqual(self.game.marbles[0].marble_type,
                         main.MarbleType.RUBBER_BALL)
        self.assertIsNone(self.game.hole_marble)
        self.assertEqual(self.game.marbles_owned, [main.MarbleType.VANILLA])

    def test_a_roll_that_comes_home_keeps_the_run_going(self):
        # "you roll again with another marble (damage to enemies persists)".
        self.game.grid[(9, 5)] = main.Enemy(9, 5)
        self.game.level_enemies_required = 1
        self._seat(main.MarbleType.VANILLA, main.MarbleType.VANILLA)
        self.assertTrue(self._roll())
        self._finish()

        self.assertFalse(self.game.run_complete)
        self.assertFalse(self.game.awaiting_after_run)
        self.assertTrue(self.game.run_started)
        self.assertEqual(self.game.marbles, [])
        # The roll's score is banked, its marble is spent, and the marble above
        # it DROPPED INTO ITS PLACE: T is ready for the next roll.
        self.assertEqual(self.game.score_banked, float(self.game.score_total))
        self.assertEqual(self.game.roll_marbles_spent,
                         [main.MarbleType.VANILLA])
        self.assertEqual(self.game.hole_marble, main.MarbleType.VANILLA)
        self.assertEqual(self.game.marbles_owned, [])
        self.assertIn("next marble slid into place", self.game.shop_message)

    def test_the_damage_a_roll_did_stands_when_it_ends(self):
        enemy = main.Enemy(9, 5)
        self.game.grid[(9, 5)] = enemy
        self.game.level_enemies_required = 1
        self._seat(main.MarbleType.VANILLA, main.MarbleType.VANILLA)
        self.assertTrue(self._roll())
        enemy.hp = enemy.max_hp / 2

        self._finish()

        self.assertFalse(self.game.run_complete)
        self.assertEqual(enemy.hp, enemy.max_hp / 2)   # not healed by the roll
        self.assertIn((9, 5), self.game.grid)

    def test_running_out_of_marbles_ends_the_run(self):
        self.game.grid[(9, 5)] = main.Enemy(9, 5)
        self.game.level_enemies_required = 1
        self._seat(main.MarbleType.VANILLA)
        self.assertTrue(self._roll())
        self.assertEqual(self.game.marbles_owned, [])

        self._finish()

        self.assertTrue(self.game.run_complete)
        self.assertFalse(self.game.run_cleared)
        self.assertTrue(self.game.awaiting_after_run)

    def test_r_resets_the_last_roll_and_keeps_its_marble_at_the_bottom(self):
        # User request: "make it so that pressing r resets the roll... when
        # either the run or roll is reset, keep the marble that was used for that
        # roll in the hole."
        self.game.grid[(9, 5)] = main.Enemy(9, 5)
        self.game.level_enemies_required = 1
        self._seat(main.MarbleType.VANILLA, main.MarbleType.RUBBER_BALL)
        self.game._load_hole_marble(1)
        self.assertTrue(self._roll())
        enemy = self.game.grid[(9, 5)]
        enemy.hp = 1
        self.game.score_chips = 999

        self.assertTrue(self.game.reset_roll())

        self.assertFalse(self.game.run_active)
        self.assertEqual(self.game.hole_marble, main.MarbleType.RUBBER_BALL)
        self.assertEqual(enemy.hp, enemy.max_hp)      # the damage is undone
        self.assertNotEqual(self.game.score_chips, 999)
        self.assertIn("Roll reset", self.game.shop_message)
        # The run itself is untouched: only the roll was reset.
        self.assertTrue(self.game.run_started)
        self.assertEqual(self.game.roll_marbles_spent, [])

    def test_the_gondola_slides_at_twenty_times_its_old_default(self):
        self.assertEqual(main.MAGNITUDES.EFFECTS[main.Effect.GONDOLA], 2000)
        self.assertEqual(main.Effect.magnitude(main.Effect.GONDOLA), 2000)
        self.assertIn("2000 px/s", main.effect_description(main.Effect.GONDOLA))

    def test_r_puts_the_foes_back_where_the_roll_found_them(self):
        # User request: "when the player presses r, reset the positions of all
        # enemies." A drifter is a foe wearing a cable car (Effect.GONDOLA), so
        # the roll slides it along its lane ? and R puts it back on the pixel it
        # held when the roll started, along with the damage it took.
        self.game.grid[(9, 5)] = main.Enemy(9, 5)
        self.game.level_enemies_required = 1
        drifter = main.Enemy(4, 4, main.EnemyType.DRIFTER)
        self.assertIn(main.Effect.GONDOLA, drifter.effects)
        self.game.grid[(4, 4)] = drifter
        self._seat(main.MarbleType.VANILLA, main.MarbleType.RUBBER_BALL)
        self.assertTrue(self._roll())
        home = self.game._gondola_home_rect(drifter)
        self.assertEqual(drifter.rect, home)

        for _ in range(20):                      # the cable car slides along
            self.game.update()
        self.assertNotEqual(drifter.rect, home)
        self.assertGreater(float(drifter.gondola_travel), 0.0)
        drifter.hp = 1

        self.assertTrue(self.game.reset_roll())

        self.assertEqual(drifter.rect, home)                # back up its lane
        self.assertEqual(drifter.gondola_travel, 0.0)
        self.assertEqual(drifter.hp, drifter.max_hp)        # the damage is undone

    def test_r_puts_a_coward_back_where_it_stood(self):
        # The other way a roll moves a foe is the foe itself: a Coward backs away
        # from the marble (Enemy.step reads float_x/float_y, not the rect), and R
        # hands it back to the spot it fled from ? the roll's ground goes back
        # with the roll's damage.
        self.game.grid[(9, 5)] = main.Enemy(9, 5)
        self.game.level_enemies_required = 1
        coward = main.Enemy(4, 4, main.EnemyType.COWARD)
        self.game.grid[(4, 4)] = coward
        self._seat(main.MarbleType.VANILLA, main.MarbleType.RUBBER_BALL)
        self.assertTrue(self._roll())
        start = coward.rect.copy()

        marble = self._add_marble()
        marble.position = np.array([coward.rect.centerx - 30.0,
                                    float(coward.rect.centery)])
        for _ in range(10):
            coward.step(0.5, [marble])
        self.assertNotEqual(coward.rect, start)
        ran = (coward.rect.copy(), float(coward.float_x), float(coward.float_y))

        self.assertTrue(self.game.reset_roll())

        self.assertEqual(coward.rect, start)        # back where it fled from
        self.assertNotEqual((coward.rect, coward.float_x, coward.float_y), ran)

    def test_a_later_roll_starts_from_the_ground_the_earlier_one_took(self):
        # A FOE'S ground is the roll's, not the run's: the drift a roll wins is
        # kept when the roll ENDS (the foe stands where it slid to), and only the
        # roll that moved it can take it back. So the next roll starts from where
        # the first one left the foe ? and R hands back just its own ground.
        self.game.grid[(9, 5)] = main.Enemy(9, 5)
        self.game.level_enemies_required = 1
        drifter = main.Enemy(4, 4, main.EnemyType.DRIFTER)
        self.game.grid[(4, 4)] = drifter
        self._seat(main.MarbleType.VANILLA, main.MarbleType.VANILLA)

        self.assertTrue(self._roll())
        for _ in range(20):
            self.game.update()
        self.game._end_roll()                    # this roll is over, the run is not
        self.assertFalse(self.game.run_active)
        kept = float(drifter.gondola_travel)
        self.assertGreater(kept, 0.0)

        self.assertTrue(self._roll())            # the next marble is in place
        for _ in range(10):
            self.game.update()
        self.assertGreater(drifter.gondola_travel, kept)

        self.assertTrue(self.game.reset_roll())

        # Back to where THIS roll found it ? which is where the last one left it.
        self.assertEqual(drifter.gondola_travel, kept)
        self.assertEqual(drifter.rect,
                         self.game._gondola_rect(drifter, kept))



class ResetKeysTests(GameTestCase):
    """R resets the ROLL, E resets the RUN ? and an edit resets the roll.

    User requests: "make it so that pressing r resets the roll, and pressing e
    resets the run. make moving a block reset the roll. when either the run or
    roll is reset, keep the marble that was used for that roll in the hole."
    """

    def setUp(self):
        super().setUp()
        self.game.grid[(5, 1)] = main.Block(5, 1, scorer=main.Scorer.START)
        self.game.grid[(5, 9)] = main.Block(5, 9, scorer=main.Scorer.FINISH)
        enemy = main.Enemy(9, 5)
        enemy.hp = 40
        self.game.grid[(9, 5)] = enemy
        self.enemy = enemy
        self.game.level_enemies_required = 1
        self._seat(main.MarbleType.VANILLA, main.MarbleType.EIGHT_BALL,
                   main.MarbleType.PING_PONG)

    def _seat(self, *types):
        """Fill the column with these marbles, BOTTOM FIRST (slot 0 is loaded)."""
        self.game.marbles_owned = list(types)
        self.game.hole_marble = None
        self.game.sync_marble_column()
        self.owned = len(types)

    def _roll(self):
        """Roll the way the game asks for it: the bottom marble, then T."""
        self.assertTrue(self.game.start_roll())

    def _finish_roll(self):
        for marble in self.game.marbles:
            marble.finished = True
        self.game._handle_block_contacts([])

    def _counted(self):
        return (len(self.game.marbles_owned)
                + (1 if self.game.hole_marble is not None else 0)
                + len(self.game.roll_marbles_spent))

    def _board_event(self, kind, pos):
        """Send one real mouse event to the play screen (press or release)."""
        event = mock.Mock()
        event.type = kind
        event.button = 1
        event.pos = pos
        event.mod = 0
        with mock.patch("main.pygame.mouse.get_pos", return_value=pos), \
             mock.patch("main.pygame.event.get", return_value=[event]):
            self.game.handle_events()

    def _free_cell(self):
        return next(cell for cell in sorted(self.game.unlocked_cells)
                    if self.game.item_at_cell(cell) is None
                    and cell not in self.game.grid)

    def test_r_resets_the_roll_and_leaves_the_run_alone(self):
        self._roll()
        self.enemy.hp = 5
        rolled = self.game.roll_marble

        self._press(main.pygame.K_r)

        self.assertFalse(self.game.run_active)
        self.assertEqual(self.game.marbles, [])
        self.assertEqual(self.enemy.hp, self.enemy.max_hp)   # damage undone
        # The marble the roll used is back at the BOTTOM of the column...
        self.assertEqual(self.game.hole_marble, rolled)
        self.assertEqual(self.game.marble_column.types[0], rolled)
        # ...and the run is still the same run: R did not reset it.
        self.assertTrue(self.game.run_started)
        self.assertEqual(self.game.roll_marbles_spent, [])
        self.assertIn("Roll reset", self.game.shop_message)

    def test_r_puts_every_foe_back_where_the_roll_found_it(self):
        # User request: "when the player presses r, reset the positions of all
        # enemies." Every foe the ROLL moved goes back ? and a foe the PLAYER
        # placed in the build phase stays exactly where they put it, because a
        # move is a board edit rather than part of the roll.
        drifter = main.Enemy(3, 3, main.EnemyType.DRIFTER)
        self.game.grid[(3, 3)] = drifter
        placed = self._free_cell()
        self.game._toggle_item_selection(self.enemy)
        self.assertTrue(self.game._place_block_at(*placed))
        self.assertIs(self.game.grid.get(placed), self.enemy)
        self.assertIsNone(self.game.grid.get((9, 5)))

        self._roll()
        home = self.game._gondola_home_rect(drifter)
        self.assertEqual(drifter.rect, home)
        for _ in range(20):                     # the cable car slides along
            self.game.update()
        self.assertNotEqual(drifter.rect, home)
        self.enemy.hp = 5

        self._press(main.pygame.K_r)

        # The ground the roll won goes back with the damage it did ...
        self.assertEqual(drifter.rect, home)
        self.assertEqual(self.enemy.hp, self.enemy.max_hp)
        self.assertIn("Roll reset", self.game.shop_message)
        # ... while the square the PLAYER moved a foe to is theirs to keep.
        self.assertIs(self.game.grid.get(placed), self.enemy)
        self.assertFalse(self.game.run_active)



    def test_moving_a_block_resets_the_roll_and_keeps_the_move(self):
        self._roll()
        self.enemy.hp = 5
        rolled = self.game.roll_marble
        self.game.grid[(3, 3)] = main.Block(3, 3, scorer=main.Scorer.CHIPS_ADD,
                                            scorer_amount=10)
        free = self._free_cell()

        # The player picks the block up and puts it down somewhere else.
        self._board_event(main.pygame.MOUSEBUTTONDOWN, self._grid_pos(3, 3))
        self._board_event(main.pygame.MOUSEBUTTONDOWN, self._grid_pos(*free))
        self._board_event(main.pygame.MOUSEBUTTONUP, self._grid_pos(*free))

        # The move STICKS ? the reset ran before it landed, so it is not undone
        # with the roll ...
        self.assertIn(free, self.game.grid)
        self.assertNotIn((3, 3), self.game.grid)
        self.assertEqual(self.game.grid[free].scorer_amount, 10)
        # ...the roll it invalidated is undone, its marble back at the bottom ...
        self.assertEqual(self.enemy.hp, self.enemy.max_hp)
        self.assertEqual(self.game.hole_marble, rolled)
        self.assertFalse(self.game.run_active)
        # ...and the RUN was not thrown away by the edit.
        self.assertTrue(self.game.run_started)
        self.assertIn("Board edited", self.game.shop_message)

    def test_an_edit_with_nothing_rolled_resets_nothing(self):
        # A build-phase edit has no roll to reset: the column and the run are left
        # exactly as they are (E is the key that resets a run).
        loaded = self.game.hole_marble

        self.assertFalse(self.game._reset_roll_for_edit())

        self.assertEqual(self.game.hole_marble, loaded)
        self.assertEqual(self._counted(), self.owned)

    def test_r_does_not_reset_the_run_any_more(self):
        # R before the first roll used to throw the run away; now it says there is
        # nothing to reset and leaves everything alone.
        self._press(main.pygame.K_r)

        self.assertIn("Nothing to reset", self.game.shop_message)
        self.assertEqual(self.game.column_marbles(),
                         [main.MarbleType.VANILLA, main.MarbleType.EIGHT_BALL,
                          main.MarbleType.PING_PONG])

    def test_e_and_r_leave_a_finished_run_alone(self):
        # No key restarts a level any more (user request: "Remove these mechanics
        # and only allow the player to restart the roll. The only thing r should
        # do is restart the roll, and the only thing y should do is move on to the
        # next level"). E is unbound and R has no roll left to put back, so the
        # settled run waits for Y exactly as it was.
        self._roll()
        self.enemy.hp = 0
        self.game.run_complete = True
        self.game.awaiting_after_run = True

        self._press(main.pygame.K_e)
        self._press(main.pygame.K_r)

        self.assertTrue(self.game.awaiting_after_run)
        self.assertTrue(self.game.run_complete)
        self.assertEqual(self._counted(), self.owned)

    def test_r_before_y_refuses_because_the_run_is_over(self):
        # R restarts a ROLL, and a run that has settled has none left: the
        # snapshot it would replay is out of reach (user request: "the only thing
        # r should do is restart the roll"). The run waits for Y untouched.
        self._roll()
        self.enemy.hp = 0
        self.game.run_complete = True
        self.game.awaiting_after_run = True

        self.assertFalse(self.game.reset_roll())

        self.assertIn("the run is over", self.game.shop_message)
        self.assertTrue(self.game.awaiting_after_run)
        self.assertEqual(self.enemy.hp, 0)      # nothing is put back

    def _finish_the_run(self):
        """Roll once, end the roll, then clear the level: a run to say Y to."""
        self._roll()
        self._finish_roll()
        self.enemy.hp = 0
        self.game.run_complete = True
        self.game.awaiting_after_run = True
        self._press(main.pygame.K_y)

    def test_r_after_continuing_does_not_refund_the_finished_runs_marble(self):
        # User report: "when I finish a run, then press y, then press r, the
        # marble I used is refunded and I can roll it again."
        self._finish_the_run()
        spent = self.owned - self._counted()

        self.assertFalse(self.game.reset_roll())

        # The finished run's marble stays spent: R has no roll to undo.
        self.assertEqual(self._counted(), self.owned - spent)
        self.assertIn("Nothing to reset", self.game.shop_message)


    def test_an_edit_after_continuing_resets_nothing(self):
        # Same door, walked through by an edit: the board-edit reset reads the
        # same snapshot R does, so it is cleared at Y too.
        self._finish_the_run()
        spent = self.owned - self._counted()

        self.assertFalse(self.game._reset_roll_for_edit())

        self.assertEqual(self._counted(), self.owned - spent)


class _TailDice:
    """Stand-in for the roll's dice: the hand is dealt from the deck's TAIL."""

    def sample(self, seq, k):
        return seq[-k:]


class MarbleAccountingTests(GameTestCase):
    """The marble COUNT never drifts: one marble leaves the column per roll, once.

    User report: "the number of marbles the player owns changes a lot in buggy
    ways. the game sometimes gives the player a lot of marbles when it shouldn't,
    and the player's marbles are not returned to them when the roll is reset."
    Every marble is in exactly one place ? the tray, the column's bottom slot, or
    this run's spent list ? so the three always add up to what the player owns.
    """

    def setUp(self):
        super().setUp()
        self.game.grid[(5, 1)] = main.Block(5, 1, scorer=main.Scorer.START)
        self.game.grid[(5, 9)] = main.Block(5, 9, scorer=main.Scorer.FINISH)
        enemy = main.Enemy(9, 5)
        self.game.grid[(9, 5)] = enemy
        self.game.level_enemies_required = 1
        # More than one roll is played here, and the SCORE clears a level now
        # (see Game.score_beats_target): the target is put out of reach so the
        # run is not cut short by its base pair alone.
        self.game.required_score = 10 ** 9
        self._seat(main.MarbleType.VANILLA, main.MarbleType.EIGHT_BALL,
                   main.MarbleType.PING_PONG)

    def _seat(self, *types):
        """Fill the column with these marbles, BOTTOM FIRST (slot 0 is loaded)."""
        self.game.marbles_owned = list(types)
        self.game.hole_marble = None
        self.game.sync_marble_column()
        self.owned = len(types)

    def _counted(self):
        """Every marble the player can account for (see the class docstring)."""
        return (len(self.game.marbles_owned)
                + (1 if self.game.hole_marble is not None else 0)
                + len(self.game.roll_marbles_spent))

    def _roll(self):
        """Roll the way the game needs it: the column's bottom marble, then T.

        The bottom marble is the run's (user request: "the bottom one is used for
        the run"), so a roll is the player pressing T ? nothing is carried into
        place.
        """
        return self.game.start_roll()

    def _finish(self):
        for marble in self.game.marbles:
            marble.finished = True
        self.game._handle_block_contacts([])

    def test_a_roll_spends_exactly_one_marble(self):
        self.assertTrue(self._roll())

        self.assertEqual(self._counted(), self.owned)
        self.assertEqual(self.game.column_marbles(),
                         [main.MarbleType.EIGHT_BALL,
                          main.MarbleType.PING_PONG])
        self.assertEqual(self.game.roll_marbles_spent,
                         [main.MarbleType.VANILLA])

    def test_a_roll_that_cannot_start_spends_nothing(self):
        # No START block means nothing can be rolled, and the marble at the
        # bottom of the column stays the player's.
        self.game.grid.pop((5, 1))
        self.assertFalse(self.game.start_roll())
        self.assertEqual(self._counted(), self.owned)
        self.assertEqual(self.game.hole_marble, main.MarbleType.VANILLA)

    def test_the_roll_ending_spends_its_marble_and_drops_the_next_one_in(self):
        self.assertTrue(self._roll())
        self._finish()

        # The roll ended: its marble is spent, and the marble above it dropped
        # into the bottom slot, ready for the next T.
        self.assertEqual(self._counted(), self.owned)
        self.assertEqual(self.game.roll_marbles_spent,
                         [main.MarbleType.VANILLA])
        self.assertEqual(self.game.hole_marble, main.MarbleType.EIGHT_BALL)
        self.assertEqual(self.game.marbles_owned, [main.MarbleType.PING_PONG])

    def test_resetting_a_roll_returns_its_marble_to_the_bottom(self):
        self.assertTrue(self._roll())
        self._finish()

        self.assertTrue(self.game.reset_roll())

        self.assertEqual(self._counted(), self.owned)
        self.assertEqual(self.game.roll_marbles_spent, [])
        self.assertEqual(self.game.hole_marble, main.MarbleType.VANILLA)
        self.assertEqual(self.game.column_marbles(),
                         [main.MarbleType.VANILLA, main.MarbleType.EIGHT_BALL,
                          main.MarbleType.PING_PONG])

    def test_resetting_a_roll_brings_back_the_hand_it_was_played_with(self):
        # A roll ending re-deals the hand (see _cycle_hand_between_rolls), so R
        # has to undo that too: the player should be holding the roll's own
        # items, not the ones the redraw dealt (user request: "when the player
        # presses r, undo the items that were discarded and redrawn: the player
        # should have the same items as in the previous roll, instead of new
        # ones").
        self.game.trials_enabled = False
        # A hand deep enough that a redraw really deals different items — and a
        # target the roll cannot clear, so the roll ENDS rather than the level.
        for _ in range(12):
            item = main.Component.effect_component(main.Effect.BOUNCY)
            self.game.toolbox.add(item)
            self.game._to_deck(item)
        self.game.ensure_board_cells()
        # The parts are a dozen copies of ONE item, so a random draw could deal
        # the same hand twice and the re-deal could not be told from none: both
        # draws are pinned to opposite ends of the deck, the way the suite's
        # other deterministic draws are (see tests/test_save_profiles.py). The
        # roll boundary's own hand is dealt on the roll's dice (see
        # _roll_hand_rng), so those are stubbed to take the deck's tail too.
        with mock.patch("main.random.sample",
                        side_effect=lambda seq, k: seq[:k]):
            self.game.draw_deck_hand()
        before = sorted((self.game._item_name(item), self.game.item_cell(item))
                        for item in self.game.drawn_items())
        self.assertTrue(before)

        self.assertTrue(self._roll())
        self.game.required_score = 10 ** 9
        with mock.patch("main.Game._roll_hand_rng",
                        return_value=_TailDice()):
            self._finish()
        re_dealt = sorted((self.game._item_name(item), self.game.item_cell(item))
                          for item in self.game.drawn_items())
        self.assertNotEqual(re_dealt, before, "the hand was not re-dealt")

        self.assertTrue(self.game.reset_roll())

        self.assertEqual(
            sorted((self.game._item_name(item), self.game.item_cell(item))
                   for item in self.game.drawn_items()),
            before, "R did not bring the roll's own hand back")
        # A second R is a no-op: the same hand, still, and nothing double-dealt.
        self.game.reset_roll()
        self.assertEqual(
            sorted((self.game._item_name(item), self.game.item_cell(item))
                   for item in self.game.drawn_items()),
            before)
        # ...and the DECK is what it was: the items the redraw had dealt went
        # back where they came from, so the board is not holding two hands.
        self.assertEqual(len(self.game.hand_items()),
                         len({cell for cell in (self.game.item_cell(item)
                                                for item in self.game.hand_items())}))

    def test_resetting_a_roll_draws_the_same_hand_again(self):
        # User request: "make the items that the player draws after the end of a
        # roll be fixed, so that if the player resets the roll and reaches the end
        # of it again, the same items will be drawn, preventing the player from
        # being able to draw any item they want." The roll boundary deals its hand
        # on the roll's own dice (see Game._roll_hand_rng) — the run's seed mixed
        # with which roll of the run it is — so R and a second roll home is the
        # very same hand, not a fresh draw.
        self.game.trials_enabled = False
        for _ in range(12):
            item = main.Component.effect_component(main.Effect.BOUNCY)
            self.game.toolbox.add(item)
            self.game._to_deck(item)
        for _ in range(6):
            item = main.Component.shape_component(main.Shape.SLOPE)
            self.game.toolbox.add(item)
            self.game._to_deck(item)
        self.game.ensure_board_cells()

        self.assertTrue(self._roll())
        self._finish()
        first = [id(item) for item in self.game.drawn_items()]
        self.assertTrue(first)

        self.assertTrue(self.game.reset_roll())
        self.assertTrue(self._roll())
        self._finish()

        self.assertEqual([id(item) for item in self.game.drawn_items()], first)
        # The dice belong to the ROLL: the run's next roll is a different roll
        # and draws on different dice.
        this_roll = self.game._roll_hand_rng().random()
        self.game.roll_marbles_spent.append(main.MarbleType.VANILLA)
        self.assertNotEqual(self.game._roll_hand_rng().random(), this_roll)

    def test_resetting_a_roll_over_and_over_neither_mints_nor_burns(self):
        for _ in range(5):
            self.assertTrue(self._roll())
            self._finish()
            self.assertTrue(self.game.reset_roll())
            self.assertEqual(self._counted(), self.owned)
            self.assertEqual(self.game.column_marbles(),
                             [main.MarbleType.VANILLA,
                              main.MarbleType.EIGHT_BALL,
                              main.MarbleType.PING_PONG])

    def test_pressing_r_twice_does_not_mint_a_marble(self):
        # The report's "gives the player a lot of marbles": a second R used to
        # hand the same marble to the hole again AND keep the copy in the tray.
        self.assertTrue(self._roll())
        self._finish()
        self.assertTrue(self.game.reset_roll())
        first = self.game.column_marbles()

        for _ in range(3):
            self.assertTrue(self.game.reset_roll())
            self.assertEqual(self._counted(), self.owned)
            self.assertEqual(self.game.column_marbles(), first)
        self.assertIn("already back", self.game.shop_message)



    def test_a_board_edit_resets_the_roll_it_invalidated(self):
        # User request: "make moving a block reset the roll." An edit is not a
        # run reset any more, so the run's earlier rolls stay spent and only the
        # roll IN FLIGHT comes back ? to the BOTTOM of the column, ready to be
        # rolled again (user request: "when either the run or roll is reset, keep
        # the marble that was used for that roll in the hole").
        self.assertTrue(self._roll())
        self._finish()                       # that roll is over, the level is not
        self.assertTrue(self._roll())        # ...so the next marble rolls
        spent_before = list(self.game.roll_marbles_spent)
        self.assertEqual(len(spent_before), 2)

        self.assertTrue(self.game._reset_roll_for_edit())

        self.assertEqual(self._counted(), self.owned)
        self.assertEqual(self.game.hole_marble, spent_before[-1])
        self.assertEqual(self.game.roll_marbles_spent, spent_before[:-1])

    def test_assembling_a_block_resets_the_roll(self):
        # User request: "when the player assembles or disassembles a block or
        # sells anything, reset the roll." An assembly takes the parts off the
        # board and puts a block on it, so it is a board edit like a placement:
        # the roll in flight comes back with its marble at the front of the
        # column (see _reset_roll_for_edit).
        self.assertTrue(self._roll())
        self.game.selected_toolbox_item = None      # S builds a plain wall

        self.game._assemble_block()

        self.assertFalse(self.game.run_active)
        self.assertEqual(self.game.hole_marble, main.MarbleType.VANILLA)
        self.assertEqual(self.game.roll_marbles_spent, [])
        self.assertEqual(self._counted(), self.owned)

    def test_disassembling_a_block_resets_the_roll(self):
        # User request: "when the player assembles or disassembles a block or
        # sells anything, reset the roll." The block leaves the board and its
        # parts come onto it, so the roll in flight is reset here too.
        self.assertTrue(self._roll())
        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.CHIPS_ADD, 10, 20, "Block")
        self.game.toolbox.add(item)
        self.game.cash = 1000
        self.game.selected_toolbox_item = item

        self.game._disassemble_block()

        self.assertFalse(self.game.run_active)
        self.assertEqual(self.game.hole_marble, main.MarbleType.VANILLA)
        self.assertEqual(self.game.roll_marbles_spent, [])
        self.assertNotIn(item, self.game.toolbox.items)
        self.assertEqual(self._counted(), self.owned)

    def test_selling_anything_resets_the_roll(self):
        # User request: "when the player assembles or disassembles a block or
        # sells anything, reset the roll." Every kind of sale takes an item off
        # the board (or out of the hand), so the roll in flight is reset whichever
        # door the sale goes through.
        placed = main.Block(9, 9, scorer=main.Scorer.CHIPS_ADD, scorer_amount=10)
        self.game.grid[(9, 9)] = placed
        card = main.CardItem(main.Card.COUPON, 40)
        self.game.cards.append(card)
        part = main.Component.effect_component(main.Effect.BOUNCY)
        self.game.toolbox.add(part)
        action = main.ActionItem(main.Action.DEATH,
                                 main.Action.PRICES[main.Action.DEATH])
        self.game.actions.append(action)
        for label, item, is_action in (("card", card, False),
                                       ("placed block", placed, False),
                                       ("component", part, False),
                                       ("action", action, True)):
            with self.subTest(sold=label):
                self.assertTrue(self.game.start_roll())
                self.game.selected_action = item if is_action else None
                self.game.selected_toolbox_item = None if is_action else item

                self.game._sell_selected_item()

                self.assertFalse(self.game.run_active)
                self.assertEqual(self.game.hole_marble,
                                 main.MarbleType.VANILLA)
                self.assertEqual(self.game.roll_marbles_spent, [])
                self.assertEqual(self._counted(), self.owned)

    def test_the_death_action_selling_an_item_resets_the_roll(self):
        # Death's sale is a sale too (user request: "when the player assembles or
        # disassembles a block or sells anything, reset the roll"): the block it
        # sells leaves the board, so the roll in flight is reset exactly as the B
        # key's sale does.
        placed = main.Block(9, 9, scorer=main.Scorer.CHIPS_ADD, scorer_amount=10)
        self.game.grid[(9, 9)] = placed
        action = main.ActionItem(main.Action.DEATH,
                                 main.Action.PRICES[main.Action.DEATH])
        self.assertTrue(self._roll())

        self.assertTrue(self.game._action_death(action, placed))

        self.assertFalse(self.game.run_active)
        self.assertEqual(self.game.hole_marble, main.MarbleType.VANILLA)
        self.assertEqual(self.game.roll_marbles_spent, [])
        self.assertNotIn((9, 9), self.game.grid)

    def test_a_refused_sale_does_not_reset_the_roll(self):
        # Nothing was sold, so nothing changed: a sale the game turns down (a
        # Start block, an item that is not the player's) leaves the roll alone.
        self.assertTrue(self._roll())
        start = self.game.grid[(5, 1)]
        self.game.selected_toolbox_item = start

        self.game._sell_selected_item()

        self.assertTrue(self.game.run_active)
        self.assertEqual(self.game.roll_marbles_spent,
                         [main.MarbleType.VANILLA])
        self.assertIn("can't be sold", self.game.shop_message)

    def test_a_board_edit_after_the_marble_finishes_does_not_reset_the_roll(self):
        # User request: "When I press 't' and the marble reaches the finish, and
        # then I move an item, do not reset the roll." The roll is already over —
        # its marble is spent and its score stands — so an edit in the build
        # phase that follows is just an edit.
        self.assertTrue(self._roll())
        self._finish()
        spent = list(self.game.roll_marbles_spent)
        banked = self.game.score_banked
        self.assertFalse(self.game.run_active)          # the roll has ended

        self.assertFalse(self.game._reset_roll_for_edit())

        self.assertEqual(self.game.roll_marbles_spent, spent)
        self.assertEqual(self.game.score_banked, banked)
        self.assertNotIn("Board edited", self.game.shop_message)
        # R is still what takes back a roll that has already ended.
        self.assertTrue(self.game.reset_roll())
        self.assertEqual(self._counted(), self.owned)



    def test_giving_up_mid_roll_keeps_the_marble_accounted(self):
        self.assertTrue(self._roll())

        self.assertTrue(self.game._give_up_level())
        self.assertEqual(self._counted(), self.owned)

        # Committing the run spends the marble it rolled for good (see
        # _continue_run), so exactly one leaves the count.
        self.game._continue_run()
        self.assertEqual(self._counted(), self.owned - 1)


class RollRewindLockTests(GameTestCase):
    """Anything the marble cannot undo closes the rewind (R).

    User request: "when anything that the marble cannot affect is changed (ex
    opening a pack, using a tool), then don't allow the player to reset the
    roll." The snapshot puts the BOARD back (see Game.reset_roll); a pack the
    player opened, a tool or an action they used, a purchase they made changes
    the player's OWN things, which no snapshot carries — so R refuses and says
    which change closed the door (see Game._block_roll_undo).
    """

    def setUp(self):
        super().setUp()
        self.game.grid[(5, 1)] = main.Block(5, 1, scorer=main.Scorer.START)
        self.game.grid[(5, 9)] = main.Block(5, 9, scorer=main.Scorer.FINISH)
        # The score's target is put out of reach so the roll's own base pair
        # cannot clear the level and end the run under the test.
        self.game.required_score = 10 ** 9

    def _roll_to_its_end(self):
        """A roll played and finished: the build phase that follows it."""
        self.assertTrue(self.game.start_roll())
        for marble in self.game.marbles:
            marble.finished = True
        self.game._handle_block_contacts([])
        self.assertFalse(self.game.run_active, "the roll should have ended")

    def _pack(self):
        """A pack the player owns, lying on the board ready to open."""
        pack = main.roll_ball_pack(main.BALL_PACK_BASE_SIZE)
        self.game.toolbox.add(pack)
        self.game.ensure_board_cells()
        return pack

    def _door(self, value=main.Structure.CHEST):
        item = main.StructureItem(value, main.Structure.PRICES[value])
        item.is_level_structure = True
        self.game.shop.items.append(item)
        self.game.set_item_cell(item, self.game._first_free_cell())
        return item

    def _tool(self, verb=main.Verb.BREAK):
        tool = main.ToolItem(main.Tool.for_verb(verb))
        self.game.toolbox.add(tool)
        self.game.ensure_board_cells()
        return tool

    def test_opening_a_pack_closes_the_rewind(self):
        self._roll_to_its_end()
        spent = list(self.game.roll_marbles_spent)
        hole = self.game.hole_marble
        owned = list(self.game.marbles_owned)
        banked = self.game.score_banked

        self.assertTrue(self.game._open_owned_pack(self._pack()))

        self.assertFalse(self.game.reset_roll())
        self.assertIn("a pack was opened", self.game.shop_message)
        # ...and nothing of the roll itself was handed back: its marble is
        # still spent and its score is still the roll's.
        self.assertEqual(self.game.roll_marbles_spent, spent)
        self.assertEqual(self.game.hole_marble, hole)
        self.assertEqual(self.game.marbles_owned, owned)
        self.assertEqual(self.game.score_banked, banked)

    def test_using_a_tool_closes_the_rewind(self):
        self._roll_to_its_end()
        structure = self._door()
        tool = self._tool()
        self.game.energy = main.MAX_ENERGY
        self.game.selection = [tool, structure]
        self.game._refresh_actor()

        self.assertTrue(self.game._apply_tool())

        self.assertFalse(self.game.reset_roll())
        self.assertIn("a tool was used", self.game.shop_message)

    def test_using_an_action_closes_the_rewind(self):
        self._roll_to_its_end()
        action = main.ActionItem(main.Action.FORESIGHT, 90)
        self.game.actions.append(action)
        self.game.selected_action = action
        self.game.energy = main.MAX_ENERGY

        self.assertTrue(self.game._apply_action())

        self.assertFalse(self.game.reset_roll())
        self.assertIn("an action was used", self.game.shop_message)

    def test_a_purchase_closes_the_rewind(self):
        self._roll_to_its_end()
        self._stock_shelf(structures=0, packs=1)
        offer = next(item for item in self.game.shop.items
                     if getattr(item, "kind", None) == "pack")
        self.game.cash = 10 ** 6

        self.game._buy_shop_item(offer)

        self.assertTrue(self.game.owns_item(offer))
        self.assertFalse(self.game.reset_roll())
        self.assertIn("something was bought", self.game.shop_message)

    def test_a_refused_use_leaves_the_rewind_open(self):
        # Nothing happened, so nothing closed the rewind: a tool aimed at no
        # structure at all is refused, and R still takes the roll back.
        self._roll_to_its_end()
        tool = self._tool()
        self.game.energy = main.MAX_ENERGY
        self.game.selection = [tool]
        self.game._refresh_actor()

        self.assertFalse(self.game._apply_tool())

        self.assertTrue(self.game.reset_roll())

    def test_the_next_roll_opens_the_rewind_again(self):
        self._roll_to_its_end()
        self.assertTrue(self.game._open_owned_pack(self._pack()))
        self.assertFalse(self.game.reset_roll())

        self.assertTrue(self.game.start_roll())

        self.assertIsNone(self.game.roll_undo_blocked)
        self.assertTrue(self.game.reset_roll())


class RollChangeWhileRollingTests(GameTestCase):
    """A change made while the marble is STILL ROLLING resets the roll.

    User request: "the player should always be able to reset when the marble is
    still rolling. if the marble is rolling and the player does anything at all
    to modify the board, then reset the run." So the door the ended-roll rule
    above closes is never closed while a marble is in flight: the roll gives way
    where it stands — its damage and score undone, its marble back at the front
    of the column — and the change the player made is applied to the board the
    reset handed back (see Game._player_changed).
    """

    def setUp(self):
        super().setUp()
        self.game.grid[(5, 1)] = main.Block(5, 1, scorer=main.Scorer.START)
        self.game.grid[(5, 9)] = main.Block(5, 9, scorer=main.Scorer.FINISH)
        self.game.required_score = 10 ** 9

    def _roll(self):
        """A roll in flight: the marble is on the board, the run is under way."""
        self.assertTrue(self.game.start_roll())
        self.assertTrue(self.game.run_active)
        self.assertIsNotNone(self.game._roll_undo)
        return self.game.roll_marble

    def _assert_the_roll_gave_way(self, rolled):
        self.assertFalse(self.game.run_active)
        self.assertEqual(self.game.roll_marbles_spent, [])
        self.assertEqual(self.game.hole_marble, rolled)   # back at the front
        self.assertTrue(self.game.run_started)            # the RUN is untouched

    def _pack(self):
        pack = main.roll_ball_pack(main.BALL_PACK_BASE_SIZE)
        self.game.toolbox.add(pack)
        self.game.ensure_board_cells()
        return pack

    def _door(self, value=main.Structure.CHEST):
        item = main.StructureItem(value, main.Structure.PRICES[value])
        item.is_level_structure = True
        self.game.shop.items.append(item)
        self.game.set_item_cell(item, self.game._first_free_cell())
        return item

    def _tool(self, verb=main.Verb.BREAK):
        tool = main.ToolItem(main.Tool.for_verb(verb))
        self.game.toolbox.add(tool)
        self.game.ensure_board_cells()
        return tool

    def test_the_reset_is_never_refused_while_the_marble_is_rolling(self):
        # ...not even when something the marble cannot undo has been changed:
        # while a marble rolls, the roll is always the player's to reset.
        rolled = self._roll()
        self.game.roll_undo_blocked = "a pack was opened"

        self.assertTrue(self.game.reset_roll())

        self.assertFalse(self.game.run_active)
        self.assertEqual(self.game.hole_marble, rolled)

    def test_opening_a_pack_while_rolling_resets_the_roll_and_opens_it(self):
        rolled = self._roll()
        pack = self._pack()

        self.assertTrue(self.game._open_owned_pack(pack))

        self._assert_the_roll_gave_way(rolled)
        self.assertIs(self.game.open_pack, pack)          # ...the pack is open
        # R is not refused afterwards: the roll is already back at its start.
        self.assertTrue(self.game.reset_roll())
        self.assertNotIn("cannot undo", self.game.shop_message)

    def test_using_a_tool_while_rolling_resets_the_roll_and_uses_it(self):
        self._roll()
        structure = self._door()
        tool = self._tool()
        cell = self.game.item_cell(structure)
        self.game.energy = main.MAX_ENERGY
        self.game.selection = [tool, structure]
        self.game._refresh_actor()

        self.assertTrue(self.game._apply_tool())

        # The door really was opened: it is gone from the board it stood on.
        self.assertIsNot(self.game.grid.get(cell), structure)
        self.assertFalse(self.game.run_active)
        self.assertEqual(self.game.roll_marbles_spent, [])

    def test_using_an_action_while_rolling_resets_the_roll_and_uses_it(self):
        rolled = self._roll()
        action = main.ActionItem(main.Action.FORESIGHT, 90)
        self.game.actions.append(action)
        self.game.selected_action = action
        self.game.energy = main.MAX_ENERGY

        self.assertTrue(self.game._apply_action())

        self._assert_the_roll_gave_way(rolled)
        self.assertNotIn(action, self.game.actions)       # ...and it was spent

    def test_a_purchase_while_rolling_resets_the_roll_and_keeps_the_buy(self):
        rolled = self._roll()
        self._stock_shelf(structures=0, packs=1)
        offer = next(item for item in self.game.shop.items
                     if getattr(item, "kind", None) == "pack")
        self.game.cash = 10 ** 6

        self.game._buy_shop_item(offer)

        self._assert_the_roll_gave_way(rolled)
        self.assertTrue(self.game.owns_item(offer))

    def test_a_refused_action_leaves_the_roll_rolling(self):
        # Nothing was changed — an action that cannot be used costs nothing — so
        # the roll is not reset under it.
        rolled = self._roll()
        action = main.ActionItem(main.Action.STRENGTH, 90)
        self.game.actions.append(action)
        self.game.selected_action = action
        self.game.energy = main.MAX_ENERGY

        self.assertFalse(self.game._apply_action())

        self.assertTrue(self.game.run_active)
        self.assertEqual(self.game.hole_marble, None)
        self.assertEqual(self.game.roll_marbles_spent, [rolled])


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
        self.assertEqual(len(loaded["ball"].options), main.BALL_PACK_BASE_SIZE)
        self.assertEqual(loaded["ball"].size, main.BALL_PACK_BASE_SIZE)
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

        self.assertEqual(fresh.column_marbles(),
                         [main.MarbleType.EIGHT_BALL] * main.MARBLE_START_COUNT)


class MarbleColumnTests(GameTestCase):
    """The top bar's COLUMN: 15 slots, the run's marble at the bottom."""

    def test_the_column_stands_the_tray_bottom_first(self):
        self.game.hole_marble = None
        self.game.marbles_owned = [main.MarbleType.VANILLA,
                                   main.MarbleType.EIGHT_BALL,
                                   main.MarbleType.PING_PONG]
        self.game.sync_marble_column()
        # The bottom of the tray drops onto the bottom slot (the run's marble),
        # and the ones behind it stand above it, in order.
        self.assertEqual(self.game.hole_marble, main.MarbleType.VANILLA)
        self.assertEqual(self.game.marbles_owned,
                         [main.MarbleType.EIGHT_BALL,
                          main.MarbleType.PING_PONG])
        self.assertEqual(self.game.marble_column.types,
                         [main.MarbleType.VANILLA, main.MarbleType.EIGHT_BALL,
                          main.MarbleType.PING_PONG])
        # The column is a VIEW: the tray and the bottom slot are what is owned.
        self.assertEqual(self.game.column_marbles(),
                         [main.MarbleType.VANILLA, main.MarbleType.EIGHT_BALL,
                          main.MarbleType.PING_PONG])

    def test_the_column_is_fifteen_marbles_tall(self):
        # User request: "the column should be 15 marbles high, which is its
        # capacity" — and, once it was moved to the screen's bottom-right
        # corner, "make it vertical instead of horizontal with the marble about
        # to be used at the bottom".
        self.assertEqual(main.MARBLE_COLUMN_CAPACITY, 15)
        self.assertEqual(self.game.marble_column.capacity, 15)
        self.game.hole_marble = None
        self.game.marbles_owned = []
        self.game.sync_marble_column()
        column = self.game.marble_column
        centres = [column.slot_center(index) for index in range(15)]
        # One slot above another: 15 distinct rows, the front one furthest DOWN.
        self.assertEqual(len({c[1] for c in centres}), 15)
        self.assertEqual([c[1] for c in centres],
                         sorted([c[1] for c in centres], reverse=True))
        for centre in centres:
            self.assertTrue(column.rect.collidepoint(centre))
        # The tube is a COLUMN, not a strip, and each slot is big enough to see
        # the marble in it (the old strip was 10px a slot).
        self.assertGreater(column.rect.height, column.rect.width)
        self.assertGreaterEqual(main.MARBLE_COLUMN_SLOT, 20)
        # ...and the whole tube floats over the board in the bottom-right corner.
        self.assertEqual(column.rect.bottom,
                         main.SCREEN_HEIGHT - main.PANEL_GAP)
        self.assertEqual(column.rect.right, main.SCREEN_WIDTH - main.PANEL_GAP)
        self.assertEqual(column.free, 15)

    def test_the_marbles_above_a_spent_one_drop_into_its_place(self):
        # User request: "the bottom one is used for the run and the other
        # marbles drop to fill its space."
        self.game.grid[(5, 1)] = main.Block(5, 1, scorer=main.Scorer.START)
        self.game.hole_marble = None
        self.game.marbles_owned = [main.MarbleType.VANILLA,
                                   main.MarbleType.GUM_BALL,
                                   main.MarbleType.STEEL_BALL]
        self.game.sync_marble_column()
        self.assertEqual(self.game.marble_column.types[0],
                         main.MarbleType.VANILLA)

        # The run spends the bottom marble (start_roll takes it out).
        self.assertTrue(self.game.start_roll())
        self.assertIsNone(self.game.hole_marble)

        # The marbles above it drop: the next one is now the run's marble.
        self.game.sync_marble_column()
        self.assertEqual(self.game.hole_marble, main.MarbleType.GUM_BALL)
        self.assertEqual(self.game.marble_column.types,
                         [main.MarbleType.GUM_BALL,
                          main.MarbleType.STEEL_BALL])

    def test_a_roll_needs_no_dragging_but_needs_a_marble(self):
        # The bottom marble is already loaded, so T rolls it without the player
        # carrying anything anywhere.
        self.game.grid[(5, 1)] = main.Block(5, 1, scorer=main.Scorer.START)
        self.game.hole_marble = None
        self.game.marbles_owned = [main.MarbleType.VANILLA]
        self.game.sync_marble_column()
        self.assertTrue(self.game.start_roll())

        # An empty column has nothing left to roll, and says so.
        self.game.run_active = False
        self.game.marbles = []
        self.game.hole_marble = None
        self.game.marbles_owned = []
        self.game.sync_marble_column()
        self.assertFalse(self.game.start_roll())
        self.assertIn("column is empty", self.game.shop_message)

    def test_a_full_column_withholds_an_extra_marble(self):
        self.game.hole_marble = None
        self.game.marbles_owned = [main.MarbleType.VANILLA] * 15
        self.game.sync_marble_column()
        self.assertEqual(self.game.marble_column.used, 15)
        self.assertEqual(self.game.marble_column_free(), 0)
        self.assertEqual(self.game.marble_column.free, 0)

        taken, message = self.game._receive_pack_item(
            main.MarbleItem(main.MarbleType.GUM_BALL, 1))
        self.assertFalse(taken)
        self.assertIn("column is full", message)
        self.assertEqual(self.game.marble_column.used, 15)

    def test_a_pick_that_half_fits_keeps_what_fits(self):
        # User request: "withhold the extra, and ... show how many marbles the
        # player would lose."
        self.game.hole_marble = None
        self.game.marbles_owned = [main.MarbleType.VANILLA] * 14
        self.game.sync_marble_column()
        self.assertEqual(self.game.marble_column_free(), 1)

        taken, message = self.game._receive_pack_item(
            main.MarbleItem(main.MarbleType.GUM_BALL, 3))
        self.assertTrue(taken)
        self.assertIn("1 of 3", message)
        self.assertIn("column is full", message)
        self.assertEqual(self.game.marble_column.used, 15)
        self.assertEqual(self.game.marble_column_free(), 0)


class MarbleUiTests(GameTestCase):
    """The bar's box and the packs' own wording."""

    def test_a_pack_says_its_own_rule(self):
        ball = main.roll_ball_pack()
        text = main.ui.pack_rule_text(self.game, ball)
        self.assertIn("4 options", text)
        self.assertIn("keep 1", text)
        self.assertIn("any marble type", text)
        self.assertNotIn("marble pack", text)
        pack = main.roll_marble_pack(main.Rarity.EPIC)
        self.assertIn("2 marbles", main.ui.pack_rule_text(self.game, pack))

    def test_the_column_and_the_packs_draw_without_raising(self):
        self.game.hole_marble = None
        self.game.marbles_owned = [main.MarbleType.VANILLA,
                                   main.MarbleType.PING_PONG]
        self.game.sync_marble_column()
        self.game.screen.fill(main.BLACK)
        main.ui.draw_marble_column(self.game)
        ball = main.roll_ball_pack()
        rect = pygame.Rect(0, 0, main.GRID_SIZE, main.GRID_SIZE)
        main.ui.draw_pack(self.game.screen, ball, rect)
        marble = main.MarbleItem(main.MarbleType.PING_PONG, 2)
        main.ui.draw_shop_item(self.game.screen, marble, rect)
        for rarity in main.Rarity.ORDER:
            main.ui.draw_shop_item(
                self.game.screen, main.roll_marble_pack(rarity), rect)

    def test_the_column_floats_in_the_bottom_right_corner(self):
        # User request: "Move the marble area to the bottom-right of the screen,
        # and make it vertical instead of horizontal with the marble about to be
        # used at the bottom."
        rect = main.MARBLE_COLUMN_RECT
        self.assertEqual(rect.right, main.SCREEN_WIDTH - main.PANEL_GAP)
        self.assertEqual(rect.bottom, main.SCREEN_HEIGHT - main.PANEL_GAP)
        # Clear of every other plate and button on the screen.
        for other in (main.TOP_BAR_LEFT_RECT, main.TOP_BAR_MIDDLE_RECT,
                      main.TOP_BAR_RIGHT_RECT, main.DECK_BUTTON_RECT,
                      main.BOARD_UNIT_BUTTON_RECT, main.UNLOCK_BUTTON_RECT,
                      main.SCORE_PANEL_RECT, main.TRIAL_BOX_RECT,
                      main.ACTION_UPGRADE_RECT,
                      main.RETURN_TO_MENU_BUTTON_RECT):
            self.assertFalse(rect.colliderect(other), other)
        for box in main.STAT_BOX_RECTS:
            self.assertFalse(rect.colliderect(box), box)
        # It is TALL: 15 slots of 24 px stacked up, not a strip of them.
        self.assertEqual(rect.height,
                         main.MARBLE_COLUMN_CAPACITY * main.MARBLE_COLUMN_SLOT
                         + 2 * main.MARBLE_COLUMN_PAD)
        self.assertEqual(rect.width,
                         main.MARBLE_COLUMN_SLOT + 2 * main.MARBLE_COLUMN_PAD)

    def test_every_slot_is_drawn_and_the_bottom_one_is_ringed(self):
        self.game.hole_marble = None
        self.game.marbles_owned = [main.MarbleType.VANILLA,
                                   main.MarbleType.GUM_BALL]
        self.game.sync_marble_column()
        self.game.screen.fill(main.BLACK)
        main.ui.draw_marble_column(self.game)
        column = self.game.marble_column
        # The filled slots carry their marble (not the empty tube's colour)...
        for index in range(column.used):
            centre = column.slot_center(index)
            self.assertNotEqual(tuple(self.game.screen.get_at(centre))[:3],
                                main.MARBLE_COLUMN_COLOR)
        # ...the empty ones are only sockets...
        empty = column.slot_center(column.used)
        self.assertEqual(tuple(self.game.screen.get_at(empty))[:3],
                         main.MARBLE_COLUMN_COLOR)
        # ...and the BOTTOM one ? the marble the run uses ? wears the loaded
        # ring.
        ring = column.slot_rect(0)
        self.assertEqual(tuple(self.game.screen.get_at(
            (ring.left, ring.centery)))[:3], main.MARBLE_LOADED_COLOR)

    def test_hovering_a_slot_reads_out_its_marble(self):
        self.game.hole_marble = None
        self.game.marbles_owned = [main.MarbleType.RUBBER_BALL]
        self.game.sync_marble_column()
        pos = self.game.marble_column.slot_center(0)
        item, source = self.game._info_target_at(pos)
        self.assertIsNotNone(item)
        self.assertEqual(source, "tray")
        self.assertEqual(item.value, main.MarbleType.RUBBER_BALL)
        # An EMPTY slot has nothing to read out.
        empty = self.game.marble_column.slot_center(5)
        self.assertEqual(self.game._info_target_at(empty), (None, None))

    def test_a_marble_pack_says_how_many_the_column_would_lose(self):
        # User request: "in any marble pack choice that would give less marbles
        # due to filling the marble column's capacity, show how many marbles the
        # player would lose."
        self.game.hole_marble = None
        self.game.marbles_owned = [main.MarbleType.VANILLA] * 12
        self.game.sync_marble_column()
        self.assertEqual(main.ui.marble_pick_loss(
            self.game, main.MarbleItem(main.MarbleType.GUM_BALL, 1)), 0)
        self.assertEqual(main.ui.marble_pick_loss(
            self.game, main.MarbleItem(main.MarbleType.GUM_BALL, 3)), 0)
        self.assertEqual(main.ui.marble_pick_loss(
            self.game, main.MarbleItem(main.MarbleType.GUM_BALL, 5)), 2)
        # Not a marble: the column has nothing to say about it.
        self.assertEqual(main.ui.marble_pick_loss(
            self.game, main.CardItem(main.Card.JOKER, 10)), 0)

        # ...and the option cell shows only its icon and name, with no
        # capacity warning text under the name.
        pack = main.roll_marble_pack(main.Rarity.EPIC)
        pack.options = [main.MarbleItem(main.MarbleType.GUM_BALL, 5)]
        self.game.open_pack = pack
        self.game.screen.fill(main.BLACK)
        main.ui.draw_pack_overlay(self.game)
        cell = main.ui.pack_option_rects(self.game)[0]
        reds = sum(1 for x in range(cell.left, cell.right)
                   for y in range(cell.top, cell.bottom)
                   if tuple(self.game.screen.get_at((x, y)))[:3]
                   == (240, 120, 120))
        self.assertEqual(reds, 0, "a capacity warning was drawn on the cell")
        self.game.open_pack = None

    def test_a_marker_pack_is_not_mistaken_for_a_shelf_pack(self):
        ball = main.roll_ball_pack()
        _group, rows = self.game._describe_item_rows(ball)
        text = " ".join(f"{label} {value}" for label, value in rows)
        self.assertIn("Ball pack", text)
        self.assertNotIn("Normal", text)   # no shelf size is claimed

class MarbleReorderTests(GameTestCase):
    """Drag a marble up or down the column: the order the marbles fall is the player's.

    User request: "make the player able to change the order that the marbles
    fall." The column is a queue (see marble.MarbleColumn), so its order IS the
    build phase's one decision: a drag picks a marble up where it stands and
    drops it wherever it is let go, and the record is reordered with it, so a
    save keeps the order the player chose.
    """

    def setUp(self):
        super().setUp()
        self.game.grid[(5, 1)] = main.Block(5, 1, scorer=main.Scorer.START)
        self.game.grid[(5, 9)] = main.Block(5, 9, scorer=main.Scorer.FINISH)
        self.game.hole_marble = main.MarbleType.EIGHT_BALL
        self.game.marbles_owned = [main.MarbleType.PING_PONG,
                                   main.MarbleType.RUBBER_BALL,
                                   main.MarbleType.VANILLA]
        self.game.sync_marble_column()
        self.column = self.game.marble_column

    def _pos(self, index):
        return self.column.slot_center(index)

    def _drag(self, start, end):
        """Press on one slot, move a slot at a time, and let go on another."""
        self.assertTrue(self.game.begin_marble_drag(self._pos(start)))
        step = 1 if end > start else -1
        for index in range(start + step, end + step, step):
            self.assertTrue(self.game.drag_marble_to(self._pos(index)))
        return self.game.end_marble_drag(self._pos(end))

    def test_dragging_the_bottom_marble_up_changes_the_order(self):
        self.assertTrue(self._drag(0, 2))

        # The marbles above it move DOWN a slot as it passes them, so the
        # bottom of the column is now the marble that was second.
        self.assertEqual(self.game.column_marbles(),
                         [main.MarbleType.PING_PONG,
                          main.MarbleType.RUBBER_BALL,
                          main.MarbleType.EIGHT_BALL,
                          main.MarbleType.VANILLA])
        self.assertEqual(self.game.hole_marble, main.MarbleType.PING_PONG)
        self.assertEqual(self.game.marbles_owned,
                         [main.MarbleType.RUBBER_BALL,
                          main.MarbleType.EIGHT_BALL,
                          main.MarbleType.VANILLA])

    def test_a_marble_dragged_to_the_bottom_is_the_next_roll(self):
        self.assertTrue(self._drag(3, 0))

        self.assertEqual(self.game.column_marbles()[0], main.MarbleType.VANILLA)
        self.assertTrue(self.game.start_roll())
        self.assertEqual(self.game.marbles[0].marble_type,
                         main.MarbleType.VANILLA)

    def test_a_reorder_creates_and_loses_nothing(self):
        before = sorted(self.game.column_marbles())

        self.assertTrue(self._drag(1, 3))
        self.assertTrue(self._drag(3, 0))

        self.assertEqual(sorted(self.game.column_marbles()), before)
        self.assertEqual(len(self.game.column_marbles()), 4)
        self.assertEqual(self.game.marble_column_free(),
                         main.MARBLE_COLUMN_CAPACITY - 4)

    def test_letting_go_outside_the_column_puts_the_marble_back(self):
        before = self.game.column_marbles()
        self.assertTrue(self.game.begin_marble_drag(self._pos(0)))
        self.assertTrue(self.game.drag_marble_to(self._pos(3)))
        self.assertNotEqual(self.game.column_marbles(), before)

        self.assertFalse(self.game.end_marble_drag((600, 400)))

        self.assertEqual(self.game.column_marbles(), before)
        self.assertIsNone(self.game.marble_drag_slot)

    def test_a_marble_cannot_be_dragged_while_it_rolls(self):
        self.assertTrue(self.game.start_roll())
        # The bottom slot is empty while the marble is in flight, and the run
        # owns the queue until the roll comes home either way.
        self.assertFalse(self.game.begin_marble_drag(self._pos(0)))
        self.assertIsNone(self.game.marble_drag_slot)

    def test_the_mouse_drag_reorders_the_column(self):
        # The real wiring: a press on a slot, the motions that drag it, and the
        # release that puts it down (see Game.handle_events).
        for kind, index in ((main.pygame.MOUSEBUTTONDOWN, 0),
                            (main.pygame.MOUSEMOTION, 1),
                            (main.pygame.MOUSEMOTION, 3),
                            (main.pygame.MOUSEBUTTONUP, 3)):
            pos = self._pos(index)
            event = mock.Mock()
            event.type = kind
            event.button = 1
            event.pos = pos
            event.mod = 0
            with mock.patch("main.pygame.mouse.get_pos", return_value=pos), \
                 mock.patch("main.pygame.event.get", return_value=[event]):
                self.game.handle_events()

        self.assertEqual(self.game.column_marbles(),
                         [main.MarbleType.PING_PONG,
                          main.MarbleType.RUBBER_BALL,
                          main.MarbleType.VANILLA,
                          main.MarbleType.EIGHT_BALL])
        self.assertIsNone(self.game.marble_drag_slot)
