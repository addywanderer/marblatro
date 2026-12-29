"""Every item's rarity (see components.Rarity).

User request: "give all items a rarity."

ONE RULE: an item's tier is its PRICE's tier (`Rarity.from_price`, the bands in
`Rarity.BANDS`). Those are the bands `Card.RARITIES` was already authored on, and
the number every draw uses (`component_weight` is the part's tier weight), so an
item's stripe and its odds can never disagree. The kinds not priced one item at a
time say so themselves: a STRUCTURE is free (`Structure.RARITIES`), a PACK is
priced by its size (`Pack.RARITIES`) and a TRIAL has no price at all
(`components.TRIAL_RARITIES`). A block reads the tier of its
parts and a Spirit token the tier of the block it keeps.

The tier is shown where an item is described — a "Rarity" row in the sidebar
(under the item's own text, before its group) and a coloured tag in its codex
cell — so every item the player can own, buy or open says how rare it is.
"""

import itertools

from tests.game_test_case import *

TOLERANCE = 40  # how close a pixel must be to count as the tier's colour


def _priced_kinds():
    """(kind, {value: (name, price)}) for every kind whose tier IS its price."""
    parts = {}
    for (kind, value), price in components.COMPONENT_PRICES.items():
        label = {main.Component.SHAPE: main.Shape.name,
                 main.Component.EFFECT: main.Effect.name,
                 main.Component.SCORER: main.Scorer.name}[kind](value)
        parts.setdefault(kind, {})[value] = (label, price)
    return [
        ("card", {v: (main.Card.name(v), main.Card.PRICES[v])
                  for v in main.Card.ORDER}),
        ("action", {v: (main.Action.name(v), main.Action.PRICES[v])
                    for v in main.Action.ORDER}),
        ("tool", {v: (main.Tool.name(v), main.Tool.PRICES[v])
                  for v in main.Tool.ORDER}),
        ("passive", {v: (main.Passive.name(v), main.Passive.PRICES[v])
                     for v in main.Passive.ORDER}),
    ] + [(kind, rows) for kind, rows in parts.items()]


def _written_kinds():
    """(kind, values, name) for the kinds whose tier is written down instead."""
    return [
        ("structure", main.Structure.ORDER, main.Structure.name),
        ("pack", main.Pack.ORDER, main.Pack.name),
        ("trial", main.Trial.ORDER, main.Trial.name),
    ]


class ItemRarityTests(GameTestCase):
    """Every kind of item has a tier, and the tier is its price's tier."""

    def test_every_item_kind_has_a_tier(self):
        for kind, rows in _priced_kinds():
            self.assertTrue(rows, f"no {kind} to check")
            for value, (label, _price) in rows.items():
                with self.subTest(kind=kind, item=label):
                    tier = components.Rarity.of_kind(kind, value)
                    self.assertIsNotNone(tier, f"{label} has no rarity")
                    self.assertIn(tier, components.Rarity.ORDER)
        for kind, values, name in _written_kinds():
            for value in values:
                with self.subTest(kind=kind, item=name(value)):
                    tier = components.Rarity.of_kind(kind, value)
                    self.assertIsNotNone(tier, f"{name(value)} has no rarity")
                    self.assertIn(tier, components.Rarity.ORDER)

    def test_every_codex_entry_has_a_tier_a_trial_included(self):
        # Every entry the codex lists carries a tier (user request: "give all
        # items a rarity", and "give each trial a rarity"): a trial is a way to
        # play a run, so its tier is written down (see components.TRIAL_RARITIES)
        # instead of following a price, but it still has one and its cell wears
        # the tag.
        for kind, value, name, _desc, _has_icon, _seen in self.game._collection_entries():
            with self.subTest(entry=f"{kind}:{name}"):
                self.assertIsNotNone(components.Rarity.of_kind(kind, value))

    def test_the_bands_read_cheapest_first(self):
        # An item worth up to the band's ceiling is that tier; anything dearer
        # than the last ceiling is Legendary.
        bands = ((0, components.Rarity.COMMON), (28, components.Rarity.COMMON),
                 (29, components.Rarity.UNUSUAL),
                 (38, components.Rarity.UNUSUAL),
                 (39, components.Rarity.RARE), (44, components.Rarity.RARE),
                 (45, components.Rarity.EPIC), (47, components.Rarity.EPIC),
                 (48, components.Rarity.LEGENDARY),
                 (500, components.Rarity.LEGENDARY))
        for price, tier in bands:
            with self.subTest(price=price):
                self.assertEqual(components.Rarity.from_price(price), tier)
        # ...and the ceilings climb.
        ceilings = [ceiling for ceiling, _tier in components.Rarity.BANDS]
        self.assertEqual(ceilings, sorted(ceilings))

    def test_a_cards_tier_is_its_prices_tier(self):
        # The rule reproduces Card.RARITIES exactly, which is what lets one rule
        # cover every other kind too.
        for value in main.Card.ORDER:
            with self.subTest(card=main.Card.name(value)):
                self.assertEqual(
                    main.Card.rarity(value),
                    components.Rarity.from_price(main.Card.PRICES[value]))
        # A match-group card is Common whatever its group is priced at (the shop
        # draws the group card's tier by its group — see Card.RARITIES).
        self.assertEqual(components.Rarity.of_kind("match_group", 0),
                         components.Rarity.COMMON)

    def test_a_parts_tier_is_its_prices_tier(self):
        for (kind, value), price in components.COMPONENT_PRICES.items():
            label = {main.Component.SHAPE: main.Shape.name,
                     main.Component.EFFECT: main.Effect.name,
                     main.Component.SCORER: main.Scorer.name}[kind](value)
            with self.subTest(kind=kind, part=label):
                self.assertEqual(components.Rarity.of_kind(kind, value),
                                 components.Rarity.from_price(price))

    def test_the_effective_scorer_is_epic(self):
        # User request: "make the "effective" scorer have the "epic" rarity":
        # its price sits in the Epic band, so the one rarity rule says so too.
        self.assertEqual(
            components.Rarity.of_kind(main.Component.SCORER,
                                      main.Scorer.EFFECTIVE),
            components.Rarity.EPIC)

    def test_a_portal_is_rare(self):
        # User request: "Make portals have the 'rare' rarity." A portal is a
        # PAIRED effect (one purchase is two linked blocks), so it is priced into
        # the Rare band — which is also what makes it come up less often (see
        # Rarity.WEIGHTS).
        effect = main.Component.EFFECT
        self.assertEqual(components.Rarity.of_kind(effect, main.Effect.PORTAL),
                         components.Rarity.RARE)
        self.assertEqual(
            components.Rarity.from_price(
                main.COMPONENT_PRICES[(effect, main.Effect.PORTAL)]),
            components.Rarity.RARE)
        # ...and the band it sits in is really the rare one, not a neighbour's.
        price = main.COMPONENT_PRICES[(effect, main.Effect.PORTAL)]
        self.assertGreater(price, 38)     # dearer than the Unusual ceiling
        self.assertLessEqual(price, 44)   # no dearer than the Rare ceiling

    def test_the_dearer_items_of_a_kind_are_never_the_commoner_ones(self):
        # The rule has to READ as a rarity: nothing Common may cost more than
        # anything Unusual inside the same kind.
        for kind, rows in _priced_kinds():
            by_tier = {tier: [] for tier in components.Rarity.ORDER}
            for _value, (_label, price) in rows.items():
                by_tier[components.Rarity.of_kind(
                    kind, _value)].append(price)
            tiers = [tier for tier in components.Rarity.ORDER if by_tier[tier]]
            for lower, higher in itertools.pairwise(tiers):
                with self.subTest(kind=kind,
                                  lower=components.Rarity.name(lower),
                                  higher=components.Rarity.name(higher)):
                    self.assertLess(max(by_tier[lower]), min(by_tier[higher]))

    def test_a_pack_and_a_structure_write_their_tier_down(self):
        # Neither is priced one item at a time (a structure is free, a pack is
        # priced by its size), so each carries its own table — and each spreads
        # over more than one tier, or the label would say nothing.
        for kind, values, name, table in (
                ("structure", main.Structure.ORDER, main.Structure.name,
                 main.Structure.RARITIES),
                ("pack", main.Pack.ORDER, main.Pack.name, main.Pack.RARITIES)):
            with self.subTest(kind=kind):
                for value in values:
                    self.assertIn(value, table, f"{name(value)} has no row")
                self.assertGreaterEqual(len(set(table.values())), 3)
                self.assertIn(components.Rarity.COMMON, table.values())
                self.assertIn(components.Rarity.EPIC, table.values())

    # --- what an ITEM reads ------------------------------------------------

    def test_every_kind_of_item_instance_reports_its_tier(self):
        token_block = main.Block(0, 0, shape=main.Shape.RECT,
                                 scorer=main.Scorer.START, scorer_amount=1)
        items = {
            "card": (main.CardItem(main.Card.INFERNO,
                                   main.Card.PRICES[main.Card.INFERNO]),
                     components.Rarity.LEGENDARY),
            "action": (main.ActionItem(main.Action.FORESIGHT,
                                       main.Action.PRICES[main.Action.FORESIGHT]),
                       components.Rarity.LEGENDARY),
            "tool": (main.ToolItem(main.Tool.BRICK,
                                   main.Tool.PRICES[main.Tool.BRICK]),
                     components.Rarity.COMMON),
            "passive": (main.PassiveItem(main.Passive.CONCRETE, 16, amount=30),
                        components.Rarity.COMMON),
            # A pack names what it holds by its TYPE, not by a value.
            "pack": (main.ItemPack(main.Pack.RANDOM, main.Pack.NORMAL, [], 34),
                     components.Rarity.EPIC),
            "structure": (main.StructureItem(main.Structure.RIFT, 0),
                          components.Rarity.EPIC),
            "token": (main.ScorerToken(token_block, runs_left=None),
                      components.Rarity.LEGENDARY),
        }
        for label, (item, tier) in items.items():
            with self.subTest(kind=label):
                self.assertEqual(components.Rarity.of(item), tier)

    def test_a_block_wears_the_tier_of_its_parts(self):
        plain = main.Block(0, 0, shape=main.Shape.RECT,
                           scorer=main.Scorer.CHIPS_ADD, scorer_amount=6)
        role = main.Block(0, 0, shape=main.Shape.RECT,
                          scorer=main.Scorer.START, scorer_amount=1)
        self.assertEqual(components.Rarity.of(plain), components.Rarity.COMMON)
        self.assertEqual(components.Rarity.of(role), components.Rarity.LEGENDARY)
        # An item in hand reads the same, because it is the same parts.
        item = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                              main.Scorer.START, 1, 140, "Start Block")
        self.assertEqual(components.Rarity.of(item), components.Rarity.LEGENDARY)

    def test_the_levels_own_things_have_no_rarity(self):
        # They are not the player's items and have no price to be tiered by.
        prop = main.Block(0, 0, shape=main.Shape.RECT, scorer=main.Scorer.NONE)
        prop.is_level_prop = True
        enemy = main.Enemy(0, 0)
        for label, item in (("prop", prop), ("enemy", enemy),
                            ("cash readout", main.CASH_BREAKDOWN),
                            ("energy readout", main.ENERGY_READOUT),
                            ("nothing", None)):
            with self.subTest(thing=label):
                self.assertIsNone(components.Rarity.of(item))

    # --- what the player READS ---------------------------------------------

    def test_every_item_shows_its_tier_as_the_info_box_s_tag(self):
        # The tier is the TAG beside the card face (or under the name when the
        # item has none), not a row of the description (user request: "put an
        # item's rarity directly to the right of its card ui in the top of the
        # info pop-up, or right under its name").
        token_block = main.Block(0, 0, shape=main.Shape.RECT,
                                 scorer=main.Scorer.CHIPS_ADD, scorer_amount=6)
        items = {
            "card": main.CardItem(main.Card.INFERNO,
                                  main.Card.PRICES[main.Card.INFERNO]),
            "action": main.ActionItem(main.Action.FORESIGHT,
                                      main.Action.PRICES[main.Action.FORESIGHT]),
            "tool": main.ToolItem(main.Tool.MULTI_TOOL,
                                  main.Tool.PRICES[main.Tool.MULTI_TOOL]),
            "passive": main.PassiveItem(main.Passive.CONCRETE, 16, amount=30),
            "pack": main.ItemPack(main.Pack.CARD, main.Pack.NORMAL, [], 31),
            "structure": main.StructureItem(main.Structure.PIT, 0),
            "block": main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                                    main.Scorer.START, 1, 140, "Start Block"),
            "token": main.ScorerToken(token_block, runs_left=None),
        }
        for label, item in items.items():
            with self.subTest(kind=label):
                tier = components.Rarity.of(item)
                self.assertNotIn("Rarity", dict(self.game._describe_item(item)),
                                 f"a {label} still prints a rarity row")
                tag = main.ui.rarity_tag(self.game, item)
                self.assertEqual(tag, (components.Rarity.name(tier),
                                       components.Rarity.color(tier)))
                rect = main.ui.info_box_rect(self.game, item, "board")
                box = main.ui.rarity_tag_rect(self.game, item, rect)
                self.assertTrue(rect.contains(box), f"a {label}'s tag is outside")

    def test_the_tag_sits_beside_the_face_or_under_the_name(self):
        # A card wears its tier to the right of its card art; an item with no
        # art — a block, a part, a structure — wears it right under its name.
        card = main.CardItem(main.Card.INFERNO,
                             main.Card.PRICES[main.Card.INFERNO])
        card_rect = main.ui.info_box_rect(self.game, card, "board")
        face = pygame.Rect(card_rect.x + main.ui.INFO_BOX_INSET,
                           card_rect.y + main.ui.INFO_BOX_INSET, 40, 52)
        tag = main.ui.rarity_tag_rect(self.game, card, card_rect)
        self.assertGreaterEqual(tag.left, face.right)
        self.assertTrue(tag.bottom <= face.bottom + 1)

        block = main.BlockItem(0, 0, main.Shape.RECT, main.Effect.NONE,
                               main.Scorer.START, 1, 140, "Start Block")
        block_rect = main.ui.info_box_rect(self.game, block, "board")
        names = self.game._wrap_text(self.game._item_name(block), self.game.font,
                                     main.ui.INFO_TEXT_MAX_WIDTH)
        name_bottom = (block_rect.y + main.ui.INFO_BOX_INSET
                       + main.ui.info_badge_reserved_height(self.game, block)
                       + len(names) * 26)
        self.assertGreaterEqual(main.ui.rarity_tag_rect(
            self.game, block, block_rect).top, name_bottom)

    def test_the_codex_cell_has_no_tier_tag_for_any_kind(self):
        # User request: "In the collection, make each collection entry only show
        # the item's icon, nothing else." The tier is in the info box pop-up
        # (see test_every_item_shows_its_tier_as_the_info_box_s_tag), never as a
        # tag printed in the cell.
        self.game._unlock_entire_collection()
        entries = self.game._collection_entries()
        wanted = {}
        for index, (kind, _value, _name, _desc, _icon, _seen) in enumerate(entries):
            if kind in ("pack", "structure", "card", "trial") and kind not in wanted:
                wanted[kind] = index
        self.assertEqual(sorted(wanted), ["card", "pack", "structure", "trial"])

        class _SpyFont:
            def __init__(self, font):
                self._font = font
                self.rendered = []

            def render(self, text, *args, **kwargs):
                self.rendered.append(text)
                return self._font.render(text, *args, **kwargs)

            def __getattr__(self, name):
                return getattr(self._font, name)

        for index in wanted.values():
            kind, value = entries[index][0], entries[index][1]
            tier = components.Rarity.of_kind(kind, value)
            cell = main.ui.collection_entry_rect(index)
            self.game.collection_scroll = max(0, cell.top - 240)
            spy = _SpyFont(self.game.tiny_font)
            self.game.tiny_font = spy
            try:
                with mock.patch.object(main.ui, "draw_collection_icon") as draw:
                    main.ui.draw_collection(self.game)
            finally:
                self.game.tiny_font = spy._font
            cell = main.ui.collection_entry_rect(index)
            cell.y -= self.game.collection_scroll
            self.assertGreater(cell.top, 96, "the entry cannot be scrolled into view")
            self.assertLess(cell.bottom, main.SCREEN_HEIGHT - 90)
            drawn = [call for call in draw.call_args_list
                     if call.args[1] == kind and call.args[2] == value]
            with self.subTest(kind=kind, tier=components.Rarity.name(tier)):
                self.assertEqual(len(drawn), 1, f"no icon on the {kind} entry")
                self.assertNotIn(components.Rarity.name(tier), spy.rendered,
                                 f"a tier tag was printed on the {kind} entry")
