"""Blocks: shapes, effects, triggers, portals, keys and locks.

Split out of the old tests/test_run_scoring.py; the shared Game, helpers and
imports live in tests/game_test_case.py.
"""

from tests.game_test_case import *  # noqa: F401,F403


class BlocksTests(GameTestCase):
    """Blocks: shapes, effects, triggers, portals, keys and locks."""


    def test_slope_effect_adds_mult_on_contact(self):
        block = main.Block(0, 0, shape=main.Shape.SLOPE, scorer=main.Scorer.MULT_ADD)
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        self.game.run_active = True

        self.game._handle_block_contacts([block])

        self.assertEqual(self.game.score_mult, 5)
        self.assertEqual(self.game.score_chips, 0)


    def test_scoring_block_triggers_only_once_per_run(self):
        block = main.Block(0, 0, scorer=main.Scorer.CHIPS_ADD)
        marble = self._add_marble()
        self.game.run_active = True

        # First touch (block is new this tick) -> triggers once.
        marble.collisions_last_tick = []
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertEqual(self.game.score_chips, 30)
        self.assertEqual(block.triggers_left, 0)

        # Still touching (block in both last and this tick) -> no retrigger.
        marble.collisions_last_tick = [block]
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertEqual(self.game.score_chips, 30)

        # Marble releases, then re-touches: the block is exhausted for the run,
        # so it does NOT score again.
        marble.collisions_last_tick = []
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertEqual(self.game.score_chips, 30)


    def test_none_shape_block_scores_when_marble_passes_through_cell(self):
        block = main.Block(5, 8, shape=main.Shape.NONE, scorer=main.Scorer.CHIPS_ADD)
        self.game.grid[(5, 8)] = block
        marble = self._add_marble((block.rect.centerx, block.rect.centery))
        self.game.run_active = True

        # Entering the cell triggers the scorer once.
        marble.physics.update(marble, main.DT, list(self.game.grid.values()))
        self.game._handle_block_contacts(list(self.game.grid.values()))
        self.assertEqual(self.game.score_chips, 30)

        # Still inside the cell: no retrigger.
        marble.physics.update(marble, main.DT, list(self.game.grid.values()))
        self.game._handle_block_contacts(list(self.game.grid.values()))
        self.assertEqual(self.game.score_chips, 30)


    def test_fast_marble_scores_on_none_shape_field(self):
        # A 3000px/s marble crosses the whole 40px field cell within one frame;
        # path sampling must register the contact so the scorer still fires.
        block = main.Block(5, 7, shape=main.Shape.NONE, effect=main.Effect.NONE,
                           scorer=main.Scorer.CHIPS_ADD, scorer_amount=10)
        self.game.grid[(5, 7)] = block
        marble = self._add_marble((block.rect.centerx, block.rect.top - 5))
        marble.velocity = np.array([0.0, 3000.0])
        self.game.run_active = True

        marble.physics.update(marble, main.DT, list(self.game.grid.values()))
        self.game._handle_block_contacts(list(self.game.grid.values()))

        self.assertEqual(self.game.score_chips, 10)  # no longer phases through
        self.assertEqual(block.triggers_left, 0)


    def test_none_shape_block_does_not_score_outside_cell(self):
        block = main.Block(5, 8, shape=main.Shape.NONE, scorer=main.Scorer.CHIPS_ADD)
        self.game.grid[(5, 8)] = block
        marble = self._add_marble((block.rect.centerx, block.rect.top - 40))
        self.game.run_active = True

        marble.physics.update(marble, main.DT, list(self.game.grid.values()))
        self.game._handle_block_contacts(list(self.game.grid.values()))

        self.assertEqual(self.game.score_chips, 0)


    def test_none_shape_block_does_not_retrigger_after_leaving_cell(self):
        block = main.Block(5, 8, shape=main.Shape.NONE, scorer=main.Scorer.CHIPS_ADD)
        self.game.grid[(5, 8)] = block
        marble = self._add_marble((block.rect.centerx, block.rect.centery))
        self.game.run_active = True
        marble.physics.update(marble, main.DT, list(self.game.grid.values()))
        self.game._handle_block_contacts(list(self.game.grid.values()))
        self.assertEqual(self.game.score_chips, 30)

        # Move fast leftward out of the cell, then back in: the block is already
        # exhausted for this run, so it does not score again.
        marble.position = np.array([block.rect.right + 60.0, block.rect.centery], dtype=float)
        marble.velocity = np.array([-600.0, 0.0])
        for _ in range(20):
            marble.physics.update(marble, main.DT, list(self.game.grid.values()))
            self.game._handle_block_contacts(list(self.game.grid.values()))

        self.assertEqual(self.game.score_chips, 30)


    def test_trigger_limit_resets_each_run(self):
        block = main.Block(0, 0, scorer=main.Scorer.CHIPS_ADD)
        self.game.grid[(0, 0)] = block
        self.game.grid[(1, 1)] = main.Block(1, 1, scorer=main.Scorer.START)
        self.assertTrue(self.game.reset_run())
        block.triggers_left = 0  # used up during a run

        self.assertTrue(self.game.reset_run())

        self.assertEqual(block.triggers_left, block.trigger_limit)


    def test_moving_broken_fragile_block_restores_original_shape(self):
        # A fragile block that shattered (shape -> NONE) keeps its original
        # shape in _fragile_shape; selecting and moving it must come back as
        # that shape, not a permanent Shape.NONE.
        block = main.Block(2, 3, shape=main.Shape.RECT, effect=main.Effect.FRAGILE,
                           scorer=main.Scorer.NONE)
        block.shape = main.Shape.NONE  # shattered during a run
        block._fragile_shape = main.Shape.RECT
        self.game.grid[(2, 3)] = block

        # Selecting the broken block equips its original shape for moving.
        self._click(self._grid_pos(2, 3))
        self.assertEqual(self.game.selected_shape, main.Shape.RECT)

        # Move it to a new cell.
        self._click(self._grid_pos(4, 4))

        moved = self.game.grid.get((4, 4))
        self.assertIsNotNone(moved)
        self.assertEqual(moved.shape, main.Shape.RECT)  # not NONE
        self.assertIsNone(moved._fragile_shape)  # unbroken, ready to shatter again
        self.assertNotIn((2, 3), self.game.grid)  # original cell emptied


    def test_block_borders_can_be_toggled_off(self):
        # BLOCK_BORDERS_ON controls the 3px outline (WHITE normally, RED once a
        # block is triggered). Off means no border is drawn at all, and an
        # exhausted block shows its used state by turning its INTERIOR red
        # instead of a red border.
        block = main.Block(0, 0, scorer=main.Scorer.NONE, origin=(0, 0))
        block.rect.topleft = (0, 0)
        surface = pygame.Surface([main.GRID_SIZE] * 2)
        border_px = (1, main.GRID_SIZE // 2)
        try:
            main.BLOCK_BORDERS_ON = True
            block.draw(surface)
            self.assertEqual(surface.get_at(border_px)[:3], main.WHITE)  # border on

            surface.fill((0, 0, 0))
            main.BLOCK_BORDERS_ON = False
            block.draw(surface)
            self.assertEqual(surface.get_at(border_px)[:3], main.BLACK)  # border hidden
            # The block's fill still renders with the border off.
            self.assertEqual(surface.get_at((main.GRID_SIZE // 2, main.GRID_SIZE // 2))[:3],
                             main.BLACK)

            block.triggers_left = 0  # triggered; with borders off the interior turns red
            surface.fill((0, 0, 0))
            block.draw(surface)
            self.assertEqual(surface.get_at(border_px)[:3], main.RED)  # interior red
        finally:
            main.BLOCK_BORDERS_ON = True


    def test_finish_block_marks_marble_and_ends_run_when_all_finished(self):
        finish = main.Block(0, 0, scorer=main.Scorer.FINISH)
        marble = self._add_marble()
        marble.collisions_this_tick = [finish]
        self.game.run_active = True

        self.game._handle_block_contacts([finish])

        self.assertTrue(marble.finished)
        self.assertFalse(self.game.run_active)
        self.assertTrue(self.game.run_complete)


    def test_run_continues_until_all_marbles_finish(self):
        finish = main.Block(0, 0, scorer=main.Scorer.FINISH)
        first = self._add_marble()
        second = self._add_marble()
        self.game.run_active = True

        first.collisions_this_tick = [finish]
        self.game._handle_block_contacts([finish])

        self.assertTrue(first.finished)
        self.assertFalse(second.finished)
        self.assertTrue(self.game.run_active)

        second.collisions_this_tick = [finish]
        self.game._handle_block_contacts([finish])

        self.assertTrue(second.finished)
        self.assertFalse(self.game.run_active)
        self.assertTrue(self.game.run_complete)


    def test_multiple_marbles_can_use_same_finish(self):
        finish = main.Block(0, 0, scorer=main.Scorer.FINISH)
        first = self._add_marble()
        second = self._add_marble()
        self.game.run_active = True

        first.collisions_this_tick = [finish]
        second.collisions_this_tick = [finish]
        self.game._handle_block_contacts([finish])

        self.assertTrue(first.finished)
        self.assertTrue(second.finished)
        self.assertFalse(self.game.run_active)


    def test_restarting_a_run_takes_back_the_cash_its_blocks_paid(self):
        # Cash/Lucky blocks pay into the wallet as they trigger, so restarting
        # the run (R) has to take that cash back out with the run-scoped
        # counter: otherwise resetting a run would be a way to print money.
        self.game.cash = 0
        self.game.grid[(1, 1)] = main.Block(1, 1, scorer=main.Scorer.START)
        self.game.run_active = True
        cash_block = main.Block(0, 0, scorer=main.Scorer.CASH)
        marble = self._add_marble()
        marble.collisions_this_tick = [cash_block]
        self.game._handle_block_contacts([cash_block])  # +$15
        self.assertEqual(self.game.cash, 15)
        self.assertEqual(self.game.run_cash_gained, 15)

        self.assertTrue(self.game.reset_run())

        self.assertEqual(self.game.run_cash_gained, 0)
        self.assertEqual(self.game.cash, 0)


    def test_restarting_cannot_push_the_wallet_below_zero(self):
        # Cash the discarded run already SPENT is not clawed back — the same
        # rule the free rerolls follow — so a restart never leaves the wallet
        # negative.
        self.game.cash = 0
        self.game.grid[(1, 1)] = main.Block(1, 1, scorer=main.Scorer.START)
        self.game.run_active = True
        cash_block = main.Block(0, 0, scorer=main.Scorer.CASH)
        marble = self._add_marble()
        marble.collisions_this_tick = [cash_block]
        self.game._handle_block_contacts([cash_block])  # +$15
        self.game.cash = 0  # already spent again on a shop purchase

        self.assertTrue(self.game.reset_run())

        self.assertEqual(self.game.cash, 0)
        self.assertEqual(self.game.run_cash_gained, 0)


    def test_leaving_before_a_run_finishes_keeps_the_resource_bank(self):
        # The save / quit / MAIN MENU paths call _settle_finished_run() while
        # the player is still building, where there is no finished run to
        # settle: the bench of banked points must survive that.
        self.game.shred_points = 3
        self.game.rubble_points = 1
        self.game.option_points = 1
        self.game.run_complete = False
        self.game.awaiting_after_run = False
        self.game._settle_finished_run()
        self.assertEqual(self.game.shred_points, 3)
        self.assertEqual(self.game.rubble_points, 1)
        self.assertEqual(self.game.option_points, 1)


    def test_random_block_keeps_one_reward_for_the_whole_run(self):
        # A Random block's reward is chosen before the run (+35 chips here), so
        # its second trigger pays chips again rather than rolling the xMult the
        # patched draw would have given.
        block = main.Block(0, 0, scorer=main.Scorer.RANDOM, trigger_limit=2)
        self.game.grid[(0, 0)] = block
        self.game.score_chips = 100
        self.game.score_mult = 1
        with mock.patch.object(self.game.run_rng, "random", return_value=0.0):
            self.game._roll_run_random_outputs()
        self._touch_block(block, 0.9)
        self.assertEqual(self.game.score_chips, 135)
        self.assertEqual(self.game.score_mult, 1)
        self._touch_block(block, 0.9)
        self.assertEqual(self.game.score_chips, 170)
        self.assertEqual(self.game.score_mult, 1)
        self.assertEqual(block.triggers_left, 0)


    # --- Key / Lock pairs ---------------------------------------------------

    def test_key_and_lock_shapes_are_defined_and_distinct(self):
        self.assertIn(main.Shape.KEY, main.Shape.ORDER)
        self.assertIn(main.Shape.LOCK, main.Shape.ORDER)
        self.assertEqual(main.Shape.name(main.Shape.KEY), "Key")
        self.assertEqual(main.Shape.name(main.Shape.LOCK), "Lock")
        self.assertNotEqual(main.Shape.KEY, main.Shape.LOCK)
        self.assertIn("Lock", main.shape_description(main.Shape.KEY))
        self.assertIn("solid", main.shape_description(main.Shape.LOCK))
        for shape in (main.Shape.KEY, main.Shape.LOCK):
            self.assertGreater(
                main.COMPONENT_PRICES[(main.Component.SHAPE, shape)], 0)
            self.assertTrue(main.shape_description(shape))


    def test_paired_shape_pairs_only_key_and_lock(self):
        self.assertEqual(main.paired_shape(main.Shape.KEY), main.Shape.LOCK)
        self.assertEqual(main.paired_shape(main.Shape.LOCK), main.Shape.KEY)
        for shape in main.Shape.ORDER:
            if shape not in (main.Shape.KEY, main.Shape.LOCK):
                self.assertIsNone(main.paired_shape(shape))


    def test_touching_a_key_opens_only_its_own_lock(self):
        key_a = main.Block(1, 1, shape=main.Shape.KEY, key_number=1)
        lock_a = main.Block(1, 2, shape=main.Shape.LOCK, key_number=1)
        key_b = main.Block(2, 1, shape=main.Shape.KEY, key_number=2)
        lock_b = main.Block(2, 2, shape=main.Shape.LOCK, key_number=2)
        for block in (key_a, lock_a, key_b, lock_b):
            self.game.grid[(block.x, block.y)] = block
        self.game.run_active = True
        self.assertTrue(lock_a.locked and lock_b.locked)
        marble = self._add_marble()

        marble.collisions_this_tick = [key_a]
        self.game._handle_block_contacts([key_a])

        self.assertFalse(lock_a.locked)   # its own key opened it
        self.assertTrue(lock_b.locked)    # the other pair stays shut


    def test_a_key_with_no_number_opens_nothing(self):
        # A lone key (e.g. one granted at random, like a lone portal) has no
        # number, so it has no lock to open and touching it is harmless.
        key = main.Block(1, 1, shape=main.Shape.KEY, key_number=0)
        lock = main.Block(1, 2, shape=main.Shape.LOCK, key_number=0)
        self.game.grid[(1, 1)] = key
        self.game.grid[(1, 2)] = lock
        self.game.run_active = True
        marble = self._add_marble()

        marble.collisions_this_tick = [key]
        self.game._handle_block_contacts([key])

        self.assertTrue(lock.locked)


    def test_locks_close_again_at_the_start_of_each_run(self):
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        lock = main.Block(1, 1, shape=main.Shape.LOCK, key_number=5)
        self.game.grid[(1, 1)] = lock

        self.game.reset_run()
        self.assertTrue(lock.locked)
        lock.locked = False  # opened by its key mid-run
        self.game.reset_run()
        self.assertTrue(lock.locked)
        self.assertFalse(self.game.run_blocks_destroyed)
        self.assertFalse(self.game.debt_run_triggered)

    def test_a_lock_the_marble_opened_closes_again_on_a_reset_roll(self):
        # User request: "When the player resets the run, make sure to reset
        # EVERYTHING that the marble affected." Passing the Key opens the Locks
        # that answer to it, and R is the same roll starting again — so the
        # snapshot carries `locked` and the door is shut once more (see
        # Game._take_roll_marble_state).
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        lock = main.Block(1, 1, shape=main.Shape.LOCK, key_number=5)
        self.game.grid[(1, 1)] = lock
        self.assertTrue(self.game.start_roll())

        self.game._unlock_matching_locks(
            main.Block(3, 3, shape=main.Shape.KEY, key_number=5))
        self.assertFalse(lock.locked)

        self.assertTrue(self.game.reset_roll())

        self.assertTrue(lock.locked)


    def test_a_placed_lock_starts_locked(self):
        block = main.Block(2, 2, shape=main.Shape.LOCK)
        self.assertTrue(block.locked)
        self.assertFalse(main.Block(2, 2, shape=main.Shape.KEY).locked)
        self.assertFalse(main.Block(2, 2, shape=main.Shape.RECT).locked)


    def test_key_numbers_survive_a_save_round_trip(self):
        self.game.toolbox.items.clear()
        key = main.BlockItem(0, 0, main.Shape.KEY, main.Effect.NONE,
                             main.Scorer.NONE, 0, 10, "Key", key_number=4)
        self.game.toolbox.add(key)
        self.game.grid[(1, 1)] = main.Block(1, 1, shape=main.Shape.LOCK,
                                            key_number=4)
        self.game.save_slot = 3
        save_system.save_game(self.game)

        fresh = main.Game()
        fresh.title_screen = False
        fresh.trials_enabled = False
        save_system.load_slot(fresh, 3)

        loaded_lock = fresh.grid[(1, 1)]
        self.assertEqual(loaded_lock.shape, main.Shape.LOCK)
        self.assertEqual(loaded_lock.key_number, 4)
        # A loaded lock is shut again (only a key touch opens it, per run).
        self.assertTrue(loaded_lock.locked)
        keys = [i for i in fresh.toolbox.items
                if getattr(i, "key_number", 0) == 4]
        self.assertEqual(len(keys), 1)
        self.assertEqual(keys[0].shape, main.Shape.KEY)


    def test_a_fragile_break_counts_as_a_block_destroyed(self):
        self.game.run_active = True
        self.assertEqual(self.game.run_blocks_destroyed, 0)

        self.game._on_fragile_broken(main.Block(0, 0, effect=main.Effect.FRAGILE))

        self.assertEqual(self.game.run_blocks_destroyed, 1)


    def test_the_rewind_keeps_the_clock_and_the_measurements(self):
        # Only the marbles' motion and the trigger counts go back: the run is
        # simply one second longer, so its clock and its accumulated
        # measurements keep the values they had when the run finished.
        marble, _block = self._start_procrastination_run()
        frames = 0
        while not self.game.procrastination_rewinds and frames < 300:
            clock, travelled = self.game.run_time, marble.distance
            self.game.update()
            frames += 1

        self.assertGreater(self.game.run_time, clock)
        self.assertGreaterEqual(marble.distance, travelled)


    def test_a_bought_pair_keeps_its_effect_magnitudes(self):
        # Regression: a portal (or key/lock) block is bought as a hand-built
        # pair, and both halves used to lose the offer's effect magnitudes.
        for shape, effects in ((main.Shape.RECT, [main.Effect.PORTAL,
                                                  main.Effect.PISTON]),
                               (main.Shape.KEY, [main.Effect.PISTON])):
            with self.subTest(shape=main.Shape.name(shape)):
                self.game.toolbox.items.clear()
                self.game.cash = 1000
                item = main.BlockItem(0, 0, shape, main.Effect.NONE,
                                      main.Scorer.CHIPS_ADD, 30, 40, "pair",
                                      effects=effects,
                                      effect_amounts={main.Effect.PISTON: 2100})

                self.game._buy_shop_item(item)

                halves = [i for i in self.game.toolbox.items
                          if getattr(i, "kind", None) == "block"]
                self.assertEqual(len(halves), 2)
                for half in halves:
                    self.assertEqual(half.effect_magnitude(main.Effect.PISTON), 2100)


    # --- Start/Finish blocks are ordinary goods, except the last one -------

    def test_the_last_start_and_finish_blocks_cannot_be_sold(self):
        # One Start block and one Finish block are required to run at all, so
        # the LAST of each is refused even though the shop sells the roles now.
        self.game.toolbox.items.clear()
        start = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.START, 0, 0, "Start")
        finish = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                                main.Scorer.FINISH, 0, 0, "Finish")
        plain = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.NONE, 0, 20, "Plain")
        for item in (start, finish, plain):
            self.game.toolbox.add(item)
        self.game.cash = 0

        for role in (start, finish):
            self.game._equip_block(role)
            self.game._sell_selected_item()
            self.assertIn(role, self.game.toolbox.items)
            self.assertEqual(self.game.cash, 0)
            self.assertIn("can't be sold", self.game.shop_message)

        # A normal block still sells for half.
        self.game._equip_block(plain)
        self.game._sell_selected_item()
        self.assertNotIn(plain, self.game.toolbox.items)
        self.assertEqual(self.game.cash, 10)


    def test_no_role_block_can_be_sold(self):
        # User request: "I should be able to sell everything on the board except
        # for the start and finish blocks, enemies, and props." A Start or Finish
        # block is never for sale, spare or not — a run needs both roles and the
        # shop is not guaranteed to offer another.
        self.game.toolbox.items.clear()
        first = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.START, 0, 0, "Start A")
        second = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                                main.Scorer.START, 0, 109, "Start B")
        plain = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.NONE, 0, 20, "Plain")
        for item in (first, second, plain):
            self.game.toolbox.add(item)
        self.game.cash = 0

        for role in (second, first):
            self.game._equip_block(role)
            self.game._sell_selected_item()
            self.assertIn(role, self.game.toolbox.items)
            self.assertEqual(self.game.cash, 0)
            self.assertIn("can't be sold", self.game.shop_message)

        # An ordinary block still sells for half.
        self.game._equip_block(plain)
        self.game._sell_selected_item()
        self.assertNotIn(plain, self.game.toolbox.items)
        self.assertEqual(self.game.cash, 10)


    def test_a_placed_role_block_can_never_be_sold(self):
        self.game.toolbox.items.clear()
        placed = main.Block(3, 3, scorer=main.Scorer.START)
        self.game.grid[(3, 3)] = placed
        # The only Start block in the game...
        self.assertTrue(self.game._unsellable(placed))
        # ...and a SPARE one changes nothing: role blocks are not for sale.
        spare = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.START, 0, 109, "Start Block", effects=[])
        self.game.toolbox.add(spare)
        self.assertTrue(self.game._unsellable(placed))
        self.assertTrue(self.game._unsellable(spare))
        # An ordinary block on the board is the player's item like any other.
        self.assertFalse(self.game._unsellable(
            main.Block(4, 3, scorer=main.Scorer.CHIPS_ADD)))


    def _free_cell(self):
        self.game.ensure_board_cells()
        return next(cell for cell in sorted(self.game.unlocked_cells)
                    if self.game.item_at_cell(cell) is None)


    def test_a_wall_assembled_out_of_nothing_can_be_sold_off_the_board(self):
        # User report: "If i just press s to assemble a block with a random
        # shape, no effect, and no scorer, I can't sell that block when I should
        # be able to. I should be able to sell everything on the board except for
        # the start and finish blocks, enemies, and props." A block standing on
        # the board is the player's item like any other, so B sells it where it
        # stands — a wall built from nothing is worth $0, and the sale still
        # takes it (and the item it was built from) off the board.
        self.game.toolbox.items.clear()
        self.game._assemble_block()
        wall = [item for item in self.game.toolbox.items
                if getattr(item, "kind", None) == "block"][-1]
        self.assertEqual(wall.price, 0)          # free defaults, free block
        placed = next((block for block in self.game.grid.values()
                       if getattr(block, "source_item", None) is wall), None)
        if placed is None:
            cell = self._free_cell()
            self.game._equip_block(wall)
            self.assertTrue(self.game._place_block_at(*cell))
            placed = self.game.grid[cell]
        cell = (placed.x, placed.y)
        cash = self.game.cash
        self.assertFalse(self.game._unsellable(placed))

        self.game._toggle_item_selection(placed)     # the click that selects it
        self.assertIs(self.game.selected_toolbox_item, placed)
        self.game._sell_selected_item()

        self.assertNotIn(cell, self.game.grid)                  # off the board
        self.assertNotIn(wall, self.game.toolbox.items)         # item too
        self.assertFalse(self.game.owns_item(wall))
        self.assertEqual(self.game.cash, cash)                  # worth nothing
        self.assertIn("Sold", self.game.shop_message)

    def test_a_placed_block_sells_for_the_price_of_the_item_it_came_from(self):
        # The same rule for a block that cost money: half of what its item cost,
        # never a recount of its parts.
        self.game.toolbox.items.clear()
        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.CHIPS_ADD, 10, 20, "Rect +Chips")
        self.game.toolbox.add(item)
        cell = self._free_cell()
        self.game._equip_block(item)
        self.assertTrue(self.game._place_block_at(*cell))
        cash = self.game.cash

        self.game._toggle_item_selection(self.game.grid[cell])
        self.game._sell_selected_item()

        self.assertNotIn(cell, self.game.grid)
        self.assertNotIn(item, self.game.toolbox.items)
        self.assertEqual(self.game.cash, cash + 10)             # half of $20
        self.assertIn("Sold", self.game.shop_message)


    def test_role_block_parts_force_rect_and_no_effects(self):
        self.assertEqual(main.role_block_parts(main.Scorer.START, main.Shape.CIRCLE,
                                               [main.Effect.BOUNCY]),
                         (main.Shape.RECT, []))
        self.assertEqual(main.role_block_parts(main.Scorer.FINISH, main.Shape.SLOPE, []),
                         (main.Shape.RECT, []))
        # Every other scorer keeps the parts it rolled.
        self.assertEqual(main.role_block_parts(main.Scorer.CHIPS_ADD, main.Shape.CIRCLE,
                                               [main.Effect.BOUNCY]),
                         (main.Shape.CIRCLE, [main.Effect.BOUNCY]))


    def test_role_block_name_reads_like_the_starter_blocks(self):
        self.assertEqual(main.role_block_name(main.Scorer.START, main.Shape.RECT),
                         "Start Block")
        self.assertEqual(main.role_block_name(main.Scorer.FINISH, main.Shape.RECT),
                         "Finish Block")
        self.assertEqual(main.role_block_name(main.Scorer.CHIPS_ADD, main.Shape.CIRCLE),
                         f"{main.Shape.name(main.Shape.CIRCLE)} "
                         f"{main.Scorer.name(main.Scorer.CHIPS_ADD)}")


    def test_fire_target_zero_when_run_not_passed(self):
        # No fire while the run hasn't passed the required score (or isn't
        # running at all, e.g. during build or after the run is over).
        self.game.run_active = True
        self.game.score_total = 50
        self.game.required_score = 100
        self.assertEqual(self.game._fire_target(), 0.0)
        self.game.run_active = False
        self.game.score_total = 200  # even a big score after the run is over
        self.assertEqual(self.game._fire_target(), 0.0)


    def test_fire_target_scales_with_how_much_score_passed(self):
        # The fire is larger the more the score beats the required score.
        self.game.run_active = True
        self.game.required_score = 100
        self.game.score_total = 150  # 1.5x -> excess ratio 0.5
        self.assertAlmostEqual(self.game._fire_target(), 0.5)
        self.game.score_total = 200  # 2x -> excess ratio 1.0
        self.assertAlmostEqual(self.game._fire_target(), 1.0)
        self.game.score_total = 400  # 4x -> capped at FIRE_MAX_INTENSITY
        self.assertEqual(self.game._fire_target(), main.FIRE_MAX_INTENSITY)


    def test_fire_rises_when_run_passed_and_dies_after(self):
        # The fire grows toward its target while the run is active and passed,
        # then decays to nothing once the run is over.
        self.game.run_active = True
        self.game.score_total = 200
        self.game.required_score = 100
        for _ in range(60):
            self.game._update_fire(main.DT)  # one second of rising
        self.assertGreater(self.game.fire_intensity, 0.5)
        # The run ends: the fire gradually dies down.
        self.game.run_active = False
        for _ in range(180):
            self.game._update_fire(main.DT)  # three seconds of decay
        self.assertAlmostEqual(self.game.fire_intensity, 0.0)


    def test_fire_clears_on_new_game(self):
        self.game.fire_intensity = 2.0
        self.game.reset_game()
        self.assertEqual(self.game.fire_intensity, 0.0)


    def _finish_a_run_short_of_its_target(self, banked_xmult=0.0):
        """Finish a run that is short of its target; return the score it had.

        The run is short of its required score as it plays and only the xMult
        BANKED during it (``banked_xmult``, the product the xMult cards and
        tokens leave behind — Stencil's x5 lands there at the start of the run
        and is applied when the run settles) can push it over. A scorer's xMult
        needs no bank: it is already in the multiplier the run played with (see
        Game._apply_xmult_now).
        """
        self.game.marbles = []
        marble = self._add_marble()
        marble.finished = True
        self.game.run_active = True
        self.game.run_complete = False
        self.game.run_time = main.TIME_IDEAL
        self.game.score_chips = 30
        self.game.score_mult = 4
        playing_total = self.game._compute_total_score()
        self.game.required_score = int(playing_total) + 1
        self.game.run_xmult_pending = 1.0 + banked_xmult
        self.game.fire_intensity = 0.0
        self.game._handle_block_contacts([])
        return playing_total


    def test_fire_lights_for_a_run_cleared_by_an_end_of_run_payoff(self):
        # A run can beat its required score only when the xMult it banked lands
        # as the run settles (Stencil's x5, an end-of-run card's measured
        # factor, a multiplier token) — and that landing is the same moment the
        # run stops being active, so no frame of the run itself could have lit
        # the fire. The board still burns for the run the player just won.
        playing_total = self._finish_a_run_short_of_its_target(banked_xmult=4.0)
        self.assertLess(playing_total, self.game.required_score)
        self.assertTrue(self.game.run_cleared)
        self.assertGreater(self.game.score_total, self.game.required_score)
        self.assertGreater(self.game.fire_intensity, 0.0)
        # The run is over, so from here the fire only dies down.
        self.assertEqual(self.game._fire_target(), 0.0)
        for _ in range(180):
            self.game._update_fire(main.DT)     # three seconds of decay
        self.assertEqual(self.game.fire_intensity, 0.0)


    def test_fire_stays_out_when_the_end_of_run_payoff_still_misses(self):
        # The other half: a run the end-of-run payoffs cannot clear either
        # lights nothing.
        playing_total = self._finish_a_run_short_of_its_target(banked_xmult=0.0)
        self.assertLess(playing_total, self.game.required_score)
        # The score target no longer decides the LEVEL (its enemies do, see
        # components.LEVELS), but the fire still only lights for a run that
        # beats it.
        self.assertLess(self.game.score_total, self.game.required_score)
        self.assertEqual(self.game.fire_intensity, 0.0)


    def test_the_finish_path_never_lowers_a_burning_fire(self):
        # A run that passed while playing is already burning when it finishes:
        # the seed only ever raises the fire, so the finish path cannot take
        # back a level the run earned on the board.
        self.game.marbles = []
        marble = self._add_marble()
        marble.finished = True
        self.game.run_active = True
        self.game.run_complete = False
        self.game.run_time = main.TIME_IDEAL
        self.game.score_chips = 30
        self.game.score_mult = 4
        self.game.required_score = 1
        self.game.fire_intensity = main.FIRE_MAX_INTENSITY
        self.game._handle_block_contacts([])
        self.assertTrue(self.game.run_cleared)
        self.assertEqual(self.game.fire_intensity, main.FIRE_MAX_INTENSITY)


    def test_non_scoring_block_has_no_trigger_row(self):
        block = main.Block(2, 3, shape=main.Shape.RECT, scorer=main.Scorer.START)
        labels = [label for label, _ in self.game._describe_item(block)]
        self.assertNotIn("Trigger", labels)


    def test_moving_placed_block_removes_original(self):
        self.game.grid[(2, 3)] = main.Block(2, 3, shape=main.Shape.SLOPE, effect=main.Effect.BOUNCY,
                                            scorer=main.Scorer.CHIPS_ADD, scorer_amount=10)
        self._click(self._grid_pos(2, 3))  # select the placed block
        self.assertTrue(self.game.has_selected)

        self._click(self._grid_pos(5, 5))  # move it to an empty cell

        self.assertIn((5, 5), self.game.grid)
        self.assertNotIn((2, 3), self.game.grid)  # the original is removed (a move, not a copy)
        placed = self.game.grid[(5, 5)]
        self.assertEqual(placed.shape, main.Shape.SLOPE)
        self.assertEqual(placed.effect, main.Effect.BOUNCY)
        self.assertFalse(self.game.has_selected)


    def test_moving_placed_block_onto_same_cell_is_noop(self):
        self.game.toolbox.items.clear()
        self.game.grid[(2, 3)] = main.Block(2, 3, shape=main.Shape.SLOPE, effect=main.Effect.BOUNCY,
                                            scorer=main.Scorer.CHIPS_ADD, scorer_amount=10)
        self._click(self._grid_pos(2, 3))  # select the placed block
        block = self.game.grid[(2, 3)]

        self._click(self._grid_pos(2, 3))  # "move" it onto itself

        self.assertIn((2, 3), self.game.grid)
        # With nothing turned there is nothing to set down, so the second click
        # is the plain switch-off and the block is not rebuilt at all.
        self.assertIs(self.game.grid[(2, 3)], block)
        self.assertEqual(self.game.grid[(2, 3)].shape, main.Shape.SLOPE)
        self.assertEqual(len(self.game.toolbox.items), 0)  # nothing refunded
        self.assertFalse(self.game.has_selected)


    def test_moving_a_placed_block_keeps_its_rotation(self):
        # A block picked up and put down again keeps the angle it had: the
        # rotation belongs to the block the player built, so a move does not
        # re-stamp it with whatever the build tool is set to (see _equip_block).
        block = main.Block(2, 3, shape=main.Shape.PIPE, scorer=main.Scorer.CHIPS_ADD,
                           scorer_amount=10, angle=90)
        self.game.grid[(2, 3)] = block
        self.game.current_block_angle = 0  # the build tool sits at 0

        self._click(self._grid_pos(2, 3))  # pick it up
        self.assertEqual(self.game.current_block_angle, 90)  # the tool adopts it
        self._click(self._grid_pos(5, 5))  # put it down elsewhere

        self.assertEqual(self.game.grid[(5, 5)].angle, 90)
        self.assertNotIn((2, 3), self.game.grid)


    def test_erasing_a_rotated_block_keeps_its_rotation(self):
        # Erasing a block into the toolbox and putting it back down is a move in
        # every respect, the rotation included (see _refund_block).
        self.game.grid[(2, 3)] = main.Block(2, 3, shape=main.Shape.SLOPE,
                                           scorer=main.Scorer.CHIPS_ADD,
                                           scorer_amount=10, angle=270)
        self.game.current_block_angle = 0  # the build tool sits at 0

        self.game._erase_block_at(2, 3)
        item = self.game.toolbox.items[-1]
        self.assertEqual(item.angle, 270)
        self.game._equip_block(item)

        self.assertEqual(self.game.current_block_angle, 270)  # the tool adopts it
        self.assertTrue(self.game._place_block_at(7, 7))
        self.assertEqual(self.game.grid[(7, 7)].angle, 270)
        # A still rotates it from there, so the block's own angle is not a
        # rotation the player is stuck with.
        self.game._equip_block(self.game.grid[(7, 7)])
        self._press(main.pygame.K_a)
        self.assertTrue(self.game._place_block_at(8, 8))
        self.assertEqual(self.game.grid[(8, 8)].angle, 0)


    def test_a_key_rotates_next_placement_angle_not_placed_block(self):
        # The A key only rotates the next-placement/ghost angle; it does NOT turn
        # a placed block on its own. The block turns when it is set down again —
        # a click on it while it is in hand (see _rotation_pending).
        block = main.Block(2, 3, shape=main.Shape.RECT, scorer=main.Scorer.CHIPS_ADD, scorer_amount=10)
        self.game.grid[(2, 3)] = block
        self._click(self._grid_pos(2, 3))  # select the placed block

        self._press(main.pygame.K_a)

        self.assertEqual(block.angle, 0)  # the placed block is unchanged
        self.assertEqual(self.game.current_block_angle, 90)
        self.assertIs(self.game.selected_toolbox_item, block)


    def test_a_placed_block_is_turned_by_setting_it_down_again(self):
        # User request: "the player should be able to select a block, rotate it,
        # and then place it back down in the same place." While the block is
        # selected it IS the block in hand, so A turns what the build tool would
        # build; clicking the block again then sets it down where it already
        # stands, at the new angle (see _rotation_pending).
        block = main.Block(2, 3, shape=main.Shape.SLOPE,
                           scorer=main.Scorer.CHIPS_ADD, scorer_amount=10)
        self.game.grid[(2, 3)] = block

        self._click(self._grid_pos(2, 3))          # select it
        self._release(self._grid_pos(2, 3))
        self._press(main.pygame.K_a)               # turn it a quarter
        self._click(self._grid_pos(2, 3))          # set it down where it is
        self._release(self._grid_pos(2, 3))

        placed = self.game.grid[(2, 3)]
        self.assertEqual(placed.angle, 90)
        self.assertEqual(placed.shape, main.Shape.SLOPE)
        self.assertEqual(placed.scorer_amount, 10)
        # A move, not a copy: the block is still in its own square and nowhere
        # else, and the switch it was selected with is off again.
        self.assertEqual(sorted(self.game.grid), [(2, 3)])
        self.assertFalse(self.game.has_selected)


    def test_rotating_a_block_in_place_keeps_what_it_has_spent(self):
        # Setting a block down again is a MOVE, not a fresh placement: the
        # triggers it has left travel with it, so turning a half-spent block
        # cannot refill it (see _place_block_at).
        block = main.Block(2, 3, shape=main.Shape.SLOPE,
                           scorer=main.Scorer.CHIPS_ADD, scorer_amount=10)
        block.triggers_left = 0
        self.game.grid[(2, 3)] = block

        self._click(self._grid_pos(2, 3))
        self._release(self._grid_pos(2, 3))
        self._press(main.pygame.K_a)
        self._click(self._grid_pos(2, 3))

        self.assertEqual(self.game.grid[(2, 3)].angle, 90)
        self.assertEqual(self.game.grid[(2, 3)].triggers_left, 0)


    def test_a_full_turn_leaves_nothing_to_set_down(self):
        # Four quarter turns come back to the block's own angle, so there is
        # nothing different to set down and the click is the plain switch-off it
        # always was: the block is not rebuilt for nothing.
        block = main.Block(2, 3, shape=main.Shape.SLOPE,
                           scorer=main.Scorer.CHIPS_ADD, scorer_amount=10)
        self.game.grid[(2, 3)] = block

        self._click(self._grid_pos(2, 3))
        for _ in range(4):
            self._press(main.pygame.K_a)
        self._click(self._grid_pos(2, 3))

        self.assertIs(self.game.grid[(2, 3)], block)
        self.assertEqual(block.angle, 0)
        self.assertFalse(self.game.has_selected)


    def test_the_a_key_says_how_to_set_a_turned_block_down(self):
        # The block keeps its angle until it is set down, so the message is the
        # only sign of the turn while the cursor is off the board.
        self.game.grid[(2, 3)] = main.Block(2, 3, shape=main.Shape.SLOPE,
                                            scorer=main.Scorer.CHIPS_ADD,
                                            scorer_amount=10)
        self._click(self._grid_pos(2, 3))
        self._press(main.pygame.K_a)

        self.assertIn("90 degrees", self.game.shop_message)
        self.assertIn("set it down", self.game.shop_message)


    def test_a_key_rotates_again_accumulates_next_placement_angle(self):
        self._press(main.pygame.K_a)
        self._press(main.pygame.K_a)

        self.assertEqual(self.game.current_block_angle, 180)


    def test_a_key_does_not_rotate_placed_pipe_drain_bend(self):
        # A on its own does not turn a placed block — pipe, drain and bend
        # included; it only rotates the next-placement angle. The block turns
        # when it is set down again, so the second click is what applies it.
        # (The shapes still honor their base angle when one is set directly.)
        for shape in (main.Shape.PIPE, main.Shape.DRAIN, main.Shape.PIPE_BEND):
            with self.subTest(shape=main.Shape.name(shape)):
                block = main.Block(2, 3, shape=shape, scorer=main.Scorer.CHIPS_ADD, scorer_amount=10)
                self.game.grid[(2, 3)] = block
                self.game.current_block_angle = 0
                self._click(self._grid_pos(2, 3))  # select the placed block
                self._press(main.pygame.K_a)
                self.assertEqual(block.angle, 0)
                self.assertEqual(self.game.current_block_angle, 90)
                self._click(self._grid_pos(2, 3))  # set it down again
                self.assertEqual(self.game.grid[(2, 3)].angle, 90)
                self._release(self._grid_pos(2, 3))


    def test_8_ball_retriggers_scoring_effect(self):
        # The 8 ball has a 1/4 chance per collision to retrigger a block's
        # scoring effect — a free second score that uses no extra trigger.
        self.game.score_chips = 0
        block = main.Block(1, 1, shape=main.Shape.RECT, scorer=main.Scorer.CHIPS_ADD,
                           scorer_amount=10)
        block.triggers_left = 1
        self.game.grid[(1, 1)] = block
        marble = self._add_marble()
        # The type sets the marble up the way a run does (see
        # marble._configure_marble_type): its own rules, colours and numbers.
        main._configure_marble_type(marble, main.MarbleType.EIGHT_BALL)
        self.game.run_active = True
        marble.collisions_this_tick = [block]
        marble.collisions_last_tick = []
        with mock.patch.object(self.game.run_rng, "random", return_value=0.1):
            self.game._handle_block_contacts(list(self.game.grid.values()))
        self.assertEqual(self.game.score_chips, 20)  # 10 base + 10 retrigger
        self.assertEqual(block.triggers_left, 0)  # still only one trigger used


    def test_8_ball_retrigger_miss_keeps_single_score(self):
        self.game.score_chips = 0
        block = main.Block(1, 1, shape=main.Shape.RECT, scorer=main.Scorer.CHIPS_ADD,
                           scorer_amount=10)
        block.triggers_left = 1
        self.game.grid[(1, 1)] = block
        marble = self._add_marble()
        main._configure_marble_type(marble, main.MarbleType.EIGHT_BALL)
        self.game.run_active = True
        marble.collisions_this_tick = [block]
        marble.collisions_last_tick = []
        with mock.patch.object(self.game.run_rng, "random", return_value=0.9):
            self.game._handle_block_contacts(list(self.game.grid.values()))
        self.assertEqual(self.game.score_chips, 10)
        self.assertEqual(block.triggers_left, 0)


    def test_vanilla_marble_does_not_retrigger(self):
        self.game.score_chips = 0
        block = main.Block(1, 1, shape=main.Shape.RECT, scorer=main.Scorer.CHIPS_ADD,
                           scorer_amount=10)
        block.triggers_left = 1
        self.game.grid[(1, 1)] = block
        self.game.run_active = True
        marble = self._add_marble()  # vanilla: no retrigger
        marble.collisions_this_tick = [block]
        marble.collisions_last_tick = []
        self.game._handle_block_contacts(list(self.game.grid.values()))
        self.assertEqual(self.game.score_chips, 10)


    def test_rubber_ball_bounces_off_block(self):
        # A rubber-ball marble reflects the full normal velocity off a block;
        # a normal marble just loses it (restitution 0).
        block = main.Block(1, 1, shape=main.Shape.RECT, scorer=main.Scorer.CHIPS_ADD)
        marble = main.Marble(block.rect.centerx, 0)
        marble.velocity = np.array([0.0, 100.0])  # moving down into the top face
        marble.bouncy = True
        marble.physics.resolve_collision(marble, block, np.array([0.0, -1.0]))
        self.assertEqual(marble.velocity[1], -100.0)  # bounced straight back up


    def test_normal_marble_does_not_bounce_off_block(self):
        block = main.Block(1, 1, shape=main.Shape.RECT, scorer=main.Scorer.CHIPS_ADD)
        marble = main.Marble(block.rect.centerx, 0)
        marble.velocity = np.array([0.0, 100.0])
        marble.bouncy = False
        marble.physics.resolve_collision(marble, block, np.array([0.0, -1.0]))
        self.assertEqual(marble.velocity[1], 0.0)  # normal marbles stop at walls


    def test_placing_block_plays_plop_sound(self):
        # Placing a block on the grid plops.
        self.game.toolbox.items.clear()
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 10, 20, "B")
        self.game.toolbox.add(block)
        self.game._equip_block(block)
        with mock.patch("main.sounds.play_plop") as play:
            self._click(self._grid_pos(2, 4))
        play.assert_called_once()


    def test_every_effect_has_its_own_collision_sound(self):
        import sounds
        self._assert_waves_are_distinct(list(main.Effect.ORDER),
                                       sounds._effect_wave, "effect")


    def test_t_key_starts_a_run_with_a_sound(self):
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        with mock.patch("main.sounds.play_run_start") as play:
            self.game._load_hole_marble(0)
            self._press(main.pygame.K_t)
        play.assert_called_once()
        self.assertTrue(self.game.run_active)


    def test_t_key_without_a_start_block_stays_silent(self):
        # No Start block on the board means no run actually starts.
        with mock.patch("main.sounds.play_run_start") as play:
            self._press(main.pygame.K_t)
        play.assert_not_called()


    def test_r_key_resets_the_roll_with_a_sound(self):
        # R resets a ROLL (user request), so there has to be one to reset: a run
        # that has not rolled yet only says so (see reset_roll).
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        with mock.patch("main.sounds.play_reset") as play:
            self._press(main.pygame.K_r)
        play.assert_not_called()

        self.game._load_hole_marble(0)
        self._press(main.pygame.K_t)
        with mock.patch("main.sounds.play_reset") as play:
            self._press(main.pygame.K_r)
        play.assert_called_once()


    def test_plain_block_contact_rings_only_the_neutral_effect_sound(self):
        block = main.Block(0, 0, scorer=main.Scorer.NONE)
        self.game.run_active = True
        marble = self._add_marble()
        marble.collisions_this_tick = [block]
        with mock.patch("main.sounds.play_effect") as effect_sound, \
             mock.patch("main.sounds.play_scorer") as scorer_sound:
            self.game._handle_block_contacts([block])
        effect_sound.assert_called_once_with(main.Effect.NONE)
        scorer_sound.assert_not_called()


    def test_new_shapes_have_a_solid_point_and_an_empty_point(self):
        # A marble placed on each shape's solid collides; one placed clear of it
        # does not. This exercises the per-shape collision dispatch.
        solid_at = {
            main.Shape.SPIKE: lambda b: (b.rect.centerx, b.rect.bottom - 4),
            main.Shape.PLATFORM: lambda b: (b.rect.centerx, b.rect.bottom - 4),
            main.Shape.CORNER: lambda b: (b.rect.left + 4, b.rect.centery),
            main.Shape.PEG: lambda b: (b.rect.centerx, b.rect.centery),
            main.Shape.SAWTOOTH: lambda b: (b.rect.left + 5, b.rect.bottom - 4),
            # COMMENTED OUT with the shape itself: CRADLE -> a point on its floor.
            # main.Shape.CRADLE: lambda b: (b.rect.centerx, b.rect.bottom - 4),
        }
        for shape in self._new_shapes():
            block = main.Block(5, 5, shape=shape, scorer=main.Scorer.NONE)
            marble = main.Marble(*solid_at[shape](block))
            self.assertIsNotNone(marble.physics._block_collision(marble, block),
                                 f"{shape} solid point did not collide")
            far = main.Marble(block.rect.centerx, block.rect.top - 200)
            self.assertIsNone(far.physics._block_collision(far, block),
                              f"{shape} collided far from the shape")


    def test_new_shapes_stop_a_falling_marble(self):
        # A marble dropped onto each new shape is caught: it never passes below
        # the block's cell. A sawtooth is a row of teeth with GAPS between them,
        # so it is aimed at a tooth: dropped on the cell's centre it may fall
        # between two teeth, which is the shape doing its job.
        for shape in self._new_shapes():
            block = main.Block(5, 5, shape=shape, scorer=main.Scorer.NONE)
            x = block.rect.centerx
            if shape == main.Shape.SAWTOOTH:
                x = block.rect.left + block.rect.width / (2 * main.SAWTOOTH_TEETH)
            marble = main.Marble(x, block.rect.top - 70)
            for _ in range(300):
                marble.physics.update(marble, main.DT, [block])
                self.assertLess(marble.position[1], block.rect.bottom,
                                f"{shape} let the marble fall through")


    # COMMENTED OUT with the shape itself (user request: "comment out the cradle
    # shape"): the cradle's catch-and-settle test.
    #
    # def test_cradle_catches_and_settles_a_marble(self):
    #     # The cradle's wide floor catches a dropped marble and settles it there.
    #     block = main.Block(5, 5, shape=main.Shape.CRADLE, scorer=main.Scorer.NONE)
    #     marble = main.Marble(block.rect.centerx, block.rect.top - 70)
    #     for _ in range(300):
    #         marble.physics.update(marble, main.DT, [block])
    #     rest_y = block.rect.top + main.CRADLE_FLOOR_DEPTH - marble.radius
    #     self.assertAlmostEqual(marble.position[1], rest_y, delta=1.0)
    #     self.assertLess(abs(marble.velocity[1]), 1.0)


    def test_peg_is_a_small_circle_smaller_than_the_circle_shape(self):
        self.assertEqual(main.PEG_RADIUS, 5)
        self.assertLess(main.PEG_RADIUS, main.GRID_SIZE // 2)
        self.assertLess(main.PEG_RADIUS, main.MARBLE_RADIUS)


    def test_rotated_new_shapes_still_collide(self):
        # The A-key angle (and ROTATE spin) rotates the hitbox: a marble at the
        # image of a solid point under that rotation still collides. This
        # exercises the oriented-rect path (platform) and the rotated-polygon
        # path (spike; the cradle joined it until the shape was commented out).
        for shape, local in ((main.Shape.PLATFORM, (0.5, 0.8)),
                             (main.Shape.SPIKE, (0.5, 0.9))):
            block = main.Block(5, 5, shape=shape, scorer=main.Scorer.NONE)
            block.angle = 90
            px = block.rect.left + local[0] * block.rect.width
            py = block.rect.top + local[1] * block.rect.height
            rx = block.rect.centerx - (py - block.rect.centery)
            ry = block.rect.centery + (px - block.rect.centerx)
            marble = main.Marble(rx, ry)
            self.assertIsNotNone(marble.physics._block_collision(marble, block),
                                 f"{shape} rotated solid did not collide")


    def test_new_effects_were_appended_to_the_effect_order(self):
        # Effects must be APPENDED, never inserted: an effect collision
        # condition is EFFECT_BASE + Effect.ORDER.index(effect), so inserting
        # one would renumber every saved effect condition, card, and collection
        # entry. Sticky (the last effect before this batch) must keep id 12.
        self.assertEqual(main.Effect.ORDER.index(main.Effect.STICKY), 12)
        self.assertEqual(main.Effect.ORDER[-len(self._new_effects()):],
                         list(self._new_effects()))


    def test_repulsor_pushes_a_marble_away_and_black_hole_pulls_it_in(self):
        def drift(effect):
            block = main.Block(5, 5, effect=effect, scorer=main.Scorer.NONE)
            marble = main.Marble(block.rect.centerx, block.rect.top - 40)
            marble.velocity = np.array([0.0, 0.0])
            before = marble.position.copy()
            for _ in range(5):
                marble.physics.update(marble, main.DT, [block])
            return before[1] - marble.position[1]  # up is positive

        self.assertGreater(drift(main.Effect.REPULSOR), 0.0)
        self.assertLess(drift(main.Effect.BLACK_HOLE), 0.0)


    def test_conveyor_carries_a_marble_along_its_belt(self):
        # A marble resting on a conveyor is carried sideways; rotating the block
        # 180 degrees reverses the belt, so it is carried the other way.
        def drift(angle):
            block = main.Block(5, 5, effect=main.Effect.CONVEYOR,
                               scorer=main.Scorer.NONE)
            block.angle = angle
            marble = main.Marble(block.rect.centerx, block.rect.top - main.MARBLE_RADIUS)
            marble.velocity = np.array([0.0, 0.0])
            for _ in range(5):
                marble.physics.update(marble, main.DT, [block])
            return marble.velocity[0]

        self.assertGreater(drift(0), 0.0)
        self.assertLess(drift(180), 0.0)


    def test_conveyor_holds_a_constant_belt_speed_instead_of_accelerating(self):
        # A belt carries the marble at its OWN constant speed: the along-belt
        # speed is set when the marble touches down and then held there, so the
        # marble is never accelerated frame after frame.
        block = main.Block(5, 5, effect=main.Effect.CONVEYOR, scorer=main.Scorer.NONE)
        marble = main.Marble(block.rect.centerx, block.rect.top - main.MARBLE_RADIUS)
        marble.velocity = np.array([0.0, 0.0])
        speeds = []
        for _ in range(120):
            # A long belt: keep the marble on it so the speed can be watched.
            marble.position[0] = block.rect.centerx
            marble.physics.update(marble, main.DT, [block])
            speeds.append(float(marble.velocity[0]))
        self.assertAlmostEqual(speeds[0], main.CONVEYOR_SPEED, delta=10.0)
        self.assertAlmostEqual(speeds[-1], main.CONVEYOR_SPEED, delta=10.0)
        self.assertLessEqual(max(speeds), main.CONVEYOR_SPEED + 0.01,
                             "the belt accelerated the marble past its own speed")


    def test_conveyor_does_not_slow_a_faster_marble_or_scale_with_its_own_mass(self):
        # A belt only adds speed: a marble already moving faster along the belt
        # keeps its own speed, and the belt speed never reads the marble's own
        # mass (a light marble is not flung harder by a belt — the marble-weight
        # trial's factor is a separate thing, see
        # test_marble_weight_trial_scales_accelerators_and_conveyors).
        block = main.Block(5, 5, effect=main.Effect.CONVEYOR, scorer=main.Scorer.NONE)
        marble = main.Marble(block.rect.centerx, block.rect.top - main.MARBLE_RADIUS)
        marble.velocity = np.array([900.0, 0.0])
        marble.mass = 0.35
        marble.effect_mass_mult = 0.5
        marble.physics.update(marble, main.DT, [block])
        self.assertGreater(marble.velocity[0], main.CONVEYOR_SPEED,
                           "the belt slowed a marble that was already faster")


    def test_zipper_is_passable_with_its_arrow_and_solid_against_it(self):
        block = main.Block(5, 5, effect=main.Effect.ZIPPER, scorer=main.Scorer.NONE)
        marble = main.Marble(block.rect.centerx, block.rect.centery)
        # The default arrow points up: travelling up passes straight through...
        marble.velocity = np.array([0.0, -200.0])
        self.assertIsNone(marble.physics._block_collision(marble, block))
        # ...while travelling down (against the arrow) collides.
        marble.velocity = np.array([0.0, 200.0])
        self.assertIsNotNone(marble.physics._block_collision(marble, block))


    def test_zipper_sides_stay_solid_while_moving_along_the_arrow(self):
        # Regression: the gate used to test only the velocity direction, so a
        # marble whose velocity had ANY component along the arrow (one riding a
        # conveyor up, say) was let through the block's solid SIDE and crept out
        # through it a frame at a time. Only the marble-wide door along the
        # arrow is passable.
        block = main.Block(5, 5, effect=main.Effect.ZIPPER, scorer=main.Scorer.NONE)
        for velocity in ((300.0, -20.0), (60.0, -5.0), (0.0, -50.0)):
            marble = main.Marble(block.rect.left - main.MARBLE_RADIUS + 2,
                                 block.rect.centery)
            marble.velocity = np.array(velocity)
            self.assertIsNotNone(
                marble.physics._block_collision(marble, block),
                f"a marble moving {velocity} tunnelled through the zipper's side")
        # The door is still open to a marble in its channel...
        in_door = main.Marble(block.rect.centerx, block.rect.centery)
        in_door.velocity = np.array([0.0, -300.0])
        self.assertIsNone(in_door.physics._block_collision(in_door, block))
        # ...and the closed face stays solid away from the channel.
        for offset in (12, 20):
            off_centre = main.Marble(block.rect.centerx + offset,
                                     block.rect.bottom + main.MARBLE_RADIUS - 2)
            off_centre.velocity = np.array([0.0, -300.0])
            self.assertIsNotNone(
                off_centre.physics._block_collision(off_centre, block),
                f"the zipper door opened {offset}px off centre")


    def test_component_image_of_the_corner_has_no_inner_lines(self):
        # A component/ghost image draws the shape's own outline: the corner's
        # two legs used to be outlined one by one, which drew a seam inside the
        # shape where they overlap. (The cradle was the other half of this test
        # until the shape was commented out.)
        surface = pygame.Surface([main.GRID_SIZE] * 2)

        corner = main.Block(0, 0, shape=main.Shape.CORNER, origin=(0, 0))
        surface.fill(main.BLACK)
        main.ui.draw_block_shape_only(corner, surface)
        self.assertNotEqual(
            surface.get_at((corner.rect.width // 2, corner.rect.height * 3 // 4))[:3],
            main.WHITE, "the corner's legs still show a seam inside the shape")
        self.assertEqual(
            surface.get_at((corner.rect.width // 2, corner.rect.height // 4))[:3],
            main.WHITE, "the corner's L outline is missing")

        # COMMENTED OUT with the shape itself: the same seam check for the
        # cradle's wedges and its flat floor outline.
        # cradle = main.Block(0, 0, shape=main.Shape.CRADLE, origin=(0, 0))
        # surface.fill(main.BLACK)
        # main.ui.draw_block_shape_only(cradle, surface)
        # self.assertNotEqual(
        #     surface.get_at((2, main.CRADLE_FLOOR_DEPTH))[:3], main.WHITE,
        #     "the cradle's wedges still show a seam on the floor slab")
        # self.assertEqual(
        #     surface.get_at((cradle.rect.width // 2, main.CRADLE_FLOOR_DEPTH))[:3],
        #     main.WHITE, "the cradle's flat floor outline is missing")


    def test_phase_grants_a_third_of_a_second_of_no_collisions(self):
        # Touching a phase block arms PHASE_DURATION of phasing, which lets the
        # marble fall straight through a solid wall below it. User request:
        # "Make the 'phantom' trial give 0.3 seconds of phase, and make the
        # 'phase' scorer give the same amount."
        self.assertAlmostEqual(main.PHASE_DURATION, 0.3)
        phase = main.Block(5, 5, effect=main.Effect.PHASE, scorer=main.Scorer.NONE)
        self.assertAlmostEqual(phase.effect_magnitude(main.Effect.PHASE), 0.3)
        wall = main.Block(5, 6, shape=main.Shape.RECT, scorer=main.Scorer.NONE)
        marble = main.Marble(phase.rect.centerx, phase.rect.top - main.MARBLE_RADIUS)
        marble.velocity = np.array([0.0, 300.0])
        for _ in range(2):
            marble.physics.update(marble, main.DT, [phase, wall])
        self.assertAlmostEqual(marble.phase_timer, main.PHASE_DURATION,
                               delta=2 * main.DT + 1e-6)
        # The window is eighteen frames, and the marble clears the wall inside
        # them: once it is spent the marble is solid again.
        window = int(round(main.PHASE_DURATION / main.DT))
        self.assertEqual(window, 18)
        for _ in range(window):
            marble.physics.update(marble, main.DT, [phase, wall])
        self.assertGreater(marble.position[1], wall.rect.bottom,
                           "a phasing marble did not pass through the wall")
        self.assertAlmostEqual(marble.phase_timer, 0.0, places=6)


    def test_phase_does_not_rearm_while_the_marble_stays_on_the_block(self):
        # A phase block may not grant another phase until the marble is clear of
        # it, so a marble that stays on it can't phase forever.
        block = main.Block(5, 5, effect=main.Effect.PHASE, scorer=main.Scorer.NONE)
        marble = main.Marble(block.rect.centerx, block.rect.centery)
        marble.phase_block = block
        marble.phase_timer = 0.0
        marble.velocity = np.array([0.0, 0.0])
        for _ in range(30):
            marble.physics.update(marble, main.DT, [block])
            self.assertEqual(marble.phase_timer, 0.0)


    def test_physics_records_the_arrival_velocity_of_a_contact(self):
        # The splitter reflects the velocity the marble ARRIVED with, so the
        # first record of a contact must survive the rest of the frame (later
        # sub-steps re-collide with an already-stopped velocity).
        block = main.Block(4, 4, scorer=main.Scorer.NONE)
        marble = main.Marble(block.rect.centerx, block.rect.top - 60)
        marble.velocity = np.array([0.0, 400.0])
        for _ in range(60):
            marble.physics.update(marble, main.DT, [block])
            if block in marble.collisions_this_tick:
                break
        self.assertIn(block, marble.collisions_this_tick)
        incoming = marble.contact_incoming.get(block)
        self.assertIsNotNone(incoming)
        self.assertGreater(float(incoming[1]), 50.0)
        self.assertIn(block, marble.contact_normals)


    def test_splitter_copy_is_the_reversed_reflection_of_the_marble(self):
        block = main.Block(5, 5, effect=main.Effect.SPLITTER, scorer=main.Scorer.NONE)
        marble = self._add_marble((block.rect.centerx,
                                   block.rect.top - main.MARBLE_RADIUS))
        # By the time the splitter fires the collision response has already
        # stopped the marble, so the copy reflects the velocity it ARRIVED with.
        arrived = np.array([60.0, 200.0])
        marble.velocity = np.array([0.0, 0.0])
        normal = np.array([0.0, -1.0])  # the floor normal of the block below
        marble.contact_normals = {block: normal}
        marble.contact_incoming = {block: arrived}
        copy = self.game._split_marble(marble, block)
        self.assertIsNotNone(copy)
        self.assertIsInstance(copy, main.Marble)
        self.assertEqual(len(self.game.marbles), 2)
        expected = -arrived + 2.0 * float(np.dot(arrived, normal)) * normal
        self.assertTrue(np.allclose(copy.velocity, expected),
                        f"copy velocity {copy.velocity} != {expected}")
        # The copy keeps the marble's speed and look, and starts where it was.
        self.assertAlmostEqual(float(np.linalg.norm(copy.velocity)),
                               float(np.linalg.norm(arrived)), places=6)
        self.assertEqual(copy.marble_type, marble.marble_type)
        self.assertTrue(np.allclose(copy.position, marble.position))
        # A copy differs from the original (it is not the same object) and the
        # original is left alone.
        self.assertIsNot(copy, marble)
        self.assertTrue(np.allclose(marble.velocity, np.array([0.0, 0.0])))


    def test_splitter_stops_splitting_at_the_marble_cap(self):
        block = main.Block(5, 5, effect=main.Effect.SPLITTER, scorer=main.Scorer.NONE)
        marble = self._add_marble((block.rect.centerx, block.rect.top - 10))
        for _ in range(main.MAX_MARBLES + 4):
            self.game._split_marble(marble, block)
        self.assertEqual(len(self.game.marbles), main.MAX_MARBLES)
        self.assertIsNone(self.game._split_marble(marble, block))


    def test_splitter_block_splits_the_marble_on_a_fresh_touch(self):
        block = main.Block(5, 5, effect=main.Effect.SPLITTER, scorer=main.Scorer.NONE)
        self.game.grid[(5, 5)] = block
        self.game.run_active = True
        marble = self._add_marble((block.rect.centerx,
                                   block.rect.top - main.MARBLE_RADIUS))
        marble.velocity = np.array([0.0, 100.0])
        marble.collisions_last_tick = []
        marble.collisions_this_tick = [block]
        self.game._handle_block_contacts([block])
        self.assertEqual(len(self.game.marbles), 2)
        self.assertEqual(block.triggers_left, block.trigger_limit - 1)


    def test_bump_shape_is_a_half_disc_dome(self):
        # The bump is a first-class shape: named, described, priced, drawing
        # both ways, and a member of a match group that builds a card — the
        # same treatment as the other shapes.
        shape = main.Shape.BUMP
        self.assertIn(shape, main.Shape.ORDER)
        self.assertNotEqual(main.Shape.name(shape), "Unknown")
        self.assertTrue(main.shape_description(shape))
        self.assertGreater(main.COMPONENT_PRICES[(main.Component.SHAPE, shape)], 0)
        group = main.match_group_for_shape(shape)
        self.assertIsNotNone(group)
        self.assertIn(shape, group[1])
        self.assertGreaterEqual(main.match_group_card(group, main.Scorer.MULT_ADD),
                                components.MATCH_GROUP_CARD_OFFSET)
        for borders in (True, False):
            prev = main.BLOCK_BORDERS_ON
            main.BLOCK_BORDERS_ON = borders
            try:
                surface = pygame.Surface([main.GRID_SIZE] * 2)
                block = main.Block(0, 0, shape=shape, scorer=main.Scorer.CHIPS_ADD,
                                   origin=(0, 0))
                block.draw(surface)
                main.ui.draw_block_shape_only(
                    main.Block(0, 0, shape=shape, origin=(0, 0)), surface)
            finally:
                main.BLOCK_BORDERS_ON = prev


    def test_bump_dome_sits_on_the_cell_bottom_edge(self):
        block = main.Block(5, 5, shape=main.Shape.BUMP, scorer=main.Scorer.NONE)
        pts = block.get_bump_points
        self.assertAlmostEqual(max(p[1] for p in pts), block.rect.bottom, delta=0.01)
        self.assertAlmostEqual(min(p[1] for p in pts),
                               block.rect.bottom - main.GRID_SIZE / 2, delta=1.0)
        self.assertAlmostEqual(min(p[0] for p in pts), block.rect.left, delta=1.0)
        self.assertAlmostEqual(max(p[0] for p in pts), block.rect.right, delta=1.0)


    def test_bump_is_solid_in_the_dome_and_empty_above_it(self):
        block = main.Block(5, 5, shape=main.Shape.BUMP, scorer=main.Scorer.NONE)
        apex_y = block.rect.bottom - main.GRID_SIZE // 2
        on_dome = main.Marble(block.rect.centerx + 8, apex_y + 4)
        self.assertIsNotNone(on_dome.physics._block_collision(on_dome, block))
        above = main.Marble(block.rect.centerx, apex_y - main.MARBLE_RADIUS - 2)
        self.assertIsNone(above.physics._block_collision(above, block))


    def test_bump_sheds_an_off_center_marble_sideways(self):
        # A marble landing off the crown slides down the dome instead of staying
        # put; one balanced exactly on the crown rests there (the dome is
        # symmetric), but neither ever falls through the bump.
        block = main.Block(5, 5, shape=main.Shape.BUMP, scorer=main.Scorer.NONE)
        crown = block.rect.bottom - main.GRID_SIZE // 2 - main.MARBLE_RADIUS
        marble = main.Marble(block.rect.centerx + 3, crown)
        for _ in range(120):
            marble.physics.update(marble, main.DT, [block])
        self.assertGreater(abs(marble.position[0] - block.rect.centerx), 5.0)
        balanced = main.Marble(block.rect.centerx, crown)
        for _ in range(120):
            balanced.physics.update(balanced, main.DT, [block])
        self.assertLess(balanced.position[1], block.rect.bottom)


    @unittest.skipUnless(hasattr(main, "Condition"), CONDITIONS_COMMENTED_OUT)
    def test_pillar_plus_chips_scales_proportionally_per_column_block(self):
        # Fullest Column (Pillar) has ratio 0.25, so +Chips pays round(0.25*30)
        # = +8 chips per block in the fullest column at the start of the run.
        value = main.condition_scorer_card(main.Condition.FULLEST_COLUMN,
                                           main.Scorer.CHIPS_ADD)
        self.assertEqual(main.Card.name(value), "Pillar +Chips")
        self.game.cards.append(main.CardItem(value, 40))
        for i in range(3):
            self.game.grid[(2, i)] = main.Block(2, i)
        self.game.score_chips = 0
        self.game._apply_cards()
        self.assertEqual(self.game.score_chips, 8 * 3)


    def test_same_block_xmult_triggers_multiply(self):
        # A Sharp block (x3) with trigger limit 2 fires twice, and BOTH factors
        # land where they fire: a scorer pays its xMult on the touch (see
        # Game._apply_xmult_now), so the second trigger still compounds into
        # 3 x 3 = 9.
        self.game.score_mult = 1
        self.game.run_active = True
        block = main.Block(0, 0, scorer=main.Scorer.SHARP, trigger_limit=2)
        factor = block.scorer_amount
        self.assertEqual(block.triggers_left, 2)
        # One marble takes both triggers, so both factors land on the same
        # marble's mult (the score is per marble — see Game.score_chips).
        marble = self._add_marble()
        for _ in range(2):
            marble.collisions_this_tick = [block]
            self.game._handle_block_contacts([block])
            self.assertEqual(self.game.run_xmult_pending, 1.0)   # never banked
        self.assertEqual(block.triggers_left, 0)
        self.assertAlmostEqual(self.game.score_mult, factor ** 2)


    def test_different_blocks_xmult_apply_separately(self):
        # Two different Sharp blocks each pay their own factor where they are
        # touched, so the multiplier compounds across them.
        self.game.score_mult = 1
        self.game.run_active = True
        factor = None
        # One marble touches both blocks in turn, so the two factors compound on
        # the same marble (see Game.score_chips).
        marble = self._add_marble()
        for _ in range(2):
            block = main.Block(0, 0, scorer=main.Scorer.SHARP)
            factor = block.scorer_amount
            marble.collisions_this_tick = [block]
            self.game._handle_block_contacts([block])
        self.assertAlmostEqual(self.game.score_mult, factor ** 2)
        self.assertEqual(self.game.run_xmult_pending, 1.0)


    @unittest.skipUnless(hasattr(main.Card, "JOKER"), NAMED_CARDS_GONE)
    def test_wrecking_ball_bonus_grows_when_fragile_block_breaks(self):
        # Each fragile block break adds 10 to the run's mult gain (applied to
        # the current run live) and pops its particle near the block. It only
        # becomes permanent after a run (user request: "wrecking ball: +10 mult
        # instead of +3").
        self.game.cards.append(main.CardItem(main.Card.WRECKING_BALL, 30))
        self._seat_cards()
        block = main.Block(0, 0, effect=main.Effect.FRAGILE)
        self.game.score_mult = 1
        self.game.run_active = True
        self.game._on_fragile_broken(block)
        self.assertEqual(self.game.wrecking_run_gain[main.Scorer.MULT_ADD], 10)
        self.assertEqual(self.game.wrecking_bonus[main.Scorer.MULT_ADD], 0)  # not committed
        self.assertEqual(self.game.score_mult, 11)
        p = self.game.score_particles[0]
        self.assertEqual(p.text, "10")
        self.assertEqual(p.color, main.BLUE)
        self.assertEqual((p.x, p.y), (block.rect.centerx, block.rect.centery))


    @unittest.skipUnless(hasattr(main.Card, "JOKER"), NAMED_CARDS_GONE)
    def test_fragile_break_sets_flag_and_grows_wrecking_ball_in_update(self):
        # A real physics shatter marks the block; the game's update() then
        # tracks the wrecking ball's run gain and spawns its particle at the
        # block.
        self.game.cards.append(main.CardItem(main.Card.WRECKING_BALL, 30))
        self._seat_cards()
        block = main.Block(5, 8, shape=main.Shape.RECT, effect=main.Effect.FRAGILE,
                           scorer=main.Scorer.NONE)
        marble = main.Marble(block.rect.left - 10, block.rect.top - main.MARBLE_RADIUS)
        marble.velocity = np.array([400.0, 0.0])
        self.game.grid[(5, 8)] = block
        self.game.marbles.append(marble)
        self.game.run_active = True
        for _ in range(40):
            self.game.update()
            if self.game.wrecking_run_gain[main.Scorer.MULT_ADD] >= 10:
                break
        self.assertEqual(block.shape, main.Shape.NONE)  # the block shattered
        self.assertEqual(self.game.wrecking_run_gain[main.Scorer.MULT_ADD], 10)
        self.assertEqual(self.game.wrecking_bonus[main.Scorer.MULT_ADD], 0)
        p = self.game.score_particles[0]
        self.assertEqual((p.x, p.y), (block.rect.centerx, block.rect.centery))


    def test_key_during_post_run_does_not_undo_the_run(self):
        self.game.cash = 100
        self._complete_run(10000)
        self.assertTrue(self.game.awaiting_after_run)

        self._press(main.pygame.K_t)  # no key undoes a finished run any more

        self.assertEqual(self.game.run_results, [True])
        self.assertEqual(self.game.runs_cleared, 1)
        self.assertGreater(self.game.cash, 100)
        self.assertTrue(self.game.awaiting_after_run)
        self.assertTrue(self.game.run_complete)


    def test_placing_block_during_post_run_continues_instead(self):
        self.game.toolbox.items.clear()
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 10, 20, "B")
        self.game.toolbox.add(block)
        self.game._equip_block(block)
        self.game.cash = 100
        self._complete_run(10000)
        self.assertTrue(self.game.awaiting_after_run)

        self._click(self._grid_pos(1, 1))  # a click during the post-run state

        # The click moves the finished run on (see _continue_run), and nothing
        # is placed: the run that just ended is committed, not undone.
        self.assertFalse(self.game.awaiting_after_run)
        self.assertEqual(self.game.run_results, [True])
        self.assertNotIn((1, 1), self.game.grid)


    def test_y_key_gives_up_on_an_active_level(self):
        # A level cannot be LOST by playing, so Y abandons it at any time and
        # the level counts as lost; the next level is laid out in the same press
        # (user request: "the only thing y should do is move on to the next
        # level").
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.reset_run(False)
        self.assertTrue(self.game.run_active)

        self._press(main.pygame.K_y)

        self.assertFalse(self.game.run_active)
        self.assertFalse(self.game.awaiting_after_run)
        self.assertEqual(self.game.run_results, [False])
        self.assertEqual(self.game.failed_runs, 1)
        self.assertEqual(self.game.run_number, 1)


    def test_y_key_continues_after_run_completes(self):
        # Y is the CONTINUE key: after a run finishes it advances to the next
        # run WITHOUT retrying first (the run result is kept).
        self.game.cash = 100
        self.game.run_time = main.TIME_IDEAL
        self._complete_run(10000)
        self.assertTrue(self.game.awaiting_after_run)

        self._press(main.pygame.K_y)

        self.assertEqual(self.game.run_number, 1)
        self.assertEqual(self.game.required_score, main.REQUIRED_SCORES[1])
        self.assertEqual(self.game.run_results, [True])  # not retried
        self.assertEqual(self.game.runs_cleared, 1)
        self.assertFalse(self.game.awaiting_after_run)
        self.assertFalse(self.game.run_complete)


    def test_singularity_makes_marble_gain_mass_linearly(self):
        # The Singularity TRIAL grows the marble's mass at a constant rate per
        # second, so it falls ever faster over the run.
        self.game.trials_enabled = True
        self.game.current_trial = main.Trial.SINGULARITY
        marble = self._add_marble()
        self.game.run_active = True
        before = marble.mass
        for _ in range(60):  # 60 frames = 1 second at DT
            self.game.update()
        self.assertGreater(marble.mass, before)
        self.assertAlmostEqual(marble.mass, before + main.SINGULARITY_MASS_GROWTH, places=2)


    def test_mass_stays_constant_without_singularity(self):
        # Without the Singularity trial the marble's mass never changes.
        self.game.trials_enabled = True
        self.game.current_trial = main.Trial.DEAD_ZONE
        marble = self._add_marble()
        self.game.run_active = True
        for _ in range(60):
            self.game.update()
        self.assertEqual(marble.mass, main.MARBLE_MASS)


    def test_reset_run_blocked_while_awaiting_choice(self):
        self._complete_run(10000)
        self.assertTrue(self.game.awaiting_after_run)
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)

        self.assertFalse(self.game.reset_run())

        self.assertTrue(self.game.run_complete)  # still waiting for the choice


    def test_effect_descriptions_state_the_final_magnitude_alone(self):
        # An effect states its own magnitude — the FINAL number it gives — and
        # nothing beside it: the roll's deviation is the info box's Magnitudes
        # row's business now (user request: "only show an item's FINAL magnitude
        # that it actually gives when triggered, after all modifiers to the
        # magnitude have been applied").
        strong = main.effect_description(main.Effect.PISTON, 1800)
        self.assertEqual(strong,
                         "Launches marbles at 1800 px/s along its surface.")
        weak = main.effect_description(main.Effect.PISTON, 900)
        self.assertIn("900 px/s along its surface.", weak)
        average = main.effect_description(main.Effect.BLACK_HOLE)
        self.assertIn("3000 px/s^2 of gravity, stronger up close", average)
        for effect in main.Effect.ORDER:
            with self.subTest(effect=main.Effect.name(effect)):
                self.assertNotRegex(
                    main.effect_description(effect, 42),
                    r"\([+-]?\d+(\.\d+)?\)")
        # An on/off effect has no magnitude to report.
        self.assertNotIn("average", main.effect_description(main.Effect.FRAGILE))
        self.assertEqual(main.effect_description(main.Effect.FRAGILE),
                         "Shatters into a no-hitbox field after a marble touches it and leaves.")


    def test_an_unrolled_effect_piece_reads_the_average_not_zero(self):
        # A piece built without a magnitude (an old save, or code that predates
        # the roll) is the average-strength piece, and says so.
        piece = main.Component.effect_component(main.Effect.REPULSOR)
        average = main.Effect.MAGNITUDE[main.Effect.REPULSOR]
        self.assertEqual(piece.effect_magnitude, average)
        rows = dict(self.game._describe_item(piece))
        self.assertIn(f"{average:g} px/s^2 of force", rows["Effect - Repulsor"])
        self.assertNotIn(" 0 px/s", rows["Effect - Repulsor"])
        self.assertNotIn(" 0 px/s", main.effect_description(main.Effect.REPULSOR, 0))
        self.assertIn(f"{average:g} px/s^2 of force",
                      main.effect_description(main.Effect.REPULSOR, 0))
        # A stored 0 can never shadow the average on a block either.
        block = main.Block(0, 0, effect=main.Effect.REPULSOR,
                           effects=[main.Effect.REPULSOR],
                           effect_amounts={main.Effect.REPULSOR: 0})
        self.assertEqual(block.effect_magnitude(main.Effect.REPULSOR),
                         main.Effect.MAGNITUDE[main.Effect.REPULSOR])
        # An on/off effect is still zero, and states no magnitude at all.
        fragile = main.Component.effect_component(main.Effect.FRAGILE)
        self.assertEqual(fragile.effect_magnitude, 0)
        self.assertNotIn("(", main.effect_description(main.Effect.FRAGILE, 0))


    def test_effect_magnitudes_round_trip_through_a_save(self):
        self.game.cash = 100
        self.game.save_slot = 1
        placed = main.Block(2, 2, shape=main.Shape.RECT,
                            effects=[main.Effect.PISTON],
                            effect_amounts={main.Effect.PISTON: 1800},
                            scorer=main.Scorer.CHIPS_ADD, scorer_amount=45)
        self.game.grid[(2, 2)] = placed
        self.game.shop.items.clear()
        self.game.shop.items.append(main.BlockItem(
            0, 0, main.Shape.RECT, main.Effect.NONE, main.Scorer.CHIPS_ADD, 45, 99,
            "Rect +Chips", effects=[main.Effect.BLACK_HOLE],
            effect_amounts={main.Effect.BLACK_HOLE: 3900}))

        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(save_system, "SAVES_DIR",
                                  os.path.join(tmp, "saves")):
            save_system.save_game(self.game)
            fresh = main.Game()
            fresh.save_slot = self.game.save_slot
            save_system.load_slot(fresh, self.game.save_slot)

        restored = fresh.grid[(2, 2)]
        self.assertEqual(restored.effect_magnitude(main.Effect.PISTON), 1800)
        self.assertEqual(restored.scorer_amount, 45)
        offer = next(i for i in fresh.shop.items if getattr(i, "kind", None) == "block")
        self.assertEqual(offer.effect_magnitude(main.Effect.BLACK_HOLE), 3900)
        self.assertEqual(offer.scorer_amount, 45)


    def test_upgrade_trigger_limit_deducts_cash_and_raises_limit(self):
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE, main.Scorer.CHIPS_ADD,
                               10, 50, "Rect +Chips", trigger_limit=1)
        self.game.toolbox.items.append(block)
        self.game.selected_toolbox_item = block
        self.game.cash = 1000
        cost = self.game._trigger_upgrade_cost(block)

        self.game._upgrade_trigger_limit()

        self.assertEqual(block.trigger_limit, 2)
        self.assertEqual(block.trigger_paid, cost)
        self.assertEqual(self.game.cash, 1000 - cost)


    def test_upgrade_trigger_limit_requires_cash(self):
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE, main.Scorer.CHIPS_ADD,
                               10, 50, "Rect +Chips")
        self.game.toolbox.items.append(block)
        self.game.selected_toolbox_item = block
        self.game.cash = 0

        self.game._upgrade_trigger_limit()

        self.assertEqual(block.trigger_limit, 1)
        self.assertTrue(self.game.shop_message)


    def test_upgrade_trigger_limit_only_for_blocks(self):
        comp = self._place_shop_offer(main.Component.SHAPE)
        self.game.selected_toolbox_item = comp
        self.game.cash = 1000

        self.game._upgrade_trigger_limit()

        self.assertEqual(self.game.cash, 1000)  # no charge: components aren't blocks


    def test_place_block_at_refuses_locked_cells_and_empty_hands(self):
        # Nothing selected: no block, no exception.
        self.game._clear_toolbox_selection()
        self.assertFalse(self.game._place_block_at(2, 2))
        self.assertIsNone(self.game.grid.get((2, 2)))

        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.CHIPS_ADD, 30, 20, "Rect +Chips")
        self.game.toolbox.add(item)
        self.game._equip_block(item)
        self.game.unlocked_cells.discard((2, 2))

        self.assertFalse(self.game._place_block_at(2, 2))  # a locked square
        self.assertIsNone(self.game.grid.get((2, 2)))
        # Out-of-bounds cells never place either.
        self.assertFalse(self.game._place_block_at(-1, 0))
        self.assertFalse(self.game._place_block_at(main.GRID_WIDTH, 0))
        self.assertFalse(self.game._place_block_at(0, main.GRID_HEIGHT))


    def test_place_block_at_swaps_out_whatever_stood_in_the_cell(self):
        # Row 4 is clear of the HUD's floating panels (see Game.hud_panel_at).
        old = self._place_priced_block(2, 4, 40)  # a $40 block already standing
        self.game.cash = 0
        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.CHIPS_ADD, 30, 9, "Rect +Chips")
        self.game.toolbox.add(item)
        self.game._equip_block(item)

        self.assertTrue(self.game._place_block_at(2, 4))

        placed = self.game.grid[(2, 4)]
        self.assertIsNot(placed, old)
        self.assertEqual(placed.resale_price, 9)
        # The block it displaced came back to the toolbox at ITS own price.
        self.assertTrue(any(getattr(i, "price", None) == 40
                            for i in self.game.toolbox.items))


    def test_place_block_at_moves_a_placed_block_out_of_its_old_cell(self):
        placed = self._place_priced_block(2, 4, 7)
        self.game._select_placed_block(placed)

        self.assertTrue(self.game._place_block_at(3, 4))

        self.assertNotIn((2, 4), self.game.grid)
        moved = self.game.grid[(3, 4)]
        self.assertEqual(moved.scorer, placed.scorer)
        self.assertEqual(moved.resale_price, 7)  # the price travels with it
        self.assertNotIn(placed, self.game.toolbox.items)  # not also refunded


    def test_moving_a_random_block_keeps_the_reward_it_rolled(self):
        # A move rebuilds the block in its new cell (see _place_block_at), and
        # a Random block's reward is rolled ONCE per run and kept on the block
        # (see _roll_run_random_outputs) — so the roll has to travel with it.
        # The 0.9 draw below would pay +0.3 xMult if the block rolled again;
        # the OLD reward (+5 mult) is what must come out.
        block = main.Block(1, 1, scorer=main.Scorer.RANDOM)
        self.game.grid[(1, 1)] = block
        block.random_rolls = {"reward": 1, "scorer": main.Scorer.RANDOM,
                              "run": self.game.run_number}
        self.game._select_placed_block(block)

        self.assertTrue(self.game._place_block_at(4, 5))

        moved = self.game.grid[(4, 5)]
        self.assertIsNot(moved, block)              # the move really rebuilt it
        self.assertEqual(moved.random_rolls["reward"], 1)
        self.game.score_mult = 1
        self._touch_block(moved, random_value=0.9)
        self.assertEqual(self.game.score_mult, 1 + 5)


    def test_erasing_and_replacing_a_random_block_keeps_the_reward(self):
        # Erasing a block puts it back in the toolbox (see _refund_block) and
        # putting it down again is a move by another route: the roll rides on
        # the toolbox item, so the reward is the one the run already chose.
        block = main.Block(1, 1, scorer=main.Scorer.RANDOM)
        self.game.grid[(1, 1)] = block
        block.random_rolls = {"reward": 0, "scorer": main.Scorer.RANDOM,
                              "run": self.game.run_number}

        self.game._erase_block_at(1, 1)
        item = self.game.toolbox.items[-1]
        self.assertEqual(item.random_rolls["reward"], 0)
        self.game._equip_block(item)
        self.assertTrue(self.game._place_block_at(4, 5))

        placed = self.game.grid[(4, 5)]
        self.game.score_chips = 0
        self._touch_block(placed, random_value=0.9)
        self.assertEqual(self.game.score_chips, 35)   # +35 chips, not xMult


    def test_moving_a_lucky_block_keeps_both_of_its_rolls(self):
        # Lucky rolls two independent outcomes; a move must carry both, so a
        # block that rolled "no mult, yes cash" keeps paying the $40 without the
        # +20 mult the patched 0.0 draw would have granted.
        block = main.Block(1, 1, scorer=main.Scorer.LUCKY)
        self.game.grid[(1, 1)] = block
        block.random_rolls = {"mult": False, "cash": True,
                              "scorer": main.Scorer.LUCKY,
                              "run": self.game.run_number}
        self.game._select_placed_block(block)
        self.assertTrue(self.game._place_block_at(4, 5))

        moved = self.game.grid[(4, 5)]
        self.game.score_mult = 0
        self.game.cash = 100
        self._touch_block(moved, random_value=0.0)
        self.assertEqual(self.game.score_mult, 0)       # the mult roll said no
        self.assertEqual(self.game.cash, 100 + 40)      # the cash roll said yes


    def test_a_new_random_block_still_rolls_its_own_reward(self):
        # The carried roll is the block's OWN: a freshly placed Random block
        # (a shop buy, a grant, an assembly) has none, so it rolls on its first
        # trigger as it always did.
        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.RANDOM, 0, 20, "Rect Random")
        self.game.toolbox.add(item)
        self.game._equip_block(item)
        self.assertTrue(self.game._place_block_at(4, 5))

        placed = self.game.grid[(4, 5)]
        self.assertFalse(getattr(placed, "random_rolls", None))
        self.game.score_mult = 1
        self._touch_block(placed, random_value=0.9)    # 0.9 -> the xMult reward
        self.assertAlmostEqual(self.game.score_mult,
                               1 + main.MAGNITUDES.RANDOM_XMULT)
        self.assertEqual(self.game.run_xmult_pending, 1.0)


    def test_a_carried_roll_does_not_survive_into_the_next_run(self):
        # The roll is tagged with the run it belongs to, so keeping it across a
        # move must not make it permanent: the next run rolls the block fresh
        # like every other random output (see _roll_run_random_outputs).
        block = main.Block(1, 1, scorer=main.Scorer.RANDOM)
        self.game.grid[(1, 1)] = block
        block.random_rolls = {"reward": 0, "scorer": main.Scorer.RANDOM,
                              "run": self.game.run_number}
        self.game._select_placed_block(block)
        self.assertTrue(self.game._place_block_at(4, 5))
        moved = self.game.grid[(4, 5)]

        self.game.run_number += 1          # the run advances
        with mock.patch.object(self.game.run_rng, "random", return_value=0.9):
            self.game._roll_run_random_outputs()
        self.assertEqual(moved.random_rolls["reward"], 2)   # re-rolled: xMult


    def test_moving_a_block_keeps_its_remaining_triggers(self):
        # Placing a FRESH block is where its triggers are handed out; moving one
        # is not a fresh placement, so a half-spent block stays half spent
        # instead of being refilled by a nudge (see _place_block_at).
        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.CHIPS_ADD, 10, 20, "Rect +Chips",
                              trigger_limit=3)
        self.game.toolbox.add(item)
        self.game._equip_block(item)
        self.assertTrue(self.game._place_block_at(1, 1))
        placed = self.game.grid[(1, 1)]
        self.assertEqual(placed.triggers_left, 3)   # a fresh block is dealt one

        placed.triggers_left = 1
        self.game._select_placed_block(placed)
        self.assertTrue(self.game._place_block_at(4, 5))
        self.assertEqual(self.game.grid[(4, 5)].triggers_left, 1)

        # A SPENT block stays spent: 0 is a real count, not "no value yet".
        spent = self.game.grid[(4, 5)]
        spent.triggers_left = 0
        self.game._select_placed_block(spent)
        self.assertTrue(self.game._place_block_at(6, 6))
        self.assertEqual(self.game.grid[(6, 6)].triggers_left, 0)

        # A carried count never exceeds the limit the block has NOW (Concert
        # may have been sold since the count was handed out).
        topped_up = self.game.grid[(6, 6)]
        topped_up.trigger_limit = 1
        topped_up.triggers_left = 2
        self.game._select_placed_block(topped_up)
        self.assertTrue(self.game._place_block_at(8, 8))
        self.assertEqual(self.game.grid[(8, 8)].triggers_left, 1)


    def test_erasing_and_replacing_a_block_keeps_its_remaining_triggers(self):
        # Putting an erased block back down is a move by another route, so its
        # remaining triggers ride on the toolbox item too (see _refund_block).
        block = main.Block(1, 1, scorer=main.Scorer.CHIPS_ADD, scorer_amount=10,
                           trigger_limit=3)
        block.triggers_left = 1
        self.game.grid[(1, 1)] = block

        self.game._erase_block_at(1, 1)
        item = self.game.toolbox.items[-1]
        self.assertEqual(item.triggers_left, 1)
        self.game._equip_block(item)
        self.assertTrue(self.game._place_block_at(4, 5))
        self.assertEqual(self.game.grid[(4, 5)].triggers_left, 1)


    def test_starting_a_run_hands_every_block_its_triggers_back(self):
        # The carried count only lives in the build state: starting a run (or
        # restarting it) is what deals a fresh set (see reset_run).
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        block = main.Block(1, 1, scorer=main.Scorer.CHIPS_ADD, scorer_amount=10,
                           trigger_limit=3)
        block.triggers_left = 0
        self.game.grid[(1, 1)] = block
        self.game._select_placed_block(block)
        self.assertTrue(self.game._place_block_at(4, 5))
        self.assertEqual(self.game.grid[(4, 5)].triggers_left, 0)

        self.assertTrue(self.game.reset_run())
        self.assertEqual(self.game.grid[(4, 5)].triggers_left, 3)


    def test_restarting_a_roll_hands_every_block_its_triggers_back(self):
        # User request: "on restarting a roll by pressing r, refill all block
        # triggers." R puts the board back to the roll's start, but the triggers
        # are a FRESH set: the ones earlier rolls of the run had already spent
        # come back too, which the rewind on its own would not do (the snapshot
        # remembers the roll beginning with 0 left).
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        block = main.Block(1, 1, scorer=main.Scorer.CHIPS_ADD, scorer_amount=10,
                           trigger_limit=3)
        plain = main.Block(2, 1, scorer=main.Scorer.MULT_ADD, scorer_amount=4)
        self.game.grid[(1, 1)] = block
        self.game.grid[(2, 1)] = plain
        self.assertTrue(self.game.reset_run())
        # An earlier roll of the run spent both blocks, and this roll began on
        # the board that roll left behind.
        block.triggers_left = 0
        plain.triggers_left = 0
        self.game._roll_undo = self.game._roll_snapshot()
        self.game._roll_undo_done = False

        self.assertTrue(self.game.reset_roll())

        self.assertEqual(block.triggers_left, 3)   # its own limit came back
        self.assertEqual(plain.triggers_left, 1)   # ...and a plain block's one
        self.assertIn("triggers back", self.game.shop_message)


    def test_upgraded_block_scores_multiple_times_per_run(self):
        block = main.Block(0, 0, shape=main.Shape.RECT, effect=main.Effect.NONE,
                           scorer=main.Scorer.CHIPS_ADD, scorer_amount=10, trigger_limit=2)
        marble = self._add_marble()  # already appends to self.game.marbles
        self.game.run_active = True
        self.game.score_chips = 0

        # Touch, leave, and touch again: each edge scores (limit 2 -> twice).
        marble.collisions_this_tick = [block]
        marble.collisions_last_tick = []
        self.game._handle_block_contacts([block])
        self.assertEqual(self.game.score_chips, 10)

        marble.collisions_this_tick = []
        marble.collisions_last_tick = [block]
        self.game._handle_block_contacts([block])

        marble.collisions_this_tick = [block]
        marble.collisions_last_tick = []
        self.game._handle_block_contacts([block])

        self.assertEqual(self.game.score_chips, 20)
        self.assertEqual(block.triggers_left, 0)


    def test_block_effect_property_returns_first_effect(self):
        block = main.Block(0, 0, shape=main.Shape.RECT, scorer=main.Scorer.NONE,
                           effects=[main.Effect.BOUNCY, main.Effect.PISTON])
        self.assertEqual(block.effect, main.Effect.BOUNCY)
        self.assertEqual(block.effects, [main.Effect.BOUNCY, main.Effect.PISTON])
        self.assertTrue(block.has_effect(main.Effect.BOUNCY))
        self.assertTrue(block.has_effect(main.Effect.PISTON))
        self.assertFalse(block.has_effect(main.Effect.GRAVITY))


    def test_block_without_effects_falls_back_to_none(self):
        block = main.Block(0, 0, shape=main.Shape.RECT, effect=main.Effect.NONE,
                           scorer=main.Scorer.NONE)
        self.assertEqual(block.effect, main.Effect.NONE)
        self.assertEqual(block.effects, [main.Effect.NONE])


    def test_blockitem_effect_property_returns_first_effect(self):
        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.BOUNCY,
                              main.Scorer.CHIPS_ADD, 10, 20, "B",
                              effects=[main.Effect.BOUNCY, main.Effect.PISTON])
        self.assertEqual(item.effect, main.Effect.BOUNCY)
        self.assertEqual(item.effects, [main.Effect.BOUNCY, main.Effect.PISTON])
        self.assertTrue(item.has_effect(main.Effect.PISTON))


    def test_random_effect_count_is_bounded(self):
        counts = [main.random_effect_count() for _ in range(800)]
        self.assertTrue(all(0 <= c <= len(main.Effect.REAL_ORDER) for c in counts))
        self.assertIn(0, counts)
        self.assertIn(1, counts)
        self.assertIn(2, counts)


    def test_random_effect_count_geometric_distribution(self):
        random.seed(1234)
        trials = 40000
        observed = {}
        for _ in range(trials):
            c = main.random_effect_count()
            observed[c] = observed.get(c, 0) + 1
        # A quarter of blocks are plain walls, then 5/6 of the rest carry one
        # effect (~0.625), 1/6 of those a second (~0.10), 1/6 of those a third
        # (~0.017)... The average is AVERAGE_BLOCK_EFFECTS, 0.9: 60% of the 1.5
        # a random block used to roll (user request: "make blocks from block
        # packs have 60% as many effects on average").
        self.assertAlmostEqual(main.components.AVERAGE_BLOCK_EFFECTS, 0.9)
        self.assertAlmostEqual(observed.get(0, 0) / trials, 0.25, delta=0.02)
        self.assertAlmostEqual(observed.get(1, 0) / trials, 0.625, delta=0.02)
        self.assertLess(observed.get(2, 0) / trials, 0.15)
        mean = sum(count * seen for count, seen in observed.items()) / trials
        self.assertAlmostEqual(mean, main.components.AVERAGE_BLOCK_EFFECTS,
                               delta=0.03)
        # Fewer blocks with more effects.
        self.assertGreater(observed.get(1, 0), observed.get(2, 0))
        self.assertGreater(observed.get(2, 0), observed.get(3, 0))


    def test_a_random_block_is_v2_a_fifth_of_the_time(self):
        # User request: "the chance that a random block is v2 [is] 0.2 ... the
        # chance that a block is v3 should be 0.2x that of v2, or 0.04, and so
        # on, with each extra trigger being 0.2x less common than before." A
        # block's version IS its trigger limit (1 + RETRIGGERABLE stacks), so
        # the roll hands out the extra triggers.
        self.assertAlmostEqual(main.components.RANDOM_BLOCK_V2_CHANCE, 0.2)
        random.seed(99)
        trials = 40000
        observed = {}
        for _ in range(trials):
            extra = main.random_block_extra_triggers()
            observed[extra] = observed.get(extra, 0) + 1
        share = {k: seen / trials for k, seen in observed.items()}
        self.assertAlmostEqual(share.get(1, 0), 0.2, delta=0.015)     # v2
        self.assertAlmostEqual(share.get(2, 0), 0.04, delta=0.008)    # v3
        self.assertAlmostEqual(share.get(3, 0), 0.008, delta=0.004)   # v4
        self.assertGreater(share.get(4, 0), 0.0)                      # v5 turns up
        # ...each extra trigger 0.2x as common as the one before it.
        self.assertAlmostEqual(share[2] / share[1], 0.2, delta=0.06)
        self.assertAlmostEqual(share[0], 0.75, delta=0.02)            # the rest


    def test_a_random_block_is_dealt_at_the_version_it_rolled(self):
        # The one roller for a random block (Shop._random_block_offer) deals the
        # version it rolled, so a block pack's v2 really arrives retriggerable
        # and reads "v2" — and the rubble conversion's block does the same.
        random.seed(7)
        seen = {}
        for _ in range(400):
            offer = self.game.shop._random_block_offer(1, main.SHOP_ITEM_ROW)
            seen[offer.trigger_limit] = seen.get(offer.trigger_limit, 0) + 1
        self.assertIn(1, seen)
        self.assertIn(2, seen)
        self.assertGreater(seen[1], seen[2])          # v1 is still the common one
        # A v2 block is named for its version, as every upgraded block is.
        random.seed(9)
        offer = None
        for _ in range(200):
            offer = self.game.shop._random_block_offer(1, main.SHOP_ITEM_ROW)
            if offer.trigger_limit == 2:
                break
        self.assertEqual(offer.trigger_limit, 2)
        self.assertTrue(self.game._item_name(offer).endswith("v2"))
        # ...and the rubble conversion rolls the same version.
        random.seed(11)
        limits = set()
        for _ in range(200):
            self.game.toolbox.items.clear()
            self.game.toolbox.stash.clear()
            self.assertTrue(self.game._grant_random_block())
            limits.add(self.game.toolbox.items[-1].trigger_limit)
        self.assertIn(1, limits)
        self.assertIn(2, limits)


    def test_effect_real_order_excludes_none(self):
        self.assertNotIn(main.Effect.NONE, main.Effect.REAL_ORDER)


    def test_placing_portal_block_preserves_number(self):
        self.game.toolbox.items.clear()
        portal = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.PORTAL, main.Scorer.NONE,
                                0, 50, "Portal", portal_number=5)
        self.game.toolbox.add(portal)
        self.game._equip_block(portal)

        self._click(self._grid_pos(2, 4))

        placed = self.game.grid[(2, 4)]
        self.assertEqual(placed.effect, main.Effect.PORTAL)
        self.assertEqual(placed.portal_number, 5)  # the placed block keeps its number
        # The item keeps its inventory spot, marked with the square it stands on.
        self.assertIn(portal, self.game.toolbox.items)
        self.assertEqual(portal.placed_cell, (2, 4))


    def test_using_either_portal_of_a_pair_depletes_both(self):
        a = main.Block(5, 5, shape=main.Shape.NONE, effect=main.Effect.PORTAL,
                       scorer=main.Scorer.NONE, portal_number=1)
        b = main.Block(2, 2, shape=main.Shape.NONE, effect=main.Effect.PORTAL,
                       scorer=main.Scorer.CHIPS_ADD, scorer_amount=10, portal_number=1)
        self.game.grid[(5, 5)] = a
        self.game.grid[(2, 2)] = b
        # The marble passes through b (which carries the scorer) and exits at a.
        marble = self._add_marble((b.rect.centerx, b.rect.centery))
        self.game.run_active = True

        marble.physics.update(marble, main.DT, list(self.game.grid.values()))
        self.game._handle_block_contacts(list(self.game.grid.values()))

        self.assertEqual(self.game.score_chips, 10)
        self.assertEqual(b.triggers_left, 0)  # the portal that was used
        self.assertEqual(a.triggers_left, 0)  # the partner shares the count


    def test_placing_portal_syncs_trigger_count_with_partner(self):
        self.game.toolbox.items.clear()
        partner = main.Block(2, 2, shape=main.Shape.RECT, effect=main.Effect.PORTAL,
                             scorer=main.Scorer.NONE, portal_number=7)
        self.game.grid[(2, 2)] = partner
        partner.triggers_left = 0  # already exhausted this run
        portal = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.PORTAL, main.Scorer.NONE,
                                0, 50, "Portal", portal_number=7)
        self.game.toolbox.add(portal)
        self.game._equip_block(portal)

        self._click(self._grid_pos(2, 4))

        placed = self.game.grid[(2, 4)]
        self.assertEqual(placed.portal_number, 7)
        self.assertEqual(placed.triggers_left, 0)  # inherits the pair's exhausted count
        self.assertEqual(partner.triggers_left, 0)


    def test_portal_travel_budget_refills_each_run(self):
        a = main.Block(5, 5, shape=main.Shape.NONE, effect=main.Effect.PORTAL,
                       scorer=main.Scorer.NONE, portal_number=1)
        b = main.Block(2, 2, shape=main.Shape.NONE, effect=main.Effect.PORTAL,
                       scorer=main.Scorer.NONE, portal_number=1)
        self.game.grid[(5, 5)] = a
        self.game.grid[(2, 2)] = b
        self.game.grid[(1, 1)] = main.Block(1, 1, scorer=main.Scorer.START)
        self.assertTrue(self.game.reset_run())
        self.assertEqual(a.portal_uses_left, main.PORTAL_MAX_ACTIVATIONS)
        self.assertEqual(b.portal_uses_left, main.PORTAL_MAX_ACTIVATIONS)
        # A portal pair drained during a run...
        a.portal_uses_left = 0
        b.portal_uses_left = 0
        # ...gets its full 100-travel budget back at the start of the next run.
        self.assertTrue(self.game.reset_run())
        self.assertEqual(a.portal_uses_left, main.PORTAL_MAX_ACTIVATIONS)
        self.assertEqual(b.portal_uses_left, main.PORTAL_MAX_ACTIVATIONS)

    def test_portal_travel_budget_refills_each_roll(self):
        # User request: "portals should be able to teleport a marble 100 times per
        # roll, not per level." A LIVE run's later marbles each begin with the
        # whole budget, so a pair drained by one roll is usable again by the next
        # — without the LEVEL being reset (its layout, its foes' damage and its
        # spent structures all stay).
        a = main.Block(5, 5, shape=main.Shape.NONE, effect=main.Effect.PORTAL,
                       scorer=main.Scorer.NONE, portal_number=1)
        b = main.Block(2, 2, shape=main.Shape.NONE, effect=main.Effect.PORTAL,
                       scorer=main.Scorer.NONE, portal_number=1)
        self.game.grid[(5, 5)] = a
        self.game.grid[(2, 2)] = b
        self.game.grid[(1, 1)] = main.Block(1, 1, scorer=main.Scorer.START)
        self.game.marbles_owned = [main.MarbleType.VANILLA] * 3
        self.game.hole_marble = main.MarbleType.VANILLA
        self.assertTrue(self.game.start_roll())
        # The first roll of the level begins with the whole budget...
        self.assertEqual(a.portal_uses_left, main.PORTAL_MAX_ACTIVATIONS)
        # ...and spends it.
        a.portal_uses_left = 0
        b.portal_uses_left = 0
        # A second roll of the SAME level (no reset_run in between) hands it back.
        level_before = self.game.level_number
        # The roll that just started is over: its marble is gone, the run is not.
        self.game.marbles = []
        self.game.run_active = False
        self.game.hole_marble = main.MarbleType.VANILLA
        self.assertTrue(self.game.start_roll())
        self.assertEqual(self.game.level_number, level_before)
        self.assertEqual(a.portal_uses_left, main.PORTAL_MAX_ACTIVATIONS)
        self.assertEqual(b.portal_uses_left, main.PORTAL_MAX_ACTIVATIONS)

    def test_restarting_a_roll_hands_the_travels_back(self):
        a = main.Block(5, 5, shape=main.Shape.NONE, effect=main.Effect.PORTAL,
                       scorer=main.Scorer.NONE, portal_number=1)
        b = main.Block(2, 2, shape=main.Shape.NONE, effect=main.Effect.PORTAL,
                       scorer=main.Scorer.NONE, portal_number=1)
        self.game.grid[(5, 5)] = a
        self.game.grid[(2, 2)] = b
        self.game.grid[(1, 1)] = main.Block(1, 1, scorer=main.Scorer.START)
        self.game.marbles_owned = [main.MarbleType.VANILLA] * 3
        self.game.hole_marble = main.MarbleType.VANILLA
        self.assertTrue(self.game.start_roll())
        a.portal_uses_left = 4
        b.portal_uses_left = 4

        self.assertTrue(self.game.reset_roll())

        self.assertEqual(a.portal_uses_left, main.PORTAL_MAX_ACTIVATIONS)
        self.assertEqual(b.portal_uses_left, main.PORTAL_MAX_ACTIVATIONS)

    def test_portal_description_mentions_the_10_use_cap(self):
        # User request: "make the "portal" effect have a max of 10 uses instead
        # of 100": the line states the same number the physics spends.
        self.assertEqual(main.PORTAL_MAX_ACTIVATIONS, 10)
        desc = main.effect_description(main.Effect.PORTAL)
        self.assertIn("portal", desc.lower())
        self.assertIn("10 times a roll", desc)
        self.assertIn("roll", desc.lower())


    def test_the_portal_range_is_a_magnitude_in_rows(self):
        # User request: "add a restriction to portals: they don't work if they
        # are more than 10 rows apart, where 10 is a magnitude" — so 10 lives in
        # the magnitude table, is spoken in ROWS, and rolls like every other
        # effect magnitude (a wider pair is a find, a narrower one a risk).
        self.assertEqual(main.Effect.magnitude(main.Effect.PORTAL), 10)
        self.assertEqual(main.Effect.MAGNITUDE_UNIT[main.Effect.PORTAL], "rows")
        self.assertIn(main.Effect.PORTAL, main.Effect.MAGNITUDE)
        rolled = {main.roll_effect_magnitude(main.Effect.PORTAL)
                  for _ in range(40)}
        self.assertGreater(len(rolled), 1, "the range is rolled, not fixed")
        for value in rolled:
            self.assertRolledMagnitude(value, main.Effect.MAGNITUDE[main.Effect.PORTAL])


    def test_the_description_states_the_range(self):
        # An average portal says 10 rows; a wider one says its own number — the
        # FINAL one it gives, with nothing beside it (user request: "only show
        # an item's FINAL magnitude that it actually gives when triggered, after
        # all modifiers to the magnitude have been applied") — and every one of
        # them still says how long the pair lasts.
        average = main.effect_description(main.Effect.PORTAL)
        self.assertIn("within 10 rows", average)
        self.assertIn("10 times a roll", average)
        wider = main.effect_description(main.Effect.PORTAL, 12)
        self.assertIn("within 12 rows", wider)
        self.assertNotIn("(+2)", wider)
        for magnitude in (2, 10, 12, 30):
            with self.subTest(magnitude=magnitude):
                text = main.effect_description(main.Effect.PORTAL, magnitude)
                lines = self.game._wrap_text(text, self.game.tiny_font,
                                             main.ui.COLLECTION_DESC_WIDTH)
                self.assertLessEqual(len(lines), main.ui.COLLECTION_DESC_LINES)


    def test_a_shelf_portal_rolls_its_own_reach(self):
        # A portal offer in a pack carries the range it was built with (the
        # generic effect-pack test proves it ROLLS; this pins that a portal is
        # one of the effects that gets one), and both halves of the pair it
        # makes are bought with that one roll (see Game._buy_shop_item).
        ranges = set()
        for _ in range(40):
            for offer in self.game.shop._roll_pack(main.Pack.EFFECT,
                                                   main.Pack.JUMBO).options:
                if offer.value != main.Effect.PORTAL:
                    continue
                average = main.Effect.MAGNITUDE[main.Effect.PORTAL]
                with self.subTest(rolled=offer.effect_magnitude):
                    # The reach is a rolled magnitude like any other, so it may
                    # be negative now (user request: "remove the cap on
                    # magnitudes and allow them to be negative").
                    self.assertRolledMagnitude(offer.effect_magnitude, average)
                ranges.add(offer.effect_magnitude)
        self.assertTrue(ranges, "no portal turned up in 40 effect packs")


    def test_v_key_clears_marbles(self):
        self.game.grid[(1, 1)] = main.Block(1, 1, scorer=main.Scorer.START)
        self.game.grid[(2, 1)] = main.Block(2, 1, scorer=main.Scorer.START)
        self.assertTrue(self.game.reset_run())
        self.assertEqual(len(self.game.marbles), 2)

        self._press(main.pygame.K_v)

        self.assertEqual(self.game.marbles, [])  # no start blocks left to run from
        self.assertFalse(self.game.run_active)


    def test_erasing_start_block_removes_its_marble(self):
        self.game.grid[(1, 1)] = main.Block(1, 1, scorer=main.Scorer.START)
        self.game.grid[(2, 1)] = main.Block(2, 1, scorer=main.Scorer.START)
        self.assertTrue(self.game.reset_run())
        self.assertEqual(len(self.game.marbles), 2)
        # Each marble is tied to its own start block.
        start_a = self.game.grid[(1, 1)]
        start_b = self.game.grid[(2, 1)]
        marble_a = next(m for m in self.game.marbles if m.start_block is start_a)
        marble_b = next(m for m in self.game.marbles if m.start_block is start_b)

        self.game._erase_block_at(1, 1)

        self.assertNotIn((1, 1), self.game.grid)
        self.assertNotIn(marble_a, self.game.marbles)
        self.assertIn(marble_b, self.game.marbles)  # the other start's marble stays


    def test_erasing_non_start_block_keeps_marbles(self):
        self.game.grid[(1, 1)] = main.Block(1, 1, scorer=main.Scorer.START)
        self.game.grid[(2, 1)] = main.Block(2, 1, scorer=main.Scorer.CHIPS_ADD)
        self.assertTrue(self.game.reset_run())
        self.assertEqual(len(self.game.marbles), 1)

        self.game._erase_block_at(2, 1)

        self.assertEqual(len(self.game.marbles), 1)  # non-start erase leaves the marble


class GondolaTests(GameTestCase):
    """The Gondola effect: a block that slides along its own lane and turns back."""

    def _place(self, gx, gy, angle=90, shape=main.Shape.RECT):
        """Put a cable car on an unlocked board and return it."""
        self.game.unlocked_cells = {(x, y) for x in range(main.GRID_WIDTH)
                                    for y in range(main.GRID_HEIGHT)}
        block = main.Block(gx, gy, shape=shape, effect=main.Effect.GONDOLA,
                           scorer=main.Scorer.NONE, angle=angle)
        self.game.grid[(gx, gy)] = block
        self.game.run_active = True
        return block

    def _slide(self, frames):
        for _ in range(frames):
            self.game._update_gondolas(main.DT)

    def test_the_effect_data(self):
        self.assertEqual(main.Effect.name(main.Effect.GONDOLA), "Gondola")
        self.assertIn(main.Effect.GONDOLA, main.Effect.REAL_ORDER)
        self.assertIn(main.Effect.GONDOLA, main.Effect.ORDER)
        self.assertEqual(main.Effect.magnitude(main.Effect.GONDOLA), 100)
        self.assertEqual(main.Effect.MAGNITUDE_UNIT[main.Effect.GONDOLA], "px/s")
        # It is offered by the shop like any other real effect, and its own
        # magnitude is rolled onto the block when it is built.
        self.assertIn(main.Effect.GONDOLA,
                      [e for e in main.Effect.REAL_ORDER])
        self.assertIn("Slides", main.effect_description(main.Effect.GONDOLA))
        self.assertIn("turning back",
                      main.effect_description(main.Effect.GONDOLA))

    def test_the_axis_and_first_direction_come_from_the_arrow(self):
        up = self._place(2, 7, angle=0)          # the base arrow points up
        right = self._place(6, 7, angle=90)
        self.assertEqual(self.game._gondola_axis(up), ("y", -1))
        self.assertEqual(self.game._gondola_axis(right), ("x", 1))
        # A Rotate block's spin is part of the arrow it obeys, so a spinning
        # car can change lanes mid-run.
        spinning = self._place(3, 3, angle=0)
        spinning.spin = 90.0
        self.assertEqual(self.game._gondola_axis(spinning), ("x", 1))

    def test_it_slides_at_its_own_speed(self):
        car = self._place(2, 7, angle=90)
        # Pin the rolled speed so the travel is exact: 120 px/s is 2 px a frame.
        car.effect_amounts[main.Effect.GONDOLA] = 120
        start = car.rect.topleft
        self._slide(30)                           # half a second at 120 px/s
        self.assertEqual(car.rect.left - start[0], 60)
        self.assertEqual(car.rect.top, start[1])  # it stays on its lane
        # Its cell never changes: the rect moves, the key it is stored under
        # does not (so erasing, scoring and rebuilding all still find it).
        self.assertEqual((car.x, car.y), (2, 7))
        self.assertIn((2, 7), self.game.grid)

    def test_the_marble_meets_the_car_where_it_has_moved_to(self):
        # The slide runs before the frame's block list is built, so the physics
        # sees the car's new rect in the same frame.
        car = self._place(2, 7, angle=90)
        marble = self._add_marble()
        self.game.update()
        self.assertEqual(car.rect.left, 2 * main.GRID_SIZE
                         + main.MARBLE_BOX_COORDS[0] + 1)
        self.assertGreater(len(self.game.grid), 0)
        self.assertIsNotNone(marble)

    def test_a_slow_roll_is_not_lost_to_whole_pixels(self):
        # The roll can land as low as a tenth of the average speed — a tenth of
        # a pixel a frame. The travel is kept as a float and floored into the
        # rect once a frame (see Game._gondola_rect), so a slow car still moves;
        # feeding the fraction straight into the rect every frame (which is what
        # Rect.move does) discards it EVERY frame and parks the car on its cell
        # for good, which is what most rolled cars used to do.
        car = self._place(2, 7, angle=90)
        car.effect_amounts[main.Effect.GONDOLA] = 24
        start = car.rect.left
        self._slide(60)
        self.assertAlmostEqual(car.rect.left - start, 24, delta=1)

        slow = self._place(4, 9, angle=90)       # another lane, no interference
        slow.effect_amounts[main.Effect.GONDOLA] = 6
        start = slow.rect.left
        self._slide(120)
        self.assertAlmostEqual(slow.rect.left - start, 12, delta=1)

    def test_it_really_slides_in_the_real_frame_loop(self):
        # The cars have to move in the game's own frame loop, not only when
        # _update_gondolas is called by hand: this drives the real update() for
        # a second and measures what the player would see on screen.
        self.game.grid = {}
        car = self._place(4, 7, angle=90)
        car.effect_amounts[main.Effect.GONDOLA] = 24
        self.game.grid[(9, 14)] = main.Block(9, 14, scorer=main.Scorer.START)
        self.assertTrue(self.game.reset_run())
        start = car.rect.topleft
        for _ in range(60):
            self.game.update()
        self.assertTrue(self.game.run_active)    # the run is still in play
        self.assertAlmostEqual(car.rect.left - start[0], 24, delta=2)
        self.assertEqual(car.rect.top, start[1])  # and it stayed on its lane

    def test_the_lane_ends_where_the_car_would_hit_something(self):
        # The lane is the whole of the effect's geography: the two ends the car
        # turns around at, and the two ends its cables are drawn between (see
        # Game._gondola_lane and ui._draw_gondola_cables).
        car = self._place(2, 7, angle=90)
        home = main.MARBLE_BOX_COORDS[0] + 2 * main.GRID_SIZE
        wall = main.MARBLE_BOX_COORDS[0] + 5 * main.GRID_SIZE
        # Nothing in the way: the lane runs from the board's left edge to its
        # right one (minus the car's own width at each end).
        self.assertEqual(
            self.game._gondola_lane(car),
            (main.MARBLE_BOX_COORDS[0] - home,
             main.MARBLE_BOX_COORDS[0] + main.MARBLE_BOX_COORDS[2] - home
             - main.GRID_SIZE))
        # A block in the way shortens the lane to the gap this side of it.
        self.game.grid[(5, 7)] = main.Block(5, 7, shape=main.Shape.RECT)
        self.assertEqual(self.game._gondola_lane(car),
                         (main.MARBLE_BOX_COORDS[0] - home,
                          wall - home - main.GRID_SIZE))

    def test_gondolas_ignore_each_other(self):
        # A car's lane is about the BOARD, not about the other cars: two cars
        # sharing a lane never turn around at one another, they cross (see
        # _gondola_solids), and their cables run the whole way down the lane.
        left = self._place(2, 7, angle=90)          # sets off right
        right = self._place(6, 7, angle=270)        # sets off left, at it
        x0 = main.MARBLE_BOX_COORDS[0]
        x1 = x0 + main.MARBLE_BOX_COORDS[2]
        for car in (left, right):
            low, high = self.game._gondola_lane(car)
            self.assertEqual(car.rect.left + low, x0)    # the board's edges,
            self.assertEqual(car.rect.right + high, x1)  # not the other car
        crossed = False
        for _ in range(240):
            self.game._update_gondolas(main.DT)
            self.assertIn(left.gondola_dir, (1, -1))
            # Neither car is ever turned back by the other: they pass through
            # each other's cell and keep going to the wall behind it.
            crossed = crossed or left.rect.colliderect(right.rect)
        self.assertTrue(crossed, "the cars never crossed each other")

    def test_it_turns_back_at_the_board_border(self):
        car = self._place(2, 7, angle=90)
        # 60 px/s (a pixel a frame), so the frames needed are the lane's own
        # length: the board is as wide as the window now, not the old box.
        car.effect_amounts[main.Effect.GONDOLA] = 60
        _low, high = self.game._gondola_lane(car)
        right_edge = car.rect.right + high
        self._slide(int(high) + 40)
        self.assertEqual(car.gondola_dir, -1)     # it came off the wall
        self.assertLessEqual(car.rect.right, right_edge)
        # And it turns again at the other side: a car left alone patrols.
        self._slide(int(2 * high) + 80)
        self.assertGreaterEqual(car.rect.left, main.MARBLE_BOX_COORDS[0])
        self.assertLessEqual(car.rect.right, right_edge)

    def test_it_turns_back_at_another_block(self):
        car = self._place(2, 7, angle=90)
        wall = main.Block(5, 7, shape=main.Shape.RECT)
        self.game.grid[(5, 7)] = wall
        headings = set()
        for _ in range(600):
            self.game._update_gondolas(main.DT)
            # It never reaches the wall, however long it is left running...
            self.assertLessEqual(car.rect.right, wall.rect.left + 1)
            headings.add(car.gondola_dir)
        # ... and it does patrol: it has travelled both ways by now.
        self.assertEqual(headings, {1, -1})

    def test_it_turns_back_at_a_locked_square(self):
        # With the board locked, the locked squares' walls (see
        # _board_wall_blocks) are what turns the car, so it stays inside the
        # playable region like every marble does.
        self.game.unlocked_cells = {(4, 7)}
        self.game._board_walls = []
        self.game._board_walls_dirty = True
        self.game.grid = {}
        car = main.Block(4, 7, shape=main.Shape.RECT, effect=main.Effect.GONDOLA,
                         scorer=main.Scorer.NONE, angle=90)
        self.game.grid[(4, 7)] = car
        self.game.run_active = True
        left = main.MARBLE_BOX_COORDS[0] + 4 * main.GRID_SIZE
        right = left + 2 * main.GRID_SIZE
        self._slide(600)
        self.assertGreaterEqual(car.rect.left, left)
        self.assertLessEqual(car.rect.right, right)

    def test_a_run_starts_every_car_back_on_its_own_cell(self):
        car = self._place(2, 7, angle=90)
        home = car.rect.topleft
        self._slide(45)
        self.assertNotEqual(car.rect.topleft, home)
        self.game.grid[(9, 9)] = main.Block(9, 9, scorer=main.Scorer.START)

        self.assertTrue(self.game.reset_run())

        self.assertEqual(car.rect.topleft, home)
        self.assertIsNone(car.gondola_dir)       # it faces its arrow again
        # Turning the block between runs sends the car off the new way.
        car.angle = 0
        self.game.run_active = True
        self._slide(15)
        self.assertLess(car.rect.top, home[1])   # now it climbs

    def test_a_locked_out_save_style_block_does_not_stop_it(self):
        # A Shape.NONE field and an opened Lock are pass-through for the marble,
        # so the car sails through them too (see _gondola_solids).
        car = self._place(2, 7, angle=90)
        field = main.Block(5, 7, shape=main.Shape.NONE, effect=main.Effect.NONE)
        self.game.grid[(5, 7)] = field
        self._slide(240)
        self.assertGreater(car.rect.left, field.rect.left)
