"""The one-shot actions (Death, Recognition, Inaction, Spirit, Anointment, ...)."""

import random

import components
import sounds
from blocks import Block
from components import (
    MAGNITUDES,
    Ability,
    Action,
    Card,
    Component,
    Effect,
    Keyword,
    Modifier,
    Pack,
    Quality,
    Scorer,
    Shape,
    Structure,
    Tool,
    Verb,
    buff_payoff_text,
    can_be_used,
    effect_component_price,
    item_energy_cost,
    item_magnitude,
    item_magnitude_slots,
    item_uid,
    set_item_magnitude,
)
from config import *
from items import (
    ActionItem,
    BlockItem,
    ScorerToken,
    ToolItem,
    make_card_item,
    owned_copy,
    roll_ball_pack,
    roll_marble_pack,
)
from rolling import *


def _action_count(amount, minimum=0):
    """An action magnitude as a whole count, rounded half away from zero."""
    value = amount or 0
    if value >= 0:
        return max(minimum, int(float(value) + 0.5))
    return max(minimum, int(float(value) - 0.5))


class ActionsMixin:
    """The one-shot actions (Death, Recognition, Inaction, Spirit,
    Anointment, ...)."""


    def _action_label(self, action):
        """The action's name, and its version only when it HAS one to name.

        A card with a single version (see Action.can_upgrade) says just its
        name in every prompt: "(v1)" would name a version the player can never
        leave, the same claim the corner tag refuses to make (user request:
        "some actions have a 'v2' ui that shows that they can be upgraded to
        have more abilities. if they cannot be upgraded, then the ui is lying.
        if so, remove that ui for that action").
        """
        if not Action.can_upgrade(action.value):
            return action.name
        return f"{action.name} (v{action.version})"

    def _select_action(self, action):
        """Arm an action as the actor; its targets are the rest of the selection.

        An action is selected like every other item (see _toggle_item_selection),
        but it is the ACTOR: the targets it acts on are the items selected after
        it (see Game.selected_targets). S applies it, and nothing happens unless
        it has exactly the number of targets it needs (see _apply_action).
        """
        self._clear_active_selection()
        self.selected_toolbox_item = action
        self.selected_toolbox_index = self._shown_index_of(action)
        self.selected_action = action
        self.selected_action_subject = None
        label = self._action_label(action)
        if Action.optional_target(action.value):
            # Dynamite: a structure if the player points at one, the board
            # itself if they do not (see _action_dynamite).
            self._set_shop_message(
                f"{label} — press S to blast the board open, or click a "
                f"structure to dig or reveal it")
        elif Action.needs_target(action.value):
            what = ("structure" if Action.targets_structures(action.value)
                    else "block/card")
            self._set_shop_message(f"{label} — click a target {what}")
        else:
            # A target-free action acts on the player, not on a piece.
            self._set_shop_message(f"{label} — press S to use")

    def is_action_target(self, item, action=None):
        """True when ``item`` is something an active action can be aimed at.

        A block or a card is the usual subject; a component piece counts too,
        because Strength is aimed at a block, an effect or a scorer (see
        _action_strength) and each action refuses the targets it cannot use.

        ``action`` is the action being aimed: the kind of target it takes comes
        from its own table (see Action.STRUCTURE_TARGET and Action.ANY_TARGET),
        so a Reroll can only ever be pointed at a structure, a Recycling at any
        item the player owns, and every other action never is. Without an action
        the question is the general one — what an action may be aimed
        at — which is what the selection highlight and the tool prompt ask.
        """
        if item is None:
            return False
        action_value = getattr(action, "value", None)
        if action_value == Action.RECOGNITION:
            # Recognition duplicates ANY item the player owns, an action
            # included (its own handler refuses tokens and enemies).
            return self._takes_any_item(item)
        if action_value == Action.STRENGTH:
            # Strength is the magnifier: it may be aimed at any owned item that
            # actually carries a magnitude, whatever its kind. Cards, blocks and
            # parts keep the ordinary target highlight; the handler still refuses
            # one that pays no number.
            kind = getattr(item, "kind", None)
            if isinstance(item, Block):
                return True
            if kind in ("card", "block", Component.EFFECT, Component.SCORER):
                return True
            if not self.owns_item(item):
                return False
            return components.has_magnitude(item)
        if Action.grants_a_buff(getattr(action, "value", None)):
            # The six +buff cards take ANY of the player's items — an ACTION
            # included, because teaching a card a verb is half of what they do
            # (see Action.BUFF_TARGET). Their handler refuses the kinds that can
            # hold nothing (a whole card is never played, a part is not a card).
            return self._takes_any_item(item) or getattr(item, "kind", None) in (
                "action", "passive", "tool", "card")
        if Action.targets_used(getattr(action, "value", None)):
            # The Lacquer is aimed at something the player USES UP — an action
            # or a tool — which is the one case where an action may be a target
            # (see Action.USED_TARGET). A whole card is never played, so it is
            # refused even here.
            return getattr(item, "kind", None) in ("action", "tool")
        if getattr(item, "kind", None) == "action":
            return False
        if (self.is_structure(item) and action is not None
                and Verb.of(action)):
            # ANY card that carries a verb is aimed at a structure as well as at
            # whatever its own handler takes (see Verb.of / Action.carried_verbs):
            # a Multicard that ate one, and any item a +Break-style BUFF taught.
            return True
        if (self.is_structure(item) and action is not None
                and getattr(action, "value", None) == Action.DEATH):
            # Death SELLS what it is aimed at, and a structure is the player's
            # item like any other (user request: "treat structures as if the
            # player owns them, with no exceptions. The player should be able to
            # discard structures, destroy structures, and sell structures").
            return True
        if Action.targets_structures(getattr(action, "value", None)):
            return self.is_structure(item)
        if Action.targets_anything(getattr(action, "value", None)):
            # Recycling is aimed at whatever the player wants to put back in the
            # deck, so any of their items will do (a tool and a component are
            # items like the rest).
            return self._takes_any_item(item)
        return (isinstance(item, Block)
                or getattr(item, "kind", None) in ("block", "card",
                                                   Component.EFFECT,
                                                   Component.SCORER))

    def _takes_any_item(self, item):
        """True when an action that takes ANY item may be pointed at this one.

        An action is still never a target (see is_action_target above), a Spirit
        token is LIVE for its run rather than a card in the deck (see
        _stays_out_of_the_deck), and a thing the player does not own — the level's
        own blocks, an offer still on the shelf — cannot be picked up by the
        highlight either.

        A STRUCTURE is the player's item like any other (user request: "treat
        structures as if the player owns them, with no exceptions. The player
        should be able to discard structures, destroy structures, and sell
        structures"), so the cards that take any of the player's items take a door
        too: Toad juice destroys one, Recycling puts it back in the deck, and a
        +buff card can be grafted onto it. Opening a door with a TOOL is still
        what its own verbs are for (see _apply_tool).
        """
        if getattr(item, "kind", None) == "token":
            return False
        return self.owns_item(item) or isinstance(item, Block)

    def _clear_action_selection(self, announce=True):
        """Deselect the current action and its subject.

        The action leaves the SELECTION too: it was selected like any other item
        (see _toggle_item_selection), so cancelling it drops its selection frame
        with it and leaves the first remaining item as the actor. A used-up
        action is dropped quietly — it is gone, so there is nothing to announce.
        """
        action = self.selected_action
        self.selected_action = None
        self.selected_action_subject = None
        if action is not None and self.is_item_selected(action):
            self._unselect_item(action, announce=announce)

    def _use_ability(self):
        """The S key: fire the actor's ABILITY, if it has one it can use.

        This is the one door S comes through (see components.Ability). The actor
        is the first of the items S acts on -- the armed action, then the armed
        tool, then whatever is held -- and the ability table says what it needs,
        what it costs and which method carries it out (Ability.HANDLERS). Every
        capability therefore shares one dispatch, one vocabulary and one hint.

        Returns False when S should fall through to the board-building meanings
        (assembling parts into a block, taking a block apart, building a plain
        wall): that happens when the actor has no ability at all, or has one whose
        targets are not met yet -- a Wasteful block with nothing selected beside
        it keeps the ordinary S meanings (see _use_wasteful).
        """
        for actor in (self.selected_action, getattr(self, "selected_tool", None),
                      self.selected_toolbox_item):
            ability = Ability.of(actor)
            if ability is None or not self._ability_is_ready(ability, actor):
                continue
            # The handler is looked up from the table, so an ability that exists
            # is an ability the game can actually fire.
            getattr(self, Ability.handler(ability))(actor)
            return True
        return False

    def _ability_is_ready(self, ability, actor):
        """True when the actor's ability has the targets it asks for."""
        if ability == Ability.OPEN:
            # The opener itself must still carry the verb it is armed with: a
            # tool, or a block a BUFF taught (see Verb.of).
            return bool(Verb.of(actor))
        if ability == Ability.MODIFY:
            target_kind = Tool.modify_target(getattr(actor, "value", None))
            targets = [item for item in self.selected_targets() if item is not actor]
            if target_kind == "card":
                return bool([item for item in targets
                             if getattr(item, "kind", None) == "card"])
            return bool(targets)
        if ability == Ability.ENCHANT:
            # A graft needs ONE other item of the player's to be poured onto
            # (see _apply_modifier_item, which says why it was refused).
            return bool([item for item in self.selected_targets() if item is not actor])
        if ability == Ability.DISCARD:
            return bool([item for item in self.selected_targets()
                         if item is not actor])
        return True

    def _free_uses_granted(self, action):
        """How many free uses a tiered/negative special action carries.

        User request: "for cleansweep, toad juice, lacquer, make the golden or
        negative version have an extra free use that does not discard the tool
        and costs no energy. Make the diamond version have 3 extra free uses."
        The verb +tools (+Break, +Fix, +Dig, +Reveal) join them because a verb
        is binary, so their tiers do not change what they do.
        """
        if getattr(action, "value", None) not in Action.FREE_USE_MODIFIER_ACTIONS:
            return 0
        if Quality.of(action) == Quality.DIAMOND:
            return 3
        if (Quality.of(action) == Quality.GOLDEN
                or Modifier.has(action, Modifier.NEGATIVE)):
            return 1
        return 0

    def _free_uses_left(self, action):
        granted = self._free_uses_granted(action)
        spent = int(getattr(action, "modifier_free_uses_spent", 0) or 0)
        return max(0, granted - spent)

    def _action_free_use(self, action):
        return self._free_uses_left(action) > 0

    def _apply_action(self, actor=None):
        """Apply the actor action to its targets (the S key).

        The action is the FIRST selected item and what it acts on is everything
        selected behind it (user request: "assume all items selected other than
        the first one is a target item"). If there are not the right number of
        targets, NOTHING happens (user request: "if there are not the right
        number of target items, make nothing happen") — the action is not spent.
        An action that acts on the player rather than on a block or card (see
        Action.needs_target) needs no target at all.
        """
        action = self.selected_action
        if action is None or action not in self.actions:
            self._set_shop_message("Select an action first")
            return False
        needed = self.required_targets(action)
        # Everything selected BESIDES the action is a target for it (user
        # request: "assume all items selected other than the first one is a
        # target item").
        targets = [t for t in self.selection
                   if t is not action and self.is_action_target(t, action)]
        if Action.optional_target(getattr(action, "value", None)):
            # An action that takes a structure IF there is one (Dynamite) is
            # used bare or on exactly one: two structures would be ambiguous,
            # and the card's own handler decides what no target means.
            if len(targets) > 1:
                self._set_shop_message(
                    f"{action.name} takes no target or 1 structure — "
                    f"{len(targets)} selected")
                return False
        elif needed == 0 and Action.carried_verbs(action):
            # A card that CARRIES a verb can be pointed at a door even when its
            # own use asks for no target (a +Break on a Lantern, say): bare it
            # does what it always did, aimed at a structure it opens it (see
            # _open_with_verb). Same shape as the Dynamite's optional target, and
            # the one structure it is aimed at comes back as one target.
            if len(targets) > 1:
                self._set_shop_message(
                    f"{action.name} takes a structure or nothing — "
                    f"{len(targets)} selected")
                return False
        elif needed is not None and len(targets) != needed:
            # Not the right number of targets: nothing happens at all.
            self._set_shop_message(
                f"{action.name} needs {needed} target"
                f"{'' if needed == 1 else 's'} — {len(targets)} selected")
            return False
        # A golden/negative Cleansweep, Toad juice or Lacquer has one free use
        # (a diamond three): it costs no energy and does not consume the card.
        free_use = self._action_free_use(action)
        # An action that asks for ENERGY (see Action.ENERGY) is paid for out of
        # the run's own budget, exactly as a tool is: nothing happens — and
        # nothing is spent — when the budget cannot cover it.
        cost = 0 if free_use else item_energy_cost(action)
        if self.energy < cost:
            self._set_shop_message(
                f"Out of energy — {self.max_energy} a roll, back at the next one")
            return False
        subject = targets[0] if targets else None
        self.selected_action_subject = subject
        if action.value != Action.EYEBALL:
            # Using a card is the player's own doing, which the marble cannot
            # undo: while the marble is still rolling the roll gives way HERE,
            # before the card does anything, so what the card does lands on the
            # board the reset handed back (see _player_changed — user request:
            # "if the marble is rolling and the player does anything at all to
            # modify the board, then reset the run"). The Eyeball is the one card
            # that only ARMS a pick — nothing is spent or changed until a card is
            # really drawn (see _click_deck_pick, which is where it gives way).
            self._player_changed("an action was used")
        applied = False
        if (self.is_structure(subject)
                and not Action.targets_structures(action.value)
                and Verb.of(action)):
            # A card that carries a verb (a BUFF taught it, or a Multicard stole
            # one) opened on a structure OPENS it, exactly as a tool does (see
            # is_action_target, which is what let the structure be its target).
            # A structure is the player's item like any other, so an action that
            # does not open anything — Death, which SELLS it — falls through to
            # its own handler (user request: "The player should be able to
            # discard structures, destroy structures, and sell structures").
            applied = self._open_with_verb(action, subject)
        elif action.value == Action.CLEANSWEEP:
            applied = self._action_cleansweep(action)
        elif action.value == Action.EXPANSION:
            applied = self._action_expansion(action)
        elif action.value == Action.BRAINSTORM:
            applied = self._action_brainstorm(action)
        elif action.value == Action.MASS_PRODUCTION:
            applied = self._action_mass_production(action)
        elif action.value == Action.GRACE:
            applied = self._action_grace(action)
        elif action.value == Action.INACTION:
            applied = self._action_inaction(action)
        elif action.value == Action.FORESIGHT:
            applied = self._action_foresight(action)
        elif action.value == Action.LANTERN:
            applied = self._action_lantern(action)
        elif action.value == Action.EYEBALL:
            applied = self._action_eyeball(action)
        elif action.value == Action.DEEP_POCKETS:
            applied = self._action_deep_pockets(action)
        elif action.value == Action.NASTY_COCKTAIL:
            applied = self._action_nasty_cocktail(action)
        elif action.value == Action.DEATH:
            applied = self._action_death(action, subject)
        elif action.value == Action.RECOGNITION:
            applied = self._action_recognition(action, subject)
        elif action.value == Action.DEJA_VU:
            applied = self._action_deja_vu(action, subject)
        elif action.value == Action.ANOINTMENT:
            applied = self._action_anointment(action, subject)
        elif action.value == Action.STRENGTH:
            applied = self._action_strength(action, subject)
        elif action.value == Action.SPIRIT:
            applied = self._action_spirit(action, subject)
        elif action.value == Action.REROLL:
            applied = self._action_reroll(action, subject)
        elif action.value == Action.DYNAMITE:
            applied = self._action_dynamite(action, subject)
        elif action.value == Action.HORSESHOE:
            applied = self._action_horseshoe(action)
        elif action.value == Action.RECYCLING:
            applied = self._action_recycling(action, subject)
        elif action.value == Action.STORMCLOUD:
            applied = self._action_stormcloud(action, subject)
        elif action.value == Action.FLOOR_PLANS:
            applied = self._action_floor_plans(action)
        elif action.value == Action.TOAD_JUICE:
            applied = self._action_toad_juice(action, subject)
        elif action.value == Action.LACQUER:
            applied = self._action_lacquer(action, subject)
        elif action.value == Action.JUG_OF_INFINITE_LIQUIDS:
            applied = self._action_jug_of_infinite_liquids(action)
        elif action.value == Action.MULTICARD:
            applied = self._action_multicard(action, subject)
        elif action.value == Action.LIGHTNING_IN_A_BOTTLE:
            applied = self._action_lightning_in_a_bottle(action, subject)
        elif action.value == Action.DEEPSEEK:
            applied = self._action_deepseek(action, subject)
        elif action.value in Action.BUFFS:
            applied = self._action_buff(action, subject)
        else:
            self._set_shop_message("That action does nothing yet")
            return False
        if applied:
            if getattr(self, "deck_pick_action", None) is action:
                # Eyeball has only ARMED its pick: it is paid for when the
                # cards are actually drawn (see _finish_deck_pick), so closing
                # the deck costs nothing.
                return applied
            if free_use:
                action.modifier_free_uses_spent = int(
                    getattr(action, "modifier_free_uses_spent", 0) or 0) + 1
                self._consume_action(action, keep=True)
                return applied
            # The card was used, which the marble cannot undo — the roll already
            # gave way for it above (see _player_changed).
            self.energy -= cost
            self._consume_action(action)
        return applied

    def _discard_used_card(self, card):
        """Spend a card BECAUSE IT WAS USED — unless it survives its use.

        The one rule behind every spent action: a used action (see
        _consume_action) and a Reroll turning a structure over (see
        _action_reroll). A card that survives its use (see Keyword.survives:
        REUSABLE, or an exhausting card with protected uses left) simply stays
        where it is.

        The fate of the rest follows the item's own kind and rules:

        * a LANTERN and an EXHAUSTING card are DISCARDED back into the deck (user
          request: "make mime, lantern, trashcan, discard instead of
          destroying"), where a later draw can deal them again;
        * any other used action is destroyed for good (see _discard_item).

        Returns True when the card left its square.
        """
        if Keyword.survives(card):
            return False
        if (getattr(card, "value", None) == Action.LANTERN
                or Keyword.exhaust_left(card) is not None):
            return self._discard_to_deck(card)
        return self._discard_item(card)

    def _consume_action(self, action, keep=False):
        """Use a card up: it is DISCARDED, unless it survives the use.

        User request: "when a card is used, discard it unless it has the keyword
        reusable." A used action goes through the ordinary fate door (see
        _discard_used_card) — a Lantern and an exhausting card are discarded back
        into the deck, any other spent action is destroyed — while an action
        carrying the REUSABLE modifier stays exactly where it was and can simply
        be used again. Either way its energy has already been spent (see
        _apply_action).

        An EXHAUSTING card spends one of its protected uses here (see
        _spend_exhaust_use): while it has protected uses left it stays in hand,
        and the next use after those run out discards it back into the deck (user
        request: "exhaust 1 means that that item can be used once and not
        discarded, but if it is used again after that, then it will be
        discarded").

        ``keep`` is a free use of a golden/negative/diamond special action: the
        card stays without spending an exhaust use, and its energy was already
        waived.

        Using an action also turns the inventory's selection over (see
        _reshuffle_inventory): the inventory holds everything the player owns,
        and what its panel shows is a random draw from it.
        """
        if not keep:
            has_exhaust = Keyword.exhaust_left(action) is not None
            exhausted = self._spend_exhaust_use(action)
            if has_exhaust:
                if exhausted and self._discard_to_deck(action):
                    note = (f"{self._item_name(action)} is exhausted — "
                            f"discarded back into the deck")
                    self._set_shop_message(
                        f"{self.shop_message} — {note}"
                        if self.shop_message else note)
            else:
                self._discard_used_card(action)
        self._clear_action_selection(announce=False)
        self._reshuffle_inventory()

    def _spend_exhaust_use(self, card):
        """Spend one of an exhausting item's protected uses.

        "Exhaust N" means the card can be used N times WITHOUT being discarded;
        the next use after those N discards it back into the deck. The count
        comes off the item here, before its fate is decided (see _consume_action
        / _use_up_tool): while it has protected uses left it survives, and the
        use that finds NONE left discards it. An item with no exhaust row (see
        Action.EXHAUST) and no EXHAUST modifier is untouched.

        Returns True when the card has no protected uses left and so must be
        discarded by this use.
        """
        left = Keyword.exhaust_left(card)
        if left is None:
            return False
        if left <= 0:
            return True
        Modifier.set_stacks(card, Modifier.EXHAUST, left - 1)
        return False

    def _action_cleansweep(self, action):
        """Cleansweep fills every empty unlocked board square with a random card.

        User request: "make the 'cleansweep' tool, instead of creating 5 cards,
        fill every empty unlocked board square with a random card (item with the
        unplayable keyword)." The board IS the card area (see
        Game.ensure_board_cells), so "every empty square" is every unlocked
        square nothing stands on — no block, no item, and no square a placed
        block's item still keeps for itself (see Game._clean_sweep_cells).

        The sweep is paid for with the whole purse — v1 leaves the player with
        $0 — while v2 spares it. The cards come from the same pool a converted
        card does (see _draw_random_card_value), and the sweep's OWN cards are
        kept apart from each other: one sweep never stands two of the same card
        side by side, even though duplicates are allowed everywhere now (the
        one-copy rule is gone — user request: "remove the one-copy rule"); once
        the pool is exhausted it repeats, so a wide board is filled to the last
        square. Refused when the board has no empty square to sweep, because
        then there is nothing to fill and the cash would go for nothing.
        """
        cells = self._clean_sweep_cells()
        if not cells:
            self._set_shop_message(
                "No empty unlocked board square — nothing to sweep")
            return False
        spent = 0 if action.version >= 2 else self.cash
        self.cash -= spent
        drawn = 0
        drawn_values = set()
        for cell in cells:
            value = self._draw_random_card_value(drawn_values)
            if value is None:
                break
            drawn_values.add(value)
            card = make_card_item(value)
            # The square it is swept onto is set FIRST: a card that already has
            # a square is not seated again (see Game._on_item_gained), so the
            # sweep fills exactly the squares it counted.
            self.set_item_cell(card, cell)
            card = self._adopt_card(card) or card
            self._discover_owned_card(card.value)
            drawn += 1
        cards_text = f"{drawn} card{'' if drawn == 1 else 's'}"
        if spent:
            self._set_shop_message(f"Cleansweep swept ${spent} into {cards_text}")
        else:
            self._set_shop_message(f"Cleansweep drew {cards_text}")
        if drawn:
            sounds.play_coin()
        return True

    def _clean_sweep_cells(self):
        """The empty unlocked squares Cleansweep fills, in reading order.

        "Empty" is the board's own word for it: a square nothing is laid out on
        (see Game.ensure_board_cells, whose claimed set is the blocks, every
        item's own square, the spots placed blocks keep and the shop's offers).
        """
        claimed = self.ensure_board_cells()
        return sorted((cell for cell in self.unlocked_cells
                       if cell not in claimed),
                      key=lambda cell: (cell[1], cell[0]))

    def _action_expansion(self, action):
        """Expansion hands over Board Units: 4 of them (v1) or the whole board (v2).

        User request: "make all items that unlock random board squares give
        board squares instead, unless otherwise stated." A v1 no longer picks
        four squares for the player — it gives four Board Units, which each open
        the locked square the player chooses (see _grant_board_units). The
        UPGRADE states otherwise and keeps its own rule: a v2 unlocks every
        locked square on the board, one frontier ring at a time (see
        _grant_locked_units). Either version is refused (and kept) when the
        board is already fully open, so the action is never wasted on a finished
        board.
        """
        if not self.board_locked():
            self._set_shop_message("The board is already fully unlocked — kept")
            return False
        if action.version < 2:
            self._grant_board_units(_action_count(action.amount))
            return True
        total = 0
        while True:
            granted = self._grant_locked_units(GRID_WIDTH * GRID_HEIGHT,
                                               announce=False)
            if not granted:
                break
            total += granted
        plural = "s" if total != 1 else ""
        self._set_shop_message(
            f"{action.name} unlocked the whole board ({total} square{plural})")
        sounds.play_coin()
        return True

    def _action_brainstorm(self, action):
        """Brainstorm puts Reroll cards on the board: 2 of them, or 4 upgraded.

        User request: "make all reroll mechanics spawn this card on the board
        when triggered." Brainstorm used to bank free shop rerolls (and its
        upgrade halve their price), which the shelf's rework left with nothing
        to spend them on; what it hands over now is the reroll itself — the
        Reroll card (see Game._spawn_reroll_cards). The cards are BOUGHT, not
        earned by a run, so replaying the run does not take them back.
        """
        count = _action_count(action.amount)
        self._spawn_reroll_cards(count)
        return True

    def _action_mass_production(self, action):
        """Mass production multiplies resource points: x3 this run (v1), x2 for good (v2).

        The run factor is applied where a resource point is BANKED (see
        _add_resource_points), so every Shreds/Rubble/Picky trigger of the
        run pays the multiplied fraction, and it is spent when that run's points
        are committed. The permanent factor is set, not multiplied, so a second
        Mass production cannot compound it into a runaway.
        """
        factor = action.amount
        if action.version < 2:
            self.resource_gain_mult = factor
            self._set_shop_message(
                f"{action.name} multiplies this level's resource points by "
                f"{factor:g}")
            return True
        self.resource_gain_bonus = factor
        self._set_shop_message(
            f"{action.name} multiplies resource points by {factor:g} for the "
            "rest of the game")
        return True

    def _action_grace(self, action):
        """Grace makes a run easier: +1 xMult (v1) or a required score of 0 (v2).

        v1 banks xMult the way a Sharp block does, plus one whole point rather
        than a factor ("+1 xMult": a x2.0 bank becomes x3.0, not x4.0), and the
        bonus is recorded on the game so that the run it was used for keeps it
        through a reset, a board edit or a load — it is spent when that run
        ends (see _continue_run). v2 drops the run's score target to 0, which
        the run's own completion check clears whatever it scores
        (score_total >= 0).
        """
        if action.version < 2:
            bonus = action.amount
            self.run_xmult_bonus += bonus
            self.run_xmult_pending += bonus
            self._set_shop_message(
                f"{action.name} added +{bonus:g} xMult to this level "
                f"(x{self.run_xmult_pending:g} banked)")
            return True
        self.required_score = 0
        # An action owns this run's target now: re-deriving it from the run's
        # schedule (see _refresh_run_target, called when the run's trial is
        # bought or changed) must not quietly make the run failable again.
        self.target_forced = True
        self._set_shop_message(
            f"{action.name}: this level needs a score of 0 — it cannot be failed")
        return True

    def _action_inaction(self, action):
        """Inaction does nothing — but banks its magnitude as run energy.

        User request: "make inaction's magnitude 0.5 (gives 0.5 extra energy per
        level)." A v1 use banks that much max energy (saved in
        Game.inaction_used and read by Game.max_energy); a v2's magnitude is
        already doubled, so it buys the whole point at once.
        """
        gained = action.amount or 0
        before = self.max_energy
        self.inaction_used = float(
            getattr(self, "inaction_used", 0) or 0) + gained
        if action.version >= 2:
            self._set_shop_message(
                f"{action.name} did nothing, and added +{gained:g} energy "
                f"({self.max_energy} a level)")
            sounds.play_coin()
            return True
        if self.max_energy > before:
            self._set_shop_message(
                f"{action.name} did nothing — you now have "
                f"{self.max_energy} energy a level")
            sounds.play_coin()
        else:
            self._set_shop_message(
                f"{action.name} did nothing (+{gained:g} max energy, "
                f"{self.max_energy} a level)")
        return True

    def _action_foresight(self, action):
        """Foresight draws one more item every run — for good.

        User request: "after using the card 'foresight', make the player draw 1
        extra item each run". Each use banks FORESIGHT_EXTRA_DRAWS in
        Game.foresight_draws (saved), which Game.hand_size adds to HAND_SIZE, so
        every hand the deck deals from then on — the one a new
        run is built from, and the one a saved game comes back with — is that much
        wider. A v2 hands over TWO uses' worth, so the upgraded card is twice the
        card.
        """
        gains = _action_count(action.amount)
        self.foresight_draws += gains
        self._set_shop_message(
            f"{action.name} added {gains} item{'s' if gains != 1 else ''} to "
            f"every roll's draw — {self.hand_size} a roll now")
        sounds.play_coin()
        return True

    def _action_lantern(self, action):
        """Lantern: draw its magnitude in items from the deck, then discard itself.

        The action's own magnitude is the number of items it draws (see
        MAGNITUDES.ACTIONS), so a Lantern a golem combined with another one
        really does draw twice as many. The items come out of the deck through
        the same door Wasteful uses (see _draw_one_item) and the first takes the
        Lantern's own square, so the draw appears where the light was; the
        Lantern itself is then DISCARDED back into the deck by _consume_action
        (the run counts that discard for the Trash Can card), where a later draw
        can deal it again. With an empty deck nothing happens and nothing is
        spent.
        """
        if not self.deck_items():
            self._set_shop_message("The Lantern needs an item in the deck to draw")
            return False
        draws = max(0, int(action.amount))
        origin = self.item_cell(action)
        left = Keyword.exhaust_left(action)
        stays = left is not None and left > 0
        if not stays:
            # The Lantern is about to be discarded, so its own square is free
            # for the first item it draws. It is left out of the draw pool while
            # it has no square, so it cannot deal itself straight back.
            self.set_item_cell(action, None)
        drawn = []
        for index in range(draws):
            pool = [item for item in self.drawable_deck_items()
                    if item is not action]
            item = self._draw_one_item(origin if index == 0 else None,
                                       pool=pool)
            if item is None:
                break
            drawn.append(item)
        names = ", ".join(self._item_name(item) for item in drawn) or "nothing"
        ending = "and stayed lit" if stays else "and was discarded"
        self._set_shop_message(f"Lantern drew {names} {ending}")
        sounds.play_mech()
        return True

    def _action_eyeball(self, action):
        """Eyeball: the player PICKs the cards they draw out of the deck.

        User request: "pick a card from your deck to draw (1 energy)." The pick
        is made where the deck is shown — the DECK overlay — so using this
        action arms a pick and opens it (see Game.arm_deck_pick /
        Game._click_deck_pick). Nothing is spent until a card is actually
        drawn: closing the overlay keeps the action, so a look is free. The
        action's own magnitude is how many cards it may take, so a golem-folded
        Eyeball takes two.
        """
        if not self.eyeball_cards():
            self._set_shop_message(
                "Eyeball needs a card in the deck to draw — kept")
            return False
        self.arm_deck_pick(action)
        return True

    def _action_deep_pockets(self, action):
        """Deep Pockets: a random pack, paid for with a random structure.

        User request: "create a random pack, destroy a random structure (1
        energy)." The pack comes from the shop's own roller, so it obeys the
        same type, size and ownership rules every other pack does, and it joins
        the player's items on the board (ready to open). The structure is taken
        off the level for this visit — marked SPENT exactly as an opened one is
        (see _consume_structure), so laying the level out again cannot bring it
        back — and its square is left empty. A structure the Hoard card is
        pinning is never picked (see takeable_structures), and a level with
        nothing left standing still hands the pack over: there is simply nothing
        to pull down.
        """
        packs = max(1, int(getattr(action, "amount", 1) or 1))
        made = []
        for _ in range(packs):
            # The pack TYPE is drawn by its rarity (see Pack.RARITIES) from the
            # types the game still deals — no Shape Pack (see Pack.DEALABLE);
            # its SIZE has no tier and is drawn flat.
            pack = self.shop._roll_pack(
                rarity_weighted_choice(Pack.DEALABLE, Pack.rarity),
                random.choice(Pack.SIZE_ORDER))
            self._adopt_pack(pack)
            self._on_item_gained(pack)
            self._discover_pack(pack.pack_type)
            made.append(pack.name)
        destroyed = []
        kept = 0
        for _ in range(packs):
            standing = self.takeable_structures()
            if not standing:
                kept = len(self.level_structures())
                break
            victim = random.choice(standing)
            destroyed.append(self._item_name(victim).lower())
            self._consume_structure(victim, discover=False)
        message = f"{action.name} made {', '.join(made)}"
        if destroyed:
            plural = "" if len(destroyed) == 1 else "s"
            message += (f", pulling down the {', '.join(destroyed)} "
                        f"(structure{plural} gone for this level)")
        elif kept:
            message += (f" — Hoard kept the {kept} structure"
                        f"{'' if kept == 1 else 's'} still standing")
        else:
            message += " — no structure was left to pull down"
        self._set_shop_message(message)
        sounds.play_coin()
        return True

    def _action_nasty_cocktail(self, action):
        """Nasty Cocktail: energy for every modifier riding on the card.

        User request: "gain 1 energy for each unique modifier on this card (0
        energy)". The count is the number of KINDS of modifier the card carries
        (Modifier.of — golden, diamond, forgotten, temporary, token,
        retriggerable, v2, flipped, disabled), however many stacks each has,
        times the action's own magnitude, so a golem-folded cocktail pays
        double. A plain cocktail carries none and would give nothing, so it is
        refused and KEPT rather than wasted — an upgraded (v2) one is a drink
        worth pouring, since v2 is a modifier too.
        """
        kinds = len(Modifier.of(action))
        if not kinds:
            self._set_shop_message(
                f"{action.name} has no modifiers yet — it would give no "
                f"energy, so it is kept")
            return False
        gained = max(1, int(getattr(action, "amount", 1) or 1)) * kinds
        self.energy += gained
        self._set_shop_message(
            f"{action.name} gave {gained} energy "
            f"({kinds} modifier{'' if kinds == 1 else 's'})")
        sounds.play_coin()
        return True

    def _action_death(self, action, subject):
        """Death sells a chosen block or card for 1.5x (v1) / 6x (v2) its price.

        What it sells leaves the board (or the hand) exactly as a sale by the B
        key does, so it is a BOARD EDIT too: the roll in flight is reset before
        the subject goes (user request: "when the player assembles or disassembles
        a block or sells anything, reset the roll"; see _reset_roll_for_edit). A
        refused target resets nothing.
        """
        if self.is_hoarded(subject):
            self._set_shop_message(
                f"Hoard protects {self._item_name(subject)} — it cannot be "
                "destroyed or discarded this level")
            return False
        if self._unsellable(subject):
            if self.is_enemy_item(subject):
                self._set_shop_message(
                    f"The level's {self._item_name(subject)} can't be sold")
            elif getattr(subject, "is_level_prop", False):
                self._set_shop_message(
                    "That block is part of the level -- it can't be sold")
            else:
                self._set_shop_message(
                    "A Start or Finish block can't be sold — a level needs both")
            return False
        multiplier = action.amount
        if getattr(subject, "kind", None) == "card":
            if subject not in self.cards:
                self._set_shop_message("Action target is not owned")
                return False
            gained = int(subject.price * multiplier)
            self._reset_roll_for_edit()
            self.cards.remove(subject)
            # A card sold by an action stops applying at once (see height_factor).
            self._refresh_height_factors()
            self.cash += gained
            self.note_item_sold()
            self._set_shop_message(self._card_sold_message(
                subject, f"{action.name} sold {subject.name} for ${gained}"))
            sounds.play_coin()
            return True
        if isinstance(subject, Block):
            # A placed block sells for its own stored price (what it was placed
            # with), never a recount of its parts.
            gained = int(block_resale_price(subject) * multiplier)
            self._reset_roll_for_edit()
            self.grid.pop((subject.x, subject.y), None)
            if subject.scorer == Scorer.START:
                self.marbles = [m for m in self.marbles
                                if getattr(m, "start_block", None) is not subject]
            # Selling the block sells the item it was built from with it (see
            # _release_block_item) — one existence, one sale. Its switch goes off
            # too: the block is not on the board any more.
            self._forget_item(subject)
            self._release_block_item(subject)
            self._delete_pairing_partners(subject)
            self.cash += gained
            self.note_item_sold()
            self._set_shop_message(f"{action.name} sold {self._item_name(subject)} for ${gained}")
            sounds.play_coin()
            return True
        if subject not in self.toolbox.items and not self.is_structure(subject):
            self._set_shop_message("Action target is not owned")
            return False
        # A STRUCTURE is the player's item like any other (user request: "treat
        # structures as if the player owns them, with no exceptions"): Death
        # takes it for its worth, exactly as it takes a card's price, and the
        # door is spent for this level visit (see _consume_structure).
        if self.is_structure(subject):
            if not self.owns_item(subject):
                self._set_shop_message("Action target is not owned")
                return False
            gained = int(Structure.worth(subject.value) * multiplier)
            name = self._item_name(subject)
            self._reset_roll_for_edit()
            self._consume_structure(subject, discover=False)
            self.cash += gained
            self.note_item_sold()
            self._set_shop_message(
                f"{action.name} sold {name} for ${gained}")
            sounds.play_coin()
            return True
        gained = int(subject.price * multiplier)
        self._reset_roll_for_edit()
        self.toolbox.remove(subject)
        self.assigned_toolbox_indexes.pop(subject, None)
        self._forget_item(subject)
        self._delete_pairing_partners(subject)
        self.cash += gained
        self.note_item_sold()
        self._set_shop_message(f"{action.name} sold {self._item_name(subject)} for ${gained}")
        sounds.play_coin()
        return True

    def _action_recognition(self, action, subject):
        """Recognition duplicates ANY item the player owns for its price.

        User request: "make recognition able to duplicate any item, update its
        info pop-up, and make its magnitude 0.5 (for a price 0.5x less than that
        item's price, not its sell value)." The price charged is the item's
        own purchase price times the action's magnitude, never its sell value.
        """
        if subject is None:
            self._set_shop_message("Recognition needs an item to duplicate")
            return False
        if self.is_enemy_item(subject):
            self._set_shop_message(
                f"The level's {self._item_name(subject)} can't be copied")
            return False
        if not isinstance(subject, Block) and not self.owns_item(subject):
            self._set_shop_message("Action target is not owned")
            return False
        kind = getattr(subject, "kind", None)
        if kind == "token":
            self._set_shop_message("A Spirit token cannot be copied")
            return False
        if kind == "card" and len(self.cards) >= self._card_capacity_for(subject.value):
            self._set_shop_message(f"You can only hold {self.max_cards} cards")
            return False
        price = self._recognition_price(subject)
        cost = int(price * action.amount)
        copy = self._recognition_copy(subject, price)
        refusal = self._unique_refusal(copy)
        if refusal is not None:
            self._set_shop_message(refusal)
            return False
        if self.cash < cost:
            self._set_shop_message(
                f"Need ${cost} to duplicate {self._item_name(subject)}")
            return False
        self._reset_roll_for_edit()
        self._adopt_recognition_copy(copy)
        self.cash -= cost
        if getattr(copy, "portal_number", 0):
            self._set_shop_message(
                f"Recognized a copy of {self._item_name(subject)} "
                f"(portal pair #{copy.portal_number}, ${cost})")
        else:
            self._set_shop_message(
                f"Recognized a copy of {self._item_name(subject)} (${cost})")
        sounds.play_coin()
        return True

    def _recognition_price(self, item):
        """The purchase price Recognition multiplies, never the sell value."""
        if isinstance(item, Block):
            return block_resale_price(item)
        if getattr(item, "kind", None) == "block":
            return getattr(item, "price", 0) or 0
        if self.is_structure(item) or getattr(item, "kind", None) == "structure":
            return Structure.worth(getattr(item, "value", 0))
        return getattr(item, "price", 0) or 0

    def _recognition_copy(self, subject, price):
        """An independent copy of any owned item, exact in every number."""
        if isinstance(subject, Block):
            copy = BlockItem(0, 0, subject.shape, Effect.NONE, subject.scorer,
                             subject.scorer_amount, price,
                             f"{Shape.name(subject.shape)} {Scorer.name(subject.scorer)}",
                             portal_number=self._copy_pair_number(subject),
                             key_number=getattr(subject, "key_number", 0),
                             trigger_limit=getattr(subject, "trigger_limit", 1),
                             trigger_paid=getattr(subject, "trigger_paid", 0),
                             effects=list(subject.effects),
                             effect_amounts=dict(
                                 getattr(subject, "effect_amounts", None) or {}),
                             quality=Quality.of(subject))
            copy._modifiers = dict(getattr(subject, "_modifiers", None) or {}) or None
            magnitudes = dict(getattr(subject, "_magnitudes", None) or {})
            copy._magnitudes = magnitudes or None
            components.copy_magnitude_stages(copy, subject)
            copy.portal_number = self._copy_pair_number(subject)
            return copy
        copy = owned_copy(subject)
        if getattr(copy, "kind", None) == "block":
            copy.col = 0
            copy.row = 0
            copy.portal_number = self._copy_pair_number(subject)
        else:
            copy.col = 0
            copy.row = 0
            if hasattr(copy, "is_level_structure"):
                copy.is_level_structure = False
            if hasattr(copy, "plan_index"):
                copy.plan_index = None
        copy.negative_rolled = True
        return copy

    def _adopt_recognition_copy(self, copy):
        """Seat a Recognition copy in the area its kind belongs to."""
        kind = getattr(copy, "kind", None)
        if kind == "card":
            self._adopt_card(copy)
        elif kind == "action":
            self._adopt_action(copy)
        elif kind == "pack":
            self._adopt_pack(copy)
        else:
            self.toolbox.add(copy)
            self.note_item_obtained()
            self._discover_item_copy(copy)

    def _discover_item_copy(self, item):
        kind = getattr(item, "kind", None)
        if kind == "block":
            self._discover_block(item)
        elif kind in (Component.EFFECT, Component.SCORER):
            self._discover_component(kind, item.value)
        elif kind in ("tool", "passive"):
            self._discover_tool_or_passive(item)
        elif kind == "structure":
            self._discover_structure(item.value)

    def _copy_pair_number(self, subject):
        """The portal number a duplicate of ``subject`` should arrive with.

        User request: "when duplicating a portal, make the duplicate have the
        same key as the original (so the original and the duplicate are linked and
        teleport marbles to each other) unless there is already another portal
        with that key." So the copy is a HALF of the same pair when the key is the
        original's alone (a lone portal gains the partner it needs), and a fresh
        key when the original already has another portal on it — a third portal
        in a pair's group would teleport between three doors instead of two.

        Anything that is not a portal has no pairing number, so it reads 0.
        """
        number = getattr(subject, "portal_number", 0)
        if not number:
            return 0
        if self._other_portal_with_key(number, subject):
            return next_portal_number()
        return number

    def _other_portal_with_key(self, number, subject):
        """Whether a portal other than ``subject`` already carries ``number``.

        A placed block and the inventory item it was built from are ONE
        existence (see Game._place_block_at), so the block's own item — and the
        item's own block — are not counted as somebody else.
        """
        if not number:
            return False
        source = getattr(subject, "source_item", None)
        for block in self.board_blocks():
            if block is subject or getattr(block, "portal_number", 0) != number:
                continue
            if getattr(block, "source_item", None) is subject:
                continue
            return True
        for item in self.toolbox.every_item():
            if item is subject or item is source:
                continue
            if getattr(item, "portal_number", 0) != number:
                continue
            return True
        return False

    def _action_deja_vu(self, action, subject):
        """Deja Vu gives a chosen block more triggers: +1 (v1) or +100 (v2).

        The trigger limit is raised like a paid upgrade, but no cash is paid,
        so nothing is added to the block's refundable trigger_paid. A block on
        the BOARD also gains the extra triggers right now (so the action can
        revive a block that has already spent its triggers), while a toolbox
        block takes the new limit with it when it is placed. Blocks that never
        spend a trigger are refused: the run roles (they score for free every
        time) and a block with no scorer (which has no payoff to trigger), so
        the action is never wasted.
        """
        if isinstance(subject, Block):
            if self.grid.get((subject.x, subject.y)) is not subject:
                self._set_shop_message("Action target is not on the board")
                return False
        elif getattr(subject, "kind", None) == "block":
            if subject not in self.toolbox.items:
                self._set_shop_message("Action target is not owned")
                return False
        else:
            self._set_shop_message("Deja Vu targets a block")
            return False
        if subject.scorer in (Scorer.START, Scorer.FINISH):
            self._set_shop_message("Role blocks never spend triggers")
            return False
        if subject.scorer == Scorer.NONE:
            self._set_shop_message("That block has no scorer to trigger")
            return False
        gained = _action_count(action.amount)
        subject.trigger_limit += gained
        if isinstance(subject, Block):
            subject.triggers_left += gained
        self._add_portal_pair_triggers(subject, gained)
        self._set_shop_message(
            f"{action.name} gave {self._item_name(subject)} +{gained} triggers "
            f"(now {self._trigger_limit(subject)})")
        return True

    def _add_portal_pair_triggers(self, block, amount):
        """Give a portal's partners the same extra triggers (and its new limit).

        A portal pair shares one trigger count, so a Deja Vu upgrade on one
        half has to reach the other halves too: otherwise the next contact would
        sync them back down to the lower count and waste the upgrade. Every
        portal sharing the number is upgraded — Recognition can leave more than
        two of them (see _delete_paired_portal). The partner may be unplaced (a
        toolbox block, which has no trigger count of its own yet), so only its
        limit is carried over then.
        """
        if not getattr(block, "has_effect", lambda e: False)(Effect.PORTAL):
            return
        number = getattr(block, "portal_number", 0)
        if not number:
            return
        for other in list(self.toolbox.items) + self.board_blocks():
            if other is block or getattr(other, "portal_number", 0) != number:
                continue
            if getattr(other, "placed_cell", None) is not None:
                # Its BLOCK is the copy that matters, and that block is in
                # board_blocks(): touching both would upgrade one portal twice.
                continue
            other.trigger_limit = block.trigger_limit
            if hasattr(other, "triggers_left"):
                other.triggers_left += amount

    def _enchant_block(self, item, effect):
        """Give a block one extra effect and reprice it for the new part.

        The effect arrives with its own rolled magnitude (see
        roll_effect_magnitude), and the block is repriced by the effect's
        CATALOG price — never by the strength it rolled — so the block's resale
        value (what a sale, a Death action, and the Painting condition read)
        keeps matching what the block is made of without charging for luck.
        """
        item.effects.append(effect)
        magnitude = roll_effect_magnitude(effect)
        if magnitude:
            item.effect_amounts[effect] = magnitude
        added = effect_component_price(effect)
        for attr in ("price", "resale_price"):
            if hasattr(item, attr):
                setattr(item, attr, getattr(item, attr) + added)

    def _random_new_effects(self, item, count):
        """``count`` random real effects the block does not already have.

        Drawn by RARITY, like every other pool of parts (see
        rolling.weighted_sample_without_replacement / component_weight): an
        effect comes up as often as its own tier says, so a Common blessing is
        the ordinary find and a Legendary one is rare (user request: "for
        everything that has a rarity, make things with higher rarities occur
        less frequently", using the rarity-to-frequency rule items already
        follow). The old flat shuffle handed a Legendary effect out exactly as
        often as a Common one — four times its share.

        The effects are picked WITHOUT replacement, so one blessing never adds
        the same effect twice, and a Portal is never handed out (a lone portal
        is inert).
        """
        pool = [e for e in Effect.REAL_ORDER
                if e != Effect.PORTAL and e not in item.effects]
        weights = [component_weight(Component.EFFECT, e) for e in pool]
        return weighted_sample_without_replacement(pool, weights, count)

    def _action_anointment(self, action, subject):
        """Anointment adds random effects: 2 to one block (v1), 1 to each (v2).

        A Portal is never handed out (a lone portal is inert), and the Start
        and Finish roles are skipped: their faces ignore effects entirely, so
        blessing them would only waste the action. v2 covers every block on
        the board AND in the inventory, so it needs no single good target.
        """
        if action.version >= 2:
            # The level's own cast is not the player's to bless: an enemy is a
            # block whose scorer is one of Scorer.ENEMY_SCORERS, and handing it a
            # gondola would quietly turn a Slime into a Drifter.
            targets = [b for b in self.board_blocks()
                       if b.scorer not in (Scorer.START, Scorer.FINISH)
                       and not getattr(b, "is_enemy", False)]
            # A placed block's item is that same block (see _place_block_at), so
            # its item is not a second target — one block gets one effect.
            targets += [i for i in self.toolbox.items
                        if getattr(i, "kind", None) == "block"
                        and getattr(i, "placed_cell", None) is None
                        and i.scorer not in (Scorer.START, Scorer.FINISH)]
            per_block = max(1, _action_count(action.amount))
            blessed = 0
            for target in targets:
                effects = self._random_new_effects(target, per_block)
                if effects:
                    for effect in effects:
                        self._enchant_block(target, effect)
                    blessed += 1
            if not blessed:
                self._set_shop_message("No block could be blessed")
                return False
            self._set_shop_message(
                f"{action.name} blessed {blessed} block"
                f"{'s' if blessed != 1 else ''}")
            sounds.play_mech()
            return True
        if isinstance(subject, Block):
            if self.grid.get((subject.x, subject.y)) is not subject:
                self._set_shop_message("Action target is not on the board")
                return False
        elif getattr(subject, "kind", None) == "block":
            if subject not in self.toolbox.items:
                self._set_shop_message("Action target is not owned")
                return False
        else:
            self._set_shop_message("Anointment targets a block")
            return False
        if subject.scorer in (Scorer.START, Scorer.FINISH):
            self._set_shop_message("Role blocks keep a plain Rect")
            return False
        effects = self._random_new_effects(
            subject, _action_count(action.amount))
        if not effects:
            self._set_shop_message("That block already has every effect")
            return False
        for effect in effects:
            self._enchant_block(subject, effect)
        self._set_shop_message(
            f"{action.name} gave {self._item_name(subject)} "
            f"{', '.join(Effect.name(e) for e in effects)}")
        sounds.play_mech()
        return True

    @staticmethod
    def _clean_amount(amount, factor):
        """One magnitude, multiplied: whole numbers stay whole, fractions keep
        the arithmetic (see components.scale_magnitude — the same
        MAGNITUDE_DUST places, so a magnitude the golem doubles still adds up
        in the box's chain)."""
        if amount is None:
            return amount
        raised = amount * factor
        if isinstance(amount, int):
            return int(raised + 0.5) if raised >= 0 else int(raised - 0.5)
        return round(raised, components.MAGNITUDE_DUST)

    def _action_reroll(self, action, subject):
        """Reroll: a structure becomes another one, or what is open is refreshed.

        User request: "randomize a selected structure, discard this card, draw a
        card (0 energy)" — and then "make the item 'reroll' also able to be used
        to refresh the shop and packs for free, but destroy the item". So the
        card has two uses:

        * on a STRUCTURE it turns it into another one where it stands (see
          _reroll_structure), so the board never moves about under the player and
          no later layout pass can undo the reroll, then it draws what its
          magnitude says (the Lantern's own rule);
        * with NOTHING selected it refreshes whatever the player has OPEN — the
          SHOP structure's counter, an open pack, or both — for free: no cash and
          no draw, just the card. Nothing open means nothing happens (the card is
          kept), because a reroll needs something to reroll.

        Either use spends the card through the ordinary discard door unless it is
        REUSABLE (see Game._discard_used_card) — the free refresh's own wording
        is "but destroy the item".

        Tesseract pays for a reroll (see Game._grow_tesseract): a reroll is this
        card now, so using one is what the card counts.
        """
        if not self.is_structure(subject):
            return self._refresh_what_is_open(action)
        new_value = self._reroll_structure_value(subject)
        if new_value is None:
            self._set_shop_message(
                f"There is no other structure to turn the "
                f"{self._item_name(subject).lower()} into — kept")
            return False
        was = self._item_name(subject).lower()
        self._reroll_structure(subject, new_value)
        self.note_reroll_used()
        note = self._grow_tesseract()
        origin = self.item_cell(action)
        # "discards this card": it leaves for good, and the run counts it as one
        # of the items it threw away (the Trash Can card pays for those) —
        # unless it is REUSABLE (see Game._discard_used_card).
        self._discard_used_card(action)
        drawn = []
        for index in range(max(0, int(action.amount))):
            item = self._draw_one_item(origin if index == 0 else None)
            if item is None:
                break
            drawn.append(self._item_name(item))
        drew = f", drew {', '.join(drawn)}" if drawn else ""
        self._set_shop_message(
            f"The {was} is now a {self._item_name(subject).lower()}{drew}{note}")
        sounds.play_mech()
        return True

    def _refresh_what_is_open(self, action):
        """The Reroll card used bare: refresh the open counter and/or pack, free.

        Returns False (and keeps the card) when the player has nothing open — a
        reroll needs something to reroll. The card is spent whatever it
        refreshed, exactly like a structure reroll: the use IS the cost.
        """
        refreshed = []
        if (self.open_pack is not None
                and getattr(self.open_pack, "pack_type", None)
                != SHAPE_PICK_PACK):
            # The SHAPE pop-up (see _open_shape_pick) is not a pack of rolled
            # stock: every shape is on the table, so there is nothing to refresh.
            self._reroll_pack(self.open_pack)
            refreshed.append(f"the {self.open_pack.name}")
        if self.shop_open:
            self._deal_shop_offers()
            refreshed.append("the counter")
        if not refreshed:
            self._set_shop_message(
                f"{action.name} needs a structure to reroll, or an open shop "
                f"counter or pack to refresh — kept")
            return False
        self.note_reroll_used()
        note = self._grow_tesseract()
        spent = self._discard_used_card(action)
        used = "it is used up" if spent else "it stays in hand"
        self._set_shop_message(
            f"Rerolled {' and '.join(refreshed)} for free — {used}{note}")
        sounds.play_coin()
        return True

    def _reroll_structure_value(self, structure):
        """A random structure other than this one, or None when there is none.

        Every structure is in the pool — "randomize a selected structure" is the
        whole of the card, so a level of four pits may still hand back a mirror
        — less the one already standing there and less anything this level visit
        OPENED on that square (see _structure_is_spent): a reroll must not deal
        back a structure the player has already used up.
        """
        cell = self.item_cell(structure)
        options = [value for value in Structure.ORDER
                   if value != structure.value
                   and not (cell is not None
                            and self._structure_is_spent(value, cell))]
        if not options:
            return None
        # Drawn by rarity like every other pool: a reroll is most likely to hand
        # back one of the plain doors (see Structure.RARITIES), and the Library
        # and the Shop more often than their tiers alone say (Structure.frequency).
        return rarity_weighted_choice(options, Structure.rarity,
                                      Structure.frequency)

    def _action_dynamite(self, action, subject):
        """Dynamite: a bang that opens the board — or a structure — wide open.

        User request: "add a card, 'dynamite': when used with no items selected,
        unlock 10 random board squares adjacent to the unlocked area this card
        was used in. or, dig or reveal. costs 2 energy."

        With NOTHING selected the blast opens its own magnitude in random
        locked squares on the frontier of the unlocked board (see
        _grant_locked_units) — one of the few items that still unlocks squares
        rather than handing over a Board Unit, because that is exactly what it
        says it does (the "unless otherwise stated" of _grant_board_units).
        With a structure selected it is used like a tool instead: it digs or
        reveals it, and the reward takes the square it gave up. Either way the
        card's 2 energy is charged and the card discarded by _apply_action.
        """
        others = [item for item in self.selection if item is not action]
        if not others:
            granted = self._grant_locked_units(max(0, int(action.amount)),
                                               announce=False)
            if not granted:
                self._set_shop_message(
                    "The board is already fully unlocked — kept")
                return False
            self._set_shop_message(
                f"{action.name} blew open {granted} board square"
                f"{'' if granted == 1 else 's'}")
            sounds.play_mech()
            return True
        if not self.is_structure(subject) or len(others) != 1:
            self._set_shop_message(
                f"{action.name} needs nothing selected or 1 structure — kept")
            return False
        verbs = Action.opens_with(action.value)
        verb = next((candidate for candidate in verbs
                     if Structure.result(subject.value, candidate) is not None),
                    None)
        kind, value = (Structure.result(subject.value, verb) if verb is not None
                       else (None, None))
        if verb is None:
            self._set_shop_message(
                f"The {self._item_name(subject).lower()} cannot be dug or "
                f"revealed — kept")
            return False
        if kind == "merge":
            # The golem does not hold a reward: it needs TWO of the player's
            # items (see _golem_pair), and a blast cannot bring them.
            self._set_shop_message(
                f"The {self._item_name(subject).lower()} needs a tool and two "
                f"items, not a blast — kept")
            return False
        was = self._item_name(subject).lower()
        origin = self.item_cell(subject)
        rewards = self._structure_rewards(kind, value, structure=subject)
        self._consume_structure(subject)
        self._adopt_rewards(rewards, origin)
        made = Pack.name(value) if kind == "pack" else Action.name(value)
        if len(rewards) > 1:
            made = f"{len(rewards)}x {made}"
        self._set_shop_message(
            f"{action.name} {Verb.done(verb)} the {was} — {made}")
        sounds.play_mech()
        return True

    def _action_horseshoe(self, action):
        """Horseshoe: throw the hand back into the deck and draw a bigger one.

        User request: "add a card: 'horseshoe' (discard all items on the board
        that you own, draw the same number plus 3 new items. costs 1 energy)".
        A discard is not a destruction here — the answer Smelly Socks' discard
        gave is the rule the whole game follows — so everything the player owns
        on the board goes back INTO THE DECK (see _sweep_board_into_deck) and the
        very next draw can deal it again: the card is a mulligan with a bonus,
        not a sacrifice. What never leaves the board is what _stays_out_of_the_
        deck names (the role blocks a run is built from and the Spirit tokens),
        and the card itself sits out its own sweep, so a REUSABLE Horseshoe is
        used rather than thrown.

        The draw is the hand it threw back PLUS its own magnitude (see
        MAGNITUDES.HORSESHOE_EXTRA_DRAWS), so a golem-folded one draws two more
        than it discarded. It comes out of the deck through the same door every
        other draw uses (see _draw_one_item) and stops when the deck runs out.
        """
        on_board = [item for item in self.hand_items()
                    if item is not action
                    and not self._stays_out_of_the_deck(item)]
        if not on_board and not self.drawable_deck_items():
            self._set_shop_message(
                f"{action.name} needs an item on the board or in the deck — "
                f"kept")
            return False
        returned = self._sweep_board_into_deck(keep=action, count=True)
        wanted = len(returned) + max(0, int(action.amount))
        drawn = []
        for _ in range(wanted):
            item = self._draw_one_item()
            if item is None:
                break
            drawn.append(item)
        self._set_shop_message(
            f"{action.name} threw {len(returned)} item"
            f"{'' if len(returned) == 1 else 's'} back into the deck and drew "
            f"{len(drawn)}"
            + (" (the deck ran out)" if len(drawn) < wanted else ""))
        sounds.play_coin()
        return True

    def _action_jug_of_infinite_liquids(self, action):
        """Jug of Infinite Liquids: sweep the board away and draw double.

        User request: "add a card, 'Jug of Infinite Liquids' (legendary):
        'Discard all items on the board, including blocks. Draw items equal to
        twice the number of items discarded.' (Exhaust 2, 0 targets, 1 energy)".
        The discard is the Horseshoe's (see _sweep_board_into_deck): everything
        the player owns on the board — the placed blocks included, each handing
        its state back to the item it was built from — goes back INTO THE DECK,
        so the very next draw can deal it again. The role blocks and the Spirit
        tokens named by _stays_out_of_the_deck stay where they are (a run can
        always begin), and the card itself sits out its own sweep, so the Jug is
        used rather than thrown.

        What it draws is twice the number it discarded — the card's own
        magnitude, MAGNITUDES.JUG_DRAWS_PER_DISCARD, items for each one (see
        Action.MAGNITUDE) — out of that same deck through the door every other
        draw uses (see _draw_one_item), stopping when the deck runs out. It only
        refuses, keeping the card and the energy, when there is nothing on the
        board and nothing in the deck. Its two USES are the EXHAUST keyword's
        business, not this handler's (see Game._spend_exhaust_use).
        """
        on_board = [item for item in self.hand_items()
                    if item is not action
                    and not self._stays_out_of_the_deck(item)]
        if not on_board and not self.drawable_deck_items():
            self._set_shop_message(
                f"{action.name} needs an item on the board or in the deck — "
                f"kept")
            return False
        returned = self._sweep_board_into_deck(keep=action, count=True)
        wanted = len(returned) * max(0, int(action.amount))
        drawn = []
        for _ in range(wanted):
            item = self._draw_one_item()
            if item is None:
                break
            drawn.append(item)
        self._set_shop_message(
            f"{action.name} poured {len(returned)} item"
            f"{'' if len(returned) == 1 else 's'} back into the deck and drew "
            f"{len(drawn)}"
            + (" (the deck ran out)" if len(drawn) < wanted else ""))
        sounds.play_coin()
        return True

    def _action_lightning_in_a_bottle(self, action, subject):
        """Lightning in a Bottle: open a door, then take its energy and cards.

        User request: "add a card, 'lightning in a bottle': (gain 4 energy, draw
        cards equal to the amount of energy this card gives you. break, dig. 1
        target, 3 energy). Epic". It is aimed at ONE STRUCTURE (see
        STRUCTURE_TARGET) and opens it with the first of its two verbs the door
        answers (see Action.OPENS), exactly as the Stormcloud and the Dynamite
        open one — the reward replaces the structure on its square and nothing
        else is torn down.

        Then the bottle empties: the run gains the card's magnitude in energy
        (MAGNITUDES.LIGHTNING_ENERGY) and draws that many cards, because the
        card's own wording ties the two together ("draw cards equal to the
        amount of energy this card gives you"). It charges 3 energy to use, so a
        use is a net gain of one — the draws are what the bottle is really for.

        A structure the two verbs cannot open, and the golem (which wants a tool
        and two of the player's items), are refused before anything is spent.
        """
        if not self.is_structure(subject):
            self._set_shop_message(
                f"{action.name} needs a structure to open — kept")
            return False
        verbs = Action.opens_with(action.value)
        verb = next((candidate for candidate in verbs
                     if Structure.result(subject.value, candidate) is not None),
                    None)
        if verb is None:
            self._set_shop_message(
                f"The {self._item_name(subject).lower()} cannot be "
                f"{' or '.join(Verb.done(candidate) for candidate in verbs)} — kept")
            return False
        kind, value = Structure.result(subject.value, verb)
        if kind == "merge":
            self._set_shop_message(
                f"The {self._item_name(subject).lower()} needs a tool and two "
                f"items, not a bottle — kept")
            return False
        was = self._item_name(subject).lower()
        origin = self.item_cell(subject)
        rewards = self._structure_rewards(kind, value, structure=subject)
        self._consume_structure(subject)
        self._adopt_rewards(rewards, origin)
        made = Pack.name(value) if kind == "pack" else Action.name(value)
        if len(rewards) > 1:
            made = f"{len(rewards)}x {made}"
        gain = max(0, int(action.amount))
        self.energy += gain
        drawn = []
        for index in range(gain):
            item = self._draw_one_item(origin if index == 0 else None)
            if item is None:
                break
            drawn.append(self._item_name(item))
        drew = ", ".join(drawn) if drawn else "nothing"
        message = (f"{action.name} {Verb.done(verb)} the {was} — {made}, gained "
                   f"{gain} energy and drew {drew}")
        if len(drawn) < gain:
            message += " (the deck ran out)"
        self._set_shop_message(message)
        sounds.play_coin()
        return True

    def _action_deepseek(self, action, subject):
        """DeepSeek: the selected card costs one less energy a use, for good.

        User request: "add a card, 'DeepSeek': 'make target card cost 1 less
        energy (1 target, 0 energy). Uncommon'". It is aimed at one of the
        player's ACTIONS or TOOLS (see Action.USED_TARGET, exactly as the Lacquer
        is) — the two kinds a use charges energy for — and pours
        Modifier.DISCOUNT onto it. One place reads that discount back
        (components.item_energy_cost), so the info box's badge, the "out of
        energy" refusal and the spend all fall by the same number.

        One DEEPSEEK COPY may only do this to a given card ONCE, however many
        times it is reused (a Lacquer can make it reusable): user request, "a
        single DeepSeek card can only be used once on the same target card, but
        multiple copies of this card can be used on the same target card. For
        example, you can't make a card cost 3 less energy than normal using just
        1 DeepSeek card, but with 3 you can." So the card keeps the ITEM IDS it
        has already cheapened (see components.item_uid), and a second use on the
        same card is refused and KEPT.

        A card that already costs nothing, and one this DeepSeek has already
        taught, are refused rather than wasted.
        """
        if getattr(subject, "kind", None) not in ("action", "tool"):
            self._set_shop_message(
                f"{action.name} needs one of your tools — kept")
            return False
        if not self.owns_item(subject):
            self._set_shop_message(
                f"{action.name} needs one of your own items — kept")
            return False
        name = self._item_name(subject)
        taught = self._deepseek_taught(action)
        if item_uid(subject) in taught:
            self._set_shop_message(
                f"{action.name} has already made {name} cheaper — kept")
            return False
        if item_energy_cost(subject) <= 0:
            self._set_shop_message(
                f"{name} already costs no energy — kept")
            return False
        was = item_energy_cost(subject)
        discount = _action_count(action.amount)
        if discount <= 0:
            self._set_shop_message(
                f"{action.name} would not make {name} cheaper — kept")
            return False
        Modifier.add(subject, Modifier.DISCOUNT, discount)
        taught.add(item_uid(subject))
        self._set_shop_message(
            f"{action.name} made {name} cost {item_energy_cost(subject)} energy "
            f"a use (was {was})")
        sounds.play_mech()
        return True

    def _deepseek_taught(self, action):
        """The item ids this DeepSeek has already made cheaper (see _action_deepseek).

        Kept on the card rather than in a table of its own: it is that copy's own
        memory, it rides through a save with the card (see
        save_system._serialize_item_fields), and a COPY of the card starts with
        none (see items.owned_copy).
        """
        taught = getattr(action, "deepseek_taught", None)
        if taught is None:
            taught = set()
            action.deepseek_taught = taught
        return taught

    def _action_multicard(self, action, subject):
        """Multicard: cycle a card (and eat its verbs), or open a structure.

        User request: "add a card, 'Multicard' (epic): 'discard selected card,
        draw 1 card, gain 1 energy. 1/3 chance to gain 'break', 'fix',
        'reveal', or 'dig' when used if target card contains that keyword.'
        (1 target, costs 1 energy. reusable)". It is the one card aimed at EITHER
        a card or a structure (see Action.EITHER_TARGET), and which one the
        player points it at decides which half runs:

        * a CARD is CYCLED — it goes back into the DECK (see _to_deck, the
          Recycling's rule, so nothing is destroyed), one item comes out of that
          same deck and the use hands back the energy it charged
          (MAGNITUDES.MULTICARD_ENERGY). Each verb the eaten card carried is then
          rolled for at MAGNITUDES.MULTICARD_VERB_CHANCE (the decimal chance the
          card's own magnitude carries): won, this card
          LEARNS the verb (see Modifier.VERB_*) and the card it learned it from
          LOSES it — user request: "when multitool gains a keyword from a card
          with break, fix, reveal, dig, remove that keyword from the card that
          multitool copied from" — so the verbs move across rather than being
          copied;
        * a STRUCTURE is OPENED with the first verb this card has learned that
          the door answers, exactly as the Stormcloud opens one (see
          _multicard_opens), and nothing else comes down.

        The card is REUSABLE (see Action.REUSABLE), so a use costs it nothing by
        itself: what a use spends is its 1 energy, which it then hands back, and
        what it BUYS is the verb it may eat off the card it cycles.
        """
        if self.is_structure(subject):
            return self._open_with_verb(action, subject)
        target = subject
        if isinstance(target, Block):
            # A placed block is cycled as the item it was built from, exactly as
            # the Recycling recycles one (see _action_recycling).
            if (getattr(target, "is_level_prop", False)
                    or getattr(target, "is_enemy", False)
                    or not self.owns_item(getattr(target, "source_item", None))):
                self._set_shop_message(
                    f"{action.name} needs one of your own cards — kept")
                return False
            self._unplace_block(target)
            self.grid.pop((target.x, target.y), None)
            target = target.source_item
        elif target is None or not self.owns_item(target):
            self._set_shop_message(
                f"{action.name} needs one of your own cards — kept")
            return False
        was = self._item_name(target)
        origin = self.item_cell(target)
        verbs = Verb.of(target)
        self._discard_to_deck(target)
        drawn = self._draw_one_item(origin)
        self.energy += MAGNITUDES.MULTICARD_ENERGY
        learned = []
        rolled = 0
        # The verb chance is the card's OWN magnitude (see Action.MAGNITUDES), so
        # a Multicard that rolled a better or worse one rolls with it — the same
        # number its info box shows (user request: "randomize the magnitudes of
        # all items using the same distribution as is already implemented").
        chance = (components.item_magnitude(action, "chance")
                  or MAGNITUDES.MULTICARD_VERB_CHANCE)
        for verb in verbs:
            modifier = Modifier.VERB_MODIFIERS[verb]
            if Modifier.has(action, modifier):
                continue        # already known: nothing to roll, nothing to eat
            rolled += 1
            if random.random() >= chance:
                continue
            Modifier.set_stacks(action, modifier, 1)
            self._take_verb(target, verb)
            learned.append(Verb.name(verb))
        message = (f"{action.name} put {was} back in the deck, drew "
                   f"{self._item_name(drawn) if drawn is not None else 'nothing'} "
                   f"and gained {MAGNITUDES.MULTICARD_ENERGY} energy")
        if learned:
            message += f" — learned {', '.join(learned)}"
        elif rolled:
            message += " — learned nothing this time"
        self._set_shop_message(message)
        sounds.play_mech()
        return True

    def _open_with_verb(self, action, structure):
        """A CARD that carries a verb, aimed at a structure: open it that way.

        The general form of what the Stormcloud and the Lightning in a Bottle do
        with their own tables — and of what the Multicard does with a verb it ate
        (see Game._action_multicard). ANY card can do it once something has taught
        it a verb (a +Break-style BUFF, or the Multicard): it uses the first verb
        it carries that the door answers, the reward replaces the structure on its
        square, and nothing else comes down.

        A GOLEM is refused (a golem wants a tool and two of the player's items,
        not a card), and a door none of the card's verbs can open says which verbs
        it does have, so the player can see what to go and learn.
        """
        verbs = Action.carried_verbs(action)
        if not verbs:
            self._set_shop_message(
                f"{action.name} carries no verb to open anything with — kept")
            return False
        verb = next((candidate for candidate in verbs
                     if Structure.result(structure.value, candidate) is not None),
                    None)
        if verb is None:
            self._set_shop_message(
                f"The {self._item_name(structure).lower()} cannot be "
                f"{' or '.join(Verb.done(candidate) for candidate in verbs)} — kept")
            return False
        kind, _value = Structure.result(structure.value, verb)
        if kind == "merge":
            self._set_shop_message(
                f"The {self._item_name(structure).lower()} needs a tool and two "
                f"items, not a card — kept")
            return False
        # A card can open the doors that ask for something too: the price is its
        # own (the card's energy) plus whatever the door names (see
        # _structure_ready), and a trade or a gild takes the item the player
        # brought along with it.
        subject = None
        if not self._structure_ready(structure, verb, action):
            return False
        if kind in ("trade", "gild"):
            subject = self._structure_subject(action, structure, verb)
        was = self._item_name(structure).lower()
        origin = self.item_cell(structure)
        self._consume_structure(structure)
        made = self._pay_structure_reward(structure, verb, None, origin, subject)
        self._set_shop_message(
            f"{action.name} {Verb.done(verb)} the {was} — {made}")
        sounds.play_mech()
        return True

    def _action_buff(self, action, subject):
        """One of the six "+BUFF" cards: the chosen item keeps the buff for good.

        User request: "add a bunch of new cards that cost 0 energy and require 1
        target, which gives the target certain buffs. Ex '+mult': gives target
        block or card 'run start -> +4 mult'. '+chips': gives target block or
        card 'run start -> +30 chips'. Add one buff for each keyword break, fix,
        dig, reveal."

        Which buff a card pours is its OWN row in Action.BUFFS, and the buff is a
        MODIFIER (Modifier.BUFF_CHIPS / BUFF_MULT / VERB_*), so it saves with the
        item and prints in its box. ``action.amount`` is how many stacks it pours:
        one per use, two for a golem-folded or upgraded card.

        The two PAYOFFS (chips, mult) suit any item the player owns — a block, a
        whole card, a tool, an action — and are paid at the start of every run
        (see Game._apply_item_buffs). The four VERBS need something that can be
        USED, so a whole card and a passive item (unplayable, never aimed at
        anything) are refused, as is a loose part: a structure is the thing you
        open, not a thing that opens.
        """
        buff = Action.BUFFS.get(action.value)
        if buff is None:
            self._set_shop_message(f"{action.name} has nothing to pour")
            return False
        stair = self._item_name(subject) if subject is not None else "nothing"
        if subject is None or not self._is_player_opener(subject):
            self._set_shop_message(
                f"{action.name} needs one of your own items — kept")
            return False
        kind = getattr(subject, "kind", None)
        if kind not in ("block", "card", "action", "tool", "passive") and not isinstance(
                subject, Block):
            self._set_shop_message(
                f"{action.name} needs a block or a card — kept")
            return False
        if buff in Modifier.VERB_MODIFIERS.values() and kind in ("card", "passive"):
            self._set_shop_message(
                f"A {kind} is never used, so it cannot learn a verb — kept")
            return False
        stacks = max(1, int(getattr(action, "amount", 0) or 1))
        # ONE existence: the block the player aimed at and the item behind it
        # both carry the gift, so the payoff (which walks the items the player
        # owns) really pays it (see _add_item_modifier).
        self._add_item_modifier(subject, buff, stacks)
        if buff in Modifier.VERB_MODIFIERS.values():
            verb = next(verb for verb, modifier in Modifier.VERB_MODIFIERS.items()
                        if modifier == buff)
            self._set_shop_message(
                f"{action.name}: {stair} can now {Verb.name(verb)} — aim it at "
                f"a structure and press S")
        else:
            # ONE sentence for every payoff graft (see
            # components.buff_payoff_text): the figure, the unit and the moment
            # it pays all come from the table, so a new payoff cannot describe
            # itself differently from how it pays.
            self._set_shop_message(
                f"{action.name}: {stair} now gives "
                f"{buff_payoff_text(buff, stacks)}")
        sounds.play_mech()
        return True

    def _take_verb(self, item, verb):
        """Take one verb OFF a card, for the card that just learned it.

        User request: "when multitool gains a keyword from a card with break,
        fix, reveal, dig, remove that keyword from the card that multitool
        copied from." A tool's verbs live on the ITEM (see items.ToolItem.verbs)
        and that is what its opening and its own word line read (see _apply_tool
        / Verb.of / Tool.keywords), so the theft is a real one: the card can no
        longer be used that way and stops advertising it. The verbs it still has
        stay, and a tool left with none reads "unplayable" and cannot be used —
        it is a lump of dirt that used to be a brick.
        """
        verbs = list(getattr(item, "verbs", None) or ())
        if verb not in verbs:
            # A verb a BUFF taught lives as a modifier, not in a tool's own list
            # (see Verb.of), so the theft takes it from there.
            if not Modifier.has(item, Modifier.VERB_MODIFIERS[verb]):
                return False
            Modifier.set_stacks(item, Modifier.VERB_MODIFIERS[verb], 0)
            return True
        verbs.remove(verb)
        item.verbs = tuple(verbs)
        item.verb = item.verbs[0] if item.verbs else None
        return True

    def _action_recycling(self, action, subject):
        """Recycling: the selected item goes back in the deck, and two come out.

        User request: "add a card, 'recycling' (discard selected item, draw 2
        items for 0 energy)". It is the one action aimed at an item that gives
        the item back: the target is put in the DECK (see _to_deck — the answer
        the Horseshoe's discard gave, so nothing is destroyed), then the card
        draws its magnitude out of that same deck through the ordinary draw (see
        _draw_one_item). The first item drawn takes the square the recycled one
        gave up, so the board does not shuffle about under the player; the
        recycled item is a deck item again, so a draw may deal it straight back.

        A placed BLOCK is recycled as the item it was built from (the block
        comes off the board first, exactly as the end of a run takes it off),
        because a block and its item are one existence. The level's own props and
        enemies, and an offer the player has not bought, are refused — as is a
        deck with nothing in it to draw, where the card would be spent for
        nothing.

        A STRUCTURE is one of the player's items like any other (user request:
        "treat structures as if the player owns them, with no exceptions. The
        player should be able to discard structures, destroy structures, and sell
        structures"), but a door's square is the LEVEL's — the deck does not hold
        one (see _stays_out_of_the_deck) — so recycling one sends it back to the
        level: it is spent for this visit exactly as opening it would be, and the
        card draws its two as it always does. That is the card's own word for what
        it does ("discard selected item").
        """
        target = subject
        if self.is_hoarded(target):
            self._set_shop_message(
                f"Hoard protects {self._item_name(target)} — it cannot be "
                "destroyed or discarded this level")
            return False
        if isinstance(target, Block):
            if (getattr(target, "is_level_prop", False)
                    or getattr(target, "is_enemy", False)
                    or not self.owns_item(getattr(target, "source_item", None))):
                self._set_shop_message(
                    f"{action.name} needs one of your own items to recycle — kept")
                return False
            self._unplace_block(target)
            self.grid.pop((target.x, target.y), None)
            target = target.source_item
        elif target is None or not self.owns_item(target):
            self._set_shop_message(
                f"{action.name} needs one of your own items to recycle — kept")
            return False
        others = [item for item in self.drawable_deck_items()
                  if item is not target]
        if not others:
            self._set_shop_message(
                f"{action.name} needs an item in the deck to draw — kept")
            return False
        was = self._item_name(target)
        origin = self.item_cell(target)
        was_structure = self.is_structure(target)
        if was_structure:
            self._consume_structure(target, discover=False)
        else:
            self._discard_to_deck(target)
        drawn = []
        for index in range(max(0, int(action.amount))):
            item = self._draw_one_item(origin if index == 0 else None)
            if item is None:
                break
            drawn.append(self._item_name(item))
        drew = ", ".join(drawn) if drawn else "nothing"
        where = "back to the level" if was_structure else "back in the deck"
        self._set_shop_message(
            f"{action.name} put {was} {where} and drew {drew}")
        sounds.play_mech()
        return True

    def _action_stormcloud(self, action, subject):
        """Stormcloud: a whole tool's reach, and a structure lost to the wind.

        User request: "add a card, 'stormcloud' (break, fix, dig, or reveal, and
        destroy 1 random structure. costs 1 energy)". It is the one action that
        opens a structure exactly as a tool would: it is aimed at one (see
        STRUCTURE_TARGET) and uses the first of its four verbs the structure
        answers, so any door can be opened with it (a golem still cannot — it
        wants a tool and two items, not weather). The reward REPLACES the
        structure on its square, as every opening's does (see _apply_tool).

        Then the storm brings one down: a random structure still standing — the
        one just opened is already off the board, so a card can never open and
        destroy the same door — is torn down through _consume_structure with
        discover=False, because a structure is revealed by OPENING it and this
        one never was (see _action_deep_pockets). A structure the Hoard card is
        pinning is never picked (see takeable_structures). With nothing else left
        standing, the opening still happens and says so.

        An UPGRADED (v2) storm tears nothing down at all (user request: "for the
        v2 upgrade of the action 'stormcloud', make it instead not destroy a
        structure when used"): its whole card is the opening, which is what every
        other tool does — so the number it carries (STORMCLOUD_DESTROYS) is not
        read at v2, and the upgrade does not double it either (see
        Action.upgraded_amount). A golem, a structure the four verbs cannot open
        and a missing target are refused before anything is spent.
        """
        if not self.is_structure(subject):
            self._set_shop_message(
                f"{action.name} needs a structure to open — kept")
            return False
        verbs = Action.opens_with(action.value)
        verb = next((candidate for candidate in verbs
                     if Structure.result(subject.value, candidate) is not None),
                    None)
        if verb is None:
            self._set_shop_message(
                f"The {self._item_name(subject).lower()} cannot be broken, "
                f"fixed, dug or revealed — kept")
            return False
        kind, value = Structure.result(subject.value, verb)
        if kind == "merge":
            self._set_shop_message(
                f"The {self._item_name(subject).lower()} needs a tool and two "
                f"items, not a storm — kept")
            return False
        was = self._item_name(subject).lower()
        origin = self.item_cell(subject)
        rewards = self._structure_rewards(kind, value, structure=subject)
        self._consume_structure(subject)
        self._adopt_rewards(rewards, origin)
        made = Pack.name(value) if kind == "pack" else Action.name(value)
        if len(rewards) > 1:
            made = f"{len(rewards)}x {made}"
        # The storm's own damage: structures still standing, chosen at random. A
        # v2 storm has no second half — it opens the door and nothing else — so
        # it tears nothing down whatever number it is holding.
        torn = []
        kept = 0
        packs = []
        destroys = 0 if action.version >= 2 else max(0, int(action.amount))
        for _ in range(destroys):
            standing = self.takeable_structures()
            if not standing:
                kept = len(self.level_structures())
                break
            victim = random.choice(standing)
            torn.append(self._item_name(victim).lower())
            self._consume_structure(victim, discover=False)
            # What the wind tore down leaves a pack behind, centred on the Start
            # block (user request: "If an item is destroyed (which is different
            # from being sold) then create a pack, centered around the start
            # block like drawn items and structures" — see
            # Game._pack_from_destruction). A v2 storm tears nothing down, so it
            # leaves no pack either.
            packs.append(self._pack_from_destruction())
        message = (f"{action.name} {Verb.done(verb)} the {was} — {made}")
        if torn:
            plural = "" if len(torn) == 1 else "s"
            message += (f", and tore down the {', '.join(torn)} "
                        f"(structure{plural} gone for this level)")
        elif not destroys:
            pass            # a v2: the opening is the whole card
        elif kept:
            message += (f" — Hoard kept the {kept} structure"
                        f"{'' if kept == 1 else 's'} still standing")
        else:
            message += " — no other structure was left to tear down"
        if packs:
            message += (f" — {', '.join(pack.name for pack in packs)} appeared "
                        f"beside the Start block")
        self._set_shop_message(message)
        sounds.play_mech()
        return True

    def _action_floor_plans(self, action):
        """Floor plans: draw BLOCKS — five of them — out of the deck.

        User request: "add a new card, 'floor plans' (draw 5 blocks. costs 1
        energy)". Unlike the Lantern, which draws any item at all, this one
        deals only the ready-made BLOCKS waiting in the deck (see deck_blocks):
        what a run is built from, not the parts, cards, actions and tools a deck
        can also hold. The number is the card's own magnitude (see
        MAGNITUDES.FLOOR_PLANS_BLOCKS), so a golem-folded one draws ten.

        The blocks come out through the ordinary draw (see _draw_one_item with
        its own pool), so each takes an unlocked square of its own and a block
        the deck no longer has simply is not dealt; the draw stops when the deck
        has no blocks left. A deck with no block at all refuses the use and
        keeps the card, so the energy is never spent for nothing.
        """
        if not self.deck_blocks():
            self._set_shop_message(
                f"{action.name} needs a block in the deck to draw — kept")
            return False
        drawn = []
        for _ in range(max(0, int(action.amount))):
            item = self._draw_one_item(pool=self.deck_blocks())
            if item is None:
                break
            drawn.append(self._item_name(item))
        # Five of the same block reads as "5x Block" rather than five names.
        counts = {}
        for name in drawn:
            counts[name] = counts.get(name, 0) + 1
        names = ", ".join(name if count == 1 else f"{count}x {name}"
                          for name, count in counts.items()) or "nothing"
        self._set_shop_message(
            f"{action.name} drew {len(drawn)} block"
            f"{'' if len(drawn) == 1 else 's'}: {names}"
            + (" (the deck has no more blocks)" if len(drawn) < int(action.amount)
               else ""))
        sounds.play_mech()
        return True

    def _action_toad_juice(self, action, subject):
        """Toad juice: destroy one of the player's items, for good.

        User request: "add a card, 'toad juice': destroy selected item. costs 1
        energy". It is the one action that simply TAKES an item away, so it is
        aimed at ANY of the player's items (see Action.ANY_TARGET, like
        Recycling) rather than at a block or a card: what the player is buying is
        the removal itself — clearing a card out of the deck, feeding a discard
        payoff, or getting rid of an item that hurts them.

        The target leaves through the ordinary discard door (see _discard_item),
        which is the same one Wasteful and a used card go through: a placed block
        comes off the board and takes the item it was built from with it, a
        Portal or Key/Lock block takes its partner along (neither half can exist
        alone), and the run counts the discard (the Trash Can whole card pays for
        those). What it will NOT touch is the level's own things — a foe is
        immune to everything but a marble (user request: "they cannot be
        destroyed by cards that can destroy the player's own items") and its
        furniture is not the player's — nor the player's LAST Start or Finish
        block, which would leave the game with no run to play.
        """
        if isinstance(subject, Block):
            if getattr(subject, "is_level_prop", False):
                self._set_shop_message(
                    f"The level's {self._item_name(subject).lower()} stays where "
                    f"it is — kept")
                return False
            if self.is_enemy_item(subject):
                self._set_shop_message(
                    f"{self._item_name(subject)} is one of the level's — only a "
                    f"marble destroys it")
                return False
        elif subject is None or not self.owns_item(subject):
            self._set_shop_message(
                f"{action.name} needs one of your own items to destroy — kept")
            return False
        if self._unsellable(subject):
            self._set_shop_message(
                "A Start or Finish block can't be destroyed — a level needs both")
            return False
        name = self._item_name(subject)
        if not self._discard_item(subject):
            self._set_shop_message(
                f"{action.name} could not destroy {name} — kept")
            return False
        # What it destroyed leaves a pack behind, centred on the Start block
        # (user request: "If an item is destroyed (which is different from being
        # sold) then create a pack, centered around the start block like drawn
        # items and structures" — see Game._pack_from_destruction).
        pack = self._pack_from_destruction()
        self._set_shop_message(
            f"{action.name} destroyed {name} — it is gone for good, and "
            f"{pack.name} took its place")
        sounds.play_mech()
        return True

    def _action_lacquer(self, action, subject):
        """Lacquer: make one of the player's actions or tools reusable, for good.

        User request: a card that turns a one-shot into an engine. The rule
        already exists and is already obeyed — a used card is discarded UNLESS it
        is reusable (see Game._discard_used_card), and a tool is discarded unless
        Keyword.survives says otherwise (see Game._use_up_tool) — so this card
        only has to pour Modifier.REUSABLE on. `Keyword.of` prints the word from
        that same modifier, which is what keeps the card's face and the rule in
        step.

        It is aimed at one of the player's ACTIONS or TOOLS (see
        Action.USED_TARGET): those are the two kinds whose use spends them, so
        they are the two a keyword can change. A whole card is never played
        (unplayable), and a block or a part has no fate word at all, so each is
        refused and the card and its energy are kept.
        """
        if getattr(subject, "kind", None) not in ("action", "tool"):
            self._set_shop_message(
                f"{action.name} needs one of your tools — kept")
            return False
        if not self.owns_item(subject):
            self._set_shop_message(
                f"{action.name} needs one of your own items — kept")
            return False
        if Modifier.has(subject, Modifier.REUSABLE):
            self._set_shop_message(
                f"{self._item_name(subject)} is already reusable — kept")
            return False
        if not components.can_be_reusable(subject):
            # User request: "make all current items not able to make 0-energy
            # items reusable." A free item that was kept by every use would cost
            # the run nothing at all, so the Lacquer refuses it and is kept (see
            # components.can_be_reusable).
            self._set_shop_message(
                f"{self._item_name(subject)} costs no energy — a free item can "
                f"never be made reusable — {action.name} kept")
            return False
        name = self._item_name(subject)
        Modifier.add(subject, Modifier.REUSABLE, 1)
        self._set_shop_message(
            f"{action.name} made {name} reusable — it is never discarded or "
            f"destroyed now")
        sounds.play_mech()
        return True

    def _reroll_structure(self, structure, new_value):
        """Turn a structure into another one in place, and remember it.

        The ITEM is the same object: the square it stands on, the modifiers
        riding on it and the plan entry it came from are all untouched, so the
        board has nothing to rearrange. What the level's plan remembers is the
        ENTRY it became (see Game.structure_rerolls) — without that, the next
        layout pass (an R, a board edit, a T) would deal the structure the level
        authored all over again and quietly undo the reroll.

        Its switch goes off: the structure the player was pointing at is not the
        one standing there any more, so it must not be left selected for the
        next tool to fire at by accident.
        """
        structure.value = new_value
        structure.name = Structure.name(new_value)
        structure.price = Structure.PRICES.get(new_value, 0)
        index = getattr(structure, "plan_index", None)
        if index is not None:
            self.structure_rerolls[index] = new_value
        self._forget_item(structure)

    def scale_item_magnitudes(self, item, factor, label=None):
        """Multiply every magnitude ``item`` declares by ``factor``.

        The ONE rule behind every "make this item stronger" card — Strength, and
        any magnifier still to come (user request: "Make the 'strength' and
        'cleansing' cards affect these magnitudes. The magnitudes of effects
        should also be affected by strength and cleansing ... I plan to add more
        of these modifier cards that affect item magnitude like this"; the
        Cleansing half of that pair is out of the game now — user request:
        "remove the "crystal pool" structure and the "cleansing" tool"). A whole
        card's numbers, a block's scorer AND each of its effect strengths, an
        action's magnitude, an effect or scorer component's own: every slot the
        item declares is scaled, whole numbers staying whole and fractions
        keeping the arithmetic they were given (see components.scale_magnitude
        and components.MAGNITUDE_DUST).

        Returns the (slot, before, after) tuples it really changed, so a card
        can say what it did — and an empty list means the item carries no
        magnitude at all, which is how a magnifier refuses a shape, a structure
        or a card that pays nothing (see _magnify_target).

        ``label`` is the name the box's calculation gives this stage ("Strength",
        see components.magnitude_calculation); a bare scale is a "modifier".
        """
        changed = []
        for slot in item_magnitude_slots(item):
            before = item_magnitude(item, slot.key)
            after, op = components.scale_slot_magnitude(slot, before, factor)
            if after == before:
                continue
            set_item_magnitude(item, slot.key, after)
            # ...and the stage that number went through, so the box can show
            # how the item got the number it holds (user request: "show each
            # stage of calculation for an item's magnitude").
            components.record_magnitude_stage(
                item, slot.key, op, factor,
                label or components.MAGNITUDE_MODIFIER_LABEL)
            changed.append((slot, before, after))
        return changed

    def _magnify_target(self, action, subject, factor, verb, label=None):
        """Scale every magnitude on a target, or refuse it by name.

        The shared body of the magnifiers (see _action_strength, the one action
        that is one): "multiply what this item is worth", reported in the
        verb's own word. A block has to be the one standing on its square (or
        the item in hand that builds one); everything else has to be owned.
        Anything without a magnitude — a shape, a structure, a pack, a card that
        pays nothing — is refused, because there is nothing there to make
        stronger.
        """
        if subject is None:
            self._set_shop_message(f"{verb} needs a card, block or part to use on")
            return False
        if isinstance(subject, Block):
            if self.grid.get((subject.x, subject.y)) is not subject:
                self._set_shop_message("Action target is not on the board")
                return False
        elif not self.owns_item(subject):
            self._set_shop_message("Action target is not owned")
            return False
        if self.is_enemy_item(subject):
            self._set_shop_message(
                f"The level's {self._item_name(subject)} is not yours to change")
            return False
        changed = self.scale_item_magnitudes(subject, factor,
                                             label=label or verb)
        if not changed:
            self._set_shop_message(
                f"{self._item_name(subject)} has no magnitude to {verb.lower()}")
            return False
        said = ", ".join(
            f"{slot.label} {slot.text(after)}"
            for slot, _before, after in changed[:3])
        more = "" if len(changed) <= 3 else f" (+{len(changed) - 3} more)"
        self._set_shop_message(
            f"{action.name} raised {self._item_name(subject)}: {said}{more}")
        sounds.play_mech()
        return True

    def _action_strength(self, action, subject):
        """Strength multiplies EVERY magnitude its target carries: x1.5, or x3 (v2).

        User request: "Make the 'strength' and 'cleansing' cards affect these
        magnitudes. The magnitudes of effects should also be affected by
        strength and cleansing." Strength used to raise a block's scorer amount
        and nothing else; it is now the magnify rule — every slot the target
        declares, its effect strengths included. So a Joker reads +4 mult and a
        Strength makes it +6, a One Die's four numbers all move, and a Bouncy
        block's bounce gets stronger with its chips.
        """
        return self._magnify_target(action, subject, action.amount, "Strength")

    def _action_spirit(self, action, subject):
        """Spirit destroys a block and keeps its scorer firing for later runs.

        The block is removed and a token is added (see ScorerToken) that fires
        that scorer at the start of each run: the next 2 runs for v1, every run
        for v2. Nothing is paid out now, so the block is not "sold" — it is
        sacrificed. The roles are refused (destroying a Start block would end
        the game), so is a scorerless block (there is nothing to keep), and so is
        the LEVEL's enemy: an enemy is a block whose scorer is one of
        Scorer.ENEMY_SCORERS, and nothing that destroys the player's own items
        may remove one (user request: "they cannot be destroyed by cards that can
        destroy the player's own items").
        """
        if isinstance(subject, Block):
            if self.grid.get((subject.x, subject.y)) is not subject:
                self._set_shop_message("Action target is not on the board")
                return False
        elif getattr(subject, "kind", None) == "block":
            if subject not in self.toolbox.items:
                self._set_shop_message("Action target is not owned")
                return False
        else:
            self._set_shop_message("Spirit targets a block")
            return False
        if self.is_hoarded(subject):
            self._set_shop_message(
                f"Hoard protects {self._item_name(subject)} — it cannot be "
                "destroyed or sacrificed this level")
            return False
        if self.is_enemy_item(subject):
            self._set_shop_message(
                f"The level's {self._item_name(subject)} can't be sacrificed")
            return False
        if subject.scorer in (Scorer.START, Scorer.FINISH):
            self._set_shop_message("The level roles can't be sacrificed")
            return False
        if subject.scorer == Scorer.NONE:
            self._set_shop_message("That block has no scorer to keep")
            return False
        if len(self.tokens) >= MAX_TOKENS:
            self._set_shop_message(
                f"Token slots are full ({MAX_TOKENS}) — use one first")
            return False
        name = self._item_name(subject)
        runs_left = (None if action.version >= 2
                     else _action_count(action.amount))
        # The token keeps the BLOCK itself, not just its scorer: the payoff is
        # then exactly what colliding with that block would do (its cell drives
        # the board-relative scorers, its effects an Effective payoff, its
        # shape the cards that fire along with it). The copy keeps a shattered
        # fragile block's real shape (see block_shape). A block still in the
        # inventory never stood anywhere, so its token keeps the least generous
        # cell: the bottom row of the first column.
        token_block = Block(getattr(subject, "x", 0),
                            getattr(subject, "y", GRID_HEIGHT - 1),
                            shape=block_shape(subject), effect=Effect.NONE,
                            scorer=subject.scorer,
                            scorer_amount=subject.scorer_amount,
                            angle=getattr(subject, "angle", None) or 0,
                            effects=list(subject.effects),
                            effect_amounts=dict(
                                getattr(subject, "effect_amounts", None) or {}))
        # A Random/Lucky block is sacrificed with its reward already decided,
        # and the token keeps that one outcome for every run it covers (see
        # KEPT_ROLL_RUN), so replaying a run or loading a save cannot reroll
        # what
        # the token pays.
        self._roll_kept_reward(token_block)
        token = ScorerToken(token_block, runs_left=runs_left)
        # Remove the sacrificed block exactly like a sale/erase would (a placed
        # block leaves the board; a Start block's marble is gone with it).
        if isinstance(subject, Block):
            self.grid.pop((subject.x, subject.y), None)
            if subject.scorer == Scorer.START:
                self.marbles = [m for m in self.marbles
                                if getattr(m, "start_block", None) is not subject]
            # The sacrificed block's item goes with it (see _release_block_item):
            # the token is what the player keeps now.
            self._release_block_item(subject)
        else:
            self.toolbox.remove(subject)
            self.assigned_toolbox_indexes.pop(subject, None)
        self._forget_item(subject)
        self._delete_pairing_partners(subject)
        self.tokens.append(token)
        self._on_item_gained(token)
        left = "permanently" if runs_left is None else f"for {runs_left} level(s)"
        self._set_shop_message(
            f"{action.name} kept {Scorer.name(token.scorer)} from {name} {left}")
        sounds.play_mech()
        return True

    # -----------------------------------------------------------------------
    # Tools and structures: a structure is opened by using a tool on it.
    # -----------------------------------------------------------------------
    def _tool_verbs(self, tool):
        """The verbs an ITEM applies, in the order it tries them.

        Verb.of's answer: a tool's own list (the catalogue's, less any a
        Multicard has since EATEN — see _take_verb) plus whatever a BUFF has
        taught it, and for any other kind simply the buffs. A tool stripped of its
        last verb has no verbs and must not fall back to the one it lost.
        """
        return tuple(Verb.of(tool))

    def _is_player_opener(self, item):
        """True when ITEM is one of the player's own things that opens doors.

        A tool or an action the player owns, or one of their own BLOCKS standing
        on the board (a block a BUFF taught a verb — see Game._action_buff). The
        level's props and its enemies are nobody's to use, and a thing the player
        has not bought is not theirs either.
        """
        if item is None:
            return False
        if isinstance(item, Block):
            return not (getattr(item, "is_level_prop", False)
                        or getattr(item, "is_enemy", False))
        return self.owns_item(item)

    def selected_verb_opener(self):
        """The selected actor while it carries verbs that open structures.

        A tool (the four starters and every other multi-verb tool), or any
        item a BUFF taught a verb. A structure is never an opener here even
        though Verb.of reads its own door's verbs: selecting a structure alone
        is not selecting a tool.
        """
        actor = self.actor()
        if (actor is not None
                and getattr(actor, "kind", None) != "structure"
                and self._tool_verbs(actor)):
            return actor
        tool = getattr(self, "selected_tool", None)
        if tool is not None and self._tool_verbs(tool):
            return tool
        return None

    def structure_reward_preview(self, structure):
        """The opening the selected tool would use on ``structure``, or None.

        Returns ``(verb, kind, value)`` for the first verb the selected opener
        tries that this structure answers to — exactly the verb _apply_tool
        would use — so the board can show the reward an openable structure
        holds (see ui.draw_structure_reward_preview).
        """
        if getattr(structure, "kind", None) != "structure":
            return None
        opener = self.selected_verb_opener()
        if opener is None:
            return None
        for verb in self._tool_verbs(opener):
            result = Structure.result(structure.value, verb)
            if result is not None:
                return (verb, result[0], result[1])
        return None

    def _select_tool(self, tool):
        """Arm a tool as the actor: it is used on a structure or item with S.

        A tool works exactly like an action (user request: "Similarly to
        actions, items that can do these can be used on structures to turn them
        into something useful"): select the tool first, then the structure or
        target, and press S. Paid tools go back in the deck when used; free
        tools are thrown away, and a reusable tool stays in hand.
        """
        self._clear_active_selection()
        self.selected_toolbox_item = tool
        self.selected_toolbox_index = self._shown_index_of(tool)
        self.selected_tool = tool
        pour = Tool.modifies(tool.value)
        if pour is not None:
            target = ("a card" if Tool.modify_target(tool.value) == "card"
                      else "one of your own items")
            self._set_shop_message(
                f"{tool.name} ({Keyword.line(tool)}) — click {target}"
                f" ({getattr(tool, 'energy', 1)} energy, {self.energy} left)")
            return
        verbs = self._tool_verbs(tool)
        self._set_shop_message(
            f"{tool.name} ({Keyword.line(tool)}) — click a structure to "
            f"{' or '.join(Verb.name(verb) for verb in verbs)}"
            f" ({getattr(tool, 'energy', 1)} energy, {self.energy} left)")

    def _clear_tool_selection(self, announce=True):
        """Deselect the armed tool, if any (its switches go off with it)."""
        tool = getattr(self, "selected_tool", None)
        self.selected_tool = None
        if tool is not None and self.is_item_selected(tool):
            self._unselect_item(tool, announce=announce)

    def is_structure(self, item):
        """True when ``item`` is a structure a tool can be used on.

        Kind only: a shelf offer is a structure too, and _apply_tool refuses
        one by name so the player is told to buy it rather than told there is
        nothing selected.
        """
        return getattr(item, "kind", None) == "structure"

    def level_structures(self):
        """The level's structures still standing, in board order.

        A structure belongs to the LEVEL (see Game._place_level_structures): it
        is one of the shop's free offers, flagged is_level_structure, and it is
        what a tool opens. This is the list "a random structure" is drawn from
        (Deep Pockets pulls one down) and the list a level's offer of four is
        counted against.
        """
        return [item for item in self.shop.items
                if getattr(item, "is_level_structure", False)]

    def _tool_energy_cost(self, tool):
        """What using this ITEM costs right now, after the TINKERER discount.

        User request: "tinkerer: the first tool you use each run costs no
        energy." Both the "out of energy" refusal and the spend read this, so a
        free use can never be half-applied — and the flag that spends the
        discount is set by _spend_tool_energy, which a refused use never reaches.

        The price is components.item_energy_cost's, so a DeepSeek discount and a
        BLOCK's own ability (a verb a BUFF taught it costs nothing) are read here
        too, not just a tool's catalogue price.
        """
        cost = item_energy_cost(tool)
        return 0 if self._tinkerer_pays(cost) else cost

    def _tinkerer_pays(self, cost):
        """True while Tinkerer still owes this run a free USE (not a free brick)."""
        return (bool(cost) and self._has_card(Card.TINKERER)
                and not getattr(self, "tinkerer_used", False))

    def _spend_tool_energy(self, tool):
        """Take what a tool use costs: the one place a run's energy comes out.

        A use that costs nothing (a brick, a buffed BLOCK) spends nothing, and
        the TINKERER card pays for the first use of a run — the flag it sets is
        what makes that once a run, and reset_run refills it with the bar so a
        build-phase reset cannot hand it out twice (user report: placing an item
        used to give back the energy a tool had spent).
        """
        cost = item_energy_cost(tool)
        if self._tinkerer_pays(cost):
            self.tinkerer_used = True
            return
        self.energy -= cost

    def _apply_tool(self, actor=None):
        """Use the armed tool on the selected structure (the S key).

        The tool is the actor and the structure is everything selected behind
        it, exactly like an action and its target: the tool needs exactly one
        structure, and if it has not got one NOTHING happens.

        A tool applies its VERBS in the order its table lists them and uses the
        first one its structure answers to, so a brick (break, dig) digs a pit
        and breaks a mirror, while a shovel only ever digs. A structure that
        answers to none of them is left alone and says so.

        An opening spends the TOOL's energy -- 1 for the four the player starts
        with, 0 for a brick -- and a refused one costs nothing at all. The tool
        is then DISCARDED by the opening, after the reward is in hand: it goes
        back into the deck (see _use_up_tool), unless it carries the "reusable"
        keyword and stays where it is. One that says DRAW deals its items on the
        way out (see _use_up_tool).

        Structures are FREE (user request): one the shelf is showing is opened
        where it lies, with nothing to buy first.

        The opener is normally the armed TOOL, but ANY item a BUFF taught a verb
        works (user request: a buffed block "becomes aimable at structures and
        opens them"): a block of the player's standing on the board is used the
        same way and STAYS where it is, since only a tool is spent by its opening
        (see _use_up_tool).
        """
        tool = getattr(self, "selected_tool", None)
        if tool is None or not self._is_player_opener(tool):
            tool = actor if self._is_player_opener(actor) else None
        if tool is None:
            self._set_shop_message("Select a tool first")
            return False
        opener = self._item_name(tool)
        is_tool = getattr(tool, "kind", None) == "tool"
        targets = [t for t in self.selection
                   if t is not tool and self.is_structure(t)]
        if len(targets) != 1:
            self._set_shop_message(
                f"{opener} needs 1 structure — {len(targets)} selected")
            return False
        structure = targets[0]
        verbs = self._tool_verbs(tool)
        verb = next((candidate for candidate in verbs
                     if Structure.result(structure.value, candidate) is not None),
                    None)
        if verb is None:
            if not verbs:
                # A tool whose last verb was eaten off it (see _take_verb) has
                # nothing left to open anything with.
                self._set_shop_message(
                    f"{opener} has no verb left to open anything with")
                return False
            self._set_shop_message(
                f"The {self._item_name(structure).lower()} cannot be "
                f"{' or '.join(Verb.done(candidate) for candidate in verbs)}")
            return False
        result = Structure.result(structure.value, verb)
        # Using a tool costs its own ENERGY (user request: "using any of
        # flashlight, screwdriver, shovel, or hammer consumes 1 energy"), and a
        # run only has MAX_ENERGY of it (see reset_run). A brick costs nothing,
        # which is exactly what makes a 0-energy opening possible. A use that is
        # refused above costs nothing: nothing happened, so nothing is spent.
        # The TINKERER card makes the first use of a run free, so the number both
        # the refusal and the spend read is the discounted one (see
        # _tool_energy_cost).
        cost = self._tool_energy_cost(tool)
        if self.energy < cost:
            self._set_shop_message(
                f"Out of energy — {self.max_energy} a roll, back at the next one")
            return False
        kind, value = result
        if kind == "shop" and self.run_active:
            # The counter is a build-phase shop: opening it mid-roll would take
            # the screen's keys away while a marble is flying. Nothing is spent
            # and the structure stays put.
            self._set_shop_message(
                "The shop opens between rolls — finish this one first")
            return False
        # What the door asks for — its price, and the item a trade or a gild
        # works on — is settled BEFORE the energy is spent, so a refused opening
        # costs nothing (see _structure_ready).
        if not self._structure_ready(structure, verb, tool):
            return False
        subject = None
        if kind in ("trade", "gild"):
            subject = self._structure_subject(tool, structure, verb)
        origin = self.item_cell(structure)
        if kind == "merge":
            if not is_tool:
                # A golem wants a TOOL and two of the player's items: a block
                # that happened to learn a verb is not one.
                self._set_shop_message(
                    f"The {self._item_name(structure).lower()} needs a tool and "
                    f"two items, not a {opener.lower()} — kept")
                return False
            # A golem does not hold a reward: it combines what the player brings
            # it (user request: "combine 2 of the same items to create 1 new item
            # with double the magnitude"). Everything is checked BEFORE the
            # energy is spent, so a refused combine costs nothing, and the
            # combined item keeps the square the golem gives up.
            pair = self._golem_pair(tool, structure, value)
            if pair is None:
                return False
            keep, absorb = pair
            # The combine is the player's own doing, which the marble cannot
            # undo: a roll still in flight gives way here, before the tool, the
            # golem or the board changes at all (see _player_changed — user
            # request: "if the marble is rolling and the player does anything at
            # all to modify the board, then reset the run").
            self._player_changed("a tool was used")
            self._spend_tool_energy(tool)
            self._consume_structure(structure)
            self._combine_items(keep, absorb)
            if origin is not None:
                self.set_item_cell(keep, origin)
            made = self._item_name(keep)
            swept = []
        else:
            # The neighbours a SWEEPING tool (the wrecking bar) also opens are
            # found BEFORE the target is spent: the squares are read from where
            # the target stands, and _consume_structure takes it off the board.
            sweep_targets = self._sweep_targets(tool, structure)
            # Opening a door with the player's own tool is their doing, which the
            # marble cannot undo: a roll still in flight gives way here, before
            # the tool, the door or the board changes at all (see _player_changed
            # — user request: "if the marble is rolling and the player does
            # anything at all to modify the board, then reset the run").
            self._player_changed("a tool was used")
            if kind == "shop":
                # The SHOP structure: opening it puts its COUNTER up (user
                # request: "add a new structure, the 'shop' ... it shows a
                # pop-up with the original shop"). Nothing is handed over and no
                # pack opens: the overlay deals ten offers the player buys for
                # cash (see Game.open_shop).
                self._spend_tool_energy(tool)
                self._consume_structure(structure)
                self.open_shop()
                made = "its counter"
                swept = self._sweep_structures(tool, sweep_targets)
            else:
                # The reward REPLACES the structure (user request: "remove the
                # structure and put the reward in its place", the same way a
                # bought offer keeps the tile it was bought from -- see
                # _unlock_offer): the structure gives its square up first, then
                # the reward is built, seated there and adopted, so the square is
                # claimed before gaining an item can deal it another (see
                # _on_item_gained). What the opening pays is _pay_structure_reward's
                # business, and it is the same door a verb-carrying CARD and a
                # sweeping tool go through.
                self._spend_tool_energy(tool)
                self._consume_structure(structure)
                made = self._pay_structure_reward(structure, verb, tool, origin,
                                                  subject)
                # ...and the neighbours are opened for the one swing already paid
                # for.
                swept = self._sweep_structures(tool, sweep_targets)
        message = (f"The {self._item_name(structure).lower()} is "
                   f"{Verb.done(verb)} — {made}")
        if swept:
            message += f", and with it {', '.join(swept)}"
        # What the tool leaves behind (a drill's dirt, a pickaxe's spark) joins
        # the deck, and the tool itself is discarded to the deck too (unless it
        # is reusable and stays where it stands). A BLOCK that opened the door
        # with a buffed verb is neither: it stays standing where it is.
        if is_tool:
            message += self._make_tool_leftovers(tool)
            message += self._use_up_tool(tool)
        self._set_shop_message(message)
        sounds.play_mech()
        return True

    def _modifier_refusal(self, actor, subject, modifier):
        """The message for a pour that cannot land, or None when it can."""
        if Modifier.can_apply(modifier, subject):
            return None
        if (modifier == Modifier.REUSABLE
                and not components.can_be_reusable(subject)):
            return (f"{self._item_name(subject)} costs no energy — a free item "
                    f"can never be made reusable")
        return (f"{self._item_name(actor)} does not fit "
                f"{self._item_name(subject)} — "
                f"{Modifier.applies_to_text(modifier).lower()}")

    def _pour_modifier_graft(self, subject, modifier, stacks=1):
        """Write ``modifier`` onto ``subject`` and return the result message."""
        name = self._item_name(subject)
        if modifier in (Modifier.GOLDEN, Modifier.DIAMOND):
            tier = Quality.combines_into(Quality.of(subject))
            self._add_item_magnitudes(subject, self._item_magnitudes(subject),
                                      label=self._quality_stage(tier))
            self._set_quality(subject, tier)
            return f"{name} is {Quality.name(tier)} now"
        if modifier == Modifier.NEGATIVE:
            self._negate_item_and_block(subject)
            return f"{name}: {Modifier.graft_text(modifier, stacks)}"
        if modifier == Modifier.TOKEN:
            message = self._tokenize_block_tool(subject, stacks)
            if message is None:
                return None
            return message
        self._add_item_modifier(subject, modifier, stacks)
        message = f"{name}: {Modifier.graft_text(modifier, stacks)}"
        if modifier in Modifier.VERB_MODIFIERS.values():
            message += " — aim it at a structure and press S"
        return message

    def _negate_item_and_block(self, subject):
        """Make a target and the block/item it stands for negative together."""
        self._make_negative(subject)
        source = getattr(subject, "source_item", None)
        if source is not None and not Modifier.has(source, Modifier.NEGATIVE):
            self._make_negative(source)
        cell = getattr(subject, "placed_cell", None)
        if cell is not None:
            block = self.grid.get(cell)
            if (block is not None
                    and getattr(block, "source_item", None) is subject):
                self._make_negative(block)

    def _token_target_refusal(self, subject):
        """The reason the Token tool cannot keep ``subject``, or None."""
        if isinstance(subject, Block):
            if self.grid.get((subject.x, subject.y)) is not subject:
                return "Token target is not on the board"
        elif getattr(subject, "kind", None) == "block":
            if subject not in self.toolbox.items:
                return "Token target is not owned"
        else:
            return "Token targets a block"
        if self.is_enemy_item(subject):
            return f"The level's {self._item_name(subject)} can't become a token"
        if subject.scorer in (Scorer.START, Scorer.FINISH):
            return "The level roles can't become tokens"
        if subject.scorer == Scorer.NONE:
            return "That block has no scorer to keep"
        if len(self.tokens) >= MAX_TOKENS:
            return f"Token slots are full ({MAX_TOKENS}) — use one first"
        return None

    def _tokenize_block_tool(self, subject, runs_left):
        """Turn the targeted block into a Spirit token for ``runs_left``."""
        refusal = self._token_target_refusal(subject)
        if refusal is not None:
            self._set_shop_message(refusal)
            return None
        name = self._item_name(subject)
        if isinstance(subject, Block):
            token_block = subject
        else:
            token_block = Block(getattr(subject, "x", 0),
                                getattr(subject, "y", GRID_HEIGHT - 1),
                                shape=block_shape(subject), effect=Effect.NONE,
                                scorer=subject.scorer,
                                scorer_amount=subject.scorer_amount,
                                angle=getattr(subject, "angle", None) or 0,
                                effects=list(subject.effects),
                                effect_amounts=dict(
                                    getattr(subject, "effect_amounts", None) or {}))
            # Keep the mark on the targeted item too, so the old modifier-item
            # contract (the target carries TOKEN) still holds for callers.
            Modifier.set_stacks(subject, Modifier.TOKEN, runs_left)
        self._roll_kept_reward(token_block)
        token = ScorerToken(token_block, runs_left=runs_left)
        if isinstance(subject, Block):
            self.grid.pop((subject.x, subject.y), None)
            if subject.scorer == Scorer.START:
                self.marbles = [m for m in self.marbles
                                if getattr(m, "start_block", None) is not subject]
            self._release_block_item(subject)
        else:
            self.toolbox.remove(subject)
            self.assigned_toolbox_indexes.pop(subject, None)
        self._forget_item(subject)
        self._delete_pairing_partners(subject)
        self.tokens.append(token)
        self._on_item_gained(token)
        plural = "" if runs_left == 1 else "s"
        return f"{name} becomes a token for {runs_left} level{plural}"

    def _apply_modifier_tool(self, actor=None):
        """Use a tool that pours a modifier (Vodka or a converted modifier tool).

        The tool is the actor and its target is everything selected behind it:
        one card for Vodka, or one of the player's own items for Golden,
        Diamond, Negative, Version 2, Reusable and Token. A paid tool costs its
        energy, then goes back in the deck unless it is reusable (see
        _use_up_tool). A refused pour costs nothing at all.
        """
        tool = getattr(self, "selected_tool", None)
        if tool is None or not self.owns_item(tool):
            self._set_shop_message("Select a tool first")
            return False
        pour = Tool.modifies(tool.value)
        if pour is None:
            self._set_shop_message(f"{self._item_name(tool)} has nothing to pour")
            return False
        modifier, stacks = pour
        target_kind = Tool.modify_target(tool.value)
        if target_kind == "card":
            targets = [item for item in self.selection
                       if item is not tool
                       and getattr(item, "kind", None) == "card"]
            wanted = "card"
        else:
            targets = [item for item in self.selection if item is not tool]
            wanted = "of your own items"
        if len(targets) != 1:
            self._set_shop_message(
                f"{self._item_name(tool)} needs 1 {wanted} — "
                f"{len(targets)} selected")
            return False
        subject = targets[0]
        if target_kind != "card":
            if not self._is_player_opener(subject):
                self._set_shop_message(
                    f"{self._item_name(tool)} works on your own items")
                return False
            refusal = self._modifier_refusal(tool, subject, modifier)
            if refusal is not None:
                self._set_shop_message(refusal)
                return False
            if modifier == Modifier.TOKEN:
                refusal = self._token_target_refusal(subject)
                if refusal is not None:
                    self._set_shop_message(refusal)
                    return False
        cost = self._tool_energy_cost(tool)
        if self.energy < cost:
            self._set_shop_message(
                f"Out of energy — {self.max_energy} a roll, back at the next one")
            return False
        # The pour is the player's own doing, not the marble's (see
        # _player_changed): a roll still in flight gives way before the target
        # changes.
        self._player_changed("a tool was used")
        self._spend_tool_energy(tool)
        if target_kind == "card":
            self._add_item_modifier(subject, modifier, stacks)
            held = Modifier.stacks(subject, modifier)
            message = (f"{self._item_name(subject)} now has "
                       f"{Modifier.name(modifier)} ({held} "
                       f"stack{'' if held == 1 else 's'})")
        else:
            message = self._pour_modifier_graft(subject, modifier, stacks)
            if message is None:
                return False
        message += self._use_up_tool(tool)
        self._set_shop_message(message)
        sounds.play_mech()
        return True

    def _apply_modifier_item(self, actor=None):
        """Legacy modifier-item pour, kept for old saves and callers.

        Modifier items were converted into tools (see _apply_modifier_tool);
        this path is no longer reached by the catalogue.
        """
        item = actor
        if item is None or not self.owns_item(item):
            self._set_shop_message("Select a modifier first")
            return False
        modifier = getattr(item, "value", None)
        if modifier not in Modifier.ORDER:
            self._set_shop_message(
                f"{self._item_name(item)} has nothing to pour")
            return False
        targets = [target for target in self.selection if target is not item]
        if len(targets) != 1:
            self._set_shop_message(
                f"{self._item_name(item)} needs 1 of your own items — "
                f"{len(targets)} selected")
            return False
        subject = targets[0]
        if not self._is_player_opener(subject):
            self._set_shop_message(
                f"{self._item_name(item)} works on your own items")
            return False
        refusal = self._modifier_refusal(item, subject, modifier)
        if refusal is not None:
            self._set_shop_message(refusal)
            return False
        stacks = max(1, int(getattr(item, "amount", 1) or 1))
        self._player_changed("a modifier was applied")
        message = self._pour_modifier_graft(subject, modifier, stacks)
        if message is None:
            return False
        self._discard_item(item)
        self._set_shop_message(message)
        sounds.play_mech()
        return True

    def _make_tool_leftovers(self, tool):
        """Leave what a tool MAKES on the player's BOARD, where it can be used now.

        User request: "when a card creates another item, that item should be on
        the board unless stated otherwise. For example, when I use the 'pickaxe'
        card on a structure, it should create a spark on the board that I can use
        immediately." So the by-product is built through the ordinary item door
        and seated the way everything the player gains is seated (Toolbox.add ->
        _on_item_gained): a Spark is a tool the player can aim at the very next
        door of the same build phase, which is what "strikes a Spark" promises.

        The one exception is the by-product that can never be used at all: a
        lump of Dirt takes deck space rather than a board square, and that is
        what the Drill's own line says it does (see components.can_be_used).
        """
        made = Tool.makes(tool.value)
        if made is None:
            return ""
        (_kind, value), count = made
        names = []
        on_board = True
        for _ in range(count):
            item = roll_item_magnitudes(ToolItem(value))
            on_board = can_be_used(item)
            self.toolbox.add(item)  # seats it on a free square (see _on_item_gained)
            self.note_item_obtained()
            if not on_board:
                self._to_deck(item)
            self._discover_tool_or_passive(item)
            names.append(self._item_name(item))
        where = "on your board" if on_board else "in your deck"
        return (f" (the {self._item_name(tool).lower()} left "
                f"{', '.join(names)} {where})")

    def _use_up_tool(self, tool):
        """Spend the tool that was just used, and deal what it draws.

        Returns the note the opening's message ends with ("" for a tool that
        draws nothing).

        A used tool is DISCARDED back into the deck, not destroyed (user request:
        "when tools are used, they should be DISCARDED, not destroyed. discarded
        means they go back into the deck and can be used again from there"): it
        leaves the square it opened from and returns to the deck (see
        Game._discard_to_deck), so the next hand — or anything that draws an item
        — can deal it again, and the run counts the discard for the Trash Can
        card. A tool carrying the REUSABLE modifier is not discarded: it stays
        where it is and can be used again at once (see components.Keyword.survives).

        The two are SEPARATE rules, both read from the item's own state:

        * CONSUME spends it — the tile's word for it, printed only by the free
          tools (see Tool.states_fate): a consume tool is DESTROYED, not
          discarded. Every other tool is discarded to the deck; the REUSABLE
          modifier keeps one IN HAND, and EXHAUST keeps it for its protected
          uses and discards it on the next use after those;
        * DRAW (see Tool.DRAWS) deals its items on the way through, landing on
          the square the tool gave up. A reusable tool still draws, because
          "draw N" is about USING it, not about its fate — and then the drawn
          item has to find a square of its own, since its owner is still standing
          on one.
        """
        if not self.owns_item(tool):
            return ""
        notes = []
        home = self.item_cell(tool)
        has_exhaust = Keyword.exhaust_left(tool) is not None
        exhausted = self._spend_exhaust_use(tool)
        name = self._item_name(tool)
        if has_exhaust:
            if exhausted and self._discard_to_deck(tool):
                notes.append(
                    f"the {name.lower()} is exhausted — discarded back into "
                    f"the deck")
        elif not self.is_hoarded(tool) and not Keyword.survives(tool):
            if Keyword.has(tool, Keyword.CONSUME):
                if self._discard_item(tool):
                    notes.append(f"the {name.lower()} is destroyed")
            elif self._discard_to_deck(tool):
                notes.append(f"the {name.lower()} goes back in the deck")
        drawn = []
        if getattr(tool, "draws", 0):
            # The tool is in the deck the moment it is discarded, so the draw it
            # makes has to leave IT out: it must not deal itself back onto the
            # square it just gave up (the pool is the deck without the tool, and
            # each drawn item leaves it for the next one).
            pool = [item for item in self.drawable_deck_items()
                    if item is not tool]
            for index in range(getattr(tool, "draws", 0)):
                item = self._draw_one_item(home if index == 0 else None,
                                           pool=pool)
                if item is None:
                    break
                if item in pool:
                    pool.remove(item)
                drawn.append(self._item_name(item))
        if drawn:
            notes.append(f"drew {', '.join(drawn)}")
        return f" ({', '.join(notes)})" if notes else ""


    def _consume_structure(self, structure, discover=True):
        """The structure leaves the player: it is spent for the level visit.

        A shelf structure is one of the shop's FREE offers, so it leaves the shelf
        with it: nothing of it may be left for the next layout pass to deal a new
        square to, and the next refresh deals new structures anyway.

        This is the one door a structure leaves by, however it goes: OPENED by a
        tool (which is what ``discover`` names), SOLD with B or Death, DESTROYED by
        a Toad juice and DISCARDED by a Wasteful block or a Recycling (user
        request: "treat structures as if the player owns them, with no exceptions.
        The player should be able to discard structures, destroy structures, and
        sell structures"). Only an OPENING teaches the collection its entry, which
        is why the other doors pass ``discover=False``.

        What it opened on is REMEMBERED for the level visit (see
        Game.spent_structures / _spent_structure_entry): laying the level out
        again — a board edit, an R, a T — must not put it back (user report: "if
        the player unlocks a structure using a tool, and then moves the tool, the
        structure will revert itself back into a locked state"). The record names
        the level's PLAN ENTRY as well as the square, because the player may move
        a structure before opening it and the plan would otherwise deal it again
        where it was authored (user report: "when I opened a chest and then began
        a roll, the chest reappeared on the board"). The item itself is gone
        entirely: not on the board, not in the deck, not in the player's items
        (user request: "when any structure is unlocked, it should turn into its
        reward (a pack, money, etc.) and should not remain in the deck or on the
        board as a structure").

        ``discover`` is what opening a structure also does (see
        Game._discover_structure): a structure the player OPENED reveals its
        codex entry. A structure that was DESTROYED instead (Deep Pockets pulls
        one down without opening it) teaches nothing, so it passes False.
        """
        cell = self.item_cell(structure)
        self.spent_structures.add(
            self._spent_structure_entry(structure, cell))
        if getattr(structure, "is_bonus_structure", False):
            # A Picky structure is remembered by its own index as well, so the
            # layout pass that tops them up cannot deal it again this visit (see
            # Game._place_bonus_structures).
            self.spent_bonus_structures.add(structure.bonus_index)
        # Opening one is what reveals it in the collection (see
        # Game._discover_structure): the entry describes what the opening hands
        # over, so a player learns it by opening one.
        if discover:
            self.structures_opened = getattr(
                self, "structures_opened", 0) + 1
            self._discover_structure(structure.value)
        self._release_hoard(structure)
        self._forget_item(structure)
        if self.toolbox.contains(structure):
            self.toolbox.remove(structure)
        if structure in self.shop.items:
            self.shop.items.remove(structure)
        if cell is not None:
            self.set_item_cell(structure, None)
        self.assigned_toolbox_indexes.pop(structure, None)

    def _structure_rewards(self, kind, value, tool=None, structure=None,
                           verb=None):
        """The items a structure holds, built and NOT yet the player's.

        A pit hands over a pack of parts at a randomly rolled size (like any pack
        the shop sells, so a pit can be a small handful or a big one); a mirror
        hands over the action its table names.

        A door that names a SIZE deals that size rather than rolling one (see
        Structure.PACK_SIZES: a wishing well's promise is worth a Giga pack), and
        a door that names a COUNT deals that many packs (Structure.PACK_COUNTS:
        the oracle's broken half pays twice).

        The TOOL that opened it can shape what comes out (see Tool.AMOUNT_EFFECT):
        a chisel pushes a pack's size up the ladder, and a gilding cloth hands the
        reward over a QUALITY tier higher, so what the player keeps is worth more
        than the door usually gives. A pack-size step means "more of the same"
        either way: a reward that is not a pack — a single action, which has no
        size to push — comes out one COPY per step instead of a bigger pack (user
        request: "for structures that do not give packs, make tools that push a
        structure's pack size higher just add another copy of whatever that
        structure gives. for example, using chisel on the crystal pool structure
        gives 2 copies of 'cleansing'"). The chisel is the one pack-size tool and
        it answers FIX alone (see Tool.VERBS), so in play the rule lands on the
        fix doors that hold a single item — the mirror's Recognition comes out
        two copies, three from a golem-folded chisel.
        """
        shape = Tool.amount_effect(getattr(tool, "value", None))
        if kind == "pack":
            size = Structure.pack_size(getattr(structure, "value", None), verb)
            if size is None:
                size = random.choice(Pack.SIZE_ORDER)
                if shape == "pack_size":
                    size = Tool.bigger_pack_size(size, tool.amount)
            count = Structure.pack_count(getattr(structure, "value", None), verb)
            rewards = [self.shop._roll_pack(value, size) for _ in range(count)]
        else:
            copies = 1
            if shape == "pack_size":
                copies += max(0, int(getattr(tool, "amount", 0)))
            # A door's reward is a fresh item, so it rolls its magnitudes like
            # everything else the player is handed (see
            # rolling.roll_item_magnitudes).
            rewards = [roll_item_magnitudes(
                           ActionItem(value, Action.PRICES.get(value, 24)))
                       for _ in range(copies)]
        for reward in rewards:
            self._apply_container_modifier(structure, reward)
            self._shape_reward_quality(reward, tool)
        return rewards

    def _structure_cost(self, structure):
        """What opening ``structure`` asks for, Inflation's markup included.

        `Structure.cost` is the catalogue's price for a door's opening (the
        wishing well's silver is the one that has one). It is a PRICE the player
        pays, so the Inflation trial marks it up like every other one (user
        request: "Make sure the 'inflation' trial increases shop prices") — read
        here so the refusal, the charge and the sidebar's quote are one number.
        """
        return self._inflated(Structure.cost(structure))

    def _structure_ready(self, structure, verb, opener):
        """Check what an opening asks for before anything is spent.

        A door's price (Structure.COSTS — the wishing well's silver) has to be
        in the wallet, and a door that works on one of the player's items (a
        sinkhole's trade, an anvil's gild) has to be handed that item. Everything
        is checked BEFORE the opener's energy is spent, so a refused opening
        costs nothing at all.
        """
        cost = self._structure_cost(structure.value)
        if cost and self.cash < cost:
            self._set_shop_message(
                f"The {self._item_name(structure).lower()} asks for ${cost} — "
                f"you hold ${self.cash}")
            return False
        kind, _value = Structure.result(structure.value, verb)
        if kind in ("trade", "gild"):
            return self._structure_subject(opener, structure, verb) is not None
        return True

    def _structure_subject(self, opener, structure, verb):
        """The one item of the player's an opening works on, or None (and why).

        A sinkhole swallows an item and an anvil gilds one, so the player brings
        it in the selection exactly as they bring a golem's pair (see
        _golem_pair): everything selected besides the opener and the structure
        must be one of the player's own items. The anvil also refuses a diamond,
        which has no tier left to rise to, and the SINKHOLE refuses anything with
        no sell value (user request: "Make the 'sinkhole' structure not able to
        destroy items with a sell value of 0"): swallowing an item the player
        could not have sold for a penny would be a trade with nothing on their
        side of it.
        """
        items = [item for item in self.selection
                 if item is not opener and item is not structure]
        if len(items) != 1:
            self._set_shop_message(
                f"The {self._item_name(structure).lower()} works on 1 of your "
                f"items — {len(items)} selected")
            return None
        item = items[0]
        if not (isinstance(item, Block) or self.owns_item(item)):
            self._set_shop_message(
                f"The {self._item_name(structure).lower()} works on your own "
                f"items")
            return None
        kind, _value = Structure.result(structure.value, verb)
        if kind == "trade" and self._sell_price(item) <= 0:
            # A free item is not worth swallowing (see the docstring above).
            self._set_shop_message(
                f"The sinkhole only swallows something worth selling — "
                f"{self._item_name(item)} sells for $0, so it is kept")
            return None
        if kind == "gild" and not components.can_take_quality_or_curse(item):
            self._set_shop_message(
                f"{self._item_name(item)} has no magnitude to gild")
            return None
        if kind == "gild" and Quality.combines_into(Quality.of(item)) is None:
            self._set_shop_message(
                f"{self._item_name(item)} is a "
                f"{Quality.name(Quality.of(item)).lower()} item and cannot rise "
                f"any higher")
            return None
        return item

    def _pay_structure_reward(self, structure, verb, tool=None, origin=None,
                              subject=None):
        """Pay one opening out, once it has been paid for and the door is spent.

        The ONE place a door's reward is built, whatever it is: an ITEM (a pack
        or an action, rolled and shaped by the tool that opened it), or one of
        the payments that are not items at all — a ball pack out of a spring, a
        fistful of Reroll cards out of a dice tower, cash out of a chest, Board
        Units out of a survey stone — or a result that works on something the
        player brought (a sinkhole's trade, an anvil's gild). ``subject`` is that
        item, already checked by _structure_ready. Returns the words the caller
        puts in its message.
        """
        # A door the MARBLE opens has no verb to read: what it pays is its own
        # row (see Structure.marble_result), which is why ``verb`` may be None.
        kind, value = (Structure.marble_result(structure.value) if verb is None
                       else Structure.result(structure.value, verb))
        # What the opening ASKS FOR is a PRICE, so the Inflation trial marks it
        # up like every other one (user request: "Make sure the 'inflation' trial
        # increases shop prices"); _structure_cost is the one reader, so the
        # sidebar's quote and the till agree.
        cost = self._structure_cost(structure.value)
        if cost:
            self.cash -= cost
        self._shatter_for_structure(structure, verb)
        if kind in ("pack", "action"):
            rewards = self._structure_rewards(kind, value, tool, structure, verb)
            self._adopt_rewards(rewards, origin)
            if verb is None:
                # A door the MARBLE opened is the roll's doing, so what it hands
                # over is the roll's too: R takes it back off the board (user
                # request: "the 'gallows' structure that was unlocked by the
                # marble and turned into a random pack should turn back into its
                # structure"; see Game._undo_roll_changes).
                for reward in rewards:
                    self._note_roll_granted(reward)
            made = Pack.name(value) if kind == "pack" else Action.name(value)
            if len(rewards) > 1:
                made = f"{len(rewards)}x {made}"
            return made
        if kind in ("ball", "marble"):
            # A ball pack (the Spring's reward now) or a marble pack is opened
            # like any other pack: the run's fuel, and the one reward no pack
            # door could reach (see Pack.RANDOM_SOURCES).
            pack = roll_ball_pack() if kind == "ball" else roll_marble_pack(value)
            self._apply_container_modifier(structure, pack)
            self._adopt_rewards([pack], origin)
            if verb is None:
                self._note_roll_granted(pack)
            return "a ball pack" if kind == "ball" else "a marble pack"
        if kind == "rerolls":
            count = random.randint(MAGNITUDES.DICE_TOWER_REROLLS_MIN,
                                   MAGNITUDES.DICE_TOWER_REROLLS_MAX)
            negative = Modifier.has(structure, Modifier.NEGATIVE)
            if negative:
                self._spawn_reroll_cards(count, negative=True)
            else:
                self._spawn_reroll_cards(count)
            prefix = "negative " if negative else ""
            return f"{count} {prefix}Reroll card{'' if count == 1 else 's'}"
        if kind == "cash":
            amount = random.randint(MAGNITUDES.CHEST_CASH_MIN,
                                    MAGNITUDES.CHEST_CASH_MAX)
            if Modifier.has(structure, Modifier.NEGATIVE):
                # A negative Chest doubles its payout, exactly as the negative
                # modifier doubles a magnitude that cannot be paid backwards
                # (user request: "a negative chest would give 2 x 30$ = 60$").
                amount *= 2
            # The chest's money is the PLAYER's the moment the door opens, and it
            # is NOT the run's earnings (user report: "after I opened a chest, I
            # gained $20. then, after moving on to a different roll, my cash reset
            # from $80 back to $60"). run_cash_gained is the counter a run's
            # rolled-back rolls are handed back from (see
            # Game.reset_run), and a door opens ONCE: counting it
            # there took money the player had already earned and could not earn
            # again. The Survey Stone's squares next door are permanent for the
            # same reason.
            self.cash += amount
            return f"${amount}"
        if kind == "squares":
            # The survey stone opens the board itself, on the spot (user
            # request: "Make the 'survey stone' structure unlock random board
            # squares off the frontier, on the spot"): random locked squares
            # beside the region the marble can reach, unlocked here and now
            # rather than handed over as Board Units the player would have to
            # spend. _grant_locked_units skips the announcement — the opening's
            # own message names what it did.
            count = random.randint(MAGNITUDES.SURVEY_STONE_SQUARES_MIN,
                                   MAGNITUDES.SURVEY_STONE_SQUARES_MAX)
            if Modifier.has(structure, Modifier.NEGATIVE):
                # Board squares cannot be handed over negative, so a negative
                # Survey Stone doubles what it opens instead (user request: "or
                # 2x what they normally give").
                count *= 2
            granted = self._grant_locked_units(count, announce=False)
            return f"{granted} board square{'' if granted == 1 else 's'}"
        if kind == "trade" and subject is not None:
            # The sinkhole's bargain: the item is swallowed and a pack takes its
            # place. It leaves through the ordinary discard door, so the run
            # counts it (the Trash Can card pays for those).
            was = self._item_name(subject)
            self._discard_item(subject)
            rewards = self._structure_rewards("pack", value, tool, structure, verb)
            self._adopt_rewards(rewards, origin)
            return f"a {Pack.name(value)} for {was}"
        if kind == "gild" and subject is not None:
            # The anvil raises the item a tier and DOUBLES its magnitudes, which
            # is exactly what a golem fold does to one (see _combine_items): the
            # ladder is the same, the anvil just does not need a matching pair.
            if not components.can_take_quality_or_curse(subject):
                return "nothing"
            was = self._item_name(subject)
            tier = Quality.combines_into(Quality.of(subject))
            self._add_item_magnitudes(subject, self._item_magnitudes(subject),
                                      label=self._quality_stage(tier))
            self._set_quality(subject, tier)
            return f"{was} is {Quality.name(tier)} now"
        return "nothing"

    def _shatter_for_structure(self, structure, verb):
        """Bring down the blocks an opening costs the player (Structure.SHATTERS).

        The oracle's broken half is the only opening that hurts: it takes a
        random block the player BUILT — never a level prop, never an enemy, and
        never the only Start or Finish they have, so a level can never be made
        unwinnable by asking a door to pay. Returns the blocks it brought down.
        """
        count = Structure.shatters(structure.value, verb)
        if not count:
            return []
        roles = (Scorer.START, Scorer.FINISH)
        candidates = [(cell, block) for cell, block in self.grid.items()
                      if not getattr(block, "is_level_prop", False)
                      and not self.is_level_enemy(block)
                      and getattr(block, "scorer", None) not in roles]
        broken = []
        for cell, block in random.sample(candidates, min(count, len(candidates))):
            self.grid.pop(cell, None)
            self.run_blocks_destroyed += 1
            self._release_block_item(block)
            broken.append(block)
        return broken

    def _shape_reward_quality(self, reward, tool):
        """Tier a reward up when the opening tool says so (the gilding cloth).

        A pack's OPTIONS are what the player can keep, so each of them is what
        the cloth touches; a single-item reward (an action) is touched itself.
        """
        if Tool.amount_effect(getattr(tool, "value", None)) != "quality":
            return
        steps = getattr(tool, "amount", 0)
        for item in (list(getattr(reward, "options", ())) or [reward]):
            if not components.can_take_quality_or_curse(item):
                continue
            self._set_quality(item, Tool.better_quality(Quality.of(item), steps))

    def _sweep_structures(self, tool, targets):
        """Open the structures next to a sweeping tool's target; name what came out.

        The neighbours are opened exactly like the target was — each reward takes
        the square its structure gave up and is adopted, each structure is spent
        for the level visit (see _consume_structure) and revealed in the
        collection — and none of them costs energy: one swing is one price. The
        targets are found by _sweep_targets BEFORE the first structure is spent.

        A door that wants something BEFORE it pays is passed over by a sweep: a
        golem's pair, a sinkhole's item, an anvil's item and the wishing well's
        silver all need the player to bring them, so a wrecking bar takes the
        plain doors around it and leaves the ones that ask.
        """
        names = []
        for other, verb in targets:
            cell = self.item_cell(other)
            self._consume_structure(other)
            names.append(self._pay_structure_reward(other, verb, tool, cell))
        return names

    def _sweep_targets(self, tool, structure):
        """The (structure, verb) pairs a sweeping tool opens beside its target.

        A wrecking bar takes the whole neighbourhood with it (user request): every
        structure in the four squares around its target that answers one of the
        tool's verbs. A door that asks the player for something first — a golem's
        two items, a sinkhole's or an anvil's one, a wishing well's cash — is
        skipped: its opening is a bargain, not a reward it can hand over unasked.
        """
        if not Tool.sweeps(getattr(tool, "value", None)):
            return []
        cell = self.item_cell(structure)
        if cell is None:
            return []
        verbs = self._tool_verbs(tool)
        found = []
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            other = self.item_at_cell((cell[0] + dx, cell[1] + dy))
            if not self.is_structure(other):
                continue
            verb = next((candidate for candidate in verbs
                         if Structure.result(other.value, candidate) is not None),
                        None)
            if verb is None:
                continue
            kind, _value = Structure.result(other.value, verb)
            if (kind == "merge" or self._structure_cost(other.value)
                    or kind in ("trade", "gild")):
                continue
            found.append((other, verb))
        return found

    def _golem_pair(self, tool, structure, count):
        """The item a golem keeps and the ones it folds into it, or None.

        A golem's opening is the one structure result that is not a fixed
        reward: ``count`` (Structure.merge_count) of the player's OWN items are
        what it works on, so everything selected besides the tool and the golem
        is checked before anything is spent -- there must be that many, they must
        be the same item (two BLOCKS are the same item when their scorers match:
        see _same_item), they must be at the same TIER (see Quality: a golden
        item never folds with a plain one, and a diamond folds with nothing), and
        they must carry a magnitude, because a magnitude is the only thing the
        golem's answer is made of (two plain Rects would buy nothing). Returns
        (keep, absorb) or None, with the refusal said.
        """
        items = [item for item in self.selection
                 if item is not tool and item is not structure]
        if len(items) != count:
            self._set_shop_message(
                f"The golem combines {count} of the same item — "
                f"{len(items)} selected")
            return None
        keep, absorb = items[0], items[1:]
        for item in [keep] + absorb:
            if not (isinstance(item, Block) or self.owns_item(item)):
                self._set_shop_message("The golem combines your own items")
                return None
        for item in absorb:
            if not self._same_item(keep, item):
                if self._is_block_item(keep) and self._is_block_item(item):
                    # Blocks pair on their SCORER alone (user request: "Block
                    # combination for golems works as long as the scorers are
                    # the same"): the shapes and effects are what the fold
                    # merges, so only a different scorer refuses.
                    self._set_shop_message(
                        f"The golem combines two blocks of the same scorer — "
                        f"{self._item_name(keep)} and "
                        f"{self._item_name(item)} differ")
                else:
                    self._set_shop_message(
                        f"The golem combines two of the SAME item — "
                        f"{self._item_name(keep)} and "
                        f"{self._item_name(item)} differ")
                return None
        # A golem's work is a TIER, not just a number (see Quality): two plain
        # items make a golden one and two golden items make a diamond (user
        # request: "combine two golden items into a diamond item"). So the pair
        # has to be in the same tier, and a diamond is final -- nothing is
        # combined out of it.
        quality = Quality.of(keep)
        for item in absorb:
            if Quality.of(item) != quality:
                self._set_shop_message(
                    f"The golem combines two items of the same quality — "
                    f"{self._item_name(keep)} and {self._item_name(item)} differ")
                return None
        made = Quality.combines_into(quality)
        if made is None:
            self._set_shop_message(
                f"{self._item_name(keep)} is a "
                f"{Quality.name(quality).lower()} item and cannot be combined "
                f"again")
            return None
        magnitudes = self._item_magnitudes(keep)
        if not magnitudes or not any(value for value in magnitudes.values()):
            self._set_shop_message(
                f"{self._item_name(keep)} has no magnitude to double")
            return None
        return keep, absorb

    def _same_item(self, first, second):
        """True when two items are the SAME item, so a golem may combine them.

        The kind and the value are the whole test for a component, an action or
        a card (two Lanterns, two +30 chip scorers); two actions also have to be
        at the same version.

        Two BLOCKS are the same item when their SCORERS match and nothing else
        (user request: "Block combination for golems works as long as the
        scorers are the same"): the golem takes a random shape from one parent
        and every effect from both (see _combine_items), so a Pipe +Chips and a
        Slope +Chips are a legal pair, while a +Chips and a +Mult block are not.
        """
        if first is second:
            return False
        if getattr(first, "kind", None) != getattr(second, "kind", None):
            return False
        if self._is_block_item(first) or self._is_block_item(second):
            if not (self._is_block_item(first) and self._is_block_item(second)):
                return False
            return getattr(first, "scorer", None) == getattr(second, "scorer", None)
        if getattr(first, "value", None) != getattr(second, "value", None):
            return False
        if getattr(first, "kind", None) == "action":
            return (getattr(first, "version", 1) == getattr(second, "version", 1))
        return True

    def _is_block_item(self, item):
        """True for a block, whether it stands on the board or lies in the hand.

        A placed block is a ``Block`` (no ``kind`` at all) and its inventory copy
        is a ``BlockItem`` (``kind == "block"``); the golem treats both the same
        way, because they are one existence (see _place_block_at).
        """
        return isinstance(item, Block) or getattr(item, "kind", None) == "block"

    def _item_magnitudes(self, item):
        """Every magnitude an item carries, keyed by the SLOT it lives in.

        The slots are the item's own (see components.item_magnitude_slots): a
        block's scorer amount ("amount") and each of its effect strengths
        ("effect:<id>"), a card's own numbers, a Lucky piece's four odds, an
        action's draws — so a golem fold or a golden pour doubles EVERY number
        the item declares, and each doubling is one stage the info box reads out
        ("+36.6 golden", see components.magnitude_calculation). Keying by the
        slot is what makes a Stacked pair of modifiers (golden and NEGATIVE on
        the same item) land on the same numbers: both walk this one map.

        A magnitude that is an ``amount`` with no slot declared for it — a graft's
        stacks (its price is its magnitude), a match-group card's scorer half — is
        carried under "amount", which is what has always been doubled. An item
        that pays nothing at all (a shape, a structure, a pack) answers {}, and so
        does a slot holding nothing (a Glowstick's 0): nothing can be doubled on
        it.
        """
        values = {}
        for slot in item_magnitude_slots(item):
            value = item_magnitude(item, slot.key)
            if value:
                values[slot.key] = value
        amount = getattr(item, "amount", 0)
        if amount and "amount" not in values:
            values["amount"] = amount
        return values

    def _quality_stage(self, tier):
        """The name a golden/diamond DOUBLING wears in a magnitude's calculation.

        The tier the item is about to become is what the box's calculation calls
        the stage ("+36.6 golden" — see components.magnitude_calculation), so the
        one word names the modifier the player actually met in a Modifier Pack, a
        golem fold or the anvil.
        """
        if tier is None:
            return None
        return Quality.name(tier).lower() or None

    def _add_item_magnitudes(self, item, extra, label=None):
        """Add a magnitude map (see _item_magnitudes) to what ``item`` carries.

        Every slot a map names is written the one way a magnitude is written
        (components.set_item_magnitude), so a block's scorer, its effects, a
        card's ratio and a scorer piece's odds all double alike. ``label`` is the
        name the box's calculation gives the stage it adds ("golden",
        "diamond"): what is added is a SECOND copy's worth of the number, which is
        how a golem fold and the anvil double an item.
        """
        for key, amount in extra.items():
            if not amount:
                continue
            slot = next((one for one in item_magnitude_slots(item)
                         if one.key == key), None)
            before = item_magnitude(item, key)
            after, op, operand = components.combine_slot_magnitude(
                slot, before, amount)
            after = self._clean_amount(after, 1.0)
            set_item_magnitude(item, key, after)
            if label is not None:
                components.record_magnitude_stage(
                    item, key, op, operand, label)

    def _combine_items(self, keep, absorb):
        """Fold other items' magnitudes into one, then throw the others away.

        The golem's whole payoff: ``keep`` carries every item's numbers now (so
        two Lanterns make a Lantern of 4, two +30 chip scorers a +60 one), and
        what it was combined with leaves the game through the ordinary discard
        door. What is left is also a TIER higher (see Quality): the first fold
        makes it golden, the second a diamond — and because one fold doubles, a
        diamond ends up carrying 4x what the plain item did, exactly as the
        request asked ("combine two golden items into a diamond item, with 4x
        the magnitude of the original item").

        Two BLOCKS fold their PARTS as well as their numbers (user request: "If a
        golem combines two blocks, make the new block inherit a random shape from
        one of its parents, all effects from each one, and its scorer has the sum
        of the magnitudes of each parent"): the block that survives takes one
        parent's shape at random, wears every effect either parent had, and its
        scorer pays the two magnitudes added together (which is what
        _add_item_magnitudes already does, a shared effect's strengths summed the
        same way).
        """
        tier = Quality.combines_into(Quality.of(keep))
        for item in absorb:
            if self._is_block_item(keep) and self._is_block_item(item):
                self._merge_block_parts(keep, item)
            self._add_item_magnitudes(keep, self._item_magnitudes(item),
                                      label=self._quality_stage(tier))
            self._discard_item(item)
        self._set_quality(keep, tier)

    def _merge_block_parts(self, keep, other):
        """Give the surviving block one parent's SHAPE and both parents' EFFECTS.

        User request: "make the new block inherit a random shape from one of its
        parents, all effects from each one". The shape is a coin toss between the
        two, so a Pipe +Chips folded with a Slope +Chips comes out as either; the
        effects are the UNION, so a Bouncy +Chips folded with a Sticky +Chips
        comes out Bouncy and Sticky. Each parent's effect STRENGTHS are summed
        afterwards by _add_item_magnitudes, which is why the map is only merged
        here.

        A block standing on the board is a live physical thing: its geometry is
        built from its shape, so a new shape is followed by a rebuild (see
        Block._refresh_geometry) and by putting the shape's own rules back — a
        Lock locks, anything else does not, exactly as a fresh build would.
        """
        keep_effects = list(getattr(keep, "effects", ()) or ())
        for effect in (getattr(other, "effects", ()) or ()):
            if effect not in keep_effects:
                keep_effects.append(effect)
        # A block built with no effect at all carries Effect.NONE; once it also
        # wears a real one that placeholder is noise (its own line would read
        # "No special effect" beside the effect that matters).
        if len(keep_effects) > 1 and Effect.NONE in keep_effects:
            keep_effects = [effect for effect in keep_effects
                            if effect != Effect.NONE]
        keep.effects = keep_effects
        shape = random.choice([keep.shape, other.shape])
        if shape != keep.shape:
            keep.shape = shape
            if isinstance(keep, Block):
                keep.locked = shape == Shape.LOCK
                keep._refresh_geometry()
        if self._is_block_item(keep):
            keep.name = f"{Shape.name(keep.shape)} {Scorer.name(keep.scorer)}"

    def _set_quality(self, item, quality):
        """Mark an item with the tier a golem left it at, wherever it lives.

        A placed block and the inventory item it was built from are one
        existence (see _place_block_at), so the mark is written on both: a
        combine done on the board shows on the item when it is taken up again,
        and one done in hand shows on the block the item puts down.
        """
        if quality is None:
            return
        item.quality = quality
        source = getattr(item, "source_item", None)  # a block -> its item
        if source is not None:
            source.quality = quality
        cell = getattr(item, "placed_cell", None)    # an item -> its block
        if cell is not None:
            block = self.grid.get(cell)
            if block is not None and getattr(block, "source_item", None) is item:
                block.quality = quality

    def _make_negative(self, item):
        """Make ITEM negative, turning its magnitudes over unless it already is.

        A pack or structure's NEGATIVE makes everything it hands over negative
        (see _apply_pack_modifiers / _apply_container_modifier), and those
        contents can be items with no magnitude at all (a shape, another pack):
        they still wear the modifier, so the mark and the next opening agree.
        """
        if item is None:
            return False
        if not components.can_take_quality_or_curse(item):
            item.negative_rolled = True
            return False
        if Modifier.has(item, Modifier.NEGATIVE):
            item.negative_rolled = True
            return False
        if components.has_magnitude(item):
            components.negate_item_magnitudes(item)
        Modifier.add(item, Modifier.NEGATIVE, 1)
        item.negative_rolled = True
        return True

    def _raise_item_quality(self, item, quality):
        """Raise ITEM to QUALITY, never lowering it, scaling its magnitudes.

        A golden or diamond pack makes every option it hands over that tier; a
        tier already on the option is kept if it is higher. One step up doubles
        the numbers and the second quadruples them, exactly as a golem fold or
        the anvil does (see _combine_items / _add_item_magnitudes).
        """
        if item is None or quality == Quality.NORMAL:
            return False
        if not components.can_take_quality_or_curse(item):
            return False
        rank = {Quality.NORMAL: 0, Quality.GOLDEN: 1, Quality.DIAMOND: 2}
        current = Quality.of(item)
        if rank.get(quality, 0) <= rank.get(current, 0):
            return False
        factor = Quality.multiplier(quality) / Quality.multiplier(current)
        extra = {key: self._clean_amount(value, factor - 1)
                 for key, value in self._item_magnitudes(item).items()}
        if extra:
            self._add_item_magnitudes(item, extra,
                                      label=Quality.name(quality).lower())
        if getattr(item, "kind", None) == "resource":
            # A resource option's points are what it banks; its rolled amount
            # and its points move together, so a tier scales both.
            points = getattr(item, "points", None)
            if points is not None:
                item.points = self._clean_amount(points, factor)
        self._set_quality(item, quality)
        return True

    def _apply_container_modifier(self, source, target):
        """Give TARGET (a reward) the tier and curse SOURCE carries.

        A modified source does not simply share its modifier with its reward: a
        reward pack IS the same modifier (so a golden structure makes a golden
        pack, not a golden-plus-random-roll one), while a source with no
        modifier leaves the reward pack's own born roll alone.
        """
        if source is None or target is None:
            return
        quality = Quality.of(source)
        negative = Modifier.has(source, Modifier.NEGATIVE)
        if getattr(target, "kind", None) == "pack":
            if quality != Quality.NORMAL or negative:
                target.quality = quality
                Modifier.set_stacks(target, Modifier.NEGATIVE,
                                    1 if negative else 0)
                target.negative_rolled = True
            return
        if quality != Quality.NORMAL:
            self._raise_item_quality(target, quality)
        if negative:
            self._make_negative(target)

    def _apply_pack_modifiers(self, pack):
        """Opening PACK makes every option inherit the pack's own modifiers.

        A negative pack makes all of its contents negative, a golden pack makes
        them golden and a diamond one diamond (user request). Options picked
        from a mega pack keep the mark, and a golden/diamond option that is
        itself a pack propagates it again when that pack is opened.
        """
        if pack is None:
            return
        quality = Quality.of(pack)
        negative = Modifier.has(pack, Modifier.NEGATIVE)
        if quality == Quality.NORMAL and not negative:
            return
        for option in list(getattr(pack, "options", ()) or ()):
            if option is None:
                continue
            if quality != Quality.NORMAL:
                self._raise_item_quality(option, quality)
            if negative:
                self._make_negative(option)

    def _add_item_modifier(self, item, modifier, stacks=1):
        """Give an item — and the block standing for it — a modifier.

        A placed block and the inventory item it was built from are ONE
        existence: the block is a fresh object built FROM the item (see
        _place_block_at), so its marks are its own. Writing a graft on only one
        of them loses it: `Game.owned_items` is the item, and that is what a
        start-of-run payoff reads (see _apply_item_buffs), while the block is
        what the board draws (see ui._draw_modifier_marks). So a graft is written
        on both, exactly as a golem's tier is (see _set_quality).

        User report: "the action '+mult' doesn't work. I tried using it on a pipe
        splitter +mult block and it had no effect on that block when used on it."
        The graft was landing on the BLOCK alone, so the payoff — which walks the
        items the player owns — never saw it, and the card was spent for nothing.

        An ORPHAN block (one whose item the player no longer owns) has nothing to
        write to but itself, and Game._buff_carriers pays such a block for
        itself, so the graft is not lost there either.
        """
        if item is None:
            return
        Modifier.add(item, modifier, stacks)
        source = getattr(item, "source_item", None)  # a block -> its item
        if source is not None:
            Modifier.add(source, modifier, stacks)
        cell = getattr(item, "placed_cell", None)    # an item -> its block
        if cell is not None:
            block = self.grid.get(cell)
            if block is not None and getattr(block, "source_item", None) is item:
                Modifier.add(block, modifier, stacks)

    def is_wasteful(self, item):
        """True when ``item`` is a block wearing the WASTEFUL effect.

        Wasteful is one of the two effects the PLAYER uses: it does nothing to
        the marble and everything to the build (see _use_wasteful).
        """
        has = getattr(item, "has_effect", None)
        return bool(has is not None and has(Effect.WASTEFUL))

    def is_mime(self, item):
        """True when ``item`` is a block wearing the MIME effect.

        Mime is the other effect the player uses (see _use_mime): the collision
        copies a block and the S press copies a tool.
        """
        has = getattr(item, "has_effect", None)
        return bool(has is not None and has(Effect.MIME))

    def _use_mime(self, actor=None):
        """Mime: draw a tool out of the deck, for one energy — and be discarded.

        User request: "add an item, 'Mime': ... on use, draw a tool (0 targets, 1
        energy)." The block is the actor and it needs nothing selected: the use
        deals ONE tool out of the deck (see deck_tools) onto the square the block
        gives up, and the run pays one energy for it (see Ability.ENERGY — the
        only energy a BLOCK ever asks for). With the budget short, or no tool left
        in the deck, nothing happens and nothing is spent.

        The block is used UP by the draw (user request: "When a block with the
        'mime' effect is used to draw a tool, discard that block"): it is
        DISCARDED back into the deck (see _discard_to_deck), so it stays the
        player's and can be drawn again, and the run counts the discard (the
        Trash Can whole card pays for those). Its COLLISION half keeps its own
        triggers while it stands there (see _mime_draw_block) — only the S use
        spends it.
        """
        if actor is None:
            actor = self.selected_toolbox_item
        if not self.is_mime(actor):
            return False
        if not (isinstance(actor, Block) or self.owns_item(actor)):
            # A block the player no longer owns cannot be used (the discard
            # below takes it out of the selection, so this is the defensive
            # half of "the block is spent").
            return False
        cost = Ability.energy(Ability.DRAW_TOOL)
        if self.energy < cost:
            self._set_shop_message(
                f"Out of energy — {self.max_energy} a roll, back at the next one")
            return False
        if not self.deck_tools():
            self._set_shop_message("Mime needs a tool in the deck to draw — kept")
            return False
        origin = self.item_cell(actor)
        # A block the player spends is not the marble's to hand back: a roll
        # still in flight gives way before the block or the board changes (see
        # _player_changed).
        self._player_changed("a Mime block was used")
        self.energy -= cost
        # The block is discarded by the use, and it goes FIRST so the tool it
        # drew takes the square it gave up, exactly as Wasteful's replacement
        # does.
        discarded = False
        if not self.is_hoarded(actor):
            if isinstance(actor, Block):
                source = getattr(actor, "source_item", None)
                self._unplace_block(actor)
                self.grid.pop((actor.x, actor.y), None)
                self._forget_item(actor)
                if source is not None and self.toolbox.contains(source):
                    discarded = self._discard_to_deck(source)
                else:
                    refunded = (self.item_at_cell(origin)
                                if origin is not None else None)
                    if refunded is not None and refunded is not actor:
                        discarded = self._discard_to_deck(refunded)
            else:
                discarded = self._discard_to_deck(actor)
        drawn = self._draw_one_item(origin, pool=self.deck_tools())
        if drawn is None:
            self._set_shop_message(
                "There is no tool left in the deck — the block was discarded")
            sounds.play_mech()
            return True
        ending = "was discarded" if discarded or not self.is_hoarded(actor) else "stayed"
        self._set_shop_message(
            f"Mime drew {self._item_name(drawn)} out of the deck and {ending}")
        sounds.play_mech()
        return True

    def _use_wasteful(self, actor=None):
        """Wasteful: throw this block and one other item away, draw a fresh item.

        User request: "add an effect, 'wasteful': can use this block to discard
        this block and a different item, and draw a new item." The block is the
        actor and ONE other selected item is what it takes with it: both leave the
        game for good (see _discard_item — no cash, no components back) and one
        random item is drawn from the deck onto the block's square, so the effect
        is a gamble on the deck rather than a free reroll. With the wrong number
        of items selected, or nothing left in the deck to draw, NOTHING happens
        and nothing is spent.
        """
        actor = self.selected_toolbox_item
        if not self.is_wasteful(actor):
            return False
        targets = [item for item in self.selected_targets() if item is not actor]
        if len(targets) != 1:
            self._set_shop_message(
                f"Wasteful discards 1 other item — {len(targets)} selected")
            return False
        target = targets[0]
        if not self.owns_item(target) and not isinstance(target, Block):
            self._set_shop_message("Wasteful needs one of your own items to discard")
            return False
        if not self.deck_items():
            self._set_shop_message("Wasteful needs an item in the deck to draw")
            return False
        origin = self.item_cell(actor)
        actor_name = self._item_name(actor)
        target_name = self._item_name(target)
        # What the player throws away is gone for good: the marble cannot undo
        # it, so a roll still in flight gives way before anything is discarded
        # (see _player_changed).
        self._player_changed("a Wasteful block was used")
        self._discard_item(target)
        self._discard_item(actor)
        drawn = self._draw_one_item(origin)
        # The pair it threw away leaves a pack behind, centred on the Start block
        # (user request: "If an item is destroyed (which is different from being
        # sold) then create a pack, centered around the start block like drawn
        # items and structures" — see Game._pack_from_destruction). The pack
        # comes AFTER the draw so the replacement still takes the square the
        # block gave up, exactly as it always has.
        pack = self._pack_from_destruction()
        self._set_shop_message(
            f"Wasteful discarded {actor_name} and {target_name} — drew "
            f"{self._item_name(drawn) if drawn is not None else 'nothing'}, and "
            f"{pack.name} appeared")
        sounds.play_mech()
        return True

    def _adopt_rewards(self, rewards, cell=None):
        """Take ownership of everything a structure handed over.

        A door usually holds one item, but a pack-size tool on a door that holds
        a single one hands over a COPY per step (see _structure_rewards), so the
        rewards are dealt in order: the first goes on the square the structure
        gave up (``cell``, when it had one) and the rest are laid out by the
        ordinary door (see _on_item_gained). Returns what it was given.
        """
        rewards = list(rewards)
        if cell is not None and rewards:
            self.set_item_cell(rewards[0], cell)
        for reward in rewards:
            self._adopt_reward(reward)
        return rewards

    def _adopt_reward(self, item):
        """Take ownership of a structure's reward, which already holds its square.

        Cards and actions join their own lists and everything else the toolbox
        (the same doors a purchase uses, see _unlock_offer); an item that already
        stands on a square keeps it (see _on_item_gained).

        What a structure hands over is revealed in the collection HERE, at the
        door every opening goes through (a tool, a sweep and Stormcloud alike):
        the reward is the player's, so its pack type or action joins the codex
        even though nothing was bought.
        """
        if getattr(item, "kind", None) == "pack":
            self._adopt_pack(item)
        else:
            self._adopt_action(item)
            self._discover_action(item.value)
