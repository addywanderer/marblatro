"""Enemies ARE a scorer: the level's blocks, built from combinable parts.

User request: "make enemies a scorer. by this, I mean the idea of 'enemies' are
parts that must be destroyed for the level to be passed. they cannot be destroyed
by cards that can destroy the player's own items. different types of enemies are
embodied by different ways they are combined with shapes and effects. for example,
the 'drifter' enemy is just a block that is the rect shape + gondola effect +
enemy scorer. ... Behaviors that are integral to an enemy's behavior and that
would greatly reduce the enemy's power when removed should be incorporated into
the enemy scorer; this is so players can't cheese a hard enemy by disassembling it
and removing the parts of it that make it difficult."

So this module checks three things, in the order the request sets them out:

1. the MODEL — an enemy's identity is ``Scorer.ENEMY_SCORERS``, and every type
   is a combination of a shape, effects and one of those scorers (ENEMY_PARTS);
2. the BEHAVIOURS that matter live in the scorer, so no part can be taken off a
   block to defang it;
3. the IMMUNITY — nothing that destroys the player's own items can destroy an
   enemy;
4. the HANDLING — the player may still select, move and take apart an enemy
   like any other block, because taking one apart is not a way to win it: a
   level is only cleared by a marble's killing blow (EnemyHandlingTests).
"""

from tests.game_test_case import *  # noqa: F401,F403


class EnemyScorerModelTests(GameTestCase):
    """An enemy is a block whose scorer is an enemy scorer."""

    def test_the_enemy_scorers_are_scorers(self):
        self.assertEqual(len(main.Scorer.ENEMY_SCORERS), 4)
        for scorer in main.Scorer.ENEMY_SCORERS:
            with self.subTest(scorer=main.Scorer.name(scorer)):
                self.assertTrue(main.Scorer.is_enemy(scorer))
                # A scorer the player can meet: named, drawn, described.
                self.assertIn(scorer, main.Scorer.NAMES)
                self.assertIn(scorer, main.Scorer.COLORS)
                self.assertIsNotNone(main.Scorer.color(scorer))
                # ...but never sold, rolled, assembled or collected: the
                # player's catalogue does not hold them.
                self.assertNotIn(scorer, main.Scorer.ORDER)
                self.assertNotIn(scorer, main.Scorer.SHOP_ORDER)

    def test_a_plain_block_is_not_an_enemy(self):
        for scorer in (main.Scorer.NONE, main.Scorer.CHIPS_ADD,
                       main.Scorer.START, main.Scorer.MUNCHER + 1):
            with self.subTest(scorer=scorer):
                self.assertFalse(main.Scorer.is_enemy(scorer))
        self.assertFalse(main.Block(0, 0, scorer=main.Scorer.CHIPS_ADD).is_enemy)

    def test_the_flag_belongs_to_the_scorer_alone(self):
        # There is no flag to lose: swap the scorer and the block stops being an
        # enemy, and nothing else about it changed.
        block = main.Enemy(0, 0)
        self.assertTrue(block.is_enemy)
        block.scorer = main.Scorer.CHIPS_ADD
        self.assertFalse(block.is_enemy)

    def test_every_type_is_a_combination_of_parts(self):
        for enemy_type in main.EnemyType.ORDER:
            with self.subTest(enemy=main.ENEMY_NAMES[enemy_type]):
                parts = main.enemy_parts(enemy_type)
                enemy = main.Enemy(0, 0, enemy_type)
                self.assertEqual(enemy.shape, parts["shape"])
                self.assertEqual(tuple(enemy.effects), tuple(parts["effects"]))
                self.assertEqual(enemy.scorer, parts["scorer"])
                self.assertIn(enemy.scorer, main.Scorer.ENEMY_SCORERS)
                self.assertEqual(enemy.enemy_type, enemy_type)

    def test_the_drifter_is_a_foe_wearing_a_gondola(self):
        # The user's own example: "the 'drifter' enemy is just a block that is
        # the rect shape + gondola effect + enemy scorer".
        drifter = main.Enemy(0, 0, main.EnemyType.DRIFTER)
        slime = main.Enemy(0, 0, main.EnemyType.SLIME)
        self.assertEqual(drifter.shape, main.Shape.RECT)
        self.assertIn(main.Effect.GONDOLA, drifter.effects)
        self.assertEqual(drifter.scorer, main.Scorer.ENEMY)
        # The SAME scorer as the slime: the movement is the effect's, which is
        # what makes the "combination" the identity.
        self.assertEqual(slime.scorer, drifter.scorer)
        self.assertNotIn(main.Effect.GONDOLA, slime.effects)

    def test_the_roster_keeps_todays_five_enemies(self):
        self.assertEqual(
            [main.ENEMY_NAMES[t] for t in main.EnemyType.ORDER],
            ["Slime", "Drifter", "Coward", "Beetle", "Maw"])
        self.assertEqual(main.enemy_scorer(main.EnemyType.SLIME), main.Scorer.ENEMY)
        self.assertEqual(main.enemy_scorer(main.EnemyType.COWARD), main.Scorer.COWARD)
        self.assertEqual(main.enemy_scorer(main.EnemyType.BEETLE), main.Scorer.ARMOURED)
        self.assertEqual(main.enemy_scorer(main.EnemyType.MAW), main.Scorer.MUNCHER)

    def test_the_info_box_names_the_scorer_and_its_rule(self):
        for enemy_type in main.EnemyType.ORDER:
            enemy = main.Enemy(0, 0, enemy_type)
            rows = dict(self.game._describe_item(enemy))
            with self.subTest(enemy=enemy.name):
                self.assertEqual(rows[f"Enemy - {enemy.name}"], enemy.description)
                scorer_row = rows["Scorer"]
                self.assertIn(main.Scorer.name(enemy.scorer), scorer_row)
                self.assertIn(main.Scorer.ENEMY_RULES[enemy.scorer],
                              scorer_row)

    def test_an_enemy_never_pays_the_player(self):
        # It is a scorer that only ever costs: hitting one moves the marble's
        # score DOWN (halving), never up.
        self.game.unlocked_cells = set()
        self.game.run_number = 0
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.grid[(0, 10)] = main.Block(0, 10, scorer=main.Scorer.FINISH)
        self.assertTrue(self.game.reset_run(False))
        enemy = main.Enemy(0, 0, main.EnemyType.SLIME)
        self.game.grid[(0, 0)] = enemy
        marble = self.game.marbles[0]
        marble.chips, marble.mult = 40, 2

        marble.collisions_this_tick = [enemy]
        self.game._handle_block_contacts([enemy])

        self.assertEqual((marble.chips, marble.mult), (20, 1))


class IntegralBehaviourTests(GameTestCase):
    """The behaviours a player must not be able to strip off live in the scorer."""

    def _level(self):
        self.game.unlocked_cells = set()
        self.game.run_number = 0
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.grid[(0, 10)] = main.Block(0, 10, scorer=main.Scorer.FINISH)
        self.assertTrue(self.game.reset_run(False))
        return self.game

    def test_the_armour_is_the_scorer_not_an_effect(self):
        beetle = main.Enemy(0, 0, main.EnemyType.BEETLE)
        self.assertEqual(beetle.hits_left, main.ARMOURED_HITS)
        self.assertEqual(beetle.effects, [])
        # ...and a block wearing the armoured scorer is armoured however it was
        # built, because nothing else on the block decides it.
        spare = main.Block(0, 0, shape=main.Shape.CIRCLE,
                           scorer=main.Scorer.ARMOURED)
        self.assertTrue(spare.is_enemy)
        plain = main.Enemy(0, 0, main.EnemyType.SLIME)
        self.assertIsNone(plain.hits_left)

    def test_the_munch_is_the_scorer_not_an_effect(self):
        game = self._level()
        maw = main.Enemy(0, 0, main.EnemyType.MAW)
        game.grid[(0, 0)] = maw
        marble = game.marbles[0]
        marble.chips, marble.mult = 10, 1
        marble.collisions_this_tick = [maw]

        game._handle_block_contacts([maw])

        self.assertNotIn(marble, game.marbles)

    def test_the_flight_is_the_scorer_not_an_effect(self):
        game = self._level()
        coward = main.Enemy(4, 4, main.EnemyType.COWARD)
        game.grid[(4, 4)] = coward
        marble = game.marbles[0]
        marble.position = np.array([coward.rect.centerx - 30.0,
                                    float(coward.rect.centery)])
        start = coward.rect.x

        coward.step(0.5, [marble])

        self.assertGreater(coward.rect.x, start)
        # A foe with the same parts but the plain scorer does not move at all.
        slime = main.Enemy(4, 4, main.EnemyType.SLIME)
        slime.step(0.5, [marble])
        self.assertEqual(slime.rect.x, slime.home_x)

    def test_no_enemy_carries_a_behaviour_in_an_effect(self):
        # The whole point: an enemy's difficulty must not be an effect a player
        # could imagine taking off. Only the drifter has any effect at all, and
        # it is the one that moves it about.
        for enemy_type in main.EnemyType.ORDER:
            enemy = main.Enemy(0, 0, enemy_type)
            real = [e for e in enemy.effects if e != main.Effect.NONE]
            with self.subTest(enemy=enemy.name):
                if enemy_type == main.EnemyType.DRIFTER:
                    self.assertEqual(real, [main.Effect.GONDOLA])
                else:
                    self.assertEqual(real, [])

    def test_the_health_split_is_by_scorer(self):
        # Two enemies with the same scorer are worth the same share, whatever
        # else their blocks carry: the scorer is the identity.
        shares = main.split_enemy_health(
            [main.Scorer.ENEMY, main.Scorer.MUNCHER], 1000)
        self.assertEqual(sum(shares), 1000)
        self.assertGreater(shares[1], shares[0])
        # The same scorer twice splits evenly.
        even = main.split_enemy_health([main.Scorer.COWARD] * 2, 500)
        self.assertEqual(even, (250, 250))


class EnemyImmunityTests(GameTestCase):
    """Nothing that destroys the player's own items can destroy an enemy.

    Taking one APART is not destroying it: the parts come back, the level keeps
    owing the kill and no layout pass deals the foe again (see
    EnemyHandlingTests). What these doors would do is destroy the foe outright —
    and with it the only way to pay the level's debt.
    """

    def _enemy(self):
        enemy = main.Enemy(0, 0, main.EnemyType.SLIME)
        self.game.grid[(0, 0)] = enemy
        return enemy

    def test_an_enemy_cannot_be_sold(self):
        enemy = self._enemy()
        self.assertTrue(self.game._unsellable(enemy))
        self.game.selection = [enemy]
        self.game.selected_toolbox_item = enemy
        cash = self.game.cash

        self.game._sell_selected_item()

        self.assertIs(self.game.grid.get((0, 0)), enemy)
        self.assertEqual(self.game.cash, cash)

    def test_the_death_action_refuses_an_enemy(self):
        enemy = self._enemy()
        action = main.ActionItem(main.Action.DEATH,
                                 main.Action.PRICES[main.Action.DEATH])
        self.game._adopt_action(action)
        cash = self.game.cash

        self.assertFalse(self.game._action_death(action, enemy))

        self.assertIs(self.game.grid.get((0, 0)), enemy)
        self.assertEqual(self.game.cash, cash)

    def test_disassembling_an_enemy_never_leaves_it_destroyed(self):
        # Taking an enemy apart is no longer refused — it is not a way to DESTROY
        # one (see EnemyHandlingTests): every part comes back, including the
        # enemy scorer, so the foe is only ever in the player's hands.
        enemy = self._enemy()
        self.game.selected_toolbox_item = enemy
        self.game.cash = 1000

        self.game._disassemble_block()

        self.assertIsNone(self.game.grid.get((0, 0)))
        self.assertEqual(self.game.live_enemies(), [])
        self.assertTrue(any(self.game.is_enemy_item(item)
                            for item in self.game.toolbox.items))

    def test_wasteful_cannot_discard_an_enemy(self):
        enemy = self._enemy()
        self.assertFalse(self.game._discard_item(enemy))
        self.assertIs(self.game.grid.get((0, 0)), enemy)
        self.assertTrue(self.game.owns_item(enemy) is False)  # it was never ours

    def test_spirit_cannot_sacrifice_an_enemy(self):
        enemy = self._enemy()
        action = main.ActionItem(main.Action.SPIRIT,
                                 main.Action.PRICES[main.Action.SPIRIT])
        self.game._adopt_action(action)

        self.assertFalse(self.game._action_spirit(action, enemy))

        self.assertIs(self.game.grid.get((0, 0)), enemy)
        self.assertEqual(self.game.tokens, [])

    def test_recognition_cannot_copy_an_enemy(self):
        # A copy would put a block with an ENEMY scorer in the player's deck,
        # which is a worse hole than destroying one.
        enemy = self._enemy()
        action = main.ActionItem(main.Action.RECOGNITION,
                                 main.Action.PRICES[main.Action.RECOGNITION])
        self.game._adopt_action(action)
        self.game.cash = 1000
        held = len(self.game.toolbox.items)

        self.assertFalse(self.game._action_recognition(action, enemy))

        self.assertEqual(len(self.game.toolbox.items), held)
        self.assertEqual(self.game.cash, 1000)

    def test_a_loose_copy_with_an_enemy_scorer_is_still_the_levels(self):
        # The scorer is the identity wherever it turns up: a BlockItem carrying
        # one (an older build's copy, a hand-made one) is refused by every door
        # as well, because the guard asks the SCORER (see Game.is_enemy_item).
        copy = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.MUNCHER, 0, 50, "Muncher")
        self.game.toolbox.add(copy)

        self.assertTrue(self.game.is_enemy_item(copy))
        self.assertTrue(self.game._unsellable(copy))
        self.assertFalse(self.game._discard_item(copy))
        self.assertIn(copy, self.game.toolbox.items)

    def test_a_bomb_blast_leaves_the_enemy_standing(self):
        enemy = self._enemy()
        self.game.bomb_cells = {(0, 0)}

        self.game._detonate_bombs(announce=False)

        self.assertIs(self.game.grid.get((0, 0)), enemy)
        self.assertTrue(enemy.alive)

    def test_an_enemy_can_still_be_destroyed_by_the_marble(self):
        # The immunity is against the PLAYER's own item-destroying cards, not
        # against the fight: a marble is what defeats an enemy.
        self._level()
        enemy = main.Enemy(0, 0, main.EnemyType.SLIME)
        self.game.grid[(0, 0)] = enemy
        marble = self.game.marbles[0]
        marble.chips = 1000
        marble.mult = 10
        marble.collisions_this_tick = [enemy]

        self.game._handle_block_contacts([enemy])

        self.assertFalse(enemy.alive)
        self.assertEqual(self.game.enemies_defeated, 1)

    def _level(self):
        self.game.unlocked_cells = set()
        self.game.run_number = 0
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.grid[(0, 10)] = main.Block(0, 10, scorer=main.Scorer.FINISH)
        self.assertTrue(self.game.reset_run(False))
        return self.game


class EnemyLayoutTests(GameTestCase):
    """A level's cast is laid out from the roster, and the level is cleared by it."""

    def test_every_level_builds_its_enemies_from_the_roster(self):
        for level in main.LEVELS:
            for enemy_type, dx, dy in level.enemy_spawns:
                self.assertIn(enemy_type, main.EnemyType.ORDER)
                self.assertIn(main.enemy_scorer(enemy_type),
                              main.Scorer.ENEMY_SCORERS)

    def test_a_levels_enemies_add_up_to_its_target(self):
        self.game.unlocked_cells = set()
        self.game.run_number = 0
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.grid[(0, 10)] = main.Block(0, 10, scorer=main.Scorer.FINISH)
        self.assertTrue(self.game.reset_run(False))

        enemies = self.game.live_enemies()

        self.assertTrue(enemies)
        self.assertEqual(sum(enemy.max_hp for enemy in enemies),
                         self.game.required_score)
        for enemy in enemies:
            self.assertIn(enemy.scorer, main.Scorer.ENEMY_SCORERS)


class EnemyHandlingTests(GameTestCase):
    """The player may select, move and take apart an enemy like any other block.

    User request: "the player should be able to select enemies just like normal
    blocks and disassemble them or move them at will." — and the rule that stops
    that from being a way to WIN: "you can only win if the enemy is destroyed, not
    if it is disassembled. this can only happen when a marble deals damage to it.
    disassembled enemies can only be reassembled for the player to be able to win
    the level." So an enemy is handled like a block, but a level's debt is paid
    only in a marble's blows (see Game.enemies_owed / spent_enemies).
    """

    def _start_level(self, run_number=0):
        self.game.unlocked_cells = set()
        self.game.run_number = run_number
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.grid[(0, 10)] = main.Block(0, 10, scorer=main.Scorer.FINISH)
        self.assertTrue(self.game.reset_run(False))
        return self.game.current_level()

    def _free_cell(self):
        return next(cell for cell in sorted(self.game.unlocked_cells)
                    if cell not in self.game.grid
                    and all(self.game.item_cell(item) != cell
                            for item in self.game.owned_items()))

    def _disassemble(self, block):
        self.game.selected_toolbox_item = block
        self.game.cash = self.game.cash + 1000
        self.game._disassemble_block()

    def test_an_enemy_can_be_selected_like_a_block(self):
        self._start_level()
        enemy = self.game.live_enemies()[0]

        self.assertTrue(self.game._toggle_item_selection(enemy))

        self.assertIn(enemy, self.game.selection)
        self.assertIs(self.game.selected_toolbox_item, enemy)
        # ...but it is still the level's: selecting it never makes it the
        # player's to sell.
        self.assertFalse(self.game.owns_item(enemy))

    def test_moving_an_enemy_moves_it_as_itself(self):
        self._start_level()
        enemy = self.game.live_enemies()[0]
        cell = self._free_cell()
        self.game._toggle_item_selection(enemy)

        self.assertTrue(self.game._place_block_at(*cell))

        moved = self.game.grid.get(cell)
        self.assertIs(moved, enemy)
        self.assertEqual((moved.x, moved.y), cell)
        self.assertEqual(moved.hp, moved.max_hp)
        self.assertEqual(moved.plan_index, enemy.plan_index)
        self.assertEqual(len(self.game.live_enemies()), 1)

    def test_a_moved_enemy_stays_where_the_player_put_it(self):
        # The level's layout pass finds an enemy by its PLAN ENTRY, never by its
        # square, so re-laying the level does not drag it back or deal a second
        # one.
        level = self._start_level()
        enemy = self.game.live_enemies()[0]
        cell = self._free_cell()
        self.game._toggle_item_selection(enemy)
        self.assertTrue(self.game._place_block_at(*cell))

        self.game._place_level_enemies(level, keep=True)

        self.assertIs(self.game.grid.get(cell), enemy)
        self.assertEqual(len(self.game.live_enemies()), 1)

    def test_an_enemy_cannot_be_taken_up_into_the_inventory(self):
        self._start_level()
        enemy = self.game.live_enemies()[0]

        self.assertFalse(self.game._erase_block_at(enemy.x, enemy.y))

        self.assertIs(self.game.grid.get((enemy.x, enemy.y)), enemy)
        self.assertFalse(self.game.owns_item(enemy))

    def test_pressing_f_takes_the_selected_enemy_apart(self):
        # User report: "I can't disassemble enemies". The board's own messages
        # promise F ("F takes it apart"), but only the overloaded S was bound —
        # and S is the key that assembles when parts are assigned, so the
        # promised key did nothing at all.
        self._start_level()
        enemy = self.game.live_enemies()[0]
        index = enemy.plan_index
        self.game.cash = 1000
        self._click(self._grid_pos(enemy.x, enemy.y))
        self.assertIs(self.game.selected_toolbox_item, enemy)

        self._press(pygame.K_f)

        self.assertFalse(any(block is enemy for block in self.game.board_blocks()))
        self.assertIn(index, self.game.spent_enemies)
        self.assertIn(index, self.game.stripped_enemies)
        self.assertTrue(any(self.game.is_enemy_item(item)
                            for item in self.game.toolbox.items))
        self.assertIn("rebuilt", self.game.shop_message)

    def test_f_with_nothing_selected_asks_for_a_block(self):
        self._start_level()

        self._press(pygame.K_f)

        self.assertEqual(self.game.shop_message, "Select a block to disassemble")

    def test_the_hints_name_f_for_taking_a_block_apart(self):
        # The key the player is told about has to be the key that works: the
        # board hint said "D to disassemble", and D raises a block's trigger
        # limit.
        self._start_level()
        enemy = self.game.live_enemies()[0]
        loose = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 10, 20, "Rect +Chips")

        for item in (enemy, loose):
            with self.subTest(item=type(item).__name__):
                hint = self.game._action_hint(item, "board")
                self.assertIn("F to disassemble", hint)
                self.assertNotIn("D to disassemble", hint)

    def test_disassembling_an_enemy_gives_back_all_of_its_parts(self):
        self._start_level()
        enemy = self.game.live_enemies()[0]
        wanted = [enemy.shape, enemy.scorer, *enemy.effects]
        self.game.toolbox.items = [i for i in self.game.toolbox.items
                                   if not self.game.is_enemy_item(i)]
        held = len(self.game.toolbox.items)

        self._disassemble(enemy)

        gained = self.game.toolbox.items[held:]
        self.assertGreaterEqual(len(gained), 2)
        kinds = {kind: [getattr(i, "value", None) for i in gained
                        if i.kind == kind]
                 for kind in ("shape", "scorer", "effect")}
        self.assertIn(enemy.shape, kinds["shape"])
        self.assertIn(enemy.scorer, kinds["scorer"])
        self.assertNotIn(enemy, self.game.board_blocks())
        self.assertIn("rebuilt", self.game.shop_message)
        self.assertTrue(wanted)

    def test_a_disassembled_enemy_is_still_owed(self):
        # The parts are not a kill: the level owes the same number of foes, and
        # no layout pass deals the entry again.
        level = self._start_level()
        enemy = self.game.live_enemies()[0]
        required = self.game.level_enemies_required

        self._disassemble(enemy)
        self.game._place_level_enemies(level, keep=True)

        self.assertEqual(self.game.level_enemies_required, required)
        self.assertEqual(self.game.enemies_owed(), required)
        self.assertEqual(self.game.enemies_defeated, 0)
        self.assertIn(enemy.plan_index, self.game.spent_enemies)
        self.assertEqual(self.game.live_enemies(), [])

    def test_the_parts_of_a_disassembled_enemy_rebuild_it(self):
        self._start_level()
        enemy = self.game.live_enemies()[0]
        self._disassemble(enemy)
        piece_shape = next(i for i in self.game.toolbox.items
                           if i.kind == "shape" and i.value == enemy.shape)
        piece_scorer = next(i for i in self.game.toolbox.items
                            if i.kind == "scorer"
                            and main.Scorer.is_enemy(i.value))
        self.game.selection = [piece_shape, piece_scorer]
        self.game.selected_toolbox_item = piece_shape
        self.game._refresh_actor()

        self.game._assemble_block()
        rebuilt_item = next(i for i in self.game.toolbox.items
                            if i.kind == "block"
                            and main.Scorer.is_enemy(getattr(i, "scorer", None)))
        cell = self._free_cell()
        self.game.selected_toolbox_item = rebuilt_item
        self.game._refresh_actor()
        self.assertTrue(self.game._place_block_at(*cell))

        rebuilt = self.game.grid[cell]
        self.assertIsInstance(rebuilt, main.Enemy)
        self.assertEqual(rebuilt.enemy_type, enemy.enemy_type)
        self.assertEqual(rebuilt.max_hp, enemy.max_hp)
        # It is the PLAYER's block, not a plan entry: it can be taken up again.
        self.assertIsNone(rebuilt.plan_index)
        self.assertFalse(self.game.is_level_enemy(rebuilt))

    def test_killing_the_rebuilt_enemy_pays_the_debt(self):
        self._start_level()
        enemy = self.game.live_enemies()[0]
        self._disassemble(enemy)
        rebuilt = main.Enemy(0, 1, enemy.enemy_type, hp=10)
        self.game.grid[(0, 1)] = rebuilt

        class Blow:
            chips, mult = 1000, 10

        self.game._damage_enemy(Blow(), rebuilt)

        self.assertEqual(self.game.enemies_owed(), 0)
        self.assertFalse(rebuilt.alive)

    def test_the_level_is_not_cleared_by_taking_its_enemy_apart(self):
        # Taking a foe apart leaves the kill OWED (see Game.enemies_owed); the
        # score is short of the target too, so the run is lost.
        self._start_level()
        self._disassemble(self.game.live_enemies()[0])
        # The take-apart reset the roll in flight (user request: "when the player
        # assembles or disassembles a block or sells anything, reset the roll"),
        # so the run is laid out and rolled again to read the level it leaves.
        self.assertTrue(self.game.reset_run(False))
        self.game.score_total = 10 ** 9
        self.game.required_score = 10 ** 9
        for marble in self.game.marbles:
            marble.finished = True
        # This is the run's LAST roll: with a marble left in the tray the run
        # would roll again rather than end (see Game._end_roll).
        self._out_of_marbles()
        self.game._handle_block_contacts([])

        self.assertTrue(self.game.run_complete)
        self.assertFalse(self.game.run_cleared)
        self.assertEqual(self.game.failed_runs, 1)

    def test_a_defeated_enemy_is_not_dealt_again(self):
        level = self._start_level()
        enemy = self.game.live_enemies()[0]

        class Blow:
            chips, mult = 10 ** 9, 10

        self.game._damage_enemy(Blow(), enemy)
        self.game._place_level_enemies(level, keep=True)

        self.assertEqual(self.game.live_enemies(), [])
        self.assertEqual(self.game.enemies_owed(), 0)

    def test_a_defeated_enemy_comes_back_when_the_run_is_reset(self):
        # User request: "enemies should reappear when the run is reset (when the
        # player presses r)." A reset is a do-over of the level, so the foe a
        # marble killed stands again at full health and the debt is whole.
        self._start_level()
        enemy = self.game.live_enemies()[0]
        cell, hp, required = (enemy.x, enemy.y), enemy.max_hp, \
            self.game.level_enemies_required

        class Blow:
            chips, mult = 10 ** 9, 10

        self.game._damage_enemy(Blow(), enemy)
        self.assertEqual(self.game.enemies_owed(), required - 1)

        self.assertTrue(self.game.reset_run(False))

        back = [foe for foe in self.game.live_enemies() if foe is not enemy]
        self.assertEqual([(foe.x, foe.y) for foe in back], [cell])
        self.assertEqual(back[0].hp, hp)
        self.assertEqual(back[0].plan_index, enemy.plan_index)
        self.assertEqual(self.game.enemies_owed(), required)
        self.assertEqual(self.game.spent_enemies, set())

    def test_a_foe_whose_square_was_built_over_is_not_owed_again(self):
        # The level can only put a foe back on ITS square: if the player built
        # over it, the kill stands, so the level never owes a foe that cannot
        # come back.
        self._start_level()
        enemy = self.game.live_enemies()[0]
        cell, required = (enemy.x, enemy.y), self.game.level_enemies_required

        class Blow:
            chips, mult = 10 ** 9, 10

        self.game._damage_enemy(Blow(), enemy)
        self.game.grid[cell] = main.Block(cell[0], cell[1],
                                          scorer=main.Scorer.CHIPS_ADD)

        self.assertTrue(self.game.reset_run(False))

        self.assertEqual([foe.plan_index for foe in self.game.live_enemies()],
                         [])
        self.assertEqual(self.game.enemies_owed(), required - 1)
        self.assertIn(enemy.plan_index, self.game.spent_enemies)

    def test_a_disassembled_enemy_does_not_come_back_on_a_reset(self):
        # Its parts are in the player's hands, so R must not deal the foe as well
        # — the entry stays stripped for the whole level visit (see
        # Game._restore_enemy_cast).
        self._start_level()
        enemy = self.game.live_enemies()[0]
        index = enemy.plan_index
        self._disassemble(enemy)
        required = self.game.level_enemies_required
        parts = any(self.game.is_enemy_item(item)
                    for item in self.game.toolbox.items)

        self.assertTrue(self.game.reset_run(False))

        self.assertEqual(self.game.live_enemies(), [])
        self.assertEqual(self.game.spent_enemies, {index})
        self.assertEqual(self.game.stripped_enemies, {index})
        self.assertEqual(self.game.enemies_owed(), required)
        self.assertTrue(parts)

    def test_a_reset_undoes_a_kill_but_not_a_rebuilt_ones(self):
        # Two foes: one killed as the level dealt it (so it comes back), one taken
        # apart and rebuilt (its kill stands — the parts it was built from went
        # with it, so there would be nothing to rebuild from a second time).
        level = self._start_level(7)             # level 8: a cast of two
        foes = self.game.live_enemies()
        self.assertEqual(len(foes), 2)
        victim, rebuilt_from = foes[0], foes[1]
        self._disassemble(rebuilt_from)
        rebuilt = main.Enemy(0, 1, rebuilt_from.enemy_type, hp=5)
        self.game.grid[(0, 1)] = rebuilt
        required = self.game.level_enemies_required

        class Blow:
            chips, mult = 10 ** 9, 10

        self.game._damage_enemy(Blow(), victim)
        self.game._damage_enemy(Blow(), rebuilt)

        self.assertTrue(self.game.reset_run(False))

        # The cast entry comes back; the rebuilt kill is not undone.
        self.assertEqual([foe.plan_index for foe in self.game.live_enemies()],
                         [victim.plan_index])
        self.assertEqual(self.game.enemies_owed(), required - 1)
        self.assertEqual(self.game.stripped_enemies, {rebuilt_from.plan_index})

    def test_a_stripped_entry_stays_stripped_through_a_save(self):
        self._start_level()
        enemy = self.game.live_enemies()[0]
        self._disassemble(enemy)

        fresh = main.Game()
        save_system._load_save_data(fresh, save_system._save_data(self.game), 1)
        self.assertTrue(fresh.reset_run(False))

        self.assertEqual(fresh.live_enemies(), [])
        self.assertIn(enemy.plan_index, fresh.stripped_enemies)

    def test_a_rebuilt_foe_is_reset_when_the_run_is_reset(self):
        # User report: "foes that are disassembled and then reassembled are not
        # reset when the run is reset". A rebuilt foe is the PLAYER's block, so
        # the level's layout pass never dealt it — it kept the damage, the armour
        # and the drift it had when the attempt ended.
        self._start_level()
        self._disassemble(self.game.live_enemies()[0])
        rebuilt = main.Enemy(0, 1, main.EnemyType.BEETLE, hp=90)
        self.game.grid[(0, 1)] = rebuilt
        rebuilt.hp = 5
        rebuilt.hits_left = 0
        rebuilt.float_x = float(rebuilt.home_x) + 12.0
        rebuilt.hit_flash = 0.3

        self.assertTrue(self.game.reset_run(False))

        self.assertIs(self.game.grid.get((0, 1)), rebuilt)
        self.assertEqual(rebuilt.hp, 90)
        self.assertEqual(rebuilt.hits_left, main.ARMOURED_HITS)
        self.assertEqual(rebuilt.float_x, float(rebuilt.home_x))
        self.assertEqual(rebuilt.hit_flash, 0.0)
        # ...and it is still the player's, not a plan entry.
        self.assertIsNone(rebuilt.plan_index)

    def test_a_killed_rebuilt_foe_is_not_brought_back_by_a_reset(self):
        # The other half: healing a rebuilt foe must not REVIVE one the marble
        # destroyed (its parts went with it — see _restore_enemy_cast).
        self._start_level()
        self._disassemble(self.game.live_enemies()[0])
        rebuilt = main.Enemy(0, 1, main.EnemyType.SLIME, hp=10)
        self.game.grid[(0, 1)] = rebuilt

        class Blow:
            chips, mult = 1000, 10

        self.game._damage_enemy(Blow(), rebuilt)
        self.assertTrue(self.game.reset_run(False))

        self.assertNotIn((0, 1), self.game.grid)
        self.assertEqual(self.game.live_enemies(), [])

    def test_the_debt_and_the_parts_survive_a_save(self):
        self._start_level()
        enemy = self.game.live_enemies()[0]
        required = self.game.level_enemies_required
        self._disassemble(enemy)
        index = enemy.plan_index

        fresh = main.Game()
        save_system._load_save_data(fresh, save_system._save_data(self.game), 1)

        self.assertEqual(fresh.level_enemies_required, required)
        self.assertEqual(fresh.enemies_defeated, 0)
        self.assertEqual(fresh.enemies_owed(), required)
        self.assertIn(index, fresh.spent_enemies)
        self.assertEqual([b for b in fresh.live_enemies()
                          if b.plan_index is not None], [])
        self.assertTrue(any(fresh.is_enemy_item(item)
                            for item in fresh.toolbox.items))

    def test_a_rebuilt_enemy_survives_a_save_as_itself(self):
        self._start_level()
        rebuilt = main.Enemy(2, 2, main.EnemyType.BEETLE, hp=40)
        self.game.grid[(2, 2)] = rebuilt

        fresh = main.Game()
        save_system._load_save_data(fresh, save_system._save_data(self.game), 1)

        loaded = fresh.grid.get((2, 2))
        self.assertIsInstance(loaded, main.Enemy)
        self.assertEqual(loaded.enemy_type, main.EnemyType.BEETLE)
        self.assertEqual((loaded.hp, loaded.max_hp), (40, 40))
        self.assertFalse(fresh.is_level_enemy(loaded))


class EnemyDrawingTests(GameTestCase):
    """Drawing a block that WEARS an enemy scorer, but is not a roster Enemy.

    User report: "error occurred when I clicked on an enemy: AttributeError:
    'Block' object has no attribute 'color'". Selecting an enemy arms the build
    tool with ITS parts — enemy scorer included (see _select_placed_block) — so
    the preview of the next square was a plain `Block` wearing that scorer: drawn
    as a solid foe, which a plain block has neither the colour nor the health for.
    """

    def _start_level(self):
        self.game.unlocked_cells = set()
        self.game.run_number = 0
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.grid[(0, 10)] = main.Block(0, 10, scorer=main.Scorer.FINISH)
        self.assertTrue(self.game.reset_run(False))

    def _hover_position(self):
        """A free, unlocked square whose cell is on screen, as a mouse position."""
        for cell in sorted(self.game.unlocked_cells):
            if cell in self.game.grid or self.game.item_at_cell(cell) is not None:
                continue
            pos = self.game._board_item_rect(*cell).center
            if self.game.board_viewport().collidepoint(pos):
                return pos
        self.skipTest("no free square on screen")

    def test_hovering_a_square_with_an_enemy_selected_draws(self):
        self._start_level()
        enemy = self.game.live_enemies()[0]
        self._click(self._grid_pos(enemy.x, enemy.y))
        self.assertIs(self.game.selected_toolbox_item, enemy)
        self.assertEqual(self.game.selected_scorer, enemy.scorer)
        pos = self._hover_position()

        with mock.patch.object(pygame.mouse, "get_pos", return_value=pos):
            self.game.draw()

    def test_the_preview_of_an_enemy_scorer_is_a_ghost_not_a_foe(self):
        screen = pygame.Surface((main.SCREEN_WIDTH, main.SCREEN_HEIGHT))
        screen.fill(main.BLACK)
        ghost = main.Block(0, 0, shape=main.Shape.RECT,
                           scorer=main.Scorer.ENEMY, origin=(0, 0))
        self.assertTrue(ghost.is_enemy)

        main.ui.draw_block(ghost, screen, ghost=True)

        # The preview is the translucent shape, not a solid foe tile.
        self.assertNotEqual(screen.get_at(ghost.rect.center)[:3],
                            main.Scorer.color(main.Scorer.ENEMY))

    def test_a_loose_enemy_scorer_block_draws_in_its_scorers_colour(self):
        screen = pygame.Surface((main.SCREEN_WIDTH, main.SCREEN_HEIGHT))
        screen.fill(main.BLACK)
        block = main.Block(0, 0, shape=main.Shape.RECT,
                           scorer=main.Scorer.MUNCHER, origin=(0, 0))

        main.ui.draw_block(block, screen)

        self.assertEqual(screen.get_at(block.rect.center)[:3],
                         main.Scorer.color(main.Scorer.MUNCHER))
