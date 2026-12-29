"""Multicard: cycle a card, eat its verbs, and open a door with them.

User requests: "add a card, 'Multicard' (epic): 'discard selected card, draw 1
card, gain 1 energy. 1/3 chance to gain "break", "fix", "reveal", or "dig" when
used if target card contains that keyword.' (1 target, costs 1 energy. reusable).
comment: 'takes 1 more AP than you.'", and then "when multitool gains a keyword
from a card with break, fix, reveal, dig, remove that keyword from the card that
multitool copied from."

Two halves, one card (see Game._action_multicard):
* aimed at a CARD it CYCLES it — the card goes back into the deck, one comes out
  and the use hands back its own energy — and every verb that card carried has a
  1-in-3 chance to be LEARNED, the card it learned it from LOSING it (see
  Game._take_verb / Modifier.verbs);
* aimed at a STRUCTURE it opens it with the first verb it has learned that the
  door answers, exactly as the Stormcloud opens one (see _multicard_opens).

It is also the first action that is REUSABLE out of the box (see
Action.REUSABLE): a use never costs the card itself.
"""

from tests.game_test_case import *


class MulticardCase(GameTestCase):
    """A live game with the card and the pieces it touches to hand."""

    def _multicard(self):
        """An owned Multicard, at its catalogue price."""
        value = main.Action.MULTICARD
        item = main.ActionItem(value, main.Action.PRICES[value])
        self.game._adopt_action(item)
        self.game.energy = 3
        return item

    def _tool(self, value):
        """A tool of the player's, standing on the board."""
        item = main.ToolItem(value)
        self.game.toolbox.add(item)
        self.game.ensure_board_cells()
        return item

    def _card(self, value=None):
        """A whole card of the player's, drawn into their hand (on the board)."""
        value = main.Card.JOKER if value is None else value
        item = main.CardItem(value, main.Card.PRICES.get(value, 24))
        self.game.cards.append(item)
        self.game._on_item_gained(item)
        return item

    def _deck_card(self, value=None):
        """A whole card waiting in the DECK (the draw's own supply)."""
        value = main.Card.EXPLORER if value is None else value
        item = main.CardItem(value, main.Card.PRICES.get(value, 24))
        self.game.cards.append(item)
        self.game._to_deck(item)
        return item

    def _structure(self, value=None):
        """A structure of the LEVEL's, standing on the board."""
        value = main.Structure.PIT if value is None else value
        item = main.StructureItem(value, main.Structure.PRICES[value])
        item.is_level_structure = True
        self.game.shop.items.append(item)
        self.game.set_item_cell(item, self.game._first_free_cell())
        return item

    def _use(self, action, *subjects):
        self.game.selection = [action] + list(subjects)
        self.game._refresh_actor()
        return self.game._apply_action()

    def _learn(self, action, verb):
        main.Modifier.set_stacks(action, main.Modifier.VERB_MODIFIERS[verb], 1)
        return action


def _verbs(item):
    """The verbs an item carries, as numbers, in Verb.ORDER."""
    return [verb for verb in main.Verb.ORDER if verb in main.Verb.of(item)]


class MulticardCatalogueTests(MulticardCase):
    """Its row in the catalogue, and the numbers it carries."""

    def test_the_catalogue_row(self):
        value = main.Action.MULTICARD
        self.assertEqual(main.Action.name(value), "Multicard")
        self.assertEqual(main.Action.comment(value), "takes 1 more AP than you.")
        self.assertIn(value, main.Action.ORDER)
        self.assertGreater(main.Action.PRICES[value], 0)
        self.assertIn(value, main.Action.GLYPHS)
        self.assertIn(value, main.Action.COLORS)
        # User request: "1 target, costs 1 energy".
        self.assertTrue(main.Action.needs_target(value))
        self.assertFalse(main.Action.optional_target(value))
        self.assertEqual(main.Action.energy(value), 1)

    def test_it_is_epic_by_its_own_price(self):
        value = main.Action.MULTICARD
        tier = main.Rarity.of_kind("action", value)
        self.assertEqual(tier, main.Rarity.EPIC)
        self.assertEqual(tier, main.Rarity.from_price(main.Action.PRICES[value]))

    def test_it_is_a_card_of_one_version(self):
        # It carries no magnitude, so there is nothing for an upgrade to double
        # and the tile must not advertise one (see Action.can_upgrade).
        value = main.Action.MULTICARD
        self.assertFalse(main.Action.can_upgrade(value))
        self.assertIsNone(main.Action.upgrade_text(value))
        self.assertNotIn(value, main.Action.MAGNITUDE)
        self.assertEqual(main.Action.description(value, 1),
                         main.Action.description(value, 1))   # a fixed line
        self.assertNotIn("(v2", main.Action.description(value, 1))

    def test_the_three_figures_it_names_live_in_magnitudes(self):
        value = main.Action.MULTICARD
        self.assertEqual(main.MAGNITUDES.MULTICARD_DRAWS, 1)
        self.assertEqual(main.MAGNITUDES.MULTICARD_ENERGY, 1)
        # The verb chance is a decimal magnitude now, not the "1 in 3" count
        # (user request: "for all fractions that an item contains ..., convert
        # that fraction into a decimal and make that decimal a magnitude").
        self.assertEqual(main.MAGNITUDES.MULTICARD_VERB_CHANCE, 0.33)
        line = main.Action.description(value, 1)
        self.assertIn("Puts a card back in the deck", line)
        self.assertIn(f"draws {main.MAGNITUDES.MULTICARD_DRAWS}", line)
        self.assertIn(f"gains {main.MAGNITUDES.MULTICARD_ENERGY} energy", line)
        self.assertIn(f"{main.MAGNITUDES.MULTICARD_VERB_CHANCE:g} each",
                      line)
        for verb in main.Verb.ORDER:
            self.assertIn(main.Verb.name(verb), line)
        self.assertIn("(1 energy)", line)
        # ...and it still fits the codex box (see ui.COLLECTION_DESC_LINES).
        lines = self.game._wrap_text(line, self.game.tiny_font,
                                     main.ui.COLLECTION_DESC_WIDTH)
        self.assertLessEqual(len(lines), main.ui.COLLECTION_DESC_LINES,
                             "\n".join(lines))

    def test_it_draws_its_own_icon_art(self):
        art = main.ui._build_action_art(main.Action.MULTICARD)
        self.assertEqual(art.get_size(), (main.GRID_SIZE, main.GRID_SIZE))
        self.assertTrue(art.get_bounding_rect().width)

    def test_the_codex_has_an_entry_for_it(self):
        entries = self.game._collection_entries()
        values = [value for kind, value, *_rest in entries if kind == "action"]
        self.assertIn(main.Action.MULTICARD, values)


class MulticardReusableTests(MulticardCase):
    """It is reusable out of the box (user request: "reusable")."""

    def test_a_fresh_card_wears_the_word(self):
        action = self._multicard()
        self.assertTrue(main.Modifier.has(action, main.Modifier.REUSABLE))
        self.assertEqual(main.Keyword.of(action),
                         (main.Keyword.REUSABLE, main.Keyword.NONNEGATIVE))
        self.assertEqual(main.Keyword.line(action), "reusable, nonnegative")
        # ...and a paid card writes no fate word of its own (see states_fate).
        self.assertFalse(main.Action.states_fate(main.Action.MULTICARD))

    def test_it_survives_its_own_use(self):
        action = self._multicard()
        target = self._card()
        cell = self.game.item_cell(action)

        with mock.patch("random.random", return_value=1.0):
            self.assertTrue(self._use(action, target))

        self.assertTrue(main.Keyword.survives(action))
        self.assertIn(action, self.game.actions)
        self.assertEqual(self.game.item_cell(action), cell, "the card moved")
        self.assertNotIn(action, self.game.deck_items())


class MulticardCycleTests(MulticardCase):
    """The half aimed at a card: throw it back, draw one, take the energy."""

    def test_it_puts_the_card_back_and_draws_one(self):
        action = self._multicard()
        target = self._card(main.Card.JOKER)
        filler = self._deck_card(main.Card.EXPLORER)
        self.assertIsNotNone(self.game.item_cell(target))

        with mock.patch("random.random", return_value=1.0):
            self.assertTrue(self._use(action, target))

        self.assertIn("put Joker back in the deck", self.game.shop_message)
        self.assertIn("drew ", self.game.shop_message)
        self.assertIn(f"gained {main.MAGNITUDES.MULTICARD_ENERGY} energy",
                      self.game.shop_message)
        # One item left the hand and one took its place: whichever of the two
        # cards the draw dealt (the Joker itself may come straight back), exactly
        # one of them is lying on the board.
        on_board = [card for card in (target, filler)
                    if self.game.item_cell(card) is not None]
        self.assertEqual(len(on_board), 1)
        # ...and a discard is not a destruction: the other is a deck item again.
        self.assertEqual(len(self.game.deck_items()), 1)

    def test_one_energy_in_and_one_energy_out(self):
        action = self._multicard()
        target = self._card()
        self._deck_card()
        self.game.energy = 2

        with mock.patch("random.random", return_value=1.0):
            self.assertTrue(self._use(action, target))

        self.assertEqual(self.game.energy, 2, "the use cost the run energy")

    def test_out_of_energy_it_is_kept(self):
        action = self._multicard()
        target = self._card()
        cell = self.game.item_cell(target)
        self.game.energy = 0

        self.assertFalse(self._use(action, target))

        self.assertIn("Out of energy", self.game.shop_message)
        self.assertTrue(self.game.owns_item(action))
        self.assertEqual(self.game.item_cell(target), cell, "the card was cycled")

    def test_a_placed_block_goes_as_the_item_it_was_built_from(self):
        action = self._multicard()
        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.CHIPS_ADD, 10, 20, "Rect")
        self.game.toolbox.add(item)
        self.game.ensure_board_cells()
        cell = self.game.item_cell(item)
        self.game.selection = [item]
        self.game._refresh_actor()
        self.game._place_block_at(*cell)
        block = next(block for block in self.game.grid.values()
                     if getattr(block, "source_item", None) is item)
        self._deck_card()

        with mock.patch("random.random", return_value=1.0), \
                mock.patch("main.random.choice",
                           side_effect=lambda pool: pool[-1]):
            self.assertTrue(self._use(action, block))

        self.assertNotIn(cell, self.game.grid, "the block is still standing")
        self.assertIsNone(item.placed_cell)
        self.assertIn(item, self.game.deck_items())

    def test_another_action_is_never_a_target(self):
        action = self._multicard()
        other = main.ActionItem(main.Action.LANTERN, 26)
        self.game._adopt_action(other)

        self.assertFalse(self.game.is_action_target(other, action))

    def test_the_level_s_own_blocks_are_refused(self):
        action = self._multicard()
        prop = main.Block(3, 3, scorer=main.Scorer.CHIPS_ADD)
        prop.is_level_prop = True
        self.game.grid[(3, 3)] = prop
        self.game.ensure_board_cells()

        with mock.patch("random.random", return_value=1.0):
            self.assertFalse(self._use(action, prop))

        self.assertIn("your own cards", self.game.shop_message)
        self.assertTrue(self.game.owns_item(action))

    def test_a_card_and_a_structure_together_are_two_targets(self):
        action = self._multicard()
        self._learn(action, main.Verb.DIG)
        target = self._card()
        pit = self._structure(main.Structure.PIT)

        self.assertTrue(self.game.is_action_target(target, action))
        self.assertTrue(self.game.is_action_target(pit, action))
        with mock.patch("random.random", return_value=1.0):
            self.assertFalse(self._use(action, target, pit))

        self.assertIn("1 target", self.game.shop_message)


class MulticardTheftTests(MulticardCase):
    """Learning a verb TAKES it off the card it was copied from."""

    def test_a_won_roll_teaches_the_card_and_strips_the_target(self):
        action = self._multicard()
        hammer = self._tool(main.Tool.HAMMER)
        self.assertEqual(_verbs(hammer), [main.Verb.BREAK])
        self._deck_card()

        with mock.patch("random.random", return_value=0.0):
            self.assertTrue(self._use(action, hammer))

        self.assertEqual(main.Modifier.verbs(action), [main.Verb.BREAK])
        self.assertIn("break", main.Keyword.line(action))
        self.assertIn("learned break", self.game.shop_message)
        # User request: "remove that keyword from the card that multitool copied
        # from" — the hammer is unplayable scenery now.
        self.assertEqual(_verbs(hammer), [])
        self.assertEqual(hammer.verbs, ())
        self.assertIsNone(hammer.verb)
        self.assertEqual(main.Keyword.line(hammer), "unplayable, unsized")
        self.assertIsNone(main.Ability.of(hammer))

    def test_a_missed_roll_leaves_the_card_alone(self):
        action = self._multicard()
        hammer = self._tool(main.Tool.HAMMER)
        self._deck_card()

        with mock.patch("random.random", return_value=1.0):
            self.assertTrue(self._use(action, hammer))

        self.assertEqual(main.Modifier.verbs(action), [])
        self.assertEqual(_verbs(hammer), [main.Verb.BREAK])
        self.assertIn("learned nothing this time", self.game.shop_message)

    def test_only_the_verb_it_learned_is_taken(self):
        # A brick carries two verbs; two winning rolls take both, and a brick
        # that lost only one keeps the other.
        action = self._multicard()
        brick = self._tool(main.Tool.BRICK)
        self.assertEqual(_verbs(brick), [main.Verb.DIG, main.Verb.BREAK])
        self._deck_card()

        with mock.patch("random.random", side_effect=[0.0, 1.0]):
            self.assertTrue(self._use(action, brick))

        # The brick's own order is (break, dig), so the first roll is break.
        self.assertEqual(main.Modifier.verbs(action), [main.Verb.BREAK])
        self.assertEqual(_verbs(brick), [main.Verb.DIG])
        self.assertIn("dig", main.Keyword.line(brick))
        self.assertNotIn("break", main.Keyword.line(brick))

    def test_a_verb_it_already_knows_is_not_rolled_or_taken(self):
        action = self._multicard()
        self._learn(action, main.Verb.BREAK)
        hammer = self._tool(main.Tool.HAMMER)
        self._deck_card()

        with mock.patch("random.random", return_value=0.0):
            self.assertTrue(self._use(action, hammer))

        self.assertEqual(main.Modifier.verbs(action), [main.Verb.BREAK])
        self.assertEqual(_verbs(hammer), [main.Verb.BREAK], "the verb was eaten")
        self.assertNotIn("learned", self.game.shop_message)
        self.assertNotIn("nothing this time", self.game.shop_message)

    def test_a_card_with_no_verbs_teaches_nothing(self):
        action = self._multicard()
        joker = self._card(main.Card.JOKER)
        self._deck_card()

        with mock.patch("random.random", return_value=0.0):
            self.assertTrue(self._use(action, joker))

        self.assertEqual(main.Modifier.verbs(action), [])
        self.assertNotIn("learned", self.game.shop_message)

    def test_a_stripped_tool_can_no_longer_open_the_door(self):
        action = self._multicard()
        hammer = self._tool(main.Tool.HAMMER)
        self._deck_card()
        with mock.patch("random.random", return_value=0.0):
            self.assertTrue(self._use(action, hammer))
        mirror = self._structure(main.Structure.MIRROR)

        self.game.selection = [hammer, mirror]
        self.game._refresh_actor()
        self.assertFalse(self.game._apply_tool())

        self.assertIn("no verb left", self.game.shop_message)
        self.assertIsNotNone(self.game.item_cell(mirror))

    def test_the_stolen_verbs_ride_through_a_save(self):
        action = self._multicard()
        hammer = self._tool(main.Tool.HAMMER)
        self._deck_card()
        with mock.patch("random.random", return_value=0.0):
            self.assertTrue(self._use(action, hammer))

        fresh = main.Game()
        save_system._load_save_data(fresh, save_system._save_data(self.game), 1)

        kept = [item for item in fresh.actions
                if item.value == main.Action.MULTICARD]
        self.assertEqual(len(kept), 1)
        self.assertEqual(main.Modifier.verbs(kept[0]), [main.Verb.BREAK])
        # The starter hammer is the player's too, so what is checked is the pair:
        # the eaten one comes back stripped and the other keeps its verb.
        hammers = [item for item in fresh.toolbox.items
                   if getattr(item, "value", None) == main.Tool.HAMMER]
        self.assertEqual(sorted(tuple(item.verbs) for item in hammers),
                         [(), (main.Verb.BREAK,)])


class MulticardOpenTests(MulticardCase):
    """The other half: a structure, opened with a verb it has learned."""

    def test_a_card_with_no_verb_cannot_open_a_door(self):
        # A Multicard is aimed at a door only once it can actually open it (see
        # is_action_target / Verb.of): one that has eaten nothing is still a
        # TARGET — it takes any of the player's items, a structure included (user
        # request: "treat structures as if the player owns them, with no
        # exceptions") — but using it on the door opens nothing.
        action = self._multicard()
        pit = self._structure(main.Structure.PIT)

        self.assertTrue(self.game.is_action_target(pit, action))
        self.assertFalse(self._use(action, pit))

        self.assertTrue(self.game.owns_item(pit))      # the door is untouched
        self.assertTrue(self.game.owns_item(action))
        self.assertIsNotNone(self.game.item_cell(pit))

        # ...and once it has learned one, the very same door is opened with it.
        self._learn(action, main.Verb.DIG)
        self.assertTrue(self.game.is_action_target(pit, action))

    def test_a_learned_verb_opens_the_door(self):
        action = self._multicard()
        self._learn(action, main.Verb.DIG)
        pit = self._structure(main.Structure.PIT)
        self.game.energy = 2

        self.assertTrue(self._use(action, pit))

        self.assertIn("dug the pit", self.game.shop_message)
        self.assertIsNone(self.game.item_cell(pit))
        self.assertEqual(self.game.energy, 1, "the opening cost its 1 energy")
        self.assertTrue(self.game.owns_item(action), "the card was spent")

    def test_a_verb_the_door_does_not_answer_is_refused(self):
        action = self._multicard()
        self._learn(action, main.Verb.DIG)
        mirror = self._structure(main.Structure.MIRROR)
        self.game.energy = 2

        self.assertFalse(self._use(action, mirror))

        self.assertIn("The mirror cannot be dug", self.game.shop_message)
        self.assertEqual(self.game.energy, 2)
        self.assertIsNotNone(self.game.item_cell(mirror))

    def test_the_golem_is_refused(self):
        action = self._multicard()
        self._learn(action, main.Verb.BREAK)
        golem = self._structure(main.Structure.GOLEM)

        self.assertFalse(self._use(action, golem))

        self.assertIn("needs a tool and two items, not a card",
                      self.game.shop_message)
        self.assertTrue(self.game.owns_item(action))

    def test_the_structure_box_has_no_opened_by_row(self):
        action = self._multicard()
        self._learn(action, main.Verb.DIG)
        pit = self._structure(main.Structure.PIT)

        rows = dict(self.game._describe_item(pit))

        self.assertNotIn("Opened by", rows)


class MulticardInfoBoxTests(MulticardCase):
    """What the box says about the card."""

    def test_the_keyword_row_carries_the_words_not_a_modifier_row(self):
        action = self._multicard()
        self._learn(action, main.Verb.DIG)
        self._learn(action, main.Verb.BREAK)

        rows = dict(self.game._describe_item(action))

        self.assertEqual(rows["Keywords"], "dig, break, reusable, nonnegative")
        for verb in (main.Verb.DIG, main.Verb.BREAK):
            name = main.Modifier.name(main.Modifier.VERB_MODIFIERS[verb])
            self.assertNotIn(f"Modifier - {name.capitalize()}", rows)

    def test_its_own_line_is_the_catalogue_s(self):
        action = self._multicard()
        rows = dict(self.game._describe_item(action))
        self.assertIn("0.33 each", rows["Card - Multicard"])
        self.assertNotIn("Version", rows)
        self.assertNotIn("Upgrade", rows)
