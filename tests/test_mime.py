"""The MIME effect: draws a block on the collision, a tool on the use.

User request: "add an item, 'Mime': on collision, draw a block. on use, draw a
tool (0 targets, 1 energy)." It is a BLOCK — the only thing a marble can collide
with — so it pays twice, once for each trigger an item can have: the marble
hitting it draws a block out of the deck (see Game._mime_draw_block) and pressing
S draws a tool for one energy (see Game._use_mime, and components.Ability's
ENERGY, the only energy a block ever asks for).
"""

from tests.game_test_case import *  # noqa: F401,F403


class MimeCatalogueTests(GameTestCase):
    """The effect itself: its catalogue row, its tier and the pair it prints."""

    def test_mime_data_lives_in_components(self):
        self.assertIn(main.Effect.MIME, main.Effect.ORDER)
        self.assertIn(main.Effect.MIME, main.Effect.REAL_ORDER)
        self.assertEqual(main.Effect.name(main.Effect.MIME), "Mime")
        text = main.effect_description(main.Effect.MIME)
        self.assertIn("draw a block", text)
        self.assertIn("draw a tool", text)
        self.assertGreater(
            main.COMPONENT_PRICES[(main.Component.EFFECT, main.Effect.MIME)], 0)
        # It is on/off: there is no magnitude to roll.
        self.assertNotIn(main.Effect.MIME, main.Effect.MAGNITUDE)

    def test_it_was_appended_to_the_effect_order(self):
        # Effects are appended, never inserted: an effect's id is its index in
        # ORDER, so an insert would renumber every saved effect and collection
        # entry (see test_new_effects_were_appended_to_the_effect_order). Mime
        # was the batch's last, and Yeetus came after it (see
        # test_yeetus.py), so it is the second-to-last of the appended run.
        self.assertEqual(main.Effect.ORDER[-2], main.Effect.MIME)
        self.assertEqual(main.Effect.REAL_ORDER[-2], main.Effect.MIME)

    def test_it_is_worth_more_than_a_one_trick_effect(self):
        # Mime does two things (a block on the collision, a tool on the use), so
        # it is dearer than Wasteful's single build-phase trick, and its price
        # puts it a tier above (see Rarity.BANDS).
        self.assertGreater(
            main.COMPONENT_PRICES[(main.Component.EFFECT, main.Effect.MIME)],
            main.COMPONENT_PRICES[(main.Component.EFFECT,
                                   main.Effect.WASTEFUL)])
        self.assertEqual(main.Rarity.of_kind(main.Component.EFFECT,
                                             main.Effect.MIME),
                         main.Rarity.RARE)

    def test_a_mime_block_has_a_match_group_of_its_own(self):
        # Every real effect is a collision group, so the cards that fire when
        # the marble hits a Mime block exist without any extra table (see MATCH
        # GROUPS).
        group = main.match_group_for_effect(main.Effect.MIME)
        self.assertEqual(group, ("effect", (main.Effect.MIME,)))
        block = main.Block(0, 0, effects=[main.Effect.MIME])
        self.assertTrue(components.match_group_matches_block(group, block))

    def test_the_pair_says_what_it_copies(self):
        # "(collision -> mime)" would tell the player nothing, so the effect half
        # is the verb (see components._EFFECT_PAIR_PHRASES).
        block = self._mime_block()
        self.assertEqual(main.Trigger.of(block), main.Trigger.COLLISION)
        self.assertEqual(main.Trigger.line(block), "(collision -> draws a block)")
        loose = main.Component.effect_component(main.Effect.MIME)
        self.assertEqual(main.Trigger.line(loose), "(collision -> draws a block)")

    def test_the_ability_is_one_row_of_the_ability_table(self):
        self.assertIn(main.Ability.DRAW_TOOL, main.Ability.ORDER)
        self.assertEqual(main.Ability.name(main.Ability.DRAW_TOOL), "Draw")
        # Its use needs nothing beside it, and it is the only ability that
        # prices a use its item's kind would never charge for.
        self.assertEqual(main.Ability.NEEDS[main.Ability.DRAW_TOOL],
                         ("nothing", 0))
        self.assertEqual(main.Ability.energy(main.Ability.DRAW_TOOL), 1)
        self.assertEqual(main.Ability.handler(main.Ability.DRAW_TOOL),
                         "_use_mime")
        self.assertTrue(callable(getattr(self.game, "_use_mime")))

    # --- the items these tests use ---------------------------------------

    def _mime_block(self, scorer=main.Scorer.NONE, amount=0):
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.MIME,
                               scorer, amount, 42, "Mime Rect")
        self.game.toolbox.add(block)
        self.game.ensure_board_cells()
        return block

    def test_a_block_wearing_it_is_a_mime_block(self):
        block = self._mime_block()
        self.assertTrue(self.game.is_mime(block))
        self.assertFalse(self.game.is_mime(
            main.BlockItem(0, 0, main.Shape.RECT, main.Effect.BOUNCY,
                           main.Scorer.CHIPS_ADD, 0, 30, "Bouncy Rect")))
        self.assertFalse(self.game.is_mime(
            main.Component.effect_component(main.Effect.MIME)))

    def test_its_ability_comes_from_the_effect(self):
        self.assertEqual(main.Ability.of(self._mime_block()),
                         main.Ability.DRAW_TOOL)
        # A loose effect part is not a block yet, so it has no ability at all.
        self.assertIsNone(main.Ability.of(
            main.Component.effect_component(main.Effect.MIME)))


class MimeInfoBoxTests(GameTestCase):
    """The box says both halves: the corner boxes and the ability row."""

    def _mime_block(self):
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.MIME,
                               main.Scorer.NONE, 0, 42, "Mime Rect")
        self.game.toolbox.add(block)
        self.game.ensure_board_cells()
        return block

    def test_the_corner_boxes_are_zero_targets_and_one_energy(self):
        # User request: "on use, draw a tool (0 targets, 1 energy)."
        block = self._mime_block()
        self.assertEqual(main.ui.info_badges(self.game, block),
                         [("targets", "0"), ("energy", "1")])

    def test_the_ability_row_says_how_to_use_it(self):
        block = self._mime_block()
        rows = dict(self.game._describe_item(block))
        self.assertEqual(rows["Ability - Draw"],
                         f"{main.Ability.usage(main.Ability.DRAW_TOOL)}.")
        # User request: "When a block with the 'mime' effect is used to draw a
        # tool, discard that block" — so the row and the effect text both say it.
        self.assertIn("discards the block", rows["Ability - Draw"])
        self.assertIn("discarded",
                      main.effect_description(main.Effect.MIME))
        self.assertIn("discarded",
                      next(text for label, text in self.game._describe_item(block)
                           if label.startswith("Effect")))

    def test_the_hint_says_what_s_does_and_what_it_costs(self):
        block = self._mime_block()
        hint = self.game._action_hint(block, "board")
        self.assertIn("S", hint)
        self.assertIn("tool", hint)
        self.assertIn(f"({main.Ability.energy(main.Ability.DRAW_TOOL)} energy)",
                      hint)
        # The use spends the block, and the hint says so (user request: "When a
        # block with the 'mime' effect is used to draw a tool, discard that
        # block").
        self.assertIn("discard this block", hint)
        # It is still a block: the pick-up and disassemble hints stay.
        self.assertIn("pick the block up", hint)


class MimeCollisionTests(GameTestCase):
    """The marble hitting it: draw a BLOCK out of the deck."""

    def _mime_block(self, scorer=main.Scorer.NONE, amount=0, triggers=1):
        block = main.Block(3, 3, shape=main.Shape.RECT,
                           effects=[main.Effect.MIME], scorer=scorer,
                           scorer_amount=amount, trigger_limit=triggers)
        self.game.grid[(3, 3)] = block
        return block

    def _block_in_deck(self, count=1):
        made = []
        for _ in range(count):
            item = main.BlockItem(0, 0, main.Shape.SLOPE, main.Effect.NONE,
                                  main.Scorer.CHIPS_ADD, 10, 20, "Slope")
            self.game.toolbox.add(item)
            self.game._to_deck(item)
            made.append(item)
        return made

    def test_a_collision_draws_a_block_out_of_the_deck(self):
        mime = self._mime_block()
        block, = self._block_in_deck()
        self.assertIsNone(self.game.item_cell(block))

        self._touch_block(mime)

        # The block left the deck and stands on a square of its own ...
        self.assertIsNotNone(self.game.item_cell(block))
        self.assertNotIn(block, self.game.deck_items())
        # ...and the collision is spent, so the draw happened once.
        self.assertEqual(mime.triggers_left, 0)
        self.assertIn("Mime drew", self.game.shop_message)

    def test_one_block_per_trigger(self):
        mime = self._mime_block()
        first, second = self._block_in_deck(2)

        self._touch_block(mime)
        self._touch_block(mime)

        # The second touch finds no trigger left: one collision, one copy.
        self.assertTrue(self.game.item_cell(first) is not None
                        or self.game.item_cell(second) is not None)
        drawn = [item for item in (first, second)
                 if self.game.item_cell(item) is not None]
        self.assertEqual(len(drawn), 1)

    def test_a_raised_trigger_limit_draws_again(self):
        mime = self._mime_block(triggers=2)
        first, second = self._block_in_deck(2)

        self._touch_block(mime)
        self._touch_block(mime)

        self.assertEqual(mime.triggers_left, 0)
        self.assertIsNotNone(self.game.item_cell(first))
        self.assertIsNotNone(self.game.item_cell(second))

    def test_a_scorer_on_the_block_still_pays_as_well(self):
        # The draw is a payoff like the score is: a Mime block that also scores
        # does both on the same trigger.
        mime = self._mime_block(main.Scorer.CHIPS_ADD, 30)
        block, = self._block_in_deck()
        self.game.score_chips = 0

        self._touch_block(mime)

        self.assertGreater(self.game.score_chips, 0)
        self.assertIsNotNone(self.game.item_cell(block))

    def test_an_empty_deck_spends_the_trigger_anyway(self):
        mime = self._mime_block()
        self.assertEqual(self.game.deck_blocks(), [])

        self._touch_block(mime)

        # The collision is what pays: with no block to deal the trigger is still
        # spent, exactly as it is for a block with no scorer.
        self.assertEqual(mime.triggers_left, 0)

    def test_it_never_draws_a_tool_or_a_card(self):
        mime = self._mime_block()
        tool = main.ToolItem(main.Tool.SHOVEL)
        self.game.toolbox.add(tool)
        self.game._to_deck(tool)
        card = main.CardItem(main.Card.JOKER, main.Card.PRICES[main.Card.JOKER])
        self.game.cards.append(card)
        self.game._to_deck(card)
        self.assertEqual(self.game.deck_blocks(), [])

        self._touch_block(mime)

        # A Mime copies a BLOCK: the tool and the card wait in the deck.
        self.assertIsNone(self.game.item_cell(tool))
        self.assertIsNone(self.game.item_cell(card))


class MimeUseTests(GameTestCase):
    """Pressing S on it: draw a TOOL out of the deck, for one energy."""

    def setUp(self):
        super().setUp()
        self.game.energy = main.MAX_ENERGY

    def _mime_block(self):
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.MIME,
                               main.Scorer.NONE, 0, 42, "Mime Rect")
        self.game.toolbox.add(block)
        self.game.ensure_board_cells()
        return block

    def _tool_in_deck(self, tool=main.Tool.SHOVEL):
        item = main.ToolItem(tool)
        self.game.toolbox.add(item)
        self.game._to_deck(item)
        return item

    def _use(self, actor):
        self.game.selection = [actor]
        self.game._refresh_actor()
        return self.game._use_ability()

    def test_using_it_draws_a_tool_spends_one_energy_and_discards_the_block(self):
        # User request: "When a block with the 'mime' effect is used to draw a
        # tool, discard that block."
        mime = self._mime_block()
        tool = self._tool_in_deck()
        energy = self.game.energy
        owned = len(self.game.owned_items())
        discards = self.game.discarded_items_run

        self.assertTrue(self._use(mime))

        self.assertEqual(self.game.energy,
                         energy - main.Ability.energy(main.Ability.DRAW_TOOL))
        self.assertIsNotNone(self.game.item_cell(tool))
        self.assertIn("Mime drew", self.game.shop_message)
        self.assertIn("discarded", self.game.shop_message)
        # The block is used UP: it leaves the player's items and the run counts
        # the discard (the Trash Can card pays for those).
        self.assertFalse(self.game.owns_item(mime))
        self.assertIsNone(self.game.item_cell(mime))
        self.assertEqual(len(self.game.owned_items()), owned - 1)
        self.assertEqual(self.game.discarded_items_run, discards + 1)

    def test_it_cannot_be_used_twice(self):
        mime = self._mime_block()
        first = self._tool_in_deck(main.Tool.SHOVEL)
        second = self._tool_in_deck(main.Tool.BRICK)
        energy = self.game.energy

        self.assertTrue(self._use(mime))
        # The block is gone, so a second S has nothing to fire: the discard takes
        # it out of the selection and the handler refuses it (see _use_mime).
        self.assertFalse(self.game.owns_item(mime))
        self.game._use_ability()

        # One tool came out of the deck and the other is still waiting in it, and
        # only the one use was paid for.
        drawn = [tool for tool in (first, second)
                 if self.game.item_cell(tool) is not None]
        self.assertEqual(len(drawn), 1, self.game.shop_message)
        self.assertEqual(self.game.energy,
                         energy - main.Ability.energy(main.Ability.DRAW_TOOL))

    def test_it_needs_energy(self):
        mime = self._mime_block()
        tool = self._tool_in_deck()
        self.game.energy = 0

        self.assertTrue(self._use(mime))     # the S press is still the block's

        self.assertIn("Out of energy", self.game.shop_message)
        self.assertIsNone(self.game.item_cell(tool))
        self.assertEqual(self.game.energy, 0)
        self.assertTrue(self.game.owns_item(mime))   # refused, so not spent

    def test_it_needs_a_tool_in_the_deck(self):
        mime = self._mime_block()
        # Only a block is waiting in the deck: a Mime draws a TOOL.
        block = main.BlockItem(0, 0, main.Shape.SLOPE, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 10, 20, "Slope")
        self.game.toolbox.add(block)
        self.game._to_deck(block)
        energy = self.game.energy

        self.assertTrue(self._use(mime))

        self.assertIn("needs a tool in the deck", self.game.shop_message)
        self.assertEqual(self.game.energy, energy)      # nothing was spent
        self.assertIsNone(self.game.item_cell(block))
        self.assertTrue(self.game.owns_item(mime))      # kept

    def test_a_placed_block_draws_onto_its_own_square_and_goes(self):
        mime = self._mime_block()
        tool = self._tool_in_deck()
        self.game._equip_block(mime)
        self.game._place_block_at(3, 3)
        placed = self.game.grid[(3, 3)]

        self.assertTrue(self._use(placed))

        # The block is discarded, and the tool it drew takes the square it gave
        # up (the Wasteful rule), so the board does not shuffle.
        self.assertNotIn((3, 3), self.game.grid)
        self.assertEqual(self.game.item_cell(tool), (3, 3))
        self.assertFalse(self.game.owns_item(placed))
        self.assertEqual(self.game.energy,
                         main.MAX_ENERGY - main.Ability.energy(
                             main.Ability.DRAW_TOOL))

    def test_s_fires_it(self):
        mime = self._mime_block()
        tool = self._tool_in_deck()

        self._click(self._item_pos(mime))
        self._press(main.pygame.K_s)

        self.assertIsNotNone(self.game.item_cell(tool))
        self.assertFalse(self.game.owns_item(mime))
