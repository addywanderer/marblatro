"""A structure's top-left corner says which VERBS will open it.

User request: "in the top left corner of any structure, put an icon that shows
whether fixing, revealing, digging, or breaking will unlock it. if there are
multiple varbs, put multiple icons."

The chip is the language the +break/+fix/+dig/+reveal cards already speak: the
verb's own letter and colour, taken from the modifier rows those cards wear (see
Modifier.VERB_MODIFIERS / GLYPHS / TILE_COLORS), on a light plate so it reads on
every structure material. Which verbs a door answers is Structure.verbs, so the
chips can never disagree with the info box's "Opened by" row.
"""

import itertools

from tests.game_test_case import *


class VerbBadgeLayoutTests(GameTestCase):
    """Where the chips sit, and how many there are."""

    def _item(self, value):
        return main.StructureItem(value, 0)

    def _badges(self, value, size=main.GRID_SIZE):
        return main.ui.structure_verb_badges(self._item(value),
                                             pygame.Rect(0, 0, size, size))

    def test_every_verb_a_door_answers_to_gets_a_chip(self):
        for value in main.Structure.ORDER:
            with self.subTest(structure=main.Structure.name(value)):
                self.assertEqual([verb for verb, _plate in self._badges(value)],
                                 main.Structure.verbs(value))

    def test_a_door_with_two_ways_in_wears_two_chips(self):
        pit = [main.Verb.name(verb) for verb, _plate in self._badges(main.Structure.PIT)]
        mirror = [main.Verb.name(verb)
                  for verb, _plate in self._badges(main.Structure.MIRROR)]

        self.assertEqual(pit, ["dig", "reveal"])
        self.assertEqual(mirror, ["fix", "break"])
        # A one-verb door wears exactly one (see the sweep above for the rest).
        self.assertEqual(len(self._badges(main.Structure.VAULT)), 1)

    def test_the_chips_run_left_to_right_across_the_corner(self):
        badges = self._badges(main.Structure.GOLEM)
        plates = [plate for _verb, plate in badges]

        self.assertEqual(len(plates), 4)        # the Golem answers every verb
        self.assertEqual((plates[0].left, plates[0].top),
                         (main.ui.VERB_BADGE_INSET, main.ui.VERB_BADGE_INSET))
        for left, right in itertools.pairwise(plates):
            self.assertLessEqual(left.right, right.left)
        for plate in plates:
            self.assertLessEqual(plate.right, main.GRID_SIZE)
            self.assertLess(plate.bottom, main.GRID_SIZE // 2)

    def test_a_door_the_marble_opens_wears_no_chip(self):
        # A Bellows is opened by three marble strikes, not by a tool: no verb
        # opens it, so no chip promises one (see Structure.MARBLE_OPENS).
        self.assertEqual(main.Structure.verbs(main.Structure.BELLOWS), [])

        self.assertEqual(self._badges(main.Structure.BELLOWS), [])

    def test_a_tile_too_small_to_badge_draws_none(self):
        # Nothing is squeezed onto a rect that cannot hold a legible chip.
        self.assertEqual(self._badges(main.Structure.PIT, size=4), [])


class VerbBadgeDrawingTests(GameTestCase):
    """What the chip paints, and that it stays inside the tile."""

    def _tile(self, value, inset=0):
        surface = pygame.Surface((main.GRID_SIZE + 2 * inset,
                                  main.GRID_SIZE + 2 * inset))
        surface.fill((0, 0, 0))
        rect = pygame.Rect(inset, inset, main.GRID_SIZE, main.GRID_SIZE)
        main.ui.draw_structure(surface, main.StructureItem(value, 0), rect)
        return surface, rect

    def test_a_chip_is_painted_on_every_door_that_has_one(self):
        for value in main.Structure.ORDER:
            surface, rect = self._tile(value)
            item = main.StructureItem(value, 0)
            for verb, plate in main.ui.structure_verb_badges(item, rect):
                with self.subTest(structure=main.Structure.name(value),
                                  verb=main.Verb.name(verb)):
                    pixels = {tuple(surface.get_at((x, y)))[:3]
                              for x in range(plate.left, plate.right)
                              for y in range(plate.top, plate.bottom)}
                    self.assertIn(main.ui.VERB_BADGE_FILL, pixels)

    def test_each_chip_wears_its_verbs_own_colour(self):
        # The rim and the letter are the verb's colour — the same one the +verb
        # card for it wears, so the pair reads as one rule.
        for value in main.Structure.ORDER:
            surface, rect = self._tile(value)
            item = main.StructureItem(value, 0)
            for verb, plate in main.ui.structure_verb_badges(item, rect):
                colour = main.Modifier.tile_color(
                    main.Modifier.VERB_MODIFIERS[verb])
                with self.subTest(structure=main.Structure.name(value),
                                  verb=main.Verb.name(verb)):
                    pixels = {tuple(surface.get_at((x, y)))[:3]
                              for x in range(plate.left, plate.right)
                              for y in range(plate.top, plate.bottom)}
                    self.assertIn(colour, pixels)

    def test_the_letter_is_the_one_the_verb_cards_wear(self):
        # d / r / f / b — the marks a +dig / +reveal / +fix / +break card wears,
        # so a chip and the card that can use it are written the same way.
        for verb in main.Verb.ORDER:
            modifier = main.Modifier.VERB_MODIFIERS[verb]
            with self.subTest(verb=main.Verb.name(verb)):
                self.assertEqual(main.Modifier.glyph(modifier),
                                 main.Verb.name(verb)[:1])

    def test_only_a_door_with_verbs_gains_a_chip(self):
        # The badge pass runs for every structure; it is what it DRAWS that has
        # to follow the verbs. Swapping it out of the same door gives the answer
        # without hunting for the chip's colour in the art underneath it.
        for value, expected in ((main.Structure.PIT, True),
                                (main.Structure.BELLOWS, False)):
            with self.subTest(structure=main.Structure.name(value)):
                badged, _rect = self._tile(value)
                with mock.patch.object(main.ui, "draw_structure_verbs"):
                    bare, _rect = self._tile(value)
                self.assertEqual(self._pixel_hash(badged) != self._pixel_hash(bare),
                                 expected)

    def test_nothing_is_drawn_outside_the_tile(self):
        for value in main.Structure.ORDER:
            with self.subTest(structure=main.Structure.name(value)):
                surface, rect = self._tile(value, inset=6)
                outside = [(x, y)
                           for x in range(surface.get_width())
                           for y in range(surface.get_height())
                           if not rect.collidepoint(x, y)]
                self.assertTrue(all(tuple(surface.get_at(pos))[:3] == (0, 0, 0)
                                    for pos in outside))
