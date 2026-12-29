"""Every card is a card: one family, one info box, one way of reading it.

User requests:

* "when hovering over an item in the collection, show the same pop-up info box
  as when the player hovers over the same item in a real game";
* "make all cards homogenous, and treat them the same way: for example, give all
  original cards (such as joker, explorer, inferno, doppelganger, etc.) the
  keyword 'unplayable' because that is how they behave. give all cards that used
  to be actions the keyword 'consume' because that is how they behave. make sure
  everything a card does is shown in its info box, using keywords or other
  explanatory mechanisms: since the implications of calling an item an 'action'
  or 'tool' have been removed, make their descriptions match this change."

The three kinds that make up the Cards family — a whole card, an action and a
tool — are read out by one info box (see Game._describe_item), labelled the same
way ("Card - <name>"), and told apart by their KEYWORDS (see
components.Keyword.of) rather than by the noun their kind happens to carry.
"""

import re

from tests.game_test_case import *


def _whole_cards():
    """Every whole card id: the catalogue's own, then the match-group cards."""
    return list(main.Card.ORDER) + list(main.match_group_card_values())


def _actions():
    return list(main.Action.ORDER)


def _tools():
    return list(main.Tool.ORDER)


class CardKeywordTests(GameTestCase):
    """What the three kinds of card say about themselves."""

    def test_every_whole_card_is_unplayable(self):
        # A whole card is never used: it pays on its own (user request: "give
        # all original cards ... the keyword 'unplayable' because that is how
        # they behave"). That covers the named cards, the utility cards and
        # every card built on a match group — and every one of them is
        # PERSISTENT too now (user request: "make all cards with the unplayable
        # keyword also have the persistent keyword"), so a roll leaves the card
        # standing where the hand dealt it.
        for value in _whole_cards():
            with self.subTest(card=main.Card.name(value)):
                item = main.CardItem(value, main.Card.PRICES.get(value, 20))
                expected = (main.Keyword.UNPLAYABLE, main.Keyword.PERSISTENT)
                if not components.has_magnitude(item):
                    expected += (main.Keyword.UNSIZED,)
                if main.Keyword.inverted(item):
                    expected += (main.Keyword.INVERTED, main.Keyword.POSITIVE)
                if main.Keyword.nonnegative(item):
                    expected += (main.Keyword.NONNEGATIVE,)
                if main.Keyword.adventurous(item):
                    expected += (main.Keyword.ADVENTUROUS,)
                self.assertEqual(main.Keyword.of(item), expected)
                self.assertEqual(main.Keyword.line(item),
                                 main.Keyword.text(expected))
                # ...and it has no ability at all, which is what the word means.
                self.assertIsNone(main.Ability.of(item))

    def test_a_free_action_is_the_one_that_says_consume(self):
        # User requests: "give all cards that used to be actions the keyword
        # 'consume' because that is how they behave", then "items that are not
        # reusable should be discarded after use", then "the ONLY cards that
        # should have this keyword are cards that were originally actions, and
        # tools that cost 0 energy". So the word is on the FREE actions — using
        # one costs the run nothing and spends the card — and a card that charges
        # energy writes no fate word (see Action.states_fate).
        for value in _actions():
            with self.subTest(action=main.Action.name(value)):
                item = main.ActionItem(value, main.Action.PRICES.get(value, 24))
                free = main.Action.energy(value) == 0
                # An EXHAUSTING card also says how many uses it has left (see
                # Action.EXHAUST / Keyword.exhaust_left), and a card that is
                # REUSABLE out of the box says so from the start (see
                # Action.REUSABLE — the Multicard).
                uses = main.Action.EXHAUST.get(value, 0)
                reusable = value in main.Action.REUSABLE
                special = (main.Keyword.SPECIAL,)
                if value not in main.Action.SPECIAL_KEYWORD_ACTIONS:
                    special = ()
                fate = (main.Keyword.CONSUME,) if free else ()
                if uses:
                    fate += (main.Keyword.EXHAUST,)
                magnitude_words = ((main.Keyword.INVERTED, main.Keyword.POSITIVE)
                                   if main.Keyword.inverted(item) else ())
                if main.Keyword.nonnegative(item):
                    magnitude_words += (main.Keyword.NONNEGATIVE,)
                expected = fate + special + magnitude_words
                if reusable:
                    # "reusable" is the one word that cancels "consume" and it
                    # leads the others (see Keyword.of).
                    expected = ((main.Keyword.REUSABLE,)
                                + tuple(word for word in fate
                                        if word != main.Keyword.CONSUME)
                                + special + magnitude_words)
                self.assertEqual(main.Keyword.of(item), expected)
                if uses:
                    # A counted word prints its number (see Keyword.tokens).
                    self.assertIn(f"exhaust {uses}", main.Keyword.line(item))
                else:
                    self.assertEqual(main.Keyword.line(item),
                                     main.Keyword.text(expected))
                # ...and the RULE is the modifier's either way: a used card is
                # discarded unless it is reusable — while an exhausting card is
                # kept until its last use, whatever else it carries (see
                # Keyword.survives).
                self.assertEqual(main.Keyword.survives(item),
                                 bool(uses) or reusable)
                main.Modifier.add(item, main.Modifier.REUSABLE, 1)
                if components.can_be_reusable(item):
                    self.assertTrue(main.Keyword.survives(item))
                    self.assertEqual(
                        main.Keyword.of(item),
                        ((main.Keyword.REUSABLE, main.Keyword.EXHAUST)
                         if uses else (main.Keyword.REUSABLE,))
                        + special + magnitude_words)
                else:
                    # A FREE card can never be made reusable (user request:
                    # "make all current items not able to make 0-energy items
                    # reusable"): the tile does not claim the word and the use
                    # still spends it.
                    self.assertNotIn(main.Keyword.REUSABLE,
                                     main.Keyword.of(item))
                    self.assertEqual(main.Keyword.survives(item), bool(uses))

    def test_a_tool_reads_its_verbs_then_its_fate(self):
        # Every tool's text LEADS with its verbs (a lump of Dirt has none and
        # reads "unplayable"). A FREE tool then says "consume" — a use costs the
        # run nothing and spends the tool — while one that charges energy says
        # nothing more (see Tool.states_fate). Either way "reusable" replaces the
        # fate when the item carries that modifier.
        for value in _tools():
            with self.subTest(tool=main.Tool.name(value)):
                item = main.ToolItem(value, main.Tool.PRICES.get(value, 0))
                words = main.Keyword.of(item)
                verbs = [main.Keyword.for_verb(verb)
                         for verb in main.Tool.verbs(value)]
                self.assertEqual(list(words[:len(verbs)]), verbs)
                if not verbs and main.Tool.modifies(value) is None:
                    expected = (main.Keyword.UNPLAYABLE,)
                    if not components.has_magnitude(item):
                        expected += (main.Keyword.UNSIZED,)
                    self.assertEqual(words, expected)
                    continue
                if main.Tool.states_fate(value):
                    self.assertIn(main.Keyword.CONSUME, words)
                else:
                    self.assertNotIn(main.Keyword.CONSUME, words)
                self.assertNotIn(main.Keyword.REUSABLE, words)
                main.Modifier.add(item, main.Modifier.REUSABLE, 1)
                if components.can_be_reusable(item):
                    self.assertIn(main.Keyword.REUSABLE,
                                  main.Keyword.of(item))
                    self.assertNotIn(main.Keyword.CONSUME,
                                     main.Keyword.of(item))
                else:
                    # A FREE tool can never be made reusable (user request:
                    # "make all current items not able to make 0-energy items
                    # reusable"), so it neither says the word nor survives its
                    # use.
                    self.assertNotIn(main.Keyword.REUSABLE,
                                     main.Keyword.of(item))
                    self.assertFalse(main.Keyword.survives(item))

    def test_the_unplayable_word_covers_whole_cards_too(self):
        meaning = main.Keyword.description(main.Keyword.UNPLAYABLE).lower()
        self.assertIn("cannot be used", meaning)
        self.assertIn("card", meaning)


class CardInfoBoxTests(GameTestCase):
    """One box for all three kinds: same label, same words, same extras."""

    def _rows(self, item):
        return dict(self.game._describe_item(item))

    def test_every_card_is_labelled_a_card(self):
        # "make all cards homogenous, and treat them the same way": the row that
        # names the item is the same for all three kinds, and what tells them
        # apart is the keywords below it — every one of the three says what
        # using it does, so every one has a Keywords row.
        cases = [
            (main.CardItem(main.Card.JOKER, 24), "Joker",
             "unplayable, persistent, nonnegative"),
            (main.ActionItem(main.Action.DEATH, 24), "Death",
             "consume, nonnegative"),
            (main.ToolItem(main.Tool.BRICK, 0), "Brick",
             "break, dig, consume, unsized"),
        ]
        for item, name, words in cases:
            with self.subTest(name=name):
                labels = [label for label, _ in self.game._describe_item(item)]
                self.assertEqual(labels[0], f"Card - {name}")
                self.assertIn("Keywords", labels)
                self.assertEqual(self._rows(item)["Keywords"], words)

    def test_a_whole_card_states_its_keyword_and_no_triggers_row(self):
        item = main.CardItem(main.Card.JOKER, 24)
        rows = self._rows(item)
        # A whole card wears both of its words (user request: "make all cards
        # with the unplayable keyword also have the persistent keyword").
        self.assertEqual(rows["Keywords"],
                         "unplayable, persistent, nonnegative")
        # The word's RULE is no longer a row of its own: the box lists the
        # words, and each one says its rule when the player hovers it (user
        # request: "show the description of a keyword when the player hovers
        # over that keyword in the item's info pop-up").
        self.assertNotIn("Passive", rows)
        self.assertIn("Cannot be used",
                      main.Keyword.description(main.Keyword.UNPLAYABLE))
        # The Triggers header is gone from the pop-up (user request: "remove the
        # 'triggers' header"), though Trigger.line still builds the pair.
        self.assertNotIn("Triggers", rows)
        self.assertEqual(
            main.Trigger.line(item),
            "(always -> blocks get 0.02 more per row above the Start block)")

    def test_every_whole_card_says_when_it_acts(self):
        # Nothing a card does is left to the word "card" to imply: every whole
        # card wears a (trigger -> effect) pair, its trigger taken from the
        # card's own row — start/end/break for a measured card, collision for a
        # match-group card, always for the rest — and its effect being the card's
        # own text without that timing clause. The pair is no longer shown in
        # the info box.
        for value in _whole_cards():
            with self.subTest(card=main.Card.name(value)):
                item = main.CardItem(value, main.Card.PRICES.get(value, 20))
                rows = self._rows(item)
                self.assertNotIn("Triggers", rows)
                pair = main.Trigger.line(item)
                self.assertTrue(pair.startswith("(") and pair.endswith(")"), pair)
                trigger, effect = pair[1:-1].split(" -> ", 1)
                self.assertIn(trigger, main.Trigger.NAMES.values())
                self.assertEqual(trigger, main.Trigger.name(main.Trigger.of(item)))
                self.assertTrue(effect)
        # A match-group card fires on a collision, and its pair says so.
        group_card = main.CardItem(
            main.match_group_card(main.MATCH_GROUPS[0], main.CARD_SCORERS[0]), 20)
        self.assertTrue(main.Trigger.line(group_card).startswith("(collision -> "))

    def test_an_action_states_what_using_it_costs_it(self):
        # A FREE action says "consume": using it costs nothing and spends the
        # card, which is exactly what the word tells the player (see
        # Action.states_fate).
        rows = self._rows(main.ActionItem(main.Action.DEATH, 24))
        self.assertEqual(rows["Keywords"], "consume, nonnegative")
        self.assertFalse(main.Keyword.survives(
            main.ActionItem(main.Action.DEATH, 24)))
        # A card that CHARGES energy writes no fate word: its energy says what a
        # use costs it, and the card is still spent (user request: "the ONLY
        # cards that should have this keyword are cards that were originally
        # actions, and tools that cost 0 energy").
        paid = self._rows(main.ActionItem(main.Action.EYEBALL, 28))
        self.assertEqual(paid["Keywords"], "nonnegative")
        self.assertFalse(main.Keyword.survives(
            main.ActionItem(main.Action.EYEBALL, 28)))
        # The row says WHAT S DOES and nothing more: the energy it asks for is
        # the info box's corner box (user request: "remove redundant parts of
        # the info pop-up about the item's energy or targets").
        self.assertEqual(rows["Ability - Apply"],
                         f"{main.Ability.usage(main.Ability.APPLY)}.")
        self.assertNotIn("energy", rows["Ability - Apply"])

    def test_a_tool_states_its_keywords_and_what_s_does(self):
        rows = self._rows(main.ToolItem(main.Tool.BRICK, 0))
        # A free tool is spent by its opening for nothing, so it says so; its
        # verbs lead the row.
        self.assertEqual(rows["Keywords"], "break, dig, consume, unsized")
        # ...and a tool that charges energy says only what it opens.
        self.assertEqual(
            self._rows(main.ToolItem(main.Tool.SHOVEL, 0))["Keywords"],
            "dig, unsized")
        # The redundant ENERGY header is gone: the cost is the corner box (see
        # ui.info_badges).
        self.assertNotIn("Energy", rows)
        self.assertEqual(rows["Ability - Open"],
                         f"{main.Ability.usage(main.Ability.OPEN)}.")

    def test_every_card_in_the_box_wears_a_face(self):
        # The mini face at the top of the box was a card's and an action's; a
        # tool wears one too now, so all three read the same way.
        for item in (main.CardItem(main.Card.JOKER, 24),
                     main.ActionItem(main.Action.EYEBALL, 28),
                     main.ToolItem(main.Tool.SHOVEL, 0)):
            with self.subTest(kind=item.kind):
                self.assertEqual(main.ui.info_face_height(item), 62)
        self.assertEqual(main.ui.info_face_height(main.BlockItem(
            0, 0, main.Shape.RECT, main.Effect.NONE, main.Scorer.CHIPS_ADD,
            10, 20, "Rect +Chips")), 0)

    def test_no_card_text_calls_itself_an_action(self):
        # "since the implications of calling an item an 'action' or 'tool' have
        # been removed, make their descriptions match this change": the words
        # belong to the comments that explain the code, not to the text a player
        # reads.
        for value in _actions():
            for version in (1, 2):
                with self.subTest(action=main.Action.name(value), version=version):
                    text = main.Action.description(value, version).lower()
                    self.assertNotIn("this action", text)
                    self.assertNotIn("an action", text)

    def test_the_ability_row_carries_no_cost_or_count(self):
        # What a used card spends of itself is its keyword ("consume"), the
        # energy is the corner box, and the target count is the one beside it —
        # so the row is the usage line alone.
        self.assertEqual(main.Ability.usage(main.Ability.APPLY),
                         "Use it on its target with S")
        rows = dict(self.game._describe_item(
            main.ActionItem(main.Action.DEATH, 24)))
        self.assertNotIn("Needs", rows["Ability - Apply"])
        self.assertNotIn("Costs", rows["Ability - Apply"])


class CodexHoverTests(GameTestCase):
    """The codex shows the very box the item gets in a game."""

    def setUp(self):
        super().setUp()
        self.game._unlock_entire_collection()
        self.game.collection_open = True
        self.game.collection_scroll = 0

    def _entries(self):
        return self.game._collection_entries()

    def _index_of(self, kind, value):
        return next(index for index, entry in enumerate(self._entries())
                    if entry[0] == kind and entry[1] == value)

    def _cell(self, index):
        """The screen rect of a codex cell, as the page is scrolled right now."""
        cell = main.ui.collection_entry_rect(index)
        cell.y -= self.game.collection_scroll
        return cell

    def test_the_cursor_reads_the_entry_under_it(self):
        index = self._index_of("card", main.Card.JOKER)
        cell = self._cell(index)

        entry = self.game.collection_entry_at(cell.center)

        self.assertEqual(entry[:2], ("card", main.Card.JOKER))
        self.assertTrue(entry[5], "the entry is discovered")

    def test_the_page_scrolls_the_hit_test_with_it(self):
        entries = self._entries()
        # The compact icon-only grid fits more entries on the page than the old
        # text cells did, so pick the last entry to be sure it starts below it.
        index = len(entries) - 1
        cell = main.ui.collection_entry_rect(index)
        # Before scrolling, the cell is far below the page...
        self.assertGreater(cell.top, main.SCREEN_HEIGHT)
        self.game.collection_scroll = max(0, cell.top - 200)
        scrolled = self._cell(index)
        # ...so the cursor reads it only because the page moved.
        self.assertEqual(self.game.collection_entry_at(scrolled.center)[:2],
                         entries[index][:2])
        self.game.collection_scroll = 0
        entry = self.game.collection_entry_at(scrolled.center)
        self.assertNotEqual(entry[:2] if entry else None, entries[index][:2])

    def test_the_heading_and_the_button_row_are_not_cells(self):
        top = main.ui.COLLECTION_HOVER_TOP
        bottom = main.SCREEN_HEIGHT - main.ui.COLLECTION_HOVER_BOTTOM
        for y in (4, top - 1, bottom + 1, main.SCREEN_HEIGHT - 4):
            with self.subTest(y=y):
                self.assertIsNone(self.game.collection_entry_at(
                    (main.SCREEN_WIDTH // 2, y)))

    def test_every_entry_that_is_an_item_builds_one(self):
        # A card, an action, a tool, a part, a passive, a structure and a pack
        # are all items; a match group stands for its cards; a trial is a way to
        # play a run rather than an item, so it has no box.
        kinds = {entry[0] for entry in self._entries()}
        for kind in sorted(kinds):
            with self.subTest(kind=kind):
                entry = next(e for e in self._entries() if e[0] == kind)
                item = self.game._collection_entry_item(entry)
                if kind == "trial":
                    self.assertIsNone(item)
                else:
                    self.assertIsNotNone(item, f"a {kind} entry has no item")
                    self.assertTrue(self.game._describe_item(item))

    def test_the_box_is_the_same_one_the_game_shows(self):
        # The same item, read the way the board reads it: the codex turns each
        # entry into the item it lists, so the rows (and the words) cannot
        # differ from the box the player sees in a game.
        cases = [
            ("card", main.Card.JOKER,
             main.CardItem(main.Card.JOKER, main.Card.PRICES[main.Card.JOKER])),
            ("action", main.Action.EYEBALL,
             main.ActionItem(main.Action.EYEBALL,
                             main.Action.PRICES[main.Action.EYEBALL])),
            ("tool", main.Tool.SHOVEL,
             main.ToolItem(main.Tool.SHOVEL,
                           main.Tool.PRICES[main.Tool.SHOVEL])),
            ("passive", main.Passive.CONCRETE,
             main.PassiveItem(main.Passive.CONCRETE,
                              main.Passive.PRICES[main.Passive.CONCRETE])),
            ("structure", main.Structure.PIT,
             main.StructureItem(main.Structure.PIT, 0)),
        ]
        for kind, value, in_game in cases:
            with self.subTest(kind=kind):
                entry = self._entries()[self._index_of(kind, value)]
                codex = self.game._collection_entry_item(entry)
                self.assertEqual(self.game._describe_item(codex),
                                 self.game._describe_item(in_game))
                self.assertEqual(self.game._item_name(codex),
                                 self.game._item_name(in_game))

    def test_hovering_a_cell_draws_the_box(self):
        index = self._index_of("card", main.Card.JOKER)
        cell = self._cell(index)
        self.game.collection_scroll = 0
        with (mock.patch("main.pygame.mouse.get_pos", return_value=cell.center),
              mock.patch.object(self.game, "_draw_item_info") as draw):
            self.game.draw()
        self.assertEqual(draw.call_count, 1)
        item, source, pos = draw.call_args[0]
        self.assertEqual((source, pos), ("collection", cell.center))
        self.assertEqual(getattr(item, "kind", None), "card")
        self.assertEqual(item.value, main.Card.JOKER)

    def test_a_locked_cell_draws_nothing(self):
        # An undiscovered entry has no name, no text and no item yet (see
        # _collection_entries), so the box would leak what the codex is hiding:
        # the page draws nothing for it.
        index = self._index_of("card", main.Card.JOKER)
        cell = self._cell(index)
        entry = self._entries()[index]
        self.assertTrue(entry[5], "the entry is discovered in this game")
        locked = [tuple(entry[:5]) + (False,)]
        with (mock.patch.object(self.game, "_collection_entries",
                                return_value=locked),
              mock.patch("main.pygame.mouse.get_pos",
                         return_value=cell.center),
              mock.patch.object(self.game, "_draw_item_info") as draw):
            self.game.draw()
        self.assertEqual(draw.call_count, 0)

    def test_the_codex_hint_says_what_the_page_is(self):
        entry = self._entries()[self._index_of("card", main.Card.JOKER)]
        item = self.game._collection_entry_item(entry)
        hint = self.game._action_hint(item, "collection")
        self.assertIn("Codex entry", hint)
        self.assertIn("scroll", hint)


class EveryCardThatSpendsOrOpensTests(GameTestCase):
    """The readouts beside the cards name every card the rules involve."""

    def test_the_energy_readout_names_every_card_that_spends_it(self):
        # Energy is not a tool's currency any more (the implications of the
        # noun are gone): the bar says so in words, and names the actions that
        # ask for it as well as the tools.
        spent_by = dict(self.game._energy_rows())["Spent by"]
        self.assertIn("shovel", spent_by)
        for value in main.Action.ORDER:
            if main.Action.energy(value):
                self.assertIn(main.Action.name(value), spent_by)

    def test_a_structure_has_no_opened_by_row(self):
        for value in (main.Structure.PIT, main.Structure.MIRROR):
            with self.subTest(structure=main.Structure.name(value)):
                rows = dict(self.game._describe_item(
                    main.StructureItem(value, 0)))
                self.assertNotIn("Opened by", rows)
                self.assertIn("Cost", rows)

    def test_no_info_box_mentions_actions(self):
        self.game._unlock_entire_collection()
        for entry in self.game._collection_entries():
            item = self.game._collection_entry_item(entry)
            if item is None:
                continue
            for label, text in self.game._describe_item(item):
                with self.subTest(kind=entry[0], name=entry[2], row=label):
                    self.assertIsNone(
                        re.search(r"\bactions?\b", str(label), re.IGNORECASE))
                    self.assertIsNone(
                        re.search(r"\bactions?\b", str(text), re.IGNORECASE))

    def test_the_opens_table_is_what_the_handlers_read(self):
        self.assertEqual(main.Action.opens_with(main.Action.DYNAMITE),
                         (main.Verb.DIG, main.Verb.REVEAL))
        self.assertEqual(main.Action.opens_with(main.Action.STORMCLOUD),
                         (main.Verb.BREAK, main.Verb.FIX, main.Verb.DIG,
                          main.Verb.REVEAL))
        # An action that opens nothing says so, rather than raising.
        self.assertEqual(main.Action.opens_with(main.Action.DEATH), ())
