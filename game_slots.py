"""What the player owns and how it is shown: the cards, the actions, the slots
they take and the trigger limits a card can raise."""

import math
import random
from collections import deque

import numpy as np
import pygame

import achievements
import cards
import collection
import components
import crt
import metagame
import profiles
import rolling
from rolling import *
import save_system
import sounds
import ui
from ui import Popup, ScoreParticle, TrailParticle
from components import (
    Modifier,
    CARD_SCORERS,
    COMPONENT_PRICES,
    DEFAULT_DIFFICULTY,
    MAGNITUDE_ATAN_LIMIT,
    MAGNITUDE_MAX_STEPS,
    MAGNITUDE_SCALE,
    MAGNITUDE_STEP_DIVISOR,
    MAGNITUDES,
    MATCH_GROUPS,
    PIPE_GROUP_SHAPES,
    RESOURCE_PACK_FACTOR,
    RESOURCE_THRESHOLD,
    Action,
    Card,
    Component,
    Difficulty,
    Effect,
    MarbleType,
    Pack,
    Quality,
    Rarity,
    Scorer,
    Shape,
    Trial,
    block_price_for,
    card_description,
    card_price_for,
    card_scorer,
    effect_component_price,
    effect_description,
    item_magnitude,
    magnitude_precision,
    magnitude_step,
    match_group_card,
    match_group_card_meta,
    match_group_label,
    match_group_trigger,
    pack_price,
    paired_shape,
    points_text,
    resource_points_for,
    scorer_component_price,
    scorer_description,
    shape_description,
)
from config import *
from blocks import Block
from items import (
    CASH_BREAKDOWN,
    ENERGY_READOUT,
    ActionItem,
    BlockItem,
    CardItem,
    ItemPack,
    ResourceOption,
    ScorerToken,
    CashBreakdown,
    _s,
    make_card_item,
    offer_key,
    resource_point_label,
)
from marble import Marble, _configure_marble_type
from physics import PhysicsEngine
from shop import Shop
from toolbox import Toolbox


class SlotsMixin:
    """What the player owns and how it is shown: the cards, the actions,
    the slots they take and the trigger limits a card can raise."""


    @property
    def active_trial(self):
        """The trial this run is really playing, or None.

        ``current_trial`` holds an id even when the trial system is switched
        off for the game (the id is drawn when the run is set up), so everything
        that APPLIES a trial — its rolled picks, the marble flags, the panels
        and the tiled background — reads this instead: with trials disabled no
        trial is in effect, whatever id the game happens to be holding.

        This is the run's FIRST trial (difficulty 5 plays two at once — see
        active_trials); every rule that asks "is trial X in play?" asks
        _has_trial, which sees both.
        """
        return self.current_trial if self.trials_enabled else None

    @property
    def active_trials(self):
        """Every trial this run is really playing, in order (no trial: ().)

        Difficulty 5 plays TWO trials at once (user request: "add a difficulty,
        difficulty 5, which has 2 trials per level"), so a run has one trial for
        every level below it and two for that one. A trial bought away (the
        display's DISABLE half) empties the list, and with trials switched off
        nothing is in effect at all — exactly as active_trial answers.
        """
        if not self.trials_enabled:
            return ()
        trials = []
        for trial in (self.current_trial, getattr(self, "second_trial", None)):
            if trial is not None and trial not in trials:
                trials.append(trial)
        return tuple(trials)

    def _has_trial(self, value):
        """True when ``value`` is one of the trials this run is playing.

        The one question every trial rule asks: "is the Hand-tied trial in
        play?" — of a run playing two trials (difficulty 5) or of a run playing
        one, the answer is the same call (see active_trials).
        """
        return value in self.active_trials

    def _trial_names(self):
        """The names of this run's trials, joined for the screen and messages.

        "Card cutter" for an ordinary run; "Card cutter + Vertigo" for a run
        playing two trials at once (difficulty 5, see active_trials), so a
        message about "the trial" names both of them.
        """
        return " + ".join(Trial.name(trial) for trial in self.active_trials)

    @property
    def tile_source(self):
        """(class, id) of the tile art the screen and panels wear this run.

        The run's trial, or (None, None) when the run has none — a trial-free
        run, or one whose trial was bought away. The screen, the panels and the
        trial's collection entry all wear the same tile (see ui).

        A run playing TWO trials (difficulty 5) wears their MERGED tile: the id
        is the pair of trial ids, which ui draws as one tile whose base colour
        is the average of the two and whose pattern carries both trials' shapes
        (see ui._build_combined_tile).
        """
        trials = self.active_trials
        if not trials:
            return (None, None)
        if len(trials) == 1:
            return (Trial, trials[0])
        return (Trial, tuple(trials))

    def _concert_boosts(self, item):
        """True when the Concert whole card's extra trigger applies to a block.

        Concert only helps a block with something worth repeating: a real shape
        (not a plain Rect), a real effect, and a scorer to pay out. A block that
        fails any of the three is left alone, so the run roles (rects), the bare
        Key/Lock shapes (no effect) and a portal or plain chute (no scorer) all
        keep the trigger count they have.
        """
        return (self._has_card(Card.CONCERT)
                and getattr(item, "shape", Shape.RECT) != Shape.RECT
                and getattr(item, "scorer", Scorer.NONE) != Scorer.NONE
                and any(effect != Effect.NONE
                        for effect in getattr(item, "effects", None) or ()))

    def _trigger_limit(self, item):
        """How many times a block scores in one run, trial and Concert included.

        The block's OWN limit — paid upgrades and Deja Vu included — plus the
        Concert whole card's bonus while it is owned and not cut by the Card
        cutter trial, or MINUS the Hands tied trial's penalty
        (TRIAL_TRIGGER_PENALTY, floored at 0) for the blocks that trial debuffed.
        The penalty REPLACES the Concert bonus rather than stacking with it, so
        a debuffed block is never handed an extra trigger by Concert: a 1-limit
        block that Hands tied picks is still silenced under both.

        This is the number to HAND OUT triggers from (a fresh run's refill, a
        Procrastination rewind, and a FRESH block being placed) — a block that
        is only moved or put back down keeps the triggers it has left instead
        (see _place_block_at) — and what the info box reports. Charge rules like
        the trial penalty and the Concert bonus are derived rather than written
        onto the block, so selling Concert, cutting it, or re-rolling the
        trial's choices takes them away again instead of leaving a changed limit
        behind on every block. Triggers already handed out are not taken back —
        a limit only bites when triggers are dealt.
        """
        limit = getattr(item, "trigger_limit", 1)
        if item in self.trial_debuffed_blocks:
            return max(0, limit - TRIAL_TRIGGER_PENALTY)
        bonus = (self.card_magnitude(Card.CONCERT, "triggers")
                 if self._concert_boosts(item) else 0)
        return limit + bonus

    def _trigger_upgrade_cost(self, item):
        """Cash to raise a block's trigger limit by one.

        The upgrade is priced off the block's SCORER: it costs
        TRIGGER_UPGRADE_MARKUP (10%) more than buying that scorer component from
        the shop right now, so it follows the scorer's duplicate-price rise, the
        Coupon discount and the inflation trial exactly as that purchase would.
        Upgrading also COUNTS as a purchase of the scorer (see
        _upgrade_trigger_limit), so the next upgrade — and the scorer's shop
        price — climb by the usual duplicate-price step.
        """
        component = Component.scorer_component(
            getattr(item, "scorer", Scorer.NONE),
            amount=getattr(item, "scorer_amount", 0))
        return int(self._buy_price(component) * TRIGGER_UPGRADE_MARKUP)

    def _sync_portal_pair_limits(self, item):
        """Give every portal partner the same (upgraded) trigger limit.

        Portal pairs share a trigger count, so their limits must stay in step;
        the upgrade is charged once on the selected portal. Recognition can leave
        more than two portals sharing a number, so every partner is raised, not
        just the first one found (see Game._delete_paired_portal).
        """
        if not getattr(item, "has_effect", lambda e: False)(Effect.PORTAL):
            return
        number = getattr(item, "portal_number", 0)
        if not number:
            return
        for other in list(self.toolbox.items) + self.board_blocks():
            if other is not item and getattr(other, "portal_number", 0) == number:
                other.trigger_limit = item.trigger_limit

    def _upgrade_trigger_limit(self):
        """Pay cash to raise the selected block's trigger limit by one.

        The cost grows with the current limit and with the block's total cost.
        The cash paid is tracked on the block and refunded when it is sold.
        """
        item = self.selected_toolbox_item
        if item is None or not isinstance(item, (Block, BlockItem)):
            self._set_shop_message("Select a block to upgrade")
            return
        if self.is_shop_offer(item):
            # An offer is not the player's block yet: upgrading it would spend
            # cash on something the shelf still owns (see _buy_shop_item).
            self._set_shop_message(
                f"{self._item_name(item)} is not yours yet — right-click to buy it")
            return
        cost = self._trigger_upgrade_cost(item)
        if self.cash < cost:
            self._set_shop_message(f"Need ${cost} to upgrade the trigger")
            return
        # A purchase the marble cannot undo: a roll still in flight gives way
        # before the cash leaves the wallet (see _player_changed).
        self._player_changed("a trigger limit was upgraded")
        self.cash -= cost
        item.trigger_limit += 1
        item.trigger_paid += cost
        # The upgrade counts as one purchase of the block's scorer, so that
        # scorer's shop price (and therefore the next upgrade) climbs by the
        # same duplicate-price step a real purchase causes.
        self._record_component_purchases(
            Component.scorer_component(item.scorer,
                                       amount=getattr(item, "scorer_amount", 0)))
        self._sync_portal_pair_limits(item)
        self._set_shop_message(f"Trigger limit now {self._trigger_limit(item)} (${cost})")

    def _item_name(self, item):
        """A display name for a shop/toolbox item or a placed block.

        Blocks are named by their parts: every real effect, then the shape,
        then the scorer, then "v<trigger limit>" — e.g. a slippery, fragile
        pipe that grants +chips twice per run reads "Slippery Fragile Pipe
        +Chips v2". An upgraded (v2) action carries its version the same way,
        so "Death v2" is what every message about it calls it; a plain v1
        action stays just "Death". The trigger count shown is the block's
        EFFECTIVE one (see _trigger_limit), so a Concert-boosted block reads one
        higher than its own printed limit while the card is owned.

        An item a golem has combined says so in its name (see Quality): "Golden
        Lantern", "Diamond Golden Pipe +Chips v2" — the tier is part of what the
        item IS, so every message about it says it.
        """
        if item is CASH_BREAKDOWN:
            return "Last run cash gained"
        if item is ENERGY_READOUT:
            return "Energy"
        if getattr(item, "kind", None) == "pack":
            # A pack is named for its size AND its type: "Jumbo Shape Pack" is
            # exactly what it holds (see ItemPack.name).
            return item.name
        if getattr(item, "kind", None) == "resource":
            return f"{item.name} ({Scorer.name(item.scorer)})"
        if getattr(item, "is_enemy", False):
            # An enemy is named for itself — "Slime", "Beetle", "Maw" — not for
            # the parts it happens to be made of: the player fights a foe, not a
            # "Rect Foe v1" (see components.ENEMY_PARTS).
            return getattr(item, "name", None) or "Enemy"
        tier = Quality.title(item)
        if isinstance(item, Block) or getattr(item, "kind", None) == "block":
            effects = " ".join(Effect.name(e) for e in item.effects if e != Effect.NONE)
            parts = ([effects, Shape.name(item.shape), Scorer.name(item.scorer)] if effects
                     else [Shape.name(item.shape), Scorer.name(item.scorer)])
            limit = self._trigger_limit(item)
            return f"{tier}{' '.join(parts)} v{limit}"
        name = getattr(item, "name", "")
        if getattr(item, "kind", None) == "action" and name:
            version = getattr(item, "version", 1)
            return f"{tier}{name} v{version}" if version >= 2 else f"{tier}{name}"
        if name:
            return f"{tier}{name}"
        return f"{tier}{Shape.name(item.shape)} {Scorer.name(item.scorer)}"

    def board_item_at(self, pos):
        """The item standing on the board at a screen position, or None.

        Every owned item is laid out on a board square (see
        Game.ensure_board_cells), so this is how the mouse finds a card, an action,
        a component or a block: the square under the pointer holds it.
        """
        gx, gy = self.screen_to_cell(pos)
        return self.item_at_cell((gx, gy))

    def _card_disabled(self, card):
        """True when a card is disabled for this run.

        The Card cutter trial disables one random owned card (see _apply_trial).
        A disabled card is treated as if it were not owned at all, so its
        collision effect (cards.py) and every passive card effect it drives
        (_has_card) stop for the run. The state is cleared when the run advances
        (see _continue_run), so building, buying and selling between runs are
        never affected.
        """
        if card is None:
            return False
        return Modifier.has(card, Modifier.DISABLED)

    def _card_live(self, card):
        """True when a card's whole-card effect applies right now.

        User request: "make the effects of unplayable cards only apply when they
        are on the board." A whole card is never played: it acts on its own, so
        what makes it act is that it is one of the hand's items — lying on a
        board square (see item_cell) — rather than waiting in the deck. A card
        still IN the deck is the player's and is still owned (_owns_card, the
        duplicate rules and the deck overlay all read it), it is just not in
        play: what a hand does not hold, this run does not count.

        The one other thing that silences a card is the Card-cutter trial (see
        _card_disabled), so a live card is one that is on the board AND uncut.
        """
        return (card is not None and not self._card_disabled(card)
                and self.item_cell(card) is not None)

    @property
    def disabled_card(self):
        """The card the Card-cutter trial has silenced for this run.

        It is kept as the card's own DISABLED modifier (see components.Modifier):
        assigning it marks the card and unmarks the one before, so every reader
        -- the trial, the sidebar, the save file and the tests -- still talks
        about "the disabled card" while there is only one place the state lives.
        """
        return self._disabled_card

    @disabled_card.setter
    def disabled_card(self, card):
        previous = getattr(self, "_disabled_card", None)
        if previous is not None and previous is not card:
            Modifier.set_stacks(previous, Modifier.DISABLED, 0)
        self._disabled_card = card
        if card is not None:
            Modifier.set_stacks(card, Modifier.DISABLED, 1)

    def _owns_card(self, value):
        """True when the player owns a card of this value, disabled or not.

        Ownership is what the duplicate rules care about (you may not own two
        of the same card), so this deliberately ignores the run's disabled
        cards — unlike _has_card, which asks whether a card's effect applies.
        """
        return any(c.value == value for c in self.cards)

    def _has_card(self, value):
        """True when an owned card's EFFECT applies right now (e.g. Showman).

        A card disabled for the run (Card cutter) counts as not
        owned, so every passive whole-card effect it drives — Coupon's discount,
        Market's resale, Inferno's exponent, Watch's time factor, ... — stops
        with it. Use _owns_card when the question is ownership, not effect.

        So does a card that is not on the board (user request: "make the effects
        of unplayable cards only apply when they are on the board"): the effect
        of an unplayable card is live exactly while the hand holds it (see
        _card_live).
        """
        return any(c.value == value and self._card_live(c)
                   for c in self.cards)

    def _card_count(self, value):
        """How many owned copies of a card currently APPLY (see _has_card).

        _has_card answers "is this card's effect on at all?"; the Hoard whole
        card needs the COUNT instead, because each copy of it holds one more
        shop offer in place. A copy the run's trial has cut (Card cutter) is not
        counted, exactly as it is not counted as having the effect at all — and
        neither is one that is not on the board (see _card_live).
        """
        return sum(1 for c in self.cards
                   if c.value == value and self._card_live(c))

    def card_magnitude(self, value, key):
        """What the player's LIVE copies of a card carry for one magnitude slot.

        The one door every card payoff reads its numbers through (user request:
        "Give all cards and scorers a magnitude ... Make the 'strength' and
        'cleansing' cards affect these magnitudes"). It is the sum over the
        copies that apply right now, so:

        * a card that stacks per copy pays for each one (a second Battery is
          another point of energy, a second Smelly Socks another 15 chips);
        * each copy carries its OWN value (see components.item_magnitude), so a
          Strength aimed at one card never touches the other;
        * a card the trial silenced contributes nothing, exactly as _has_card
          says (see _card_disabled);
        * a card that is not on the board contributes nothing either (user
          request: "make the effects of unplayable cards only apply when they
          are on the board" — see _card_live).

        A card the player does not own answers 0, which is what a payoff site
        wants when it asks "how much does this pay me?" rather than "is it on?"
        (for that, ask _has_card).
        """
        return sum(item_magnitude(card, key) for card in self.cards
                   if card.value == value and self._card_live(card))

    def _card_activations(self, value):
        """The card-area indexes at which a card of ``value`` ACTIVATES, in order.

        A card activates once per copy whose effect applies, PLUS once per
        Blueprint that copies it (see cards.effective_card_value) — a Blueprint
        plays the card it sits next to, so it activates that card a second time.
        Two copies, or one copy with a Blueprint beside it, therefore activate
        twice. _card_count answers the narrower question of how many copies of
        the card are OWNED (a Blueprint owns nothing of its own), which is what
        Hoard's cap wants; this is what a card that ACTIVATES asks. A copy the
        Card cutter has cut activates nothing.

        The order is the card area's, so a caller can tell WHICH copy paid: a
        card that activates once per copy pops its particle on the copy spending
        the activation (see Game._procrastination_rewind).
        """
        return [i for i, card in enumerate(self.cards)
                if self._card_live(card)
                and cards.effective_card_value(self, i) == value]

    def shop_lock_cap(self):
        """How many structures the player may hoard, and how many hold pins.

        The Hoard whole card hoards one structure per copy — none at all without
        it — so the cap is simply the card's own count: a second Hoard pins a
        second structure. See Game._toggle_shop_lock and Game.is_hoarded.
        """
        return int(self.card_magnitude(Card.HOARD, "offers"))

    def hold_key(self, item):
        """How the Hoard card names the thing it pins: the square it stands on.

        Structures are the only thing left to hoard, and a structure lies on a
        board square — that square is its identity for as long as the level
        lays it out. A shop panel cell (see Shop.slot_key) said the same thing
        back when the shelf still sold offers.
        """
        cell = self.item_cell(item)
        if cell is None:
            return None
        return (int(cell[0]), int(cell[1]))

    def is_hoarded(self, item):
        """True when the Hoard card is pinning ``item`` (see _toggle_shop_lock).

        A hoarded structure is never the one a card pulls down at random (see
        takeable_structures), so the pin is how the player protects the door
        they mean to open later. The pin lives in the same Shop.locked set the
        hold has always used, so a Hoard the Card cutter cuts releases its pins
        with it (see _clip_shop_locks).
        """
        if self.shop_lock_cap() <= 0:
            return False
        key = self.hold_key(item)
        return key is not None and key in self.shop.locked

    def takeable_structures(self):
        """The level's structures a card may pull down at random.

        Left out are the ones Hoard has pinned (see is_hoarded): Stormcloud and
        Deep Pockets pick their victim from what is left, so a hoarded structure
        survives them. A structure the player opens with a tool is still theirs
        to spend — hoarding only stops the RANDOM take-downs.
        """
        return [structure for structure in self.level_structures()
                if not self.is_hoarded(structure)]

    @property
    def max_cards(self):
        """How many cards the player may own — any number of them.

        User request: "make the player able to have any number of cards". A card
        is a board square (see Game.ensure_board_cells), so the board's own
        squares are the only thing that bounds them, and the card area no longer
        refuses anything: SLOTS_UNLIMITED is what every capacity check compares
        against (see _card_capacity_for).

        The one card whose RULE was written against a five-slot area reads
        MAX_CARDS directly instead of this: Stencil counts empty slots, and
        counting to a limit that no longer exists would make it pay off forever
        (see cards.stencil_units). Cleansweep's sweep is its own rule now — it
        fills the board's empty squares (see Game._action_cleansweep).
        """
        return SLOTS_UNLIMITED

    @property
    def max_actions(self):
        """How many actions the player may own — any number of them.

        User request: "make the player able to have infinitely many actions". An
        action is a board square too (it is dealt one by _adopt_action ->
        Game._on_item_gained), so the board bounds them exactly as it bounds the
        cards, and no area does: SLOTS_UNLIMITED is the answer every path that
        checks for room gets — a purchase, a pack's pick, a Brain Loop roll, a
        1000-handed action. The checks themselves are kept where they were, so
        nothing that hands an action over had to change.

        Foresight used to widen this; it hands over an extra item drawn every run
        instead (see Game._action_foresight).
        """
        return SLOTS_UNLIMITED

    @property
    def hand_size(self):
        """The player's HAND SIZE: how many items a run draws from the deck.

        User request: "draw new items equal to the player's hand size, which
        starts at 6". It starts at HAND_SIZE and only ever grows: one more item
        for every Foresight the player has used (two for a v2 use) — user
        request: "after using the card 'foresight', make the player draw 1 extra
        item each run" — plus the DEALER card's own extra item (user request:
        "dealer: draw one more item each run").

        It is DERIVED rather than stored, exactly as max_energy is, so using a
        Foresight or buying a Dealer takes effect immediately and a save has
        nothing extra to keep in step. The end-of-run refresh, the saved-hand
        restore and the DECK button all read this one number (see
        _cycle_deck / draw_deck_hand).
        """
        return HAND_SIZE + self.foresight_draws + self._dealer_draws()

    def _dealer_draws(self):
        """The extra items the Dealer card draws per run (0 without it).

        The one card-side way the hand grows (Foresight is an action), so the
        draw, the saved-hand restore and the DECK button all widen together —
        they all read hand_size.
        """
        return self.card_magnitude(Card.DEALER, "draws")

    def _card_capacity_for(self, value):
        """The card area's size once ``value`` is owned — any number of cards.

        User request: "make the player able to have any number of cards". The
        area has no cap, so this is SLOTS_UNLIMITED whatever is being added;
        it is kept as the one place every path that adds a card asks (a purchase,
        a pack's pick, a random grant, a Recognition copy), because a card still
        needs a board square to lie on and this is where that is checked.

        ``value`` is unused: it existed for Essence, whose "-1 slot" has nothing
        to shrink now that there is no limit (see Card.DESCRIPTIONS). The
        parameter is kept because every caller passes the card it is adding.
        """
        return SLOTS_UNLIMITED

    def _card_sold_message(self, card, message):
        """``message`` plus whatever the card does when it LEAVES by sale.

        Essence distils into ESSENCE_TOKENS random permanent Spirit tokens when
        it is sold (by the sell key or by the Death action — both go through
        here), and the sale message says so. Every other card just keeps its
        sale message, so a new whole card only has to declare its own rule in
        this one place.

        A sale is also what lifts the Deal breaker trial's gag, so EVERY sale
        is recorded on the game here — this is the one place a card leaves by
        SALE (see Game.card_sold / _deal_breaker_gags). The record is a fact
        about the player rather than about the run, so it is kept (and saved)
        whether or not the trial is in play at the time, and the "paid off"
        note is added on the sale that actually lifts the gag, not on every
        later one.
        """
        lifted = not self.card_sold
        self.card_sold = True
        if lifted and self._has_trial(Trial.DEAL_BREAKER):
            message += " — Deal breaker paid off: your blocks score again"
        if card.value != Card.ESSENCE:
            return message
        granted = self._grant_permanent_tokens(ESSENCE_TOKENS)
        if not granted:
            return (f"{message} — no room for its Spirit tokens "
                    f"({MAX_TOKENS} max)")
        plural = "" if granted == 1 else "s"
        return (f"{message} — {granted} permanent Spirit token{plural} "
                f"distilled from its essence")

    def _grant_permanent_tokens(self, count):
        """Grant ``count`` random PERMANENT Spirit tokens (see ScorerToken).

        A token is a whole random block's scorer kept forever: a scorer from the
        shop's pool (never a run role, which a token cannot use, and never the
        no-scorer NONE), its own rolled magnitude, and random effects like a
        random block carries — so an Effective token can actually pay off. The
        token column caps at MAX_TOKENS; only what fits is granted, and the
        caller reports it. Returns how many were granted.
        """
        pool = [s for s in Scorer.SHOP_ORDER
                if s not in (Scorer.START, Scorer.FINISH, Scorer.NONE)]
        granted = 0
        for _ in range(count):
            if len(self.tokens) >= MAX_TOKENS:
                break
            # A token is a whole random block, so its parts are drawn exactly the
            # way a random block's are: by RARITY (see component_choice /
            # effect_sample), which is the frequency rule every other pool uses.
            scorer = component_choice(Component.SCORER, pool)
            shape = component_choice(Component.SHAPE, Shape.ORDER)
            effects = effect_sample(random_effect_count())
            shape, effects = role_block_parts(scorer, shape, effects)
            block = Block(0, 0, shape=shape, effect=Effect.NONE, scorer=scorer,
                          effects=effects)
            # A token's block rolls its magnitudes like any other block (see
            # rolling.roll_item_magnitudes).
            roll_item_magnitudes(block)
            # A permanent token's Random/Lucky reward is rolled once, here, and
            # kept for every run the token fires in (see _roll_kept_reward).
            self._roll_kept_reward(block)
            token = ScorerToken(block)
            self.tokens.append(token)
            self._on_item_gained(token)
            granted += 1
        return granted