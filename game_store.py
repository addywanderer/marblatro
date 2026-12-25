"""The shop's counter: what a purchase costs, and what a pack hands over."""

import math

import collection
import rolling
import sounds
import ui
from components import (
    MATCH_GROUPS,
    Action,
    Card,
    Component,
    Effect,
    MarbleType,
    Modifier,
    Pack,
    Passive,
    Quality,
    Rarity,
    Scorer,
    Shape,
    Structure,
    Tool,
    Trial,
    magnitude_deviation,
    marble_rarity,
    match_group_card_meta,
    match_group_label,
    pack_price,
    paired_shape,
)
from config import *
from items import (
    BlockItem,
    make_card_item,
    roll_ball_pack,
    roll_marble_pack,
)
from rolling import *


class StoreMixin:
    """The shop's counter: what a purchase costs, and what a pack hands
    over."""


    def _record_component_purchases(self, item):
        """Count a purchase toward each component's permanent price.

        Buying a component directly counts that one component; buying a block
        counts every component it is made of (its shape, each effect, and its
        scorer), so buying blocks also pushes up the component prices.
        """
        if getattr(item, "kind", None) == "block":
            keys = [(Component.SHAPE, item.shape)]
            keys += [(Component.EFFECT, e) for e in item.effects]
            keys.append((Component.SCORER, item.scorer))
        elif getattr(item, "kind", None) in ("pack", "resource"):
            # A pack is not a component and its price does not climb, so buying
            # one counts toward nothing (see _buy_price); a resource option is
            # not bought at all.
            return
        else:
            keys = [(item.kind, item.value)]
        for key in keys:
            self.component_purchases[key] = self.component_purchases.get(key, 0) + 1

    def _inflation_factor(self):
        """The inflation trial's price multiplier: 1.5 while active, else 1.0.

        User request: "Make sure the 'inflation' trial increases shop prices."
        Every cash price the game charges reads it through _inflated: a counter
        offer (_buy_price), a pack's size step (_upgrade_price), an action's
        upgrade (Game._action_upgrade_cost), a reroll, a disassembly, a door's
        opening (_structure_cost) and a Board Unit. It reads ACTIVE_TRIAL, so a
        game with the trial system switched off never pays a surcharge for an id
        it is not playing (see Game.active_trial).
        """
        if self._has_trial(Trial.INFLATION):
            return 1.5
        return 1.0

    def _inflated(self, amount):
        """``amount`` rounded up to the nearest dollar under the inflation trial."""
        return int(amount * self._inflation_factor() + 0.5)

    def _buy_price(self, item):
        """Effective buy price for a shop item.

        A component's price rises permanently with every purchase of it — both
        direct buys and copies bought inside blocks. The increase is
        diminishing (a square-root curve), so each additional copy adds a
        smaller increment and prices climb more and more slowly. Rarity is
        unaffected: shop generation uses only the base COMPONENT_PRICES. The
        inflation trial raises the final price 50% on top. The price is only
        ever SHOWN on hover (see ui.info_layout), but it is always this number.
        """
        if getattr(item, "kind", None) in ("block", "card", "action", "pack"):
            return self._inflated(self._shop_discount(item.price))
        bought = self.component_purchases.get((item.kind, item.value), 0)
        base = self._shop_discount(item.price)
        return self._inflated(int(base * (1 + DUPLICATE_PRICE_INCREMENT * math.sqrt(bought))))

    def _shop_discount(self, amount):
        """A shop price after the Coupon card's discount.

        Coupon takes 25% off every shop OPTION — the components, blocks, cards
        and actions on offer. The inflation trial then applies on top (see
        _inflated).
        """
        discount = self.card_magnitude(Card.COUPON, "discount")
        if not discount:
            return amount
        return int(amount * max(0.0, 1.0 - discount))

    def _consume_shop_offer(self, item, keep_cell=False):
        """Take a bought offer off the shelf — it was never the player's stock.

        Every purchase removes its offer (user request: "buying anything in the
        shop unlocks it and deletes the locked shop item"): the shelf's slot
        stands empty until the next refresh, and no locked copy of what the player
        just bought is left lying on the board.

        ``keep_cell`` hands the offer over AS ITSELF — the bought card, action,
        component or block keeps the square it was lying on, so the padlock comes
        off exactly where the player was looking instead of the purchase appearing
        somewhere else (see _unlock_offer).
        """
        if item in self.shop.items:
            self.shop.items.remove(item)
        if not keep_cell and hasattr(item, "board_cell"):
            # The square it was lying on is free again: it was never owned.
            item.board_cell = None
        # A bought offer cannot be hoarded: its square stands empty, so the pin
        # it had (if any) is released with it.
        slot = self.hold_key(item)
        if slot is not None and slot in self.shop.locked:
            self.shop.locked.remove(slot)

    def _buy_shop_item(self, item):
        # A STRUCTURE is not for sale (user request: "make all structures free"):
        # it is the player's ITEM for the level it stands in (user request: "make
        # structures also a kind of item that the player owns as part of their
        # deck"), and a tool opens it where it lies (see _apply_tool), so a
        # right-click has nothing to buy — it says how to use it instead. This is
        # asked BEFORE the "already owned" door below, because a structure IS the
        # player's and a click on it should still explain itself.
        if getattr(item, "kind", None) == "structure":
            self._set_shop_message(
                f"{self._item_name(item)} is free — arm a tool on it and press S")
            return
        if self.owns_item(item):
            # The same offer, clicked twice before the shelf redrew: the first
            # click already bought it. One object is never owned twice (see
            # Game.owns_item), so the second click is not a purchase.
            return
        refusal = self._unique_refusal(item)
        if refusal is not None:
            # User request: "add a keyword, 'unique': the player can only obtain
            # one copy of this item." The offer stays on the shelf so the player
            # is not charged and loses nothing.
            self._set_shop_message(refusal)
            return
        price = self._buy_price(item)
        if self.cash < price:
            self._set_shop_message(f"Need ${price} for {item.name}")
            return
        # A PACK is an ITEM now (user request: "make packs a type of item that
        # open when the player selects one and presses 's'"): the purchase hands
        # over the pack itself, unlocked where it lies, and the player opens it
        # when they are ready (see _open_owned_pack). Buying one also reveals its
        # TYPE in the collection (its size is not part of the codex entry).
        if getattr(item, "kind", None) == "pack":
            self._discover_pack(item.pack_type)
            self._unlock_offer(item)
            self.cash -= price
            self._set_shop_message(f"Bought {item.name} — press S to open it")
            sounds.play_coin()
            return
        # The ERR 404 card is a joke: it never joins the card area itself —
        # buying it grants a random card instead.
        if getattr(item, "kind", None) == "card" and item.value == Card.ERR_404:
            # The joke card never joins the area itself: it grants a random card
            # instead, drawn from the cards the area can actually hold (Essence
            # and its missing slot included, see _card_capacity_for).
            pool = [v for v in rolling.prebuilt_card_pool()
                    if v != Card.ERR_404
                    and len(self.cards) < self._card_capacity_for(v)]
            if not pool:
                self._set_shop_message(f"You can only hold {self.max_cards} cards")
                return
            # Drawn by rarity, the same way a card pack deals one (see
            # Card.RARITIES): the joke card pays out a cheap card far more often
            # than a Legendary one.
            value = rarity_weighted_choice(pool, Card.rarity)
            # ERR 404 grants a different card, so it cannot be unlocked in place
            # itself; the card it pays out takes the tile's square instead.
            home = self.item_cell(item)
            granted = make_card_item(value)
            # A purchase is the player's own doing (see _player_changed).
            self._player_changed("something was bought")
            self._consume_shop_offer(item)
            self._adopt_card(granted)
            if home is not None and self.item_at_cell(home) is None:
                self.set_item_cell(granted, home)
            self.cash -= price
            self._discover_owned_card(value)
            self._set_shop_message(f"Bought card: {Card.name(value)}")
            sounds.play_coin()
            return
        # A card goes to the card area above the toolbox (max MAX_CARDS, one
        # fewer while Essence is owned), not the toolbox, and doesn't drive
        # component prices.
        if getattr(item, "kind", None) == "card":
            if len(self.cards) >= self._card_capacity_for(item.value):
                self._set_shop_message(f"You can only hold {self.max_cards} cards")
                return
            # The card is unlocked ON THE SPOT: it leaves the shelf (it was never
            # the player's stock) and takes the square the locked offer was lying
            # on, so the player can use it during this run (user request: "when
            # an item in the shop is bought, unlock that item on the spot").
            self._unlock_offer(item)
            self.cash -= price
            self._discover_owned_card(item.value)
            self._set_shop_message(f"Bought card: {item.name}")
            sounds.play_coin()
            return
        # An action goes to the action area (which holds any number of them —
        # see Game.max_actions) and doesn't drive component prices.
        if getattr(item, "kind", None) == "action":
            if len(self.actions) >= self.max_actions:
                self._set_shop_message(
                    f"You can only hold {self.max_actions} actions")
                return
            self._unlock_offer(item)
            self.cash -= price
            self._discover_action(item.value)
            self._set_shop_message(f"Bought action: {self._item_name(item)}")
            sounds.play_coin()
            return
        # A portal block is bought as a pair: two identical blocks that share a
        # fresh pairing number (they teleport marbles between each other). The
        # offer itself is the first half, unlocked where it lies; the second is
        # made beside it.
        if getattr(item, "kind", None) == "block" and item.has_effect(Effect.PORTAL):
            number = next_portal_number()
            self._unlock_offer(item)
            item.portal_number = number
            self._unlock_purchase(BlockItem(
                0, 0, item.shape, Effect.NONE, item.scorer,
                item.scorer_amount, item.price, item.name, portal_number=number,
                trigger_limit=getattr(item, "trigger_limit", 1),
                effects=item.effects,
                effect_amounts=getattr(item, "effect_amounts", None)))
            self._record_component_purchases(item)
            self._discover_block(item)
            self.cash -= price
            self._set_shop_message(
                f"Bought {item.name} (portal pair #{number})")
            sounds.play_coin()
            return
        # A Key/Lock block is bought as a matched pair too: the offer is the
        # bought half (it keeps its shape) and the second half is the other
        # shape, sharing a fresh key number. Both halves keep the offer's effects
        # and scorer.
        pair_shape = paired_shape(getattr(item, "shape", None))
        if getattr(item, "kind", None) == "block" and pair_shape is not None:
            number = next_key_number()
            self._unlock_offer(item)
            item.key_number = number
            self._unlock_purchase(BlockItem(
                0, 0, pair_shape, Effect.NONE, item.scorer,
                item.scorer_amount, item.price,
                f"{Shape.name(pair_shape)} {Scorer.name(item.scorer)}",
                key_number=number,
                trigger_limit=getattr(item, "trigger_limit", 1),
                effects=item.effects,
                effect_amounts=getattr(item, "effect_amounts", None)))
            self._record_component_purchases(item)
            self._discover_block(item)
            self._discover_component(Component.SHAPE, pair_shape)
            self.cash -= price
            self._set_shop_message(
                f"Bought {item.name} (key/lock pair #{number})")
            sounds.play_coin()
            return
        # A component or a plain block: the offer IS the purchase.
        self._unlock_offer(item)
        self._record_component_purchases(item)
        if getattr(item, "kind", None) == "block":
            self._discover_block(item)
        elif getattr(item, "kind", None) in ("tool", "passive"):
            # A tool or a passive is an item of its own, not a component: it
            # belongs in its own section, never in the components list.
            self._discover_tool_or_passive(item)
        else:
            self._discover_component(item.kind, item.value)
        self.cash -= price
        self._set_shop_message(f"Bought {item.name}")
        sounds.play_coin()

    def _unlock_offer(self, item):
        """Turn the shelf's own offer into the player's item, where it lies.

        Buying unlocks the tile the player clicked: the offer leaves the shelf —
        no locked copy of it is left anywhere — and keeps the board square it was
        lying on, so the thing that was padlocked is now the thing the player owns
        (user request: "buying anything in the shop unlocks it and deletes the
        locked shop item ... it should become unlocked, stay in the same place on
        the board as where it was bought, and no locked ... shop item should exist
        anymore").

        Which container it joins depends on what it is: a card and an action have
        a list of their own, everything else is a portable item. An offer that
        was never on the shelf (one a test hands over directly) simply gets its
        own square instead.
        """
        # Every purchase of the shelf's offers comes through here: what the
        # player is buying is theirs, and the marble cannot undo it — so a roll
        # still in flight gives way before the offer leaves the shelf (see
        # _player_changed).
        self._player_changed("something was bought")
        self._consume_shop_offer(item, keep_cell=True)
        kind = getattr(item, "kind", None)
        if kind == "card":
            item = self._adopt_card(item) or item
        elif kind == "action":
            self._adopt_action(item)
        elif self.item_cell(item) is None:
            self.toolbox.add(item)
            self.note_item_obtained()
        else:
            # It already stands on the square the player bought it on, so it only
            # has to join the inventory.
            self.toolbox.items.append(item)
            self.note_item_obtained()
        if getattr(item, "scorer", None) == Scorer.START:
            # A bought spare Start block stands BESIDE a Start block, not on the
            # shelf square it was offered on (user request: "make start blocks
            # that the player obtains be placed either to the left or right of an
            # existing start block"): it keeps the square it was bought on only
            # when that square already IS the seat (see _start_block_seat).
            seat = self._start_block_seat(self.ensure_board_cells(), moving=item)
            if seat is not None and seat != self.item_cell(item):
                self.set_item_cell(item, seat)
        return item

    def _unlock_purchase(self, item):
        """Seat an item a purchase MADE (a pair's second half) on the board.

        A portal or Key/Lock purchase makes a partner beside the offer the player
        clicked; the partner is a brand-new item, so it takes the first free
        square the way anything else the player gains does (see
        Game._on_item_gained).
        """
        self.toolbox.add(item)
        self.note_item_obtained()
        return item

    def _open_owned_pack(self, pack):
        """Open a pack the player OWNS (the S key).

        Packs are items now: buying one hands over the pack, and opening it is a
        separate, deliberate act (user request: "make packs a type of item that
        open when the player selects one and presses 's'"). The pack leaves the
        board as it opens — its options are what the player is choosing from —
        and the overlay holds the screen until the picks are made (see
        _click_pack / _keep_pack_option).
        """
        if pack is None or getattr(pack, "kind", None) != "pack":
            self._set_shop_message("Select a pack first")
            return False
        if not self.owns_item(pack):
            self._set_shop_message("You do not own that pack")
            return False
        if self.open_pack is not None:
            self._set_shop_message("Finish the open pack first")
            return False
        # The pack is about to be spent as it opens, which the marble cannot
        # undo: a roll still in flight gives way before it leaves the inventory
        # (see _player_changed).
        self._player_changed("a pack was opened")
        # The pack is spent as it opens: it is not scenery any more, its options
        # are. It is taken out of the inventory first so the layout cannot deal
        # it a square while the overlay is up.
        self._forget_item(pack)
        self.set_item_cell(pack, None)
        if self.toolbox.contains(pack):
            self.toolbox.remove(pack)
        self._apply_pack_modifiers(pack)
        self.open_pack = pack
        sounds.play_mech()
        self._set_shop_message(
            f"{self._item_name(pack)} — keep {pack.remaining} of "
            f"{len(pack.options)}  •  click SKIP to leave the rest")
        return True

    def _open_pack(self, pack, price):
        """Open a pack that is being BOUGHT (kept for the old call sites).

        The cash buys the pack, not the items inside it: the player then keeps
        what its size allows (see _click_pack / _keep_pack_option), and may skip
        the rest. Purchases hand the pack over as an item now (see
        _buy_shop_item), so this only charges and opens an offer handed in
        directly.
        """
        self._player_changed("a pack was opened")   # see _player_changed
        self.cash -= price
        self._consume_shop_offer(pack)
        self._apply_pack_modifiers(pack)
        self.open_pack = pack
        sounds.play_coin()
        self._set_shop_message(
            f"{self._item_name(pack)} (${price}) — keep {pack.remaining} of "
            f"{len(pack.options)}  •  click SKIP to leave the rest")

    def pack_option_at(self, pos):
        """Which option of the open pack a screen position is over, or None."""
        if self.open_pack is None:
            return None
        for index, rect in enumerate(ui.pack_option_rects(self)):
            if rect.collidepoint(pos):
                return index
        return None

    def _click_pack(self, pos):
        """Handle a click while a pack is open (see handle_events).

        Clicking an option keeps it, clicking REROLL deals its options again
        (paid, or free with a banked reroll) and clicking REROLL (CARD) does the
        same by spending a Reroll card the player holds (user request: "add
        rerolls to packs for the same price as in the shop"). Clicking SKIP takes
        nothing more and closes the pack. A click anywhere else — the board, the
        bar, the dimmed backdrop around the panel — does NOTHING: the pack waits
        until the player picks, rerolls or skips (user request: "when clicking
        outside of the pack option pop-up, don't close the pop-up"), so a stray
        click can no longer throw the rest of a paid pack away. The pack is
        closed for a pick only once nothing is left to pick: a mega pack stays
        open for its second choice.
        """
        reroll_rect = ui.pack_reroll_rect(self)
        if reroll_rect is not None and reroll_rect.collidepoint(pos):
            self._reroll_open_pack()
            return
        card_rect = ui.pack_reroll_card_rect(self)
        if card_rect is not None and card_rect.collidepoint(pos):
            self._reroll_open_pack_with_card()
            return
        if ui.pack_skip_rect(self).collidepoint(pos):
            self._close_pack()
            return
        index = self.pack_option_at(pos)
        if index is not None and index < len(self.open_pack.options):
            self._keep_pack_option(index)

    def _close_pack(self, message=None):
        """Close the open pack, leaving whatever was not kept behind.

        The SHAPE pop-up is cancelled the same way and builds nothing: there is
        no pack stock to leave behind (see _open_shape_pick).
        """
        pack = self.open_pack
        if pack is None:
            return
        self.open_pack = None
        if getattr(pack, "pack_type", None) == SHAPE_PICK_PACK:
            self._set_shop_message(
                message or f"{pack.name}: no shape picked — nothing built "
                            f"(press S to choose a block's shape)")
            return
        left = len(pack.options)
        if message is not None:
            self._set_shop_message(message)
        elif left:
            plural = "" if left == 1 else "s"
            self._set_shop_message(
                f"{pack.name}: left {left} option{plural} behind")
        else:
            self._set_shop_message(f"{pack.name}: everything kept")

    def pack_size_level(self, pack):
        """Where this pack sits on its own size ladder, and its top.

        Returns ``(index, count)`` — the pack's place in the ladder and how many
        rungs it has — so the UI and the upgrade both read one answer. An ITEM
        pack walks components.Pack.SIZE_ORDER (Normal -> Giga, see
        components.Pack.options/keep); a BALL pack walks its own ladder
        (config.BALL_PACK_MIN_SIZE .. BALL_PACK_MAX_SIZE), whose size IS the
        option count its marble packs deal (user request: "the higher the ball
        pack size, the more options it has, from 3-5").
        """
        if getattr(pack, "pack_type", None) == "ball":
            ladder = list(range(BALL_PACK_MIN_SIZE, BALL_PACK_MAX_SIZE + 1))
            size = getattr(pack, "size", BALL_PACK_BASE_SIZE)
            return (ladder.index(size) if size in ladder else 0, len(ladder))
        ladder = list(Pack.SIZE_ORDER)
        size = getattr(pack, "size", Pack.NORMAL)
        return (ladder.index(size) if size in ladder else 0, len(ladder))

    def pack_next_size(self, pack):
        """The size one paid step up from this pack is, or None at the top.

        A ball pack's top is its max level — 5 options AND two marbles kept — so
        nothing can be bought past it (user request: "this is a ball pack's max
        level").
        """
        if getattr(pack, "pack_type", None) == "ball":
            size = getattr(pack, "size", BALL_PACK_BASE_SIZE)
            if size >= BALL_PACK_MAX_SIZE:
                return None
            return size + 1
        return Pack.next_size(getattr(pack, "size", Pack.NORMAL))

    def pack_upgrade_cost(self, pack):
        """The cash one size step costs for this pack, or None at the top.

        An ITEM pack's step costs exactly what the bigger pack's own price costs
        extra (see items.pack_price), so the upgrade is priced like the goods it
        widens and follows the Inflation trial with everything else. A BALL pack
        has no price of its own — it is dealt, never sold — so its ladder is
        priced by config.BALL_PACK_UPGRADE_COSTS. The WHOLESALER card takes its
        discount off either ladder (user request: "wholesaler: pack size upgrades
        cost 25% less"), exactly as Coupon discounts the shelf.
        """
        next_size = self.pack_next_size(pack)
        if next_size is None:
            return None
        if getattr(pack, "pack_type", None) == "ball":
            return self._upgrade_price(BALL_PACK_UPGRADE_COSTS.get(
                getattr(pack, "size", BALL_PACK_BASE_SIZE), 0))
        rise = (pack_price(pack.pack_type, next_size)
                - pack_price(pack.pack_type, pack.size))
        return self._upgrade_price(max(1, int(rise)))

    def _upgrade_price(self, amount):
        """A size upgrade's price after the WHOLESALER card, then Inflation."""
        discount = self.card_magnitude(Card.WHOLESALER, "discount")
        if discount:
            amount = int(amount * max(0.0, 1.0 - discount))
        return self._inflated(amount)

    def _upgrade_pack_size(self):
        """Buy one size step for the selected pack (the bar's UPGRADE tile).

        User request: "the player can upgrade any pack's size for a certain
        price". The pack keeps everything that identifies it — its type, its
        rarity, its square — and re-deals its options at the bigger size, so an
        upgraded pack reads exactly like one that had been dealt that size in the
        first place. A BALL pack walks its own ladder: each step shows one more
        rarity, deals marble packs with one more option, and the top step (5)
        keeps TWO marbles from them. A pack the player does not own (a shelf
        offer) and a pack that is already open are refused, and nothing is spent.
        """
        pack = self.selected_toolbox_item
        if getattr(pack, "kind", None) != "pack":
            self._set_shop_message("Select a pack to upgrade")
            return False
        if self.is_shop_offer(pack) or not self.owns_item(pack):
            self._set_shop_message(
                f"{self._item_name(pack)} is not yours yet — buy it first")
            return False
        if self.open_pack is pack:
            self._set_shop_message("Finish picking from it first")
            return False
        next_size = self.pack_next_size(pack)
        if next_size is None:
            self._set_shop_message(f"{pack.name} is already at its top size")
            return False
        cost = self.pack_upgrade_cost(pack)
        if self.cash < cost:
            self._set_shop_message(f"Need ${cost} to upgrade {pack.name}")
            return False
        # A purchase the marble cannot undo: a roll still in flight gives way
        # before the cash leaves the wallet (see _player_changed).
        self._player_changed("a pack was upgraded")
        self.cash -= cost
        if getattr(pack, "pack_type", None) == "ball":
            # Every marble pack it can deal follows the new size, and the top of
            # the ladder keeps two marbles (see items.roll_ball_pack).
            bigger = roll_ball_pack(next_size)
            pack.options = bigger.options
            pack.keep = bigger.keep
            pack.size = bigger.size
        else:
            dealt = self.shop._roll_pack(pack.pack_type, next_size)
            pack.options = dealt.options
            pack.keep = Pack.keep(next_size)
            pack.size = next_size
            pack.price = pack_price(pack.pack_type, next_size)
            pack.name = f"{Pack.size_name(next_size)} {Pack.name(pack.pack_type)}"
        self._set_shop_message(
            f"{pack.name} is now size {pack.size} "
            f"({Pack.options(pack.size) if pack.pack_type != 'ball' else pack.size}"
            f" options, keep {pack.keep}) — ${cost}")
        sounds.play_coin()
        return True

    def pack_keep(self, pack):
        """How many options a pack lets the player keep (see Card.BULK_ORDER).

        The pack's own count — Pack.keep, set by its SIZE — plus
        MAGNITUDES.BULK_ORDER_KEEP for every Bulk Order the player owns, which is
        the one thing in the game that widens a pack. Every reader of "how many
        picks are left" asks this instead of the item's own field, so the shelf
        tile, the hover text, the pick message and the pack closing all agree.

        The SHAPE pop-up (see _open_shape_pick) is the one exception: it is one
        shape and one block, so it keeps exactly 1 whatever the player owns —
        Bulk Order widens a pack, not the blank S builds.
        """
        if getattr(pack, "pack_type", None) == SHAPE_PICK_PACK:
            return 1
        return int(pack.keep) + int(
            self.card_magnitude(Card.BULK_ORDER, "keep"))

    def pack_remaining(self, pack):
        """How many picks are still to be made from ``pack`` (see pack_keep)."""
        return max(0, self.pack_keep(pack) - int(pack.kept))

    def _keep_pack_option(self, index):
        """Keep one option of the open pack: it is granted, then removed.

        An option that cannot be taken right now (a full inventory, a full card
        area, a card already owned) is REFUSED and stays on the table, so the
        player can pick something else or skip it: nothing is ever lost to a
        full shelf, exactly as a refused conversion keeps its points banked.

        The SHAPE pop-up is a pack whose option is not kept but BUILT (see
        _open_shape_pick): its pick assembles the plain block with the shape
        chosen and closes the pop-up (see _pick_block_shape).
        """
        pack = self.open_pack
        self._apply_pack_modifiers(pack)
        option = pack.options[index]
        if getattr(pack, "pack_type", None) == SHAPE_PICK_PACK:
            self._pick_block_shape(option)
            return
        # What the player takes out of the pack is theirs, which the marble
        # cannot undo: a roll still in flight gives way before the item is
        # granted, so it lands on the board the reset handed back (see
        # _player_changed).
        self._player_changed("a pack option was kept")
        ok, message = self._receive_pack_item(option)
        if not ok:
            self._set_shop_message(message)
            return
        pack.options.pop(index)
        pack.kept += 1
        if self.pack_remaining(pack) <= 0 or not pack.options:
            left = len(pack.options)
            plural = "" if left == 1 else "s"
            message = (f"{message} — pack closed" if not left
                       else f"{message} — left {left} option{plural} behind")
            self.open_pack = None
        self._set_shop_message(message)

    # --- The SHOP structure's counter ---------------------------------------
    # User request: "add a new structure, the 'shop'. when the right tool is used
    # on it, it shows a pop-up with the original shop from before the game
    # restructure: 10 items plus a reroll button." The counter is the shelf the
    # game had before its levels took the structures over (see
    # Shop.roll_shelf_offer / roll_pack_offer): ten offers, bought for cash, and
    # a paid reroll. It is modal like an open pack — the overlay owns the
    # screen's clicks until it is closed — and it is NOT the board's shelf:
    # those structures stay exactly where the level laid them.
    def open_shop(self):
        """Open the SHOP structure's counter (see _apply_tool).

        The SHOPKEEPER card hands over its free reroll here (user request:
        "shopkeeper: the shop counter ... its first reroll each run is free"): the
        credit is run state through FREE_REROLLS_RUN_GAIN's own bookkeeping, so a
        run cannot carry it into the next one (see reset_run).

        THIS shop's reroll price is rolled here, once, and stays with the counter
        for as long as it is open (user request: "make that shop's reroll cost
        random in the same way. The reroll cost should stay the same for an
        individual shop, but may change across shops") — see refresh_cost.
        """
        self.shop_open = True
        self.shop_reroll_cost = rolling.roll_price(SHOP_REFRESH_COST)
        self.shop_offers = []
        self._deal_shop_offers()
        if self._has_card(Card.SHOPKEEPER):
            rerolls = int(self.card_magnitude(Card.SHOPKEEPER, "rerolls"))
            self.free_rerolls += rerolls
            self.free_rerolls_run_gain += rerolls
        sounds.play_coin()
        self._set_shop_message(
            f"The shop is open — {len(self.shop_offers)} offers, "
            f"${self.refresh_cost()} to reroll")

    def _deal_shop_offers(self):
        """Deal the counter: SHOP_STRUCTURE_OFFERS offers, fresh ones every time.

        SHOP_STRUCTURE_ITEMS loose offers (an effect, scorer, block, card or
        action, its kind drawn by that pack type's RARITY: see
        Pack.SHELF_KINDS) and
        SHOP_STRUCTURE_PACKS item packs, in that order, which is the order the
        overlay draws them in (see ui.shop_offer_rects). The SHOPKEEPER card adds
        its own offers on the end (user request: "the shop counter deals 2 more
        offers"), which is why the panel's height is worked out from what was
        dealt rather than from the count of a fresh counter.
        """
        self.shop_offers = []
        used = set()
        for index in range(SHOP_STRUCTURE_ITEMS):
            offer = self.shop.roll_shelf_offer(0, 0, used=used)
            self.shop_offers.append(offer)
        for _ in range(SHOP_STRUCTURE_PACKS):
            self.shop_offers.append(self.shop.roll_pack_offer(0, 0))
        extra = int(self.card_magnitude(Card.SHOPKEEPER, "offers"))
        for _ in range(extra):
            offer = self.shop.roll_shelf_offer(0, 0, used=used)
            self.shop_offers.append(offer)
        self._roll_offer_prices(self.shop_offers)
        return self.shop_offers

    def _roll_offer_prices(self, offers):
        """Roll each counter offer's PRICE around its catalogue price.

        User request: "for each shop, make each offer have a randomized price in
        the same way that effect magnitudes are randomized." So every deal of the
        counter — the first one, a paid reroll, a Reroll card's free refresh —
        prices its offers afresh with the magnitude draw (see rolling.roll_price),
        and each offer remembers the catalogue price it rolled from as
        ``base_price``: the tile and the info box show the difference under the
        price (red dearer, green cheaper), and a RE-roll of one offer can never
        compound the last roll.
        """
        for offer in offers:
            base = getattr(offer, "base_price", None)
            if base is None:
                base = getattr(offer, "price", 0) or 0
                offer.base_price = base
            offer.price = rolling.roll_price(base)
        return offers

    def offer_price_deviation(self, item):
        """How a counter offer's rolled price sits against the catalogue's.

        Returns the token the shop tile and the info box print under the price —
        "(+3)" when it rolled dearer, "(-4)" when it rolled cheaper, "" when it
        landed on the catalogue price (or was never rolled). The COLOUR is the
        price's own rule rather than a magnitude's: dearer is worse, so it is red
        (see ui._price_deviation_color).
        """
        base = getattr(item, "base_price", 0) or 0
        price = getattr(item, "price", 0) or 0
        if not base or not price or price == base:
            return ""
        return magnitude_deviation(base, price, precision=0).strip()

    def shop_reroll_deviation(self):
        """How THIS shop's reroll price sits against the normal one, as "(+2)".

        The counter's own price is rolled when it opens and kept (see open_shop /
        refresh_cost), so this token stays the same for as long as the shop is
        open — and is blank when the roll landed on the ordinary price.
        """
        if not self.shop_open:
            return ""
        rolled = getattr(self, "shop_reroll_cost", 0) or 0
        if not rolled or rolled == SHOP_REFRESH_COST:
            return ""
        return magnitude_deviation(SHOP_REFRESH_COST, rolled, precision=0).strip()

    def shop_offer_at(self, pos):
        """Which counter offer a screen position is over, or None."""
        if not self.shop_open:
            return None
        for index, rect in enumerate(ui.shop_offer_rects(self)):
            if rect.collidepoint(pos):
                return index
        return None

    def _click_shop_overlay(self, pos):
        """Handle a click while the counter is open (see handle_events).

        A click on an offer buys it (the purchase path is the shelf's own — see
        _buy_shop_item, so prices, discounts, duplicates and refusals all behave
        exactly as they did), a click on REROLL deals ten fresh offers for the
        cash (or a banked free reroll), a click on REROLL (CARD) does the same by
        spending a Reroll card the player holds, and a click anywhere else closes
        the counter.
        """
        index = self.shop_offer_at(pos)
        if index is not None:
            self._buy_shop_offer(index)
            return
        if ui.shop_reroll_rect(self).collidepoint(pos):
            self._reroll_shop_overlay()
            return
        card_rect = ui.shop_reroll_card_rect(self)
        if card_rect is not None and card_rect.collidepoint(pos):
            self._reroll_shop_with_card()
            return
        self.close_shop()

    def _buy_shop_offer(self, index):
        """Buy one offer of the counter; a bought offer leaves the counter."""
        if not 0 <= index < len(self.shop_offers):
            return False
        offer = self.shop_offers[index]
        cash = self.cash
        self._buy_shop_item(offer)
        bought = self.cash < cash or self.owns_item(offer)
        if bought and offer in self.shop_offers:
            self.shop_offers.remove(offer)
        return bought

    def _reroll_shop_overlay(self):
        """REROLL: ten fresh offers for the counter's price (or a free credit)."""
        if not self._pay_for_reroll("the counter"):
            return False
        self._deal_shop_offers()
        return True

    def _reroll_shop_with_card(self):
        """REROLL with a Reroll card: the counter refreshes for free, card spent."""
        return self._reroll_with_card("the counter", self._deal_shop_offers)

    # --- Rerolls ------------------------------------------------------------
    # User request: "add rerolls to packs for the same price as in the shop. make
    # the item 'reroll' also able to be used to refresh the shop and packs for
    # free, but destroy the item." So a reroll is ONE price and ONE word wherever
    # it happens: the counter and an open pack both deal their options fresh for
    # Game.refresh_cost() (or a banked free reroll), and both can be refreshed
    # for nothing by spending a REROLL CARD the player has in hand.
    def reroll_price_label(self):
        """The words on a reroll button: free when a reroll credit is banked."""
        if self.free_rerolls > 0:
            return "REROLL (FREE)"
        return f"REROLL ${self.refresh_cost()}"

    def reroll_card_item(self):
        """The REROLL card a free refresh would spend, or None.

        Only a card IN HAND counts: an action still waiting in the deck is not
        something the player can use (see Game.hand_items), so it is never spent
        behind their back.
        """
        for item in self.actions:
            if getattr(item, "value", None) != Action.REROLL:
                continue
            if self.item_cell(item) is not None:
                return item
        return None

    def can_reroll_with_card(self):
        """True when the player holds a REROLL card they could spend on a reroll."""
        return self.reroll_card_item() is not None

    def _pay_for_reroll(self, what):
        """Charge for rerolling ``what``: a banked free reroll first, then cash.

        The one price for the counter and for packs (user request: "for the same
        price as in the shop"), so a Fresh reroll or the Shopkeeper's free one is
        spent the same way in either place, and the Tesseract's growth is noted
        on the message (see _grow_tesseract). Returns True when it was paid.
        """
        if self.free_rerolls > 0:
            # A reroll the player pays for is their own doing: a roll still in
            # flight gives way before the credit is spent (see _player_changed).
            self._player_changed("a reroll was paid for")
            self.free_rerolls -= 1
            self.note_reroll_used()
            self._set_shop_message(
                f"Rerolled {what}{self._tesseract_reroll_note()}")
            sounds.play_coin()
            return True
        cost = self.refresh_cost()
        if self.cash < cost:
            self._set_shop_message(f"Need ${cost} to reroll {what}")
            return False
        self._player_changed("a reroll was paid for")   # see _player_changed
        self.cash -= cost
        self.note_reroll_used()
        self._set_shop_message(
            f"Rerolled {what} (${cost}){self._tesseract_reroll_note()}")
        sounds.play_coin()
        return True

    def _reroll_with_card(self, what, refresh):
        """Spend a REROLL card to reroll ``what`` for FREE, then run ``refresh``.

        User request: "make the item 'reroll' also able to be used to refresh the
        shop and packs for free, but destroy the item." The card leaves through
        the ordinary discard door — it is spent, not saved — unless it carries
        the REUSABLE modifier (see Game._discard_used_card), and nothing is
        charged: no cash, no free credit.
        """
        card = self.reroll_card_item()
        if card is None:
            self._set_shop_message("You have no Reroll card to spend")
            return False
        note = self._tesseract_reroll_note()
        # A card spent on the reroll is the player's own doing: a roll still in
        # flight gives way before the card is discarded (see _player_changed).
        self._player_changed("a Reroll card was spent")
        refresh()
        spent = self._discard_used_card(card)
        self.note_reroll_used()
        used = "it is used up" if spent else "it stays in hand"
        self._set_shop_message(
            f"Rerolled {what} for free — {used}{note}")
        sounds.play_coin()
        return True

    def _reroll_pack(self, pack):
        """Deal a pack's options again, at its own type and size.

        The pack keeps everything that identifies it — its type, its size, its
        name and its price — and only its OPTIONS change, exactly as if it had
        been dealt fresh (see _upgrade_pack_size, which re-deals the same way at
        a bigger size). The picks the player has already made stand: a reroll
        replaces what is still on the table, not what was taken from it.

        The SHAPE pop-up (see _open_shape_pick) is not a deal at all — every
        shape is always on the table — so there is nothing to reroll and its
        options are left exactly as they are.
        """
        if getattr(pack, "pack_type", None) == SHAPE_PICK_PACK:
            return pack
        if getattr(pack, "pack_type", None) == "ball":
            fresh = roll_ball_pack(getattr(pack, "size", BALL_PACK_BASE_SIZE))
            pack.options = fresh.options
            pack.keep = fresh.keep
        elif getattr(pack, "pack_type", None) == "marble":
            # A marble pack re-deals its OWN tier's pool at the option count and
            # pick count it was dealt with, so the rung of a ball pack's ladder it
            # came from is kept (see items.roll_marble_pack).
            fresh = roll_marble_pack(pack.rarity,
                                     options=getattr(pack, "size", None),
                                     keep=getattr(pack, "keep", None))
            pack.options = fresh.options
            pack.keep = fresh.keep
            pack.size = fresh.size
        else:
            dealt = self.shop._roll_pack(pack.pack_type,
                                         getattr(pack, "size", Pack.NORMAL))
            pack.options = dealt.options
        self._apply_pack_modifiers(pack)
        # The new options deal in again, exactly as the pack did when it opened
        # (see ui.pack_option_progress): the next frame restarts the clock.
        self._pack_anim_pack = None
        return pack

    def _reroll_open_pack(self):
        """The open pack's REROLL button: fresh options for the counter's price.

        The SHAPE pop-up offers no reroll (see _open_shape_pick): every shape is
        on the table already and nothing is charged.
        """
        pack = self.open_pack
        if pack is None:
            return False
        if getattr(pack, "pack_type", None) == SHAPE_PICK_PACK:
            return False
        if not self._pay_for_reroll(f"the {pack.name}"):
            return False
        self._reroll_pack(pack)
        return True

    def _reroll_open_pack_with_card(self):
        """REROLL with a Reroll card: the open pack refreshes for free.

        The SHAPE pop-up has nothing to refresh, so no card is spent on it (see
        _open_shape_pick).
        """
        pack = self.open_pack
        if pack is None:
            return False
        if getattr(pack, "pack_type", None) == SHAPE_PICK_PACK:
            return False
        return self._reroll_with_card(f"the {pack.name}",
                                      lambda: self._reroll_pack(pack))

    def close_shop(self):
        """Close the counter, leaving its offers (they die with the structure)."""
        if not self.shop_open:
            return
        self.shop_open = False
        self.shop_offers = []
        self._set_shop_message("The shop is closed")

    def _receive_pack_item(self, option):
        """Hand one pack option over. Returns (taken, message).

        The options a pack can deal are the same goods the shelf sells, but
        they are already paid for, so this grants them WITHOUT charging (see
        _buy_shop_item, which prices and charges as it goes). A portal or
        Key/Lock block arrives as its matched PAIR, exactly as buying one does,
        and an ACTION from any pack joins the action area like one bought from
        anywhere else, a card in hand to be used when the player wants it (user
        request: "make action packs not need their actions to be used on the
        spot").
        """
        kind = getattr(option, "kind", None)
        refusal = self._unique_refusal(option)
        if refusal is not None:
            # A UNIQUE item the player already has is refused like a full area
            # is: the option stays on the table (user request: "add a keyword,
            # 'unique': the player can only obtain one copy of this item").
            return False, refusal
        if kind == "resource":
            self._grant_resource_points(option.scorer, option.points)
            return True, (f"Banked {option.name} ({Scorer.name(option.scorer)} "
                          f"at {option.amount:g})")
        if kind == "card":
            if len(self.cards) >= self._card_capacity_for(option.value):
                return False, f"You can only hold {self.max_cards} cards — kept as an option"
            card = self._adopt_card(option)
            if card is None:
                return False, f"You can only hold {self.max_cards} cards — kept as an option"
            self._discover_owned_card(card.value)
            return True, f"Kept card: {card.name}"
        if kind == "action":
            # An action from ANY pack joins the action area, exactly as one
            # bought (user request: "make action packs not need their actions to
            # be used on the spot"): it is a card in hand to be used when the
            # player wants it, never fired by the pick. The area holds any number
            # of them, so the room check (kept here, as the card one is) always
            # passes (user request: "make the player able to have infinitely many
            # actions").
            if len(self.actions) >= self.max_actions:
                return False, f"You can only hold {self.max_actions} actions — kept as an option"
            self._adopt_action(option)
            self._discover_action(option.value)
            return True, f"Kept action: {self._item_name(option)}"
        if kind == "block":
            pair_shape = paired_shape(option.shape)
            if option.has_effect(Effect.PORTAL) or pair_shape is not None:
                number = (next_portal_number() if option.has_effect(Effect.PORTAL)
                          else next_key_number())
                second = (option.shape if option.has_effect(Effect.PORTAL)
                          else pair_shape)
                for shape in (option.shape, second):
                    half = BlockItem(
                        0, 0, shape, Effect.NONE, option.scorer,
                        option.scorer_amount, option.price, option.name,
                        portal_number=number if option.has_effect(Effect.PORTAL) else 0,
                        key_number=0 if option.has_effect(Effect.PORTAL) else number,
                        trigger_limit=getattr(option, "trigger_limit", 1),
                        effects=option.effects,
                        effect_amounts=getattr(option, "effect_amounts", None))
                    # A pair kept from a modified pack keeps its tier and marks
                    # on both halves, exactly as the single option wore them.
                    half.quality = Quality.of(option)
                    for modifier in Modifier.BLOCK_TRANSFER:
                        stacks = Modifier.stacks(option, modifier)
                        if stacks:
                            half.set_modifier_stacks(modifier, stacks)
                    self.toolbox.add(half)
                self.note_item_obtained(2)
                self._discover_block(option)
                # The pair's OTHER half carries a shape of its own (a Key/Lock
                # pair is two shapes), so it is revealed exactly as buying the
                # pair reveals it (see _buy_shop_item).
                self._discover_component(Component.SHAPE, second)
                return True, f"Kept {option.name} (pair)"
            # The inventory is unbounded: a kept block always has a place (the
            # panel if there is a free cell, else the stash — see Toolbox).
            self.toolbox.add(option)
            self.note_item_obtained()
            self._discover_block(option)
            return True, f"Kept {option.name}"
        if kind in ("tool", "passive"):
            # A one-shot tool or a passive item (see the TOOL pack): both are
            # ordinary items, so they join the inventory where the player can
            # pick them up -- and both are collection entries of their own.
            self.toolbox.add(option)
            self.note_item_obtained()
            self._discover_tool_or_passive(option)
            return True, f"Kept {option.name}"
        if kind == "modifier":
            # A GRAFT (see the MODIFIER pack): it joins the inventory like a
            # tool, because that is how it is used -- pick it up, pick the item
            # it should change, press S (see Game._apply_modifier_item). Its own
            # codex entry is the MODIFIER, not the pack it came out of.
            self.toolbox.add(option)
            self.note_item_obtained()
            self._discover_modifier(option.value)
            return True, (f"Kept {option.name} — select it and the item it should "
                          f"change, then press S")
        if kind == "pack":
            # A BALL PACK's pick is another pack (user request: "ball packs give
            # 1 of 5 options, where each option is a pack that contains marbles
            # of a different rarity"): it goes onto the board unopened, exactly
            # as a pack pulled out of a structure does, and the player opens it
            # with S when they want the marbles.
            self._adopt_pack(option)
            self._on_item_gained(option)
            return True, f"Kept {option.name} — select it and press S to open it"
        if kind == "marble":
            # The marbles themselves: they join the run's supply (see
            # Game.marbles_owned), not the inventory, and stand in the top bar's
            # COLUMN (see Game.sync_marble_column). One ROLL burns one marble
            # (see Game._spend_roll_marble), so the copies a pack deals are the
            # rolls it is worth. This is the only place the tray GROWS.
            #
            # The column holds MARBLE_COLUMN_CAPACITY marbles (user request: "the
            # column should be 15 marbles high, which is its capacity") and the
            # extra is WITHHELD, so a pick that cannot fit is refused outright
            # (the pack keeps the choice) and one that half fits keeps only what
            # fits — the overlay warns how many would be lost before the pick is
            # made (see ui.draw_pack_overlay). Satoru Gojo lifts the cap and
            # doubles the copies in one place each (see Game.marble_grant_count /
            # Game.marble_column_free), so nothing here knows about the card — and
            # an ENDLESS save's packs hand over half as many marbles (see
            # Game.marble_pack_grant), asked BEFORE the card's doubling so the
            # card still doubles what the pack really gives.
            copies = self.marble_grant_count(
                self.marble_pack_grant(max(1, int(option.amount))))
            free = self.marble_column_free()
            if free <= 0:
                return False, ("The marble column is full — 15 marbles is all "
                               "it holds")
            taken = min(copies, free)
            self.marbles_owned.extend([option.value] * taken)
            self.sync_marble_column()
            lost = copies - taken
            if lost:
                return True, (f"Kept {taken} of {copies}× {option.name} — the "
                              f"column is full ({lost} lost)")
            return True, (f"Kept {taken}× {option.name} at the bottom of the "
                          f"column — press T to roll it")
        # A component part (shape, effect or scorer): into the inventory.
        self.toolbox.add(option)
        self.note_item_obtained()
        self._record_component_purchases(option)
        self._discover_component(option.kind, option.value)
        return True, f"Kept {option.name}"

    def _discover_tool_or_passive(self, item):
        """Discover a kept tool or passive item; pop it up if it is new.

        The starters are already known (see collection.ALWAYS_DISCOVERED_TOOLS),
        so the only news here is a one-shot tool or a passive from a Tool Pack.
        """
        kind = getattr(item, "kind", None)
        if kind == "tool":
            if collection.discover_tool(item.value):
                self.note_collection_discovery()
                self._push_popup("New tool", Tool.name(item.value),
                                 (116, 208, 196))
        elif kind == "passive" and collection.discover_passive(item.value):
            self.note_collection_discovery()
            self._push_popup("New item", Passive.name(item.value),
                             (152, 152, 152))

    def _discover_modifier(self, value):
        """Discover a graft kept from a Modifier Pack; pop it up if it is new.

        The codex lists ONE entry per modifier KIND (see Game._collection_entries),
        so the first Break gift the player keeps is what reveals "Break Gift" —
        and the pack it arrived in is an entry of its own as well (see
        collection.discover_pack).
        """
        if collection.discover_modifier(value):
            self.note_collection_discovery()
            self._push_popup("New modifier", Modifier.title(value),
                             Modifier.tile_color(value))

    def _discover_structure(self, value):
        """Discover a structure the player has just opened; pop it up if new.

        A structure is discovered by OPENING one: the codex entry is what the
        opening hands over, so it is news the first time a tool goes into one.
        """
        if collection.discover_structure(value):
            self.note_collection_discovery()
            self._push_popup("New structure", Structure.name(value),
                             (170, 148, 126))

    def _discover_tray_marbles(self):
        """Discover the marble types the player is holding; pop up the new ones.

        The tray is what the player OWNS, and the marble at the bottom of the
        column has left the tray for this roll, so both are the player's marbles.
        Every way a marble arrives -- a marble pack, the Marble Bag, a loaded
        save -- ends in sync_marble_column (see game_runs), which calls this, so
        holding one is the single door that reveals a marble in the codex.
        """
        for value in list(self.marbles_owned) + [self.hole_marble]:
            if value is None or not collection.discover_marble(value):
                continue
            self.note_collection_discovery()
            self._push_popup("New marble", MarbleType.name(value),
                             Rarity.COLORS[marble_rarity(value)])

    def _discover_component(self, kind, value):
        """Discover a component in the collection; pop it up if it's new."""
        if not collection.discover_component(kind, value):
            return
        self.note_collection_discovery()
        if kind == Component.SHAPE:
            name, category = Shape.name(value), "shape"
        elif kind == Component.EFFECT:
            name, category = Effect.name(value), "effect"
        else:
            name, category = Scorer.name(value), "scorer"
        self._push_popup(f"New {category}", name, (120, 200, 255))

    def _discover_match_group(self, group):
        """Discover a match group (a shape group or an effect); pop it up if new.

        A card is built on a match group, and the codex lists the groups rather
        than all 832 (group x scorer) cards, so obtaining a card reveals the
        group it was built on — and its scorer, which is a component in its own
        right (the same two things a splittable card used to reveal).
        """
        index = MATCH_GROUPS.index(group)
        if collection.discover_match_group(index):
            self.note_collection_discovery()
            self._push_popup("New match group", match_group_label(group),
                             (140, 190, 190))

    def _discover_owned_card(self, value):
        """Discover an obtained card: its match group (or itself) and its scorer.

        A match-group card reveals the group it is built on plus its scorer (the
        codex tracks the 26 groups, not the 832 cards). A card that is not built
        on a group (Showman / Blueprint / ERR 404 / ...) reveals itself.
        """
        meta = match_group_card_meta(value)
        if meta is None:
            self._discover_card(value)
            return
        group, scorer = meta
        self._discover_match_group(group)
        self._discover_component(Component.SCORER, scorer)

    def _discover_block(self, item):
        """Discover every component that makes up a bought block."""
        self._discover_component(Component.SHAPE, item.shape)
        for effect in item.effects:
            self._discover_component(Component.EFFECT, effect)
        self._discover_component(Component.SCORER, item.scorer)

    def _discover_card(self, value):
        """Discover a bought card in the collection; pop it up if new."""
        if collection.discover_card(value):
            self.note_collection_discovery()
            self._push_popup("New card", Card.name(value), (255, 200, 80))

    def _discover_action(self, value):
        """Discover a bought action in the collection; pop it up if new."""
        if collection.discover_action(value):
            self.note_collection_discovery()
            self._push_popup("New action", Action.name(value), (200, 120, 255))

    def _discover_pack(self, pack_type):
        """Discover a bought pack TYPE in the collection; pop it up if new.

        The SIZE is not part of the entry (see collection.discover_pack), so
        buying a big card pack reveals the one Card Pack entry.
        """
        if collection.discover_pack(pack_type):
            self.note_collection_discovery()
            self._push_popup("New pack", Pack.name(pack_type), (150, 200, 160))

    def _discover_trial(self, trial):
        """Discover a beaten trial in the collection; pop it up if new."""
        if collection.discover_trial(trial):
            self.note_collection_discovery()
            self._push_popup("New trial", Trial.name(trial), (180, 120, 255))
