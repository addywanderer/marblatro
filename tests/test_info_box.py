"""The INFO BOX: keyword chips, the corner boxes, the tier tag, the group box,
and the (trigger -> effect) pair.

User requests: "for keywords, instead of including the entire description of
each keyword for an item, show the description of a keyword when the player
hovers over that keyword in the item's info pop-up. put an item's energy cost in
the top-right corner of the info pop-up, and its number of targets directly to
the left of its energy cost box." ...and for this box's cleanup: "put an item's
rarity directly to the right of its card ui in the top of the info pop-up, or
right under its name. only show the description of the item's group on hover.
remove the yellow helper text at the bottom of the pop-up." ...and for the pair:
"organize an item's functionality by when it triggers ... in each item's info
box, format them in the following way: ([trigger] -> [effect]). for example
flashlight would be (use -> reveal). concrete would be (start -> +30 chips)."

So the box lists an item's keywords as CHIPS (one little box a word), reading a
word's rule only while the pointer is on it, and the two numbers a use costs are
boxes in the top-right corner: the targets, then the energy rightmost. The
item's TIER is a tag beside its card face (or under its name when it has none),
its GROUP is a box saying the family's name whose meaning is read by hovering
it, its FUNCTIONALITY leads the box as one "(trigger -> effect)" pair, and no
yellow suggestion is printed. The box has to stay put while the pointer is
inside it for any of that to be readable, which is the PIN these tests also
cover (see ui.draw_sidebar).
"""

from unittest import mock

from tests.game_test_case import *


class InfoBoxCase(GameTestCase):
    """Shared helpers: a tool/action/card on the board, and their boxes."""

    def _seat(self, item):
        self.game.toolbox.add(item)
        self.game.ensure_board_cells()
        return item

    def _tool(self, value=main.Tool.SHOVEL):
        return self._seat(main.ToolItem(value, main.Tool.PRICES[value]))

    def _action(self, value=main.Action.TOAD_JUICE):
        return self._seat(main.ActionItem(value, main.Action.PRICES[value]))

    def _card(self, value=main.Card.JOKER):
        return self._seat(main.CardItem(value, main.Card.PRICES[value]))

    def _box(self, item, source="board"):
        return main.ui.info_box_rect(self.game, item, source)

    def _draw(self, item, mouse_pos, rect=None, source="board"):
        self.game.screen.fill((0, 0, 0))
        main.ui.draw_item_info(self.game, item, source, mouse_pos,
                               rect=rect or self._box(item))


class KeywordChipTests(InfoBoxCase):
    """An item's keywords are chips the player hovers for the rule."""

    def test_the_words_come_from_one_place(self):
        # The chips and the one line the rest of the game prints are the same
        # pairs (see components.Keyword.tokens), so a tile and an info box can
        # never list an item differently.
        for item in (self._tool(), self._tool(main.Tool.MATCH),
                     self._card(), self._action(main.Action.DEATH),
                     self._action()):
            with self.subTest(item=self.game._item_name(item)):
                tokens = main.Keyword.tokens(item)
                self.assertEqual([word for _keyword, word in tokens],
                                 [word for word
                                  in main.Keyword.line(item).split(", ") if word])
                for keyword, word in tokens:
                    self.assertIn(word.split()[0], main.Keyword.name(keyword))

    def test_a_counted_keyword_carries_its_number(self):
        match = self._tool(main.Tool.MATCH)
        words = dict(main.Keyword.tokens(match))
        self.assertEqual(words[main.Keyword.DRAW],
                         f"draw {main.Tool.draws(main.Tool.MATCH):g}")

    def test_a_structure_wears_the_words_it_is_kept_by(self):
        # User request: "structures are persistent, so show that in their info
        # pop-up." A structure is owned like a card, so its box lists its words
        # exactly as a tool's or a card's does.
        structure = self._seat(main.StructureItem(main.Structure.LIBRARY, 0))

        rows = dict(self.game._describe_item_rows(structure)[1])

        self.assertIn(main.KEYWORD_ROW_LABEL, rows)
        self.assertEqual(rows[main.KEYWORD_ROW_LABEL],
                         main.Keyword.line(structure))
        words = rows[main.KEYWORD_ROW_LABEL].split(", ")
        self.assertIn(main.Keyword.name(main.Keyword.PERSISTENT).lower(),
                      words)
        self.assertIn(main.Keyword.name(main.Keyword.TEMPORARY).lower(), words)

    def test_the_info_box_no_longer_spells_the_rules_out(self):
        # User request: the whole description of each keyword is NOT in the box
        # any more; the words are, and a word says its rule when hovered.
        # (An action that charges energy carries no word at all — see
        # Keyword.of — so the free one is the one with a row to inspect.)
        for item in (self._card(), self._action(main.Action.DEATH)):
            with self.subTest(item=self.game._item_name(item)):
                _group, rows = self.game._describe_item_rows(item)
                labels = [label for label, _text in rows]
                self.assertIn(main.KEYWORD_ROW_LABEL, labels)
                for keyword in (main.Keyword.CONSUME, main.Keyword.UNPLAYABLE):
                    self.assertNotIn(main.Keyword.description(keyword),
                                     [text for _label, text in rows])
                # ...and the keyword row itself is only the words.
                words = dict(rows)[main.KEYWORD_ROW_LABEL]
                self.assertNotIn("Cannot be used", words)
                self.assertNotIn("Destroyed when", words)

    def test_every_word_is_a_chip_inside_the_box(self):
        tool = self._tool()
        rect = self._box(tool)

        chips = main.ui.keyword_chip_rects(self.game, tool, rect, "board")

        self.assertEqual([word for _keyword, word, _rect in chips],
                         [word for _keyword, word in main.Keyword.tokens(tool)])
        for _keyword, word, chip in chips:
            with self.subTest(word=word):
                self.assertGreater(chip.width, 0)
                self.assertTrue(rect.contains(chip))
                self.assertGreaterEqual(chip.height,
                                        main.ui.KEYWORD_CHIP_HEIGHT)
        # ...and no two chips sit on top of each other.
        for first, second in itertools.combinations([c for _k, _w, c in chips], 2):
            self.assertFalse(first.colliderect(second))

    def test_the_box_is_tall_enough_for_the_chips(self):
        # The chips are drawn in place of one line of text, so the box measures
        # them instead: what follows the keyword row starts BELOW them, and the
        # row that has nothing below it still clears the chips inside the box.
        card = self._card()
        rect = self._box(card)
        rows = main.ui.info_description_rows(self.game, card, rect, "board")
        index = next(i for i, (label, kind, _y) in enumerate(rows)
                     if kind == "label" and label == main.KEYWORD_ROW_LABEL)
        _chips, chips_height = main.ui.keyword_chip_layout(
            self.game, card, main.ui.INFO_TEXT_MAX_WIDTH)
        if index + 1 < len(rows):
            self.assertGreaterEqual(rows[index + 1][2] - rows[index][2],
                                    chips_height)
        self.assertGreaterEqual(rect.bottom - rows[index][2], chips_height)
        self.assertLessEqual(rows[-1][2] + 17, rect.bottom)

    def test_the_chips_do_not_cover_the_underlined_line_above(self):
        # User report: "the underlines are blocked by the keyword display."
        # A description line's underline sits on its bottom pixel row, so the
        # first row of chips has to start below it (see KEYWORD_ROW_TOP_GAP).
        cards = (main.Card.PROSPECTOR, main.Card.DEALER,
                 main.Card.CONTRACTOR, main.Card.WATCH,
                 main.Card.INFINITY, main.Card.MINESHAFT,
                 main.Card.COUPON)
        for value in cards:
            with self.subTest(card=main.Card.name(value)):
                card = self._card(value)
                rect = self._box(card)
                rows = main.ui.info_description_rows(self.game, card, rect,
                                                     "board")
                index = next(i for i, (label, kind, _y) in enumerate(rows)
                             if kind == "label"
                             and label == main.KEYWORD_ROW_LABEL)
                self.assertGreater(index, 0)
                underline_y = (rows[index - 1][2]
                               + self.game.small_font.get_height() - 1)
                for _keyword, word, chip in main.ui.keyword_chip_rects(
                        self.game, card, rect, "board"):
                    self.assertGreater(chip.top, underline_y, word)
                # ...and the box still grows to hold the added gap, so its
                # bottom edge clears the last row of chips.
                self.assertLessEqual(rows[-1][2] + 17, rect.bottom)

    def test_hovering_a_chip_shows_that_word_s_rule(self):
        tool = self._tool()
        rect = self._box(tool)
        chips = main.ui.keyword_chip_rects(self.game, tool, rect, "board")
        keyword, _word, chip = chips[0]
        tooltip, _title, lines = main.ui.keyword_tooltip_layout(
            self.game, keyword, chip)
        self.assertTrue(lines)
        self.assertEqual(" ".join(lines), main.Keyword.description(keyword))

        self._draw(tool, chip.center, rect)

        # The tooltip's own border is painted, and only when the chip is
        # hovered: the box drawn with the pointer elsewhere has none of it.
        border = main.ui.KEYWORD_CHIP_COLOR
        drawn = [self.game.screen.get_at(pos)[:3]
                 for pos in (tooltip.topleft, tooltip.topright,
                             tooltip.bottomleft, tooltip.bottomright)]
        self.assertIn(border, drawn, "the keyword tooltip was not drawn")

    def test_no_tooltip_without_a_hovered_chip(self):
        tool = self._tool()
        rect = self._box(tool)
        keyword, _word, chip = main.ui.keyword_chip_rects(
            self.game, tool, rect, "board")[0]
        tooltip, _title, _lines = main.ui.keyword_tooltip_layout(
            self.game, keyword, chip)

        self._draw(tool, (rect.left + 2, rect.top + 2), rect)

        border = main.ui.KEYWORD_CHIP_COLOR
        found = [self.game.screen.get_at((x, y))[:3]
                 for y in range(tooltip.top, tooltip.bottom)
                 for x in range(tooltip.left, tooltip.right)]
        self.assertNotIn(border, found)

    def test_the_rule_box_stays_on_screen(self):
        # The box lives in the bottom-left corner now (user request), so the
        # chips of a long description sit low down: their rule box still stays
        # inside the screen.
        tool = self._tool()
        rect = self._box(tool)
        keyword, _word, chip = main.ui.keyword_chip_rects(
            self.game, tool, rect, "board")[0]

        tooltip, _title, _lines = main.ui.keyword_tooltip_layout(
            self.game, keyword, chip)

        self.assertGreaterEqual(tooltip.left, 0)
        self.assertGreaterEqual(tooltip.top, 0)
        self.assertLessEqual(tooltip.right, main.SCREEN_WIDTH)
        self.assertLessEqual(tooltip.bottom, main.SCREEN_HEIGHT)

    def test_a_rule_box_with_no_room_below_goes_above(self):
        # The last chip on a box that reaches the bottom of the screen puts its
        # rule box ABOVE itself instead of off the screen.
        chip = pygame.Rect(300, main.SCREEN_HEIGHT - 12, 40,
                           main.ui.KEYWORD_CHIP_HEIGHT)

        tooltip, _title, _lines = main.ui.keyword_tooltip_layout(
            self.game, main.Keyword.DIG, chip)

        self.assertLessEqual(tooltip.bottom, chip.top)
        self.assertGreaterEqual(tooltip.top, 0)


class InfoBadgeTests(InfoBoxCase):
    """The energy cost sits in the corner, with the targets to its left."""

    def test_a_tool_shows_its_targets_and_its_energy(self):
        tool = self._tool()
        rect = self._box(tool)

        badges = main.ui.info_badges(self.game, tool)
        rects = main.ui.info_badge_rects(self.game, tool, rect)

        self.assertEqual([kind for kind, _text in badges],
                         ["targets", "energy"])
        self.assertEqual(dict(badges)["targets"], "1")     # one structure
        self.assertEqual(dict(badges)["energy"],
                         f"{main.Tool.energy(main.Tool.SHOVEL):g}")
        targets, energy = rects[0][2], rects[1][2]
        # "directly to the left of its energy cost box" ...
        self.assertLess(targets.right, energy.left)
        self.assertLessEqual(energy.left - targets.right,
                             main.ui.INFO_BADGE_GAP)
        # ...in the box's TOP-RIGHT corner, on the same row.
        self.assertEqual(energy.top, targets.top)
        self.assertEqual(energy.right, rect.right - main.ui.INFO_BOX_INSET)
        self.assertEqual(energy.top, rect.top + main.ui.INFO_BOX_INSET)
        for box in (targets, energy):
            self.assertTrue(rect.contains(box))

    def test_the_boxes_sit_beside_the_card_face_never_over_it(self):
        tool = self._tool()
        rect = self._box(tool)
        face = pygame.Rect(rect.x + main.ui.INFO_BOX_INSET,
                           rect.y + main.ui.INFO_BOX_INSET, 40, 52)

        for _kind, _text, badge in main.ui.info_badge_rects(self.game, tool,
                                                            rect):
            self.assertGreaterEqual(badge.left, face.right)

    def test_the_box_is_wide_enough_for_them(self):
        tool = self._tool(main.Tool.MULTI_TOOL if hasattr(main.Tool, "MULTI_TOOL")
                          else main.Tool.GILDING_CLOTH)
        width, _height, *_ = main.ui.info_layout(self.game, tool, "board")

        self.assertGreaterEqual(width, main.ui.info_badge_row_width(self.game,
                                                                    tool))

    def test_a_brick_costs_no_energy_and_still_says_so(self):
        brick = self._tool(main.Tool.BRICK)

        self.assertEqual(dict(main.ui.info_badges(self.game, brick))["energy"],
                         "0")

    def test_an_action_shows_its_own_numbers(self):
        toad = self._action(main.Action.TOAD_JUICE)
        self.assertEqual(main.ui.info_badges(self.game, toad),
                         [("targets", "1"), ("energy", "1")])
        # A target-free action still says how many targets it takes: none.
        floor_plans = self._action(main.Action.FLOOR_PLANS)
        self.assertEqual(main.ui.info_badges(self.game, floor_plans),
                         [("targets", "0"), ("energy", "1")])

    def test_the_optional_target_action_reads_nought_to_one(self):
        dynamite = self._action(main.Action.DYNAMITE)

        badges = dict(main.ui.info_badges(self.game, dynamite))

        self.assertEqual(badges["targets"], "0-1")
        self.assertEqual(badges["energy"],
                         f"{main.Action.energy(main.Action.DYNAMITE):g}")

    def test_a_whole_card_has_no_boxes(self):
        # A whole card is never used, so it has neither a target nor a cost.
        self.assertEqual(main.ui.info_badges(self.game, self._card()), [])

    def test_an_item_with_no_face_gives_the_boxes_their_own_row(self):
        # A block wearing an ability has no card face, so the corner is over its
        # name: the boxes take a row of their own and the name starts under it.
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.WASTEFUL,
                               main.Scorer.NONE, 10, 20, "B")
        self._seat(block)
        self.assertEqual(main.ui.info_face_height(block), 0)
        self.assertTrue(main.ui.info_badges(self.game, block))
        rect = self._box(block)

        rows = main.ui.info_description_rows(self.game, block, rect, "board")

        for _kind, _text, badge in main.ui.info_badge_rects(self.game, block,
                                                            rect):
            for _label, _row_kind, y in rows:
                self.assertGreaterEqual(y, badge.bottom)

    def test_the_boxes_are_drawn(self):
        tool = self._tool()
        rect = self._box(tool)

        self._draw(tool, (5, 5), rect)

        for kind, _text, badge in main.ui.info_badge_rects(self.game, tool, rect):
            with self.subTest(box=kind):
                inside = [self.game.screen.get_at((x, y))[:3]
                          for y in range(badge.top + 1, badge.bottom - 1)
                          for x in range(badge.left + 1, badge.right - 1)]
                self.assertTrue(inside)
                self.assertTrue(any(pixel != (0, 0, 0) for pixel in inside))


class RarityTagTests(InfoBoxCase):
    """The item's tier is a tag beside its card face, or under its name.

    User request: "put an item's rarity directly to the right of its card ui in
    the top of the info pop-up, or right under its name."
    """

    def _face(self, rect):
        return pygame.Rect(rect.x + main.ui.INFO_BOX_INSET,
                           rect.y + main.ui.INFO_BOX_INSET, 40, 52)

    def _block(self):
        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.CHIPS_ADD, 10, 20, "B")
        return self._seat(block)

    def test_the_tag_reads_the_item_s_own_tier(self):
        tool = self._tool()

        tag = main.ui.rarity_tag(self.game, tool)

        tier = main.Rarity.of(tool)
        self.assertEqual(tag, (main.Rarity.name(tier), main.Rarity.color(tier)))
        # The bar's readouts are not items and have no tier.
        self.assertIsNone(main.ui.rarity_tag(self.game, None))

    def test_a_cards_tier_sits_beside_its_card_ui(self):
        tool = self._tool()
        rect = self._box(tool)
        face = self._face(rect)

        box = main.ui.rarity_tag_rect(self.game, tool, rect)

        self.assertIsNotNone(box)
        self.assertTrue(rect.contains(box))
        # "directly to the right of its card ui" ...
        self.assertGreaterEqual(box.left, face.right)
        self.assertLessEqual(box.left - face.right,
                             main.ui.RARITY_TAG_GAP + 1)
        # ...in the TOP of the pop-up ...
        self.assertLess(box.centery, rect.centery)
        # ...and clear of the corner boxes it would otherwise fight.
        for _kind, _text, badge in main.ui.info_badge_rects(self.game, tool,
                                                            rect):
            self.assertFalse(box.colliderect(badge), badge)

    def test_an_item_with_no_card_ui_wears_it_under_its_name(self):
        block = self._block()
        rect = self._box(block)
        self.assertEqual(main.ui.info_face_height(block), 0)

        box = main.ui.rarity_tag_rect(self.game, block, rect)
        _w, _h, name_lines, _desc, _hints = main.ui.info_layout(self.game, block,
                                                               "board")
        name_bottom = (rect.y + main.ui.INFO_BOX_INSET
                       + main.ui.info_badge_reserved_height(self.game, block)
                       + len(name_lines) * 26)

        self.assertIsNotNone(box)
        self.assertGreaterEqual(box.top, name_bottom)
        self.assertEqual(box.x, rect.x + main.ui.INFO_BOX_INSET)
        # ...and it never lands on the group's box, which is under the name too.
        group = main.ui.group_badge_rect(self.game, block, rect)
        self.assertFalse(box.colliderect(group))

    def test_the_box_makes_room_for_the_tag(self):
        # The tag is measured into the box, so a face-less item's tag cannot push
        # the description past the box's bottom edge.
        block = self._block()
        rect = self._box(block)

        rows = main.ui.info_description_rows(self.game, block, rect, "board")

        self.assertLessEqual(rows[-1][2] + 17, rect.bottom)
        self.assertTrue(main.ui.info_tier_reserved_height(self.game, block))
        self.assertEqual(main.ui.info_tier_reserved_height(self.game,
                                                           self._tool()), 0)

    def test_the_tag_is_drawn_in_its_tier_s_colour(self):
        tool = self._tool()
        rect = self._box(tool)
        box = main.ui.rarity_tag_rect(self.game, tool, rect)

        self._draw(tool, (5, 5), rect)

        _name, color = main.ui.rarity_tag(self.game, tool)
        self.assertEqual(tuple(self.game.screen.get_at((box.centerx,
                                                        box.top)))[:3], color)

    def test_the_tier_is_no_longer_a_row_of_the_box(self):
        # It is the tag now, so the description rows do not repeat it.
        for item in (self._tool(), self._tool(main.Tool.BRICK), self._block()):
            with self.subTest(item=self.game._item_name(item)):
                _group, rows = self.game._describe_item_rows(item)
                self.assertNotIn("Rarity", [label for label, _text in rows])


class SellTagTests(InfoBoxCase):
    """What an item sells for, right of its tier's tag.

    User request: "to the right of any item's rarity displayed in its info box,
    show its sell value."
    """

    def _sellable(self, value=main.Card.JOKER):
        """A card worth selling (the four starting tools are free)."""
        return self._card(value)

    def _block(self):
        """A face-less item, so its tag (and the value) sit under the name."""
        return self._seat(main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                                         main.Scorer.CHIPS_ADD, 10, 20, "B"))

    def test_the_value_sits_directly_right_of_the_tier_s_tag(self):
        for item in (self._sellable(), self._block(),
                     self._seat(main.StructureItem(main.Structure.LIBRARY, 0))):
            with self.subTest(item=self.game._item_name(item)):
                rect = self._box(item)
                tag = main.ui.rarity_tag_rect(self.game, item, rect)
                sell = main.ui.sell_tag_rect(self.game, item, rect)
                self.assertIsNotNone(sell)
                # ...on the tag's own row, one small gap along ...
                self.assertEqual(sell.left,
                                 tag.right + main.ui.SELL_TAG_GAP)
                self.assertEqual((sell.y, sell.height),
                                 (tag.y, main.ui.RARITY_TAG_HEIGHT))
                # ...inside the box, whatever row the tag landed on ...
                self.assertTrue(rect.contains(sell), sell)
                self.assertLessEqual(sell.right,
                                     rect.right - main.ui.INFO_BOX_INSET)
                # ...and clear of everything else drawn up there.
                for _kind, _text, badge in main.ui.info_badge_rects(
                        self.game, item, rect):
                    self.assertFalse(sell.colliderect(badge), badge)
                group = main.ui.group_badge_rect(self.game, item, rect)
                if group is not None:
                    self.assertFalse(sell.colliderect(group))

    def test_the_value_is_what_a_plain_sale_pays(self):
        card = self._sellable()
        self.assertEqual(main.ui.sell_tag(self.game, card),
                         f"sells ${self.game._sell_price(card)}")
        before = self.game._sell_price(card)
        # The Market card raises the sale to three quarters, and the tag follows
        # the same door the sale charges through.
        self.game.cards.append(main.CardItem(main.Card.MARKET,
                                             main.Card.PRICES[main.Card.MARKET]))
        self._seat_cards()
        self.assertGreater(self.game._sell_price(card), before)
        self.assertEqual(main.ui.sell_tag(self.game, card),
                         f"sells ${self.game._sell_price(card)}")

    def test_a_structure_is_worth_what_its_opening_would_pay(self):
        door = self._seat(main.StructureItem(main.Structure.LIBRARY, 0))

        self.assertEqual(main.ui.sell_tag(self.game, door),
                         f"sells ${self.game._sell_price(door)}")
        self.assertGreater(self.game._sell_price(door), 0)

    def test_an_item_with_nothing_to_sell_wears_no_value(self):
        free_tool = self._tool()          # the four starting tools cost nothing
        self.assertEqual(main.ui.sell_tag(self.game, free_tool), None)
        self.assertIsNone(main.ui.sell_tag_rect(self.game, free_tool,
                                               self._box(free_tool)))
        # A marble option is not sold at all, and neither is a readout.
        marble = main.MarbleItem(main.MarbleType.VANILLA, 3)
        self.assertIsNone(main.ui.sell_tag(self.game, marble))
        self.assertIsNone(main.ui.sell_tag(self.game, None))
        # The player's LAST Start block cannot be sold (the game refuses it), so
        # the box promises nothing.
        start_item = next(item for item in self.game.toolbox.items
                          if getattr(item, "scorer", None) == main.Scorer.START)
        self.assertTrue(self.game._unsellable(start_item))
        self.assertIsNone(main.ui.sell_tag(self.game, start_item))

    def test_the_value_is_drawn_in_the_money_colour(self):
        card = self._sellable()
        rect = self._box(card)
        sell = main.ui.sell_tag_rect(self.game, card, rect)

        self._draw(card, (5, 5), rect)

        self.assertEqual(tuple(self.game.screen.get_at((sell.centerx,
                                                        sell.top)))[:3],
                         main.GREEN)

    def test_the_box_is_wide_enough_for_both_tags(self):
        # The two tags are measured into the box's width, so neither can spill
        # out of it however long a tier's name is.
        for item in (self._sellable(), self._block()):
            with self.subTest(item=self.game._item_name(item)):
                rect = self._box(item)
                sell = main.ui.sell_tag_rect(self.game, item, rect)
                self.assertGreaterEqual(rect.width,
                                        sell.right - rect.left
                                        + main.ui.INFO_BOX_INSET)


class GroupBadgeTests(InfoBoxCase):
    """The group box names the family; its meaning is read by hovering it.

    User request: "only show the description of the item's group on hover."
    """

    def _group_box(self, item, rect):
        return main.ui.group_badge_rect(self.game, item, rect)

    def test_the_box_carries_the_name_and_not_the_description(self):
        tool = self._tool()

        badge = main.ui.group_badge(self.game, tool)

        self.assertEqual(badge, main.Group.name(main.Group.of(tool)).upper())
        self.assertNotIn(main.Group.description(main.Group.of(tool)), badge)
        # The box is one line tall, so the family's meaning never stretches it.
        self.assertEqual(main.ui.group_badge_height(badge),
                         2 * main.ui.GROUP_BADGE_PAD
                         + main.ui.GROUP_BADGE_NAME_LINE
                         + main.ui.GROUP_BADGE_GAP)

    def test_the_description_is_not_a_row_of_the_box(self):
        tool = self._tool()
        group = main.Group.of(tool)

        _group, rows = self.game._describe_item_rows(tool)

        self.assertNotIn(main.Group.description(group),
                         [text for _label, text in rows])

    def test_hovering_the_box_shows_what_the_family_is_for(self):
        tool = self._tool()
        rect = self._box(tool)
        box = self._group_box(tool, rect)
        group = main.Group.of(tool)
        tooltip, _title, lines = main.ui.hover_tooltip_layout(
            self.game, main.Group.name(group).capitalize(),
            main.Group.description(group), box, main.Group.color(group))
        self.assertEqual(" ".join(lines), main.Group.description(group))

        self._draw(tool, box.center, rect)

        border = main.Group.color(group)
        drawn = [tuple(self.game.screen.get_at(pos))[:3]
                 for pos in (tooltip.topleft, tooltip.topright,
                             tooltip.bottomleft, tooltip.bottomright)]
        self.assertIn(border, drawn, "the group's meaning was not drawn")

    def test_no_description_without_hovering_the_box(self):
        tool = self._tool()
        rect = self._box(tool)
        box = self._group_box(tool, rect)
        group = main.Group.of(tool)
        tooltip, _title, _lines = main.ui.hover_tooltip_layout(
            self.game, main.Group.name(group).capitalize(),
            main.Group.description(group), box, main.Group.color(group))

        self._draw(tool, (rect.left + 2, rect.top + 2), rect)

        border = main.Group.color(group)
        found = [tuple(self.game.screen.get_at((x, y)))[:3]
                 for y in range(tooltip.top + 1, tooltip.bottom - 1)
                 for x in range(tooltip.left + 1, tooltip.right - 1)]
        self.assertNotIn(border, found)

    def test_a_structures_group_box_never_covers_its_first_row(self):
        # A structure has no card face, so its badges sit on a row of their own
        # above the name (see info_badge_reserved_height) — and the description
        # rows have to count that row, or the group box is drawn over the first
        # line of the rule (user report: "In a structure's info pop-up, its
        # group label overlaps with some text.").
        for value in (main.Structure.SHOP, main.Structure.LIBRARY):
            with self.subTest(structure=main.Structure.name(value)):
                item = self._seat(main.StructureItem(
                    value, main.Structure.PRICES[value]))
                rect = main.ui.info_box_rect(self.game, item, "board")
                box = self._group_box(item, rect)
                rows = main.ui.info_description_rows(self.game, item, rect,
                                                     "board")

                self.assertTrue(rows, "the structure said nothing")
                self.assertGreaterEqual(rows[0][2], box.bottom)

    def test_the_box_names_the_family_it_drew(self):
        tool = self._tool()
        rect = self._box(tool)
        box = self._group_box(tool, rect)
        group = main.Group.of(tool)

        self._draw(tool, (5, 5), rect)

        color = main.Group.color(group)
        # The box's own border is in the family's colour ...
        self.assertEqual(tuple(self.game.screen.get_at((box.centerx,
                                                        box.top)))[:3], color)
        # ...and its name is inside it, in that colour too.
        inside = [tuple(self.game.screen.get_at((x, y)))[:3]
                  for y in range(box.top + 2, box.bottom - 1)
                  for x in range(box.left + 2, box.right - 1)]
        self.assertIn(color, inside)


class InfoBoxPinTests(InfoBoxCase):
    """The box stays put while the pointer is inside it.

    The box lives in the bottom-left corner now (user request: "put the info
    pop-up in the bottom-left corner with a 10px margin"), so the pointer is
    often over board the player built on while it is inside the box. What the
    pointer is over decides which box is drawn: a chip or the group's box
    first, then the item under it, then the pinned box (see ui.info_box_hover).
    """

    def _blank_point(self, item, rect):
        """A point in the box that is neither a chip nor the group's box."""
        for x in range(rect.left + 6, rect.right - 6, 5):
            for y in range(rect.top + 6, rect.bottom - 6, 5):
                point = (x, y)
                if not main.ui._info_box_owns_pointer(
                        self.game, (item, "board", rect), point):
                    return point
        return None

    def test_the_box_stays_while_the_pointer_is_inside_it(self):
        tool = self._tool()
        pos = self._item_pos(tool)
        with mock.patch("main.pygame.mouse.get_pos", return_value=pos):
            self.game.draw_sidebar()
        pinned = self.game.info_box_pinned
        self.assertIsNotNone(pinned)
        item, _source, rect = pinned
        self.assertIs(item, tool)

        # The pointer moves ONTO the box, off any chip: it is still that item's
        # box, at the very rect it was drawn at (so it cannot follow the
        # pointer and run away from it).
        inside = self._blank_point(tool, rect)
        self.assertIsNotNone(inside)
        with mock.patch("main.pygame.mouse.get_pos", return_value=inside), \
             mock.patch.object(self.game, "_draw_item_info") as draw:
            self.game.draw_sidebar()
        draw.assert_called_once()
        self.assertIs(draw.call_args[0][0], tool)
        self.assertEqual(draw.call_args[1]["rect"], rect)

    def test_the_item_under_the_corner_box_wins_over_the_pinned_one(self):
        # The corner is board space the player builds on: hovering an item that
        # stands under the box has to read THAT item out, or the box would keep
        # showing whichever item was read first.
        first = self._tool()
        second = self._tool(main.Tool.BRICK)
        rect = self._box(first)
        self.game.info_box_pinned = (first, "board", rect)
        point = self._blank_point(first, rect)

        def item_at(pos):
            return (second, "board") if pos == point else (None, None)

        item, _source, box = main.ui.info_box_hover(self.game, point, item_at)

        self.assertIs(item, second)
        self.assertIsNone(box)      # it is measured afresh, then pinned again

    def test_a_chip_under_the_pointer_keeps_the_box_it_belongs_to(self):
        # ...but the chip is what the pin exists for: a pointer on one reads that
        # word's rule even when an item's tile is under it too.
        first = self._tool()
        second = self._tool(main.Tool.BRICK)
        rect = self._box(first)
        self.game.info_box_pinned = (first, "board", rect)
        _keyword, _word, chip = main.ui.keyword_chip_rects(
            self.game, first, rect, "board")[0]

        def item_at(_pos):
            return second, "board"

        item, _source, box = main.ui.info_box_hover(self.game, chip.center,
                                                   item_at)

        self.assertIs(item, first)
        self.assertEqual(box, rect)

    def test_the_box_goes_away_when_the_pointer_leaves(self):
        tool = self._tool()
        with mock.patch("main.pygame.mouse.get_pos",
                        return_value=self._item_pos(tool)):
            self.game.draw_sidebar()
        self.assertIsNotNone(self.game.info_box_pinned)

        with mock.patch("main.pygame.mouse.get_pos", return_value=(5, 5)), \
             mock.patch.object(self.game, "_draw_item_info") as draw:
            self.game.draw_sidebar()

        draw.assert_not_called()
        self.assertIsNone(self.game.info_box_pinned)

    def test_a_drawn_box_notes_where_it_was(self):
        tool = self._tool()
        rect = self._box(tool)

        self._draw(tool, (5, 5), rect)

        self.assertEqual(self.game.info_box_pinned[2], rect)
        self.assertIs(self.game.info_box_pinned[0], tool)


class TriggerPairTests(InfoBoxCase):
    """The (trigger -> effect) pair is no longer a row in an item's info box.

    User request: "remove the 'triggers' header". The WHEN/WHAT pair is still
    built by components.Trigger, but the box shows no Triggers row any more.
    """

    def _pair(self, item):
        rows = dict(self.game._describe_item(item))
        self.assertNotIn(main.TRIGGER_ROW_LABEL, rows)
        return main.Trigger.line(item)

    def _parsed(self, item):
        pair = self._pair(item)
        self.assertTrue(pair.startswith("(") and pair.endswith(")"), pair)
        trigger, effect = pair[1:-1].split(" -> ", 1)
        self.assertTrue(effect)
        return trigger, effect

    # --- the two examples the request gave ---------------------------------

    def test_the_flashlight_reads_use_to_reveal(self):
        self.assertEqual(self._pair(self._tool(main.Tool.FLASHLIGHT)),
                         "(use -> reveal)")

    def test_the_concrete_reads_start_to_chips(self):
        concrete = self._seat(main.PassiveItem(
            main.Passive.CONCRETE, main.Passive.PRICES[main.Passive.CONCRETE]))
        self.assertEqual(self._pair(concrete), "(start -> +30 chips)")
        # ...and it states the payload the ITEM carries, so a golem-folded one
        # says what it really pays.
        concrete.amount = 60
        self.assertEqual(self._pair(concrete), "(start -> +60 chips)")

    # --- the scheme, kind by kind ------------------------------------------

    def test_a_block_is_triggered_on_collision(self):
        block = main.Block(2, 3, shape=main.Shape.PIPE, effect=main.Effect.NONE,
                           scorer=main.Scorer.CHIPS_ADD, scorer_amount=30)
        self.assertEqual(self._pair(block), "(collision -> +30 chips)")
        marked = main.Block(2, 3, shape=main.Shape.RECT,
                            scorer=main.Scorer.MULT_MUL, scorer_amount=2,
                            effects=[main.Effect.BOUNCY])
        self.assertEqual(self._pair(marked),
                         "(collision -> x2 mult, bouncy)")
        # The START block is the one block no collision can pay: it is where the
        # marble is released from.
        start = main.Block(0, 0, scorer=main.Scorer.START)
        self.assertEqual(self._parsed(start)[0], "start")

    def test_an_action_and_a_tool_are_triggered_on_use(self):
        for item in (self._tool(main.Tool.SHOVEL),
                     self._action(main.Action.STRENGTH)):
            with self.subTest(item=type(item).__name__):
                self.assertEqual(self._parsed(item)[0], "use")

    def test_an_action_says_what_it_does_without_the_version_clause(self):
        _trigger, effect = self._parsed(self._action(main.Action.DEATH))
        self.assertTrue(effect.startswith("sells"), effect)
        self.assertNotIn("v2:", effect)

    def test_a_tool_says_its_verbs(self):
        self.assertEqual(self._pair(self._tool(main.Tool.SHOVEL)), "(use -> dig)")
        self.assertEqual(self._pair(self._tool(main.Tool.MULTI_TOOL)),
                         "(use -> dig, reveal, fix, break)")
        vodka = self._tool(main.Tool.VODKA)
        self.assertEqual(self._pair(vodka),
                         "(use -> 3 forgotten on a card)")

    def test_a_pack_and_a_structure_are_triggered_on_use(self):
        pack = self._seat(main.ItemPack(main.Pack.CARD, main.Pack.NORMAL, [], 20))
        self.assertEqual(self._pair(pack), "(use -> 3 options, keep 1)")
        structure = self._seat(main.StructureItem(main.Structure.LIBRARY, 0))
        self.assertEqual(self._pair(structure), "(use -> Card Pack)")

    def test_a_marble_is_triggered_on_collision_and_says_its_own_rule(self):
        marble = self._seat(main.MarbleItem(main.MarbleType.RUBBER_BALL))
        self.assertEqual(self._pair(marble),
                         "(collision -> bounces off blocks and borders)")

    def test_a_marble_packs_option_wears_the_same_pair(self):
        # The pair is the item's, so a pack option reads it exactly as the tray
        # does (see ui.draw_pack_options).
        option = main.MarbleItem(main.MarbleType.STEEL_BALL)
        self.assertEqual(self._pair(option), "(collision -> heavy, lands dead)")

    # --- the format itself -------------------------------------------------

    def test_every_item_of_every_kind_wears_one_pair(self):
        self.game._unlock_entire_collection()
        items = [main.ToolItem(value, 0) for value in main.Tool.ORDER]
        items += [main.ActionItem(value, 0) for value in main.Action.ORDER]
        items += [main.CardItem(value, 0) for value in main.Card.ORDER
                  if value != main.Card.ERR_404]
        items += [main.PassiveItem(value, 0) for value in main.Passive.ORDER]
        items += [main.StructureItem(value, 0) for value in main.Structure.ORDER]
        items += [main.MarbleItem(value) for value in main.MarbleType.ORDER]
        for item in items:
            with self.subTest(item=self.game._item_name(item)):
                trigger, effect = self._parsed(item)
                self.assertIn(trigger, main.Trigger.NAMES.values())
                self.assertEqual(trigger,
                                 main.Trigger.name(main.Trigger.of(item)))
                self.assertNotIn("  ", effect)
                self.assertFalse(effect.endswith((",", ".")), effect)

    def test_the_pair_no_longer_leads_the_box(self):
        for item in (self._tool(main.Tool.FLASHLIGHT),
                     self._action(main.Action.STRENGTH),
                     main.CardItem(main.Card.JOKER, 24),
                     self._seat(main.PassiveItem(main.Passive.CONCRETE, 16))):
            with self.subTest(item=self.game._item_name(item)):
                labels = [label for label, _ in self.game._describe_item(item)]
                self.assertNotIn(main.TRIGGER_ROW_LABEL, labels)

    def test_a_readout_has_no_pair(self):
        # The bar's readouts and resource points are not items (see
        # components.Trigger.of).
        self.assertIsNone(main.Trigger.of(main.ENERGY_READOUT))
        self.assertIsNone(main.Trigger.of(None))

    def test_the_pair_is_no_longer_drawn_in_the_box(self):
        tool = self._tool(main.Tool.FLASHLIGHT)
        rect = self._box(tool)
        pair = self._pair(tool)

        self._draw(tool, (5, 5), rect)

        rows = dict(self.game._describe_item(tool))
        self.assertNotIn(main.TRIGGER_ROW_LABEL, rows)
        self.assertNotIn(pair, rows.values())
        self.assertGreater(main.ui.info_layout(self.game, tool, "board")[1],
                           main.ui.INFO_BOX_INSET)


class LevelRollTerminologyTests(InfoBoxCase):
    """Info pop-ups speak of LEVELS and ROLLS, never runs."""

    def test_no_catalogue_popup_calls_anything_a_run(self):
        tables = (
            main.Card.DESCRIPTIONS, main.Card.TEXT_TEMPLATES,
            main.Action.DESCRIPTIONS, main.Action.MAGNITUDE_TEXT,
            main.Action.V2_DESCRIPTIONS, main.Tool.DESCRIPTIONS,
            main.Passive.DESCRIPTIONS, main.Modifier.DESCRIPTIONS,
            main.Keyword.DESCRIPTIONS, main.Group.DESCRIPTIONS,
            main.Trial.DESCRIPTIONS, main.Difficulty.DESCRIPTIONS,
            main.Mode.DESCRIPTIONS, main.Trigger.DESCRIPTIONS,
        )
        for table in tables:
            for value in table.values():
                text = str(value)
                with self.subTest(text=text):
                    self.assertNotRegex(text, r"\bruns?\b")
        for scorer in main.Scorer.ORDER:
            amount = main.Scorer.DEFAULT_AMOUNT.get(scorer, 0)
            with self.subTest(scorer=main.Scorer.name(scorer)):
                self.assertNotRegex(main.scorer_description(scorer, amount),
                                    r"\bruns?\b")

    def test_a_single_marble_is_a_roll_and_a_batch_is_a_level(self):
        self.assertIn("finishes a marble's roll",
                      main.scorer_description(main.Scorer.FINISH))
        self.assertIn("every roll", main.Action.description(main.Action.FORESIGHT))
        self.assertIn("each roll", main.Card.description(main.Card.DEALER))
        self.assertIn("next 2 levels", main.Action.description(main.Action.SPIRIT))
        self.assertIn("at the start of the level",
                      main.Card.description(main.Card.GLITCH))
        self.assertIn("at the start of every level",
                      main.Action.description(main.Action.PLUS_MULT))
        self.assertIn("of the roll", main.Trial.description(main.Trial.PHANTOM))
        self.assertIn("every roll",
                      main.Modifier.description(main.Modifier.TOKEN))


class DiscardDestroyTerminologyTests(InfoBoxCase):
    """Discard sends an item back to the deck; destroy deletes it."""

    def test_no_info_popup_says_throw_away(self):
        texts = []
        tables = (
            main.Card.DESCRIPTIONS, main.Card.TEXT_TEMPLATES,
            main.Action.DESCRIPTIONS, main.Action.MAGNITUDE_TEXT,
            main.Action.V2_DESCRIPTIONS, main.Tool.DESCRIPTIONS,
            main.Passive.DESCRIPTIONS, main.Modifier.DESCRIPTIONS,
            main.Keyword.DESCRIPTIONS, main.Group.DESCRIPTIONS,
            main.Structure.CODEX,
        )
        for table in tables:
            texts.extend(str(value) for value in table.values())
        texts.extend(main.effect_description(e)
                     for e in main.Effect.ORDER)
        texts.extend(main.scorer_description(s)
                     for s in main.Scorer.ORDER)
        texts.extend(main.Structure.description(v)
                     for v in main.Structure.ORDER)
        texts.extend(main.Structure.codex_description(v)
                     for v in main.Structure.ORDER)
        for text in texts:
            with self.subTest(text=text):
                self.assertNotRegex(
                    text.lower(),
                    r"\bthrow(?:s|n)?\b[^.]*\baway\b|\bthrew\b[^.]*\baway\b")

    def test_wasteful_and_mime_say_discard(self):
        wasteful = main.effect_description(main.Effect.WASTEFUL)
        self.assertIn("discard", wasteful)
        self.assertNotIn("throw", wasteful)
        self.assertIn("discard",
                      main.Ability.usage(main.Ability.DISCARD).lower())
        mime = main.effect_description(main.Effect.MIME)
        self.assertIn("discarded", mime)
        self.assertIn("discards",
                      main.Ability.usage(main.Ability.DRAW_TOOL))

    def test_back_to_deck_is_discard_and_deletion_is_destroy(self):
        self.assertIn("discards this card",
                      main.Action.description(main.Action.LANTERN, 1))
        self.assertIn("destroys this card",
                      main.Action.description(main.Action.REROLL, 1))
        self.assertIn("discard",
                      main.Action.description(main.Action.RECYCLING, 1).lower())
        for tool in (main.Tool.BRICK, main.Tool.GLOWSTICK, main.Tool.SPARK):
            with self.subTest(tool=main.Tool.name(tool)):
                self.assertIn("destroyed", main.Tool.description(tool))
        for tool in (main.Tool.MATCH, main.Tool.PRY_BAR,
                     main.Tool.SHEER_LUCK):
            with self.subTest(tool=main.Tool.name(tool)):
                self.assertIn("discarded back into the deck",
                              main.Tool.description(tool))
        self.assertIn("destroying",
                      main.Structure.description(main.Structure.SINKHOLE))
        self.assertIn("discarded",
                      main.Card.description(main.Card.TRASH_CAN))
        self.assertIn("destroyed",
                      main.Keyword.description(main.Keyword.CONSUME).lower())
        reusable = main.Keyword.description(main.Keyword.REUSABLE).lower()
        self.assertIn("discard", reusable)
        self.assertIn("destroy", reusable)
