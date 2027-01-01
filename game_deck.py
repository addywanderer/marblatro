"""The player's DECK: every item they own, and the hand of items drawn from it.

The deck is what a run is built from (user request: "create a deck ... when a
new run begins, draw 4 random cards from the deck onto the board, along with the
shop's offers"). It holds EVERY item the player owns — blocks waiting to be
built, component pieces, cards, actions — while the board shows only the HAND:
the items currently drawn from it, up to the player's hand size (Game.hand_size,
HAND_SIZE at the start). An item is "in the deck" when
it has no board square (see Game.item_cell); drawing it gives it one, and
returning it takes that square away.

Two BOUNDARIES re-deal the hand, and they are different (user request: "Between
each roll, discard all items except for blocks and draw new ones equal to hand
size. After each level, discard all items INCLUDING blocks and draw new ones
equal to hand size"):

* a ROLL — one marble rolled (see Game.start_roll) — keeps the BUILD: everything
  the hand is holding except the blocks goes back into the deck and a fresh hand
  is drawn, while every block stays standing with the triggers the roll spent
  (see _cycle_hand_between_rolls);
* a LEVEL — what one Y press ends, with its one trial — takes the build with it:
  every block comes off the board and back into the deck beside the rest of the
  hand, and a fresh hand is drawn (see _cycle_deck). Only the START and FINISH
  blocks stay where the player put them, so the next level is built from
  nothing.

Two kinds of item never leave the board: the START and FINISH blocks, which stay
where the player put them so a run can always begin, and the MARBLE packs a run
keeps (the pick a ball pack was opened for — see _stays_out_of_the_deck). The
BALL pack a run is dealt is an ordinary item: leaving a roll or a level with it
unopened discards it into the deck. Spirit tokens stay too: they are live for the
run they were made in.
"""

import random

import rolling
import ui
from components import Action, Card, Group, Keyword, Modifier, Scorer, item_magnitude
from config import *
from items import ScorerToken


class DeckMixin:
    """The deck: which items are drawn into the hand, and cycling them."""

    def drawn_items(self):
        """The items this run's draw dealt from the deck.

        What is ON the board is the hand, but not all of it was DRAWN: the START
        and FINISH blocks and the four TOOLS are always there, and everything
        gained during a run (a purchase, a pack's pick, a structure's reward) is
        laid out where it lands. ``deck_drawn`` is the draw itself, at most
        Game.hand_size items (HAND_SIZE, plus whatever Foresight has
        won — see draw_deck_hand), which is what the DECK button reports (see
        ui.deck_button_label).
        """
        return list(getattr(self, "deck_drawn", []))


    def deck_items(self):
        """Every item the player owns that is NOT lying on the board.

        These are the cards a draw can deal: an item off the board has no square
        (see Game.item_cell), so it waits in the deck until it is drawn. The
        player still OWNS it, but it does not act: an unplayable card only
        applies its effect while it is on the board (user request: "make the
        effects of unplayable cards only apply when they are on the board" —
        see Game._card_live), so the deck is waiting room, not a second hand.
        """
        return [item for item in self.owned_items()
                if self.item_cell(item) is None
                and not self._stays_out_of_the_deck(item)]

    def deck_overlay_items(self):
        """The items the deck overlay lists, sorted into their groups.

        The whole collection, grouped by FAMILY (see components.Group): blocks
        first, then the parts they are built from, then the cards, actions and
        the rest — so the overlay reads like the deck it is rather than like the
        order things were bought in. Inside a group the items are alphabetical.
        """
        return sorted(
            self.owned_items(),
            key=lambda item: (Group.rank(Group.of(item)),
                              self._item_name(item).lower()))

    def deck_item_at(self, pos):
        """The item the deck overlay is showing under a screen position, or None."""
        for index, item in enumerate(self.deck_overlay_items()):
            if ui.deck_item_rect(index).collidepoint(pos):
                return item
        return None

    def hand_items(self):
        """The items currently drawn from the deck: the ones lying on the board."""
        return [item for item in self.owned_items()
                if self.item_cell(item) is not None]

    def _to_deck(self, item):
        """Return one item to the deck: it keeps no board square.

        A shop purchase is deck-building (user request: "when a shop item is
        bought, add it to the deck"), so the item it hands over goes straight
        into the deck rather than onto the board: the player draws it with the
        next hand, and the shelf keeps selling its offer, so several copies can
        be bought.
        """
        if item is None:
            return
        if self.is_hoarded(item):
            return
        self.set_item_cell(item, None)
        if getattr(item, "placed_cell", None) is not None:
            item.placed_cell = None
        # A deck item is not overflow: it is deliberately off the board, so it
        # must not wait in the stash where the layout would deal it a square as
        # soon as one opened up (see _sync_stash).
        if item in self.toolbox.stash:
            self.toolbox.stash.remove(item)
            self.toolbox.items.append(item)
        self._forget_item(item)
        if getattr(item, "kind", None) == "card":
            # A card off the board stops applying (see _card_live), so a rule it
            # drove — the Joker's height bonus, see height_factor — is read again
            # without it.
            self._refresh_height_factors()

    def _discard_to_deck(self, item):
        """Discard ``item``: put it back in the deck and count it for Trash Can.

        User request: "make mime, lantern, trashcan, discard instead of
        destroying." A discard is not a destruction (see _discard_item): the item
        stays the player's, loses its board square and can be drawn again. The
        run counts the discard, which is what the Trash Can whole card pays for
        (see _count_discard). Returns True when the item was actually discarded.
        """
        if item is None or self.is_hoarded(item):
            return False
        self._to_deck(item)
        self._count_discard()
        return True

    def _on_item_gained(self, item):
        """A new item joined the player's ownership: put it in the hand.

        Everything the player GAINS during play — an assembled block, the parts a
        disassembly returns, a pack's pick, a reward — joins the hand with a board
        square of its own, so it can be laid out at once. A SHOP purchase is the
        exception and goes to the deck instead (see _to_deck). An item the board
        has no room for waits in the toolbox's stash and takes a square as soon as
        one opens up (see _sync_stash).

        An item that has not had its roll for the NEGATIVE modifier yet takes it
        here (user request: "make all items have a 3% chance to have the
        "negative" modifier"; see rolling.roll_negative_modifier): the shelf and
        a pack roll it when they deal the offer, so this is only ever reached by
        an item that was GRANTED some other way — a conversion, a reward, a
        purchase of a hand-made item — and an item already rolled is left alone.
        """
        if item is None:
            return
        rolling.roll_negative_modifier(item)
        self._check_modifier_tutorial()
        if self.item_cell(item) is not None:
            return
        claimed = self.ensure_board_cells()
        # A spare Start block stands beside the one the run is released from
        # (user request: "make start blocks that the player obtains be placed
        # either to the left or right of an existing start block"); a board with
        # no Start on it — or one whose two neighbours cannot take it — seats it
        # the usual way (see _free_seat).
        cell = (self._start_block_seat(claimed, moving=item)
                if getattr(item, "scorer", None) == Scorer.START else None)
        if cell is None:
            cell = self._free_seat(claimed)
        if cell is not None:
            self.set_item_cell(item, cell)
            return
        if self.toolbox.contains(item) and item not in self.toolbox.stash:
            self.toolbox.items.remove(item)
            self.toolbox.stash.append(item)

    def draw_deck_hand(self, size=None, rng=None):
        """Draw this run's hand of random items from the deck onto the board.

        The hand is what the player can lay out this run, so it is drawn fresh
        from the whole deck; fewer items simply deal a smaller hand. The draw is
        always AT MOST the player's hand size — HAND_SIZE (6) plus whatever
        Foresight and the Dealer card have won (user requests: "make sure that
        only 4 items are drawn from the player's deck each run", "make the player
        draw 6 items instead of 4 each run", and "draw new items equal to the
        player's hand size, which starts at 6" — see Game.hand_size) — and what
        it dealt is remembered in ``deck_drawn`` so the DECK button can report it
        (see ui.deck_button_label). Returns the items drawn.

        ``size`` is how many to draw, for a door that has to read the hand size
        BEFORE it sweeps the hand into the deck: a whole card only acts while it
        is on the board (user request: "make the effects of unplayable cards
        only apply when they are on the board"), so the Dealer a hand is holding
        is off the board by the time the draw is dealt (see _cycle_deck /
        _cycle_hand_between_rolls). No size: the hand size right now.

        ``rng`` is the dice the draw rolls on. None draws on the global
        ``random``, as every other door does; the ROLL boundary hands in its own
        dice, seeded from the run (see _roll_hand_rng), so the hand a roll ends
        with is FIXED for that roll — replaying the roll (R) deals the same
        hand instead of a fresh draw (user request: "make the items that the
        player draws after the end of a roll be fixed, so that if the player
        resets the roll and reaches the end of it again, the same items will be
        drawn, preventing the player from being able to draw any item they
        want").
        """
        self.ensure_board_cells()
        deck = self.drawable_deck_items()
        if size is None:
            size = self.hand_size
        rng = random if rng is None else rng
        drawn = rng.sample(deck, min(size, len(deck)))
        dealt = []
        for item in drawn:
            claimed = self.ensure_board_cells()
            cell = self._free_seat(claimed)
            if cell is None:
                # No square left on the board: the item stays in the deck, and
                # the next run's draw can deal it.
                continue
            self.set_item_cell(item, cell)
            dealt.append(item)
        self.ensure_board_cells()
        self.deck_drawn = dealt
        # A card dealt onto the board starts applying now (see _card_live), so
        # every rule it drives is read again with it in hand — the Joker's height
        # bonus included (see height_factor).
        self._refresh_height_factors()
        # A card that costs something to draw charges it now (Smelly Socks hands
        # a cardmate back to the deck -- see _settle_smelly_socks), and a card
        # that pays on the draw pays it now (Compulsive Gambler -- see
        # _settle_drawn_cards).
        self._settle_drawn_cards(dealt, rng=rng)
        return dealt

    def _draw_one_item(self, cell=None, pool=None):
        """Draw ONE random item from the deck (see draw_deck_hand).

        What Wasteful uses when it throws two items away for a fresh one: the
        item comes out of the deck, just as a run's hand does, and takes ``cell``
        (the square the discarded block was standing on) when it is free, so the
        replacement appears where the sacrifice was made. Returns the item, or
        None when the deck is empty.

        ``pool`` draws from that list of items instead of the whole deck, which
        is how a card that deals one KIND of item does it (Floor plans draws
        blocks — see deck_blocks). The caller passes a fresh pool each time,
        because what it just drew is no longer in the deck.
        """
        deck = self.drawable_deck_items() if pool is None else list(pool)
        if not deck:
            return None
        item = random.choice(deck)
        if cell is not None and self.item_at_cell(cell) is None:
            self.set_item_cell(item, cell)
        else:
            self._on_item_gained(item)
        self._settle_drawn_cards([item])
        return item

    def deck_blocks(self):
        """The BLOCKS waiting in the deck (what a Floor plans draws).

        A block is an item whose kind is "block" (see items.BlockItem): the
        ready-made blocks a run is built from, as opposed to the parts they are
        assembled from and the cards, actions, tools and packs the deck can also
        hold. A FORGOTTEN block is not drawable, exactly as it is not for any
        other draw (see drawable_deck_items).
        """
        return [item for item in self.drawable_deck_items()
                if getattr(item, "kind", None) == "block"]

    def deck_tools(self):
        """The TOOLS waiting in the deck (what a Mime block's use draws).

        A tool is an item whose kind is "tool" (see items.ToolItem). The four
        starters are items like any other — the run's draw can deal them and the
        ones it did not deal wait in the deck (see _stays_out_of_the_deck) — so
        this is the pool a Mime draws from (see Game._use_mime).
        """
        return [item for item in self.drawable_deck_items()
                if getattr(item, "kind", None) == "tool"]

    def drawable_deck_items(self):
        """The deck items a draw may deal: everything not FORGOTTEN.

        User request: the modifier "forgotten" means "cannot be drawn, remove 1
        stack of forgotten each run" -- so an item carrying it sits in the deck,
        still owned but out of play (an unplayable card only acts on the board:
        see Game._card_live), and no draw can deal it until the stacks wear off
        (see _age_modifiers).
        """
        return [item for item in self.deck_items()
                if not Modifier.stacks(item, Modifier.FORGOTTEN)]

    # --- What a DRAW sets off: one hook, one method per card ---------------

    def _settle_drawn_cards(self, drawn, rng=None):
        """Run every "when this card is drawn" rule over what a draw dealt.

        Two cards act on the DRAW rather than on a use or a collision: Smelly
        Socks makes the hand pay for it (see _settle_smelly_socks) and Compulsive
        Gambler turns the energy bar into Reroll cards (see
        _settle_compulsive_gambler). Every door that deals items -- the run's
        hand (draw_deck_hand), a mid-run draw (_draw_one_item) and an Eyeball's
        chosen pick (_draw_deck_card) -- calls this one method, so a third such
        card is a line here instead of a third call site in each door.

        ``rng`` is the draw's own dice when it was dealt on a fixed roll (see
        draw_deck_hand / _roll_hand_rng): what the drawn cards then pick rides on
        the same dice, so a replayed roll settles its hand the same way.
        """
        self._settle_smelly_socks(drawn, rng=rng)
        self._settle_compulsive_gambler(drawn)
        return drawn

    def _settle_compulsive_gambler(self, drawn):
        """A drawn Compulsive Gambler deals Reroll cards equal to the energy bar.

        User request: "when this card is drawn, create rerolls equal to energy
        you have. (unplayable)". The hand is dealt BETWEEN runs (see
        _cycle_deck), where the finished run's leftovers are still sitting in
        Game.energy and the next run has not refilled it yet — so "the energy you
        have" is read as the run's ENERGY BAR (Game.max_energy: MAX_ENERGY plus
        the Batteries and Inaction the player has bought), which is what a run
        really starts with, rather than as a leftover that is usually nothing.

        The Reroll cards are run-granted, exactly like a Fresh trigger's: the
        card is drawn again by every run's hand, so a roll reset takes the last
        draw's
        cards back with it instead of dealing a second helping (see
        _take_back_run_rerolls).

        How many cards a point of energy buys is the card's own magnitude
        (MAGNITUDES.COMPULSIVE_GAMBLER_REROLLS, 1 — user request: "make
        compulsive gambler give 1 reroll per point of energy you have, where 1
        is its magnitude"), read per drawn copy so a strengthened card deals
        more.
        """
        for item in list(drawn or ()):
            if getattr(item, "kind", None) != "card":
                continue
            if getattr(item, "value", None) != Card.COMPULSIVE_GAMBLER:
                continue
            per_energy = item_magnitude(item, "rerolls")
            count = max(0, int(self.max_energy * per_energy + 0.5))
            self._spawn_reroll_cards(count, run_granted=True)
            # The deal has already said what it dealt (and The One Die, if it is
            # owned, what it took back — see Game._settle_one_die_gain), so the
            # card only says that it is the one that dealt it.
            self._set_shop_message(
                f"{self._item_name(item)}: {self.shop_message}")
        return drawn

    # --- Smelly Socks: what a draw costs while it is in the hand ------------

    def _settle_smelly_socks(self, drawn, rng=None):
        """A drawn Smelly Socks sends one of its handmates back to the deck.

        User request: "+15 chips and +2 mult at start of run, but discard a
        random card when you draw this card (unplayable)" — and the discard is
        NOT a destruction: "the card goes back into the deck... the player could
        draw it again using cards that draw more cards". So the victim is put
        back in the deck (see _to_deck), where any draw can deal it again, and
        the run simply has one fewer item in its hand.

        The victim is a random CARD drawn with it (this run's hand, see
        deck_drawn): the socks shares a hand with what the draw dealt, so what
        it takes is one of those cards. A draw that brought the socks alone (a
        mid-run draw, a Lantern) takes from the hand it joined. With no other
        card in the hand there is nothing to give up, and nothing happens.

        ``rng`` is the draw's own dice when it was dealt on a fixed roll (see
        draw_deck_hand / _roll_hand_rng), so the socks gives up the same card
        every time that roll's hand is dealt.
        """
        rng = random if rng is None else rng
        for item in list(drawn or ()):
            if getattr(item, "kind", None) != "card":
                continue
            if getattr(item, "value", None) != Card.SMELLY_SOCKS:
                continue
            victims = [other for other in self._smelly_socks_pool(item)
                       if self.item_cell(other) is not None]
            if not victims:
                self._set_shop_message(
                    f"{self._item_name(item)} had no other card to give up")
                continue
            victim = rng.choice(victims)
            self._discard_to_deck(victim)
            self._set_shop_message(
                f"{self._item_name(item)}: {self._item_name(victim)} went back "
                f"into the deck")
        return drawn

    def _smelly_socks_pool(self, socks):
        """The cards a drawn Smelly Socks may send back to the deck.

        The hand this run drew (deck_drawn), less the socks itself — and the
        cards only: a part, a block or a tool drawn alongside it is not the
        "card" the socks takes. Anything drawn after the hand (a Lantern, an
        Eyeball) is not in deck_drawn, so the socks never eats what a card just
        gave the player. One entry per item, in draw order.
        """
        pool = []
        for item in getattr(self, "deck_drawn", ()):
            if item is socks or getattr(item, "kind", None) != "card":
                continue
            if item not in pool and self.owns_item(item):
                pool.append(item)
        return pool

    # --- Eyeball: picking the cards a draw takes ---------------------------

    def eyeball_cards(self):
        """The deck cards an Eyeball can draw right now.

        Drawn from the DRAWABLE deck (a FORGOTTEN card cannot be drawn at all,
        see drawable_deck_items) and only the cards: the action asks for a card,
        so a part, a block or a tool in the deck is not a choice it offers.
        """
        return [item for item in self.drawable_deck_items()
                if getattr(item, "kind", None) == "card"]

    def arm_deck_pick(self, action):
        """Arm an Eyeball: the deck overlay becomes a picker (the S key).

        User request: "pick a card from your deck to draw (1 energy)". The deck
        is shown in the deck overlay, so that is where the picking happens: this
        opens it and remembers the action, and _click_deck_pick draws whatever
        the player clicks. The action's magnitude is how many picks it grants,
        so a golem-folded Eyeball takes two cards.

        Nothing is spent here — not the action, not the energy: the whole use is
        paid for when the last card is actually drawn (see _finish_deck_pick),
        and closing the overlay keeps the card.
        """
        picks = max(1, int(getattr(action, "amount", 1) or 1))
        self.deck_pick_action = action
        self.deck_pick_left = picks
        self.deck_shown = True
        self._set_shop_message(
            f"{action.name}: click {picks} card{'' if picks == 1 else 's'} in "
            f"the deck to draw — Esc to keep the card for later")
        return True

    def deck_pick_armed(self):
        """True while an Eyeball pick is waiting for the player's click."""
        return getattr(self, "deck_pick_action", None) is not None

    def cancel_deck_pick(self, message=None):
        """Leave an Eyeball pick without drawing: the action is kept.

        A look is free: nothing has been spent yet (see arm_deck_pick), so the
        card goes back to being an ordinary action in the action area.
        """
        action = getattr(self, "deck_pick_action", None)
        self.deck_pick_action = None
        self.deck_pick_left = 0
        self.deck_shown = False
        if action is not None:
            self._set_shop_message(
                message or f"{action.name}: nothing drawn — the card is kept")
        return action

    def _click_deck_pick(self, pos):
        """Handle a click in the deck overlay while an Eyeball pick is armed.

        A click on one of the deck's cards draws it (see _draw_deck_card); a
        click on anything else says what is pickable and stays open; a click off
        the tiles cancels the pick, exactly as Esc does.
        """
        item = self.deck_item_at(pos)
        if item is None:
            self.cancel_deck_pick()
            return False
        if item not in self.eyeball_cards():
            self._set_shop_message(
                "Eyeball draws a CARD — click one of the cards in the deck "
                "(Esc keeps the card)")
            return False
        # Drawing the card is the Eyeball being USED — arming the pick changed
        # nothing (see Game.arm_deck_pick) — so this is where a roll still in
        # flight gives way, before the card lands on the board (see
        # Game._player_changed).
        self._player_changed("an action was used")
        if not self._draw_deck_card(item):
            self._set_shop_message(
                "There is no free square to draw it onto — kept in the deck")
            return False
        self.deck_pick_left = max(0, self.deck_pick_left - 1)
        if self.deck_pick_left:
            plural = "" if self.deck_pick_left == 1 else "s"
            self._set_shop_message(
                f"Drew {self._item_name(item)} — {self.deck_pick_left} "
                f"pick{plural} left")
            return True
        self._finish_deck_pick(item)
        return True

    def _draw_deck_card(self, item):
        """Draw one CHOSEN card out of the deck onto the board.

        The card is already the player's — drawing it only gives it a board
        square, exactly as the run's draw does (see _on_item_gained). Returns
        False when it cannot be drawn (not in the deck, already drawn, or the
        board has no free square), leaving it where it was.

        The deck's own rules apply to the draw itself: a card drawn this way
        still counts as drawn, so Smelly Socks hands a handmate back and a
        Compulsive Gambler deals its Reroll cards (see _settle_drawn_cards).
        """
        if item is None or not self.owns_item(item):
            return False
        if self.item_cell(item) is not None:
            return False
        self._on_item_gained(item)
        if self.item_cell(item) is None:
            # No free square: the layout stashed it, so put it back in the deck
            # rather than leave it in limbo (it would never be drawn again).
            self._to_deck(item)
            return False
        self._settle_drawn_cards([item])
        return True

    def _finish_deck_pick(self, drawn):
        """The last pick is made: pay for the Eyeball and spend it.

        The whole use is charged here — the action's energy out of the run's
        budget (see Action.ENERGY) and the action itself (see _consume_action) —
        which is why arming a pick costs nothing.
        """
        action = getattr(self, "deck_pick_action", None)
        self.deck_pick_action = None
        self.deck_shown = False
        if action is None:
            return
        cost = Action.energy(getattr(action, "value", None))
        self.energy = max(0, self.energy - cost)
        self._consume_action(action)
        self._set_shop_message(
            f"{action.name} drew {self._item_name(drawn)} out of the deck")
        return True

    def _stays_out_of_the_deck(self, item):
        """True for the items that are always on the board, never dealt.

        The START and FINISH role blocks (a run can always be built), Spirit
        tokens (live for the run they were made in) and legacy MARBLE packs (a
        ball pack gives marbles directly now; a marble pack kept from an old save
        still stands where it was kept until the player opens it). The BALL pack
        is NOT one of these any more (user request: "Currently, ball packs are
        never discarded. remove this mechanic."): it is an ordinary item, so a
        roll or a level the player leaves it through discards it into the deck
        like anything else, and the next draw can deal it back — and a run that
        has just been dealt its own ball pack (see Game._place_ball_pack) no
        longer piles the last one up beside it. The four TOOLS are items like any other (user request:
        "shovel, flashlight, screwdriver, hammer all count as items, meaning they
        are part of the condition that only 4 items can be drawn"), so the draw
        can deal them and the ones it did not deal wait in the deck.

        A STRUCTURE is not one of these either (user request: "treat structures
        as if the player owns them, with no exceptions. The player should be able
        to discard structures, destroy structures, and sell structures"): its
        square is the LEVEL's while the level lasts (see _place_level_structures),
        and a door that is not standing anywhere — one Recycling put back in the
        deck — waits there like any other item, so a draw can deal it out again.
        """
        if isinstance(item, ScorerToken):
            return True
        if getattr(item, "pack_type", None) == "marble":
            return True
        if getattr(item, "is_level_structure", False):
            # A structure is the player's item (user request: "treat structures
            # as if the player owns them, with no exceptions"), but its SQUARE is
            # the level's: a door is not a card the deck holds, it is dealt out
            # with the level's cast (see _place_level_structures), so one that is
            # not standing is not a deck item. Recycling sends one back to the
            # level rather than into the deck (see _action_recycling).
            return True
        return getattr(item, "scorer", None) in (Scorer.START, Scorer.FINISH)

    def _return_hand_to_deck(self, keep=None, count=False):
        """Put the whole hand back in the deck: everything but the roles and tokens.

        The rule for "the board holds a HAND, not the collection" at its widest:
        the Horseshoe throws the hand back mid-run (see _sweep_board_into_deck)
        and a brand-new game starts with everything it owns in the deck too, so
        its first hand is a real DRAW of HAND_SIZE items rather than a layout of
        whatever happened to be standing on the board (user request: "make sure
        the player always draws 4 items, besides the start and finish"). The run
        that ends is NARROWER than this: it keeps the blocks the player built
        (see _return_hand_cards_to_deck). The START and FINISH blocks and Spirit
        tokens stay where they are: a run can always begin, and a token is live
        for its own run.

        ``keep`` names the one item that stays put whatever it is (the card being
        USED: a Horseshoe throws the hand back, not itself). ``count`` marks the
        sweep as a DISCARD so the run counts each item it takes off the board for
        the Trash Can (see _discard_to_deck); the setup and level-boundary sweeps
        leave it False. Returns the items that were ON THE BOARD when it was
        called — the hand it emptied.
        """
        moved = []
        for item in list(self.owned_items()):
            if (item is keep or self._stays_out_of_the_deck(item)
                    or self.is_hoarded(item)):
                continue
            # An item with no square is already waiting in the deck (or in the
            # stash the layout overflowed into); it is still put where it
            # belongs — the deck — but it was not one of the hand's items, so it
            # is not reported as one the caller took off the board.
            if self.item_cell(item) is not None:
                moved.append(item)
                if count:
                    self._discard_to_deck(item)
                    continue
            self._to_deck(item)
        return moved

    def _sweep_board_into_deck(self, keep=None, count=False):
        """Take everything the player owns off the board and into the deck.

        Placed blocks come off first, through the same door erasing uses, so
        each block hands its state back to the item it was built from; then the
        hand goes back to the deck (see _return_hand_to_deck). The START and
        FINISH blocks stay where the player put them and Spirit tokens stay for
        the run they were made in, so a run can always begin.

        Two rules read this: the Horseshoe's discard (see
        Game._action_horseshoe), the brand-new game's first deal (see
        _reset_board_to_start), and the LEVEL boundary, where a level ends and
        the next one is built from nothing (see _cycle_deck) — so that rule is
        spelled once. A ROLL boundary does not use it: between two rolls only the
        hand's non-blocks go back, so the player's build survives from roll to
        roll (see _return_hand_cards_to_deck). ``keep`` is the item being
        used, which stays on its square, and ``count`` marks the sweep as a
        DISCARD for the Trash Can. Returns the items it took off the board
        (see _return_hand_to_deck).
        """
        for block in list(self.grid.values()):
            if block.scorer in (Scorer.START, Scorer.FINISH):
                continue
            # The LEVEL's own blocks are not the player's: its props (walls,
            # bouncers, accelerators...) and its cast stay what they are, and
            # the level that comes next rebuilds them anyway (see _begin_level).
            # Sweeping them here refunded a BlockItem for each one, so a level's
            # furniture turned up in the player's deck after every run. An enemy
            # the PLAYER rebuilt is theirs, so it is cycled like the rest of the
            # hand (see is_level_enemy) — and it has to be: a foe kept across
            # runs would let a marble kill it on the NEXT level, where the debt
            # knows nothing about it (see Game.enemies_owed).
            if (getattr(block, "is_level_prop", False)
                    or self.is_level_enemy(block)):
                continue
            if keep is not None and getattr(block, "source_item", None) is keep:
                continue
            if self.is_hoarded(block):
                continue
            self._unplace_block(block)
            self.grid.pop((block.x, block.y), None)
        return self._return_hand_to_deck(keep, count=count)

    def _return_hand_cards_to_deck(self, count=False):
        """Put the hand's NON-PERSISTENT items away: the ROLL boundary's discard.

        User request: "Between each roll, discard all items except for blocks and
        draw new ones equal to hand size." A roll is one marble rolled (see
        Game.start_roll), and between two of them the BUILD is what carries over:
        every block stays exactly where the player put it — its item keeps the
        square its block stands on (see BlockItem.placed_cell) — while everything
        else the hand was holding (a card, an action, a tool, a part) goes back
        into the DECK (see _to_deck), where the next draw can deal it again.
        Nothing is destroyed: the deck IS the player's collection.

        The rule is the PERSISTENT keyword, not "is it a block": every block
        carries that word and every structure does too, and the word is what the
        player reads on the tile (user request: "add a keyword, 'persistent': not
        discarded after each roll. give all blocks this keyword, because that is
        how they behave"). So the build stands — and so does the level's cast of
        structures, which are the player's deck items while their level lasts.

        The LEVEL boundary is wider than this and takes the blocks too (see
        _cycle_deck). The items that never leave the board are left alone by
        both, exactly as the hand-sweeping rule this replaced left them: the
        START and FINISH blocks, Spirit tokens, MARBLE packs and structures (see
        _stays_out_of_the_deck). The BALL pack is not one of them: leaving a roll
        with it unopened discards it into the deck like any other item (user
        request: "Currently, ball packs are never discarded. remove this
        mechanic."), where the next draw can deal it. ``count`` marks this
        boundary as a DISCARD for the Trash Can (see _discard_to_deck). Returns
        the items it took OFF the board (the part of the hand it emptied).
        """
        moved = []
        for item in list(self.owned_items()):
            if self._stays_out_of_the_deck(item):
                continue
            if self.is_hoarded(item):
                continue
            if Keyword.has(item, Keyword.PERSISTENT):
                # A PERSISTENT item is the build, not the hand: the one standing
                # on the board keeps its square, and one still waiting in the
                # hand keeps its own until the player builds it. A block always
                # says so, and so does a structure (see Keyword.of).
                continue
            if self.item_cell(item) is not None:
                moved.append(item)
                if count:
                    self._discard_to_deck(item)
                    continue
            self._to_deck(item)
        return moved

    def _roll_hand_rng(self):
        """The dice the hand dealt at the END of this roll is drawn with.

        User request: "make the items that the player draws after the end of a
        roll be fixed, so that if the player resets the roll and reaches the end
        of it again, the same items will be drawn, preventing the player from
        being able to draw any item they want." A roll can be replayed at will
        (R), so what it deals must be a function of the ROLL rather than of how
        many times the player has rolled it: the seed is the run's own
        (``run_seed``, drawn once per run — see _choose_trial) mixed with WHICH
        roll of the run this is (the marbles the run has spent, which a reset
        hands back — see _spend_roll_marble / reset_roll). So the same roll
        ended again deals the same hand, and every later roll is a fresh one.

        Nothing is stored: the seed is derived, exactly as the run's own dice
        are (see Game.run_rng).
        """
        return random.Random(f"{self.run_seed}:{len(self.roll_marbles_spent)}")

    def _cycle_hand_between_rolls(self):
        """Between two ROLLS: re-deal the hand, and leave the build standing.

        User request: "Between each roll, discard all items except for blocks and
        draw new ones equal to hand size." A roll is one marble rolled, and this
        is what separates it from the next one: the roll comes home, the hand's
        cards, actions, tools and parts go back into the deck, and a fresh hand
        is drawn where the player can use it before pressing T again.

        The hand this boundary deals is FIXED for the roll (user request: "make
        the items that the player draws after the end of a roll be fixed, so
        that if the player resets the roll and reaches the end of it again, the
        same items will be drawn, preventing the player from being able to draw
        any item they want"): it is drawn on the roll's own dice rather than the
        global ``random``, so R and a second roll home is the same hand (see
        _roll_hand_rng).

        The BUILD stays exactly as the roll left it: a spent trigger stays spent,
        a shattered fragile block stays shattered (a LEVEL reset is what hands
        those back — see reset_run) and the level's foes keep their damage. The
        blocks' ITEMS stay too, so the hand does not shrink by the size of the
        build (see _return_hand_cards_to_deck).
        """
        # The HAND SIZE is read while the hand being replaced is still ON THE
        # BOARD: a whole card acts only there (see Game._card_live), so a Dealer
        # held in this hand has left the board by the time the new hand is dealt
        # — read after the sweep it would widen nothing at all.
        size = self.hand_size
        self._clear_toolbox_selection()
        self._return_hand_cards_to_deck(count=True)
        self.ensure_board_cells()
        self.draw_deck_hand(size, rng=self._roll_hand_rng())

    def _cycle_deck(self):
        """End of a LEVEL: the board is cleared and a fresh hand drawn.

        User request: "Reset everything on the board, excluding the start and
        finish blocks, each level" and "After each level, discard all items
        INCLUDING blocks and draw new ones equal to hand size". A LEVEL is what
        one Y press ends (it plays one trial, and any number of rolls), so this
        is the wide door: every block comes off the board and back into the deck
        beside the rest of the hand, and then a fresh hand of Game.hand_size
        items is drawn. What still stands afterwards is the START and FINISH
        blocks and the level's own furniture — and the next level rebuilds that
        furniture for itself (see _begin_level).

        The player's STRUCTURES are the one thing that does not survive the
        move: they are TEMPORARY, destroyed here rather than dealt back (user
        request: "make structures also a kind of item that the player owns as
        part of their deck, but with the keywords 'persistent', and 'temporary':
        destroyed after moving on to the next level"). The level that comes next
        lays out its own cast, so nothing the old one held can be opened twice.

        The ROLL boundary is narrower than this: it takes the hand's
        non-persistent items and leaves the build standing (see
        _cycle_hand_between_rolls).
        """
        self._clear_toolbox_selection()
        # The finished run's marbles belong to the board that is coming apart;
        # the next run releases its own from the Start block it is built with.
        self.marbles = []
        # The HAND SIZE is read while the hand being replaced is still ON THE
        # BOARD (see Game._card_live): a Dealer the level held widens the hand
        # that replaces it, and is swept into the deck right after.
        size = self.hand_size
        # Hoard's protection is for ONE level: the level boundary ends it, so
        # the sweep that follows treats every item normally.
        if getattr(self, "shop", None) is not None:
            self.shop.locked = []
        # Midas Ball's temporary golden blocks last only for this level.
        self._end_midas_golden()
        self._sweep_board_into_deck()
        self._end_structures()
        self.ensure_board_cells()
        self.draw_deck_hand(size)

    def _end_structures(self):
        """The LEVEL boundary's other half: the player's structures are TEMPORARY.

        User request: "make structures also a kind of item that the player owns
        as part of their deck, but with the keywords 'persistent', and
        'temporary': destroyed after moving on to the next level." Every
        structure standing as a level ends is taken out of the game — they are
        the level's cast, re-laid by _place_level_structures for the level that
        follows — so its square, its reward and its plan entry are gone for good.
        Nothing is refunded here: the level boundary is not a sale. A structure is
        the player's item like any other while the level lasts, though, so a door
        the player wants gone can be SOLD, destroyed or discarded before it (see
        _sell_selected_item / _discard_item / _consume_structure).
        """
        for item in self.owned_structures():
            self.set_item_cell(item, None)
            self._forget_item(item)
            if item in self.shop.items:
                self.shop.items.remove(item)

    def deck_open(self):
        """True while the deck overlay is showing (see ui.draw_deck_overlay)."""
        return bool(getattr(self, "deck_shown", False))

    def toggle_deck(self):
        """Open or close the deck overlay."""
        self.deck_shown = not self.deck_open()
        if self.deck_open():
            # Opening the deck is a look, not an action: whatever was picked up
            # stays picked up, but the run does not pause on its own account.
            self._set_shop_message(
                f"Deck: {len(self.owned_items())} item(s), "
                f"{len(self.hand_items())} drawn")
        return self.deck_open()
