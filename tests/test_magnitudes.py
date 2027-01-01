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

from tests.game_test_case import *


class MagnitudeStoreTests(GameTestCase):
    """What an item declares, and where the numbers come from."""

    def test_a_measured_card_declares_its_ratio(self):
        plane = main.CardItem(main.Card.PLANE, main.Card.PRICES[main.Card.PLANE])
        slots = plane.magnitude_slots()

        self.assertEqual([slot.key for slot in slots], ["ratio"])
        self.assertEqual(slots[0].base,
                         main.MAGNITUDES.CARD_RATIOS[main.Card.PLANE])
        self.assertEqual(plane.magnitude("ratio"),
                         main.MAGNITUDES.CARD_RATIOS[main.Card.PLANE])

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
        first, _second = self._own(main.Card.BATTERY, main.Card.BATTERY)
        self.game.disabled_card = first

        self.assertEqual(self.game.card_magnitude(main.Card.BATTERY, "energy"),
                         main.MAGNITUDES.BATTERY_ENERGY)

    def test_each_copy_carries_its_own_value(self):
        first, _second = self._own(main.Card.BATTERY, main.Card.BATTERY)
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

    def test_the_cleansing_action_is_gone(self):
        # User request: "remove the "crystal pool" structure and the "cleansing"
        # tool": Strength is the one magnifier left, so its factor is the only
        # one the multiplier cards can carry.
        self.assertFalse(hasattr(main.Action, "CLEANSING"))
        self.assertNotIn(13, main.Action.ORDER)
        self.assertFalse(hasattr(self.game, "_action_cleansing"))

    def test_strength_v2_is_three_times(self):
        astronaut = self._own(main.Card.ASTRONAUT)

        self.assertTrue(self.game._action_strength(
            self._action(main.Action.STRENGTH, version=2), astronaut))

        self.assertEqual(astronaut.magnitude("mult"),
                         main.MAGNITUDES.ASTRONAUT_MULT * 3.0)

    def test_a_magnified_measured_card_pays_more(self):
        # A Pillar pays +1 mult a block in the fullest column, so the board needs
        # a column for it to measure.
        for gy in range(3):
            self.game.grid[(1, gy)] = main.Block(1, gy)
        self._own(main.Card.PILLAR)
        self.game.score_mult = 1
        main.cards.apply_cards(self.game)
        plain = self.game.score_mult
        pillar = next(c for c in self.game.cards
                      if c.value == main.Card.PILLAR)

        self.game._action_strength(self._action(main.Action.STRENGTH), pillar)
        self.game.score_mult = 1
        main.cards.apply_cards(self.game)

        # +3 mult at the average (3 blocks at a mult a block), and half again as
        # much after a Strength: the card's own ratio is what was magnified.
        base_ratio = main.MAGNITUDES.CARD_RATIOS[main.Card.PILLAR]
        self.assertEqual(plain, 1 + main.MAGNITUDES.MULT_PER_UNIT * base_ratio * 3)
        scaled = pillar.magnitude("ratio")
        self.assertGreater(scaled, base_ratio)
        self.assertAlmostEqual(
            self.game.score_mult,
            1 + main.MAGNITUDES.MULT_PER_UNIT * scaled * 3)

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

    def test_a_measured_card_pays_what_its_own_ratio_says(self):
        # The "Now" row reads the ratio THIS copy carries, not the catalogue's
        # (user request: "randomize the magnitudes of all items using the same
        # distribution as is already implemented"): a Painting that rolled a
        # third of its rate pays a third of the chips.
        card = self._own(main.Card.PAINTING)
        ratio = main.MAGNITUDES.CARD_RATIOS[main.Card.PAINTING] / 3
        card.set_magnitude("ratio", ratio)
        self._place_priced_block(3, 3, 300)
        units = main.cards._named_card_units(self.game, "painting")
        payoff = main.components.magnitude_payoff(main.Scorer.CHIPS_ADD,
                                                  ratio, units)
        self.assertIn(main.components.payoff_text(*payoff),
                      self._rows(card)["Now"])

    def test_a_scorer_piece_states_the_numbers_it_rolled(self):
        # A Lucky piece's own line only ever states the catalogue's four
        # numbers, so the four it really carries get a Magnitudes row once they
        # have been rolled (see Scorer.MAGNITUDES).
        piece = main.Component.scorer_component(main.Scorer.LUCKY)
        self.assertNotIn("Magnitudes", self._rows(piece))
        main.roll_item_magnitudes(piece)
        row = self._rows(piece)["Magnitudes"]
        self.assertIn("Mult", row)
        self.assertIn("Cash chance", row)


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
        # Pillar pays +2 mult a block now (user request: "Pillar: +2 mult
        # instead of +1"), so the number the box underlines is the 2 its line
        # states, not the 0.5 ratio behind it.
        pillar = main.CardItem(main.Card.PILLAR,
                               main.Card.PRICES[main.Card.PILLAR])
        self.assertEqual(main.components.magnitude_number_texts(pillar), {"2"})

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

    def test_multiplier_and_fraction_words_are_underlined(self):
        self.assertTrue(main.ui._is_magnitude_word("3x", {"3"}))
        self.assertTrue(main.ui._is_magnitude_word("x1.5", {"1.5"}))
        bouncy = main.BlockItem(
            0, 0, main.Shape.RECT, main.Effect.BOUNCY, main.Scorer.NONE, 0,
            10, "Bouncy")
        texts = main.components.magnitude_number_texts(bouncy)
        # Fractions are decimals in the info box (user request: "convert all
        # fractions (ex factory's 50%) into decimals in their info boxes"), so a
        # 100% Bouncy writes 1.
        self.assertIn("1", texts)
        self.assertTrue(main.ui._is_magnitude_word("1", texts))
        piece = main.Component.effect_component(main.Effect.BOUNCY,
                                                magnitude=100)
        self.assertEqual(main.components.item_magnitude_slots(piece)[0].text(100),
                         "1")
        self.assertIn("1", main.components.magnitude_number_texts(piece))

    def test_fraction_magnitudes_are_written_as_decimals_in_info_boxes(self):
        # User request: "convert all fractions (ex factory's 50%) into decimals
        # in their info boxes."
        expected = {
            main.Card.FACTORY: "0.5",
            main.Card.CHALLENGER: "0.5",
            main.Card.MARKET: "0.75",
            main.Card.WHOLESALER: "0.25",
            main.Card.EARTHQUAKE: "0.1",
        }
        for value, figure in expected.items():
            with self.subTest(card=main.Card.name(value)):
                card = main.CardItem(value, main.Card.PRICES[value])
                rows = self.game._describe_item(card)
                self.assertIn(figure, rows[0][1])
                self.assertIn(figure, main.components.magnitude_number_texts(card))
                for _label, line in rows:
                    self.assertNotIn("%", line)
        for value in main.Card.ORDER:
            item = main.CardItem(value, main.Card.PRICES.get(value, 20))
            for _label, line in self.game._describe_item(item):
                self.assertNotIn("%", line, main.Card.name(value))
        self.assertIn("1 of their impact speed",
                      main.effect_description(main.Effect.BOUNCY))
        self.assertIn("0.5 of their entering speed",
                      main.effect_description(main.Effect.STICKY))
        for effect in main.Effect.REAL_ORDER:
            self.assertNotIn("%", main.effect_description(effect),
                             main.Effect.name(effect))

    def test_ratio_cards_write_the_number_their_line_shows(self):
        glitch = main.CardItem(main.Card.GLITCH,
                               main.Card.PRICES[main.Card.GLITCH])
        self.assertIn("24", main.components.magnitude_number_texts(glitch))
        skater = main.CardItem(main.Card.SKATER,
                               main.Card.PRICES[main.Card.SKATER])
        self.assertIn("1.2", main.components.magnitude_number_texts(skater))

    def test_word_written_card_magnitudes_also_state_an_underlined_number(self):
        cards = (main.Card.GARDEN, main.Card.FACTORY, main.Card.HOARD,
                 main.Card.THOUSAND_HANDED, main.Card.CHALLENGER,
                 main.Card.ODYSSEY, main.Card.PROSPECTOR, main.Card.TINKERER,
                 main.Card.SHOPKEEPER)
        for value in cards:
            with self.subTest(card=main.Card.name(value)):
                item = main.CardItem(value, 10)
                slots = main.components.item_magnitude_slots(item)
                texts = main.components.magnitude_number_texts(item)
                words = [word for _label, line in
                         self.game._describe_item_rows(item)[1]
                         for word in line.split()]
                for slot in slots:
                    self.assertTrue(
                        any(main.ui._is_magnitude_word(word,
                                                       {slot.text(item.magnitude(slot.key))})
                            for word in words),
                        (main.Card.name(value), slot.key, slot.text(item.magnitude(slot.key)), words))
                    self.assertTrue(texts)

    def test_every_card_description_states_its_final_magnitudes(self):
        # User request: "for unplayable cards, their first section of their info
        # pop-up that contains their full description contains that card's
        # underlined, final magnitude after all calculations, instead of the
        # base magnitude."
        for value in main.Card.ORDER:
            with self.subTest(card=main.Card.name(value)):
                item = main.CardItem(value, main.Card.PRICES.get(value, 20))
                slots = main.components.item_magnitude_slots(item)
                if not slots:
                    continue
                base_line = self.game._describe_item(item)[0][1]
                self.game.scale_item_magnitudes(item, 1.5, label="Strength")
                label, line = self.game._describe_item(item)[0]
                self.assertEqual(label, f"Card - {main.Card.name(value)}")
                self.assertNotEqual(line, base_line)
                texts = main.components.magnitude_number_texts(item)
                words = line.split()
                for slot in slots:
                    if slot.key == "ratio":
                        # A measured card states the payoff its ratio buys.
                        continue
                    wanted = slot.text(
                        main.components.item_magnitude(item, slot.key))
                    self.assertTrue(
                        any(main.ui._is_magnitude_word(word, texts)
                            and main.ui._is_magnitude_word(word, {wanted})
                            for word in words),
                        (main.Card.name(value), slot.key, wanted, line, words))


class LuckyMagnitudeTests(GameTestCase):
    """The Lucky scorer's four numbers are magnitudes wherever they are listed.

    User request: "make sure that the 'lucky' scorer which has a 0.33 chance of
    +20 mult and a 0.11 chance of +40$, has each number listed (0.33, 20, 0.11,
    40) counted as a magnitude." Lucky declares no ``amount`` at all: its four
    numbers ARE the scorer's magnitudes (see Scorer.MAGNITUDES), so they have to
    be the numbers the box underlines and lists, the numbers Strength raises,
    the numbers a block built from the piece carries, and the numbers the
    block's height multiplies.
    """

    def _piece(self):
        piece = main.Component.scorer_component(main.Scorer.LUCKY, amount=0)
        self.game.toolbox.add(piece)
        return piece

    def _lucky_block(self, row=0, amount=None):
        block = main.Block(0, row, scorer=main.Scorer.LUCKY)
        if amount is not None:
            block.scorer_amount = amount
        self.game.grid[(0, row)] = block
        return block

    def test_the_piece_declares_all_four_of_its_numbers(self):
        piece = self._piece()

        slots = main.components.item_magnitude_slots(piece)

        self.assertEqual([slot.key for slot in slots],
                         ["mult", "cash", "chance_mult", "chance_cash"])
        self.assertEqual(main.components.item_magnitude(piece, "mult"), 20)
        self.assertEqual(main.components.item_magnitude(piece, "cash"), 40)
        self.assertAlmostEqual(main.components.item_magnitude(piece, "chance_mult"), 0.33)
        self.assertAlmostEqual(main.components.item_magnitude(piece, "chance_cash"), 0.11)
        # ...so the box writes and underlines every one of them.
        self.assertEqual(set(main.components.magnitude_number_texts(piece)),
                         {"20", "40", "0.33", "0.11"})

    def test_the_piece_is_no_longer_described_by_a_zero(self):
        piece = self._piece()
        self.assertNotIn("amount", [s.key for s in
                                    main.components.item_magnitude_slots(piece)])

    def test_strength_raises_all_four_numbers(self):
        piece = self._piece()
        changed = self.game.scale_item_magnitudes(piece, 2.0)

        self.assertEqual(len(changed), 4)
        self.assertEqual(main.components.item_magnitude(piece, "mult"), 40)
        self.assertEqual(main.components.item_magnitude(piece, "cash"), 80)
        self.assertAlmostEqual(main.components.item_magnitude(piece, "chance_mult"), 0.66)
        self.assertAlmostEqual(main.components.item_magnitude(piece, "chance_cash"), 0.22)

    def test_a_block_built_from_the_raised_piece_carries_the_numbers(self):
        piece = self._piece()
        self.game.scale_item_magnitudes(piece, 2.0)
        self.game._use_component(piece)
        self.game._assemble_block()

        block = self.game.selected_toolbox_item
        self.assertEqual(block.scorer, main.Scorer.LUCKY)
        self.assertEqual(main.components.item_magnitude(block, "mult"), 40)
        self.assertEqual(main.components.item_magnitude(block, "cash"), 80)
        self.assertAlmostEqual(main.components.item_magnitude(block, "chance_mult"), 0.66)

    def test_the_carried_numbers_survive_being_put_down_and_picked_up(self):
        piece = self._piece()
        self.game.scale_item_magnitudes(piece, 2.0)
        self.game._use_component(piece)
        self.game._assemble_block()
        self.game._place_block_at(4, 4)
        placed = self.game.grid[(4, 4)]

        self.assertEqual(main.components.item_magnitude(placed, "mult"), 40)
        # Taken up again as a block item it still carries them...
        self.game._erase_block_at(4, 4)
        item = [i for i in self.game.toolbox.items
                if getattr(i, "scorer", None) == main.Scorer.LUCKY][-1]
        self.assertEqual(main.components.item_magnitude(item, "mult"), 40)
        # ...and put back down they are still there.
        self.game._arm_block(item)
        self.game._place_block_at(4, 4)
        self.assertEqual(main.components.item_magnitude(self.game.grid[(4, 4)], "mult"), 40)

    def test_the_height_multiplies_the_two_rewards_and_the_two_chances(self):
        # The height rule multiplies "all of a block's magnitudes" (see
        # Game.height_factor), and these four are its magnitudes.
        self.game.grid[(0, 5)] = main.Block(0, 5, scorer=main.Scorer.START)
        block = self._lucky_block(row=3)          # two rows above the Start
        block.height_factor = self.game.height_factor(block)
        self.assertAlmostEqual(block.height_factor, 1.08)
        self.game._refresh_height_factors()
        block.height_factor = self.game.height_factor(block)

        with mock.patch.object(self.game.run_rng, "random",
                               return_value=0.0):
            rolled = self.game._roll_random_output(main.Scorer.LUCKY, block)
        self.assertTrue(rolled["mult"])
        self.assertTrue(rolled["cash"])
        self.game.cash = 0
        self.game.score_mult = 0
        marble = self._add_marble()
        self.game.run_active = True
        with mock.patch.object(self.game, "_run_random_result",
                               return_value={"mult": True, "cash": True}):
            self.game._apply_block_score_effect(marble, block)
        # 20 mult and $40, both at x1.08.
        self.assertAlmostEqual(self.game.score_mult, 20 * 1.08)
        self.assertEqual(self.game.cash, round(40 * 1.08))

    def test_the_height_raises_the_two_chances(self):
        self.game.grid[(0, 5)] = main.Block(0, 5, scorer=main.Scorer.START)
        block = self._lucky_block(row=1)          # four rows above the Start
        block.height_factor = self.game.height_factor(block)
        self.assertAlmostEqual(block.height_factor, 1.16)
        # A roll of 0.37 beats the catalogue 0.33 and loses to 0.33 x 1.16.
        with mock.patch.object(self.game.run_rng, "random",
                               return_value=0.37):
            rolled = self.game._roll_random_output(main.Scorer.LUCKY, block)
        self.assertTrue(rolled["mult"])
        self.assertFalse(rolled["cash"])

    def test_luckys_numbers_are_not_resonated(self):
        # A block's own effects scale the scorers in Scorer.RESONANT; Lucky's
        # four numbers are a set of fixed rewards (see Game._scorer_slot_amount).
        self.assertNotIn(main.Scorer.LUCKY, main.Scorer.RESONANT)
        self.assertNotIn(main.Scorer.RANDOM, main.Scorer.RESONANT)

    def test_the_other_declared_scorers_declare_their_numbers_too(self):
        # The same rule for the rest of Scorer.MAGNITUDES: Random's three
        # rewards, and Sharp's break chance beside the amount it still has.
        rnd = main.Component.scorer_component(main.Scorer.RANDOM, amount=0)
        self.assertEqual([slot.key for slot in
                          main.components.item_magnitude_slots(rnd)],
                         ["chips", "mult", "xmult"])
        sharp = main.Component.scorer_component(main.Scorer.SHARP, amount=2)
        self.assertEqual([slot.key for slot in
                          main.components.item_magnitude_slots(sharp)],
                         ["amount", "chance"])


class MatchGroupRandomLuckyMagnitudeTests(GameTestCase):
    """Random/Lucky match-group cards carry the scorer's own numbers."""

    def _card(self, scorer, group=None):
        group = main.MATCH_GROUPS[0] if group is None else group
        return main.make_card_item(main.match_group_card(group, scorer))

    def test_every_match_group_card_declares_the_scorers_numbers(self):
        for group in main.MATCH_GROUPS:
            with self.subTest(group=group):
                random_card = self._card(main.Scorer.RANDOM, group)
                self.assertEqual(
                    [slot.key for slot in
                     main.components.item_magnitude_slots(random_card)],
                    ["chips", "mult", "xmult"])
                lucky_card = self._card(main.Scorer.LUCKY, group)
                self.assertEqual(
                    [slot.key for slot in
                     main.components.item_magnitude_slots(lucky_card)],
                    ["mult", "cash", "chance_mult", "chance_cash"])

    def test_the_description_states_the_cards_own_numbers(self):
        card = self._card(main.Scorer.RANDOM)
        main.components.set_item_magnitude(card, "chips", 123)
        text = main.card_description(
            card.value, card.amount,
            main.components.item_magnitude_values(card), item=card)
        self.assertIn("+123 chips", text)

        lucky = self._card(main.Scorer.LUCKY)
        main.components.set_item_magnitude(lucky, "mult", 77)
        lucky_text = main.card_description(
            lucky.value, lucky.amount,
            main.components.item_magnitude_values(lucky), item=lucky)
        self.assertIn("+77 mult", lucky_text)

    def test_firing_the_cards_pays_their_own_numbers(self):
        random_card = self._card(main.Scorer.RANDOM)
        main.components.set_item_magnitude(random_card, "chips", 123)
        before_chips = self.game.score_chips
        with mock.patch.object(self.game, "_run_random_result",
                               return_value={"reward": 0}):
            main.cards._fire_flat_scorer(
                self.game, random_card, main.Scorer.RANDOM)
        self.assertEqual(self.game.score_chips, before_chips + 123)

        lucky_card = self._card(main.Scorer.LUCKY)
        main.components.set_item_magnitude(lucky_card, "mult", 77)
        main.components.set_item_magnitude(lucky_card, "cash", 88)
        before_mult = self.game.score_mult
        before_cash = self.game.card_cash_run_gain
        with mock.patch.object(self.game, "_run_random_result",
                               return_value={"mult": True, "cash": True}):
            main.cards._fire_flat_scorer(
                self.game, lucky_card, main.Scorer.LUCKY)
        self.assertEqual(self.game.score_mult, before_mult + 77)
        self.assertEqual(self.game.card_cash_run_gain, before_cash + 88)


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
class MagnitudeRollTests(GameTestCase):
    """Every item's numbers are rolled, not only a scorer's amount.

    User request: "randomize the magnitudes of all items using the same
    distribution as is already implemented." The distribution is the one every
    magnitude has always rolled on (see rolling.roll_magnitude): one draw per
    slot, around the CATALOGUE average, so a card's ratio, an action's draws, a
    tool's steps, a passive's chips, a scorer's odds and an effect's clock are
    rolled exactly as a scorer's amount is (see rolling.roll_item_magnitudes).
    """

    def _lucky(self):
        """A Lucky block: a scorer whose four numbers its own line never says."""
        return main.Block(0, 0, shape=main.Shape.RECT, effect=main.Effect.NONE,
                          scorer=main.Scorer.LUCKY, scorer_amount=0)

    def _yeetus(self):
        """A block whose effect carries a second magnitude (the chase clock)."""
        return main.Block(0, 0, shape=main.Shape.RECT, effect=main.Effect.YEETUS,
                          scorer=main.Scorer.CHIPS_ADD, scorer_amount=30,
                          effects=[main.Effect.YEETUS],
                          effect_amounts={main.Effect.YEETUS: 200})

    def test_the_average_a_slot_rolls_around_is_the_catalogues(self):
        # A slot answers the number a FRESH item comes with, whatever the item
        # carries now: an item that already rolled — or was strengthened — still
        # rolls around the catalogue (see rolling.catalogue_magnitude).
        def average_of(item, key):
            slots = {slot.key: slot for slot in
                     main.components.item_magnitude_slots(item)}
            return main.rolling.catalogue_magnitude(item, slots[key])

        piece = main.Component.scorer_component(main.Scorer.CHIPS_ADD, amount=99)
        self.assertEqual(average_of(piece, "amount"),
                         main.Scorer.DEFAULT_AMOUNT[main.Scorer.CHIPS_ADD])
        effect = main.Component.effect_component(main.Effect.BOUNCY, magnitude=999)
        self.assertEqual(average_of(effect, "amount"),
                         main.Effect.MAGNITUDE[main.Effect.BOUNCY])
        chisel = main.ToolItem(main.Tool.CHISEL, amount=7)
        self.assertEqual(average_of(chisel, "amount"),
                         main.Tool.amount(main.Tool.CHISEL))
        concrete = main.PassiveItem(main.Passive.CONCRETE, amount=7)
        self.assertEqual(average_of(concrete, "amount"),
                         main.Passive.amount(main.Passive.CONCRETE))
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 99, 20, "Block",
                               effects=[main.Effect.PISTON],
                               effect_amounts={main.Effect.PISTON: 999})
        self.assertEqual(average_of(block, "amount"),
                         main.Scorer.DEFAULT_AMOUNT[main.Scorer.CHIPS_ADD])
        self.assertEqual(average_of(block, f"effect:{main.Effect.PISTON}"),
                         main.Effect.MAGNITUDE[main.Effect.PISTON])
        # A slot a TABLE declares keeps its own base: a card's ratio, a scorer's
        # odds, the clock an effect runs for.
        card = main.CardItem(main.Card.ATTRITION,
                             main.Card.PRICES.get(main.Card.ATTRITION, 20))
        self.assertEqual(average_of(card, "ratio"),
                         main.MAGNITUDES.CARD_RATIOS[main.Card.ATTRITION])
        self.assertEqual(average_of(self._lucky(), "mult"),
                         main.MAGNITUDES.LUCKY_MULT)
        self.assertEqual(average_of(self._lucky(), "chance_cash"),
                         main.MAGNITUDES.LUCKY_CASH_CHANCE)
        clock = main.components.effect_time_key(main.Effect.YEETUS)
        self.assertEqual(average_of(self._yeetus(), clock),
                         main.MAGNITUDES.YEETUS_TIME)

    def test_every_magnitude_an_item_declares_is_rolled_the_same_way(self):
        # One seed, replayed: each slot is the draw roll_magnitude makes of its
        # own average, in the order the info box lists them — so the roll a
        # card's ratio gets is the very roll a scorer's amount has always got.
        items = [
            main.CardItem(main.Card.THE_ONE_DIE,
                          main.Card.PRICES[main.Card.THE_ONE_DIE]),
            main.CardItem(main.Card.BATTERY,
                          main.Card.PRICES[main.Card.BATTERY]),
            main.ActionItem(main.Action.LANTERN,
                            main.Action.PRICES[main.Action.LANTERN]),
            main.ToolItem(main.Tool.CHISEL, main.Tool.PRICES[main.Tool.CHISEL]),
            main.PassiveItem(main.Passive.CONCRETE,
                             main.Passive.PRICES[main.Passive.CONCRETE]),
            main.Component.scorer_component(main.Scorer.CHIPS_ADD),
            self._lucky(),
            self._yeetus(),
        ]
        for item in items:
            slots = main.components.item_magnitude_slots(item)
            with self.subTest(item=f"{type(item).__name__} ({len(slots)} slots)"):
                random.seed(31337)
                main.roll_item_magnitudes(item)
                got = [main.components.item_magnitude(item, slot.key)
                       for slot in slots]
                random.seed(31337)
                want = [main.roll_magnitude(
                            main.rolling.catalogue_magnitude(item, slot))
                        for slot in slots]
                self.assertEqual(got, want)
                self.assertNotEqual(got, [slot.base for slot in slots])

    def test_the_roll_is_made_around_the_catalogue_whatever_was_rolled_before(self):
        # Rolled twice from the one seed, the second roll is the catalogue's draw
        # again: a strong roll never drags the next one up with it.
        card = main.CardItem(main.Card.ATTRITION,
                             main.Card.PRICES.get(main.Card.ATTRITION, 20))
        random.seed(11)
        main.roll_item_magnitudes(card)
        first = main.components.item_magnitude(card, "ratio")
        random.seed(11)
        main.roll_item_magnitudes(card)
        self.assertEqual(main.components.item_magnitude(card, "ratio"), first)
        random.seed(11)
        self.assertEqual(main.roll_magnitude(
            main.MAGNITUDES.CARD_RATIOS[main.Card.ATTRITION]), first)

    def test_an_item_with_no_magnitude_draws_nothing(self):
        # A shape, a structure and a pack declare no number, so they are left
        # exactly as they are and the roller takes no draw at all.
        shape = main.Component.shape_component(main.Shape.PIPE)
        self.assertEqual(main.components.item_magnitude_slots(shape), ())
        random.seed(3)
        before = random.random()
        random.seed(3)
        self.assertIs(main.roll_item_magnitudes(shape), shape)
        self.assertEqual(random.random(), before)

    def test_the_shop_deals_rolled_magnitudes(self):
        # The one door every shelf offer and pack option comes through rolls
        # every slot the item declares (see Shop._offer_of).
        random.seed(2024)
        dealt = 0
        rolled_slots = 0
        for source in (main.Pack.CARD, main.Pack.SCORER, main.Pack.EFFECT,
                       main.Pack.TOOL):
            for _ in range(12):
                item = self.game.shop._offer_of(source, 0, 0)
                for slot in main.components.item_magnitude_slots(item):
                    average = main.rolling.catalogue_magnitude(item, slot)
                    if not average:
                        continue    # a slot with no average rolls nothing
                    dealt += 1
                    if (main.components.item_magnitude(item, slot.key)
                            != average):
                        rolled_slots += 1
        self.assertGreater(dealt, 20)
        self.assertGreater(rolled_slots, dealt * 0.9)

    def test_a_card_a_door_deals_rolls_every_number_it_declares(self):
        # make_card_item is the card door (the shop, a grant, a conversion), so
        # a whole card that arrives there has rolled the numbers its own table
        # declares — the One Die's four among them.
        random.seed(6)
        die = main.make_card_item(main.Card.THE_ONE_DIE)
        slots = main.components.item_magnitude_slots(die)
        self.assertNotEqual(
            [main.components.item_magnitude(die, slot.key) for slot in slots],
            [slot.base for slot in slots])
        # A match-group card's scorer half is its own magnitude slot, rolled
        # and logged like any other item's numbers.
        card = main.make_card_item(main.match_group_card(
            main.MATCH_GROUPS[0], main.Scorer.CHIPS_ADD))
        self.assertTrue(card.amount)
        slots = main.components.item_magnitude_slots(card)
        self.assertEqual([slot.key for slot in slots], ["amount"])
        self.assertEqual(main.components.item_magnitude(card, "amount"),
                         card.amount)
        self.assertTrue(main.components.magnitude_calculation(card, slots[0]))

    def test_a_granted_part_and_a_granted_block_are_rolled(self):
        # The conversion grants hand over rolled goods too, not only the shop's
        # (see Game._grant_random_component / _grant_random_block).
        random.seed(909)
        for _ in range(20):
            self.game._grant_random_component()
            part = self.game.toolbox.items[-1]
            slots = main.components.item_magnitude_slots(part)
            if not slots:
                continue    # a shape part declares no number
            # A slot with no average (an on/off effect) has nothing to roll.
            averages = [main.rolling.catalogue_magnitude(part, slot)
                        for slot in slots]
            if not any(averages):
                continue
            self.assertTrue(
                any(main.components.item_magnitude(part, slot.key)
                    != average
                    for slot, average in zip(slots, averages)),
                getattr(part, "name", "part"))
        random.seed(808)
        self.game._grant_random_block()
        block = self.game.toolbox.items[-1]
        self.assertTrue(any(
            main.components.item_magnitude(block, slot.key)
            != main.rolling.catalogue_magnitude(block, slot)
            for slot in main.components.item_magnitude_slots(block)))

    def test_earthquake_raises_every_magnitude_a_pack_deals(self):
        # The raise is applied to the ROLL, so it now reaches the numbers that
        # never rolled before as well: a card's energy, an action's draws.
        shop = self.game.shop

        def deals():
            """What one seeded run of offers gives, slot by slot."""
            random.seed(77)
            out = []
            for source in (main.Pack.CARD, main.Pack.TOOL, main.Pack.SCORER,
                           main.Pack.CARD):
                item = shop._offer_of(source, 0, 0)
                out.append((item, [
                    (slot, main.components.item_magnitude(item, slot.key))
                    for slot in main.components.item_magnitude_slots(item)]))
            return out

        plain = deals()
        self.game.cards.append(main.CardItem(main.Card.EARTHQUAKE, 38))
        self._seat_cards()
        raised = deals()
        for (item, slots), (same, raised_slots) in zip(plain, raised):
            # The same item (the same draws pick its parts), at a raised number.
            self.assertEqual(getattr(item, "value", None),
                             getattr(same, "value", None))
            self.assertEqual([slot.key for slot, _ in slots],
                             [slot.key for slot, _ in raised_slots])
            for (slot, was), (_, now) in zip(slots, raised_slots):
                average = main.rolling.catalogue_magnitude(item, slot)
                self.assertAlmostEqual(
                    now,
                    round(was * main.EARTHQUAKE_MAGNITUDE_FACTOR,
                          main.magnitude_precision(average)),
                    msg=slot.key)

    def test_the_cauchy_scale_is_three_times_as_strict(self):
        # User request: "make the cauchy distribution 3x as strict (closer to
        # average)." The Cauchy scale is one third of the old 2 -> 2/3.
        self.assertAlmostEqual(main.MAGNITUDE_SCALE, 2 / 3)
        self.assertAlmostEqual(main.components.MAGNITUDE_SPREAD, 4 / 9)
        with mock.patch("rolling.random.uniform", return_value=math.pi / 4):
            self.assertAlmostEqual(main.roll_magnitude_deviation(), 2 / 3)

    def test_a_negative_item_flips_the_numbers_a_roll_gave_it(self):
        # The modifier rewrites every magnitude the item carries (see
        # negate_item_magnitudes) — the numbers a door rolled included, not only
        # the catalogue's.
        random.seed(52)
        piece = main.Component.scorer_component(main.Scorer.CHIPS_ADD)
        main.roll_item_magnitudes(piece)
        rolled = piece.amount
        self.assertGreater(rolled, 0)
        self.assertTrue(main.negate_item_magnitudes(piece))
        self.assertEqual(piece.amount,
                         main.components.scale_magnitude(
                             rolled, main.NEGATIVE_FACTOR))


class MagnitudeCalculationTests(GameTestCase):
    """The box shows every stage that got a magnitude to the number it has.

    User request: "in any item's info pop-up, show each stage of calculation for
    an item's magnitude: [base], +[rolled magnitude], *[modifiers ex
    golden/diamond, negative, strength, etc.] so that the process for how that
    item got the magnitude it has is perfectly clear."
    """

    def _rows(self, item):
        return dict(self.game._describe_item(item))

    def _rolled_piece(self, scorer=main.Scorer.CHIPS_ADD, seed=11):
        random.seed(seed)
        piece = main.Component.scorer_component(scorer)
        main.roll_item_magnitudes(piece)
        return piece

    def _number(self, value):
        return main.components._stage_number(value)

    def test_the_chain_reads_base_roll_and_final(self):
        piece = self._rolled_piece()
        base = main.components.magnitude_base(piece,
                                              piece.magnitude_slots()[0])
        delta = self._number(piece.amount - base)
        signed = delta if delta.startswith("-") else f"+{delta}"
        row = self._rows(piece)["Magnitudes"]
        signs = main.components.magnitude_roll_signs(base,
                                                      piece.amount - base)
        grade = f" ({signs})" if signs else ""
        # "[base] +[roll] ([signs]) = [final]"
        self.assertEqual(row, f"{self._number(base)} {signed} rolled{grade}"
                              f" = {self._number(piece.amount)}")

    def test_every_modifier_is_its_own_stage_in_the_order_applied(self):
        piece = self._rolled_piece()
        base = main.components.magnitude_base(piece,
                                              piece.magnitude_slots()[0])
        delta = self._number(piece.amount - base)
        self.game.scale_item_magnitudes(piece, 1.5, label="Strength")
        main.negate_item_magnitudes(piece)

        row = self._rows(piece)["Magnitudes"]

        self.assertIn(f"{self._number(base)} {delta} rolled", row)
        self.assertIn("\u00d71.5 Strength", row)
        self.assertIn("\u00d7-6 negative", row)
        # ...in the order they happened, ending on the number it holds now.
        self.assertLess(row.index("rolled"), row.index("Strength"))
        self.assertLess(row.index("Strength"), row.index("negative"))
        self.assertTrue(row.endswith(f"= {self._number(piece.amount)}"))

    def test_a_golden_fold_shows_the_copy_it_swallowed(self):
        random.seed(21)
        first = main.Component.scorer_component(main.Scorer.CHIPS_ADD)
        second = main.Component.scorer_component(main.Scorer.CHIPS_ADD)
        main.roll_item_magnitudes(first)
        main.roll_item_magnitudes(second)
        swallowed = second.amount
        self.game.toolbox.add(first)
        self.game.toolbox.add(second)

        self.game._combine_items(first, [second])
        row = self._rows(first)["Magnitudes"]

        self.assertEqual(main.Quality.of(first), main.Quality.GOLDEN)
        self.assertIn(f"+{self._number(swallowed)} golden", row)
        self.assertTrue(row.endswith(f"= {self._number(first.amount)}"))

    def test_the_chain_adds_up(self):
        # base, then every stage in order, IS the number the item carries.
        piece = self._rolled_piece(seed=5)
        self.game.scale_item_magnitudes(piece, 1.5, label="Strength")
        slot = piece.magnitude_slots()[0]
        total = main.components.magnitude_base(piece, slot)
        for op, value, _label in main.magnitude_stages(piece, slot.key):
            if op == main.components.MAGNITUDE_STAGE_ADD:
                total = total + value
            elif op == main.components.MAGNITUDE_STAGE_DIVIDE:
                total = main.components.scale_magnitude(total, 1.0 / value)
            else:
                total = main.components.scale_magnitude(total, value)
        self.assertAlmostEqual(total, piece.amount, places=2)

    def _printed_total(self, text):
        """A chain AS PRINTED, worked out the way a player would: the numbers on
        the page, in order, off a calculator."""
        chain, _sep, printed = text.rpartition(" = ")

        def roll_factor(match):
            sign = 1 if match.group(1) == "+" else -1
            factor = 1 + sign * float(match.group(2))
            number = f"{factor:.9f}".rstrip("0").rstrip(".")
            return f"\u00d7{number} rolled"

        # A ratio card's roll is written as a relative factor in parentheses;
        # fold it back into a single multiplication token for the walk below.
        chain = re.sub(
            r"\u00d7 \(1 ([+-]) ([0-9.]+) rolled(?: \((?:\++|-+)\))?\)",
            roll_factor, chain)
        tokens = [token for token in chain.split()
                  if not re.fullmatch(r"\((?:\++|-+)\)", token)]
        total = float(tokens[0])
        for operand, _label in zip(tokens[1::2], tokens[2::2]):
            if operand.startswith("\u00d7"):
                total *= float(operand[1:])
            elif operand.startswith("\u00f7"):
                total /= float(operand[1:])
            else:
                total += float(operand)
        return total, float(printed)

    def _stacked(self, item):
        """Every kind of stage on one item: roll, Strength, golden, negative."""
        random.seed(3)
        main.roll_item_magnitudes(item)
        self.game.scale_item_magnitudes(item, 1.5, label="Strength")
        self.game._add_item_magnitudes(item, self.game._item_magnitudes(item),
                                       label="golden")
        main.negate_item_magnitudes(item)
        self.game.scale_item_magnitudes(item, 3.0, label="Strength")
        return item

    def test_the_printed_chain_adds_up(self):
        # User report: "in your example, (30 + 6.6) * 1.5 is not 36.6" — the
        # numbers a chain PRINTS are the numbers it is worth, so the arithmetic
        # written in the box is the arithmetic a calculator gives back. Two
        # decimals a stage (as this used to keep) turned 30 + 6.6 = 36.6 into a
        # chain reading "×1.5 = 54.9" only by luck and broke on every fraction:
        # 0.33 + 0.072 rolled = 0.402 ×1.5 Strength = 0.6 was no sum at all.
        for item in (self._stacked(main.Component.scorer_component(
                                    main.Scorer.CHIPS_ADD)),
                     self._stacked(main.make_card_item(main.Card.PAINTING)),
                     self._stacked(main.ToolItem(main.Tool.CHISEL, 0))):
            for slot in item.magnitude_slots():
                text = main.magnitude_calculation(item, slot)
                if not text:
                    continue
                total, printed = self._printed_total(text)
                self.assertAlmostEqual(total, printed, places=6, msg=text)

    def test_a_ratio_calculation_starts_at_the_cards_base_magnitude(self):
        # User request: "when showing magnitude calculations in an item's info
        # box, make the starting number that item's base magnitude instead of
        # just 1. Ex. instead of '1 + 0.02 rolled = 1.02' for a 'glitch' card,
        # make it '24 * (1 + 0.02 rolled) = 24.48'."
        glitch = main.CardItem(main.Card.GLITCH,
                               main.Card.PRICES[main.Card.GLITCH])
        slot = glitch.magnitude_slots()[0]
        glitch.set_magnitude("ratio", 1.02)
        main.components.record_magnitude_stage(
            glitch, slot.key, main.components.MAGNITUDE_STAGE_ADD, 0.02,
            main.components.MAGNITUDE_ROLL_LABEL)
        self.assertEqual(
            main.components.magnitude_calculation(glitch, slot),
            "24 \u00d7 (1 + 0.02 rolled (+)) = 24.48")

    def test_ratio_cards_start_from_their_own_payoff_magnitude(self):
        cases = ((main.Card.PAINTING, "0.7"),
                 (main.Card.PILLAR, "2"),
                 (main.Card.SKATER, "0.2"),
                 (main.Card.STENCIL, "1"),
                 (main.Card.ATTRITION, "4"))
        for value, base in cases:
            with self.subTest(card=main.Card.name(value)):
                random.seed(11)
                card = main.CardItem(value, main.Card.PRICES[value])
                main.roll_item_magnitudes(card)
                slot = card.magnitude_slots()[0]
                text = main.components.magnitude_calculation(card, slot)
                self.assertTrue(text.startswith(f"{base} \u00d7 (1 "), text)
                total, printed = self._printed_total(text)
                self.assertAlmostEqual(total, printed, places=6, msg=text)

    def test_a_repeating_average_starts_from_the_number_it_rolls_at(self):
        # A Painting's ratio averages 0.023333333..., which is 0.02333 at the
        # five places it rolls at. The chain starts from THAT number, or its
        # first two terms would not make its rolled value: the deviation has to
        # be measured from the number printed beside it.
        card = main.make_card_item(main.Card.PAINTING)
        main.roll_item_magnitudes(card)
        slot = next(slot for slot in card.magnitude_slots() if slot.key == "ratio")
        base = main.components.magnitude_chain_base(card, slot)
        delta = main.magnitude_stages(card, slot.key)[0][1]

        self.assertEqual(main.components._stage_number(base + delta),
                         main.components._stage_number(card.magnitude("ratio")))

    def test_a_magnified_item_states_the_base_it_started_from(self):
        # ...even one that never rolled: the base is the first term.
        card = main.CardItem(main.Card.THE_ONE_DIE,
                             main.Card.PRICES[main.Card.THE_ONE_DIE])
        self.game.cards.append(card)
        self.game._on_item_gained(card)
        action = main.ActionItem(main.Action.STRENGTH,
                                 main.Action.PRICES[main.Action.STRENGTH])
        self.game._adopt_action(action)
        self.game._action_strength(action, card)

        row = self._rows(card)["Magnitudes"]
        # the cap: 10 x 1.5 = 15, named by its slot because the card has four
        cap = next(slot for slot in card.magnitude_slots() if slot.key == "cap")
        self.assertIn(f"{cap.label} 10 \u00d71.5 Strength"
                      f" = {self._number(card.magnitude('cap'))}", row)

    def test_an_item_nothing_happened_to_shows_no_calculation(self):
        card = main.CardItem(main.Card.THE_ONE_DIE,
                             main.Card.PRICES[main.Card.THE_ONE_DIE])
        self.assertNotIn("Magnitudes", self._rows(card))
        block = main.Block(3, 3, shape=main.Shape.RECT,
                           scorer=main.Scorer.CHIPS_ADD, scorer_amount=30)
        self.assertNotIn("Magnitudes", self._rows(block))

    def test_a_slot_that_is_nothing_and_stays_nothing_is_left_out(self):
        # A Lucky block's scorer amount is 0: "0 +0 rolled = 0" is not a
        # calculation worth reading.
        block = main.Block(3, 3, shape=main.Shape.RECT, scorer=main.Scorer.LUCKY)
        main.roll_item_magnitudes(block)
        row = self._rows(block)["Magnitudes"]
        self.assertNotIn("Scorer 0", row)
        self.assertIn("Mult 20", row)        # ...while its real numbers do show

    def test_a_negative_delta_keeps_a_single_sign(self):
        for seed in range(20):
            piece = self._rolled_piece(seed=seed)
            row = self._rows(piece)["Magnitudes"]
            arithmetic = row.split(" rolled", 1)[0]
            self.assertNotIn("+-", row)
            self.assertNotIn("--", arithmetic)

    def test_a_blocks_calculation_is_readable_on_the_board(self):
        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.CHIPS_ADD, 30, 10, "Rect +Chips")
        main.roll_item_magnitudes(item)
        self.game.toolbox.add(item)
        self.game._equip_block(item)
        self.game.set_item_cell(item, (3, 3))
        self.game._place_block_at(3, 3)
        block = self.game.grid[(3, 3)]

        self.assertEqual(self._rows(block)["Magnitudes"],
                         self._rows(item)["Magnitudes"])
        self.assertIn("rolled", self._rows(block)["Magnitudes"])

    def test_assembling_a_block_keeps_its_parts_calculations(self):
        scorer = self._rolled_piece(seed=9)
        effect = main.Component.effect_component(main.Effect.BOUNCY)
        main.roll_item_magnitudes(effect)
        shape = main.Component.shape_component(main.Shape.RECT)
        self.game.toolbox.add(shape)
        self.game.toolbox.add(scorer)
        self.game.toolbox.add(effect)
        self.game._use_component(shape)
        self.game._use_component(scorer)
        self.game._use_component(effect)

        self.game._assemble_block()

        block = self.game.selected_toolbox_item
        self.assertEqual(main.magnitude_stages(block, "amount"),
                         main.magnitude_stages(scorer, "amount"))
        self.assertEqual(
            main.magnitude_stages(block, f"effect:{main.Effect.BOUNCY}"),
            main.magnitude_stages(effect, "amount"))
        row = self._rows(block)["Magnitudes"]
        # ...each part's chain lands on the number that part gave the block
        self.assertTrue(row.startswith("Scorer "), row)
        self.assertIn(f"= {self._number(block.scorer_amount)} | Bouncy ", row)
        # Bouncy stores whole percent points and shows them as a decimal.
        self.assertTrue(
            row.endswith(f"= {self._number(effect.amount / 100)}"), row)

    def test_the_calculation_rides_through_a_save(self):
        piece = self._rolled_piece(seed=13)
        self.game.toolbox.add(piece)
        self.game.save_slot = 7
        save_system.save_game(self.game)
        fresh = main.Game()
        fresh.title_screen = False
        save_system.load_slot(fresh, 7)

        restored = next(item for item in fresh.toolbox.items
                        if getattr(item, "kind", None) == main.Component.SCORER
                        and item.value == main.Scorer.CHIPS_ADD)
        self.assertEqual(main.magnitude_stages(restored),
                         main.magnitude_stages(piece))
        self.assertEqual(dict(fresh._describe_item(restored))["Magnitudes"],
                         self._rows(piece)["Magnitudes"])


class RollSignTests(GameTestCase):
    """Rolled options show how far their magnitudes moved from normal.

    User request: "when showing an option in any pack or shop, add green + signs
    if the rolled magnitude is higher than normal, with more plus signs for a
    roll that is way higher than normal, and vice versa for red - signs. In the
    magnitude calculation in an item's info box, add these + or - signs next to
    the 'rolled' word: ex '+1.0 rolled (++)'. change the color of this text to
    green or red to match."
    """

    def _piece(self, delta):
        piece = main.Component.scorer_component(main.Scorer.CHIPS_ADD)
        piece.amount = 30 + delta
        main.components.record_magnitude_stage(
            piece, "amount", main.components.MAGNITUDE_STAGE_ADD, delta,
            main.components.MAGNITUDE_ROLL_LABEL)
        return piece

    def test_more_signs_for_a_roll_further_from_normal(self):
        self.assertEqual(main.components.magnitude_roll_signs(30, 0), "")
        self.assertEqual(main.components.magnitude_roll_signs(30, 3), "+")
        self.assertEqual(main.components.magnitude_roll_signs(30, 6), "++")
        self.assertEqual(main.components.magnitude_roll_signs(30, 15), "+++++")
        self.assertEqual(main.components.magnitude_roll_signs(30, -6), "--")

    def test_an_item_reports_its_own_roll_grade(self):
        self.assertEqual(main.item_roll_signs(self._piece(6)), "++")
        self.assertEqual(main.item_roll_signs(self._piece(-6)), "--")
        self.assertEqual(
            main.item_roll_signs(main.Component.shape_component(
                main.Shape.RECT)), "")
        resource = main.ResourceOption(main.Scorer.RUBBLE, 1.4, 1.4)
        self.assertEqual(main.item_roll_signs(resource), "++++")

    def test_the_calculation_puts_the_grade_after_rolled(self):
        self.assertEqual(
            dict(self.game._describe_item(self._piece(6)))["Magnitudes"],
            "30 +6 rolled (++) = 36")
        self.assertEqual(
            dict(self.game._describe_item(self._piece(-6)))["Magnitudes"],
            "30 -6 rolled (--) = 24")

    def test_the_rolled_clause_matches_the_grades_colour(self):
        words, colors = main.ui._description_word_colors(
            "30 +6 rolled (++) = 36")
        self.assertEqual(words[1:4], ["+6", "rolled", "(++)"])
        self.assertEqual(colors[1:4], [main.GREEN] * 3)
        _words, colors = main.ui._description_word_colors(
            "24 \u00d7 (1 - 0.02 rolled (--)) = 23.52")
        self.assertIn(main.RED, colors)
        self.assertNotIn(main.GREEN, colors)

    def test_pack_and_shop_option_cells_show_the_marks(self):
        option = self._piece(6)
        rect = pygame.Rect(0, 0, main.ui.PACK_OPTION_CELL,
                           main.ui.PACK_OPTION_CELL)
        with mock.patch.object(main.ui, "draw_option_roll_signs") as draw:
            main.ui._draw_pack_option_cell(self.game, option, rect, (-1, -1))
        draw.assert_called_once()

        self.game.shop_open = True
        self.game.shop_offers = [option]
        try:
            with mock.patch.object(main.ui,
                                   "draw_option_roll_signs") as draw:
                main.ui.draw_shop_overlay(self.game)
            self.assertTrue(any(call.args[1] is option
                                for call in draw.call_args_list))
        finally:
            self.game.shop_open = False
            self.game.shop_offers = []

    def test_the_option_tile_paints_green_for_a_high_roll(self):
        rect = pygame.Rect(10, 10, 100, 100)
        self.game.screen.fill((0, 0, 0))
        box = main.ui.draw_option_roll_signs(self.game, self._piece(6), rect)
        self.assertIsNotNone(box)
        green = [1 for x in range(rect.left, rect.right)
                 for y in range(rect.top, rect.bottom)
                 if tuple(self.game.screen.get_at((x, y)))[:3]
                 == tuple(main.GREEN)[:3]]
        self.assertTrue(green)

    def test_the_option_tile_paints_red_for_a_low_roll(self):
        rect = pygame.Rect(10, 10, 100, 100)
        self.game.screen.fill((0, 0, 0))
        box = main.ui.draw_option_roll_signs(self.game, self._piece(-6), rect)
        self.assertIsNotNone(box)
        red = [1 for x in range(rect.left, rect.right)
               for y in range(rect.top, rect.bottom)
               if tuple(self.game.screen.get_at((x, y)))[:3]
               == tuple(main.RED)[:3]]
        self.assertTrue(red)


class FinalMagnitudeTextTests(GameTestCase):
    """Every description line states the FINAL magnitude and nothing beside it.

    User request: "in the first, topmost entry of an item's info pop-up (where
    each entry is separated by a green-colored header), only show an item's
    FINAL magnitude that it actually gives when triggered, after all modifiers
    to the magnitude have been applied." How the number was arrived at is the
    Magnitudes row's job (see MagnitudeCalculationTests); the rows themselves
    carry no roll-deviation token like "(+2)" or "(0)" any more.
    """

    TOKEN = re.compile(r"\([+-]?\d+(\.\d+)?\)")

    def _rows(self, item):
        return self.game._describe_item(item)

    def _without_chain(self, rows):
        return [(label, text) for label, text in rows
                if label != "Magnitudes"]

    def test_a_modified_blocks_rows_state_the_number_it_now_gives(self):
        block = main.Block(3, 3, shape=main.Shape.RECT,
                           scorer=main.Scorer.CHIPS_ADD, scorer_amount=30,
                           effects=[main.Effect.PISTON],
                           effect_amounts={main.Effect.PISTON: 1500})
        random.seed(7)
        main.roll_item_magnitudes(block)
        self.game.scale_item_magnitudes(block, 1.5, label="Strength")
        final = block.scorer_amount
        piston = block.effect_magnitude(main.Effect.PISTON)

        rows = dict(self._rows(block))

        self.assertEqual(rows["Scorer - +Chips"],
                         f"Adds {final:g} chips when touched")
        self.assertEqual(rows["Effect - Piston"],
                         f"Launches marbles at {piston:g} px/s along its surface.")
        self.assertNotIn(main.TRIGGER_ROW_LABEL, rows)
        self.assertEqual(main.Trigger.line(block),
                         f"(collision -> {final:+g} chips, piston)")
        # ...and the calculation is still right there, one row below.
        self.assertIn("Strength", rows["Magnitudes"])
        self.assertTrue(rows["Magnitudes"].endswith(f"= {final:g}")
                        or f"= {final:g} |" in rows["Magnitudes"])

    def test_no_description_row_carries_a_deviation_token(self):
        random.seed(3)
        samples = [
            main.roll_item_magnitudes(main.Block(
                3, 3, shape=main.Shape.RECT, scorer=main.Scorer.SHARP,
                scorer_amount=2)),
            main.roll_item_magnitudes(main.Component.scorer_component(
                main.Scorer.LUCKY)),
            main.roll_item_magnitudes(main.Component.effect_component(
                main.Effect.BOUNCY)),
            main.roll_item_magnitudes(main.make_card_item(
                main.match_group_card(main.match_group_for_shape(main.Shape.PIPE),
                                      main.Scorer.MULT_ADD))),
            main.roll_item_magnitudes(main.CardItem(main.Card.SMELLY_SOCKS,
                                                    40)),
            main.roll_item_magnitudes(main.CardItem(main.Card.THE_ONE_DIE,
                                                    47)),
        ]
        for item in samples:
            with self.subTest(item=getattr(item, "name", None)):
                for label, text in self._without_chain(self._rows(item)):
                    self.assertIsNone(self.TOKEN.search(text),
                                      (label, text))

    def test_a_scorer_piece_states_the_rate_it_rolled(self):
        piece = main.Component.scorer_component(main.Scorer.VOYAGER)
        random.seed(11)
        main.roll_item_magnitudes(piece)

        row = dict(self._rows(piece))["Scorer - Voyager"]

        self.assertIn(f"{piece.amount:g} mult", row)
        self.assertIsNone(self.TOKEN.search(row), row)

    def test_the_codex_entry_states_the_catalogue_number_alone(self):
        for scorer in (main.Scorer.CHIPS_ADD, main.Scorer.MULT_ADD,
                       main.Scorer.VOYAGER, main.Scorer.PICKY):
            with self.subTest(scorer=main.Scorer.name(scorer)):
                text = main.scorer_description(scorer)
                self.assertIsNone(self.TOKEN.search(text), text)

    def test_shape_and_effect_cards_state_final_magnitude_and_calculation(self):
        groups = (("shape", main.match_group_for_shape(main.Shape.PIPE)),
                  ("effect", main.match_group_for_effect(main.Effect.BOUNCY)))
        for kind, group in groups:
            value = main.match_group_card(group, main.Scorer.CHIPS_ADD)
            for modifier, stage in ((main.Modifier.GOLDEN, "golden"),
                                    (main.Modifier.NEGATIVE, "negative")):
                with self.subTest(kind=kind, modifier=stage):
                    card = main.make_card_item(value, amount=30)
                    self.game.cards.append(card)
                    self.game._pour_modifier_graft(card, modifier)
                    rows = self._rows(card)
                    first_text = rows[0][1]
                    final = card.amount
                    self.assertIn(f"{final:g} chip", first_text)
                    self.assertNotIn("+-", first_text)
                    if final > 0:
                        self.assertIn(f"+{final:g} chips", first_text)
                    calculation = dict(rows)["Magnitudes"]
                    self.assertIn(stage, calculation)
                    self.assertTrue(calculation.endswith(f"= {final:g}"))
                    self.game.cards.remove(card)
            with self.subTest(kind=kind, modifier="diamond"):
                card = main.make_card_item(value, amount=30)
                self.game.cards.append(card)
                self.game._raise_item_quality(card, main.Quality.DIAMOND)
                rows = self._rows(card)
                final = card.amount
                self.assertEqual(final, 120)
                self.assertIn(f"+{final:g} chips", rows[0][1])
                calculation = dict(rows)["Magnitudes"]
                self.assertIn("diamond", calculation)
                self.assertTrue(calculation.endswith(f"= {final:g}"))
                self.game.cards.remove(card)

    def test_a_stacked_golden_negative_shape_or_effect_card_shows_both_stages(self):
        for kind, group in (("shape", main.match_group_for_shape(main.Shape.PIPE)),
                            ("effect",
                             main.match_group_for_effect(main.Effect.BOUNCY))):
            with self.subTest(kind=kind):
                value = main.match_group_card(group, main.Scorer.CHIPS_ADD)
                card = main.make_card_item(value, amount=30)
                self.game.cards.append(card)
                self.game._pour_modifier_graft(card, main.Modifier.GOLDEN)
                self.game._pour_modifier_graft(card, main.Modifier.NEGATIVE)
                rows = self._rows(card)
                self.assertEqual(card.amount, -360)
                self.assertIn("Gives -360 chips", rows[0][1])
                calculation = dict(rows)["Magnitudes"]
                self.assertLess(calculation.index("golden"),
                                calculation.index("negative"))
                self.assertTrue(calculation.endswith("= -360"))
                self.game.cards.remove(card)


class StackedDoublingTests(GameTestCase):
    """Golden (and diamond) doubles EVERY magnitude an item declares.

    User request: "make sure that stacking different modifiers (ex. having a
    scorer with both the golden and negative modifiers) makes that item work as
    intended, and still show each stage of calculation as mentioned above." The
    doubling reads the item's own magnitude slots (see Game._item_magnitudes),
    so a card's own number and a Lucky piece's four odds double exactly as a
    block's scorer always did.
    """

    def _rows(self, item):
        return dict(self.game._describe_item(item))

    def _doubled(self, item, label="golden"):
        self.game._add_item_magnitudes(item, self.game._item_magnitudes(item),
                                       label=label)
        return item

    def test_the_map_is_the_items_own_slots(self):
        card = main.CardItem(main.Card.JOKER, main.Card.PRICES[main.Card.JOKER])
        main.roll_item_magnitudes(card)
        self.assertEqual(set(self.game._item_magnitudes(card)), {"bonus"})
        lucky = main.Component.scorer_component(main.Scorer.LUCKY)
        self.assertEqual(set(self.game._item_magnitudes(lucky)),
                         {"mult", "cash", "chance_mult", "chance_cash"})

    def test_a_golden_card_doubles_the_number_it_declares(self):
        card = main.CardItem(main.Card.JOKER, main.Card.PRICES[main.Card.JOKER])
        main.roll_item_magnitudes(card)
        rolled = card.magnitude("bonus")
        self._doubled(card)

        self.assertAlmostEqual(
            card.magnitude("bonus"),
            main.components.scale_magnitude(rolled, 2), places=2)
        row = self._rows(card)["Magnitudes"]
        self.assertIn("golden", row)
        self.assertTrue(row.endswith(
            f"= {main.components._stage_number(card.magnitude('bonus'))}"))

    def test_a_golden_piece_doubles_all_four_of_luckys_numbers(self):
        lucky = main.Component.scorer_component(main.Scorer.LUCKY)
        main.roll_item_magnitudes(lucky)
        before = {key: lucky.magnitude(key) for key in
                  ("mult", "cash", "chance_mult", "chance_cash")}
        self._doubled(lucky)

        for key, was in before.items():
            self.assertAlmostEqual(lucky.magnitude(key), was * 2, places=2,
                                   msg=key)
        row = self._rows(lucky)["Magnitudes"]
        self.assertEqual(row.count("golden"), 4)

    def test_a_diamond_stage_doubles_a_golden_item_again(self):
        card = main.CardItem(main.Card.JOKER, main.Card.PRICES[main.Card.JOKER])
        main.roll_item_magnitudes(card)
        rolled = card.magnitude("bonus")
        self._doubled(card, label="golden")
        self._doubled(card, label="diamond")

        # Two doublings under the one rounding rule a magnitude is scaled by
        # (components.scale_magnitude: fractions keep two places).
        expected = main.components.scale_magnitude(
            main.components.scale_magnitude(rolled, 2), 2)
        self.assertAlmostEqual(card.magnitude("bonus"), expected, places=2)
        row = self._rows(card)["Magnitudes"]
        self.assertLess(row.index("golden"), row.index("diamond"))
        self.assertTrue(row.endswith(
            f"= {main.components._stage_number(card.magnitude('bonus'))}"))


class NewCardMagnitudeTests(GameTestCase):
    """The cards given magnitudes on request: Explorer, Showman,
    Procrastination, Compulsive Gambler, Watch and Infinity.
    """

    def _card(self, value):
        card = main.CardItem(value, main.Card.PRICES[value])
        self.game.cards.append(card)
        self._seat_cards()
        return card

    def test_explorer_pays_its_magnitude_for_each_new_unit(self):
        card = self._card(main.Card.EXPLORER)
        self.assertEqual(card.magnitude("mult"),
                         main.MAGNITUDES.EXPLORER_MULT)
        self.game.score_mult = 0
        with mock.patch.object(self.game, "_spawn_score_particle"):
            self.game._pay_explorer_visits([(0, 0)])
        self.assertAlmostEqual(self.game.score_mult, 0.2)
        self.game.scale_item_magnitudes(card, 1.5, label="Strength")
        with mock.patch.object(self.game, "_spawn_score_particle"):
            self.game._pay_explorer_visits([(1, 0)])
        self.assertAlmostEqual(self.game.score_mult, 0.2 + 0.3)

    def test_procrastination_rewinds_its_magnitude_in_seconds(self):
        card = self._card(main.Card.PROCRASTINATION)
        self.assertEqual(card.magnitude("seconds"),
                         main.MAGNITUDES.PROCRASTINATION_REWIND_SECONDS)
        self.assertIn("1 second", main.Card.description(main.Card.PROCRASTINATION))
        self.assertEqual(self.game._procrastination_history_frames(),
                         main.PROCRASTINATION_REWIND_FRAMES)
        card.set_magnitude("seconds", 2)
        frames = round(2 / main.DT)
        self.assertEqual(self.game._procrastination_history_frames(), frames)

        marble = main.Marble(0, 0)
        marble.set_history_frames(frames)
        for step in range(frames + 1):
            marble.position = np.array([float(step), 0.0])
            marble.history.append(marble.motion_state())
        marble.position = np.array([999.0, 0.0])
        self.game.marbles = [marble]
        self.game.procrastination_rewinds = 0
        with mock.patch.object(self.game, "_spawn_card_particle"):
            self.assertTrue(self.game._procrastination_rewind())
        self.assertAlmostEqual(marble.position[0], 0.0)
        self.assertIn("rewound 2 seconds", self.game.shop_message)

    def test_compulsive_gambler_deals_its_magnitude_per_energy(self):
        card = main.CardItem(main.Card.COMPULSIVE_GAMBLER,
                             main.Card.PRICES[main.Card.COMPULSIVE_GAMBLER])
        self.assertEqual(card.magnitude("rerolls"),
                         main.MAGNITUDES.COMPULSIVE_GAMBLER_REROLLS)
        card.set_magnitude("rerolls", 2)
        self.game.cards.append(card)
        self.game._to_deck(card)
        self.game.draw_deck_hand()
        rerolls = [item for item in self.game.actions
                   if getattr(item, "value", None) == main.Action.REROLL]
        self.assertEqual(len(rerolls), 2 * self.game.max_energy)

    def test_watch_multiplies_the_time_penalty_by_its_magnitude(self):
        card = self._card(main.Card.WATCH)
        self.assertEqual(card.magnitude("penalty"),
                         main.MAGNITUDES.WATCH_TIME_PENALTY)
        self.game.marbles = []
        self.game.run_time = main.TIME_IDEAL + 5
        penalty = main.TIME_PENALTY_SHARE * 25 / main.TIME_SCALE
        self.assertAlmostEqual(
            self.game._score_factors()[0],
            main.TIME_GOOD_MAX - penalty * 0.2)
        self.game.scale_item_magnitudes(card, 1.5, label="Strength")
        self.assertAlmostEqual(card.magnitude("penalty"), 0.2 / 1.5, places=6)
        self.assertAlmostEqual(
            self.game._score_factors()[0],
            main.TIME_GOOD_MAX - penalty * card.magnitude("penalty"))

    def test_infinity_anchor_is_its_magnitude(self):
        card = self._card(main.Card.INFINITY)
        self.assertEqual(card.magnitude("anchor"),
                         main.MAGNITUDES.INFINITY_ANCHOR)
        self.game.scale_item_magnitudes(card, 1.5, label="Strength")
        self.assertAlmostEqual(card.magnitude("anchor"), 0.5)
        marble = main.Marble(0, 0)
        marble.distance = 10000.0
        self.game.marbles = [marble]
        self.game.run_time = 0.0
        _time, dist_good, _uniq, _types = self.game._score_factors()
        self.assertAlmostEqual(
            dist_good,
            main.infinity_factor(10000.0, main.DISTANCE_SCALE, 0.5))


class InverseMagnitudeTests(GameTestCase):
    """A smaller value is the better card: improving modifiers DIVIDE these.

    User request: "for items with magnitudes restricted to be above 0 such as
    watch, blunt instrument, and infinity, make magnitude modifiers improve the
    magnitude without making it cross the threshold: ... 0.2/1.5 = 0.1333 ...
    0.75/1.5 = 0.5, instead of 0.75*1.5 = 1.125 which would make it a worse
    card."
    """

    INVERSE_CARDS = (main.Card.WATCH, main.Card.BLUNT_INSTRUMENT,
                     main.Card.INFINITY, main.Card.FACTORY,
                     main.Card.CHALLENGER, main.Card.COUPON)

    def _card(self, value):
        card = main.CardItem(value, main.Card.PRICES[value])
        self.game.cards.append(card)
        self._seat_cards()
        return card

    def test_each_card_declares_an_inverse_slot(self):
        for value in self.INVERSE_CARDS:
            with self.subTest(card=main.Card.name(value)):
                slots = main.Card.MAGNITUDES[value]
                self.assertTrue(slots)
                self.assertTrue(any(slot.inverse for slot in slots))

    def test_strength_divides_watch_and_infinity(self):
        watch = self._card(main.Card.WATCH)
        self.game.scale_item_magnitudes(watch, 1.5, label="Strength")
        self.assertAlmostEqual(watch.magnitude("penalty"), 0.2 / 1.5, places=6)
        row = dict(self.game._describe_item(watch))["Magnitudes"]
        self.assertIn("\u00f71.5 Strength", row)

        infinity = self._card(main.Card.INFINITY)
        self.game.scale_item_magnitudes(infinity, 1.5, label="Strength")
        self.assertAlmostEqual(infinity.magnitude("anchor"), 0.5)

    def test_a_golden_fold_divides_instead_of_doubling(self):
        bases = ((main.Card.WATCH, "penalty", 0.2),
                 (main.Card.BLUNT_INSTRUMENT, "loss", 0.1),
                 (main.Card.INFINITY, "anchor", 0.75),
                 (main.Card.FACTORY, "factor", 0.5),
                 (main.Card.CHALLENGER, "factor", 0.5),
                 (main.Card.COUPON, "multiplier", 0.75))
        for value, key, base in bases:
            with self.subTest(card=main.Card.name(value)):
                card = main.CardItem(value, main.Card.PRICES[value])
                self.assertAlmostEqual(card.magnitude(key), base)
                self.game._add_item_magnitudes(
                    card, self.game._item_magnitudes(card), label="golden")
                self.assertAlmostEqual(card.magnitude(key), base / 2)
                self.assertIn(
                    "\u00f72 golden",
                    dict(self.game._describe_item(card))["Magnitudes"])

    def test_a_second_copy_does_not_make_an_inverse_card_worse(self):
        first = self._card(main.Card.WATCH)
        second = main.CardItem(main.Card.WATCH,
                               main.Card.PRICES[main.Card.WATCH])
        self.game.cards.append(second)
        self._seat_cards()
        self.assertAlmostEqual(
            self.game.card_magnitude(main.Card.WATCH, "penalty"), 0.2)
        first.set_magnitude("penalty", 0.1)
        self.assertAlmostEqual(
            self.game.card_magnitude(main.Card.WATCH, "penalty"), 0.1)

    def test_inverted_items_read_inverted_and_positive(self):
        # User request: "add a keyword: inverted ... add a keyword: positive.
        # this item's magnitude must be positive. Watch and infinity also have
        # this keyword. give these keywords to all appropriate items."
        for value in self.INVERSE_CARDS + (main.Card.MINESHAFT,):
            with self.subTest(card=main.Card.name(value)):
                item = main.CardItem(value, main.Card.PRICES[value])
                words = main.Keyword.of(item)
                self.assertIn(main.Keyword.INVERTED, words)
                self.assertIn(main.Keyword.POSITIVE, words)
        recognition = main.ActionItem(main.Action.RECOGNITION,
                                      main.Action.PRICES[main.Action.RECOGNITION])
        self.assertIn(main.Keyword.INVERTED, main.Keyword.of(recognition))
        self.assertIn(main.Keyword.POSITIVE, main.Keyword.of(recognition))
        # A card whose magnitude is an ordinary, signed payoff says neither.
        joker = main.CardItem(main.Card.JOKER, main.Card.PRICES[main.Card.JOKER])
        self.assertNotIn(main.Keyword.INVERTED, main.Keyword.of(joker))
        self.assertNotIn(main.Keyword.POSITIVE, main.Keyword.of(joker))
        self.assertTrue(main.Keyword.description(main.Keyword.INVERTED))
        self.assertTrue(main.Keyword.description(main.Keyword.POSITIVE))

    def test_a_positive_magnitude_never_rolls_to_nothing(self):
        # Force the Cauchy draw to its worst tail: a positive magnitude (Watch's
        # 0.2, Infinity's 0.75, Mineshaft's 0.6) must still be above zero.
        for value, key in ((main.Card.WATCH, "penalty"),
                           (main.Card.INFINITY, "anchor"),
                           (main.Card.MINESHAFT, "price"),
                           (main.Card.COUPON, "multiplier")):
            with self.subTest(card=main.Card.name(value)):
                card = main.CardItem(value, main.Card.PRICES[value])
                with mock.patch("rolling.random.uniform",
                                return_value=-math.pi / 2 + 1e-9):
                    main.roll_item_magnitudes(card)
                self.assertGreater(card.magnitude(key), 0)


_CLASSIC_ACTION_MAGNITUDES = {
    main.Action.DEATH: 1.5,
    main.Action.RECOGNITION: 0.5,
    main.Action.DEJA_VU: 1,
    main.Action.ANOINTMENT: 2,
    main.Action.STRENGTH: 1.5,
    main.Action.SPIRIT: 2,
    main.Action.EXPANSION: 4,
    main.Action.BRAINSTORM: 2,
    main.Action.MASS_PRODUCTION: 3,
    main.Action.GRACE: 1,
    main.Action.INACTION: 0.5,
    main.Action.FORESIGHT: 1,
    main.Action.DEEPSEEK: 1,
}


class ActionMagnitudeTests(GameTestCase):
    """The classic actions carry the numbers their rules use."""

    def _action(self, value, version=1):
        action = main.ActionItem(value, main.Action.PRICES[value],
                                 version=version)
        self.game._adopt_action(action)
        return action

    def test_each_classic_action_carries_its_base_magnitude(self):
        for value, base in _CLASSIC_ACTION_MAGNITUDES.items():
            with self.subTest(action=main.Action.name(value)):
                self.assertAlmostEqual(main.Action.MAGNITUDE[value], base)
                self.assertAlmostEqual(
                    main.ActionItem(value, main.Action.PRICES[value]).amount,
                    base)

    def test_v2_magnitudes_follow_the_ratio(self):
        expected = {
            main.Action.DEATH: 6,
            main.Action.RECOGNITION: 0.25,
            main.Action.DEJA_VU: 100,
            main.Action.ANOINTMENT: 1,
            main.Action.STRENGTH: 3,
            main.Action.BRAINSTORM: 4,
            main.Action.MASS_PRODUCTION: 2,
            main.Action.FORESIGHT: 2,
            main.Action.INACTION: 1,
            main.Action.DEEPSEEK: 2,
        }
        for value, amount in expected.items():
            with self.subTest(action=main.Action.name(value)):
                item = main.ActionItem(value, main.Action.PRICES[value],
                                       version=2)
                self.assertAlmostEqual(item.amount, amount)

    def test_upgrade_preview_scales_with_the_current_magnitude(self):
        self.assertIn("9x", main.Action.upgrade_text(main.Action.DEATH, 2.25))
        self.assertIn("+200 triggers",
                      main.Action.upgrade_text(main.Action.DEJA_VU, 2))
        self.assertIn("0.25x", main.Action.upgrade_text(
            main.Action.RECOGNITION, 0.5))

    def test_a_scaled_v2_action_uses_the_scaled_number(self):
        deja = self._action(main.Action.DEJA_VU, version=2)
        self.game.scale_item_magnitudes(deja, 1.5, label="Strength")
        block = main.Block(2, 2, scorer=main.Scorer.CHIPS_ADD)
        self.game.grid[(2, 2)] = block

        self.assertTrue(self.game._action_deja_vu(deja, block))

        self.assertEqual(block.trigger_limit, 151)

    def test_death_uses_its_magnitude_as_the_multiplier(self):
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.MULT_ADD, 4, 40, "Rect")
        self.game.toolbox.add(block)
        death = self._action(main.Action.DEATH, version=2)
        self.game.cash = 100

        self.assertTrue(self.game._action_death(death, block))

        self.assertEqual(self.game.cash, 100 + 40 * 6)

    def test_recognition_duplicates_any_item_for_half_its_price(self):
        self.game.cash = 100
        card = main.CardItem(main.Card.BOUNTY, 30)
        self.game.cards.append(card)
        self._seat_cards()
        tool = main.ToolItem(main.Tool.CHISEL, 24)
        self.game.toolbox.add(tool)
        recognition = self._action(main.Action.RECOGNITION)
        self.assertTrue(self.game.is_action_target(card, recognition))
        self.assertTrue(self.game.is_action_target(tool, recognition))

        self.assertTrue(self.game._action_recognition(recognition, card))

        self.assertEqual(self.game.cash, 100 - 15)
        self.assertEqual(len(self.game.cards), 2)
        copy = next(item for item in self.game.cards if item is not card)
        self.assertEqual(copy.value, card.value)
        self.assertEqual(copy.price, card.price)

    def test_recognition_copies_an_action_its_version_and_amount(self):
        self.game.cash = 100
        target = self._action(main.Action.DEJA_VU, version=2)
        target.amount = 140
        recognition = self._action(main.Action.RECOGNITION)
        self.assertTrue(self.game.is_action_target(target, recognition))

        self.assertTrue(self.game._action_recognition(recognition, target))

        copies = [item for item in self.game.actions
                  if item.value == main.Action.DEJA_VU and item is not target]
        self.assertEqual(len(copies), 1)
        self.assertEqual(copies[0].version, 2)
        self.assertEqual(copies[0].amount, 140)

    def test_recognition_description_names_the_new_rule(self):
        line = main.Action.description(main.Action.RECOGNITION, 1)
        self.assertIn("any item", line)
        self.assertIn("0.5x its price", line)

    def test_strength_can_target_any_item_with_a_magnitude(self):
        strength = self._action(main.Action.STRENGTH)
        deja = self._action(main.Action.DEJA_VU)
        chisel = main.ToolItem(main.Tool.CHISEL, 24)
        self.game.toolbox.add(chisel)
        shape = main.Component.shape_component(main.Shape.PIPE)
        self.game.toolbox.add(shape)

        self.assertTrue(self.game.is_action_target(deja, strength))
        self.assertTrue(self.game.is_action_target(chisel, strength))
        self.assertFalse(self.game.is_action_target(shape, strength))
        self.assertTrue(self.game._action_strength(strength, deja))
        self.assertEqual(deja.amount, 2)

    def test_inaction_banks_half_energy_per_use(self):
        self.game.inaction_used = 0
        before = self.game.max_energy
        action = self._action(main.Action.INACTION)

        self.assertTrue(self.game._action_inaction(action))
        self.assertAlmostEqual(self.game.max_energy, before + 0.5)
        self.assertTrue(self.game._action_inaction(action))
        self.assertAlmostEqual(self.game.max_energy, before + 1.0)

        v2 = self._action(main.Action.INACTION, version=2)
        self.assertTrue(self.game._action_inaction(v2))
        self.assertAlmostEqual(self.game.max_energy, before + 2.0)

    def test_anointment_uses_its_magnitude(self):
        action = self._action(main.Action.ANOINTMENT)
        block = main.Block(2, 2, scorer=main.Scorer.CHIPS_ADD)
        self.game.grid[(2, 2)] = block
        counts = []

        def fake_effects(game, target, count):
            counts.append(count)
            return []

        with mock.patch.object(main.Game, "_random_new_effects", fake_effects):
            self.assertFalse(self.game._action_anointment(action, block))
        self.assertEqual(counts, [2])

    def test_spirit_uses_its_magnitude_as_the_runs(self):
        action = self._action(main.Action.SPIRIT)
        self.game.scale_item_magnitudes(action, 1.5, label="Strength")
        block = main.Block(2, 2, scorer=main.Scorer.CHIPS_ADD)
        self.game.grid[(2, 2)] = block

        self.assertTrue(self.game._action_spirit(action, block))

        self.assertEqual(self.game.tokens[0].runs_left, 3)

    def test_brainstorm_mass_production_grace_and_foresight_use_their_magnitudes(self):
        brainstorm = self._action(main.Action.BRAINSTORM)
        brainstorm.amount = 3
        with mock.patch.object(main.Game, "_spawn_reroll_cards") as spawn:
            self.assertTrue(self.game._action_brainstorm(brainstorm))
        spawn.assert_called_once_with(3)

        mass = self._action(main.Action.MASS_PRODUCTION)
        mass.amount = 5
        self.assertTrue(self.game._action_mass_production(mass))
        self.assertEqual(self.game.resource_gain_mult, 5)

        grace = self._action(main.Action.GRACE)
        grace.amount = 2
        self.game.run_xmult_bonus = 0.0
        self.game.run_xmult_pending = 1.0
        self.assertTrue(self.game._action_grace(grace))
        self.assertAlmostEqual(self.game.run_xmult_bonus, 2.0)

        foresight = self._action(main.Action.FORESIGHT)
        foresight.amount = 3
        self.game.foresight_draws = 0
        self.assertTrue(self.game._action_foresight(foresight))
        self.assertEqual(self.game.foresight_draws, 3)

    def test_expansion_uses_its_magnitude(self):
        self.game._reset_board_to_start()
        before = self.game.board_units
        action = self._action(main.Action.EXPANSION)
        action.amount = 6

        self.assertTrue(self.game._action_expansion(action))

        self.assertEqual(self.game.board_units, before + 6)

    def test_deepseek_v2_gives_two_off(self):
        target = self._action(main.Action.LIGHTNING_IN_A_BOTTLE)
        deepseek = self._action(main.Action.DEEPSEEK, version=2)
        self.assertEqual(main.Action.MAGNITUDE[main.Action.DEEPSEEK], 1)

        self.assertTrue(self.game._action_deepseek(deepseek, target))

        self.assertEqual(main.Modifier.stacks(target, main.Modifier.DISCOUNT), 2)
        self.assertEqual(main.item_energy_cost(target), 1)


class ActionFreeUseTests(GameTestCase):
    """Golden/negative/diamond Cleansweep, Toad juice and Lacquer."""

    def test_the_tier_grants_one_or_three_free_uses(self):
        for value in main.Action.FREE_USE_MODIFIER_ACTIONS:
            with self.subTest(action=main.Action.name(value)):
                item = main.ActionItem(value, main.Action.PRICES[value])
                self.assertEqual(self.game._free_uses_granted(item), 0)
                self.assertTrue(main.Modifier.can_apply(
                    main.Modifier.GOLDEN, item))
                item.quality = main.Quality.GOLDEN
                self.assertEqual(self.game._free_uses_granted(item), 1)
                item.quality = main.Quality.DIAMOND
                self.assertEqual(self.game._free_uses_granted(item), 3)
                item.quality = main.Quality.NORMAL
                main.Modifier.add(item, main.Modifier.NEGATIVE, 1)
                self.assertEqual(self.game._free_uses_granted(item), 1)

    def test_a_golden_toad_juice_has_one_free_use(self):
        self.game.toolbox.items.clear()
        self.game.actions = []
        self.game.energy = 1
        first = main.ToolItem(main.Tool.CHISEL, 24)
        second = main.ToolItem(main.Tool.CHISEL, 24)
        self.game.toolbox.add(first)
        self.game.toolbox.add(second)
        toad = main.ActionItem(main.Action.TOAD_JUICE,
                               main.Action.PRICES[main.Action.TOAD_JUICE])
        main.Modifier.add(toad, main.Modifier.GOLDEN, 1)
        self.game._adopt_action(toad)

        self.game.selection = [toad, first]
        self.game._refresh_actor()
        self.assertTrue(self.game._apply_action())
        self.assertIn(toad, self.game.actions)
        self.assertEqual(self.game.energy, 1)
        self.assertEqual(self.game._free_uses_left(toad), 0)

        self.game.selection = [toad, second]
        self.game._refresh_actor()
        self.assertTrue(self.game._apply_action())
        self.assertNotIn(toad, self.game.actions)
        self.assertEqual(self.game.energy, 0)

    def test_a_diamond_lacquer_has_three_free_uses(self):
        self.game.toolbox.items.clear()
        self.game.actions = []
        self.game.energy = 1
        shovels = [main.ToolItem(main.Tool.SHOVEL, 24) for _ in range(4)]
        for shovel in shovels:
            self.game.toolbox.add(shovel)
        lacquer = main.ActionItem(main.Action.LACQUER,
                                  main.Action.PRICES[main.Action.LACQUER])
        lacquer.quality = main.Quality.DIAMOND
        self.game._adopt_action(lacquer)

        for shovel in shovels[:3]:
            self.game.selection = [lacquer, shovel]
            self.game._refresh_actor()
            self.assertTrue(self.game._apply_action())
            self.assertIn(lacquer, self.game.actions)
            self.assertEqual(self.game.energy, 1)

        self.assertEqual(self.game._free_uses_left(lacquer), 0)
        self.game.selection = [lacquer, shovels[3]]
        self.game._refresh_actor()
        self.assertTrue(self.game._apply_action())
        self.assertNotIn(lacquer, self.game.actions)
        self.assertEqual(self.game.energy, 0)

    def test_a_golden_plus_dig_has_one_free_use(self):
        self.game.toolbox.items.clear()
        self.game.actions = []
        self.game.energy = 1
        first = main.ToolItem(main.Tool.SHOVEL, 24)
        second = main.ToolItem(main.Tool.SHOVEL, 24)
        self.game.toolbox.add(first)
        self.game.toolbox.add(second)
        dig = main.ActionItem(main.Action.PLUS_DIG,
                              main.Action.PRICES[main.Action.PLUS_DIG])
        self.assertTrue(self.game._raise_item_quality(
            dig, main.Quality.GOLDEN))
        self.game._adopt_action(dig)

        self.game.selection = [dig, first]
        self.game._refresh_actor()
        self.assertTrue(self.game._apply_action())
        self.assertIn(dig, self.game.actions)
        self.assertEqual(self.game.energy, 1)
        self.assertEqual(self.game._free_uses_left(dig), 0)
        self.assertIn(main.Verb.DIG, main.Modifier.verbs(first))

        self.game.selection = [dig, second]
        self.game._refresh_actor()
        self.assertTrue(self.game._apply_action())
        self.assertNotIn(dig, self.game.actions)
        self.assertIn(main.Verb.DIG, main.Modifier.verbs(second))


class ModifierEligibilityTests(GameTestCase):
    """Items with no magnitude cannot be golden, diamond or negative."""

    def test_a_shape_cannot_take_a_tier_or_curse(self):
        shape = main.Component.shape_component(main.Shape.PIPE)
        self.assertFalse(main.Modifier.can_apply(main.Modifier.GOLDEN, shape))
        self.assertFalse(main.Modifier.can_apply(main.Modifier.DIAMOND, shape))
        self.assertFalse(self.game._raise_item_quality(
            shape, main.Quality.GOLDEN))
        self.assertFalse(self.game._make_negative(shape))
        self.assertEqual(main.Quality.of(shape), main.Quality.NORMAL)
        self.assertFalse(main.Modifier.has(shape, main.Modifier.NEGATIVE))

    def test_a_card_without_a_magnitude_cannot_be_tiered(self):
        card = main.CardItem(main.Card.ANCHOR, main.Card.PRICES[main.Card.ANCHOR])
        self.assertFalse(main.Modifier.can_apply(main.Modifier.GOLDEN, card))
        self.assertFalse(self.game._raise_item_quality(
            card, main.Quality.DIAMOND))
        self.assertEqual(main.Quality.of(card), main.Quality.NORMAL)

    def test_packs_and_structures_still_take_tiers(self):
        pack = main.ItemPack(main.Pack.CARD, main.Pack.NORMAL, [], 10)
        structure = main.StructureItem(main.Structure.PIT, 0)
        for item in (pack, structure):
            with self.subTest(kind=item.kind):
                self.assertTrue(main.Modifier.can_apply(
                    main.Modifier.GOLDEN, item))
                self.assertTrue(self.game._raise_item_quality(
                    item, main.Quality.GOLDEN))
                self.assertTrue(self.game._make_negative(item))
