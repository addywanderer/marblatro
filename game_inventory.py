"""The Spirit tokens the player holds, and banking or selling what is selected."""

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
    Keyword,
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
    Rarity,
    Scorer,
    Shape,
    Structure,
    Trial,
    block_price_for,
    card_description,
    card_price_for,
    card_scorer,
    effect_component_price,
    effect_description,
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
    owned_copy,
    resource_point_label,
)
from marble import Marble, _configure_marble_type
from physics import PhysicsEngine
from shop import Shop
from toolbox import Toolbox


class InventoryMixin:
    """The inventory panel's state: the page it shows, its buttons, the
    Spirit tokens it holds, and selling or upgrading a selection."""


    def _fire_token(self, token, marble):
        """Fire one Spirit token: its block, exactly as a collision would.

        The block's own scorer pays through the same path a marble's touch uses
        (so every board-relative payoff reads the token's cell), and the cards
        whose group matches the block fire with it. A Random/Lucky token's block
        already carries its reward — decided when the block was sacrificed and
        kept for every run (see _roll_kept_reward), so it repeats here rather
        than rolling afresh — and a multiplier token pays its xMult where it
        fires, exactly as the collision its block would have got (see
        _apply_xmult_now).
        """
        block = token.block
        token.fired = True
        if block.scorer in (Scorer.LUCKY, Scorer.RANDOM):
            self._run_random_result(block, block.scorer)
        self._apply_block_score_effect(marble, block)
        self._apply_cards_on_collision(block, marble)
        self._spawn_token_particle(token, block)

    def _apply_tokens(self):
        """Fire every Spirit token whose payoff belongs to the run's start.

        Each token fires as if a marble had collided with its kept block (see
        _fire_token). A token whose payoff is a MULTIPLIER is held back for the
        run's END instead — its xMult is part of what the run settles on — and
        is only ARMED here, which is also what makes the run it belongs to the
        one that spends it: a token created mid-run is never armed (see
        _apply_end_tokens).
        """
        if not self.tokens or not self.marbles:
            return
        marble = self.marbles[0]
        for token in list(self.tokens):
            # A token with nothing to fire is skipped silently (a Random/Lucky
            # token still needs its pre-rolled result, drawn when it fires).
            token.armed = False
            if token.fires_at_end:
                token.armed = True
                continue
            self._fire_token(token, marble)

    def _apply_end_tokens(self):
        """Fire the Spirit tokens whose payoff belongs to the run's END.

        Called by the run's finish path before the banked cards' xMult lands
        (see _flush_run_xmult): a multiplier token is a run-end payoff, so this
        is where its xMult — and the cards that fire with it — is paid. Only a
        token the run's start ARMED fires here, so a token created mid-run is
        left for the next run.
        """
        if not self.tokens or not self.marbles:
            return
        marble = self.marbles[0]
        for token in list(self.tokens):
            if not token.armed:
                continue
            token.armed = False
            self._fire_token(token, marble)

    def _spawn_token_particle(self, token, block):
        """Pop the token's chip as it fires (so a run start shows it working)."""
        rect = self._token_rect(self.tokens.index(token)) if token in self.tokens else None
        text = self._particle_amount_text(token.scorer_amount)
        if text in ("0", ""):
            text = token.name
        if rect is None:
            self._spawn_block_particle(block, text, Scorer.color(token.scorer))
        else:
            self._spawn_score_particle(rect.centerx, rect.centery, text,
                                       Scorer.color(token.scorer))

    def _token_rect(self, index):
        """Screen rect of the Spirit token at ``index``: the square it stands on.

        A token is part of what the player owns, so it lies on a board square
        like every other item (see Game.ensure_board_cells). None when the board
        had no room for it.
        """
        token = self.tokens[index] if 0 <= index < len(self.tokens) else None
        if token is None:
            return None
        self.ensure_board_cells()
        cell = self.item_cell(token)
        if cell is None:
            return None
        return self._board_item_rect(*cell)

    def inaccessible_rect(self, index):
        """Screen rect of one Odyssey-banked item (see INACCESSIBLE_COORDS).

        The items the Odyssey card has put away sit in their own column to the
        RIGHT of the token column, one slot each, in the order they were put
        away — the same panel language the tokens use (see ui.draw_inaccessible).
        """
        return pygame.Rect(INACCESSIBLE_COORDS[0],
                           INACCESSIBLE_COORDS[1] + index * GRID_SIZE,
                           GRID_SIZE, GRID_SIZE)

    def inaccessible_cap(self):
        """How many items Odyssey may put away at once: one per copy of it.

        The same rule every other capacity in the game follows (Hoard's holds):
        a second copy of the card banks a second item.
        """
        return self._card_count(Card.ODYSSEY)

    def can_bank_selected(self):
        """True when the selected item is one Odyssey could put away (the G key).

        A bankable item is a block or a component (never a card or an action)
        that is actually IN the inventory — a block lifted off the board is not
        in the inventory, so G has nothing to put away.
        """
        item = self.selected_toolbox_item
        if item is None or item not in self.toolbox.items:
            return False
        return getattr(item, "kind", None) in ("block", Component.SHAPE,
                                                Component.EFFECT, Component.SCORER)

    def _bank_selected_item(self):
        """Odyssey: put the selected item away for the run (the G key).

        The item leaves the inventory and waits in its own column beside the
        Spirit tokens (see Game.inaccessible_rect) until the run is over: after
        a finished, CONTINUED run it comes back into the inventory and pays
        ODYSSEY_CASH_FRACTION of its sell price in cash (see
        _return_inaccessible) — a roll reset is a do-over, so a banked item stays
        banked through one, exactly like every other piece of build state.
        Only Odyssey may do this, and only inaccessible_cap-many items at a time:
        one per copy of the card, the rule Hoard's holds follow. An item on its
        way out is dropped from the block being built, so that assignment can
        never point at something that is not in the inventory.
        """
        if not self._has_card(Card.ODYSSEY):
            self._set_shop_message("Only the Odyssey card can put an item away")
            return False
        if not self.can_bank_selected():
            self._set_shop_message(
                "Select a block or component in your inventory first")
            return False
        if len(self.inaccessible) >= self.inaccessible_cap():
            self._set_shop_message(
                f"Odyssey already has {len(self.inaccessible)} item(s) away "
                f"({self.inaccessible_cap()} max)")
            return False
        item = self.selected_toolbox_item
        self.toolbox.remove(item)
        # An item on its way out must not stay assigned to the next block, and
        # the assigned CELL it was tracked by is stale once it is gone.
        self.assigned_toolbox_indexes.pop(item, None)
        self.inaccessible.append(item)
        # What it will pay is decided NOW, from the Odyssey card the player owns
        # at this moment (see _bank_value): the message already promises the
        # figure, so a card sold while the item is away still pays what it
        # promised.
        item.banked_value = self._bank_value(item)
        self._forget_item(item)
        self._set_shop_message(
            f"Odyssey: {self._item_name(item)} waits out this run "
            f"(${item.banked_value} when it returns)")
        sounds.play_coin()
        return True

    def _bank_value(self, item):
        """The cash a banked item pays when it comes back (half its sell price)."""
        return int(self._sell_price(item)
                   * self.card_magnitude(Card.ODYSSEY, "fraction"))

    def _return_inaccessible(self):
        """Give every Odyssey-banked item back after a run, and pay for each.

        Called once a finished run is COMMITTED (see _continue_run), so a
        replayed run
        neither returns the items nor pays — the same rule every other per-run
        gain follows. An item comes back into the inventory (which is unbounded,
        so it always fits: see Toolbox) and pays what it was promised when it
        went away (see _bank_selected_item). Returns the cash paid.
        """
        if not self.inaccessible:
            return 0
        paid = 0
        for item in list(self.inaccessible):
            self.toolbox.add(item)
            self.inaccessible.remove(item)
            paid += getattr(item, "banked_value", self._bank_value(item))
        if paid:
            self.cash += paid
        self._set_shop_message(f"Odyssey returned your item(s): ${paid}")
        return paid

    def token_at(self, pos):
        """Return the token chip at a screen position, or None."""
        for i, token in enumerate(self.tokens):
            rect = self._token_rect(i)
            if rect is not None and rect.collidepoint(pos):
                return token
        return None

    def _advance_tokens(self):
        """Spend one run from each Spirit token and drop the expired ones.

        Called after a finished run. A token that did not fire this run keeps
        all of its runs (one created mid-run had nothing to fire for), and the
        scorer's own self-destruction rules apply: a Satanic token dies with
        its scorer after a single run, and a Sharp token has the same chance to
        be destroyed that a Sharp block or card has — the scorer's own chance
        magnitude (see Scorer.MAGNITUDES).
        """
        kept = []
        for token in self.tokens:
            if not token.fired:
                kept.append(token)
                continue
            token.fired = False
            if token.scorer == Scorer.SATANIC:
                continue  # the scorer destroys itself after a run
            if (token.scorer == Scorer.SHARP
                    and random.random()
                    < components.item_magnitude(token.block, "chance")):
                continue  # the scorer's own self-destruction chance
            if token.runs_left is not None:
                token.runs_left -= 1
                if token.runs_left <= 0:
                    continue
            kept.append(token)
        self.tokens = kept

    def _age_modifiers(self):
        """One run has gone by: age every modifier that counts down.

        Called when a finished run is COMMITTED (see _continue_run), so a replay
        changes nothing. Two modifiers live on a clock (user request):

        * FORGOTTEN loses one stack per run -- "remove 1 stack of forgotten each
          run" -- and an item carrying it cannot be drawn until they are gone
          (see drawable_deck_items). The stacks are also what the player is PAID
          for: for the total amount of forgotten stacks in the deck the player is
          dealt that many random items (user request: "for the total amount of
          stacks of the 'forgotten' modifier in the deck, give the player a
          random item (a random selection of a Random Pack)" -- see
          _grant_forgotten_items, given once per run here).
        * TEMPORARY is destroyed here: "the keyword 'temporary' means it will be
          destroyed next round", which is the run it was made for having ended.
          NOTHING takes its place — the item simply goes (user request: "when a
          temporary item is destroyed because it has the temporary keyword
          (destroyed after the level), don't create a pack in its place"), which
          is the one destruction that pays no pack (compare _pack_from_destruction,
          which every destroyer the PLAYER aims does).
        """
        forgotten = sum(Modifier.stacks(item, Modifier.FORGOTTEN)
                        for item in self.owned_items())
        for item in list(self.owned_items()):
            if Modifier.stacks(item, Modifier.TEMPORARY):
                self._discard_item(item)
                continue
            stacks = Modifier.stacks(item, Modifier.FORGOTTEN)
            if stacks:
                Modifier.set_stacks(item, Modifier.FORGOTTEN, stacks - 1)
        for token in list(self.tokens):
            block = getattr(token, "block", None)
            if block is not None and Modifier.stacks(block, Modifier.TEMPORARY):
                self.tokens.remove(token)
        self._grant_forgotten_items(forgotten)

    def _grant_forgotten_items(self, count):
        """Deal one random item per stack of forgotten (see _age_modifiers).

        User request: "for the total amount of stacks of the 'forgotten'
        modifier in the deck, give the player a random item (a random selection
        of a Random Pack)." Each one is drawn the way a RANDOM pack's option is
        rolled (see Shop._roll_pack_option) and received the way a pack's pick
        is (see _receive_pack_item), so a forgotten stack pays exactly what
        opening a Random Pack would have handed over of that option. An option
        the player cannot take (a UNIQUE item they already own) is skipped rather
        than dealt again. Returns the items that were handed over.
        """
        granted = []
        used = set()
        for _ in range(max(0, int(count))):
            option = self.shop._roll_pack_option(Pack.RANDOM, used)
            if option is None:
                break
            key = offer_key(option)
            if key is not None:
                used.add(key)
            taken, _message = self._receive_pack_item(option)
            if taken:
                granted.append(option)
        if granted:
            names = ", ".join(self._item_name(item) for item in granted)
            self._set_shop_message(
                f"Forgotten paid {len(granted)} random item"
                f"{'s' if len(granted) != 1 else ''}: {names}")
        return granted

    def can_buy_action_upgrade(self, action):
        """True when the UPGRADE tile would actually buy something.

        The tile and the purchase are two answers to one question, so they ask
        it here: an action the player OWNS, that has an upgrade at all (see
        Action.can_upgrade), and that has not already been taken to v2. A
        single-version action, a v2 one and an action still packed and unspent
        (it is not in self.actions until it is taken) therefore wear no tile —
        the UI never offers a purchase that _upgrade_action would refuse (user
        request: "some actions have a 'v2' ui that shows that they can be
        upgraded to have more abilities. if they cannot be upgraded, then the
        ui is lying. if so, remove that ui for that action").
        """
        return (action is not None
                and action in self.actions
                and Action.can_upgrade(action.value)
                and getattr(action, "version", 1) < 2)

    def _action_upgrade_cost(self, action):
        """What taking ``action`` to v2 costs, Inflation's markup included.

        ACTION_UPGRADE_COST for every action, times that action's own multiplier
        (see Action.upgrade_cost_multiplier — the Expansion's whole-board v2 is
        twenty times the ordinary price). One number, read by the purchase, the
        UPGRADE tile's colour, the card's own v1 row and the v2-on-the-shelf
        note, so no two of them can disagree about the price.
        """
        base = ACTION_UPGRADE_COST * Action.upgrade_cost_multiplier(
            getattr(action, "value", None))
        return self._inflated(base)

    def _upgrade_action(self):
        """Upgrade the selected action to v2 for its own upgrade price."""
        action = self.selected_action
        if action is None or action not in self.actions:
            self._set_shop_message("Select an action to upgrade")
            return
        if not Action.can_upgrade(action.value):
            # The card has one version only, so there is nothing to buy — and
            # the UPGRADE button and the "v1" tag are not shown for it either
            # (user request: "only show the 'v1' UI on a card if that card can
            # be upgraded").
            self._set_shop_message(f"{action.name} has no upgrade")
            return
        if action.version >= 2:
            self._set_shop_message(f"{action.name} is already v2")
            return
        cost = self._action_upgrade_cost(action)
        if self.cash < cost:
            self._set_shop_message(f"Need ${cost} to upgrade")
            return
        # A purchase the marble cannot undo: a roll still in flight gives way
        # before the cash leaves the wallet (see _player_changed).
        self._player_changed("an action was upgraded")
        self.cash -= cost
        action.version = 2
        # An action that carries a MAGNITUDE gets stronger in that number, which
        # is what "v2 is much stronger" means for it: the Lantern's magnitude is
        # the items it draws, so its v2 draws twice as many (see
        # MAGNITUDES.ACTIONS). A card with its own v2 wording is not a bigger
        # number but a different rule — the Stormcloud's v2 tears nothing down —
        # so the number it carries is left alone (see Action.upgraded_amount).
        action.amount = Action.upgraded_amount(action.value, action.amount)
        self._set_shop_message(f"{action.name} upgraded to v2 (${cost})")

    def _sell_fraction(self):
        """The fraction of an item's price a plain sale refunds.

        Half normally; the Market whole card raises it to 75%. The Death action
        has its own multipliers (1.5x / 6x) and deliberately does not read this.
        """
        return self.card_magnitude(Card.MARKET, "fraction") or 0.5

    def _sell_price(self, item):
        """The cash a plain sale refunds for an item (its worth x _sell_fraction).

        A structure is FREE (see Structure.PRICES), so it has no purchase price
        to halve: what it is worth is what its OPENING hands over, priced as the
        shop prices that thing (see Structure.worth — user request: "treat
        structures as if the player owns them, with no exceptions. The player
        should be able to discard structures, destroy structures, and sell
        structures").
        """
        return int(self._item_worth(item) * self._sell_fraction())

    def _item_worth(self, item):
        """What an item is worth in cash, before the sale's fraction is taken.

        A structure's worth is what opening it would pay (Structure.worth); a
        block STANDING ON THE BOARD is worth the price of the item it was built
        from (``resale_price``, see _place_block_at / block_resale_price, so a
        wall assembled from nothing is worth $0 rather than the sum of its free
        parts); everything else is worth the price it carries.
        """
        if self.is_structure(item):
            return Structure.worth(item.value)
        if isinstance(item, Block):
            return block_resale_price(item)
        return getattr(item, "price", 0)

    def _role_blocks_owned(self, scorer):
        """How many Start (or Finish) roles of a kind the player could still field.

        Counts the role blocks on the board and in the toolbox plus the
        matching role SCORER components (the same thing taken apart, and the
        only thing an assembled block can become another role block from). A
        spare role is worth one of these; the last one must never be sold,
        because the shop is not guaranteed to offer another and a run needs
        both a Start and a Finish block.
        """
        count = sum(1 for block in self.board_blocks()
                    if getattr(block, "scorer", None) == scorer
                    # A finish block the ALL FINISHES trial put on the wall is
                    # the level's, not one of the player's spare roles: counting
                    # them would make every Finish look sellable.
                    and not getattr(block, "trial_finish", False))
        for item in self.toolbox.items:
            # A block standing on the board is counted above; the item it was
            # built from is that same block, so counting it here would make one
            # placed Start block look like a spare one (and let the player sell
            # the only role the game has left).
            if getattr(item, "placed_cell", None) is not None:
                continue
            role_block = getattr(item, "kind", None) == "block" and item.scorer == scorer
            role_component = item.kind == Component.SCORER and item.value == scorer
            if role_block or role_component:
                count += 1
        return count

    def _unsellable(self, item):
        """True when the item may not be sold at all.

        The rule is the player's own (user request: "I should be able to sell
        everything on the board except for the start and finish blocks, enemies,
        and props"): every item the player owns is for sale — including a block
        standing on the board, which is the player's item like any other — and
        only three things are refused.

        * A START or FINISH block, spare or not: a run needs both roles, and the
          shop is not guaranteed to offer another, so neither is ever sold. The
          matching role SCORER COMPONENTS keep the older, narrower rule (a SPARE
          part may go, the last one may not) because a part is not a role block
          and `_role_blocks_owned` can always leave one of each in place.
        * An ENEMY: it is one of the LEVEL's, a block whose scorer is one of
          Scorer.ENEMY_SCORERS (user request: "make enemies a scorer"), and
          nothing that sells or destroys the player's own items may touch one
          (user request: "they cannot be destroyed by cards that can destroy the
          player's own items").
        * A PROP: the level's own furniture — a wall, a bouncer, a square the ALL
          FINISHES trial turned into a finish block (`is_level_prop`) — belongs
          to the level visit, not to the player.
        """
        if self.is_enemy_item(item):
            return True
        if getattr(item, "is_level_prop", False):
            return True
        if isinstance(item, Block) or getattr(item, "kind", None) == "block":
            return getattr(item, "scorer", None) in (Scorer.START, Scorer.FINISH)
        if getattr(item, "kind", None) == Component.SCORER:
            if item.value not in (Scorer.START, Scorer.FINISH):
                return False
            return self._role_blocks_owned(item.value) <= 1
        return False

    def _unique_refusal(self, item):
        """The message refusing a second copy of a UNIQUE item, or None.

        User request: "add a keyword, 'unique': the player can only obtain one
        copy of this item." The Start and Finish roles are the items that state
        it (see Keyword.unique), and the player's own count of one is what
        _role_blocks_owned already answers — a ready-made role block, the block
        standing on the board and the scorer component it can be rebuilt from are
        all the SAME unique thing.

        Every door that hands an item over asks this before it grants: the shop
        (see _buy_shop_item), a pack's keep (see _receive_pack_item) and a card
        that tries to make a copy (see _action_recognition). Returns None when
        there is nothing to refuse.
        """
        scorer = Keyword.unique_key(item)
        if scorer is None:
            return None
        if self._role_blocks_owned(scorer) <= 0:
            return None
        role = Scorer.name(scorer)
        return (f"Only one {role} block can be owned — you already have one "
                f"(unique)")

    def _showman_copy(self):
        """A fresh COPY of a random item the player owns, for the Showman card.

        User request: "Make the 'showman' card do the following: 1 in 10 shop or
        pack options are replaced with a random item you own." This is the copy
        half: the pool is the player's own PORTABLE goods (see _showman_pool) and
        the pick is uniform, because the card promises "a random item you own"
        and nothing about tiers. Returns None when the player owns nothing that
        could be offered, which leaves the option its roller would have dealt.

        The copy is items.owned_copy — the game's one "a second copy of this
        offer" door (a fresh deep copy with its own magnitudes and effects, no
        board square and a NEW item id, so a DeepSeek's memory of the original
        does not follow it) — and it takes no square of its own: the shelf or the
        pack seats it (see Shop._showman_option).
        """
        pool = self._showman_pool()
        if not pool:
            return None
        copy = owned_copy(random.choice(pool))
        copy.col = 0
        copy.row = 0
        return copy

    def _showman_pool(self):
        """The owned items the Showman may hand back as an option.

        The player's own PORTABLE goods: what the shelf or a pack can hold. Left
        out are the level's furniture (a structure is scenery the visit laid
        out, not stock), the Spirit tokens (a kept block fires on its own rather
        than being placed or poured), and anything UNIQUE, which has no second
        copy to own at all (see _unique_refusal — the same answer the shop, a
        pack's keep and Recognition get).
        """
        pool = []
        for item in self.owned_items():
            if getattr(item, "kind", None) == "structure" or self.is_structure(item):
                continue
            if getattr(item, "kind", None) == "token":
                continue
            if self._unique_refusal(item) is not None:
                continue
            pool.append(item)
        return pool

    def _sell_selected_action(self):
        """Sell the selected action for a fraction of its price.

        A sale is a board edit like any other (user request: "when the player
        assembles or disassembles a block or sells anything, reset the roll"), so
        the roll in flight is reset once the action is known to be the player's
        (see _reset_roll_for_edit).
        """
        action = self.selected_action
        if action is None or action not in self.actions:
            self._set_shop_message("Item is not owned")
            return
        sell_price = self._sell_price(action)
        self._reset_roll_for_edit()
        self.actions.remove(action)
        self.cash += sell_price
        self._clear_action_selection()
        self._set_shop_message(f"Sold {action.name} for ${sell_price}")