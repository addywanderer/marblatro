"""The item vocabulary: single words that mean something specific.

User request: "add terminology for items. just include a single word that means
something more specific. 'break', 'fix', 'dig', and 'reveal' are all part of
this group. 'consume' means destroy this item after use. 'unplayable' means that
an item cannot be used (it is a passive item)."

`components.Keyword` is that vocabulary, and an item's keywords are derived from
its own tables (see Keyword.of), so a word never has to be typed twice. These
tests pin the words themselves and the items the request added alongside them:
the passive Concrete, and the one-shot tools' text.
"""

from tests.game_test_case import *


class KeywordTests(GameTestCase):
    """The vocabulary itself."""

    def test_every_keyword_is_one_word_with_a_meaning(self):
        for keyword in main.Keyword.ORDER:
            with self.subTest(keyword=main.Keyword.name(keyword)):
                name = main.Keyword.name(keyword)
                # "just include a single word": no spaces, no punctuation.
                self.assertTrue(name)
                self.assertNotIn(" ", name)
                self.assertTrue(name.isalpha())
                self.assertEqual(name, name.lower())
                self.assertTrue(main.Keyword.description(keyword))

    def test_the_four_verbs_are_in_the_vocabulary(self):
        names = {main.Keyword.name(keyword) for keyword in main.Keyword.ORDER}
        self.assertLessEqual({"dig", "reveal", "fix", "break"}, names)
        for verb in main.Verb.ORDER:
            with self.subTest(verb=main.Verb.name(verb)):
                keyword = main.Keyword.for_verb(verb)
                self.assertEqual(main.Keyword.name(keyword),
                                 main.Verb.name(verb))

    def test_consume_and_unplayable_mean_what_the_request_says(self):
        self.assertEqual(main.Keyword.name(main.Keyword.CONSUME), "consume")
        # The word says what USING it costs: any item carrying it is destroyed,
        # whatever kind of item it is.
        description = main.Keyword.description(main.Keyword.CONSUME).lower()
        self.assertIn("leaves your hand", description)
        self.assertIn("destroyed", description)
        self.assertNotIn("thrown away", description)
        self.assertEqual(main.Keyword.name(main.Keyword.UNPLAYABLE),
                         "unplayable")
        self.assertIn("cannot be used",
                      main.Keyword.description(main.Keyword.UNPLAYABLE).lower())
        for keyword in main.Keyword.ORDER:
            self.assertIn(keyword, main.Keyword.NAMES)
            self.assertIn(keyword, main.Keyword.DESCRIPTIONS)

    def test_the_words_read_as_one_line(self):
        self.assertEqual(
            main.Keyword.text((main.Keyword.BREAK, main.Keyword.DIG,
                               main.Keyword.CONSUME)),
            "break, dig, consume")
        self.assertEqual(
            main.Keyword.text((main.Keyword.REVEAL, main.Keyword.CONSUME,
                               main.Keyword.DRAW), {main.Keyword.DRAW: 1}),
            "reveal, consume, draw 1")
        self.assertEqual(main.Keyword.text(()), "")


class ImmobileAndUniqueTests(GameTestCase):
    """The two words about an item's PLACE in the world.

    User requests: "add a keyword, 'immobile': cannot be moved by the player.
    add a keyword, 'unique': the player can only obtain one copy of this item.
    Give the start block both keywords. ... give the finish block the 'unique'
    keyword. give all props the 'immobile' keyword."
    """

    def test_the_words_are_in_the_vocabulary(self):
        for word in (main.Keyword.IMMOBILE, main.Keyword.UNIQUE):
            with self.subTest(word=main.Keyword.name(word)):
                self.assertTrue(main.Keyword.name(word))
                self.assertTrue(main.Keyword.description(word))
                self.assertIn(word, main.Keyword.ORDER)
        self.assertEqual(main.Keyword.name(main.Keyword.IMMOBILE), "immobile")
        self.assertEqual(main.Keyword.name(main.Keyword.UNIQUE), "unique")
        self.assertIn("cannot be moved",
                      main.Keyword.description(main.Keyword.IMMOBILE).lower())
        self.assertIn("one copy",
                      main.Keyword.description(main.Keyword.UNIQUE).lower())

    def test_the_start_block_wears_both_words(self):
        start = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.START, 0, 10, "Start Block",
                               effects=[])
        self.assertTrue(main.Keyword.immobile(start))
        self.assertTrue(main.Keyword.unique(start))
        self.assertEqual(
            main.Keyword.of(start),
            (main.Keyword.PERSISTENT, main.Keyword.IMMOBILE,
             main.Keyword.UNIQUE))
        # ...and the block it builds says the same thing on the board.
        block = main.Block(0, 0, scorer=main.Scorer.START)
        self.assertEqual(main.Keyword.line(block),
                         "persistent, immobile, unique")
        self.assertEqual(main.Keyword.unique_key(block), main.Scorer.START)

    def test_the_finish_block_is_unique_but_movable(self):
        finish = main.Block(0, 0, scorer=main.Scorer.FINISH)
        self.assertTrue(main.Keyword.unique(finish))
        self.assertFalse(main.Keyword.immobile(finish))
        self.assertEqual(main.Keyword.of(finish),
                         (main.Keyword.PERSISTENT, main.Keyword.UNIQUE))

    def test_every_prop_is_immobile(self):
        prop = main.Block(1, 1, shape=main.Shape.RECT)
        self.assertFalse(main.Keyword.immobile(prop))
        prop.is_level_prop = True
        self.assertTrue(main.Keyword.immobile(prop))
        self.assertIn(main.Keyword.IMMOBILE, main.Keyword.of(prop))
        self.assertFalse(main.Keyword.unique(prop))

    def test_a_role_scorer_component_is_unique_too(self):
        # The role taken apart is the same unique thing: it can be assembled
        # into a second Start block (see Game._role_blocks_owned).
        component = main.Component.scorer_component(main.Scorer.FINISH)
        self.assertTrue(main.Keyword.unique(component))
        self.assertEqual(main.Keyword.unique_key(component), main.Scorer.FINISH)
        ordinary = main.Component.scorer_component(main.Scorer.CHIPS_ADD)
        self.assertFalse(main.Keyword.unique(ordinary))

    def test_the_start_block_cannot_be_moved(self):
        g = self.game
        g.unlocked_cells |= {(0, 0), (1, 1)}
        start = main.Block(0, 0, scorer=main.Scorer.START)
        g.grid[(0, 0)] = start
        g._select_placed_block(start)

        self.assertFalse(g._place_block_at(1, 1))
        self.assertIn("immobile", g.shop_message)
        self.assertIs(g.grid.get((0, 0)), start)

    def test_the_start_item_cannot_be_moved(self):
        g = self.game
        item = next(item for item in g.toolbox.every_item()
                    if getattr(item, "scorer", None) == main.Scorer.START)
        cell = next(c for c in sorted(g.unlocked_cells) if g.item_at_cell(c) is None)
        self.assertFalse(g._move_item_to(item, *cell))

    def test_a_unique_role_cannot_be_bought_twice(self):
        g = self.game
        g.cash = 10000
        offer = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.START, 0, 10, "Start Block",
                               effects=[])
        g.shop.items.append(offer)
        g.set_item_cell(offer, g._first_free_cell())

        g._buy_shop_item(offer)

        self.assertIn("unique", g.shop_message)
        self.assertFalse(g.owns_item(offer))
        self.assertIn(offer, g.shop.items)      # the offer stays on the shelf

    def test_a_unique_role_cannot_be_kept_from_a_pack(self):
        g = self.game
        option = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                                main.Scorer.FINISH, 0, 10, "Finish Block",
                                effects=[])
        taken, message = g._receive_pack_item(option)

        self.assertFalse(taken)
        self.assertIn("unique", message)
        self.assertNotIn(option, g.toolbox.items)

    def test_a_unique_role_cannot_be_recognized(self):
        g = self.game
        g.cash = 10000
        start = main.Block(0, 0, scorer=main.Scorer.START)
        action = main.ActionItem(main.Action.RECOGNITION,
                                 main.Action.PRICES[main.Action.RECOGNITION])
        self.assertFalse(g._action_recognition(action, start))
        self.assertIn("unique", g.shop_message)


class ItemKeywordTests(GameTestCase):
    """An item's keywords come from its tables, never from its text."""

    def _tool(self, value):
        return main.ToolItem(value, main.Tool.PRICES[value])

    def test_a_tools_keywords_are_its_rules(self):
        # A tool's text leads with its verbs, then the word for its fate: a FREE
        # tool is spent by its opening (user request: "the ONLY cards that should
        # have this keyword are cards that were originally actions, and tools that
        # cost 0 energy"), so it says "consume" — and one carrying the Reusable
        # modifier says "reusable" instead. A tool that charges energy buys its
        # opening and writes no fate word at all.
        self.assertEqual(main.Keyword.line(self._tool(main.Tool.SHOVEL)),
                         "dig, unsized")
        self.assertFalse(main.Keyword.survives(self._tool(main.Tool.SHOVEL)))
        self.assertEqual(main.Keyword.line(self._tool(main.Tool.VODKA)),
                         "unsized")
        self.assertEqual(main.Keyword.line(self._tool(main.Tool.BRICK)),
                         "break, dig, consume, unsized")
        self.assertFalse(main.Keyword.survives(self._tool(main.Tool.BRICK)))
        self.assertEqual(main.Keyword.line(self._tool(main.Tool.GLOWSTICK)),
                         "reveal, consume, unsized")
        self.assertEqual(main.Keyword.line(self._tool(main.Tool.MATCH)),
                         "reveal, draw 1, unsized")
        reusable = self._tool(main.Tool.SHOVEL)
        main.Modifier.add(reusable, main.Modifier.REUSABLE, 1)
        self.assertEqual(main.Keyword.line(reusable),
                         "dig, reusable, unsized")
        self.assertTrue(main.Keyword.survives(reusable))

    def test_a_passive_item_is_unplayable(self):
        concrete = main.PassiveItem(main.Passive.CONCRETE,
                                    main.Passive.PRICES[main.Passive.CONCRETE])
        self.assertEqual(main.Keyword.line(concrete), "unplayable")
        # "it is a passive item": it has no ability at all, so S does nothing.
        self.assertIsNone(main.Ability.of(concrete))

    def test_a_structure_reads_its_verbs_and_its_fate(self):
        # A structure is the player's item while its level lasts: the verbs that
        # open it, then the two words that are true of it — "persistent" (a roll
        # re-deals the hand, not the level) and "temporary" (the level boundary
        # destroys it). User request: "make structures also a kind of item that
        # the player owns as part of their deck, but with the keywords
        # 'persistent', and 'temporary': destroyed after moving on to the next
        # level."
        for structure in main.Structure.ORDER:
            with self.subTest(structure=main.Structure.name(structure)):
                self.assertEqual(
                    main.Keyword.of(main.StructureItem(structure, 0)),
                    tuple(main.Keyword.for_verb(verb)
                          for verb in main.Structure.verbs(structure))
                    + (main.Keyword.PERSISTENT, main.Keyword.TEMPORARY,
                       main.Keyword.SPECIAL))

    def test_a_block_and_a_card_are_both_persistent(self):
        # User request: "add a keyword, 'persistent': not discarded after each
        # roll. give all blocks this keyword, because that is how they behave."
        # A block carries that one word whatever else it does (a buff can teach
        # it a verb, see _action_buff), and a CARD carries its own words: a whole
        # card is unplayable because it pays on its own — and PERSISTENT as well
        # now (user request: "make all cards with the unplayable keyword also
        # have the persistent keyword"), so a roll leaves it standing — while a
        # free action is spent by its use.
        self.assertEqual(main.Keyword.of(main.Block(0, 0)),
                         (main.Keyword.PERSISTENT, main.Keyword.UNSIZED))
        self.assertEqual(main.Keyword.line(main.Block(0, 0)),
                         "persistent, unsized")
        self.assertEqual(main.Keyword.of(None), ())
        self.assertEqual(main.Keyword.of(main.CardItem(main.Card.JOKER, 24)),
                         (main.Keyword.UNPLAYABLE, main.Keyword.PERSISTENT,
                          main.Keyword.NONNEGATIVE))
        self.assertEqual(
            main.Keyword.of(main.ActionItem(main.Action.DEATH,
                                            main.Action.PRICES[main.Action.DEATH])),
            (main.Keyword.CONSUME, main.Keyword.NONNEGATIVE))
        # A card that charges energy says nothing about its fate (see
        # Action.states_fate), though its magnitude still makes it nonnegative.
        self.assertEqual(
            main.Keyword.of(main.ActionItem(main.Action.EYEBALL,
                                            main.Action.PRICES[main.Action.EYEBALL])),
            (main.Keyword.NONNEGATIVE,))

    def test_the_sidebar_prints_the_keywords(self):
        brick = self._tool(main.Tool.BRICK)
        rows = dict(self.game._describe_item(brick))
        # A brick costs nothing, so using it spends it, and the word says so
        # (user request: "for all cards that cost 0 energy should have this
        # keyword").
        self.assertEqual(rows["Keywords"], "break, dig, consume, unsized")
        # The numbers live in the info box's corner boxes, not in the rows (user
        # request: "remove redundant parts of the info pop-up about the item's
        # energy or targets"): there is no ENERGY header.
        self.assertNotIn("Energy", rows)
        self.assertEqual(rows["Ability - Open"],
                         f"{main.Ability.usage(main.Ability.OPEN)}.")
        self.assertEqual(dict(main.ui.info_badges(self.game, brick))["energy"],
                         "0")


class UnsizedAndSpecialKeywordTests(GameTestCase):
    """The two words about an item's lack of a magnitude."""

    def test_the_words_are_in_the_vocabulary(self):
        for word, name in ((main.Keyword.UNSIZED, "unsized"),
                           (main.Keyword.SPECIAL, "special")):
            with self.subTest(name=name):
                self.assertEqual(main.Keyword.name(word), name)
                self.assertIn(word, main.Keyword.ORDER)
                self.assertIn(word, main.Keyword.NAMES)
                self.assertIn(word, main.Keyword.DESCRIPTIONS)

    def test_unsized_items_cannot_be_modified(self):
        shape = main.Component.shape_component(main.Shape.PIPE)
        card = main.CardItem(main.Card.ANCHOR, main.Card.PRICES[main.Card.ANCHOR])
        shovel = main.ToolItem(main.Tool.SHOVEL, main.Tool.PRICES[main.Tool.SHOVEL])
        block = main.Block(0, 0)
        for item in (shape, card, shovel, block):
            with self.subTest(item=type(item).__name__):
                self.assertTrue(main.Keyword.unsized(item))
                self.assertIn(main.Keyword.UNSIZED, main.Keyword.of(item))
                self.assertNotIn(main.Keyword.SPECIAL, main.Keyword.of(item))
                self.assertFalse(main.components.can_take_quality_or_curse(item))

    def test_items_with_a_magnitude_get_neither_word(self):
        for item in (main.CardItem(main.Card.JOKER, 24),
                     main.ActionItem(main.Action.DEATH, 24),
                     main.ToolItem(main.Tool.CHISEL, 24)):
            with self.subTest(item=type(item).__name__):
                self.assertTrue(main.components.has_magnitude(item))
                self.assertNotIn(main.Keyword.UNSIZED, main.Keyword.of(item))
                self.assertNotIn(main.Keyword.SPECIAL, main.Keyword.of(item))

    def test_special_items_get_the_special_word(self):
        items = [
            main.ActionItem(main.Action.LACQUER, 24),
            main.ActionItem(main.Action.TOAD_JUICE, 24),
            main.ActionItem(main.Action.CLEANSWEEP, 24),
            main.ActionItem(main.Action.DEEPSEEK, 24),
            main.ActionItem(main.Action.PLUS_BREAK,
                            main.Action.PRICES[main.Action.PLUS_BREAK]),
            main.ActionItem(main.Action.PLUS_FIX,
                            main.Action.PRICES[main.Action.PLUS_FIX]),
            main.ActionItem(main.Action.PLUS_DIG,
                            main.Action.PRICES[main.Action.PLUS_DIG]),
            main.ActionItem(main.Action.PLUS_REVEAL,
                            main.Action.PRICES[main.Action.PLUS_REVEAL]),
            main.ItemPack(main.Pack.CARD, main.Pack.NORMAL, [], 10),
            main.StructureItem(main.Structure.PIT, 0),
        ]
        for item in items:
            with self.subTest(item=type(item).__name__,
                              value=getattr(item, "value", None)):
                self.assertIn(main.Keyword.SPECIAL, main.Keyword.of(item))
                self.assertNotIn(main.Keyword.UNSIZED, main.Keyword.of(item))

    def test_payoff_plus_tools_are_not_special(self):
        for value in (main.Action.PLUS_CHIPS, main.Action.PLUS_MULT,
                      main.Action.PLUS_XMULT, main.Action.PLUS_REROLL,
                      main.Action.PLUS_CASH):
            with self.subTest(action=main.Action.name(value)):
                item = main.ActionItem(value, main.Action.PRICES[value])
                self.assertFalse(main.Keyword.special(item))
                self.assertNotIn(main.Keyword.SPECIAL, main.Keyword.of(item))

    def test_the_info_box_prints_both_words(self):
        shape = main.Component.shape_component(main.Shape.PIPE)
        self.assertEqual(dict(self.game._describe_item(shape))["Keywords"],
                         "unsized")
        pack = main.ItemPack(main.Pack.CARD, main.Pack.NORMAL, [], 10)
        self.assertEqual(dict(self.game._describe_item(pack))["Keywords"],
                         "special")
        deepseek = main.ActionItem(main.Action.DEEPSEEK, 24)
        self.assertEqual(dict(self.game._describe_item(deepseek))["Keywords"],
                         "consume, special, nonnegative")
        dig = main.ActionItem(main.Action.PLUS_DIG,
                              main.Action.PRICES[main.Action.PLUS_DIG])
        self.assertEqual(dict(self.game._describe_item(dig))["Keywords"],
                         "consume, special, nonnegative")

    def test_every_special_item_explains_its_modifier_rule(self):
        items = [
            main.ActionItem(main.Action.LACQUER, 24),
            main.ActionItem(main.Action.TOAD_JUICE, 24),
            main.ActionItem(main.Action.CLEANSWEEP, 24),
            main.ActionItem(main.Action.DEEPSEEK, 24),
            main.ActionItem(main.Action.PLUS_BREAK,
                            main.Action.PRICES[main.Action.PLUS_BREAK]),
            main.ActionItem(main.Action.PLUS_FIX,
                            main.Action.PRICES[main.Action.PLUS_FIX]),
            main.ActionItem(main.Action.PLUS_DIG,
                            main.Action.PRICES[main.Action.PLUS_DIG]),
            main.ActionItem(main.Action.PLUS_REVEAL,
                            main.Action.PRICES[main.Action.PLUS_REVEAL]),
            main.ItemPack(main.Pack.CARD, main.Pack.NORMAL, [], 10),
            main.StructureItem(main.Structure.PIT, 0),
        ]
        for item in items:
            with self.subTest(item=type(item).__name__,
                              value=getattr(item, "value", None)):
                rows = dict(self.game._describe_item(item))
                rule = rows["Special"]
                for word in ("Golden", "Diamond", "Negative"):
                    self.assertIn(word, rule)
        free_use = dict(self.game._describe_item(
            main.ActionItem(main.Action.PLUS_DIG,
                            main.Action.PRICES[main.Action.PLUS_DIG])))["Special"]
        self.assertIn("free use", free_use)
        pack_rule = dict(self.game._describe_item(
            main.ItemPack(main.Pack.CARD, main.Pack.NORMAL, [], 10)))["Special"]
        self.assertIn("option", pack_rule)
        structure_rule = dict(self.game._describe_item(
            main.StructureItem(main.Structure.PIT, 0)))["Special"]
        self.assertIn("reward", structure_rule)


class NonnegativeKeywordTests(GameTestCase):
    """The word for items whose magnitudes double when they are negative."""

    def test_the_word_is_in_the_vocabulary(self):
        self.assertEqual(main.Keyword.name(main.Keyword.NONNEGATIVE),
                         "nonnegative")
        self.assertIn(main.Keyword.NONNEGATIVE, main.Keyword.ORDER)
        self.assertIn(main.Keyword.NONNEGATIVE, main.Keyword.NAMES)
        self.assertIn(main.Keyword.NONNEGATIVE, main.Keyword.DESCRIPTIONS)
        description = main.Keyword.description(
            main.Keyword.NONNEGATIVE).lower()
        self.assertIn("multiplied by 2", description)
        self.assertIn("instead of -6", description)
        order = main.Keyword.ORDER
        self.assertLess(order.index(main.Keyword.POSITIVE),
                        order.index(main.Keyword.NONNEGATIVE))
        self.assertLess(order.index(main.Keyword.NONNEGATIVE),
                        order.index(main.Keyword.ADVENTUROUS))

    def test_unsigned_magnitudes_wear_the_word(self):
        items = [
            main.CardItem(main.Card.JOKER,
                          main.Card.PRICES.get(main.Card.JOKER, 20)),
            main.CardItem(main.Card.WATCH,
                          main.Card.PRICES.get(main.Card.WATCH, 20)),
            main.ActionItem(main.Action.DEEPSEEK, 24),
            main.ToolItem(main.Tool.CHISEL,
                          main.Tool.PRICES.get(main.Tool.CHISEL, 0)),
            main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                           main.Scorer.PARTS, 1, 20, "Parts"),
            main.Component.effect_component(main.Effect.BOUNCY,
                                            magnitude=200),
        ]
        for item in items:
            with self.subTest(kind=getattr(item, "kind", None)):
                self.assertTrue(main.Keyword.nonnegative(item))
                self.assertIn(main.Keyword.NONNEGATIVE, main.Keyword.of(item))
                self.assertIn("nonnegative", main.Keyword.line(item))

    def test_signed_and_mixed_magnitudes_do_not(self):
        items = [
            main.CardItem(main.Card.BOUNTY,
                          main.Card.PRICES.get(main.Card.BOUNTY, 20)),
            main.CardItem(main.Card.ESSENCE,
                          main.Card.PRICES.get(main.Card.ESSENCE, 20)),
            main.PassiveItem(main.Passive.CONCRETE,
                             main.Passive.PRICES.get(main.Passive.CONCRETE,
                                                     0)),
            main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                           main.Scorer.LUCKY, 0, 20, "Lucky"),
            main.Component.scorer_component(main.Scorer.CHIPS_ADD, 30),
            main.Component.shape_component(main.Shape.PIPE),
        ]
        for item in items:
            with self.subTest(kind=getattr(item, "kind", None)):
                self.assertFalse(main.Keyword.nonnegative(item))
                self.assertNotIn(main.Keyword.NONNEGATIVE,
                                 main.Keyword.of(item))
                self.assertNotIn("nonnegative", main.Keyword.line(item))

    def test_the_negative_modifier_doubles_a_nonnegative_item(self):
        chisel = main.ToolItem(main.Tool.CHISEL,
                               main.Tool.PRICES.get(main.Tool.CHISEL, 0))
        slot = main.components.item_magnitude_slots(chisel)[0]
        before = main.components.item_magnitude(chisel, slot.key)
        main.negate_item_magnitudes(chisel)
        after = main.components.item_magnitude(chisel, slot.key)
        self.assertEqual(
            after,
            main.components.scale_magnitude(
                before, main.NEGATIVE_DOUBLE_FACTOR))
        # An inverse nonnegative magnitude (Watch) is divided by the same 2
        # instead of being flipped to a negative number.
        watch = main.CardItem(main.Card.WATCH,
                              main.Card.PRICES.get(main.Card.WATCH, 20))
        slot = main.components.item_magnitude_slots(watch)[0]
        before = main.components.item_magnitude(watch, slot.key)
        main.negate_item_magnitudes(watch)
        after = main.components.item_magnitude(watch, slot.key)
        self.assertAlmostEqual(after, before / main.NEGATIVE_DOUBLE_FACTOR)


class AdventurousKeywordTests(GameTestCase):
    """The word for items only obtainable in Adventure mode."""

    def test_the_word_is_in_the_vocabulary(self):
        self.assertEqual(main.Keyword.name(main.Keyword.ADVENTUROUS),
                         "adventurous")
        self.assertIn(main.Keyword.ADVENTUROUS, main.Keyword.ORDER)
        self.assertIn(main.Keyword.ADVENTUROUS, main.Keyword.NAMES)
        self.assertIn(main.Keyword.ADVENTUROUS, main.Keyword.DESCRIPTIONS)
        description = main.Keyword.description(
            main.Keyword.ADVENTUROUS).lower()
        self.assertIn("adventure", description)
        self.assertIn("endless", description)

    def test_the_fight_cards_wear_the_word(self):
        for value in (main.Card.BOUNTY, main.Card.BLUNT_INSTRUMENT,
                      main.Card.ANCHOR):
            with self.subTest(card=main.Card.name(value)):
                item = main.CardItem(value, main.Card.PRICES[value])
                self.assertTrue(main.Card.adventurous(value))
                self.assertTrue(main.Keyword.adventurous(item))
                self.assertIn(main.Keyword.ADVENTUROUS,
                              main.Keyword.of(item))
                self.assertIn("adventurous", main.Keyword.line(item))
        joker = main.CardItem(main.Card.JOKER, main.Card.PRICES[main.Card.JOKER])
        self.assertFalse(main.Keyword.adventurous(joker))
        self.assertNotIn(main.Keyword.ADVENTUROUS, main.Keyword.of(joker))

    def test_other_kinds_and_the_info_box_read_the_same_word(self):
        self.assertFalse(main.Keyword.adventurous(None))
        self.assertFalse(main.Keyword.adventurous(
            main.ToolItem(main.Tool.SHOVEL, main.Tool.PRICES[main.Tool.SHOVEL])))
        bounty = main.CardItem(main.Card.BOUNTY,
                               main.Card.PRICES[main.Card.BOUNTY])
        self.assertEqual(
            dict(self.game._describe_item(bounty))["Keywords"],
            "unplayable, persistent, adventurous")
        self.assertIn("adventurous",
                      dict(self.game._describe_item(
                          main.CardItem(main.Card.ANCHOR,
                                        main.Card.PRICES[main.Card.ANCHOR])))
                      ["Keywords"])


class ConcreteTests(GameTestCase):
    """The passive item: +30 chips at the start of every run, and unplayable."""

    def _own(self, count=1):
        items = []
        for _ in range(count):
            item = main.PassiveItem(main.Passive.CONCRETE,
                                    main.Passive.PRICES[main.Passive.CONCRETE])
            self.game.toolbox.add(item)
            items.append(item)
        return items

    def test_it_pays_its_magnitude_at_the_start_of_the_run(self):
        self._own(1)
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)

        self.assertTrue(self.game.reset_run(False))

        self.assertEqual(self.game._base_chips,
                         main.RUN_BASE_CHIPS + main.MAGNITUDES.CONCRETE_CHIPS)
        self.assertEqual(self.game.score_chips, self.game._base_chips)

    def test_two_of_them_pay_twice(self):
        self._own(2)
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)

        self.assertTrue(self.game.reset_run(False))

        self.assertEqual(self.game._base_chips,
                         main.RUN_BASE_CHIPS
                         + 2 * main.MAGNITUDES.CONCRETE_CHIPS)

    def test_it_carries_an_amount_like_every_other_item(self):
        # EVERY item has an amount (a magnitude): Concrete's is the chips it
        # adds, 30, which is what a golem folds and what the sidebar reads.
        item = main.PassiveItem(main.Passive.CONCRETE,
                                main.Passive.PRICES[main.Passive.CONCRETE])
        self.assertEqual(item.amount, main.MAGNITUDES.CONCRETE_CHIPS)
        self.assertEqual(main.Passive.amount(main.Passive.CONCRETE),
                         main.MAGNITUDES.CONCRETE_CHIPS)

    def test_the_run_pays_the_amount_the_item_carries(self):
        self.game.toolbox.add(main.PassiveItem(
            main.Passive.CONCRETE, main.Passive.PRICES[main.Passive.CONCRETE],
            amount=main.MAGNITUDES.CONCRETE_CHIPS * 2))
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)

        self.assertTrue(self.game.reset_run(False))

        self.assertEqual(self.game._base_chips,
                         main.RUN_BASE_CHIPS
                         + 2 * main.MAGNITUDES.CONCRETE_CHIPS)

    def test_its_description_states_the_magnitude(self):
        text = main.Passive.description(main.Passive.CONCRETE)
        self.assertIn(str(main.MAGNITUDES.CONCRETE_CHIPS), text)
        self.assertIn("cannot be used", text)
        # A combined one reads out the amount it actually carries.
        self.assertIn("60", main.Passive.description(main.Passive.CONCRETE,
                                                     amount=60))

    def test_pressing_s_does_nothing(self):
        item = self._own(1)[0]
        self.game.ensure_board_cells()
        self._click(self._item_pos(item))
        chips = self.game._base_chips

        self._press(main.pygame.K_s)

        self.assertEqual(self.game._base_chips, chips)
        self.assertTrue(self.game.owns_item(item))


class ToolPackTests(GameTestCase):
    """Where the actions, one-shot tools and passives are found."""

    def test_a_tool_pack_deals_actions_tools_and_passives(self):
        self.assertEqual(main.Pack.name(main.Pack.TOOL), "Tool Pack")
        # The pack deals every action, every tool that is not starting kit, and
        # the passives, so nothing in the game is out of reach.
        self.assertEqual(
            sorted(main.tool_pack_options()),
            sorted([("action", value) for value in main.Action.ORDER]
                   + [("tool", value) for value in main.Tool.PACK_ORDER]
                   + [("passive", value) for value in main.Passive.ORDER]))
        kinds = {kind for kind, _value in main.tool_pack_options()}
        self.assertIn("action", kinds)
        self.assertIn("tool", kinds)

        pack = self.game.shop._roll_pack(main.Pack.TOOL, main.Pack.NORMAL)

        self.assertEqual(pack.pack_type, main.Pack.TOOL)
        self.assertGreaterEqual(len(pack.options), 1)
        for option in pack.options:
            self.assertIn(option.kind, ("action", "tool", "passive"))
            self.assertGreater(option.price, 0)

    def test_a_tool_pack_can_roll_actions_and_tools(self):
        random.seed(12)
        kinds = set()
        for _ in range(40):
            pack = self.game.shop._roll_pack(main.Pack.TOOL, main.Pack.GIGA)
            kinds |= {option.kind for option in pack.options}
        self.assertIn("action", kinds)
        self.assertIn("tool", kinds)

    def test_a_kept_option_joins_the_inventory(self):
        pack = self.game.shop._roll_pack(main.Pack.TOOL, main.Pack.GIGA)
        self.game.shop.items = [pack]
        self.game.ensure_board_cells()
        option = pack.options[0]

        self.game._receive_pack_item(option)

        self.assertTrue(self.game.owns_item(option))
        if option.kind == "action":
            self.assertIn(option, self.game.actions)
        else:
            self.assertIn(option, self.game.toolbox.items)
