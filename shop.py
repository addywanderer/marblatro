"""The Shop: the shelf of offers, the item packs, and what is held on it.

The shelf's stock and its held cells live here; the price the player actually
pays (inflation, coupons, the shop's discount) is Game's business.
"""

import random

import pygame

import rolling
from components import (
    RESOURCE_PACK_FACTOR,
    Action,
    Card,
    Component,
    Effect,
    Modifier,
    Pack,
    Passive,
    Rarity,
    Scorer,
    Shape,
    Structure,
    Tool,
    block_price_for,
    magnitude_precision,
    pack_price,
    resource_points_for,
    tool_grant_pool,
    tool_pack_options,
)
from config import *
from items import (
    ActionItem,
    BlockItem,
    ItemPack,
    ModifierItem,
    PassiveItem,
    ResourceOption,
    StructureItem,
    ToolItem,
    make_card_item,
    offer_key,
)
from rolling import *


class Shop:
    """The board's offers: what stands on it, and where.

    There is no shop PANEL, and since the level took the structures over and the
    per-run packs were removed (user request: "add structures as part of the
    level. remove the remaining shop items (packs generated each run)") there is
    no shelf dealing anything either: a refresh empties the shelf and the level
    being played lays its own structures out (see Shop.refresh and
    Game._place_level_structures). What is left here is the offer bookkeeping the
    rest of the game still reads -- where an offer stands, whether a cell holds
    one -- plus the buying and hoarding paths a save from before the change can
    still use.
    """
    def __init__(self, rect, game=None):
        # The logical grid only: no panel is drawn at these coordinates.
        self.rect = pygame.Rect(rect)
        self.cols = rect[2] // GRID_SIZE
        self.rows = rect[3] // GRID_SIZE
        self.items = []
        # The pins the Hoard whole card has set (see Game._toggle_shop_lock): each
        # entry is the BOARD SQUARE of a structure no card may pull down at
        # random (see Game.hold_key). A list, so the ORDER the player pinned
        # things in survives and the last one pinned is the first to be released
        # when the card's cap falls.
        self.locked = []
        # The Game this shop belongs to, so an option can ask what the player
        # owns — the Showman card replaces options with copies of it (see
        # _showman_option) and Earthquake marks pack magnitudes up. None when a
        # shop is built on its own (in a test): nothing is owned and no card is
        # in play, so nothing is swapped.
        self.game = game
        self.refresh()

    def refresh(self):
        """Clear the shelf: nothing is sold any more.

        Structures are part of the LEVEL now (components.Level places them, see
        Game._place_level_structures) and the packs that used to be generated
        every run are gone (user request: "add structures as part of the level.
        remove the remaining shop items (packs generated each run)"). So a
        refresh -- which happens once per run -- empties the shelf, and the level
        that run plays lays its own structures out afterwards (see _begin_level).
        """
        # The LEVEL's structures are not the shelf's to clear: they are scenery
        # it laid out on its own squares (see Game._place_level_structures), and
        # a reroll that wiped them took the run's structures off the board.
        self.items = [item for item in self.items
                      if getattr(item, "is_level_structure", False)]
        self.locked = []

    def roll_shelf_offer(self, col, row, used=None):
        """One loose offer for the SHOP structure's counter (see Structure.SHOP).

        User request: "add a new structure, the 'shop'. when the right tool is
        used on it, it shows a pop-up with the original shop from before the game
        restructure: 10 items plus a reroll button." This is the shelf's ORIGINAL
        roller: a card, a scorer, a block, an action, an effect or a shape. Which
        KIND comes up is decided by its RARITY, like everything else a pool deals
        (user request: "make the frequency of everything in the collection change
        based on its rarity, including in the shop, in the same way that rarity
        affects frequency in packs today"): the kind is a pack TYPE, so it weighs
        what Pack.RARITIES says — the Common shapes most often, the Rare cards
        and actions least — and the item inside it is drawn by its own tier (see
        _offer_of). ``used`` keeps two offers of the counter apart, as it did on
        the shelf (see offer_key / OFFER_DUPLICATE_TRIES).

        _random_offer deals a STRUCTURE (a level's own scenery) and is left
        exactly as it was: this is the counter's roller, not the board's.
        """
        kinds = list(Pack.SHELF_KINDS)
        weights = rarity_weights(kinds, Pack.kind_rarity)
        # The Showman card can deal the player their own goods instead of the
        # shelf's: 1 in SHOWMAN_CHANCE of the counter's offers is a copy of a
        # random item they own (see _showman_option).
        swap = self._showman_option(col, row)
        if swap is not None:
            return swap
        offer = None
        for _ in range(OFFER_DUPLICATE_TRIES if used is not None else 1):
            source = random.choices(kinds, weights=weights, k=1)[0]
            offer = self._offer_of(source, col, row)
            key = offer_key(offer)
            if used is None or key is None or key not in used:
                if used is not None and key is not None:
                    used.add(key)
                break
        return offer

    def roll_pack_offer(self, col, row):
        """One PACK for the counter: a drawn type at a drawn size (see _roll_pack).

        The TYPE is drawn by its rarity (see Pack.RARITIES): the packs that hand
        over the ordinary things come up most, the card pack least.
        A SHAPE pack is never dealt (see Pack.DEALABLE: a block rolls its own
        shape now). A SIZE is not a collection entry and has no tier, so the
        four sizes are drawn flat — a size is what a pack is WORTH, not what it
        is.
        """
        return self._roll_pack(rarity_weighted_choice(Pack.DEALABLE, Pack.rarity),
                               random.choice(Pack.SIZE_ORDER),
                               col=col, row=row)

    def _bonus_cells(self):
        """The cells an offer may take past the two standard rows, in order.

        A save from before the shelf was emptied may hold more offers than the
        two standard rows take, so the rows below them are still addressed; they
        stop at the panel's own edges: an offer in a cell the panel does not have
        — past its bottom row, or in the column past its right edge — could be
        neither drawn nor clicked, so a shelf simply holds fewer.
        """
        return [(col, row) for row in range(SHOP_BONUS_ROW, self.rows)
                for col in range(1, self.cols)]

    def reseat(self):
        """Seat every offer in the cell THIS layout gives it, and say where.

        The shelf's cells belong to the layout, not to a save, and the layout can
        change under a save's feet: offers restored verbatim can land in cells
        this layout does not have — over the cash header, or off the panel's
        right edge. The offer's kind and its place in the row are what decide its
        cell (the same rule refresh deals by): the packs take the pack row, every
        other offer (a structure) the offer row, and anything past those two rows
        fills the rows below both. An offer the panel
        has no cell left for is DROPPED: a save written under an older shelf can
        hold more offers than this layout has places to put them, and one that
        cannot be seen or clicked is not worth keeping in the shelf.

        Returns {(old col, old row): (new col, new row)}, so a caller restoring
        more than the offers can move those along with the offers they hold.
        """
        moved = {}
        seated = []
        bonus = iter(self._bonus_cells())
        item_col = 1
        pack_col = SHOP_PACK_COL
        for item in self.items:
            is_pack = getattr(item, "kind", None) == "pack"
            if is_pack and pack_col < SHOP_PACK_COL + SHOP_PACK_SLOTS:
                cell = (pack_col, SHOP_PACK_ROW)
                pack_col += 1
            elif not is_pack and item_col <= SHOP_ITEM_SLOTS:
                cell = (item_col, SHOP_ITEM_ROW)
                item_col += 1
            else:
                cell = next(bonus, None)
                if cell is None:
                    continue
            moved[(item.col, item.row)] = cell
            item.col, item.row = cell
            seated.append(item)
        self.items = seated
        return moved

    @staticmethod
    def slot_key(item):
        """The shop PANEL cell an offer hangs in.

        The shelf deals nothing now, so this is only the panel's own addressing:
        the row's layout is fixed (a cell always sells the same KIND of thing),
        and a save stores the cells it once pinned (see save_system._save_data).
        What the Hoard card pins today is a structure's board square, not a
        panel cell (see Game.hold_key).
        """
        return (item.col, item.row)

    def _lock_cap(self):
        """How many offers may be held right now (see Game.shop_lock_cap).

        A shop built on its own (in a test) has no game to ask, so it holds
        nothing.
        """
        if self.game is None or not hasattr(self.game, "cards"):
            return 0
        return self.game.shop_lock_cap()

    def _showman_option(self, col=0, row=0):
        """A copy of a random item the player owns, when the Showman deals one.

        User request: "Make the 'showman' card do the following: 1 in 10 shop or
        pack options are replaced with a random item you own." The card is a
        TRANSFORMATION of what the shelf and the packs deal rather than a
        discount or a payoff: every option a shop counter rolls (see
        roll_shelf_offer) and every option a pack deals (see _roll_pack_option)
        asks here first, and with the chance the card's own magnitude carries
        (MAGNITUDES.SHOWMAN_CHANCE, 0.1 — user request: "for showman, instead of
        1 in 10, make it 0.1 and make 0.1 its magnitude") the option is not
        rolled at all — it becomes a COPY of one of the player's own items, so
        the card turns their build into the shelf's stock. The roll MISSES far
        more often than it hits, so the option it replaces is simply dealt as
        usual.

        None when there is nothing to swap: no game to ask (a shop built on its
        own in a test), no Showman card in play (see Game._has_card, so a card
        the run's trial disabled deals nothing), the roll missed, or the player
        owns nothing that could be offered (see Game._showman_copy).
        """
        game = self.game
        if game is None or not hasattr(game, "cards"):
            return None
        if not game._has_card(Card.SHOWMAN):
            return None
        chance = game.card_magnitude(Card.SHOWMAN, "chance")
        if chance <= 0 or random.random() >= chance:
            return None
        swap = game._showman_copy()
        if swap is not None:
            swap.col, swap.row = col, row
        return swap

    def _quake_factor(self):
        """The factor a pack's magnitudes are rolled at (see Card.EARTHQUAKE).

        Every pack option goes through the same roller a shelf offer used to,
        so this is where the card reaches the game now: a shop built on its own
        (in a test) has no game to ask, so it rolls at the plain average.
        """
        if self.game is None or not hasattr(self.game, "cards"):
            return 1.0
        return 1.0 + self.game.card_magnitude(Card.EARTHQUAKE, "bonus")

    def _quake(self, value, average):
        """One magnitude this roller rolls, raised by the Earthquake whole card.

        Earthquake makes every magnitude a PACK deals roll 10% higher (see
        EARTHQUAKE_MAGNITUDE_FACTOR); the shelf itself sells nothing, so a pack
        is the only place an offer is rolled at all. The roll is scaled HERE,
        once, as the offer is built — so a component or block gained while the
        card is owned keeps the raised number for good, and keeps it even if the
        card is later sold. The value is re-rounded to the precision a magnitude
        of its size means, the same rounding the roll itself used, so the raised
        number is as tidy as the rolled one.
        """
        factor = self._quake_factor()
        if factor == 1.0:
            return value
        return round(value * factor, magnitude_precision(average))

    def _quake_scorer(self, scorer):
        """A shop roll of a scorer amount, raised by Earthquake.

        The one roll Earthquake still makes by hand: a resource option is not an
        item and declares no magnitude slots, so its scorer amount is rolled here
        (see rolling.roll_item_magnitudes for the roll every ITEM gets).
        """
        return self._quake(roll_scorer_amount(scorer),
                           Scorer.DEFAULT_AMOUNT.get(scorer, 0))

    def _scorer_offer(self, scorer, col, row):
        """The shop offer for a drawn scorer.

        An ordinary scorer is sold as a scorer component, to be assembled onto
        a block the player builds. The Start and Finish scorers are run ROLES,
        so they are sold as ready-made blocks instead: a plain Rect with no
        effects, priced by block_price_for like any other block. A role is
        bought whole, never assembled onto someone else's physics.
        """
        if scorer in (Scorer.START, Scorer.FINISH):
            amount = Scorer.DEFAULT_AMOUNT.get(scorer, 0)
            shape, effects = role_block_parts(scorer, Shape.RECT, [])
            name = role_block_name(scorer, shape)
            return BlockItem(col, row, shape, Effect.NONE, scorer, amount,
                             block_price_for(shape, effects, scorer), name,
                             effects=effects)
        # The piece is built at the catalogue average and rolled by the door the
        # offer comes through (see _offer_of), which is what raises it for
        # Earthquake too. Its VERSION is rolled here, the same way a random
        # block's is (see rolling.random_scorer_extra_triggers): a v3 piece
        # assembles into a v3 block.
        return Component.scorer_component(
            scorer, col=col, row=row,
            trigger_limit=1 + rolling.random_scorer_extra_triggers())

    def _random_block_offer(self, col, row):
        """A ready-made block, rolled the way the shelf rolls one.

        Every part is drawn by RARITY (see component_weight), so a block's own
        chance is the product of its parts' weights — a Splitter block is far
        rarer than a plain wall. The BLOCK's own tier then weighs the whole roll
        (see below), so a dear block is rarer than a cheap one, item for item. A
        block has no effect 1/4 of the time (rolling.random_effect_count), and
        otherwise 1, 2, 3 ... effects on the geometric schedule, each drawn by
        its tier too. Any shape or scorer may turn up (a plain Rect block with no
        scorer is a legitimately useful wall) except that a block built around a
        run ROLE is always a plain Rect (see role_block_parts). The block is built
        at the catalogue averages and every magnitude it declares is rolled by the
        door the offer comes through (see _offer_of), exactly as a component's
        are, so Earthquake raises them (see _quake_factor).

        An item comes up as often as its RARITY says (see Rarity.WEIGHTS and
        rarity_weighted_choice), and a block is no exception: it is the one item
        with no catalogue entry to weight, so its own tier — its PRICE's tier, the
        codebase's one rarity rule (see Rarity) — is applied to the roll instead.
        A rolled block is KEPT with its tier's weight, so a Common block is always
        kept while a Legendary one is kept 1 roll in 5: in a block pack a
        Legendary block then turns up five times less often than a Common one,
        the same rule the cards follow (user request: "make items in packs with
        higher rarities occur less frequently in those packs, using the same
        frequency rule that has already been implemented in card rarities").

        The ONE roller for a random block: the shelf's offers, a generated
        structure and a block pack all deal the same blocks (see _random_offer
        and _roll_pack), so they can never drift apart.

        Its VERSION is rolled here too: a random block is v1, or arrives already
        RETRIGGERABLE — v2 RANDOM_BLOCK_V2_CHANCE of the time, v3 0.2 as often as
        that, and so on (see rolling.random_block_extra_triggers, user request:
        "the chance that a random block is v2 [is] 0.2"). The version is its
        trigger limit, so the block is simply built with the limit the roll gave.
        """
        item = None
        for _ in range(BLOCK_OFFER_TRIES):
            shape = roll_shape()
            effects = effect_sample(random_effect_count())
            scorer = component_choice(Component.SCORER, Scorer.SHOP_ORDER)
            shape, effects = role_block_parts(scorer, shape, effects)
            name = role_block_name(scorer, shape)
            price = block_price_for(shape, effects, scorer)
            # Its scorer and its effects are built at the catalogue average; the
            # door the offer comes through rolls every one of them (see
            # _offer_of), which is what raises them for Earthquake too.
            item = BlockItem(col, row, shape, Effect.NONE, scorer,
                             Scorer.DEFAULT_AMOUNT.get(scorer, 0), price, name,
                             trigger_limit=1 + random_block_extra_triggers(),
                             effects=effects)
            if random.random() < Rarity.weight(Rarity.from_price(price)):
                return item
        return item

    def _random_offer(self, col, row, used=None):
        """One shelf offer: a STRUCTURE, drawn by its RARITY.

        Structures are what the shelf shows now (user request: "replace shop
        items with structures"), and they are FREE (user request: "make all
        structures free"): one lies on the board, wearing no padlock, until a
        tool opens it where it is (see Structure / Game._apply_tool). A
        structure's tier IS its frequency (user request: "make the frequency of
        everything in the collection change based on its rarity"): the plainest
        doors — pits, pools, quarries — are Common and come up most, and the rift,
        which can deal anything any other door can, is Epic and comes up least
        (see Structure.RARITIES and rarity_weighted_choice). The odds used to be
        a table of their own (OFFER_WEIGHTS); there was never a reason for a
        structure's odds and its stripe to be two different numbers.

        ``used`` is the set of structure values already on this shelf: they are
        left out of the draw, so a shelf of five slots shows all three kinds
        before it repeats one (and repeats only because there is nothing left to
        deal).
        """
        # A level deals its OWN structures (see components.Level), so each level
        # offers a different set to open; a game with no level (a bare test game)
        # may deal any of them.
        allowed = self._level_structures()
        pool = [value for value in Structure.ORDER
                if allowed is None or value in allowed]
        pool = [value for value in pool if used is None or value not in used]
        if not pool:
            pool = list(Structure.ORDER)
        value = rarity_weighted_choice(pool, Structure.rarity,
                                       Structure.frequency)
        if used is not None:
            used.add(value)
        item = StructureItem(value, Structure.PRICES[value], col=col, row=row)
        rolling.roll_pack_structure_modifiers(item)
        return item

    def _level_structures(self):
        """The structures the level being played may deal (None = any of them).

        A level AUTHORED these (see components.Level.authored_structures), not
        just the four its run plans out: a bonus slot is a spare, and it may deal
        any kind the level knows — which is what makes the last level's shelf hold
        every structure in the game.
        """
        game = self.game
        level = game.current_level() if game is not None else None
        if level is None or not level.authored_structures:
            return None
        # An endless wave is random KINDS by definition (see components.Mode), so
        # a Picky structure in one may be any structure in the game rather than
        # only the four this run happened to roll.
        if getattr(level, "is_endless", False):
            return None
        return set(level.authored_structures)

    def _offer_of(self, source, col, row, parts_only=False):
        """One item of a PACK TYPE's goods, rolled and possibly NEGATIVE.

        The offer is dealt (see _deal_offer), its magnitudes are rolled (user
        request: "randomize the magnitudes of all items using the same
        distribution as is already implemented"; see rolling.roll_item_magnitudes
        — raised by Earthquake, see _quake_factor) and then it takes its one
        chance at the NEGATIVE modifier (user request: "make all items have a 3%
        chance to have the "negative" modifier"; see
        rolling.roll_negative_modifier): this is the one door every shelf offer,
        pack option and generated structure comes through, so every item the
        player can SEE has had the roll exactly once.
        """
        item = self._deal_offer(source, col, row, parts_only)
        rolling.roll_item_magnitudes(item, self._quake_factor())
        rolling.roll_negative_modifier(item)
        return item

    def _deal_offer(self, source, col, row, parts_only=False):
        """An offer of one PACK TYPE's goods, at this shop's rolls and prices.

        ``source`` is a components.Pack type (Pack.SHAPE, Pack.BLOCK, ...), NOT
        one of the Component kind strings: the one roller behind a shelf slot,
        every generated structure and every pack option, so a shape pack, a part
        pack
        and a random pack all deal exactly the shape a shelf slot would deal
        (see _random_offer and _roll_pack_option). A resource option is not a
        shelf item — points are not an item — so it is only ever dealt inside a
        pack (see _roll_resource_option).

        ``parts_only`` asks for a PART rather than whatever the source deals:
        only the scorer branch has anything whole in it (a run role, see
        _scorer_offer), so a part pack passes it to rule the roles out.

        The one source that is not a pack type is Pack.TOOL_KIND, the loose tool
        the counter sells (see _tool_offer): the Action Pack itself is gone
        (user request: "remove the cabinet structure and action pack"), and what
        the loose kind hands over is drawn from the combined TOOLS family — an
        old action or an old tool (user request: "make sure all items that give
        "actions" instead give tools").
        """
        if source == Pack.SHAPE:
            pool = [s for s in Shape.ORDER if s != Shape.RECT]
            value = rolling.rarity_weighted_choice(
                pool, lambda s: Rarity.of_kind(Component.SHAPE, s))
            return Component.shape_component(value, col=col, row=row)
        if source == Pack.EFFECT:
            pool = [e for e in Effect.ORDER if e != Effect.NONE]
            value = rolling.rarity_weighted_choice(
                pool, lambda e: Rarity.of_kind(Component.EFFECT, e))
            # Built at no strength and rolled by the door (see _offer_of).
            return Component.effect_component(value, col=col, row=row)
        if source == Pack.SCORER:
            pool = [s for s in Scorer.SHOP_ORDER if s != Scorer.NONE]
            if parts_only:
                # The run roles are not parts: they are bought as ready-made
                # blocks and cannot be assembled onto another block's physics
                # (see _scorer_offer), so a part pack never deals one while a
                # scorer pack still may.
                pool = [s for s in pool
                        if s not in (Scorer.START, Scorer.FINISH)]
            value = rolling.rarity_weighted_choice(
                pool, lambda s: Rarity.of_kind(Component.SCORER, s))
            return self._scorer_offer(value, col, row)
        if source == Pack.BLOCK:
            return self._random_block_offer(col, row)
        if source == Pack.CARD:
            # Duplicates are freely allowed: a card the player already owns is
            # just another card on the shelf (the one-copy rule is gone — user
            # request: "remove the one-copy rule").
            value = rolling.random_card_option_value()
            return make_card_item(value, col=col, row=row)
        if source == Pack.RESOURCE:
            return self._roll_resource_option()
        if source == Pack.TOOL_KIND:
            return self._tool_offer(col, row)
        # Anything else is a loose tool: a modifier or random type is dealt by
        # _roll_pack_option, which asks for the kind it hands over, so the one
        # thing that gets here is a pack an old save still holds from before the
        # ACTION pack was taken out (its type number is in no table now).
        return self._tool_offer(col, row)

    def _tool_offer(self, col, row):
        """One loose TOOL for the counter (see Pack.TOOL_KIND).

        User request: "make sure all items that give "actions" instead give
        tools (which is the combined group of the old actions, plus the old
        tools)". Every item in the TOOLS family is on offer — an old action or
        an old tool, held or not, since both are one-use goods — drawn from the
        combined pool by its own tier (see components.tool_grant_pool and
        Rarity.of_kind), so a plain Shovel or a cheap action comes up far more
        often than a Multi-Tool. The Action Pack is gone (user request: "remove
        the cabinet structure and action pack"), but the counter still sells one
        loose tool on its own now and then.
        """
        kind, value = rolling.rarity_weighted_choice(
            tool_grant_pool(), lambda entry: Rarity.of_kind(*entry))
        if kind == "action":
            item = ActionItem(value, Action.PRICES.get(value, 60),
                              version=rolling.random_action_version(value),
                              col=col, row=row)
        else:
            item = ToolItem(value, Tool.PRICES.get(value, 12), col=col, row=row)
        # An action or a tool does not come through _offer_of, so its own
        # magnitudes are rolled here, at the shop's roll (see
        # rolling.roll_item_magnitudes).
        return rolling.roll_item_magnitudes(item, self._quake_factor())

    def _roll_tool_option(self, used=None):
        """One option of a TOOL pack: an action, a tool or a passive item.

        User request: "add an item, 'concrete' ... add an item, 'brick' ... add an
        item, 'match'", then "make sure tool packs contain both actions and
        tools." These are the items a TOOL pack deals (see
        components.tool_pack_options), so the level's structures can hand over
        something to use up: an action, a brick to open a structure for free, a
        match to reveal one and draw for it, or a passive that simply pays.
        ``used`` keeps an option off the ones already dealt, exactly as every
        other pack does, and the draw is by RARITY, item for item (see
        rarity_weighted_choice): a cheap brick comes up far more often than the
        multi-tool.
        """
        pool = [entry for entry in tool_pack_options()
                if entry not in (used or ())]
        if not pool:
            pool = list(tool_pack_options())
        kind, value = rolling.rarity_weighted_choice(
            pool, lambda entry: Rarity.of_kind(*entry))
        if kind == "action":
            item = ActionItem(value, Action.PRICES.get(value, 60),
                              version=rolling.random_action_version(value))
        elif kind == "passive":
            item = PassiveItem(value, Passive.PRICES.get(value, 16))
        else:
            item = ToolItem(value, Tool.PRICES.get(value, 12))
        # An action, passive or tool is not dealt through _offer_of, so its
        # magnitude is rolled here, at the shop's roll (see
        # rolling.roll_item_magnitudes).
        return rolling.roll_item_magnitudes(item, self._quake_factor())

    def _roll_resource_option(self, used=None):
        """One resource pack option: points of a random resource scorer.

        The option is worth RESOURCE_PACK_FACTOR times what a trigger of that
        scorer banks, and the scorer's own magnitude is rolled here as it would
        be for a component (so Earthquake raises it — see _quake_scorer), which
        is what the player's "randomized just like their scorer" asks for: a
        Picky points at the default magnitude are worth 2 x 0.5 = one structure
        point, and a well-rolled one is worth more.

        ``used`` is what the pack has dealt so far: a scorer the pack has not
        shown YET is preferred, so a resource pack is a real choice between the
        four resources (a giga pack of six shows all four before it repeats
        one) rather than four draws that can all land on Rubbish. The draw
        itself is by RARITY like every other pack option (see
        rarity_weighted_choice), so the cheapest resource comes up most.
        """
        dealt = {key[1] for key in (used or ())
                 if isinstance(key, tuple) and key[:1] == ("resource",)}
        pool = [s for s in Scorer.RESOURCE_RATE if s not in dealt]
        if not pool:
            pool = list(Scorer.RESOURCE_RATE)
        option = None
        for _ in range(OFFER_DUPLICATE_TRIES):
            scorer = rolling.rarity_weighted_choice(
                pool, lambda s: Rarity.of_kind(Component.SCORER, s))
            amount = self._quake_scorer(scorer)
            points = RESOURCE_PACK_FACTOR * resource_points_for(scorer, amount)
            option = ResourceOption(scorer, amount, points)
            if used is None or offer_key(option) not in used:
                return option
        return option

    def _roll_modifier_option(self, used=None):
        """One option of a MODIFIER pack: a graft to pour onto one of your items.

        User request: "add 'modifier packs', which have modifiers in them." The
        pool is the grafts a pack may hand over (see Modifier.PACKABLE — the
        curses, the two tiers and the nine states a +BUFF card pours are not
        dealt: user request "if there is no difference between the dig gift ...
        and the +dig ... then remove the modifiers I mentioned because they are
        duplicates") and WHAT comes up is decided by its tier, exactly like every
        other pack's options (see Modifier.rarity / rarity_weighted_choice), so a
        Reusable is the ordinary find and a Version 2 the rare one. ``used``
        keeps an option off the ones the pack has already shown: it holds OFFER
        KEYS (see items.offer_key), which a graft's is ("modifier", kind).
        """
        pool = [modifier for modifier in Modifier.PACKABLE
                if ("modifier", modifier) not in (used or ())]
        if not pool:
            pool = list(Modifier.PACKABLE)
        value = rolling.rarity_weighted_choice(pool, Modifier.rarity)
        return ModifierItem(value, Modifier.PRICES.get(value, 0))

    def _roll_pack(self, pack_type, size, col=0, row=0):
        """Deal a pack: its size's options of its type (see _roll_pack_option)."""
        used = set()
        options = []
        for _ in range(Pack.options(size)):
            option = self._roll_pack_option(pack_type, used)
            if option is None:
                break
            options.append(option)
            key = offer_key(option)
            if key is not None:
                used.add(key)
        pack = ItemPack(pack_type, size, options, pack_price(pack_type, size),
                        col=col, row=row)
        rolling.roll_pack_structure_modifiers(pack)
        return pack

    def _roll_pack_option(self, pack_type, used):
        """One option of a pack: a PART or RANDOM pack deals a mixed bundle.

        A part pack deals any component part and a random pack deals anything
        any other pack might (see components.Pack.PART_SOURCES /
        RANDOM_SOURCES), while every other type deals its own goods; all of
        them go through the same roller a shelf offer does, so a card pack's
        cards obey the shop's ownership rule and a block pack's blocks are the
        shelf's own blocks. ``used`` keeps an option off the ones already dealt.

        WHAT comes up is decided by RARITY, item for item: every draw inside a
        pack is weighted by the item's tier (`rolling.rarity_weighted_choice`
        over the same `Rarity.WEIGHTS` ratio the shop uses), so a pack is mostly
        what its type deals cheapest and a Legendary is a find (user requests:
        "make the frequency of finding an item in a pack higher if it has a
        lower rarity" and "make the frequency of everything in the collection
        change based on its rarity"). A mixed pack's SOURCE is a kind, and a kind
        is a pack TYPE with a tier of its own, so the source comes up as often as
        its tier says too.
        """
        # The Showman card can deal the player their own goods: 1 in
        # SHOWMAN_CHANCE of a pack's options is a copy of a random item they own
        # rather than something the pack rolled (see _showman_option).
        swap = self._showman_option(0, 0)
        if swap is not None:
            return swap
        if pack_type == Pack.PART:
            source = rarity_weighted_choice(Pack.PART_SOURCES, Pack.rarity)
            # A part pack deals PARTS: its scorer draw is a piece, never a run
            # role (see _offer_of).
            parts_only = source == Pack.SCORER
        elif pack_type == Pack.RANDOM:
            source = rarity_weighted_choice(Pack.RANDOM_SOURCES,
                                            Pack.kind_rarity)
            parts_only = False
        else:
            source = pack_type
            parts_only = False
        if source == Pack.RESOURCE:
            return self._roll_resource_option(used)
        if source == Pack.TOOL:
            return self._roll_tool_option(used)
        if source == Pack.MODIFIER:
            # A modifier pack (and a random pack that came up a modifier pack)
            # deals grafts, which are not one of the shelf's goods: each one is
            # a ModifierItem (see _roll_modifier_option).
            return self._roll_modifier_option(used)
        for _ in range(OFFER_DUPLICATE_TRIES):
            option = self._offer_of(source, 0, 0, parts_only=parts_only)
            key = offer_key(option)
            if key is None or key not in used:
                return option
        return option

    def offer_at_cell(self, cell):
        """The offer lying on a board square, or None (see Game.ensure_board_cells).

        Offers are ITEMS on the board now (user request: "make each shop option
        an item ... allow shop items to be selected and moved around"), so the
        square — not a panel cell — is where an offer is found.
        """
        if cell is None:
            return None
        cell = tuple(cell)
        for item in self.items:
            if getattr(item, "board_cell", None) == cell:
                return item
        return None

    def is_offer(self, item):
        """True when ``item`` is one of the shelf's offers."""
        return any(item is offer for offer in self.items)

    def item_at(self, pos):
        """The offer lying on the board square under a screen position, or None."""
        if self.game is None:
            return None
        return self.offer_at_cell(self.game.screen_to_cell(pos))
