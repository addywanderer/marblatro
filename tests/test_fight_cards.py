"""The cards that reach the FIGHT, the ENERGY budget and the PACKS.

The whole-card catalogue was almost entirely "adds chips/mult at the start or
the end of a run", and four systems had nothing in it at all: enemies (no card
mentioned a foe), the punch a blow lands (the halving rule had no counter), the
run's energy budget (MAX_ENERGY could never move) and what a pack keeps. This
module covers the four whole cards that fill those gaps — Bounty, Blunt
Instrument, Battery and Bulk Order — and the Lacquer, the action that pours the
`reusable` modifier onto another card.

Every number they carry lives in components.py (MAGNITUDES.BOUNTY_CASH,
BATTERY_ENERGY, BULK_ORDER_KEEP), so these tests read the catalogue's own figures
rather than typing them again.
"""

from tests.game_test_case import *


class CatalogueTests(GameTestCase):
    """The five new cards are in the catalogue, priced and tiered like the rest."""

    def test_the_whole_cards_are_in_the_catalogue(self):
        for value in (main.Card.BOUNTY, main.Card.BLUNT_INSTRUMENT,
                      main.Card.BATTERY, main.Card.BULK_ORDER):
            with self.subTest(card=main.Card.name(value)):
                self.assertIn(value, main.Card.ORDER)
                self.assertTrue(main.Card.name(value))
                self.assertTrue(main.Card.description(value))
                self.assertTrue(main.Card.comment(value))
                self.assertGreater(main.Card.PRICES[value], 0)
                self.assertIn(value, main.Card.GLYPHS)
                self.assertIn(value, main.Card.COLORS)
                self.assertIsNotNone(main.Card.rarity(value))

    def test_their_lines_state_the_numbers_from_magnitudes(self):
        self.assertIn(f"${main.MAGNITUDES.BOUNTY_CASH:g}",
                      main.Card.description(main.Card.BOUNTY))
        self.assertIn(f"+{main.MAGNITUDES.BATTERY_ENERGY:g} energy",
                      main.Card.description(main.Card.BATTERY))
        self.assertIn(f"{main.MAGNITUDES.BULK_ORDER_KEEP:g} more option",
                      main.Card.description(main.Card.BULK_ORDER))
        self.assertIn(f"{main.MAGNITUDES.BLUNT_INSTRUMENT_LOSS:g}x",
                      main.Card.description(main.Card.BLUNT_INSTRUMENT))
        self.assertIn("chips and mult",
                      main.Card.description(main.Card.BLUNT_INSTRUMENT))

    def test_the_lacquer_is_a_one_energy_action_with_no_upgrade(self):
        lacquer = main.Action.LACQUER
        self.assertIn(lacquer, main.Action.ORDER)
        self.assertEqual(main.Action.name(lacquer), "Lacquer")
        self.assertEqual(main.Action.energy(lacquer), 1)
        self.assertTrue(main.Action.needs_target(lacquer))
        self.assertTrue(main.Action.targets_used(lacquer))
        self.assertIn("1 energy", main.Action.description(lacquer, 1))
        # One version only, so it wears no version tag (user request: "only show
        # the 'v1' UI on a card if that card can be upgraded").
        self.assertFalse(main.Action.can_upgrade(lacquer))
        self.assertNotIn("Version", dict(self.game._describe_item(
            main.ActionItem(lacquer, main.Action.PRICES[lacquer]))))


class BountyTests(GameTestCase):
    """Bounty pays cash for every foe a marble destroys."""

    def _level(self):
        self.game.unlocked_cells = set()
        self.game.run_number = 0
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.grid[(0, 10)] = main.Block(0, 10, scorer=main.Scorer.FINISH)
        self.assertTrue(self.game.reset_run(False))
        return self.game

    def _bounty(self, copies=1):
        for _ in range(copies):
            self.game.cards.append(
                main.CardItem(main.Card.BOUNTY, main.Card.PRICES[main.Card.BOUNTY]))
            self._seat_cards()

    def _kill(self, enemy, chips=10 ** 6):
        class Blow:
            pass

        blow = Blow()
        blow.chips, blow.mult = chips, 1
        self.game._damage_enemy(blow, enemy)

    def test_a_kill_pays_the_catalogue_cash(self):
        self._level()
        self._bounty()
        cash = self.game.cash
        enemy = self.game.live_enemies()[0]

        self._kill(enemy)

        self.assertEqual(self.game.cash, cash + main.MAGNITUDES.BOUNTY_CASH)
        self.assertEqual(self.game.run_cash_gained,
                         main.MAGNITUDES.BOUNTY_CASH)

    def test_every_copy_pays(self):
        self._level()
        self._bounty(copies=2)
        cash = self.game.cash

        self._kill(self.game.live_enemies()[0])

        self.assertEqual(self.game.cash, cash + 2 * main.MAGNITUDES.BOUNTY_CASH)

    def test_without_the_card_a_kill_pays_nothing(self):
        self._level()
        cash = self.game.cash

        self._kill(self.game.live_enemies()[0])

        self.assertEqual(self.game.cash, cash)
        self.assertEqual(self.game.run_cash_gained, 0)

    def test_a_restart_takes_the_bounty_back(self):
        # The cash is part of the run's winnings, so R rolls it back with the
        # rest (see reset_run).
        self._level()
        self._bounty()
        before = self.game.cash
        self._kill(self.game.live_enemies()[0])
        self.assertGreater(self.game.cash, before)

        self.game.reset_run(False)

        self.assertEqual(self.game.cash, before)


class BluntInstrumentTests(GameTestCase):
    """Blunt Instrument costs a blow a tenth of the marble instead of half."""

    def _level(self):
        self.game.unlocked_cells = set()
        self.game.run_number = 0
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.grid[(0, 10)] = main.Block(0, 10, scorer=main.Scorer.FINISH)
        self.assertTrue(self.game.reset_run(False))
        return self.game

    def _hit(self, enemy):
        marble = self.game.marbles[0]
        marble.chips, marble.mult = 40, 2
        marble.collisions_this_tick = [enemy]
        self.game._handle_block_contacts([enemy])
        return marble

    def test_the_blow_loses_a_tenth_of_each(self):
        self._level()
        self.game.cards.append(
            main.CardItem(main.Card.BLUNT_INSTRUMENT,
                          main.Card.PRICES[main.Card.BLUNT_INSTRUMENT]))
        self._seat_cards()
        enemy = main.Enemy(0, 0, main.EnemyType.SLIME)
        self.game.grid[(0, 0)] = enemy

        marble = self._hit(enemy)

        loss = main.MAGNITUDES.BLUNT_INSTRUMENT_LOSS
        self.assertAlmostEqual(marble.chips, 40 * (1 - loss))
        self.assertAlmostEqual(marble.mult, 2 * (1 - loss))
        self.assertEqual(enemy.hp, enemy.max_hp - 80)

    def test_the_card_carries_its_loss_as_a_magnitude(self):
        card = main.CardItem(main.Card.BLUNT_INSTRUMENT,
                             main.Card.PRICES[main.Card.BLUNT_INSTRUMENT])
        self.assertEqual(main.components.item_magnitude(card, "loss"),
                         main.MAGNITUDES.BLUNT_INSTRUMENT_LOSS)

    def test_a_strengthened_card_loses_the_divided_share(self):
        self._level()
        card = main.CardItem(main.Card.BLUNT_INSTRUMENT,
                             main.Card.PRICES[main.Card.BLUNT_INSTRUMENT])
        self.game.cards.append(card)
        self._seat_cards()
        self.game.scale_item_magnitudes(card, 1.5, label="Strength")
        loss = main.components.item_magnitude(card, "loss")
        self.assertAlmostEqual(loss, main.MAGNITUDES.BLUNT_INSTRUMENT_LOSS / 1.5,
                               places=6)
        enemy = main.Enemy(0, 0, main.EnemyType.SLIME)
        self.game.grid[(0, 0)] = enemy

        marble = self._hit(enemy)

        self.assertAlmostEqual(marble.chips, 40 * (1 - loss))
        self.assertAlmostEqual(marble.mult, 2 * (1 - loss))

    def test_without_it_the_blow_halves_as_before(self):
        self._level()
        enemy = main.Enemy(0, 0, main.EnemyType.SLIME)
        self.game.grid[(0, 0)] = enemy

        marble = self._hit(enemy)

        self.assertEqual((marble.chips, marble.mult), (20, 1))


class BatteryTests(GameTestCase):
    """Battery raises the run's energy budget, one point per copy."""

    def _battery(self, copies=1):
        for _ in range(copies):
            self.game.cards.append(
                main.CardItem(main.Card.BATTERY, main.Card.PRICES[main.Card.BATTERY]))
            self._seat_cards()

    def test_the_budget_rises_one_point_a_copy(self):
        self.assertEqual(self.game.max_energy, main.MAX_ENERGY)
        self._battery()
        self.assertEqual(self.game.max_energy,
                         main.MAX_ENERGY + main.MAGNITUDES.BATTERY_ENERGY)
        self._battery()
        self.assertEqual(self.game.max_energy,
                         main.MAX_ENERGY + 2 * main.MAGNITUDES.BATTERY_ENERGY)

    def test_a_run_starts_with_the_whole_budget(self):
        self._battery()
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.grid[(0, 10)] = main.Block(0, 10, scorer=main.Scorer.FINISH)

        self.assertTrue(self.game.reset_run(False))

        self.assertEqual(self.game.energy, main.MAX_ENERGY + 1)

    def test_the_bar_reads_the_wider_budget(self):
        self._battery()
        rows = dict(self.game._describe_item(main.ENERGY_READOUT))
        self.assertIn(f"of {main.MAX_ENERGY + 1}", rows["Energy"])

    def test_a_save_keeps_energy_above_the_old_ceiling(self):
        self._battery()
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)
        self.game.grid[(0, 10)] = main.Block(0, 10, scorer=main.Scorer.FINISH)
        self.assertTrue(self.game.reset_run(False))
        self.game.energy = self.game.max_energy

        fresh = main.Game()
        save_system._load_save_data(fresh, save_system._save_data(self.game), 1)

        self.assertEqual(fresh.max_energy, main.MAX_ENERGY + 1)
        self.assertEqual(fresh.energy, main.MAX_ENERGY + 1)


class BulkOrderTests(GameTestCase):
    """Bulk Order makes every pack keep one more option."""

    def _pack(self):
        # Distinct cards: a duplicate option is refused as already owned, and the
        # pick would not count.
        options = [main.CardItem(value, main.Card.PRICES.get(value, 24))
                   for value in main.Card.ORDER[:main.Pack.options(main.Pack.MEGA)]]
        pack = main.ItemPack(main.Pack.CARD, main.Pack.MEGA, options, 40)
        self.game.toolbox.add(pack)
        return pack

    def _bulk(self, copies=1):
        for _ in range(copies):
            self.game.cards.append(
                main.CardItem(main.Card.BULK_ORDER,
                              main.Card.PRICES[main.Card.BULK_ORDER]))
            self._seat_cards()

    def test_the_pack_keeps_one_more(self):
        pack = self._pack()
        self.assertEqual(self.game.pack_keep(pack), pack.keep)
        self._bulk()
        self.assertEqual(self.game.pack_keep(pack),
                         pack.keep + main.MAGNITUDES.BULK_ORDER_KEEP)
        self.assertEqual(self.game.pack_remaining(pack), self.game.pack_keep(pack))

    def test_two_copies_keep_two_more(self):
        pack = self._pack()
        self._bulk(copies=2)
        self.assertEqual(self.game.pack_keep(pack),
                         pack.keep + 2 * main.MAGNITUDES.BULK_ORDER_KEEP)

    def test_the_pack_closes_only_once_the_extra_pick_is_spent(self):
        pack = self._pack()
        self._bulk()
        self.game.open_pack = pack
        keep = self.game.pack_keep(pack)

        for _ in range(keep - 1):
            self.game._keep_pack_option(0)
            self.assertIsNotNone(self.game.open_pack)
        self.game._keep_pack_option(0)

        self.assertIsNone(self.game.open_pack)
        self.assertEqual(pack.kept, keep)

    def test_the_sidebar_says_how_many_it_keeps(self):
        pack = self._pack()
        self._bulk()
        rows = dict(self.game._describe_item(pack))
        self.assertEqual(rows["Kept"], f"0 of {pack.keep + 1} kept so far")


class LacquerTests(GameTestCase):
    """Lacquer makes one action or tool reusable, for good, for 1 energy."""

    def _lacquer(self):
        return main.ActionItem(main.Action.LACQUER,
                               main.Action.PRICES[main.Action.LACQUER])

    def _use(self, subject):
        action = self._lacquer()
        self.game._adopt_action(action)
        self.game.selection.append(subject)
        self.game.selected_action = action
        self.game.selected_action_subject = subject
        return self.game._apply_action(), action

    def test_it_makes_an_action_reusable(self):
        # The target has to CHARGE energy: a free card can never be made
        # reusable (user request: "make all current items not able to make
        # 0-energy items reusable").
        self.game.energy = main.MAX_ENERGY
        action = main.ActionItem(main.Action.DEEP_POCKETS,
                                 main.Action.PRICES[main.Action.DEEP_POCKETS])
        self.game._adopt_action(action)

        applied, lacquer = self._use(action)

        self.assertTrue(applied)
        self.assertTrue(main.Modifier.has(action, main.Modifier.REUSABLE))
        self.assertTrue(main.Keyword.has(action, main.Keyword.REUSABLE))
        self.assertFalse(main.Keyword.has(action, main.Keyword.CONSUME))
        self.assertEqual(self.game.energy, main.MAX_ENERGY - 1)
        # The lacquer is a used card with no reusable keyword of its own, so it
        # is spent by the use (see components.Keyword.survives).
        self.assertNotIn(lacquer, self.game.actions)

        # ...and it is NOT discarded when it is used, so it can be used again.
        self.game.selected_action = action
        self.game.selection = [action]
        self.game.selected_action_subject = None
        self.assertTrue(self.game._apply_action())
        self.assertIn(action, self.game.actions)
        packs = [item for item in self.game.toolbox.every_item()
                 if getattr(item, "kind", None) == "pack"]
        self.assertEqual(len(packs), 1, "the reusable action did not fire")

    def test_it_refuses_a_free_action(self):
        # A free card that stayed in hand would cost the run nothing at all.
        self.game.energy = main.MAX_ENERGY
        death = main.ActionItem(main.Action.DEATH, main.Action.PRICES[main.Action.DEATH])
        self.game._adopt_action(death)
        energy = self.game.energy

        applied, lacquer = self._use(death)

        self.assertFalse(applied)
        self.assertIn("costs no energy", self.game.shop_message)
        self.assertIn(lacquer, self.game.actions, "the Lacquer was spent")
        self.assertFalse(main.Keyword.has(death, main.Keyword.REUSABLE))
        self.assertEqual(self.game.energy, energy)

    def test_it_makes_a_tool_reusable(self):
        self.game.energy = main.MAX_ENERGY
        tool = main.ToolItem(main.Tool.SCREWDRIVER)
        self.game.toolbox.add(tool)

        applied, _lacquer = self._use(tool)

        self.assertTrue(applied)
        self.assertTrue(main.Keyword.has(tool, main.Keyword.REUSABLE))
        # A reusable tool is never used up (see Game._use_up_tool).
        self.assertEqual(self.game._use_up_tool(tool), "")
        self.assertIn(tool, self.game.toolbox.items)

    def test_it_refuses_a_whole_card_or_a_block(self):
        self.game.energy = main.MAX_ENERGY
        card = main.CardItem(main.Card.JOKER, main.Card.PRICES[main.Card.JOKER])
        self.game.cards.append(card)
        block = main.Block(0, 0, scorer=main.Scorer.CHIPS_ADD)
        self.game.grid[(0, 0)] = block

        for subject in (card, block):
            with self.subTest(subject=type(subject).__name__):
                energy = self.game.energy
                applied, action = self._use(subject)
                self.assertFalse(applied)
                self.assertIn(action, self.game.actions)
                self.assertEqual(self.game.energy, energy)

    def test_it_refuses_one_that_is_already_reusable(self):
        self.game.energy = main.MAX_ENERGY
        action = main.ActionItem(main.Action.REROLL, main.Action.PRICES[main.Action.REROLL])
        self.game._adopt_action(action)
        main.Modifier.add(action, main.Modifier.REUSABLE, 1)

        applied, lacquer = self._use(action)

        self.assertFalse(applied)
        self.assertIn(lacquer, self.game.actions)
        self.assertIn("already reusable", self.game.shop_message)

    def test_an_action_is_a_target_only_for_the_lacquer(self):
        action = main.ActionItem(main.Action.DEATH, main.Action.PRICES[main.Action.DEATH])
        tool = main.ToolItem(main.Tool.SCREWDRIVER)
        self.game.toolbox.add(tool)
        lacquer = self._lacquer()

        self.assertTrue(self.game.is_action_target(tool, lacquer))
        self.assertTrue(self.game.is_action_target(action, lacquer))
        # ...while every other action still refuses both.
        for other in (main.Action.TOAD_JUICE, main.Action.RECYCLING):
            self.assertFalse(self.game.is_action_target(action, other))
            self.assertFalse(self.game.is_action_target(tool, other))

    def test_the_hint_names_the_two_targets_it_takes(self):
        hint = self.game._action_hint(self._lacquer(), "board")
        self.assertIn("action or a tool", hint)
        self.assertIn("reusable", hint)
