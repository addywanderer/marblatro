""""Items that are not reusable should be discarded after use" — the keyword's rule.

User requests: "when a card is used, discard it unless it has the keyword
'reusable'" and "items that are not reusable should be discarded after use. this
is what the 'reusable' keyword does: items with this keyword are not discarded
after use."

So there are two halves:

* the RULE — a used item leaves through the ordinary discard door
  (`Game._discard_used_card`), which takes it out of play and counts it among
  the items the run threw away (the Trash Can card pays for those). Every
  "discard this item" in the game goes through that one door: a used action
  (`Game._consume_action`), a tool spent by its opening (`Game._use_up_tool`), a
  Lantern burning out and a Reroll turning a structure over. An action a pack
  handed over never joined the hand, so its slot is cleared instead — but the
  run still counts it;
* the WORD — `components.Keyword.REUSABLE`, the counterpart of CONSUME. Every
  action and tool reads "consume" (using it destroys it), and an item carrying
  `components.Modifier.REUSABLE` reads "reusable" instead and is kept.
"""

from tests.game_test_case import *


class ReusableKeywordTests(GameTestCase):
    """The word itself, and which items wear it."""

    def _tool(self, value):
        return main.ToolItem(value, main.Tool.PRICES[value])

    def test_the_word_is_one_word_and_says_what_it_does(self):
        name = main.Keyword.name(main.Keyword.REUSABLE)
        self.assertEqual(name, "reusable")
        self.assertTrue(name.isalpha())
        self.assertEqual(name, name.lower())
        self.assertIn(main.Keyword.REUSABLE, main.Keyword.ORDER)
        self.assertIn(main.Keyword.REUSABLE, main.Keyword.NAMES)
        description = main.Keyword.description(main.Keyword.REUSABLE).lower()
        self.assertIn("discard", description)
        self.assertIn("not", description)

    def test_every_usable_tool_obeys_the_reusable_rule(self):
        # The FATE is the modifier's, whatever the tile says: every tool that can
        # be used is spent by its opening (see Tool.consumes), so it survives only
        # while it carries REUSABLE. A lump of Dirt, which cannot be used at all,
        # is "unplayable" and says nothing about a use it never makes.
        for value in main.Tool.ORDER:
            with self.subTest(tool=main.Tool.name(value)):
                item = self._tool(value)
                words = main.Keyword.of(item)
                self.assertNotIn(main.Keyword.REUSABLE, words)
                self.assertTrue(main.Tool.consumes(value))
                if (not main.Tool.opens_structures(value)
                        and not main.Tool.modifies(value)):
                    expected = (main.Keyword.UNPLAYABLE,)
                    if not components.has_magnitude(item):
                        expected += (main.Keyword.UNSIZED,)
                    self.assertEqual(words, expected)
                elif main.Tool.states_fate(value):
                    self.assertIn(main.Keyword.CONSUME, words)
                else:
                    self.assertNotIn(main.Keyword.CONSUME, words)

    def test_a_tool_that_charges_energy_says_nothing_about_its_fate(self):
        # User request: "the ONLY cards that should have this keyword are cards
        # that were originally actions, and tools that cost 0 energy." A tool that
        # charges energy buys its opening, so its tile is its verbs and nothing
        # more — it is still spent (see the fate test above), which is the
        # Reusable rule's business, not the word's.
        for value in main.Tool.ORDER:
            if main.Tool.energy(value) == 0:
                continue
            with self.subTest(tool=main.Tool.name(value)):
                words = main.Keyword.of(self._tool(value))
                self.assertNotIn(main.Keyword.CONSUME, words)
                self.assertNotIn(main.Keyword.REUSABLE, words)
        # A multi-verb tool keeps its verbs in order, and nothing after them.
        self.assertEqual(
            main.Keyword.line(self._tool(main.Tool.MULTI_TOOL)),
            "dig, reveal, fix, break, unsized")

    def test_a_free_tool_reads_consume(self):
        # User request: "cards like brick and glowstick, which cost 0 energy, do
        # not have the consume keyword ... for all cards that cost 0 energy
        # should have this keyword", narrowed to "tools that cost 0 energy".
        self.assertEqual(main.Keyword.line(self._tool(main.Tool.BRICK)),
                         "break, dig, consume, unsized")
        self.assertEqual(main.Keyword.line(self._tool(main.Tool.GLOWSTICK)),
                         "reveal, consume, unsized")
        self.assertEqual(main.Keyword.line(self._tool(main.Tool.SPARK)),
                         "reveal, consume, temporary, unsized")
        # The excavator is the one free tool that stays quiet about it: its own
        # line already says what a use costs it (a lump of Dirt in the deck).
        self.assertEqual(main.Tool.energy(main.Tool.DRILL), 0)
        self.assertFalse(main.Tool.states_fate(main.Tool.DRILL))
        self.assertEqual(main.Keyword.line(self._tool(main.Tool.DRILL)),
                         "break, fix, dig, reveal, unsized")
        self.assertIn(main.Tool.DRILL, main.Tool.QUIET_FATE)
        # ...and it is still spent, like every other use.
        self.assertFalse(main.Keyword.survives(self._tool(main.Tool.DRILL)))

    def test_every_tool_that_charges_energy_keeps_the_word_off(self):
        for value in main.Tool.ORDER:
            if main.Tool.energy(value) == 0:
                continue
            with self.subTest(tool=main.Tool.name(value)):
                words = main.Keyword.of(self._tool(value))
                self.assertNotIn(main.Keyword.CONSUME, words)
                self.assertNotIn(main.Keyword.REUSABLE, words)

    def test_the_word_is_never_the_rule(self):
        # A consume item is thrown away whichever kind it is; a paid tool
        # without the consume word still goes back in the deck.
        brick = self._tool(main.Tool.BRICK)
        self.game.toolbox.add(brick)
        self.assertIn(main.Keyword.CONSUME, main.Keyword.of(brick))
        self.assertTrue(brick.consumes)
        self.assertEqual(self.game._use_up_tool(brick),
                         " (the brick is destroyed)")
        self.assertFalse(self.game.owns_item(brick))
        self.assertNotIn(brick, self.game.deck_items())

        kept = self._tool(main.Tool.MATCH)
        self.game.toolbox.add(kept)
        main.Modifier.add(kept, main.Modifier.REUSABLE, 1)
        self.assertIn(main.Keyword.REUSABLE, main.Keyword.of(kept))
        self.assertFalse(kept.consumes)
        cell = self.game.item_cell(kept)
        note = self.game._use_up_tool(kept)
        self.assertNotIn("goes back in the deck", note)
        self.assertTrue(self.game.owns_item(kept))
        self.assertEqual(self.game.item_cell(kept), cell, "it left its square")

    def test_a_plain_action_reads_consume(self):
        # User request: "give all cards that used to be actions the keyword
        # 'consume' because that is how they behave."
        action = main.ActionItem(main.Action.DEATH, main.Action.PRICES[main.Action.DEATH])
        self.assertEqual(main.Keyword.of(action),
                         (main.Keyword.CONSUME, main.Keyword.NONNEGATIVE))
        self.assertEqual(main.Keyword.line(action), "consume, nonnegative")
        self.assertFalse(main.Keyword.has(action, main.Keyword.REUSABLE))

    def test_the_modifier_prints_the_word_and_beats_consume(self):
        shovel = self._tool(main.Tool.SHOVEL)
        main.Modifier.add(shovel, main.Modifier.REUSABLE, 1)
        self.assertTrue(main.Modifier.has(shovel, main.Modifier.REUSABLE))
        self.assertEqual(main.Keyword.line(shovel),
                         "dig, reusable, unsized")
        # The two words are opposites, so an item that survives its use never
        # also claims to be destroyed by it...
        self.assertFalse(main.Keyword.has(shovel, main.Keyword.CONSUME))
        # ...and the item agrees: using it no longer destroys it.
        self.assertFalse(shovel.consumes)

    def test_a_free_item_never_wears_the_word(self):
        # User request: "make all current items not able to make 0-energy items
        # reusable." The brick is free, so the modifier has nothing to give it:
        # its words are its own and its opening still spends it.
        brick = self._tool(main.Tool.BRICK)
        main.Modifier.add(brick, main.Modifier.REUSABLE, 1)
        self.assertEqual(main.Keyword.line(brick),
                         "break, dig, consume, unsized")
        self.assertTrue(brick.consumes)
        self.assertFalse(main.Keyword.survives(brick))

    def test_the_modifier_has_a_name_and_a_meaning(self):
        self.assertEqual(main.Modifier.name(main.Modifier.REUSABLE), "reusable")
        self.assertIn(main.Modifier.REUSABLE, main.Modifier.ORDER)
        self.assertIn("discard",
                      main.Modifier.description(main.Modifier.REUSABLE).lower())


class UsedCardTests(GameTestCase):
    """Using a card throws it away — unless it is reusable."""

    def _block(self, amount=30):
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, amount, 20, "b",
                               effects=[])
        self.game.toolbox.add(block)
        return block

    def _action(self, value, reusable=False, **kwargs):
        item = main.ActionItem(value, main.Action.PRICES[value], **kwargs)
        self.game._adopt_action(item)
        if reusable:
            main.Modifier.add(item, main.Modifier.REUSABLE, 1)
        return item

    def _use(self, action, subject=None):
        """Use the action on the subject through the real S-key dispatch."""
        self.game.selection = [action] + ([subject] if subject is not None else [])
        self.game._refresh_actor()
        return self.game._apply_action()

    def test_a_used_card_is_discarded(self):
        block = self._block()
        action = self._action(main.Action.STRENGTH)
        discarded = self.game.discarded_items_run

        self.assertTrue(self._use(action, block))

        self.assertFalse(self.game.owns_item(action), "the used card is still owned")
        self.assertNotIn(action, self.game.actions)
        self.assertEqual(block.scorer_amount, 45)     # the effect still happened
        self.assertEqual(self.game.discarded_items_run, discarded,
                         "a destroyed card was counted as discarded")

    def test_a_reusable_card_is_not_discarded(self):
        # A card that CHARGES energy is the one that can be made reusable: a free
        # one could never be (user request: "make all current items not able to
        # make 0-energy items reusable").
        action = self._action(main.Action.DEEP_POCKETS, reusable=True)
        discarded = self.game.discarded_items_run

        self.assertTrue(self._use(action))

        self.assertTrue(self.game.owns_item(action), "a reusable card was thrown away")
        self.assertIn(action, self.game.actions)
        self.assertEqual(self.game.discarded_items_run, discarded,
                         "a reusable card was counted as discarded")
        packs = [item for item in self.game.toolbox.every_item()
                 if getattr(item, "kind", None) == "pack"]
        self.assertEqual(len(packs), 1, "the reusable card did not fire")

    def test_a_free_card_cannot_be_made_reusable(self):
        # A free action that stayed in hand would be an engine that costs the run
        # nothing, so the modifier does nothing and the use still spends it.
        action = self._action(main.Action.STRENGTH, reusable=True)
        block = self._block()
        discarded = self.game.discarded_items_run

        self.assertTrue(self._use(action, block))

        self.assertFalse(self.game.owns_item(action),
                         "a free card survived its use")
        self.assertEqual(self.game.discarded_items_run, discarded)
        self.assertEqual(block.scorer_amount, 45)     # the effect still happened

    def test_a_reusable_card_can_be_used_again(self):
        action = self._action(main.Action.DEEP_POCKETS, reusable=True)

        self.assertTrue(self._use(action))
        self.assertTrue(self._use(action))

        packs = [item for item in self.game.toolbox.every_item()
                 if getattr(item, "kind", None) == "pack"]
        self.assertEqual(len(packs), 2, "the second use did not fire")
        self.assertIn(action, self.game.actions)

    def test_a_reusable_card_still_pays_its_energy(self):
        action = self._action(main.Action.DEEP_POCKETS, reusable=True)
        self.game.energy = 3

        self.assertTrue(self._use(action))

        self.assertEqual(self.game.energy, 2, "the energy was not spent")
        self.assertTrue(self.game.owns_item(action))
        packs = [item for item in self.game.toolbox.every_item()
                 if getattr(item, "kind", None) == "pack"]
        self.assertEqual(len(packs), 1, "the reusable action did not fire")

    def test_using_a_reusable_card_turns_the_selection_over(self):
        # The card is not left armed: a second S must not fire it by accident.
        block = self._block()
        action = self._action(main.Action.STRENGTH, reusable=True)

        self._use(action, block)

        self.assertIsNone(self.game.selected_action)
        self.assertFalse(self.game.is_item_selected(action))

    def test_the_lantern_is_spent_when_it_is_free(self):
        # The Lantern costs no energy, so nothing can make it reusable: it burns
        # out even if a modifier was somehow poured on it (user request: "make
        # all current items not able to make 0-energy items reusable").
        for _ in range(3):
            card = main.CardItem(main.Card.JOKER, main.Card.PRICES[main.Card.JOKER])
            self.game.cards.append(card)
            self.game._to_deck(card)
        action = self._action(main.Action.LANTERN, reusable=True)
        discarded = self.game.discarded_items_run

        self.assertTrue(self._use(action))

        self.assertIn(action, self.game.actions)
        self.assert_discarded(action)
        self.assertEqual(self.game.discarded_items_run, discarded + 1)

    def test_the_reroll_card_is_spent_when_it_is_free(self):
        # A free Reroll card is spent by its use, whatever modifier it carries:
        # nothing may turn a 0-energy card into a reusable one (user request).
        structure = main.StructureItem(main.Structure.PIT,
                                      main.Structure.PRICES[main.Structure.PIT])
        self.game.shop.items.append(structure)
        self.game.set_item_cell(structure, self.game._first_free_cell())
        action = self._action(main.Action.REROLL, reusable=True)
        was = structure.value
        discarded = self.game.discarded_items_run

        self.assertTrue(self._use(action, structure))

        self.assertNotEqual(structure.value, was, "the structure was not rerolled")
        self.assertNotIn(action, self.game.actions,
                         "a free card survived its use")
        self.assertEqual(self.game.discarded_items_run, discarded)

    def test_a_reusable_tool_is_not_used_up(self):
        # The rule is the same for a tool: a one-shot tool marked reusable opens
        # its structure and then stays in hand instead of being destroyed. The
        # tool has to CHARGE energy — a free one could never be reusable (user
        # request: "make all current items not able to make 0-energy items
        # reusable").
        structure = main.StructureItem(main.Structure.MIRROR,
                                       main.Structure.PRICES[main.Structure.MIRROR])
        structure.is_level_structure = True
        self.game.shop.items.append(structure)
        self.game.set_item_cell(structure, self.game._first_free_cell())
        pry_bar = main.ToolItem(main.Tool.PRY_BAR, main.Tool.PRICES[main.Tool.PRY_BAR])
        self.game.toolbox.add(pry_bar)
        main.Modifier.add(pry_bar, main.Modifier.REUSABLE, 1)
        discarded = self.game.discarded_items_run

        self.game.selection = [pry_bar, structure]
        self.game._refresh_actor()
        self.assertTrue(self.game._apply_tool())

        self.assertTrue(self.game.owns_item(pry_bar),
                        "the reusable tool was used up")
        self.assertEqual(self.game.discarded_items_run, discarded)
        self.assertEqual([item.value for item in self.game.actions],
                         [main.Action.STRENGTH])

    def test_an_action_from_a_pack_is_discarded_when_it_is_used(self):
        # An action kept from a pack is an ordinary card in hand now (user
        # request: "make action packs not need their actions to be used on the
        # spot"), so using it is the same rule every other action follows: gone,
        # and counted.
        action = main.ActionItem(main.Action.GRACE, main.Action.PRICES[main.Action.GRACE])
        self.game.open_pack = main.ItemPack(
            main.Pack.RANDOM, main.Pack.SIZE_ORDER[0], [action], 10)
        self.assertTrue(self.game._receive_pack_item(action)[0])
        self.game.open_pack = None
        discarded = self.game.discarded_items_run

        self.game._select_action(action)
        self.assertTrue(self.game._apply_action())

        self.assertNotIn(action, self.game.actions)
        self.assertEqual(self.game.discarded_items_run, discarded,
                         "a destroyed action was counted as discarded")

    def test_an_action_from_a_pack_that_survives_stays_in_hand(self):
        # A REUSABLE card is the one that stays, wherever it came from — and only
        # a card that charges energy can be one (user request: "make all current
        # items not able to make 0-energy items reusable").
        action = main.ActionItem(main.Action.DEEP_POCKETS,
                                 main.Action.PRICES[main.Action.DEEP_POCKETS])
        main.Modifier.add(action, main.Modifier.REUSABLE, 1)
        self.game.open_pack = main.ItemPack(
            main.Pack.RANDOM, main.Pack.SIZE_ORDER[0], [action], 10)
        self.assertTrue(self.game._receive_pack_item(action)[0])
        self.game.open_pack = None
        discarded = self.game.discarded_items_run

        self.game._select_action(action)
        self.assertTrue(self.game._apply_action())

        self.assertIn(action, self.game.actions)
        self.assertEqual(self.game.discarded_items_run, discarded)

    def test_a_reusable_card_survives_a_save_and_a_load(self):
        self.game.save_slot = 1
        self._action(main.Action.DEEP_POCKETS, reusable=True)
        save_system.save_game(self.game, announce=False)

        fresh = main.Game()
        fresh.title_screen = False
        save_system.load_slot(fresh, self.game.save_slot)

        loaded = [item for item in fresh.actions
                  if getattr(item, "kind", None) == "action"
                  and item.value == main.Action.DEEP_POCKETS]
        self.assertEqual(len(loaded), 1)
        self.assertTrue(main.Keyword.has(loaded[0], main.Keyword.REUSABLE))


class ReusableSidebarTests(GameTestCase):
    """What the player is told: the words, and what using the card costs."""

    def test_the_info_box_names_the_keyword(self):
        # A plain FREE action says "consume"; a card that charges energy has no
        # fate word to replace, so the modifier is what puts "reusable" on it —
        # and a free card can never carry it (user request: "make all current
        # items not able to make 0-energy items reusable"). The word alone is on
        # the row: its RULE is what hovering the word shows (see
        # ui.draw_item_info).
        action = main.ActionItem(main.Action.STRENGTH, main.Action.PRICES[main.Action.STRENGTH])
        rows = dict(self.game._describe_item(action))
        self.assertEqual(rows["Keywords"], "consume, nonnegative")
        self.assertIn("consume",
                      dict(main.Keyword.tokens(action)).values())
        main.Modifier.add(action, main.Modifier.REUSABLE, 1)
        self.assertEqual(dict(self.game._describe_item(action))["Keywords"],
                         "consume, nonnegative")
        priced = main.ActionItem(main.Action.DEEP_POCKETS,
                                 main.Action.PRICES[main.Action.DEEP_POCKETS])
        main.Modifier.add(priced, main.Modifier.REUSABLE, 1)
        rows = dict(self.game._describe_item(priced))
        self.assertEqual(rows["Keywords"], "reusable, nonnegative")
        # ...and the word is the only place it is said: the ROW is what S does,
        # with no cost in it (user request: "remove redundant parts of the info
        # pop-up about the item's energy or targets").
        self.assertEqual(rows["Ability - Apply"],
                         f"{main.Ability.usage(main.Ability.APPLY)}.")

    def test_a_plain_actions_ability_row_carries_no_cost(self):
        # What a used card spends of ITSELF is its keyword now ("consume") and
        # its energy is the info box's corner box, so the row says only what S
        # does (user request: "make all cards homogenous").
        action = main.ActionItem(main.Action.STRENGTH, main.Action.PRICES[main.Action.STRENGTH])
        rows = dict(self.game._describe_item(action))
        self.assertNotIn("Costs", rows["Ability - Apply"])

    def test_a_reusable_energy_card_keeps_its_energy_out_of_the_row(self):
        action = main.ActionItem(main.Action.EYEBALL, main.Action.PRICES[main.Action.EYEBALL])
        main.Modifier.add(action, main.Modifier.REUSABLE, 1)
        rows = dict(self.game._describe_item(action))
        self.assertNotIn("energy", rows["Ability - Apply"])
        # ...it is the corner box's business (see ui.info_badges).
        self.assertEqual(dict(main.ui.info_badges(self.game, action))["energy"],
                         f"{main.Action.energy(main.Action.EYEBALL):g}")

    def test_a_tools_keywords_row_carries_its_verbs_and_its_fate(self):
        # The word is on the FREE tools (user request: "the ONLY cards that should
        # have this keyword are cards that were originally actions, and tools that
        # cost 0 energy"), so a brick's row ends with "consume"...
        rows = dict(self.game._describe_item(
            main.ToolItem(main.Tool.BRICK, main.Tool.PRICES[main.Tool.BRICK])))
        self.assertEqual(rows["Keywords"], "break, dig, consume, unsized")
        # ...and a tool that charges energy has no fate word at all.
        paid = dict(self.game._describe_item(
            main.ToolItem(main.Tool.SHOVEL, main.Tool.PRICES[main.Tool.SHOVEL])))
        self.assertEqual(paid["Keywords"], "dig, unsized")

    def test_a_reusable_one_shot_tool_gains_the_word(self):
        # The sidebar is consistent with the word: a tool that charges energy is
        # the one a pour can make reusable, and it then says so instead of
        # nothing at all. A FREE tool can never wear the word (user request:
        # "make all current items not able to make 0-energy items reusable"), so
        # a brick keeps "consume" however it is poured on.
        brick = main.ToolItem(main.Tool.BRICK, main.Tool.PRICES[main.Tool.BRICK])
        self.assertEqual(dict(self.game._describe_item(brick))["Keywords"],
                         "break, dig, consume, unsized")
        main.Modifier.add(brick, main.Modifier.REUSABLE, 1)
        rows = dict(self.game._describe_item(brick))
        self.assertEqual(rows["Keywords"], "break, dig, consume, unsized")
        self.assertNotIn(main.Keyword.REUSABLE, main.Keyword.of(brick))

        shovel = main.ToolItem(main.Tool.SHOVEL, main.Tool.PRICES[main.Tool.SHOVEL])
        main.Modifier.add(shovel, main.Modifier.REUSABLE, 1)
        rows = dict(self.game._describe_item(shovel))
        self.assertEqual(rows["Keywords"], "dig, reusable, unsized")
        self.assertNotIn(main.Keyword.CONSUME, main.Keyword.of(shovel))
        self.assertNotIn("consume", rows["Keywords"])

    def test_a_paid_tool_made_reusable_gains_the_word(self):
        # A tool that charges energy has no fate word of its own, so the modifier
        # is the only thing that writes one — and the word it writes is the true
        # one: "reusable".
        shovel = main.ToolItem(main.Tool.SHOVEL, main.Tool.PRICES[main.Tool.SHOVEL])
        self.assertEqual(dict(self.game._describe_item(shovel))["Keywords"],
                         "dig, unsized")
        main.Modifier.add(shovel, main.Modifier.REUSABLE, 1)
        rows = dict(self.game._describe_item(shovel))
        self.assertEqual(rows["Keywords"], "dig, reusable, unsized")
        self.assertTrue(main.Keyword.survives(shovel))
