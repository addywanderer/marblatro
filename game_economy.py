"""Money and resources: the shelf's rerolls and held cells, the resource points
the Shreds/Rubble/Picky scorers bank, and the rewards those points buy."""

import random

import components
import rolling
import sounds
import ui
from blocks import Block
from components import (
    RESOURCE_THRESHOLD,
    Action,
    Card,
    Component,
    Effect,
    Pack,
    Rarity,
    Scorer,
    Shape,
    Tool,
    Trial,
    block_price_for,
    card_scorer,
)
from config import *
from items import (
    CASH_BREAKDOWN,
    ENERGY_READOUT,
    ActionItem,
    BlockItem,
    MarbleItem,
    ToolItem,
    make_card_item,
)
from rolling import *


class EconomyMixin:
    """Money and resources: the shelf's rerolls and held cells, the
    resource points the scorers bank, and the rewards they buy."""


    def _info_target_at(self, pos):
        """Return (item, source) at a position for the info sidebar, or (None, None).

        The info sidebar is shown for shop items, toolbox items, cards, blocks
        that are already placed in the marble box, and the shop's "Last run
        cash gained" readout (which breaks the run's earnings down). The two
        MODAL overlays own the hover while they are open, because what they show
        is what the player is choosing from: an open pack's options and the SHOP
        structure's counter offers (see Game.pack_option_at / shop_offer_at).
        """
        # The DECK overlay owns the hover while it is open: it is the only place
        # the items that are NOT on the board can be read out (see
        # Game.deck_item_at / ui.draw_deck_overlay).
        if self.deck_open():
            deck_item = self.deck_item_at(pos)
            if deck_item is not None:
                return deck_item, "deck"
        # An OPEN PACK owns the hover as well as the clicks: its options are
        # what the player is looking at, so the sidebar reads out the option
        # under the cursor (see _click_pack and ui.draw_pack_overlay).
        index = self.pack_option_at(pos)
        if index is not None and index < len(self.open_pack.options):
            return self.open_pack.options[index], "pack"
        # The SHOP structure's COUNTER is modal the same way (see
        # Game.shop_offer_at / ui.draw_shop_overlay), so an offer under the
        # cursor is read out by the sidebar: the counter is where the player
        # decides what to buy, and an offer is the same goods the shelf sells
        # (user request: "when hovering over a shop item, show that item's info
        # pop-up").
        if self.shop_open:
            offer_index = self.shop_offer_at(pos)
            if offer_index is not None and offer_index < len(self.shop_offers):
                return self.shop_offers[offer_index], "counter"
        # The cash readout is not an item, so it is checked first: hovering it
        # shows where the last run's dollars came from.
        if ui.last_run_cash_rect(self).collidepoint(pos):
            return CASH_BREAKDOWN, "cash"
        # The energy stat box is not an item either: hovering it says what the
        # run's energy is spent on and when it comes back (see
        # ui.draw_stat_boxes).
        if ui.energy_bar_rect(self).collidepoint(pos):
            return ENERGY_READOUT, "energy"
        # The marble COLUMN is a readout too: hovering a marble says what it
        # rolls like and what tier deals it (user request: the column is where
        # the save's marbles live now).
        marble_type = self.marble_at(pos)
        if marble_type is not None:
            return MarbleItem(marble_type), "tray"
        item = self.shop.item_at(pos)
        if item is not None:
            return item, "shop"
        # Every owned item stands on the board (see Game.ensure_board_cells), so
        # one lookup finds a block, a component, a card or an action alike.
        board_item = self.board_item_at(pos)
        if getattr(board_item, "is_enemy", False):
            # Hovering an enemy reads out the enemy (see _describe_item), not an
            # item the player owns -- it is not one.
            return board_item, "enemy"
        if board_item is not None:
            return board_item, "board"
        token = self.token_at(pos)
        if token is not None:
            return token, "tokens"
        return None, None

    def _v2_shelf_note(self):
        """Name any already-upgraded action a fresh shop has just shelved.

        Every action the shop offers is rolled for its version (see
        random_action_version), so roughly one in a hundred actions arrives
        already upgraded — a straight saving of that action's own upgrade price
        (see Game._action_upgrade_cost), and easy to
        miss among the shop's other tiles. The shelf sells structures, so the
        actions come from the counters that deal them (a pack's own options are
        read too, in case a pack ever hands one over), and the tile itself is
        gold-framed and tagged (see ui.draw_action). This appends the name to the
        reroll message so a player who does not read the shelves is still told.
        """
        upgraded = []
        for item in self.shop.items:
            options = getattr(item, "options", None)
            for option in options if options is not None else [item]:
                if (getattr(option, "kind", None) == "action"
                        and getattr(option, "version", 1) >= 2):
                    upgraded.append(option)
        if not upgraded:
            return ""
        names = ", ".join(self._item_name(i) for i in upgraded)
        # The saving is what each action's OWN upgrade would have cost (see
        # Game._action_upgrade_cost), so an Expansion found already upgraded is
        # worth its twenty-fold price.
        saving = sum(self._action_upgrade_cost(item) for item in upgraded)
        return (f" — {names} already upgraded "
                f"(a free ${saving})")

    def _clip_shop_locks(self):
        """Release hoarded items past what the player can hoard right now.

        The cap is the Hoard card count, so it falls when a Hoard is sold or
        cut by the Card cutter; the item pinned LAST gives way first, so what
        the player pinned first is what stays hoarded. Pins for items that are
        no longer owned are pruned first.
        """
        self._prune_hoard_pins()
        cap = self.shop_lock_cap()
        if len(self.shop.locked) > cap:
            del self.shop.locked[cap:]

    def _toggle_shop_lock(self, pos):
        """Hoard: hoard (or release) the item under the mouse.

        Returns True when the click was this card's business — the item is now
        hoarded, or released, or the player is told why it cannot be.
        Middle-click is this card's alone (user request: right-click BUYS an
        offer now), so nothing falls through to the board; a middle-click on an
        EMPTY square simply does nothing. A hoarded item cannot be destroyed or
        discarded for the rest of the level (see Game.is_hoarded).
        """
        item = self.item_at_cell(self.screen_to_cell(pos))
        if item is None:
            return False
        self._clip_shop_locks()
        target = self._hoard_target(item)
        if (getattr(item, "is_level_prop", False)
                or self.is_enemy_item(item)
                or not (self.owns_item(target)
                        or isinstance(item, Block))):
            self._set_shop_message(
                "Hoard only protects one of your own items")
            return True
        slot = self.hold_key(item)
        if slot is None:
            return False
        if slot in self.shop.locked:
            self.shop.locked.remove(slot)
            self._set_shop_message(
                f"Released {self._item_name(item)} — it can be destroyed or "
                "discarded again")
            return True
        cap = self.shop_lock_cap()
        if cap <= 0:
            self._set_shop_message(
                "Hoard protects one of your items from being destroyed or "
                "discarded — you do not own it")
            return True
        if len(self.shop.locked) >= cap:
            self._set_shop_message(
                f"Hoard is already holding {cap} item"
                f"{'' if cap == 1 else 's'} — release one first")
            return True
        self.shop.locked.append(slot)
        self._set_shop_message(
            f"Hoarding {self._item_name(item)} ({len(self.shop.locked)}/{cap})"
            " — it cannot be destroyed or discarded this level")
        sounds.play_mech()
        return True

    def _spawn_reroll_cards(self, count=1, run_granted=False, negative=False):
        """Put Reroll cards on the board: what every reroll mechanic hands over.

        User request: "make all reroll mechanics spawn this card on the board
        when triggered." There is no shop refresh to bank a free reroll for any
        more (the shelf is the level's own structures and the REFRESH button is
        gone), so a mechanic that used to grant a reroll grants the card that
        IS one: it takes a free square like any other action, so the player can
        aim it at a structure straight away.

        ``run_granted`` marks a card the RUN earned (a Fresh trigger): those are
        remembered so that a roll reset deals them back with
        it (see _take_back_run_rerolls). A card bought with cash (Brainstorm)
        is the player's whatever happens to the run.

        ``negative`` makes every card dealt wear the NEGATIVE modifier from the
        start, which is what a negative Dice Tower hands over (user request: "a
        negative dice tower would give negative rerolls"): the card is cursed
        by the ordinary negative-item door before it is adopted, so the normal
        negative roll never touches it a second time.

        The deal is ONE gain, however many cards it is: The One Die answers it
        once (see _settle_one_die_gain — the flag keeps the per-card door in
        _adopt_action quiet while the cards are being dealt).
        """
        made = []
        previous = getattr(self, "one_die_busy", False)
        self.one_die_busy = True
        try:
            for _ in range(max(0, int(count))):
                card = ActionItem(Action.REROLL, Action.PRICES[Action.REROLL])
                roll_item_magnitudes(card)
                if negative:
                    self._make_negative(card)
                self._adopt_action(card)
                self._discover_action(Action.REROLL)
                made.append(card)
        finally:
            self.one_die_busy = previous
        if not made:
            return made
        if run_granted:
            self.reroll_cards_run_gain.extend(made)
            # A card the RUN earned while a roll was in flight is part of that
            # roll, so R takes it back off the board (see _undo_roll_changes) —
            # the same rule the rest of the run's gains follow.
            for card in made:
                self._note_roll_granted(card)
        plural = "" if len(made) == 1 else "s"
        prefix = "negative " if negative else ""
        self._set_shop_message(
            f"{len(made)} {prefix}Reroll card{plural} — select one and a "
            "structure, then press S")
        sounds.play_coin()
        self._settle_one_die_gain(len(made))
        return made

    def reroll_card_count(self):
        """How many Reroll cards the player holds, waiting in the deck or in hand.

        The one count of "the rerolls you have" (see The One Die): a Reroll card
        is an ACTION the player owns (see _spawn_reroll_cards), so every one of
        them is in Game.actions — the ones waiting in the deck included, because
        the deck is the player's collection and a card in it can still be drawn
        and used (see Game.deck_items).
        """
        return sum(1 for item in self.actions
                   if getattr(item, "value", None) == Action.REROLL)

    # --- The One Die: the rerolls it takes and the ones it hands back -------

    def _one_die_answers(self):
        """How many copies of The One Die answer what has just happened (0 = none).

        The die answers events it did NOT cause: its own two-reroll swings go
        through the same doors every other reroll does (a card is gained through
        _adopt_action and lost through _discard_item), so they are made with
        ``one_die_busy`` set and the two hooks below skip them. Without that the
        rules would answer each other for ever — a gain would lose two, the loss
        would gain two, and so on.

        The count is the live copies (see Game._card_count), so the die stacks
        like every other whole card: two copies take four back and hand four
        over. A copy a Card cutter trial has silenced is not counted.
        """
        if getattr(self, "one_die_busy", False):
            return 0
        return self._card_count(Card.THE_ONE_DIE)

    def _settle_one_die_gain(self, gained):
        """The One Die takes two rerolls back for every one the player gains.

        User request: "When you gain a reroll, lose two rerolls." One gain (a
        deal of three cards, a pack's single card) is answered ONCE, so a Fresh
        card that hands over three costs two rather than six. Returns how many
        the die really took — it takes what is there, so gaining a reroll while
        holding none costs only that one.
        """
        copies = self._one_die_answers()
        if not gained or not copies:
            return 0
        lost = self._one_die_take(
            self.card_magnitude(Card.THE_ONE_DIE, "gain_cost"))
        if not lost:
            return 0
        self._set_shop_message(
            f"{self.shop_message} — {Card.name(Card.THE_ONE_DIE)} takes "
            f"{lost} back")
        return lost

    def _settle_one_die_loss(self, lost):
        """The One Die hands two rerolls back for one the player loses, at 10 or fewer.

        User request: "When you lose a reroll, gain two rerolls if you have 10
        rerolls or less." Read AFTER the loss (the card is already gone), which
        is what "have" means here: the count the player is left holding decides.
        Returns how many it dealt.
        """
        copies = self._one_die_answers()
        if not lost or not copies:
            return 0
        if self.reroll_card_count() > self.card_magnitude(Card.THE_ONE_DIE,
                                                          "cap"):
            return 0
        previous = getattr(self, "one_die_busy", False)
        self.one_die_busy = True
        try:
            made = self._spawn_reroll_cards(
                self.card_magnitude(Card.THE_ONE_DIE, "loss_gain"))
        finally:
            self.one_die_busy = previous
        # The deal sets its own message; name the card that dealt it.
        if made:
            self._set_shop_message(
                f"{self.shop_message} ({Card.name(Card.THE_ONE_DIE)})")
        return len(made)

    def _one_die_take(self, count):
        """Throw away up to ``count`` Reroll cards without the die answering.

        The cards leave through the ordinary discard door (see _discard_item),
        so the board and the action area stay consistent and the run counts
        them, but the die is busy for the duration: what it takes is not a LOSS
        the die may hand rerolls back for.
        """
        taken = 0
        previous = getattr(self, "one_die_busy", False)
        self.one_die_busy = True
        try:
            for item in list(self.actions):
                if taken >= count:
                    break
                if getattr(item, "value", None) != Action.REROLL:
                    continue
                if self._discard_item(item):
                    taken += 1
        finally:
            self.one_die_busy = previous
        return taken

    def _take_back_run_rerolls(self):
        """Undo the Reroll cards a discarded run dealt (see _spawn_reroll_cards).

        A roll reset throws the run's replay away, so what its Fresh hits handed
        over must not outlive it — the same rule the free rerolls it used to
        bank followed. A card the player has already USED is gone from the
        board, so only the ones still owned are taken back: spending is never
        un-spent. A run that was CONTINUE'd clears the ledger without coming
        here (see _continue_run), so a committed run keeps its cards.
        """
        for item in getattr(self, "reroll_cards_run_gain", ()):
            if not self.owns_item(item):
                continue
            if item in self.actions:
                self.actions.remove(item)
            self.assigned_toolbox_indexes.pop(item, None)
            self._forget_item(item)
        self.reroll_cards_run_gain = []

    def _refresh_shop(self):
        """Reroll the shelf — the PARKED shop refresh (see draw_shop's note).

        Nothing in the interface calls this any more: a reroll is the REROLL
        CARD now (see _action_reroll), which Fresh and Brainstorm deal onto the
        board, and the shelf only ever holds a level's own free structures
        anyway. It is kept because a save still carries the free_rerolls and
        reroll_discount it spends, and because a shop REFRESH is still how a
        test stocks a shelf.
        """
        if self.free_rerolls > 0:
            self.free_rerolls -= 1
            self.shop.refresh()
            self._trim_shop_for_trial()
            left = f" ({self.free_rerolls} left)" if self.free_rerolls else ""
            self._set_shop_message(f"Free reroll{left}{self._tesseract_reroll_note()}"
                                   f"{self._v2_shelf_note()}")
            return
        cost = self.refresh_cost()
        if self.cash < cost:
            self._set_shop_message(f"Need ${cost} to refresh the shop")
            return
        self.cash -= cost
        self.shop.refresh()
        self._trim_shop_for_trial()
        self._set_shop_message(f"Refreshed shop (${cost})"
                               f"{self._tesseract_reroll_note()}"
                               f"{self._v2_shelf_note()}")

    def refresh_cost(self):
        """The cash a counter reroll costs right now.

        The price was rolled when THIS shop opened (see open_shop) and stays with
        it, so one shop's reroll is cheap and the next one's dear (user request:
        "make that shop's reroll cost random in the same way. The reroll cost
        should stay the same for an individual shop, but may change across
        shops"). The inflation trial inflates it (see _inflated) and a legacy
        discount (see reroll_discount) scales it, rounded to the nearer dollar and
        never below $1. With no counter open — a pack's own reroll button on the
        board — the ordinary price is charged.
        """
        base = SHOP_REFRESH_COST
        if self.shop_open:
            base = getattr(self, "shop_reroll_cost", 0) or SHOP_REFRESH_COST
        cost = self._inflated(base) * self.reroll_discount
        return max(1, int(cost + 0.5))

    def _tesseract_reroll_note(self):
        """Grow the Tesseract bonus for this reroll; a note for the message.

        Called on every shop refresh (paid or free): while the Tesseract whole
        card is owned, its permanent xMult bonus grows by
        TESSERACT_REROLL_XMULT and the reroll message reports the new total so
        the growth is visible while the player rerolls.
        """
        return self._grow_tesseract()

    def _grow_tesseract(self):
        """One reroll has happened: Tesseract's permanent xMult grows.

        A reroll is the Reroll card now (see _action_reroll), so using one is
        what a Tesseract counts — the note is appended to the card's message so
        the growth is visible as it happens. Nothing happens without the card.
        """
        if not self._has_card(Card.TESSERACT):
            return ""
        self.tesseract_bonus += self.card_magnitude(Card.TESSERACT, "xmult")
        return f" — Tesseract x{self.tesseract_bonus:.1f}"

    def _trim_shop_for_trial(self):
        """Slim pickings: remove two random shop options for this run.

        The shelf deals nothing any more (the level owns the structures and the
        per-run packs are gone), so there is normally nothing to trim; the rule
        is kept for a save that still holds offers.

        Called wherever a shop and the run's trial meet: after every shop
        refresh (so each rerolled shop is two options lighter), when a run
        advances onto the fresh shop built for it (see _continue_run), when a
        trial is bought onto the shop already on screen (see
        _click_trial_display), and once at game start — the game's opening shop
        is built before that first run's trial is drawn, so an opening Slim
        pickings run has to shed its options here too (see reset_game). Any
        other trial (and trials switched off) leaves the shop alone, so all of
        those places can simply call this.
        """
        if not self._has_trial(Trial.SLIM_PICKINGS):
            return
        # A hoarded offer is left alone, and so is a structure the LEVEL put out:
        # trimming that one took the run's own structures off the board.
        free = [item for item in self.shop.items
                if not self.is_hoarded(item)
                and not getattr(item, "is_level_structure", False)]
        if len(free) > 2:
            for item in random.sample(free, 2):
                self.shop.items.remove(item)

    def _add_resource_points(self, scorer, amount=1):
        """Bank resource points for a Shreds/Rubble/Picky scorer.

        A trigger banks a FRACTION of a point (1/3 for Shreds, 1/2 for the
        others at the average magnitude — see components.resource_points_for),
        because one whole point is what a reward costs. Points earned during a
        run are held in this run's gain counters. They only move into the
        permanent bank — and convert into rewards — after a run (see
        _commit_resource_points). (Parts banks components separately — they
        are granted when the run is continued, see _continue_run — and Fresh
        grants its reroll immediately, so neither is handled here.)
        """
        if scorer == Scorer.SHREDS:
            self.shred_run_gain += amount * self.resource_point_multiplier()
        elif scorer == Scorer.RUBBLE:
            self.rubble_run_gain += amount * self.resource_point_multiplier()
        elif scorer == Scorer.PICKY:
            self.option_run_gain += amount * self.resource_point_multiplier()

    def resource_point_multiplier(self):
        """How much a banked resource point is worth right now.

        The product of Mass production's two bonuses: the factor bought for
        THIS RUN (v1, spent when the run's points are committed) and the
        permanent one (v2). Neither is applied to anything else — the points
        are what their scorers bank, multiplied here (see _add_resource_points).
        """
        return self.resource_gain_mult * self.resource_gain_bonus

    def _commit_resource_points(self):
        """Move this run's resource points into the bank and convert them.

        Called after a finished run. The run's points join the permanent bank,
        then every whole point converts into that scorer's reward (Shreds ->
        card, Rubble -> block, Picky -> a structure). A trigger banks a fraction
        of a point, so the leftover below a point stays banked for a future run;
        if a grant is refused (a full area), its point stays banked too.

        (The Ideas scorer banked its own third kind of point for a random
        action; it is out of the game — user request: "remove the "ideas"
        scorer and make sure all items that give "actions" instead give
        tools".)
        """
        self.shred_points += self.shred_run_gain
        self.shred_run_gain = 0
        # Mass production's run factor belongs to the run that just finished:
        # the points it tripled have been folded in above (and the permanent
        # factor, if any, stays).
        self.resource_gain_mult = 1.0
        self.rubble_points += self.rubble_run_gain
        self.rubble_run_gain = 0
        self.option_points += self.option_run_gain
        self.option_run_gain = 0
        self._convert_banked_points()

    def _convert_banked_points(self):
        """Spend every whole banked point on its scorer's reward.

        The one conversion loop, run both when a run's points are committed and
        when a resource PACK banks points mid-run (see _grant_resource_points),
        so a pack's points buy exactly what a trigger's points buy. Shreds pay
        a card, Rubble a block and Picky a PERMANENT STRUCTURE that every run
        generates afresh (user request: "make the 'picky' scorer reward a
        permanent new random structure generated every run instead of a new
        'shop slot'"); a refused grant leaves its points banked for next time.
        """
        cost = self._resource_cost()
        while self.shred_points >= cost and self._grant_random_card():
            self.shred_points -= cost
        while self.rubble_points >= cost and self._grant_random_block():
            self.rubble_points -= cost
        while self.option_points >= cost:
            self.option_points -= cost
            self.bonus_structures += 1
        # A structure won mid-run joins the run being played as well as every
        # run after it (see _refresh_bonus_structures).
        self._refresh_bonus_structures()

    def _grant_resource_points(self, scorer, points):
        """Bank resource points straight away, and convert what they buy.

        What a resource PACK's option does (see ItemPack): the points go into
        the PERMANENT bank — not this run's pending gains — and are converted at
        once, so keeping the option has its effect on the spot rather than at
        the end of the run. The three banks are the ones the scorers fill (see
        _add_resource_points), and the conversion is the same loop a finished
        run uses (see _convert_banked_points).
        """
        if scorer == Scorer.SHREDS:
            self.shred_points += points
        elif scorer == Scorer.RUBBLE:
            self.rubble_points += points
        elif scorer == Scorer.PICKY:
            self.option_points += points
        else:
            return
        self._convert_banked_points()

    def _resource_cost(self):
        """Points needed for one resource conversion, after the Factory card.

        Always ONE point, which is exactly what a trigger banks a fraction of.
        Factory ("resource conversions halve") needs half a point instead — a
        real half, since points are fractional now, so a 1/2-point Rubble
        trigger converts on its own.

        A Factory whose factor rolled away to nothing (or below) costs the
        ordinary whole point: a conversion that asked for no points at all would
        convert the run's points for ever (see _convert_banked_points, which
        spends the cost in a loop), and a magnitude is rolled now (see
        rolling.roll_item_magnitudes) so it may land there.
        """
        if not self._has_card(Card.FACTORY):
            return RESOURCE_THRESHOLD
        factor = self.card_magnitude(Card.FACTORY, "factor")
        if factor <= 0:
            return RESOURCE_THRESHOLD
        return RESOURCE_THRESHOLD * factor

    def _grant_random_component(self):
        """Grant a random shape/effect/scorer component to the toolbox.

        The KIND is drawn flat (a conversion hands over a part, and which of the
        three it is is the one thing its pool does not tier — the kinds are not
        items), while the part itself is drawn by its RARITY, exactly as a pack
        deals one (user request: "make the frequency of everything in the
        collection change based on its rarity").
        """
        kind = random.choice([Component.SHAPE, Component.EFFECT, Component.SCORER])
        if kind == Component.SHAPE:
            value = component_choice(Component.SHAPE, Shape.ORDER)
            item = Component.shape_component(value)
        elif kind == Component.EFFECT:
            value = component_choice(Component.EFFECT, Effect.ORDER)
            item = Component.effect_component(value)
        else:
            # Run roles are never handed out as components — the shop sells
            # them as ready-made Rect blocks, and Parts keeps to that rule.
            pool = [s for s in Scorer.SHOP_ORDER if s not in (Scorer.START, Scorer.FINISH)]
            value = component_choice(Component.SCORER, pool)
            # A conversion's scorer piece rolls its version exactly as a dealt
            # one does (see rolling.random_scorer_extra_triggers).
            item = Component.scorer_component(
                value,
                trigger_limit=1 + rolling.random_scorer_extra_triggers())
        # A granted part rolls its magnitudes exactly as a pack's does (see
        # rolling.roll_item_magnitudes).
        roll_item_magnitudes(item)
        self.toolbox.add(item)
        self.note_item_obtained()
        # A conversion hands a part over just as a pack does, so it is revealed
        # in the collection here too: without this, a part the player only ever
        # got from Shreds/Rubble/Ideas stayed "???" for good.
        self._discover_component(kind, value)
        self._set_shop_message(f"Converted a component: {item.name}")
        sounds.play_coin()
        return True

    def _grant_random_card(self):
        """Grant a random card to the card area (see _draw_random_card_value)."""
        value = self._draw_random_card_value()
        if value is None:
            self._set_shop_message(f"You can only hold {self.max_cards} cards — card withheld")
            return False
        card = self._adopt_card(make_card_item(value))
        if card is None:
            self._set_shop_message(f"You can only hold {self.max_cards} cards — card withheld")
            return False
        self._discover_owned_card(card.value)
        self._set_shop_message(f"Converted a card: {card.name}")
        sounds.play_coin()
        return True

    def _draw_random_card_value(self, exclude=()):
        """A random card value for a grant, or None when none can be drawn.

        Duplicates are freely allowed now (the one-copy rule is gone — user
        request: "remove the one-copy rule"), so what is left out is the joke
        card, a card the area has no room for, an ADVENTUROUS card in an ENDLESS
        save, and anything in ``exclude`` — which is how a Cleansweep keeps its
        OWN cards apart (one sweep never sweeps two of the same card; see
        _action_cleansweep).
        """
        if len(self.cards) >= self.max_cards:
            return None
        pool = self._card_grant_pool(exclude)
        if not pool:
            pool = self._card_grant_pool()
        if not pool:
            return None
        # Drawn by rarity (see Card.RARITIES): the cheap utility cards come up
        # most and a Legendary is a find, the same rule a card pack follows.
        return rarity_weighted_choice(pool, Card.rarity)

    def _grant_random_block(self):
        """Grant a random block (like a shop block) to the toolbox.

        Every part is drawn by its RARITY (see roll_shape / component_choice /
        effect_sample), so a conversion hands over the same blocks a block pack
        does — the shape through the one roller a built or offered block uses.
        """
        shape = roll_shape()
        count = random_effect_count()
        effects = effect_sample(count)
        scorer = component_choice(Component.SCORER, Scorer.SHOP_ORDER)
        shape, effects = role_block_parts(scorer, shape, effects)
        name = role_block_name(scorer, shape)
        # Built at the catalogue averages and rolled like any block the shop
        # deals (see rolling.roll_item_magnitudes) — its VERSION included: a
        # random block is v1, or arrives already retriggerable (see
        # rolling.random_block_extra_triggers, user request: "the chance that a
        # random block is v2 [is] 0.2").
        item = BlockItem(0, 0, shape, Effect.NONE, scorer,
                         Scorer.DEFAULT_AMOUNT.get(scorer, 0),
                         block_price_for(shape, effects, scorer), name,
                         trigger_limit=1 + random_block_extra_triggers(),
                         effects=effects)
        roll_item_magnitudes(item)
        self.toolbox.add(item)
        self.note_item_obtained()
        self._discover_block(item)
        self._set_shop_message(f"Converted a block: {name}")
        sounds.play_coin()
        return True

    def random_tool_pool(self):
        """Everything a random TOOL grant may hand over: the actions AND the tools.

        User request: "make sure all items that give "actions" instead give
        tools (which is the combined group of the old actions, plus the old
        tools)". Group.TOOLS is one family (see Group.KINDS: an action and a
        tool), so a grant that used to draw from Action.ORDER alone now draws
        from the whole family. The pool itself lives in components (see
        components.tool_grant_pool, which the SHOP counter's loose shelf draws
        from too), and the draw is by RARITY like every other one (see
        rarity_weighted_choice), so a cheap action or a plain Shovel comes up
        far more often than a Multi-Tool or a Legendary action.
        """
        return components.tool_grant_pool()

    def _grant_random_tool(self):
        """Grant a random TOOL — an old action or an old tool — to the player.

        User request: "make sure all items that give "actions" instead give
        tools (which is the combined group of the old actions, plus the old
        tools)". This is the one grant the sources that hand a tool over go
        through (the 1000-handed card's after-run gift and a Brain Loop roll;
        the SHOP counter's loose shelf and a RANDOM pack's own offer draw the
        same pool in Shop._tool_offer — see Game.random_tool_pool), so what it
        hands over is drawn from the combined family: an ACTION joins
        the action area through _adopt_action exactly as it always did (and the
        room check stays where it always was: ``max_actions`` is
        SLOTS_UNLIMITED, so an action always has room), and a TOOL joins the
        toolbox the way a Tool Pack's option does (see Toolbox.add), revealed in
        the collection as the item it is.

        Returns the item it handed over (so a caller can name it), or None when
        the action it drew had nowhere to go.
        """
        kind, value = rarity_weighted_choice(
            self.random_tool_pool(), lambda entry: Rarity.of_kind(*entry))
        if kind == "action":
            if len(self.actions) >= self.max_actions:
                self._set_shop_message(
                    f"You can only hold {self.max_actions} actions — action withheld")
                return None
            item = ActionItem(value, Action.PRICES.get(value, 60),
                              version=rolling.random_action_version(value))
            roll_item_magnitudes(item)
            self._adopt_action(item)
            self._discover_action(value)
        else:
            item = ToolItem(value, Tool.PRICES.get(value, 12))
            roll_item_magnitudes(item)
            self.toolbox.add(item)
            self.note_item_obtained()
            self._discover_tool_or_passive(item)
        self._set_shop_message(f"Gained a tool: {self._item_name(item)}")
        sounds.play_coin()
        return item

    def _resource_owned(self, scorer):
        """True when the player owns the given resource scorer as a component,
        inside a block (in the toolbox or the marble box), or as the scorer
        half of an owned card."""
        for item in self.toolbox.items:
            if item.kind == Component.SCORER and item.value == scorer:
                return True
            if getattr(item, "kind", None) == "block" and item.scorer == scorer:
                return True
        if any(block.scorer == scorer for block in self.board_blocks()):
            return True
        for card in self.cards:
            # A match-group card counts when its scorer is the one asked about:
            # the card pays that scorer, so the player owns it.
            if card_scorer(card.value) == scorer:
                return True
        return False

    def _resource_display(self):
        """Lines to show under cash: (points_to_next, reward label) for each
        owned point-banked resource scorer (Shreds/Rubble/Picky).
        Parts banks whole components rather than points — they are granted when
        the run is continued (see _continue_run) — and Fresh grants its reroll
        immediately, so neither shows a points line."""
        lines = []
        specs = [
            (Scorer.SHREDS, self.shred_points, self.shred_run_gain, "card"),
            (Scorer.RUBBLE, self.rubble_points, self.rubble_run_gain, "block"),
            (Scorer.PICKY, self.option_points, self.option_run_gain,
             "structure"),
        ]
        threshold = self._resource_cost()
        for scorer, bank, run_gain, label in specs:
            if self._resource_owned(scorer):
                # This run's pending points count toward the next conversion
                # (the reward itself is granted after a run).
                total = bank + run_gain
                to_next = threshold - (total % threshold)
                lines.append((to_next, label))
        return lines

    def _block_parts(self, block):
        """The shape, effect(s), and scorer components that make up a block.

        Each piece keeps the magnitude the block was built with (its own rolled
        strength), so disassembling a block hands back the same goods it was
        made from rather than a set of average-strength parts.
        """
        parts = [Component.shape_component(block.shape),
                 Component.scorer_component(
                     block.scorer, amount=block.scorer_amount,
                     trigger_limit=getattr(block, "trigger_limit", 1))]
        for e in block.effects:
            parts.append(Component.effect_component(
                e, magnitude=block.effect_magnitude(e)))
        return parts

    # -----------------------------------------------------------------------
    # COMMENTED OUT with the conditions (user request: "comment out all the code
    # for conditions"): splitting a card back into its two halves. A card was a
    # condition + a scorer, so it could be taken apart for CARD_DISASSEMBLE_COST;
    # every card is whole and unsplittable now.
    #
    # def _disassemble_card(self):
    #     """Split a selected splittable card back into its halves (for a fee).
    #
    #     The card is removed from the card area and its condition + scorer
    #     components go into the toolbox. Whole cards (ERR 404 / Blueprint /
    #     Showman) cannot be split.
    #     """
    #     item = self.selected_toolbox_item
    #     if item is None or getattr(item, "kind", None) != "card":
    #         self._set_shop_message("Select a splittable card to disassemble")
    #         return
    #     if item not in self.cards:
    #         self._set_shop_message("Item is not owned")
    #         return
    #     parts = splittable_card_condition_scorer(item.value)
    #     if parts is None:
    #         self._set_shop_message("This card cannot be split")
    #         return
    #     cost = self._inflated(CARD_DISASSEMBLE_COST)
    #     if self.cash < cost:
    #         self._set_shop_message(f"Need ${cost} to disassemble")
    #         return
    #     if len(self.toolbox.items) + 2 > self.toolbox.cols * self.toolbox.rows:
    #         self._set_shop_message("Inventory needs room for the halves")
    #         return
    #     condition, scorer = parts
    #     self.cards.remove(item)
    #     self.cash -= cost
    #     self.toolbox.add(Component.condition_component(condition))
    #     # The scorer half comes back at the magnitude the card carried, so a
    #     # card and its halves are always worth the same.
    #     amount = getattr(item, "amount", 0) or Scorer.DEFAULT_AMOUNT.get(scorer, 0)
    #     self.toolbox.add(Component.scorer_component(scorer, amount=amount))
    #     self._clear_toolbox_selection()
    #     self._set_shop_message(f"Disassembled {item.name} (${cost})")
    #     sounds.play_mech()

    def _disassemble_block(self):
        """Break the selected block back into its parts (for a fee).

        Works on a toolbox block or a block placed in the marble box, and on the
        LEVEL's enemies too (user request: "the player should be able to select
        enemies just like normal blocks and disassemble them or move them at
        will"). It is reached by the **F** key (see Game.handle_events) and by S
        when no parts are assigned to the next block. An enemy's parts include
        the enemy SCORER, which is what lets the player put it back together — and
        since a level is only cleared
        by a marble's blow (user request: "you can only win if the enemy is
        destroyed, not if it is disassembled. this can only happen when a marble
        deals damage to it"), the level still OWES that kill: the plan entry is
        marked settled so no layout pass deals it again, and the debt only shrinks
        when the rebuilt enemy is destroyed (see Game.spent_enemies /
        enemies_owed).

        Taking a block apart is a BOARD EDIT (user request: "when the player
        assembles or disassembles a block or sells anything, reset the roll"): the
        block leaves the board and its parts come onto it, so the roll in flight
        is reset here, once the block is known to be the player's and the fee is
        paid — a refused take-apart changes nothing and resets nothing (see
        _reset_roll_for_edit).
        """
        item = self.selected_toolbox_item
        if item is None or not isinstance(item, (Block, BlockItem)):
            self._set_shop_message("Select a block to disassemble")
            return
        if self.is_shop_offer(item):
            # An offer is not the player's block: taking it apart would turn the
            # shelf's stock into the player's components for a fee (see
            # _buy_shop_item).
            self._set_shop_message(
                f"{self._item_name(item)} is not yours yet — right-click to buy it")
            return
        cost = self._inflated(DISASSEMBLE_COST)
        if self.cash < cost:
            self._set_shop_message(f"Need ${cost} to disassemble")
            return
        # The roll in flight is invalidated by the edit below; see
        # _reset_roll_for_edit (a quiet no-op when nothing is rolling).
        self._reset_roll_for_edit()
        parts = self._block_parts(item)
        in_toolbox = item in self.toolbox.items
        is_enemy = self.is_enemy_item(item)
        # Remove the block (from the grid if it was placed, else the toolbox).
        if isinstance(item, Block):
            self.grid.pop((item.x, item.y), None)
            if item.scorer == Scorer.START:
                self.marbles = [m for m in self.marbles if getattr(m, "start_block", None) is not item]
            if is_enemy:
                # The entry this enemy stood for is settled: the parts in the
                # player's hands are the only way it comes back. It is settled as
                # STRIPPED rather than merely defeated, so resetting the run does
                # not deal the foe again behind the parts it just handed over (see
                # Game._restore_enemy_cast).
                index = getattr(item, "plan_index", None)
                if index is not None:
                    self.spent_enemies.add(index)
                    self.stripped_enemies.add(index)
            # The block is parts now, so the item it was built from is gone too
            # (see _release_block_item) — a block and its item are one existence.
            self._release_block_item(item)
        elif in_toolbox:
            self.toolbox.remove(item)
        self.cash -= cost
        for part in parts:
            self.toolbox.add(part)
        name = self._item_name(item)
        # A pairing block can't exist without its partner: disassembling one also
        # deletes the matching portal / the other half of its key/lock pair.
        self._delete_pairing_partners(item)
        # The block is parts now, so its own switch goes off; every other item
        # keeps the state the player left it in.
        self._forget_item(item)
        if is_enemy:
            owed = self.enemies_owed()
            self._set_shop_message(
                f"Disassembled {name} (${cost}) — it must be rebuilt and "
                f"destroyed: {owed} foe{'' if owed == 1 else 's'} still owed")
        else:
            self._set_shop_message(f"Disassembled {name} (${cost})")
        sounds.play_mech()

    def _discard_item(self, item):
        """Throw an item away for good: it leaves the player's ownership (Wasteful).

        The same doors selling uses, without the money (see _sell_selected_item):
        a placed block comes off the board and takes the inventory item it was
        built from with it, a card leaves the card area, an action the action
        area and everything else the toolbox — and a Portal or Key/Lock block
        takes its partner with it, because neither half can exist alone.

        A REROLL card thrown away this way is a reroll the player has LOST, which
        is what THE ONE DIE answers (see _settle_one_die_loss). A roll reset
        taking
        the run's own rerolls back is not one of these (see
        _take_back_run_rerolls, which forgets them without discarding), and
        neither is a sale (see _sell_selected_action): the card was traded, not
        lost.

        Returns True when the item is gone.
        """
        if item is None:
            return False
        if self.is_hoarded(item):
            return False
        if self.is_enemy_item(item):
            # The level's enemies are not the player's items, so nothing that
            # throws an item away may touch one (user request: "they cannot be
            # destroyed by cards that can destroy the player's own items").
            return False
        if isinstance(item, Block):
            block = self.grid.pop((item.x, item.y), item)
            self._forget_item(block)
            self._release_block_item(block)
            self._count_discard()
            return True
        # A STRUCTURE is the player's item like any other (user request: "treat
        # structures as if the player owns them, with no exceptions. The player
        # should be able to discard structures, destroy structures, and sell
        # structures"). It goes through the same door an opening does — spent
        # for the level VISIT, so the next layout pass cannot deal it back (see
        # _consume_structure) — without revealing its collection entry, which
        # only OPENING it teaches.
        if self.is_structure(item):
            if not self.owns_item(item):
                return False
            self._consume_structure(item, discover=False)
            self._count_discard()
            return True
        kind = getattr(item, "kind", None)
        if kind == "card" and item in self.cards:
            self.cards.remove(item)
            # A card destroyed stops applying at once, so the rules it drove are
            # read again without it (see height_factor).
            self._refresh_height_factors()
        elif kind == "action" and item in self.actions:
            self.actions.remove(item)
        elif self.toolbox.contains(item):
            self.toolbox.remove(item)
            if kind == "block":
                # A pairing block cannot exist without its partner.
                self._delete_pairing_partners(item)
        elif item in self.shop.items:
            # Any other free offer the shelf is showing: nothing was paid for
            # it. (A structure never reaches here — the branch above owns it.)
            self.shop.items.remove(item)
        else:
            return False
        self.assigned_toolbox_indexes.pop(item, None)
        self._forget_item(item)
        # A discarded item is nowhere: it keeps no board square either, so
        # nothing reading the item can be told it still stands somewhere (see
        # _use_mime, which spends the block it used).
        self.set_item_cell(item, None)
        self._count_discard()
        if getattr(item, "value", None) == Action.REROLL:
            self._settle_one_die_loss(1)
        return True

    def _pack_from_destruction(self):
        """A destroyed item leaves a RANDOM PACK behind, centred on the Start.

        User request: "If an item is destroyed (which is different from being
        sold) then create a pack, centered around the start block like drawn
        items and structures." Destroying used to be the one fate that paid
        nothing at all: a SOLD item pays cash (see _sell_selected_item), a spent
        one has done its job, and what an effect destroys — Toad juice, a
        Stormcloud's wind, a Wasteful block (see
        components.destroys_other_items) — simply vanished.

        The pack is the one Deep Pockets makes: the shop's own roller picks the
        TYPE by rarity out of the types the game still deals and the SIZE flat
        (see Pack.DEALABLE), so it obeys the same ownership and opening rules
        every other pack does (see _adopt_pack). It joins the player's items
        through the ordinary door, which seats it in rings around the START block
        exactly as a drawn item or a dealt structure is (see _on_item_gained and
        _free_board_cell). Returns the pack, so the caller can name it in its
        message.
        """
        pack = self.shop._roll_pack(
            rarity_weighted_choice(Pack.DEALABLE, Pack.rarity),
            random.choice(Pack.SIZE_ORDER))
        self._adopt_pack(pack)
        self._on_item_gained(pack)
        return pack

    def _count_discard(self):
        """Note one item thrown away FOR GOOD this run.

        Every item that leaves the game through _discard_item is counted here:
        Wasteful throwing its pair, a Lantern burning itself out (see
        Game._action_lantern), a golem folding one item into another, a used
        action. A used TOOL is not one of these — it is discarded to the DECK and
        can be dealt again (see Game._use_up_tool), so nothing was thrown away.
        The Trash Can whole card pays for what this counts.
        """
        self.discarded_items_run = getattr(self, "discarded_items_run", 0) + 1

    def _delete_pairing_partners(self, item):
        """Delete the halves a removed block leaves with nothing to pair with.

        A Portal block and a Key/Lock block need a partner to do anything, so
        removing one block (by disassembling it, selling it, or selling it with
        an action) removes the half it leaves stranded — the block sharing its
        portal or key number, in the toolbox or on the grid.

        A GROUP of portal copies is not sentenced with the one that leaves: two
        doors left are still a pair, so only a copy that would be left ALONE goes
        with it (user report: "when I sold one of the 3 duplicate portals I told
        you about, it sold the other two duplicates too"). Keys and locks still
        go as a group (see _delete_paired_key), because a key opens every lock
        that shares its number rather than pairing with one of them.
        """
        if item.has_effect(Effect.PORTAL) and getattr(item, "portal_number", 0):
            number = item.portal_number
            if len(self._portal_copies_of(number, without=item)) < 2:
                # Nothing usable would be left behind, so the stranded copy (and
                # anything else on the number) goes with it.
                self._delete_paired_portal(number)
        if getattr(item, "key_number", 0):
            self._delete_paired_key(item.key_number)

    def _portal_copies_of(self, number, without=None):
        """Every portal EXISTENCE carrying ``number``, minus ``without``.

        A placed block and the inventory item it was built from are one
        existence (see Game._place_block_at), so the block is what is counted and
        its item is skipped. ``without`` is the copy that is leaving: both the
        block and its item are left out, wherever the caller has got to in
        removing it.
        """
        copies = []
        for block in self.grid.values():
            if getattr(block, "is_level_prop", False):
                continue
            if not block.has_effect(Effect.PORTAL):
                continue
            if getattr(block, "portal_number", 0) != number:
                continue
            copies.append(block)
        placed_items = {getattr(block, "source_item", None) for block in copies}
        for item in self.toolbox.every_item():
            if item in placed_items:
                continue
            if getattr(item, "kind", None) != "block":
                continue
            if not item.has_effect(Effect.PORTAL):
                continue
            if getattr(item, "portal_number", 0) != number:
                continue
            copies.append(item)
        if without is not None:
            # Leave out the copy that is going: the thing itself, the block it
            # was built from (when it is an item) and the item it was built from
            # (when it is a block) — whichever way round the caller holds it.
            my_item = getattr(without, "source_item", None)
            copies = [copy for copy in copies
                      if copy is not without
                      and copy is not my_item
                      and getattr(copy, "source_item", None) is not without]
        return copies

    def _delete_paired_key(self, number):
        """Delete every Key/Lock block paired with the given key number.

        A Key and its Lock always come as a pair (two blocks with the same key
        number). Removing one half deletes the other so a lone, unusable half
        never lingers. Recognition can leave MORE than two blocks sharing a
        number (two keys for one door), so every block that shares it goes —
        removing only the first would leave a half with nothing to pair with
        (user report: glitches with several copies of one item).

        The paired blocks live either in the toolbox or, if placed, on the grid.
        """
        if not number:
            return
        # Every owned item is a candidate, not just the ones the panel shows:
        # the inventory is unbounded (see Toolbox), so the partner may be
        # stashed — or placed, in which case its item is still in the inventory
        # and removing it takes the block with it (see _drop_placed_copy).
        for item in list(self.toolbox.every_item()):
            if getattr(item, "key_number", 0) == number:
                self.toolbox.remove(item)
                self.assigned_toolbox_indexes.pop(item, None)
                # The partner is gone, so its switch goes off with it: a
                # selection that outlived the item would be a ghost the player
                # could still act on (see _forget_item).
                self._forget_item(item)
        for key, block in list(self.grid.items()):
            if getattr(block, "is_level_prop", False):
                continue
            if getattr(block, "key_number", 0) == number:
                self.grid.pop(key, None)
                if block.scorer == Scorer.START:
                    self.marbles = [m for m in self.marbles
                                    if getattr(m, "start_block", None) is not block]
                self._forget_item(block)
                self._release_block_item(block)

    def _delete_paired_portal(self, number):
        """Delete every portal block carrying the given pairing number.

        The blunt door: it removes the whole set, which is what a portal that
        would be left ALONE needs (see _delete_pairing_partners — a lone portal
        can never teleport) and what a test or a reset that clears a group wants.
        Removing one door of a group of three leaves a working pair, so that door
        no longer comes through here. The paired blocks live either in the
        toolbox or, if placed, on the grid.
        """
        if not number:
            return
        # The whole inventory, not just the panel: the partner may be stashed,
        # or placed (its item is still owned — see _place_block_at).
        for item in list(self.toolbox.every_item()):
            if getattr(item, "portal_number", 0) == number:
                self.toolbox.remove(item)
                self.assigned_toolbox_indexes.pop(item, None)
                # Its partner is gone, so the item's switch goes off with it.
                self._forget_item(item)
        for key, block in list(self.grid.items()):
            if getattr(block, "is_level_prop", False):
                continue
            if getattr(block, "portal_number", 0) == number:
                self.grid.pop(key, None)
                if block.scorer == Scorer.START:
                    self.marbles = [m for m in self.marbles if getattr(m, "start_block", None) is not block]
                self._forget_item(block)
                self._release_block_item(block)

    def _sell_selected_item(self):
        """Sell the selected item for half its price.

        Every kind of item is for sale — a block, a component, a card, an action
        and a STRUCTURE (user request: "treat structures as if the player owns
        them, with no exceptions. The player should be able to discard
        structures, destroy structures, and sell structures"): a structure has no
        purchase price (it is free, see Structure.PRICES), so it sells for half
        of what opening it would have paid (see _sell_price).

        A SALE is a BOARD EDIT (user request: "when the player assembles or
        disassembles a block or sells anything, reset the roll"): the item leaves
        the board (and the hand), so the roll in flight is reset the moment the
        sale is agreed — each sale branch below resets it before the item goes,
        and a refusal resets nothing (see _reset_roll_for_edit).
        """
        # A selected action is sold first (actions are selected independently).
        if self.selected_action is not None:
            self._sell_selected_action()
            return
        item = self.selected_toolbox_item
        if item is None:
            return
        # Every item the player owns is for sale; the refusals are the player's
        # own list — a Start or Finish block, an enemy, a prop (see _unsellable).
        # An ENEMY can be taken apart (F) but never sold, because a sale would
        # leave the level owing a kill the player no longer has the parts to
        # settle.
        if self._unsellable(item):
            if self.is_enemy_item(item):
                self._set_shop_message(
                    f"{self._item_name(item)} is one of the level's — "
                    f"F takes it apart")
            elif getattr(item, "is_level_prop", False):
                self._set_shop_message(
                    "That block is part of the level -- it can't be sold")
            else:
                self._set_shop_message(
                    "A Start or Finish block can't be sold — a level needs both")
            return
        # A card sells for a fraction of its original price. Cards live in the
        # card area (not the toolbox), so they are handled separately here.
        if getattr(item, "kind", None) == "card":
            if item not in self.cards:
                self._set_shop_message("Item is not owned")
                return
            sell_price = self._sell_price(item)
            self._reset_roll_for_edit()
            self.cards.remove(item)
            # A card the player sells stops applying at once (see height_factor).
            self._refresh_height_factors()
            self.cash += sell_price
            self._forget_item(item)
            self.note_item_sold()
            self._set_shop_message(self._card_sold_message(
                item, f"Sold {item.name} for ${sell_price}"))
            return
        # A STRUCTURE is the player's item like any other (user request: "treat
        # structures as if the player owns them, with no exceptions. The player
        # should be able to discard structures, destroy structures, and sell
        # structures"): it sells for half of what opening it would have paid
        # (see Structure.worth), and selling it spends it for this level visit
        # exactly as opening it would, so the level's next layout does not deal
        # it back.
        if self.is_structure(item):
            if not self.owns_item(item):
                self._set_shop_message("Item is not owned")
                return
            sell_price = self._sell_price(item)
            name = self._item_name(item)
            self._reset_roll_for_edit()
            self._consume_structure(item, discover=False)
            self.cash += sell_price
            self.note_item_sold()
            self._set_shop_message(f"Sold {name} for ${sell_price}")
            sounds.play_coin()
            return
        if item not in self.toolbox.items:
            # A block STANDING ON THE BOARD is sold where it stands: the board
            # IS the inventory (user request: "remove the card, action, and
            # inventory ui. move them all to the board"), so the block is the
            # player's item and a sale takes it off the board, takes the
            # inventory copy it was built from with it (see _release_block_item)
            # and refunds its stored worth (user report: "If i just press s to
            # assemble a block with a random shape, no effect, and no scorer, I
            # can't sell that block when I should be able to. I should be able
            # to sell everything on the board except for the start and finish
            # blocks, enemies, and props"). A wall assembled from nothing is
            # worth $0 and sells for $0 — the sale still happens, which is how
            # junk comes off the board.
            if not isinstance(item, Block):
                self._set_shop_message("Item is not in the inventory")
                return
            sell_price = (self._sell_price(item)
                          + getattr(item, "trigger_paid", 0))
            name = self._item_name(item)
            self._reset_roll_for_edit()
            self.grid.pop((item.x, item.y), None)
            if item.scorer == Scorer.START:
                self.marbles = [m for m in self.marbles
                                if getattr(m, "start_block", None) is not item]
            # A pairing block can't exist without its partner: selling one also
            # deletes the matching portal / the other half of its key/lock pair.
            self._delete_pairing_partners(item)
            self._forget_item(item)
            self._release_block_item(item)
            self.cash += sell_price
            self.note_item_sold()
            self.ensure_board_cells()
            self._set_shop_message(f"Sold {name} for ${sell_price}")
            sounds.play_coin()
            return
        # Resale value includes any cash paid to raise the trigger limit.
        sell_price = self._sell_price(item) + getattr(item, "trigger_paid", 0)
        self._reset_roll_for_edit()
        self.toolbox.remove(item)
        # COMMENTED OUT with the conditions: selling an assigned condition or
        # scorer used to cancel the pending card build.
        #
        # if item is self.card_condition or item is self.card_scorer:
        #     self.card_condition = None
        #     self.card_scorer = None
        #     self.card_builder_indexes.clear()
        # If the sold component was assigned to the next block, unassign it:
        # the cell it was tracked by is stale once the piece is gone.
        self.assigned_toolbox_indexes.pop(item, None)
        # A pairing block can't exist without its partner: selling one also
        # deletes the matching portal / the other half of its key/lock pair.
        if getattr(item, "kind", None) == "block":
            self._delete_pairing_partners(item)
        self.cash += sell_price
        self.note_item_sold()
        # The sold item is gone, so its switch goes off — and only its own.
        self._forget_item(item)
        self._set_shop_message(f"Sold {item.name} for ${sell_price}")
