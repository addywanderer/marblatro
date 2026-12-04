"""Item magnitudes: every card and scorer carries the numbers it pays with.

User request: "Give all cards and scorers a magnitude. All quantities of a
card/scorer that can be changed without affecting the functionality of that item
should be converted into a magnitude. The item can have multiple numbers that
are magnitudes. Make the 'strength' and 'cleansing' cards affect these
magnitudes. The magnitudes of effects should also be affected by strength and
cleansing. For example, 'the one die' card has the magnitudes ... Strength and
cleansing should affect all of these magnitudes, and I plan to add more of these
modifier cards that affect item magnitude like this."

So there is one magnitude STORE (items.Modifiable._magnitudes over the catalogue
bases in Card.MAGNITUDES / Action.MAGNITUDES), one READER
(Game.card_magnitude / components.item_magnitude), one SCALER
(Game.scale_item_magnitudes) and one card whose whole job is scaling
(Strength and Cleansing, which differ only in their factor and their word).
"""

from tests.game_test_case import *  # noqa: F401,F403


class MagnitudeStoreTests(GameTestCase):
    """What an item declares, and where the numbers come from."""

    def test_a_measured_card_declares_its_ratio(self):
        joker = main.CardItem(main.Card.JOKER, 24)
        slots = joker.magnitude_slots()

        self.assertEqual([slot.key for slot in slots], ["ratio"])
        self.assertEqual(slots[0].base,
                         main.MAGNITUDES.CARD_RATIOS[main.Card.JOKER])
        self.assertEqual(joker.magnitude("ratio"),
                         main.MAGNITUDES.CARD_RATIOS[main.Card.JOKER])

    def test_every_measured_card_is_in_the_table(self):
        for value in main.Card.NAMED:
            with self.subTest(card=main.Card.name(value)):
                self.assertIn(value, main.Card.MAGNITUDES)
                self.assertEqual(main.Card.MAGNITUDES[value][0].key, "ratio")

    def test_the_one_die_declares_all_four_of_its_numbers(self):
        die = main.CardItem(main.Card.THE_ONE_DIE, 47)

        self.assertEqual([slot.key for slot in die.magnitude_slots()],
                         ["gain_cost", "loss_gain", "cap", "mult"])
        self.assertEqual(
            [die.magnitude(key) for key in ("gain_cost", "loss_gain", "cap",
                                            "mult")],
            [main.MAGNITUDES.ONE_DIE_GAIN_COST,
             main.MAGNITUDES.ONE_DIE_LOSS_GAIN,
             main.MAGNITUDES.ONE_DIE_REROLL_CAP,
             main.MAGNITUDES.ONE_DIE_MULT_PER_REROLL])

    def test_an_action_declares_its_own_magnitude(self):
        lantern = main.ActionItem(main.Action.LANTERN,
                                  main.Action.PRICES[main.Action.LANTERN])
        self.assertEqual([slot.key for slot in lantern.magnitude_slots()],
                         ["amount"])
        self.assertEqual(lantern.magnitude("amount"),
                         main.MAGNITUDES.LANTERN_DRAWS)

    def test_a_block_declares_its_scorer_and_its_effects(self):
        block = main.Block(0, 0, shape=main.Shape.RECT,
                           scorer=main.Scorer.CHIPS_ADD, scorer_amount=40,
                           effect=main.Effect.BOUNCY,
                           effects=[main.Effect.BOUNCY],
                           effect_amounts={main.Effect.BOUNCY: 2.0})

        keys = [slot.key for slot in block.magnitude_slots()]

        self.assertEqual(keys, ["amount", f"effect:{main.Effect.BOUNCY}"])
        self.assertEqual(block.magnitude("amount"), 40)
        self.assertEqual(block.magnitude(f"effect:{main.Effect.BOUNCY}"), 2.0)

    def test_a_role_block_declares_nothing(self):
        start = main.Block(0, 0, scorer=main.Scorer.START)
        self.assertEqual(start.magnitude_slots(), ())

    def test_a_shape_declares_nothing(self):
        shape = main.Component.shape_component(main.Shape.PIPE)
        self.game.toolbox.add(shape)
        self.assertEqual(main.components.item_magnitude_slots(shape), ())

    def test_writing_a_magnitude_keeps_the_primary_one_in_its_own_field(self):
        # "amount" is every item's primary magnitude, and a block's is its
        # scorer: writing it has to move the field the rest of the game reads.
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 30, 20, "Wall")
        block.set_magnitude("amount", 45)
        self.assertEqual(block.scorer_amount, 45)
        self.assertEqual(block.amount, 45)


class MagnitudeReadTests(GameTestCase):
    """Game.card_magnitude: what the player's live copies carry."""

    def _own(self, *values):
        cards = [main.CardItem(value, main.Card.PRICES[value]) for value in values]
        self.game.cards.extend(cards)
        for card in cards:
            self.game._on_item_gained(card)
        return cards

    def test_a_card_the_player_does_not_own_pays_nothing(self):
        self.assertEqual(self.game.card_magnitude(main.Card.BATTERY, "energy"), 0)

    def test_copies_stack(self):
        self._own(main.Card.BATTERY, main.Card.BATTERY)
        self.assertEqual(self.game.card_magnitude(main.Card.BATTERY, "energy"),
                         2 * main.MAGNITUDES.BATTERY_ENERGY)
        self.assertEqual(self.game.max_energy,
                         main.MAX_ENERGY + 2 * main.MAGNITUDES.BATTERY_ENERGY)

    def test_a_silenced_copy_contributes_nothing(self):
        first, second = self._own(main.Card.BATTERY, main.Card.BATTERY)
        self.game.disabled_card = first

        self.assertEqual(self.game.card_magnitude(main.Card.BATTERY, "energy"),
                         main.MAGNITUDES.BATTERY_ENERGY)

    def test_each_copy_carries_its_own_value(self):
        first, second = self._own(main.Card.BATTERY, main.Card.BATTERY)
        first.set_magnitude("energy", 3)

        self.assertEqual(self.game.card_magnitude(main.Card.BATTERY, "energy"),
                         3 + main.MAGNITUDES.BATTERY_ENERGY)


class MagnifyTests(GameTestCase):
    """Strength and Cleansing: one rule, two factors."""

    def _action(self, value, version=1):
        action = main.ActionItem(value, main.Action.PRICES[value],
                                 version=version)
        self.game._adopt_action(action)
        return action

    def _own(self, value):
        card = main.CardItem(value, main.Card.PRICES[value])
        self.game.cards.append(card)
        self.game._on_item_gained(card)
        return card

    def test_strength_multiplies_every_number_a_card_carries(self):
        die = self._own(main.Card.THE_ONE_DIE)

        self.assertTrue(self.game._action_strength(self._action(main.Action.STRENGTH),
                                                   die))

        self.assertEqual(die.magnitude("gain_cost"), 3)
        self.assertEqual(die.magnitude("loss_gain"), 3)
        self.assertEqual(die.magnitude("cap"), 15)
        self.assertEqual(die.magnitude("mult"), 2)
        self.assertIn("The One Die", self.game.shop_message)

    def test_cleansing_multiplies_them_by_its_own_factor(self):
        die = self._own(main.Card.THE_ONE_DIE)

        self.assertTrue(self.game._action_cleansing(
            self._action(main.Action.CLEANSING), die))

        self.assertEqual(die.magnitude("cap"), 15)
        self.assertEqual(die.magnitude("mult"), 2)

    def test_strength_v2_is_three_times(self):
        joker = self._own(main.Card.JOKER)

        self.assertTrue(self.game._action_strength(
            self._action(main.Action.STRENGTH, version=2), joker))

        self.assertEqual(joker.magnitude("ratio"), 3.0)

    def test_a_magnified_measured_card_pays_more(self):
        self._own(main.Card.JOKER)
        self.game.score_mult = 1
        main.cards.apply_cards(self.game)
        plain = self.game.score_mult
        joker = next(c for c in self.game.cards if c.value == main.Card.JOKER)

        self.game._action_cleansing(self._action(main.Action.CLEANSING), joker)
        self.game.score_mult = 1
        main.cards.apply_cards(self.game)

        # +4 mult at the average, +6 after a Cleansing.
        self.assertEqual(plain, 1 + main.MAGNITUDES.MULT_PER_UNIT)
        self.assertEqual(self.game.score_mult,
                         1 + main.MAGNITUDES.MULT_PER_UNIT * 1.5)

    def test_a_magnified_one_die_really_takes_three(self):
        die = self._own(main.Card.THE_ONE_DIE)
        self.game._action_strength(self._action(main.Action.STRENGTH), die)
        self.assertEqual(die.magnitude("gain_cost"), 3)

        self.game._spawn_reroll_cards(6)

        # The die takes its magnitude (3 now) rather than the base 2.
        self.assertEqual(self.game.reroll_card_count(), 3)

    def test_strength_reaches_a_blocks_effects(self):
        block = main.Block(1, 1, shape=main.Shape.RECT,
                           scorer=main.Scorer.CHIPS_ADD, scorer_amount=40,
                           effect=main.Effect.BOUNCY,
                           effects=[main.Effect.BOUNCY],
                           effect_amounts={main.Effect.BOUNCY: 2.0})
        self.game.grid[(1, 1)] = block

        self.assertTrue(self.game._action_strength(
            self._action(main.Action.STRENGTH), block))

        self.assertEqual(block.scorer_amount, 60)
        self.assertEqual(block.effect_magnitude(main.Effect.BOUNCY), 3.0)

    def test_a_shape_has_nothing_to_strengthen(self):
        shape = main.Component.shape_component(main.Shape.PIPE)
        self.game.toolbox.add(shape)
        action = self._action(main.Action.STRENGTH)

        self.assertFalse(self.game._action_strength(action, shape))

        self.assertIn("no magnitude", self.game.shop_message)
        self.assertIn(action, self.game.actions)     # not spent

    def test_a_card_that_pays_no_number_is_refused(self):
        card = self._own(main.Card.ANCHOR)
        action = self._action(main.Action.STRENGTH)

        self.assertFalse(self.game._action_strength(action, card))

        self.assertIn("no magnitude", self.game.shop_message)

    def test_a_level_enemy_is_not_the_players_to_change(self):
        enemy = main.Block(2, 2, shape=main.Shape.RECT,
                           scorer=main.Scorer.ENEMY, scorer_amount=10)
        self.game.grid[(2, 2)] = enemy

        self.assertFalse(self.game._action_strength(
            self._action(main.Action.STRENGTH), enemy))

        self.assertEqual(enemy.scorer_amount, 10)


class MagnitudeDisplayTests(GameTestCase):
    """What the box says about a magnified item."""

    def _own(self, value):
        card = main.CardItem(value, main.Card.PRICES[value])
        self.game.cards.append(card)
        self.game._on_item_gained(card)
        return card

    def _rows(self, item):
        return dict(self.game._describe_item(item))

    def test_a_plain_card_states_no_magnitudes_row(self):
        # Its own line already states every number it pays.
        card = self._own(main.Card.THE_ONE_DIE)
        self.assertNotIn("Magnitudes", self._rows(card))

    def test_a_magnified_card_states_the_numbers_it_now_carries(self):
        card = self._own(main.Card.THE_ONE_DIE)
        action = main.ActionItem(main.Action.STRENGTH,
                                 main.Action.PRICES[main.Action.STRENGTH])
        self.game._adopt_action(action)
        self.game._action_strength(action, card)

        row = self._rows(card)["Magnitudes"]

        self.assertIn("15", row)                 # the cap, 10 -> 15
        self.assertIn("2", row)                  # the mult per reroll, 1 -> 2

    def test_the_line_still_reads_the_catalogue(self):
        card = self._own(main.Card.THE_ONE_DIE)
        rows = self._rows(card)
        self.assertEqual(rows["Card - The One Die"],
                         main.Card.description(main.Card.THE_ONE_DIE))


class MagnitudeUnderlineTests(GameTestCase):
    """The box underlines the numbers an item's magnitudes are written as."""

    def _block(self, amount=40):
        return main.Block(3, 3, shape=main.Shape.RECT,
                          scorer=main.Scorer.CHIPS_ADD, scorer_amount=amount)

    def test_the_number_words_come_from_the_item_itself(self):
        die = main.CardItem(main.Card.THE_ONE_DIE, 47)
        self.assertEqual(set(main.components.magnitude_number_texts(die)),
                         {"2", "10", "1"})

    def test_a_measured_card_states_its_payoff_not_its_ratio(self):
        joker = main.CardItem(main.Card.JOKER, 24)
        self.assertEqual(main.components.magnitude_number_texts(joker), {"4"})

    def test_a_blocks_own_scorer_is_its_number(self):
        self.assertEqual(main.components.magnitude_number_texts(self._block()),
                         {"40"})

    def test_only_the_magnitude_words_match(self):
        texts = main.components.magnitude_number_texts(self._block())
        self.assertTrue(main.ui._is_magnitude_word("+40", texts))
        self.assertTrue(main.ui._is_magnitude_word("40,", texts))
        # A deviation token is a difference, not the magnitude...
        self.assertFalse(main.ui._is_magnitude_word("(+2)", texts))
        # ...and a number the item does not carry is not underlined.
        self.assertFalse(main.ui._is_magnitude_word("41", texts))

    def test_the_line_draws_a_line_under_the_number(self):
        texts = main.components.magnitude_number_texts(self._block())

        def lit(magnitudes):
            self.game.screen.fill((0, 0, 0))
            main.ui._draw_description_line(self.game, "Gives +40 chips",
                                           (255, 255, 255), 4, 4,
                                           magnitudes=magnitudes)
            row = 4 + self.game.small_font.get_height() - 1
            return sum(1 for x in range(4, 220)
                       if tuple(self.game.screen.get_at((x, row)))[:3]
                       != (0, 0, 0))

        self.assertGreater(lit(texts), lit(None))

    def test_a_magnified_card_states_its_new_numbers(self):
        die = main.CardItem(main.Card.THE_ONE_DIE, 47)
        die.set_magnitude("cap", 15)
        self.assertIn("15", main.components.magnitude_number_texts(die))


class MagnitudeSaveTests(GameTestCase):
    """A magnified item is the same item after a save."""

    def test_the_magnitudes_ride_through_a_save(self):
        card = main.CardItem(main.Card.THE_ONE_DIE,
                             main.Card.PRICES[main.Card.THE_ONE_DIE])
        self.game.cards.append(card)
        self.game._on_item_gained(card)
        card.set_magnitude("cap", 15)
        action = main.ActionItem(main.Action.LANTERN,
                                 main.Action.PRICES[main.Action.LANTERN])
        self.game._adopt_action(action)
        action.set_magnitude("amount", 5)
        self.game.save_slot = 7

        save_system.save_game(self.game)
        fresh = main.Game()
        fresh.title_screen = False
        save_system.load_slot(fresh, 7)

        restored = next(c for c in fresh.cards
                        if c.value == main.Card.THE_ONE_DIE)
        self.assertEqual(restored.magnitude("cap"), 15)
        restored_action = next(a for a in fresh.actions
                               if a.value == main.Action.LANTERN)
        self.assertEqual(restored_action.magnitude("amount"), 5)
