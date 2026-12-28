"""MODIFIER PACKS: packs of grafts, the door that deals one, and the codex.

User request: "add 'modifier packs', which have modifiers in them. add a structure
that gives a modifier pack. add all modifiers, the pack, and the structure to the
collection."

A modifier pack is the pack of the MODIFIER family: its options are graft ITEMS
(see items.ModifierItem) rather than things to own, and keeping one puts it in the
inventory to be poured onto an item the player already has — the way a tool is
aimed, except that a graft is spent by the pour (see Game._apply_modifier_item).
Everything is table-driven, as everywhere else in this build:

* ``Modifier.PACKABLE`` is what a pack may deal (the gift kinds: a curse is not a
  gift, and the two TIERS are earned at a golem or an anvil, not dealt);
* ``Modifier.PRICES`` puts each graft in a price band, so ``Modifier.rarity`` is
  the same "dearer means rarer" rule every drawn item obeys, and the pack's draw
  is weighted by it (see Shop._roll_modifier_option);
* ``Modifier.APPLIES_TO`` / ``Modifier.can_apply`` say what a graft fits, and
  refuse a pour that would change nothing;
* ``Structure.RELIQUARY`` is the door (reveal it), ``Pack.MODIFIER`` is the pack.
"""

from tests.game_test_case import *

MODIFIER_ITEMS_GONE = "modifier pack and modifier items were removed"


@unittest.skipUnless(hasattr(main.Pack, "MODIFIER"), MODIFIER_ITEMS_GONE)
class ModifierCatalogueTests(GameTestCase):
    """The tables a modifier pack and its codex entry are read from."""

    def test_every_modifier_has_a_title_glyph_and_colour(self):
        # The tile, the message and the codex all need a name for a graft of any
        # kind, including the ones a pack never deals.
        for value in main.Modifier.ORDER:
            with self.subTest(modifier=main.Modifier.name(value)):
                self.assertTrue(main.Modifier.title(value))
                self.assertTrue(main.Modifier.glyph(value))
                self.assertEqual(len(main.Modifier.tile_color(value)), 3)
                self.assertIn(value, main.Modifier.PRICES)

    def test_the_dealt_grafts_are_the_kit_kinds(self):
        # The four CURSES and the two TIERS are not gifts: a pack hands over
        # state the item did not have, and a tier is paid for with an item at a
        # golem or an anvil (see Quality.combines_into).
        for curse in (main.Modifier.FORGOTTEN, main.Modifier.TEMPORARY,
                      main.Modifier.FLIPPED, main.Modifier.DISABLED):
            self.assertNotIn(curse, main.Modifier.PACKABLE)
        for tier in (main.Modifier.GOLDEN, main.Modifier.DIAMOND):
            self.assertNotIn(tier, main.Modifier.PACKABLE)
        # ...and neither are the nine states a +BUFF card pours: user request
        # "if there is no difference between the dig gift, reveal gift, fix gift,
        # break gift, chips buff, +mult buff, xmult buff, reroll buff, cash buff
        # (which are all modifiers), and the +dig, +reveal, +fix, +break, +chips,
        # +mult, +xmult, +reroll, +cash (all tools), then remove the modifiers I
        # mentioned because they are duplicates." They were the same pour, so the
        # CARD is the one way to write them (see Game._action_buff) and a pack
        # would only be dealing a second copy of the card.
        for buff in main.Modifier.BUFF_AMOUNTS:
            self.assertNotIn(buff, main.Modifier.PACKABLE)
        for verb in main.Modifier.VERB_MODIFIERS.values():
            self.assertNotIn(verb, main.Modifier.PACKABLE)
        # What is left to a pack is the KIT: the five states no card pours.
        self.assertEqual(set(main.Modifier.PACKABLE),
                         {main.Modifier.REUSABLE, main.Modifier.RETRIGGERABLE,
                          main.Modifier.V2, main.Modifier.EXHAUST,
                          main.Modifier.DISCOUNT})

    def test_a_grafts_rarity_follows_its_price(self):
        # One rarity rule, as everywhere else: the dearer the graft, the rarer.
        for value in main.Modifier.PACKABLE:
            with self.subTest(modifier=main.Modifier.name(value)):
                self.assertEqual(main.Modifier.rarity(value),
                                 main.Rarity.from_price(main.Modifier.PRICES[value]))
        self.assertEqual(main.Modifier.rarity(main.Modifier.V2),
                         main.Rarity.RARE)
        self.assertLess(main.Rarity.WEIGHTS[main.Modifier.rarity(main.Modifier.V2)],
                        main.Rarity.WEIGHTS[main.Modifier.rarity(main.Modifier.REUSABLE)])

    def test_the_pack_is_a_pack_like_every_other(self):
        # A new pack type joins every roster the rest of the game reads, so the
        # codex lists it, the counter can sell it and a Rift can hold one.
        self.assertEqual(main.Pack.name(main.Pack.MODIFIER), "Modifier Pack")
        self.assertIn(main.Pack.MODIFIER, main.Pack.ORDER)
        self.assertIn(main.Pack.MODIFIER, main.Pack.DEALABLE)
        self.assertIn(main.Pack.MODIFIER, main.Pack.RANDOM_SOURCES)
        self.assertEqual(main.Pack.rarity(main.Pack.MODIFIER), main.Rarity.RARE)
        self.assertTrue(main.Pack.description(main.Pack.MODIFIER))
        self.assertGreater(main.components.pack_base_price(main.Pack.MODIFIER), 0)

    def test_the_reliquary_is_the_packs_door(self):
        self.assertEqual(main.Structure.name(main.Structure.RELIQUARY),
                         "Reliquary")
        self.assertEqual(main.Structure.verbs(main.Structure.RELIQUARY),
                         [main.Verb.REVEAL])
        self.assertEqual(
            main.Structure.result(main.Structure.RELIQUARY, main.Verb.REVEAL),
            ("pack", main.Pack.MODIFIER))
        # ...and its own description names the pack, which is the rule every
        # pack door obeys (see test_structures).
        self.assertIn(main.Pack.name(main.Pack.MODIFIER),
                      main.Structure.description(main.Structure.RELIQUARY))
        # Every structure is offered by some level, and the last level knows all
        # of them, so its bonus slots can deal any door in the game.
        offered = {value for level in main.LEVELS
                   for value in level.authored_structures}
        self.assertIn(main.Structure.RELIQUARY, offered)
        self.assertIn(main.Structure.RELIQUARY,
                      main.LEVELS[-1].authored_structures)

    def test_a_graft_is_its_own_group(self):
        item = main.ModifierItem(main.Modifier.BUFF_CHIPS)
        self.assertEqual(item.kind, "modifier")
        self.assertEqual(main.Group.of(item), main.Group.MODIFIER)
        self.assertTrue(main.Group.description(main.Group.MODIFIER))
        self.assertEqual(main.Rarity.of_kind("modifier", main.Modifier.BUFF_CHIPS),
                         main.Modifier.rarity(main.Modifier.BUFF_CHIPS))


@unittest.skipUnless(hasattr(main.Pack, "MODIFIER"), MODIFIER_ITEMS_GONE)
class ModifierPackDrawTests(GameTestCase):
    """What a modifier pack's options are, and how often each comes up."""

    def test_a_pack_deals_graft_items_of_dealt_kinds(self):
        pack = self.game.shop._roll_pack(main.Pack.MODIFIER, main.Pack.GIGA)
        self.assertEqual(len(pack.options), main.Pack.options(main.Pack.GIGA))
        for option in pack.options:
            with self.subTest(option=getattr(option, "name", "?")):
                self.assertEqual(option.kind, "modifier")
                self.assertIn(option.value, main.Modifier.PACKABLE)
                self.assertEqual(option.name, main.Modifier.title(option.value))
                self.assertGreaterEqual(option.amount, 1)

    def test_a_pack_does_not_show_the_same_graft_twice(self):
        # A jumbo pack deals five options and a pack may hand over five grafts,
        # so a pack that repeated itself would still fit the pool: ``used`` (see
        # Shop._roll_pack) is what keeps the five options five different grafts.
        for _ in range(20):
            pack = self.game.shop._roll_pack(main.Pack.MODIFIER, main.Pack.JUMBO)
            values = [option.value for option in pack.options]
            self.assertEqual(len(values), len(set(values)))
        # A giga deals six out of five, so it repeats one — the same rule the
        # resource pack follows (four resources, six options).
        pack = self.game.shop._roll_pack(main.Pack.MODIFIER, main.Pack.GIGA)
        self.assertEqual(len(pack.options), main.Pack.options(main.Pack.GIGA))

    def test_the_draw_follows_the_grafts_tiers(self):
        # Same rule as every other pack (user requests: "make the frequency of
        # finding an item in a pack higher if it has a lower rarity"): an option
        # comes up as often as its tier's weight, and the ordinary Reusable is
        # the most common graft while the Rare Version 2 is the rarest.
        main.random.seed(20250808)
        rolls = 3000
        drawn = [self.game.shop._roll_modifier_option() for _ in range(rolls)]
        pool = list(main.Modifier.PACKABLE)
        weights = main.rolling.rarity_weights(pool, main.Modifier.rarity)
        total = sum(weights)
        for value, weight in zip(pool, weights):
            share = sum(1 for option in drawn if option.value == value) / rolls
            with self.subTest(modifier=main.Modifier.name(value)):
                self.assertAlmostEqual(share, weight / total, delta=0.03)
        counts = {value: sum(1 for option in drawn if option.value == value)
                  for value in pool}
        self.assertGreater(counts[main.Modifier.REUSABLE],
                           counts[main.Modifier.V2])

    def test_a_random_pack_can_hold_a_graft(self):
        # MODIFIER is one of the Random Pack's sources, so a Rift can hand over a
        # modifier pack's goods like anything else (see Pack.RANDOM_SOURCES).
        self.assertIn(main.Pack.MODIFIER, main.Pack.RANDOM_SOURCES)
        main.random.seed(7)
        kinds = set()
        for _ in range(200):
            option = self.game.shop._roll_pack_option(main.Pack.RANDOM, set())
            kinds.add(getattr(option, "kind", None))
        self.assertIn("modifier", kinds)


@unittest.skipUnless(hasattr(main.Pack, "MODIFIER"), MODIFIER_ITEMS_GONE)
class ModifierKitTests(GameTestCase):
    """A live game with grafts, blocks, cards and actions to pour them onto."""

    def _graft(self, modifier, amount=1):
        item = main.ModifierItem(modifier, main.Modifier.PRICES.get(modifier, 0),
                                 amount=amount)
        self.game.toolbox.add(item)
        self.game.ensure_board_cells()
        return item

    def _block_item(self):
        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.CHIPS_ADD, 10, 20, "Rect")
        self.game.toolbox.add(item)
        self.game.ensure_board_cells()
        return item

    def _action(self, value, amount=None):
        item = main.ActionItem(value, main.Action.PRICES.get(value, 0),
                              **({} if amount is None else {"amount": amount}))
        self.game._adopt_action(item)
        return item

    def _card(self):
        item = main.CardItem(main.Card.JOKER, main.Card.PRICES[main.Card.JOKER])
        self.game.cards.append(item)
        self.game._on_item_gained(item)
        return item

    def _pour(self, graft, subject):
        self.game.selection = [graft, subject]
        self.game._refresh_actor()
        return self.game._apply_modifier_item(graft)


@unittest.skipUnless(hasattr(main.Pack, "MODIFIER"), MODIFIER_ITEMS_GONE)
class ModifierKeepTests(ModifierKitTests):
    """Keeping a graft off a pack, and the codex entry it reveals."""

    def test_keeping_a_graft_puts_it_in_the_inventory(self):
        graft = main.ModifierItem(main.Modifier.BUFF_MULT,
                                  main.Modifier.PRICES[main.Modifier.BUFF_MULT])
        taken, message = self.game._receive_pack_item(graft)
        self.assertTrue(taken)
        self.assertIn(graft, self.game.toolbox.every_item())
        self.assertIn("S", message)
        self.assertTrue(collection.is_modifier_discovered(main.Modifier.BUFF_MULT))

    def test_the_first_graft_of_a_kind_is_news(self):
        self.assertFalse(collection.is_modifier_discovered(main.Modifier.BUFF_CASH))
        first = main.ModifierItem(main.Modifier.BUFF_CASH)
        second = main.ModifierItem(main.Modifier.BUFF_CASH)
        self.game._receive_pack_item(first)
        self.game._receive_pack_item(second)
        self.assertTrue(collection.is_modifier_discovered(main.Modifier.BUFF_CASH))
        # Both are owned: keeping two of a kind is two items, not one.
        self.assertIn(first, self.game.toolbox.every_item())
        self.assertIn(second, self.game.toolbox.every_item())

    def test_the_structure_hands_a_modifier_pack_over(self):
        self.game.energy = 3
        target = self._structure(main.Structure.RELIQUARY)
        self._use_tool(main.Verb.REVEAL, target)
        packs = [item for item in self.game.toolbox.items
                 if getattr(item, "kind", None) == "pack"
                 and item.pack_type == main.Pack.MODIFIER]
        self.assertEqual(len(packs), 1)
        self.assertTrue(packs[0].options)
        self.assertTrue({option.kind for option in packs[0].options}
                        <= {"modifier"})

    def _structure(self, value):
        item = main.StructureItem(value, 0)
        self.game.shop.items.append(item)
        self.game.ensure_board_cells()
        return item

    def _use_tool(self, verb, target):
        tool = main.ToolItem(main.Tool.for_verb(verb), 0)
        self.game.toolbox.add(tool)
        self.game.selection = [tool, target]
        self.game._refresh_actor()
        return self.game._apply_tool(tool)


@unittest.skipUnless(hasattr(main.Pack, "MODIFIER"), MODIFIER_ITEMS_GONE)
class ModifierPourTests(ModifierKitTests):
    """Using a graft: what it writes, and what it refuses."""

    def test_a_payoff_graft_is_written_onto_the_item(self):
        block = self._block_item()
        graft = self._graft(main.Modifier.BUFF_CHIPS)
        self.assertTrue(self._pour(graft, block))
        self.assertEqual(main.Modifier.stacks(block, main.Modifier.BUFF_CHIPS), 1)
        # A graft is spent by the pour, not put back in the deck.
        self.assertNotIn(graft, self.game.toolbox.every_item())
        self.assertIn("chips", self.game.shop_message)

    def test_the_stacks_a_gift_pours_are_its_amount(self):
        # A golem-folded graft pours two stacks at once (see _item_magnitudes).
        block = self._block_item()
        graft = self._graft(main.Modifier.BUFF_MULT, amount=2)
        self.assertTrue(self._pour(graft, block))
        self.assertEqual(main.Modifier.stacks(block, main.Modifier.BUFF_MULT), 2)
        self.assertEqual(
            main.components.buff_payoff_text(main.Modifier.BUFF_MULT, 2),
            "+8 mult at the start of every run")

    def test_a_verb_graft_teaches_the_item_to_open_doors(self):
        block = self._block_item()
        self.assertEqual(main.Verb.of(block), [])
        graft = self._graft(main.Modifier.VERB_DIG)
        self.assertTrue(self._pour(graft, block))
        self.assertEqual(main.Verb.of(block), [main.Verb.DIG])
        self.assertEqual(main.Ability.of(block), main.Ability.OPEN)

    def test_a_golem_folds_two_grafts_into_a_two_stack_one(self):
        # A graft's stacks ARE its magnitude (its amount), so the ordinary golem
        # fold applies: two Break gifts become one pouring two stacks, and the
        # fold makes it golden like anything else (see Game._combine_items).
        first = self._graft(main.Modifier.BUFF_MULT)
        second = self._graft(main.Modifier.BUFF_MULT)
        self.assertTrue(self.game._same_item(first, second))
        self.game._combine_items(first, [second])
        self.assertEqual(first.amount, 2)
        self.assertEqual(main.Quality.of(first), main.Quality.GOLDEN)
        self.assertNotIn(second, self.game.toolbox.every_item())
        block = self._block_item()
        self.assertTrue(self._pour(first, block))
        self.assertEqual(main.Modifier.stacks(block, main.Modifier.BUFF_MULT), 2)

    def test_reusable_discount_and_v2_fit_what_they_mean(self):
        # The reusable pour needs an item that CHARGES energy: a free one can
        # never be made reusable (user request: "make all current items not able
        # to make 0-energy items reusable").
        action = self._action(main.Action.EYEBALL)
        self.assertTrue(self._pour(self._graft(main.Modifier.REUSABLE), action))
        self.assertTrue(main.Keyword.survives(action))
        self.assertTrue(self._pour(self._graft(main.Modifier.DISCOUNT), action))
        self.assertEqual(main.Modifier.stacks(action, main.Modifier.DISCOUNT), 1)
        upgradeable = next(value for value in main.Action.ORDER
                           if main.Action.can_upgrade(value))
        card = self._action(upgradeable)
        self.assertTrue(self._pour(self._graft(main.Modifier.V2), card))
        self.assertEqual(card.version, 2)
        # The same pour onto a FREE card is refused, and the graft is kept.
        free = self._action(main.Action.LANTERN)
        reuse = self._graft(main.Modifier.REUSABLE)
        self.assertFalse(self._pour(reuse, free))
        self.assertIn("costs no energy", self.game.shop_message)
        self.assertIn(reuse, self.game.toolbox.every_item())

    def test_a_retrigger_graft_gives_a_block_one_more_trigger(self):
        block = self._block_item()
        self.assertEqual(block.trigger_limit, 1)
        self.assertTrue(self._pour(self._graft(main.Modifier.RETRIGGERABLE), block))
        self.assertEqual(block.trigger_limit, 2)

    def test_a_graft_that_would_change_nothing_is_refused(self):
        action = self._action(main.Action.EYEBALL)
        # A verb lands on something you AIM; a v2 lands on an action that can be
        # upgraded and is not already; a discount is a cost, so never a block.
        block = self._block_item()
        self.assertFalse(self._pour(self._graft(main.Modifier.DISCOUNT), block))
        self.assertIn("does not fit", self.game.shop_message)
        self.assertFalse(self._pour(self._graft(main.Modifier.RETRIGGERABLE),
                                    action))
        reuse = self._graft(main.Modifier.REUSABLE)
        self.assertTrue(self._pour(reuse, action))
        # ...and the second one of the same state is a no-op, so it is refused
        # rather than eaten.
        again = self._graft(main.Modifier.REUSABLE)
        self.assertFalse(self._pour(again, action))
        self.assertIn(again, self.game.toolbox.every_item())

    def test_the_golden_and_diamond_pours_climb_the_ladder(self):
        # The two TIERS are not dealt by a pack, but the table still knows what
        # pouring one does: it is the anvil's own raise (see Quality).
        block = self._block_item()
        before = block.scorer_amount
        self.assertTrue(self._pour(self._graft(main.Modifier.GOLDEN), block))
        self.assertEqual(main.Quality.of(block), main.Quality.GOLDEN)
        self.assertEqual(block.scorer_amount, before * 2)
        self.assertTrue(self._pour(self._graft(main.Modifier.DIAMOND), block))
        self.assertEqual(main.Quality.of(block), main.Quality.DIAMOND)
        self.assertEqual(block.scorer_amount, before * 4)
        # A diamond has no rung left to climb.
        self.assertFalse(self._pour(self._graft(main.Modifier.GOLDEN), block))

    def test_a_pour_needs_exactly_one_target(self):
        block = self._block_item()
        other = self._block_item()
        graft = self._graft(main.Modifier.BUFF_MULT)
        self.game.selection = [graft, block, other]
        self.game._refresh_actor()
        self.assertFalse(self.game._apply_modifier_item(graft))
        self.assertIn("needs 1", self.game.shop_message)
        self.assertIn(graft, self.game.toolbox.every_item())

    def test_the_levels_own_furniture_is_not_the_players_to_change(self):
        prop = main.Block(0, 0, shape=main.Shape.RECT, scorer=main.Scorer.CHIPS_ADD,
                          scorer_amount=10)
        prop.is_level_prop = True
        self.game.grid[(3, 3)] = prop
        graft = self._graft(main.Modifier.BUFF_CHIPS)
        self.assertFalse(self._pour(graft, prop))
        self.assertIn("your own items", self.game.shop_message)

    def test_the_ability_and_the_box_describe_a_graft(self):
        graft = self._graft(main.Modifier.BUFF_XMULT)
        self.assertEqual(main.Ability.of(graft), main.Ability.ENCHANT)
        self.assertEqual(main.Ability.handler(main.Ability.ENCHANT),
                         "_apply_modifier_item")
        self.assertEqual(main.Ability.NEEDS[main.Ability.ENCHANT], ("item", 1))
        self.assertEqual(main.components.Trigger.of(graft), main.components.Trigger.USE)
        pair = main.components.Trigger.line(graft)
        self.assertIn("xMult", pair)
        labels = [label for label, _text in self.game._describe_item_parts(graft)]
        self.assertTrue(any("Modifier" in label for label in labels))
        self.assertIn("Applies to", labels)

    def test_a_graft_is_used_with_S(self):
        block = self._block_item()
        graft = self._graft(main.Modifier.BUFF_MULT)
        self.game.selection = [graft, block]
        self.game._refresh_actor()
        self.assertTrue(self.game._use_ability())
        self.assertEqual(main.Modifier.stacks(block, main.Modifier.BUFF_MULT), 1)

    def test_a_poured_graft_pays_exactly_as_a_card_would(self):
        # The pack is the second way to the same state, not a second kind of
        # state: what a graft writes is what a +BUFF card writes, so the payoff
        # hooks read it with no idea where it came from.
        block = self._block_item()
        self.assertTrue(self._pour(self._graft(main.Modifier.BUFF_XMULT), block))
        self.game.run_xmult_pending = 1.0
        self.game._apply_item_buffs()
        self.assertAlmostEqual(self.game.run_xmult_pending, 1.25)

        card = self._card()
        self.assertTrue(self._pour(self._graft(main.Modifier.BUFF_CHIPS), card))
        self.game._base_chips = 0
        self.game._apply_item_buffs()
        self.assertEqual(self.game._base_chips,
                         main.MAGNITUDES.BUFF_CHIPS)

    def test_a_graft_poured_on_a_PLACED_block_pays(self):
        # A block standing on the board is a block BUILT from the item, so the
        # graft has to reach the item the player owns as well as the block (see
        # Game._add_item_modifier): the payoff walks the items.
        item = self._block_item()
        cell = self.game.item_cell(item)
        self.game.selection = [item]
        self.game._refresh_actor()
        self.game._place_block_at(*cell)
        block = self.game.grid[cell]

        self.assertTrue(self._pour(self._graft(main.Modifier.BUFF_MULT), block))

        self.assertEqual(main.Modifier.stacks(block, main.Modifier.BUFF_MULT), 1)
        self.assertEqual(main.Modifier.stacks(item, main.Modifier.BUFF_MULT), 1)
        self.game._base_mult = 0
        self.game._apply_item_buffs()
        self.assertEqual(self.game._base_mult, main.MAGNITUDES.BUFF_MULT)


@unittest.skipUnless(hasattr(main.Pack, "MODIFIER"), MODIFIER_ITEMS_GONE)
class ModifierCodexTests(ModifierKitTests):
    """The collection: every modifier, the pack and the structure."""

    def test_every_modifier_is_a_codex_entry(self):
        entries = [entry for entry in self.game._collection_entries()
                   if entry[0] == "modifier"]
        self.assertEqual([entry[1] for entry in entries], list(main.Modifier.CODEX))
        # Every one of them starts hidden...
        self.assertTrue(all(entry[5] is False for entry in entries))
        self.assertTrue(all(entry[2] == "???" for entry in entries))
        # ...and describes itself once it is known.
        collection.discover_modifier(main.Modifier.V2)
        entries = [entry for entry in self.game._collection_entries()
                   if entry[0] == "modifier"]
        shown = next(entry for entry in entries
                     if entry[1] == main.Modifier.V2)
        self.assertEqual(shown[2], main.Modifier.title(main.Modifier.V2))
        self.assertTrue(shown[5])

    def test_the_nine_gift_states_are_not_codex_entries(self):
        # User request: "In the collection, remove the duplicate modifiers I
        # mentioned earlier (fi/break/dig/reveal gift, chips/mult/xmult/reroll/
        # cash buff)". The nine STATES stay — the +BUFF cards write them, and an
        # item wearing one still prints it — but they are not entries of their
        # own: each would only be the card by another name.
        gifts = (main.Modifier.VERB_FIX, main.Modifier.VERB_BREAK,
                 main.Modifier.VERB_DIG, main.Modifier.VERB_REVEAL,
                 main.Modifier.BUFF_CHIPS, main.Modifier.BUFF_MULT,
                 main.Modifier.BUFF_XMULT, main.Modifier.BUFF_REROLL,
                 main.Modifier.BUFF_CASH)
        entries = [entry[1] for entry in self.game._collection_entries()
                   if entry[0] == "modifier"]
        for gift in gifts:
            with self.subTest(modifier=main.Modifier.name(gift)):
                self.assertIn(gift, main.Modifier.ORDER)   # still a state
                self.assertNotIn(gift, entries)            # not an entry
        self.assertEqual(list(main.Modifier.CODEX),
                         [value for value in main.Modifier.ORDER
                          if value not in gifts])
        # ...and the entries left are the ones a pack deals plus the two tiers,
        # the token and the four curses.
        self.assertEqual(len(entries), len(main.Modifier.ORDER) - 9)

    def test_the_pack_and_the_door_are_codex_entries(self):
        packs = [entry for entry in self.game._collection_entries()
                 if entry[0] == "pack"]
        self.assertIn(main.Pack.MODIFIER, [entry[1] for entry in packs])
        doors = [entry for entry in self.game._collection_entries()
                 if entry[0] == "structure"]
        self.assertIn(main.Structure.RELIQUARY, [entry[1] for entry in doors])

    def test_a_modifier_entry_describes_the_modifier(self):
        entry = ("modifier", main.Modifier.REUSABLE,
                 main.Modifier.title(main.Modifier.REUSABLE),
                 main.Modifier.description(main.Modifier.REUSABLE), True, True)
        item = self.game._collection_entry_item(entry)
        self.assertEqual(item.kind, "modifier")
        self.assertEqual(item.value, main.Modifier.REUSABLE)
        self.assertTrue(self.game._describe_item(item))

    def test_every_codex_entry_draws(self):
        # A new kind must reach ui.draw_collection_icon and draw_shop_item, not
        # only the tables: an entry the drawer does not know is a blank tile.
        surface = pygame.Surface((48, 48))
        for value in main.Modifier.ORDER:
            with self.subTest(modifier=main.Modifier.name(value)):
                rect = surface.get_rect()
                main.ui.draw_collection_icon(self.game, "modifier", value, rect)
                main.ui.draw_shop_item(surface, main.ModifierItem(value), rect)


@unittest.skipUnless(hasattr(main.Pack, "MODIFIER"), MODIFIER_ITEMS_GONE)
class ModifierSaveTests(ModifierKitTests):
    """A graft rides through a save like every other item."""

    def test_a_kept_graft_survives_a_save(self):
        graft = self._graft(main.Modifier.BUFF_REROLL, amount=2)
        data = save_system._serialize_item(graft)
        restored = save_system._deserialize_item_kind(data)
        self.assertEqual(restored.kind, "modifier")
        self.assertEqual(restored.value, main.Modifier.BUFF_REROLL)
        self.assertEqual(restored.amount, 2)
        self.assertEqual(restored.name, graft.name)
