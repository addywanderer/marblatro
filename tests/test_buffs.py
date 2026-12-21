"""The six "+BUFF" cards: 0 energy, one target, and the target keeps the gift.

User request: "add a bunch of new cards that cost 0 energy and require 1 target,
which gives the target certain buffs. Ex '+mult': gives target block or card
'run start -> +4 mult'. '+chips': gives target block or card 'run start -> +30
chips'. Add one buff for each keyword break, fix, dig, reveal."

Two of them graft a START-OF-RUN PAYOFF (Modifier.BUFF_CHIPS / BUFF_MULT, paid
by Game._apply_item_buffs) and four teach a VERB — and a verb really is a verb:
the item that learns one can be aimed at a structure and open it, whatever kind
of item it is, a block included (see Verb.of / Ability.of / Game._apply_tool).
Both halves are MODIFIERS, so a buff saves with the item and shows in its box.
"""

from tests.game_test_case import *  # noqa: F401,F403

BUFF_CARDS = (main.Action.PLUS_CHIPS, main.Action.PLUS_MULT,
              main.Action.PLUS_BREAK, main.Action.PLUS_FIX,
              main.Action.PLUS_DIG, main.Action.PLUS_REVEAL)


class BuffCase(GameTestCase):
    """A live game with the cards and the pieces they buff to hand."""

    def _buff(self, value, amount=None):
        item = main.ActionItem(value, main.Action.PRICES[value],
                               **({} if amount is None else {"amount": amount}))
        self.game._adopt_action(item)
        return item

    def _block_item(self, name="Rect"):
        """A loose block of the player's, standing on the board."""
        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.CHIPS_ADD, 10, 20, name)
        self.game.toolbox.add(item)
        self.game.ensure_board_cells()
        return item

    def _placed_block(self, item):
        """The Block standing on the board for ``item`` (see _place_block_at)."""
        cell = self.game.item_cell(item)
        self.game.selection = [item]
        self.game._refresh_actor()
        self.game._place_block_at(*cell)
        return next(block for block in self.game.grid.values()
                    if getattr(block, "source_item", None) is item)

    def _card(self, value=None):
        value = main.Card.JOKER if value is None else value
        item = main.CardItem(value, main.Card.PRICES.get(value, 24))
        self.game.cards.append(item)
        self.game._on_item_gained(item)
        return item

    def _structure(self, value=None):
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


class BuffCatalogueTests(BuffCase):
    """The family: one row per card, and the two figures it grafts."""

    def test_every_card_is_four_nothing_energy_and_one_target(self):
        for value in BUFF_CARDS:
            with self.subTest(card=main.Action.name(value)):
                self.assertIn(value, main.Action.ORDER)
                self.assertIn(value, main.Action.GLYPHS)
                self.assertIn(value, main.Action.COLORS)
                self.assertTrue(main.Action.comment(value))
                self.assertGreater(main.Action.PRICES[value], 0)
                # User request: "cost 0 energy and require 1 target".
                self.assertEqual(main.Action.energy(value), 0)
                self.assertTrue(main.Action.needs_target(value))
                self.assertFalse(main.Action.optional_target(value))
                # A free action is the one that says "consume" (see
                # Action.states_fate).
                self.assertTrue(main.Action.states_fate(value))

    def test_the_names_and_comments_are_the_ones_asked_for(self):
        self.assertEqual(main.Action.name(main.Action.PLUS_CHIPS), "+Chips")
        self.assertEqual(main.Action.name(main.Action.PLUS_MULT), "+Mult")
        self.assertEqual(main.Action.name(main.Action.PLUS_BREAK), "+Break")
        self.assertEqual(main.Action.name(main.Action.PLUS_FIX), "+Fix")
        self.assertEqual(main.Action.name(main.Action.PLUS_DIG), "+Dig")
        self.assertEqual(main.Action.name(main.Action.PLUS_REVEAL), "+Reveal")

    def test_they_are_common_by_their_own_price(self):
        for value in BUFF_CARDS:
            with self.subTest(card=main.Action.name(value)):
                tier = main.Rarity.of_kind("action", value)
                self.assertEqual(tier, main.Rarity.COMMON)
                self.assertEqual(tier,
                                 main.Rarity.from_price(main.Action.PRICES[value]))

    def test_each_one_pours_its_own_buff(self):
        self.assertEqual(main.Action.BUFFS[main.Action.PLUS_CHIPS],
                         main.Modifier.BUFF_CHIPS)
        self.assertEqual(main.Action.BUFFS[main.Action.PLUS_MULT],
                         main.Modifier.BUFF_MULT)
        self.assertEqual(main.Action.BUFFS[main.Action.PLUS_BREAK],
                         main.Modifier.VERB_BREAK)
        self.assertEqual(main.Action.BUFFS[main.Action.PLUS_FIX],
                         main.Modifier.VERB_FIX)
        self.assertEqual(main.Action.BUFFS[main.Action.PLUS_DIG],
                         main.Modifier.VERB_DIG)
        self.assertEqual(main.Action.BUFFS[main.Action.PLUS_REVEAL],
                         main.Modifier.VERB_REVEAL)

    def test_the_two_payoffs_are_the_figures_asked_for(self):
        # User request: "+4 mult" and "+30 chips".
        self.assertEqual(main.MAGNITUDES.BUFF_CHIPS, 30)
        self.assertEqual(main.MAGNITUDES.BUFF_MULT, 4)
        self.assertIn("+30 chips", main.Action.description(main.Action.PLUS_CHIPS, 1))
        self.assertIn("+4 mult", main.Action.description(main.Action.PLUS_MULT, 1))
        for value, verb in ((main.Action.PLUS_BREAK, "BREAK"),
                            (main.Action.PLUS_FIX, "FIX"),
                            (main.Action.PLUS_DIG, "DIG"),
                            (main.Action.PLUS_REVEAL, "REVEAL")):
            with self.subTest(card=main.Action.name(value)):
                self.assertIn(verb, main.Action.description(value, 1))

    def test_the_magnitude_is_the_stacks_it_pours(self):
        self.assertEqual(main.MAGNITUDES.BUFF_STACKS, 1)
        for value in BUFF_CARDS:
            with self.subTest(card=main.Action.name(value)):
                self.assertEqual(main.Action.MAGNITUDE[value],
                                 main.MAGNITUDES.BUFF_STACKS)
                self.assertTrue(main.Action.can_upgrade(value))
                text = main.Action.upgrade_text(value, 1)
                # The upgrade pours one more of whatever it pours.
                wanted = ("2 stack" if value in (main.Action.PLUS_CHIPS,
                                                main.Action.PLUS_MULT)
                          else "2 verb")
                self.assertIn(wanted, text)

    def test_every_line_fits_the_codex_box(self):
        for value in BUFF_CARDS:
            with self.subTest(card=main.Action.name(value)):
                line = main.Action.description(value, 1)
                lines = self.game._wrap_text(line, self.game.tiny_font,
                                             main.ui.COLLECTION_DESC_WIDTH)
                self.assertLessEqual(len(lines), main.ui.COLLECTION_DESC_LINES,
                                     "\n".join(lines))

    def test_each_one_draws_its_own_icon_art(self):
        for value in BUFF_CARDS:
            with self.subTest(card=main.Action.name(value)):
                art = main.ui._build_action_art(value)
                self.assertEqual(art.get_size(), (main.GRID_SIZE, main.GRID_SIZE))
                self.assertTrue(art.get_bounding_rect().width)


class BuffDedupTests(BuffCase):
    """The card is the ONE way to write the nine gifts it pours.

    User request: "if there is no difference between the dig gift, reveal gift,
    fix gift, break gift, chips buff, +mult buff, xmult buff, reroll buff, cash
    buff (which are all modifiers), and the +dig, +reveal, +fix, +break, +chips,
    +mult, +xmult, +reroll, +cash (all tools), then remove the modifiers I
    mentioned because they are duplicates." A graft and a card poured the same
    modifier, the same stacks, for no energy, and both were spent by the use, so
    the nine graft ITEMS are gone (see Modifier.PACKABLE): the state stays, and
    the card that pours it is what puts it on the item.
    """

    def test_every_card_pours_a_kind_no_pack_deals(self):
        for value, buff in main.Action.BUFFS.items():
            with self.subTest(card=main.Action.name(value)):
                self.assertNotIn(buff, main.Modifier.PACKABLE)
                block = self._block_item()
                card = self._buff(value)
                self.assertTrue(self._use(card, block))
                self.assertEqual(main.Modifier.stacks(block, buff), 1)
                self.assertFalse(self.game.owns_item(card), "the card was kept")

    def test_the_gift_is_a_state_and_not_a_codex_entry(self):
        # User request: "In the collection, remove the duplicate modifiers I
        # mentioned earlier (fi/break/dig/reveal gift, chips/mult/xmult/reroll/
        # cash buff)". The gift is still written on the item — the card is the
        # one way to write it — but pouring it reveals nothing in the codex,
        # because those nine are no longer entries of their own (see
        # Modifier.CODEX).
        block = self._block_item()
        self.assertTrue(self._use(self._buff(main.Action.PLUS_CHIPS), block))
        self.assertEqual(main.Modifier.stacks(block, main.Modifier.BUFF_CHIPS), 1)
        self.assertNotIn(main.Modifier.BUFF_CHIPS, main.Modifier.CODEX)
        self.assertFalse(collection.is_modifier_discovered(main.Modifier.BUFF_CHIPS))


class BuffPayoffTests(BuffCase):
    """+Chips and +Mult: the item pays at the start of every run."""

    def test_chips_on_a_block(self):
        card = self._buff(main.Action.PLUS_CHIPS)
        block = self._block_item()

        self.assertTrue(self._use(card, block))

        self.assertEqual(main.Modifier.stacks(block, main.Modifier.BUFF_CHIPS), 1)
        self.assertFalse(self.game.owns_item(card), "the card was kept")
        self.game.score_chips = 0
        self.game._apply_item_buffs()
        self.assertEqual(self.game.score_chips, main.MAGNITUDES.BUFF_CHIPS)

    def test_mult_on_a_whole_card(self):
        # "gives target block or card": a whole card can take a payoff too.
        card = self._buff(main.Action.PLUS_MULT)
        joker = self._card()

        self.assertTrue(self._use(card, joker))

        self.game.score_mult = 1
        self.game._apply_item_buffs()
        self.assertEqual(self.game.score_mult, 1 + main.MAGNITUDES.BUFF_MULT)

    def test_two_stacks_pay_twice(self):
        # A golem-folded (or upgraded) card pours two stacks (see
        # MAGNITUDES.BUFF_STACKS).
        card = self._buff(main.Action.PLUS_CHIPS, amount=2)
        block = self._block_item()

        self.assertTrue(self._use(card, block))

        self.assertEqual(main.Modifier.stacks(block, main.Modifier.BUFF_CHIPS), 2)
        self.game.score_chips = 0
        self.game._apply_item_buffs()
        self.assertEqual(self.game.score_chips, 2 * main.MAGNITUDES.BUFF_CHIPS)

    def test_the_buff_pays_a_run_it_is_in_the_deck_for(self):
        # It is paid at the start of EVERY run, and it does not have to be in
        # the hand: the deck is the player's collection (see owned_items).
        card = self._buff(main.Action.PLUS_CHIPS)
        block = self._block_item()
        self.assertTrue(self._use(card, block))
        self.game._to_deck(block)
        self.assertIsNone(self.game.item_cell(block), "the block is still out")
        # (A run needs a START block to release from — see reset_run.)
        self.game.grid[(0, 0)] = main.Block(0, 0, scorer=main.Scorer.START)

        self.assertTrue(self.game.reset_run(False))

        self.assertEqual(self.game._base_chips,
                         main.RUN_BASE_CHIPS + main.MAGNITUDES.BUFF_CHIPS)

    def test_a_buffed_tool_pays_too(self):
        card = self._buff(main.Action.PLUS_CHIPS)
        tool = next(item for item in self.game.hand_items()
                    if getattr(item, "kind", None) == "tool")

        self.assertTrue(self._use(card, tool))

        self.game.score_chips = 0
        self.game._apply_item_buffs()
        self.assertEqual(self.game.score_chips, main.MAGNITUDES.BUFF_CHIPS)


class BuffedPlacedBlockTests(BuffCase):
    """A payoff grafted onto a block that is STANDING on the board.

    User report: "the action '+mult' don't work. I tried using it on a pipe
    splitter +mult block and it had no effect of that block when used on it." A
    placed block is a block BUILT from the item, so the graft was landing on the
    block alone while the payoff walks the items the player OWNS (see
    Game._apply_item_buffs / _buff_carriers) — the card was spent for nothing.
    """

    def test_mult_on_a_placed_block_pays_at_the_start_of_the_run(self):
        card = self._buff(main.Action.PLUS_MULT)
        block_item = self._block_item()
        block = self._placed_block(block_item)

        self.assertTrue(self._use(card, block))

        # The gift is on the block AND on the item it was built from — one
        # existence, so the tile wears it and the payoff can read it.
        self.assertEqual(main.Modifier.stacks(block, main.Modifier.BUFF_MULT), 1)
        self.assertEqual(main.Modifier.stacks(block_item,
                                             main.Modifier.BUFF_MULT), 1)
        self.game.score_mult = 1
        self.game._apply_item_buffs()
        self.assertEqual(self.game.score_mult, 1 + main.MAGNITUDES.BUFF_MULT)

    def test_a_real_level_start_banks_it(self):
        card = self._buff(main.Action.PLUS_MULT)
        block = self._placed_block(self._block_item())
        self.assertTrue(self._use(card, block))
        # A Start block three rows BELOW the placed block, so the block stands
        # above it — wherever the hand was seated (the seating is centred on the
        # Start block, so the block's row is not a fixed one — see
        # Game._free_board_cell).
        start_cell = (block.x, block.y + 3)
        self.game.grid[start_cell] = main.Block(*start_cell,
                                                scorer=main.Scorer.START)
        self.game.marbles_owned = [main.MarbleType.VANILLA]
        self.game.hole_marble = None
        self.game.sync_marble_column()

        self.assertTrue(self.game.start_roll())

        # The graft is a magnitude, so it is paid at the block's HEIGHT: the
        # block stands above the Start block this test laid down, and every row
        # above it is worth HEIGHT_MAGNITUDE_MULTIPLIER more (see
        # Game.height_factor).
        factor = self.game.height_factor(block)
        self.assertGreater(factor, 1.0)
        self.assertAlmostEqual(self.game._base_mult,
                               main.RUN_BASE_MULT
                               + main.MAGNITUDES.BUFF_MULT * factor)

    def test_a_placed_block_pays_once_not_twice(self):
        # The block and its item both carry the graft, so a payoff that simply
        # walked the board AND the items would pay double (see _buff_carriers).
        card = self._buff(main.Action.PLUS_CHIPS)
        block = self._placed_block(self._block_item())
        self.assertTrue(self._use(card, block))

        self.game.score_chips = 0
        self.game._apply_item_buffs()

        self.assertEqual(self.game.score_chips, main.MAGNITUDES.BUFF_CHIPS)

    def test_two_grafts_on_one_placed_block_pay_both(self):
        block = self._placed_block(self._block_item())
        self.assertTrue(self._use(self._buff(main.Action.PLUS_MULT), block))
        self.assertTrue(self._use(self._buff(main.Action.PLUS_MULT), block))

        self.game.score_mult = 0
        self.game._apply_item_buffs()

        self.assertEqual(self.game.score_mult, 2 * main.MAGNITUDES.BUFF_MULT)

    def test_a_block_with_no_item_of_its_own_pays_for_itself(self):
        # A block an EFFECT put down — a Mime's copy — has no inventory item
        # behind it (see _release_block_item), so the block IS the existence the
        # graft is written on and the one that pays it (see _buff_carriers).
        block = main.Block(5, 5, shape=main.Shape.RECT,
                           scorer=main.Scorer.CHIPS_ADD, scorer_amount=10)
        self.game.grid[(5, 5)] = block
        self.assertIsNone(getattr(block, "source_item", None))

        self.assertTrue(self._use(self._buff(main.Action.PLUS_CHIPS), block))

        self.game.score_chips = 0
        self.game._apply_item_buffs()
        self.assertEqual(self.game.score_chips, main.MAGNITUDES.BUFF_CHIPS)

    def test_a_buffed_item_carries_its_gift_onto_the_block_it_builds(self):
        # The other direction: buff the item in hand, then build it. The block
        # that stands for it wears the same marks, so a verb it learned really
        # opens a door and the gift shows on the tile (see Modifier.BLOCK_TRANSFER).
        item = self._block_item()
        self.assertTrue(self._use(self._buff(main.Action.PLUS_BREAK), item))
        self.assertTrue(self._use(self._buff(main.Action.PLUS_MULT), item))

        block = self._placed_block(item)

        self.assertEqual(main.Verb.of(block), [main.Verb.BREAK])
        self.assertEqual(main.Modifier.stacks(block, main.Modifier.BUFF_MULT), 1)
        self.game.score_mult = 0
        self.game._apply_item_buffs()
        self.assertEqual(self.game.score_mult, main.MAGNITUDES.BUFF_MULT)

    def test_only_board_marks_ride_onto_the_block(self):
        # A block cannot be forgotten or flipped, so the item's own states stay
        # the item's (see Modifier.BLOCK_TRANSFER).
        item = self._block_item()
        main.Modifier.add(item, main.Modifier.FORGOTTEN, 2)

        block = self._placed_block(item)

        self.assertEqual(main.Modifier.stacks(item, main.Modifier.FORGOTTEN), 2)
        self.assertEqual(main.Modifier.stacks(block, main.Modifier.FORGOTTEN), 0)


class BuffVerbTests(BuffCase):
    """The four verbs: the target really opens a door with it."""

    def test_a_block_learns_break_and_opens_a_mirror(self):
        # User request: a verb buff on ANY item, "blocks included: a buffed
        # block also becomes aimable at structures and opens them".
        card = self._buff(main.Action.PLUS_BREAK)
        block_item = self._block_item()
        block = self._placed_block(block_item)

        self.assertTrue(self._use(card, block))

        self.assertEqual(main.Verb.of(block), [main.Verb.BREAK])
        # The verb it learned, then the word every block wears (user request:
        # "give all blocks this keyword, because that is how they behave").
        self.assertEqual(main.Keyword.line(block), "break, persistent")
        self.assertEqual(main.Ability.of(block), main.Ability.OPEN)
        mirror = self._structure(main.Structure.MIRROR)
        self.game.energy = 2
        self.game.selection = [block, mirror]
        self.game._refresh_actor()

        self.assertTrue(self.game._use_ability())

        self.assertIn("broken", self.game.shop_message)
        self.assertIsNone(self.game.item_cell(mirror))
        # A block is not a tool: it stays standing, and stays the player's.
        self.assertIs(self.game.grid.get((block.x, block.y)), block)
        self.assertTrue(self.game.owns_item(block_item))
        self.assertEqual(self.game.energy, 2, "a buffed block costs no energy")

    def test_a_tool_learns_a_verb_it_did_not_have(self):
        card = self._buff(main.Action.PLUS_DIG)
        hammer = main.ToolItem(main.Tool.HAMMER)
        self.game.toolbox.add(hammer)
        self.game.ensure_board_cells()
        self.assertEqual([main.Verb.name(verb) for verb in main.Verb.of(hammer)],
                         ["break"])

        self.assertTrue(self._use(card, hammer))

        self.assertEqual([main.Verb.name(verb) for verb in main.Verb.of(hammer)],
                         ["break", "dig"])
        self.assertIn("dig", main.Keyword.line(hammer))
        # ...and it really digs a pit now.
        pit = self._structure(main.Structure.PIT)
        self.game.energy = 2
        self.game.selection = [hammer, pit]
        self.game._refresh_actor()
        self.assertTrue(self.game._apply_tool())
        self.assertIn("dug", self.game.shop_message)

    def test_an_action_learns_a_verb_and_still_works_bare(self):
        card = self._buff(main.Action.PLUS_DIG)
        lantern = main.ActionItem(main.Action.LANTERN, 26)
        self.game._adopt_action(lantern)

        self.assertTrue(self._use(card, lantern))

        self.assertEqual(main.Verb.of(lantern), [main.Verb.DIG])
        pit = self._structure(main.Structure.PIT)
        self.assertTrue(self.game.is_action_target(pit, lantern),
                        "a verb-carrying card can be aimed at a door")
        self.assertEqual(main.ui.info_target_count(self.game, lantern), "0-1")
        self.assertTrue(self._use(lantern, pit))
        self.assertIn("dug the pit", self.game.shop_message)
        self.assertIsNone(self.game.item_cell(pit))

    def test_a_multicard_can_eat_a_buffed_verb(self):
        # The other half of the same state: .VERB_* is what a buff pours and what
        # a Multicard steals, so one can take the other's gift (see _take_verb).
        card = self._buff(main.Action.PLUS_BREAK)
        block_item = self._block_item()
        self.assertTrue(self._use(card, block_item))
        self.assertEqual(main.Verb.of(block_item), [main.Verb.BREAK])

        mugger = main.ActionItem(main.Action.MULTICARD, 45)
        self.game._adopt_action(mugger)
        self.game.energy = 3
        with mock.patch("random.random", return_value=0.0):
            self.assertTrue(self._use(mugger, block_item))

        self.assertEqual(main.Verb.of(block_item), [])
        self.assertEqual(main.Modifier.verbs(mugger), [main.Verb.BREAK])

    def test_a_buffed_block_is_not_a_tool_at_the_golem(self):
        card = self._buff(main.Action.PLUS_BREAK)
        block_item = self._block_item()
        block = self._placed_block(block_item)
        self.assertTrue(self._use(card, block))
        golem = self._structure(main.Structure.GOLEM)
        self.game.selection = [block, golem]
        self.game._refresh_actor()

        self.game._use_ability()

        self.assertIn("needs a tool and two items", self.game.shop_message)
        self.assertIsNotNone(self.game.item_cell(golem))


class BuffTargetTests(BuffCase):
    """What a buff can and cannot be poured onto."""

    def test_a_whole_card_takes_a_payoff_but_not_a_verb(self):
        joker = self._card()
        chips = self._buff(main.Action.PLUS_CHIPS)
        self.assertTrue(self._use(chips, joker))

        break_card = self._buff(main.Action.PLUS_BREAK)
        self.assertFalse(self._use(break_card, joker))

        self.assertIn("never used", self.game.shop_message)
        self.assertTrue(self.game.owns_item(break_card))
        self.assertEqual(main.Verb.of(joker), [])

    def test_a_structure_is_a_target_like_any_other_item(self):
        # User request: "treat structures as if the player owns them, with no
        # exceptions. The player should be able to discard structures, destroy
        # structures, and sell structures." A +buff card takes ANY of the
        # player's items, and a door is one of them now.
        card = self._buff(main.Action.PLUS_CHIPS)
        pit = self._structure(main.Structure.PIT)

        self.assertTrue(self.game.is_action_target(pit, card))

    def test_a_part_is_refused(self):
        card = self._buff(main.Action.PLUS_CHIPS)
        part = main.Component.shape_component(main.Shape.PIPE)
        self.game.toolbox.add(part)
        self.game._on_item_gained(part)

        self.assertFalse(self._use(card, part))

        self.assertTrue(self.game.owns_item(card))

    def test_an_action_is_a_target_for_these_cards(self):
        # Teaching a CARD a verb is half of what the family is for, so an action
        # is a target here — the one place an action ever is one besides the
        # Lacquer and the DeepSeek.
        card = self._buff(main.Action.PLUS_BREAK)
        other = main.ActionItem(main.Action.LANTERN, 26)
        self.game._adopt_action(other)

        self.assertTrue(self.game.is_action_target(other, card))
        self.assertTrue(self._use(card, other))
        self.assertEqual(main.Verb.of(other), [main.Verb.BREAK])

    def test_every_buff_rides_through_a_save(self):
        block_item = self._block_item()
        chips = self._buff(main.Action.PLUS_CHIPS)
        break_card = self._buff(main.Action.PLUS_BREAK)
        self.assertTrue(self._use(chips, block_item))
        self.assertTrue(self._use(break_card, block_item))

        fresh = main.Game()
        save_system._load_save_data(fresh, save_system._save_data(self.game), 1)

        buffed = [item for item in fresh.toolbox.items
                  if getattr(item, "kind", None) == "block"
                  and main.Modifier.stacks(item, main.Modifier.BUFF_CHIPS)]
        self.assertEqual(len(buffed), 1)
        self.assertEqual(main.Verb.of(buffed[0]), [main.Verb.BREAK])
        self.assertEqual(main.Modifier.stacks(buffed[0], main.Modifier.BUFF_CHIPS), 1)
