"""An item's COMMENT: the flavour line the info box shows under its name.

User request: "in an item's info box, put its comment italicized in quotes
directly under its name" — and then "I mean move it there, so delete the instance
of where it currently is". The line used to be the last row of the box ("Comment"
for a card or an action, "Note" for a structure); it is now the first thing under
the name, and no catalogue row carries it any more.
"""

from tests.game_test_case import *  # noqa: F401,F403


class CommentCase(GameTestCase):
    """The items the box is asked about, one per catalogue that has a comment."""

    def _card(self):
        return main.CardItem(main.Card.INFERNO, main.Card.PRICES[main.Card.INFERNO])

    def _action(self):
        value = main.Action.RECYCLING
        return main.ActionItem(value, main.Action.PRICES[value])

    def _tool(self):
        return main.ToolItem(main.Tool.SHOVEL, 0)

    def _structure(self):
        return main.StructureItem(main.Structure.ORACLE, 0)

    def _items(self):
        return [self._card(), self._action(), self._tool(), self._structure()]

    def _rect(self, item):
        return main.ui.info_box_rect(self.game, item, "board")

    def _name_bottom(self, item, rect):
        """Where the item's name ends and its comment begins."""
        top = rect.y + main.ui.INFO_BOX_INSET
        top += main.ui.info_badge_reserved_height(self.game, item)
        if main.ui.info_face_height(item):
            top += 52 + 10
        lines = self.game._wrap_text(self.game._item_name(item), self.game.font,
                                     main.ui.INFO_TEXT_MAX_WIDTH)
        return top + len(lines) * 26

    def _render(self, item, rect):
        """Draw the box onto a blank face and hand the face back."""
        surface = pygame.Surface((main.SCREEN_WIDTH, main.SCREEN_HEIGHT))
        surface.fill((0, 0, 0))
        game_screen = self.game.screen
        self.game.screen = surface
        try:
            main.ui.draw_item_info(self.game, item, "board", (-100, -100),
                                   rect=rect)
        finally:
            self.game.screen = game_screen
        return surface

    def _has_color(self, surface, rect, color):
        """True when a pixel of ``rect`` is painted exactly ``color``."""
        return any(surface.get_at((x, y))[:3] == color
                   for x in range(rect.left, rect.right)
                   for y in range(rect.top, rect.bottom))


class TheCommentIsReadTests(CommentCase):
    """Every catalogue's comment reaches the box, and no kind loses one."""

    def test_every_kind_with_a_comment_answers_with_it(self):
        expected = [(self._card(), main.Card.comment(main.Card.INFERNO)),
                    (self._action(), main.Action.comment(main.Action.RECYCLING)),
                    (self._tool(), main.Tool.comment(main.Tool.SHOVEL)),
                    (self._structure(),
                     main.Structure.comment(main.Structure.ORACLE))]
        for item, comment in expected:
            with self.subTest(kind=getattr(item, "kind", None)):
                self.assertTrue(comment)
                self.assertEqual(self.game._item_comment(item), comment)

    def test_a_block_has_no_comment_to_quote(self):
        # A block is built from parts and keeps no words of its own, and a token
        # keeps a block — so neither has anything to say under its name.
        block = main.Block(3, 4, shape=main.Shape.RECT,
                           scorer=main.Scorer.CHIPS_ADD)
        self.assertEqual(self.game._item_comment(block), "")
        self.assertEqual(self.game._item_comment(main.BlockItem(
            0, 0, main.Shape.RECT, main.Effect.NONE, main.Scorer.CHIPS_ADD,
            5, 10, "Built")), "")

    def test_the_comment_is_no_longer_a_row(self):
        # User request: "delete the instance of where it currently is" — the
        # card's "Comment" row, the action's "Comment" row and the structure's
        # "Note" row are all gone, and the text lives under the name instead.
        for item in (self._card(), self._action(), self._structure()):
            with self.subTest(kind=getattr(item, "kind", None)):
                labels = [label for label, _text in
                          self.game._describe_item(item)]
                self.assertNotIn("Comment", labels)
                self.assertNotIn("Note", labels)
                comment = self.game._item_comment(item)
                self.assertNotIn(comment, [text for _label, text in
                                           self.game._describe_item(item)])


class TheCommentIsDrawnUnderTheNameTests(CommentCase):
    """Where the line lands, in the italic face, in quotes."""

    def test_it_is_quoted_and_wrapped_in_the_italic_face(self):
        item = self._card()
        quoted = f'"{main.Card.comment(main.Card.INFERNO)}"'

        lines = main.ui.info_comment_lines(self.game, item)

        self.assertTrue(lines)
        self.assertEqual(" ".join(lines), quoted)
        self.assertEqual(lines,
                         self.game._wrap_text(quoted, self.game.italic_font,
                                              main.ui.INFO_TEXT_MAX_WIDTH))

    def test_the_italic_face_is_slanted_and_not_the_shared_one(self):
        # Pygame's italic is a flag on the font instance, so the comment needs a
        # face of its own: the shared small font has to stay upright.
        self.assertTrue(self.game.fonts["italic"].get_italic())
        self.assertFalse(self.game.small_font.get_italic())
        self.assertIsNot(self.game.italic_font, self.game.small_font)
        self.assertIs(main.ui.font("italic"), self.game.italic_font)

    def test_the_comment_is_painted_directly_under_the_name(self):
        # The comment has its own colour, so the pixels say exactly where the
        # line went: in the band between the name's last line and the box below
        # it with the comment, and nowhere at all without one.
        item = self._card()
        rect = self._rect(item)
        top = self._name_bottom(item, rect)
        band = pygame.Rect(rect.x, top,
                           rect.width, main.ui.info_comment_height(self.game,
                                                                   item))

        with_comment = self._render(item, rect)
        comment = self.game._item_comment
        self.game._item_comment = lambda _item: ""
        try:
            without_comment = self._render(item, rect)
        finally:
            self.game._item_comment = comment

        self.assertTrue(
            self._has_color(with_comment, band, main.ui.INFO_COMMENT_COLOR),
            "the comment is not drawn under the name")
        self.assertFalse(
            self._has_color(without_comment, band, main.ui.INFO_COMMENT_COLOR),
            "something else is drawn where the comment goes")

    def test_the_group_box_keeps_clear_of_it(self):
        # The group's box is still "directly under the name" — under the comment
        # that now sits there. The tier's tag is only under the name too when
        # the item has no card face to wear it beside.
        for item in self._items():
            with self.subTest(kind=getattr(item, "kind", None)):
                rect = self._rect(item)
                bottom = self._name_bottom(item, rect) + \
                    main.ui.info_comment_height(self.game, item)
                group = main.ui.group_badge_rect(self.game, item, rect)
                if group is not None:
                    self.assertGreaterEqual(group.top, bottom)
                tag = main.ui.rarity_tag_rect(self.game, item, rect)
                if tag is not None and not main.ui.info_face_height(item):
                    self.assertGreaterEqual(tag.top, bottom)

    def test_the_rows_start_below_it(self):
        item = self._card()
        rect = self._rect(item)

        rows = main.ui.info_description_rows(self.game, item, rect, "board")

        self.assertTrue(rows)
        self.assertGreaterEqual(
            rows[0][2],
            self._name_bottom(item, rect)
            + main.ui.info_comment_height(self.game, item))


class TheBoxIsMeasuredForItTests(CommentCase):
    """The comment costs the box its own lines, and no more than that."""

    def test_the_box_is_taller_by_exactly_the_comment(self):
        item = self._card()
        comment = self.game._item_comment
        own_height = main.ui.info_comment_height(self.game, item)
        tall = main.ui.info_layout(self.game, item, "board")[1]
        self.game._item_comment = lambda _item: ""
        try:
            short = main.ui.info_layout(self.game, item, "board")[1]
        finally:
            self.game._item_comment = comment

        self.assertGreater(own_height, 0)
        self.assertEqual(tall - short, own_height)

    def test_the_last_row_still_clears_the_box(self):
        for item in self._items():
            with self.subTest(kind=getattr(item, "kind", None)):
                rect = self._rect(item)
                rows = main.ui.info_description_rows(self.game, item, rect,
                                                     "board")
                self.assertLessEqual(rows[-1][2] + 17,
                                     rect.bottom - main.ui.INFO_BOX_INSET)

    def test_a_long_comment_is_wrapped_inside_the_box(self):
        # A comment longer than the box is wrapped rather than drawn out of it,
        # and the box grows by the wrapped height so nothing is clipped.
        item = self._card()
        long_text = "word " * 40
        comment = self.game._item_comment
        self.game._item_comment = lambda _item: long_text
        try:
            lines = main.ui.info_comment_lines(self.game, item)
            rect = self._rect(item)
            height = main.ui.info_layout(self.game, item, "board")[1]
        finally:
            self.game._item_comment = comment

        self.assertGreater(len(lines), 1)
        for line in lines:
            self.assertLessEqual(self.game.italic_font.size(line)[0],
                                 main.ui.INFO_TEXT_MAX_WIDTH)
        self.assertEqual(height, rect.height - 2 * main.ui.INFO_BOX_INSET)
