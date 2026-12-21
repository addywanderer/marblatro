"""The text the info box shows: an item's rows, the payoff it is worth right now,
and the cash breakdown."""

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
    Ability,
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
    Group,
    Keyword,
    KEYWORD_ROW_LABEL,
    Passive,
    MarbleType,
    Pack,
    Quality,
    Rarity,
    Structure,
    Tool,
    Trigger,
    TRIGGER_ROW_LABEL,
    Verb,
    Scorer,
    Shape,
    Trial,
    block_price_for,
    card_description,
    card_price_for,
    card_scorer,
    effect_component_price,
    effect_description,
    destroys_other_items,
    item_magnitude,
    item_magnitude_slots,
    item_magnitude_values,
    magnitude_base,
    magnitude_calculation,
    magnitude_precision,
    magnitude_step,
    match_group_card,
    match_group_label,
    marble_pack_copies,
    marble_pack_name,
    marble_rarity,
    pack_price,
    paired_shape,
    points_text,
    resource_points_for,
    scorer_component_price,
    scorer_description,
    shape_description,
    _without_version_clause,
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


def _hit_points(value):
    """An enemy's health in the fewest characters: 8.4M rather than 838860800.

    A level's health is the score its run used to require (see
    components.Level.enemy_health), so a late level's numbers run to nine digits
    and the plain form would push the row out of the sidebar.
    """
    value = max(0, int(value))
    for limit, suffix in ((1_000_000_000, "B"), (1_000_000, "M"),
                          (1_000, "k")):
        if value >= limit:
            text = f"{value / limit:.1f}"
            if text.endswith(".0"):
                text = text[:-2]
            return text + suffix
    return str(value)


class DescribeMixin:
    """The info box's text: an item's rows, the payoff it is worth right
    now, and the cash breakdown."""


    def _live_payoff_row(self, item):
        """The row saying what a state-dependent item pays as things stand.

        Some scorers and cards pay for the STATE of the game rather than a fixed
        amount — Roomy pays for every unlocked board unit, Stencil for every
        free card slot — so their descriptions can only state the rate ("+2
        chips for each unlocked board unit"). This row is the other half: what
        that rate comes to right now, e.g. "Gives +80 chips (2 x 40 unlocked
        units)", so two offers can be compared without the player doing the
        arithmetic. Returns None for an item whose payoff is already a fixed
        number (a +30 chips block, a card with no measure of its own).

        The counts come from the very helpers the payoffs use (see
        _roomy_units and cards._named_card_units), so the row can never report a
        number the payoff would not pay. A scorer that pays for the TOUCHING
        MARBLE (Quick's speed, Airball's air time, Voyager's distance, Colossus'
        size, a Gilded block's chips are the game's, not the marble's) has no
        value until the marble touches it, so those get no row: there is nothing
        settled to report.
        """
        kind = getattr(item, "kind", None)
        if kind == "card":
            row = self._card_payoff_row(item.value, item)
        elif kind == "token":
            row = self._scorer_payoff_row(item.block.scorer,
                                          item.block.scorer_amount)
        elif isinstance(item, Block):
            row = self._scorer_payoff_row(item.scorer, item.scorer_amount,
                                          block=item)
        elif kind == "block":
            row = self._scorer_payoff_row(item.scorer, item.scorer_amount)
        elif kind == Component.SCORER:
            row = self._scorer_payoff_row(item.value, item.amount)
        else:
            row = None
        return ("Now", row) if row else None

    def _scorer_payoff_row(self, scorer, amount, block=None):
        """What a state-dependent scorer's rate comes to right now, or None.

        ``block`` is the block the scorer sits on, for the scorers that pay for
        WHERE they are placed (Summit, Powerline, Frontier, Cluster); a scorer
        in the shop or the inventory has no square yet, so those four say
        nothing about a number the player could still change by placing it
        elsewhere.
        """
        if scorer == Scorer.ROOMY:
            units = self._roomy_units()
            return (f"Gives +{amount * units:g} chips "
                    f"({amount:g} x {units} unlocked units)")
        if scorer == Scorer.SEED:
            per_seed = amount * (self.card_magnitude(Card.GARDEN, "multiplier")
                                 or 1)
            units = self._seed_units()
            return (f"Gives +{per_seed * units:g} mult "
                    f"({per_seed:g} x {units} Seed block{_s(units)})")
        if scorer == Scorer.GILDED:
            # Gilded's magnitude is the rate it converts chips at (user request:
            # "make 'gilded''s proportion of converting 1/6 of chips into mult
            # 0.2 instead, and make 0.2 its magnitude").
            gained = self.score_chips * amount
            return (f"Gives +{gained:g} mult ({amount:g} of "
                    f"{self.score_chips:g} chips)")
        if scorer == Scorer.UNDERTAKER:
            units = self.run_blocks_destroyed
            return (f"Gives +{amount * units:g} mult "
                    f"({amount:g} x {units} block{_s(units)} destroyed this run)")
        if scorer == Scorer.RALLY:
            # Its own touch is already counted (see _apply_block_score_effect).
            units = max(0, self.run_fresh_touches - 1)
            return (f"Gives +{amount * units:g} mult "
                    f"({amount:g} x {units} earlier fresh touches this run)")
        if block is None:
            return None
        if scorer == Scorer.EFFECTIVE:
            units = self._effective_units(block)
            return (f"Gives +{amount * units:g} xMult "
                    f"({amount:g} x {units} effect{_s(units)})")
        if scorer == Scorer.SUMMIT:
            units = self._summit_units(block)
            return (f"Gives +{amount * units:g} mult "
                    f"({amount:g} x {units} row{_s(units)} above the lowest "
                    "Start block)")
        if scorer == Scorer.POWERLINE:
            units = self._powerline_units(block)
            return (f"Gives +{amount * units:g} chips "
                    f"({amount:g} x {units} block{_s(units)} in its row)")
        if scorer == Scorer.FRONTIER:
            units = self._frontier_units(block)
            return (f"Gives +{amount * units:g} mult "
                    f"({amount:g} x {units} locked or bordered side{_s(units)})")
        if scorer == Scorer.CLUSTER:
            units = self._cluster_units(block)
            return (f"Gives +{amount * units:g} mult "
                    f"({amount:g} x {units} adjacent block{_s(units)})")
        return None

    def _card_payoff_row(self, value, card=None):
        """What a measured card pays with things as they are, or None.

        A named card pays for a MEASURE of the game — Stencil for the free card
        slots, Cozy for the board units still locked — so its description can
        only state the rate. This reads the same measure the payoff does (see
        cards._named_card_units) and turns it into the same payoff the card
        would pay (components.magnitude_payoff), with the measure itself in
        brackets, so the number can be checked against the board.

        ``card`` is the item being described: its ratio is the card's own
        magnitude now (user request: "randomize the magnitudes of all items
        using the same distribution as is already implemented"), so the row
        reads the number THIS copy pays with, not the catalogue's.
        """
        meta = Card.NAMED.get(value)
        if meta is None:
            return None
        phase, scorer, ratio, measure = meta
        if card is not None:
            ratio = components.item_magnitude(card, "ratio") or ratio
        # "start" is a card with no measure at all (it simply fires, for a
        # fixed payoff the description already gives) and "fragile_breaks" is a
        # rate the card pays per break, not a total. Both read the same on every
        # reading, so neither needs a "now" number.
        if measure in ("start", "fragile_breaks"):
            return None
        units = cards._named_card_units(self, measure)
        payoff = components.magnitude_payoff(scorer, ratio, units)
        when = ("at the start of the run" if phase == "start"
                else "at the end of the run")
        return (f"Pays {components.payoff_text(*payoff)} {when} "
                f"({self._measure_now_text(measure, units)})")

    def _measure_now_text(self, measure, units):
        """How a card's measure reads right now, e.g. "4 free card slots".

        One line per measure (see cards._named_card_units for what each one
        counts); the count is what the card's payoff is multiplied by.
        """
        if measure == "black_hole":
            return f"{units:.1f}s pulled by a black hole this run"
        if measure == "air_time":
            return f"{units:.1f}s airborne this run"
        if measure == "fullest_column":
            return f"{units:g} blocks in the fullest column"
        if measure == "cash_held":
            return f"${units:g} held"
        if measure == "slippery":
            return f"{units:g} slippery block{'' if units == 1 else 's'} owned"
        if measure == "random":
            return f"{units:.2f} units rolled for this run"
        if measure == "few_blocks":
            blocks = len(self.board_blocks())
            return (f"{blocks} blocks on the board (5 or fewer)" if units
                    else f"{blocks} blocks on the board (more than 5)")
        if measure == "cozy":
            unlocked = len(self.unlocked_cells)
            return (f"{unlocked} unlocked units (10 or fewer)" if units
                    else f"{unlocked} unlocked units (more than 10)")
        if measure == "painting":
            return f"${units:g} of board sell value"
        if measure == "synthesizer":
            return f"{units:g} card{'' if units == 1 else 's'} held"
        if measure == "island":
            plural = "" if units == 1 else "s"
            return f"{units:g} group{plural} of unlocked units"
        if measure == "pipe_streak":
            return (f"{units:g} pipe streak{'' if units == 1 else 's'} "
                    f"completed this run")
        if measure == "inside_time":
            return (f"{getattr(self, 'inside_block_time', 0.0):.1f}s inside "
                    f"blocks + {getattr(self, 'inside_locked_time', 0.0):.1f}s "
                    f"inside locked units")
        if measure == "card_sell_total":
            return f"${units:g} of card sell value"
        if measure == "stencil_slots":
            # The 5-slot area Stencil counts (see cards.stencil_units): the
            # player's own card area is unlimited, so the line says which area
            # the number is out of.
            return (f"{units:g} of {cards.MAX_CARDS} card slots free")
        if measure == "plain_rects":
            return (f"{units:g} plain Rect block"
                    f"{'' if units == 1 else 's'} on the board")
        if measure == "inside_locked_no_phase":
            return f"{units:.1f}s inside locked units this run"
        return f"{units:g} units"

    def _item_comment(self, item):
        """The item's COMMENT — the flavour line its catalogue carries — or "".

        User request: "in an item's info box, put its comment italicized in
        quotes directly under its name", and then "I mean move it there, so
        delete the instance of where it currently is". Every catalogue that has
        one keeps it in its own table (see Card / Action / Tool / Structure /
        Passive .comment), so the box reads it from there and draws it under the
        name (see ui.draw_item_info) instead of ending the rows with it — the
        rows a card, an action or a structure used to carry are gone.

        A BLOCK has no words of its own (it is built from parts), and a token
        keeps a block, so neither has anything to quote.
        """
        value = getattr(item, "value", None)
        if value is None or isinstance(item, Block):
            return ""
        kind = getattr(item, "kind", None)
        if kind == "card":
            return Card.comment(value)
        if kind == "action":
            return Action.comment(value)
        if kind == "tool":
            return Tool.comment(value)
        if kind == "structure":
            return Structure.comment(value)
        if kind == "passive":
            return Passive.comment(value)
        return ""

    def _describe_item(self, item):
        """The sidebar rows for an item, plus its ABILITY (see components.Ability).

        Everything an item can be USED for comes from the one ability table, so
        an item that gains a capability gains its sidebar row with it: the usage
        line below ("Press S to ...") is generated, never written by hand, which
        is what keeps the row and the handler saying the same thing.

        The item's TIER is not a row: it is the tag beside the card face (see
        ui.draw_rarity_tag), and neither are the numbers of the use — the info
        box's corner boxes carry those.
        """
        rows = list(self._describe_item_parts(item))
        # WHEN it fires and WHAT it does, in one pair at the top of the box (user
        # request: "organize an item's functionality by when it triggers ... in
        # each item's info box, format them in the following way: ([trigger] ->
        # [effect]). for example, flashlight would be (use -> reveal). concrete
        # would be (start -> +30 chips)."). It leads the rows, right under the
        # item's own name, because that pair IS the item's functionality: every
        # row below it details one half of it (see components.Trigger).
        pair = Trigger.line(item)
        if pair is not None:
            rows.insert(min(1, len(rows)), (TRIGGER_ROW_LABEL, pair))
        # What FAMILY it belongs to, and what that family is for (see Group):
        # every item says which group it is in, right after its own text. The
        # info box lifts this row out and draws it as a highlighted box under the
        # item's name (see ui.draw_group_badge), with the family's meaning shown
        # when that box is hovered (user request: "only show the description of
        # the item's group on hover").
        group_row = self._group_row(item)
        if group_row is not None:
            rows.append(group_row)
        # What has been DONE to it (see components.Modifier): a golem's tier, a
        # vodka's forgotten stacks, a spark's temporary, an action's v2, a
        # token's runs. One row per modifier, from the one table, so an item
        # with no modifiers has no row at all. EXHAUST is the one exception: the
        # card's own KEYWORD row already says "exhaust 2" and dwindles as the
        # uses are spent (see Keyword.tokens / exhaust_left), so a second row
        # would only spell the same number out twice — and call it "stacks".
        for modifier, stacks in Modifier.of(item):
            if modifier == Modifier.EXHAUST:
                continue
            if modifier in Modifier.VERB_MODIFIERS.values():
                # A learned verb is a KEYWORD, not a status: the card's own row
                # of words already prints it (see Keyword.of / Action.
                # MULTICARD), so a "Modifier - Break" row would say the same
                # thing twice.
                continue
            text = Modifier.description(modifier)
            if stacks not in (1, Modifier.PERMANENT):
                text = f"{text} ({stacks} stacks)"
            rows.append((f"Modifier - {Modifier.name(modifier).capitalize()}",
                         text))
        ability = Ability.of(item)
        if ability is not None and not getattr(item, "is_enemy", False):
            # WHAT PRESSING S DOES, and nothing else: the number of targets and
            # the energy it costs are the info box's own corner boxes, and what
            # the use spends of the ITEM is the item's keyword (see
            # components.Ability.USAGE). User request: "remove redundant parts of
            # the info pop-up about the item's energy or targets".
            rows.append((f"Ability - {Ability.name(ability)}",
                         f"{Ability.usage(ability)}."))
        return rows

    def _group_row(self, item):
        """The description row that names an item's GROUP, or None.

        User request: "sort all items into groups, and show it in their
        description what group they are in" — and then "show an item's group in
        a highlighted box directly under the item's name". The row is written
        here, once, so the info box can draw it as that box (see
        ui.draw_item_info) without writing the group's name or meaning a second
        time (see components.Group).
        """
        group = Group.of(item)
        if group is None:
            return None
        return (f"Group - {Group.name(group)}", Group.description(group))

    def _describe_item_rows(self, item):
        """(the group row, the item's other description rows), for the info box.

        The group is drawn as a highlighted box under the item's name, so the
        box asks for the two halves separately: what goes in the box, and what
        goes below it. A pack's option cells want the second half only, so a
        group's line never stands in for an option's own text.
        """
        group_row = self._group_row(item)
        return (group_row,
                [row for row in self._describe_item(item) if row != group_row])

    def _height_row(self, block):
        """The row stating a block's HEIGHT bonus, or None when it has none.

        User request: "If a block is located 'n' units above the start block,
        where n can be negative, multiply all of its magnitudes ... by (1 + n/
        HEIGHT_MAGNITUDE_MULTIPLIER)". A block level with the START block pays
        exactly what its parts say and gets no row; the ones above and below it
        state how many rows away they are and what that makes their magnitudes
        worth (see Game.height_factor), so a marble's board reads as a map rather
        than a puzzle.
        """
        rows = self.height_reference_row()
        if rows is None:
            return None
        steps = rows - int(getattr(block, "y", 0))
        if not steps:
            return None
        factor = self.height_factor(block)
        if round(factor, 4) == 1.0:
            return None
        where = (f"{abs(steps)} row{'s' if abs(steps) != 1 else ''} "
                 f"{'above' if steps > 0 else 'below'} the Start")
        return ("Height", f"x{self._particle_amount_text(factor)} — {where}")

    def _resonance_row(self, block):
        """The row saying what the block's own effects do to its scorer, or None.

        User request: "make effects scale the scorers of the block they are on
        based on their magnitude" (Rule 1). Two blocks with the same scorer can
        pay differently now, so the box says which is which: a block whose
        scalable effects all rolled at their average pays exactly what its Scorer
        row says and gets no row at all, while a block built on strong (or weak)
        parts states the multiplier its payoff is taking and what that comes to
        (see Game._effect_resonance / _resonant_amount).

        Only a scorer whose payoff IS its magnitude can resonate (see
        Scorer.RESONANT): a Parts block still banks one component and a Fresh
        block still deals one card, however strong its effects are.
        """
        if not isinstance(block, Block) or block.scorer not in Scorer.RESONANT:
            return None
        factor = self._effect_resonance(block)
        if round(factor, 2) == 1.0:
            return None
        return ("Resonance",
                (f"x{self._particle_amount_text(factor)} — its own effects scale "
                 f"the payoff "
                 f"({self._particle_amount_text(block.scorer_amount)} -> "
                 f"{self._particle_amount_text(block.scorer_amount * factor)})"))

    def _action_upgrade_row(self, item):
        """What the action's v2 would do, or None when there is nothing to buy.

        User request: "if an action has a v2 upgrade, say what that upgraded
        version does in its info pop-up." A v1 card says what IT does, and this
        row says what the cash would add to it — the full v2 sentence, at the
        magnitude the upgrade would leave (see Action.upgrade_text). An action
        already at v2 needs no row (its own line IS the v2 text now), and one
        with no upgrade at all (see Action.can_upgrade) has nothing to state.
        """
        if getattr(item, "version", 1) >= 2:
            return None
        text = Action.upgrade_text(item.value, getattr(item, "amount", 0))
        if text is None:
            return None
        return ("Upgrade", f"v2: {text}")

    def _describe_item_parts(self, item):
        """Return [(label, description)] rows shown in the sidebar.

        Blocks break down into their shape, effect, and scorer so the player
        sees each part's behavior independently; components describe themselves.
        Each label names the part, e.g. "Shape - Slope", followed by the
        description.
        """
        if item is CASH_BREAKDOWN:
            return self._cash_breakdown_rows()
        if item is ENERGY_READOUT:
            return self._energy_rows()
        # The row a state-dependent item needs is the same wherever the item is
        # shown (a placed block, one in hand, a shop component, a card), so it
        # is read once here (see _live_payoff_row).
        live = self._live_payoff_row(item)
        if getattr(item, "is_enemy", False):
            # An enemy is the level's, not the player's: it reads out what it is,
            # the SCORER that makes it an enemy (user request: "make enemies a
            # scorer" — the rule a player cannot take off a hard one lives
            # there), how it behaves and how much fight it has left.
            rule = Scorer.ENEMY_RULES.get(item.scorer, "")
            return [
                (f"Enemy - {item.name}", item.description),
                ("Scorer", f"{Scorer.name(item.scorer)} — {rule}"
                           if rule else Scorer.name(item.scorer)),
                ("Health", f"{_hit_points(item.hp)} of "
                           f"{_hit_points(item.max_hp)} left"),
                ("Damage", "The marble that touches it deals its chips x mult "
                           "as damage, and both are then halved"),
            ]
        if getattr(item, "kind", None) == "pack":
            pack_type = getattr(item, "pack_type", None)
            if isinstance(pack_type, str):
                # A BALL or MARBLE pack is not one of the shelf's packs (see
                # items.OfferPack), so it says what its own options are: a choice
                # of rarities, or the marbles of one tier. Both carry the ball
                # pack ladder's size (user request: "the higher the ball pack
                # size, the more options it has, from 3-5"), so the row says what
                # the size buys and what one paid step up costs.
                count = len(item.options)
                keep = self.pack_keep(item)
                keeps = "keep 1" if keep == 1 else f"keep {keep}"
                upgrade = None
                try:
                    upgrade = self.pack_upgrade_cost(item)
                except AttributeError:      # a bare game has no shop to price it
                    upgrade = None
                if pack_type == "ball":
                    rows = [
                        ("Pack - Ball pack",
                         "A choice of one marble pack per rarity, from Common up "
                         "to Legendary. Press S to open it and keep one."),
                        ("Deals", f"{count} options, keep 1"),
                    ]
                else:
                    copies = (marble_pack_copies(item.rarity)
                              if item.rarity is not None else 1)
                    # An endless save's packs hand over half as many marbles (see
                    # Game.marble_pack_grant), so the row states what a pick there
                    # really gives.
                    copies = self.marble_pack_grant(copies)
                    plural = "" if copies == 1 else "s"
                    rows = [
                        (f"Pack - {item.name}",
                         f"A choice of marbles from the "
                         f"{Rarity.name(item.rarity)} tier. Press S to open it."),
                        ("Deals", f"{count} options, {keeps}"),
                        ("Copies", (f"{copies} marble{plural} of the type you "
                                    f"pick, into the top bar's tray")),
                    ]
                rows.append(
                    ("Size", (f"{item.size} of {BALL_PACK_MAX_SIZE} — "
                              + (f"${upgrade} to make it bigger (select it and "
                                 "click the bar's UPGRADE tile)"
                                 if upgrade else "its top size"))))
                if pack_type == "ball":
                    rows.append(
                        ("Note", "The marble pack it hands over goes onto the "
                                 "board — open that one to pick a marble"))
                return rows
            # A pack describes itself by what it holds and by its size's rule:
            # how many options it deals out and how many of them are kept.
            return [
                (f"Pack - {Pack.name(item.pack_type)}",
                 Pack.description(item.pack_type)),
                (f"Size - {Pack.size_name(item.size)}",
                 (f"{Pack.options(item.size)} options, "
                  f"{Pack.size_description(item.size)}")),
                ("Kept", f"{item.kept} of {self.pack_keep(item)} kept so far"),
            ]
        if getattr(item, "kind", None) == "marble":
            # A marble is what a marble pack hands over: what it rolls like, the
            # tier whose pack deals it, and what a roll costs the player.
            rarity = marble_rarity(item.value)
            return [
                (f"Marble - {MarbleType.name(item.value)}",
                 MarbleType.description(item.value)),
                ("Tier", f"{Rarity.name(rarity)} — from a "
                         f"{marble_pack_name(rarity)}"),
                # What one PICK hands over, which is half the tier's figure in an
                # endless save (see Game.marble_pack_grant).
                ("Copies", f"{self.marble_pack_grant(item.amount)} per pick"),
                ("Roll", "Keep it and it joins the column: press T rolls the bottom marble, spending it"),
            ]
        if getattr(item, "kind", None) == "resource":
            # A resource option is POINTS rather than a component, so it says
            # what the scorer banks and what the option is worth: the factor
            # times that, at the magnitude the option rolled.
            plural = "" if item.points == 1 else "s"
            return [
                (f"Resource - {Scorer.name(item.scorer)}",
                 scorer_description(item.scorer, item.amount, item=item)),
                ("Option", (f"Banks {points_text(item.points)} "
                            f"{resource_point_label(item.scorer)} point{plural} "
                            f"at once")),
            ]
        if getattr(item, "kind", None) == "structure":
            # A structure says what opens it and what comes out: the card is
            # the player's clue to which of the four they need. Every card that
            # can open one is listed — the tools by the verb each carries, and
            # the actions whose tables say they open structures (Dynamite,
            # Stormcloud) — so the row can never leave out a way in.
            openers = []
            strikes = Structure.marble_strikes(item.value)
            if strikes:
                # A door the marble opens is not the build phase's to open, so
                # it names the marble before any tool (see Structure.MARBLE_OPENS).
                openers.append(f"the marble ({strikes} strikes in one roll)")
            openers += [f"{Tool.name(Tool.for_verb(verb))} ({Verb.name(verb)})"
                        for verb in Structure.verbs(item.value)]
            for value in Action.OPENS:
                if any(Structure.result(item.value, verb) is not None
                       for verb in Action.opens_with(value)):
                    openers.append(Action.name(value))
            # A card that has LEARNED a verb is a way in too — but only the way
            # it learned, so the row names the card the player is holding and
            # the verbs it actually has (see Game._action_multicard).
            for card in self.actions:
                learned = [Verb.name(verb) for verb in Modifier.verbs(card)
                           if Structure.result(item.value, verb) is not None]
                if learned:
                    openers.append(f"{card.name} ({', '.join(learned)})")
            cost = self._structure_cost(item.value)
            if strikes:
                how = (f"Free — roll a marble into it {strikes} times on one "
                       f"roll; nothing else opens it")
            elif cost:
                how = (f"Free to find, but the opening asks for ${cost} (and the "
                       f"opening card's energy) — aim a card that opens "
                       f"structures at it and press S")
            elif Structure.takes_an_item(item.value):
                how = ("Free — select one of your own items beside it as well, "
                       "then aim a card that opens structures at it and press S")
            else:
                how = ("Free — aim a card that opens structures at it and "
                       "press S; the opening costs that card's energy")
            rows = [(f"Structure - {Structure.name(item.value)}",
                     Structure.description(item.value)),
                    ("Opened by", ", ".join(openers) or "nothing"),
                    ("Cost", how)]
            # A structure is the player's own deck item while its level lasts, so
            # its box wears its words like every other item's: "persistent" and
            # "temporary" (user request: "structures are persistent, so show that
            # in their info pop-up"; see Keyword.of / _keyword_rows).
            rows += self._keyword_rows(item)
            if self.owns_item(item):
                # It is sold like anything else the player owns (user request:
                # "The player should be able to discard structures, destroy
                # structures, and sell structures"): half of what opening it
                # would have paid (see Game._sell_price / Structure.worth).
                rows.append(("Sells for",
                             f"${self._sell_price(item)} — press B"))
            if strikes:
                rows.append(("Strikes",
                             f"{int(getattr(item, 'strikes', 0))} of {strikes} "
                             f"on this roll"))
            return rows
        if getattr(item, "kind", None) == "tool":
            # Every item in the Cards family reads as a CARD here (user request:
            # "make all cards homogenous, and treat them the same way"): what
            # tells a tool from a whole card is its KEYWORDS and its ability, not
            # a label, so the row is the same shape for all three kinds.
            rows = [(f"Card - {Tool.name(item.value)}",
                     Tool.description(item.value))]
            rows += self._keyword_rows(item)
            # What a use COSTS is the info box's energy box now (see
            # ui.info_badges), so this row only says what the bar has left —
            # the redundant half was what the box already showed a thumb's width
            # from it (user request: "remove redundant parts of the info pop-up
            # about the item's energy or targets"). The bar belongs to the ROLL
            # (see Game._refill_energy), and it can read past the player's max.
            rows.append(("Energy", f"{self.energy} left this roll"))
            if Tool.draws(item.value):
                rows.append(("Draw",
                             f"{Tool.draws(item.value):g} item"
                             f"{'' if Tool.draws(item.value) == 1 else 's'}"
                             f" after it is used"))
            if getattr(item, "amount", 0):
                # A tool that SHAPES its reward states the number it holds, and
                # what that number means for this tool (a chisel's pack sizes, a
                # gilding cloth's tiers), so a golem-doubled one reads 2.
                rows.append(("Magnitude",
                             f"{self._particle_amount_text(item.amount)} "
                             f"{Tool.amount_label(item.value)}"))
                # ...and the calculation behind that number (see _magnitude_rows).
                rows += self._magnitude_rows(item)
            if Tool.sweeps(item.value):
                rows.append(("Sweep", "Opens every structure next to the one "
                                      "it is used on"))
            return rows
        if getattr(item, "kind", None) == "passive":
            # An UNPLAYABLE item: it is never used, it pays at the start of the
            # run, and that is the whole of it (user request: the Concrete). It
            # describes the magnitude it actually carries, so a combined one
            # reads out the chips it really adds.
            return ([(f"Item - {Passive.name(item.value)}",
                      Passive.description(item.value, item.amount))]
                    + self._magnitude_rows(item)
                    + self._keyword_rows(item))
        if getattr(item, "kind", None) == "token":
            # A token is a whole kept block, so it describes itself the way that
            # block did on the board (shape, effects, scorer), plus when it
            # fires. The trigger count is not reported: a token fires once per
            # run whatever the block's own limit was.
            block = item.block
            runs = ("every run, permanently" if item.runs_left is None
                    else f"{item.runs_left} more run(s)")
            timing = ("at the end of each run, when the run's xMult lands"
                      if item.fires_at_end else "at the start of each run")
            label = f"Token - {Shape.name(block.shape)} {Scorer.name(block.scorer)}"
            rows = [(label,
                     (f"A kept block: it fires {timing}, exactly as if a marble "
                      f"collided with it ({runs})."))]
            rows.append((f"Shape - {Shape.name(block.shape)}",
                         shape_description(block.shape)))
            for e in block.effects:
                rows.append((f"Effect - {Effect.name(e)}",
                             effect_description(e, block.effect_magnitude(e))))
            rows.append((f"Scorer - {Scorer.name(block.scorer)}",
                         scorer_description(block.scorer, block.scorer_amount,
                                            item=block)))
            # ...and the calculation behind the numbers it keeps (see
            # _magnitude_rows).
            rows += self._magnitude_rows(block)
            if live:
                rows.append(live)
            resonance = self._resonance_row(block)
            if resonance is not None:
                rows.append(resonance)
            return rows
        if isinstance(item, Block):
            rows = [(f"Shape - {Shape.name(item.shape)}", shape_description(item.shape))]
            for e in item.effects:
                rows.append((f"Effect - {Effect.name(e)}",
                             effect_description(e, item.effect_magnitude(e))))
            rows.append((f"Scorer - {Scorer.name(item.scorer)}",
                         scorer_description(item.scorer, item.scorer_amount,
                                            item=item)))
            # ...and HOW its scorer (and each of its effects) got the numbers it
            # is holding: the roll, then every modifier since (user request: "in
            # any item's info pop-up, show each stage of calculation for an
            # item's magnitude" — see _magnitude_rows).
            rows += self._magnitude_rows(item)
            # A block higher on the board than the START block pays more, and a
            # lower one pays less (see Game.height_factor). The row states the
            # factor it is actually being paid at, so the number beside it can be
            # read against what the block would be worth level with the Start.
            height = self._height_row(item)
            if height is not None:
                rows.append(height)
            # A block has no words of its own — but a BUFF can teach it a verb,
            # and then its box says which door it opens (see Keyword.of and
            # Ability.of, which give it the use to match).
            rows += self._keyword_rows(item)
            if live:
                rows.append(live)
            resonance = self._resonance_row(item)
            if resonance is not None:
                rows.append(resonance)
            rows += self._pair_description_rows(item)
            # ...and, for a block that DESTROYS the item beside it (Wasteful),
            # what that destruction pays (see _destroy_rows).
            rows += self._destroy_rows(item)
            if item.scorer in (Scorer.CHIPS_ADD, Scorer.MULT_ADD, Scorer.MULT_MUL,
                               Scorer.QUICK, Scorer.CASH, Scorer.SHARP,
                               Scorer.PARTS, Scorer.SHREDS, Scorer.RUBBLE,
                               Scorer.RANDOM, Scorer.EFFECTIVE, Scorer.FRESH,
                               Scorer.PICKY, Scorer.VOYAGER, Scorer.SATANIC,
                               Scorer.SUMMIT, Scorer.AIRBALL):
                limit = self._trigger_limit(item)
                if limit == 1:
                    rows.append(("Trigger", f"Scores once per run ({item.triggers_left} left)"))
                else:
                    rows.append(("Trigger", f"Scores {limit} times per run ({item.triggers_left} left)"))
            return rows
        if getattr(item, "kind", None) == "block":
            rows = [(f"Shape - {Shape.name(item.shape)}", shape_description(item.shape))]
            for e in item.effects:
                rows.append((f"Effect - {Effect.name(e)}",
                             effect_description(e, item.effect_magnitude(e))))
            rows.append((f"Scorer - {Scorer.name(item.scorer)}",
                         scorer_description(item.scorer, item.scorer_amount,
                                            item=item)))
            # ...and HOW its scorer (and each of its effects) got the numbers it
            # is holding: the roll, then every modifier since (user request: "in
            # any item's info pop-up, show each stage of calculation for an
            # item's magnitude" — see _magnitude_rows).
            rows += self._magnitude_rows(item)
            # ...and the words a BUFF gave it: a block has none of its own, so a
            # taught verb is the only thing that can appear here (see Keyword.of).
            rows += self._keyword_rows(item)
            if live:
                rows.append(live)
            resonance = self._resonance_row(item)
            if resonance is not None:
                rows.append(resonance)
            rows += self._pair_description_rows(item)
            # ...and, for a block that DESTROYS the item beside it (Wasteful),
            # what that destruction pays (see _destroy_rows).
            rows += self._destroy_rows(item)
            if item.scorer in (Scorer.CHIPS_ADD, Scorer.MULT_ADD, Scorer.MULT_MUL,
                               Scorer.QUICK, Scorer.CASH, Scorer.SHARP,
                               Scorer.PARTS, Scorer.SHREDS, Scorer.RUBBLE,
                               Scorer.RANDOM, Scorer.EFFECTIVE, Scorer.FRESH,
                               Scorer.PICKY, Scorer.VOYAGER, Scorer.SATANIC,
                               Scorer.SUMMIT, Scorer.AIRBALL):
                limit = self._trigger_limit(item)
                if limit == 1:
                    rows.append(("Trigger", "Scores once per run"))
                else:
                    rows.append(("Trigger", f"Scores {limit} times per run"))
            return rows
        if getattr(item, "kind", None) == "card":
            # A whole card is a CARD like an action or a tool: its own line says
            # what it pays, its keywords say it is unplayable, and the pair at
            # the top of the box says when it pays (start/end/break/always: see
            # components.Trigger, which folded the old Timing row into that
            # pair) — so nothing it does is left to the word "card" to imply.
            rows = [(f"Card - {Card.name(item.value)}",
                     card_description(item.value, getattr(item, "amount", 0),
                                      magnitudes=item_magnitude_values(item)))]
            rows += self._magnitude_rows(item)
            rows += self._keyword_rows(item)
            if live:
                rows.append(live)
            return rows
        if getattr(item, "kind", None) == "action":
            version = getattr(item, "version", 1)
            # The version row is the whole point of an action's info box: v1
            # still has the upgrade to buy, while a v2 (whether the player paid
            # for it or the shop rolled it already upgraded — see
            # random_action_version) has nothing left to spend on it. An action
            # with NO upgrade has only ever had one version, so it says nothing
            # about versions at all (user request: "only show the 'v1' UI on a
            # card if that card can be upgraded").
            if not Action.can_upgrade(item.value):
                version_text = None
            elif version >= 2:
                version_text = "v2 — fully upgraded (the strongest version)"
            else:
                version_text = ("v1 — upgrade to v2 for "
                                f"${self._action_upgrade_cost(item)}")
            # An action is a CARD too (user request: "make all cards homogenous"):
            # its own line says what it does, and its keywords say what using it
            # costs it — "consume" when the card is FREE, nothing at all when it
            # charges energy, and "reusable" when it carries that modifier (see
            # Action.states_fate / Keyword.of). The line is the version the
            # player HOLDS, so the "(v2: ...)" tail the catalogue carries is
            # dropped here: what the upgrade does gets its own row below (see
            # _action_upgrade_row).
            rows = [(f"Card - {Action.name(item.value)}",
                     _without_version_clause(
                         Action.description(item.value, version,
                                            getattr(item, "amount", 0)),
                         keep_period=True))]
            rows += self._keyword_rows(item)
            if version_text is not None:
                rows.append(("Version", version_text))
            upgrade = self._action_upgrade_row(item)
            if upgrade is not None:
                rows.append(upgrade)
            if getattr(item, "amount", 0) and Action.states_magnitude(item.value,
                                                                       version):
                # An action that carries a magnitude states the number it is
                # holding, so a Lantern a golem doubled reads out the draws it
                # really gives (see MAGNITUDES.ACTIONS). A v2 whose own wording
                # replaces the number with a rule (the Stormcloud that destroys
                # nothing — see Action.states_magnitude) has none to read out.
                rows.append(("Magnitude",
                             f"{self._particle_amount_text(item.amount)} a use"))
            rows += self._magnitude_rows(item)
            # An action that DESTROYS an item (Toad juice, a v1 Stormcloud) says
            # what that pays: the destroyed item leaves a pack behind (see
            # _destroy_rows).
            rows += self._destroy_rows(item)
            return rows
        if getattr(item, "kind", None) == "modifier":
            # A GRAFT (user request: "add 'modifier packs'"): what the modifier
            # DOES to the item it lands on, what it will land on at all (see
            # Modifier.APPLIES_TO), and how many stacks this one pours. Its
            # ability row below says how it is used, like every other item's.
            stacks = max(1, int(getattr(item, "amount", 1) or 1))
            rows = [(f"Modifier - {Modifier.title(item.value)}",
                     Modifier.description(item.value)),
                    ("Applies to", Modifier.applies_to_text(item.value)),
                    ("Graft", (f"{Modifier.graft_text(item.value, stacks)}"
                               + ("" if stacks == 1 else
                                  f", {stacks} stacks at once")))]
            if item.value in Modifier.PACKABLE:
                rows.append(
                    ("Rarity", (f"{Rarity.name(Modifier.rarity(item.value))} — "
                                "from a Modifier Pack")))
            return rows
        if item.kind == Component.SHAPE:
            return [(f"Shape - {Shape.name(item.value)}", shape_description(item.value))]
        if item.kind == Component.EFFECT:
            return ([(f"Effect - {Effect.name(item.value)}",
                      effect_description(item.value, item.effect_magnitude))]
                    + self._magnitude_rows(item))
        if item.kind == Component.SCORER:
            rows = [(f"Scorer - {Scorer.name(item.value)}",
                     scorer_description(item.value, item.amount,
                                        item=item))]
            # ...and the numbers the scorer rolls with of its own (see
            # Scorer.MAGNITUDES) once they have been rolled or raised: a Lucky
            # piece's two chances and two rewards are the piece's own magnitudes,
            # and its own line only ever states the catalogue's (user request:
            # "randomize the magnitudes of all items using the same distribution
            # as is already implemented").
            rows += self._magnitude_rows(item)
            if live:
                rows.append(live)
            return rows
        # COMMENTED OUT with the conditions: the sidebar row for a condition
        # component (its name and its trigger prose).
        #
        # if item.kind == Component.CONDITION:
        #     return [(f"Condition - {Condition.name(item.value)}",
        #              condition_description(item.value))]
        return []

    def _magnitude_rows(self, item):
        """The numbers an item carries, and HOW each one got to where it is.

        User request: "in any item's info pop-up, show each stage of calculation
        for an item's magnitude: [base], +[rolled magnitude], *[modifiers ex
        golden/diamond, negative, strength, etc.] so that the process for how
        that item got the magnitude it has is perfectly clear."

        Every slot the item declares is read through
        components.magnitude_calculation, which writes the chain itself:

            Mult  20 +1.2 rolled x2 golden x-6 negative = -265.44

        — the catalogue base it was built from, the roll's own deviation, every
        modifier that has since touched it, and the number it holds now. A slot
        the item has been CHANGED without a recorded stage (a test's own
        ``set_magnitude``, an older save) still states its value and deviation,
        so a magnified item can never describe itself as the plain one (user
        request: "Give all cards and scorers a magnitude ... Make the 'strength'
        and 'cleansing' cards affect these magnitudes"), and a slot nothing at
        all has happened to — no stage, still on its base — needs no row: the
        item's own line already says it.

        An item with ONE magnitude says its chain alone (no slot name, the row
        above already names the number); one with several prefixes each chain
        with the slot it is for.
        """
        slots = item_magnitude_slots(item)
        named = len(slots) > 1
        parts = []
        for slot in slots:
            if (not magnitude_base(item, slot)
                    and not item_magnitude(item, slot.key)):
                # A slot that is nothing and stays nothing (a Lucky block's
                # zero scorer amount) has no calculation worth reading out.
                continue
            calculation = magnitude_calculation(item, slot)
            if calculation is not None:
                prefix = f"{slot.label} " if named else ""
                parts.append(f"{prefix}{calculation}")
                continue
            value = item_magnitude(item, slot.key)
            if value == slot.base:
                continue
            if slot.key == "ratio":
                parts.append(self._ratio_payoff_text(item, slot, value))
                continue
            parts.append(f"{slot.label} {slot.text(value)}{slot.deviation(value)}")
        return [("Magnitudes", " | ".join(parts))] if parts else []

    def _ratio_payoff_text(self, item, slot, value):
        """A measured card's ratio stated as the PAYOFF it now buys.

        A player reads a Joker as "+4 mult", not as a ratio of 1.0, so a
        magnified one says "+6 mult (+2)" here — the same number its underlined
        line and its particle would state (see ui._is_magnitude_word, which
        underlines exactly these words).
        """
        meta = Card.NAMED.get(getattr(item, "value", None))
        if meta is None:
            return f"{slot.label} {slot.text(value)}{slot.deviation(value)}"
        scorer = meta[1]
        paid = components.magnitude_payoff(scorer, value, 1)
        return components.payoff_text(*paid)

    def _keyword_rows(self, item):
        """An item's KEYWORDS, as the one row of words the info box shows.

        User request: "make sure everything a card does is shown in its info
        box, using keywords or other explanatory mechanisms." The words
        themselves go on one row (see components.Keyword), and each word's RULE
        is shown when the player hovers that word in the info box — the row of
        chips explains itself one word at a time instead of spelling every rule
        out under it (user request: "instead of including the entire description
        of each keyword for an item, show the description of a keyword when the
        player hovers over that keyword in the item's info pop-up").

        The words are read from the ITEM, not from its kind: a free action and a
        free tool say "consume", and an item carrying the Reusable modifier says
        "reusable" instead (see components.Keyword.of). An item with no words at
        all — a paid card, a block — simply has no row, because the box only ever
        lists what the tile itself claims.
        """
        rows = []
        words = Keyword.line(item)
        if words:
            rows.append((KEYWORD_ROW_LABEL, words))
        return rows

    def _pair_description_rows(self, item):
        """Sidebar rows explaining a block's pairing (key/lock pairs).

        A Key/Lock block's number is its whole point — the two halves only work
        together — so the sidebar names the pair and how it opens.
        """
        number = getattr(item, "key_number", 0)
        if not number or paired_shape(block_shape(item)) is None:
            return []
        return [("Pair", (f"Key/Lock pair #{number} — the Lock is a solid door until "
                          "a marble passes through its Key. Locks close again at the "
                          "start of each run."))]

    def _destroy_rows(self, item):
        """The row an item that DESTROYS another item wears in its info box.

        User request: "for all items that can destroy other items, add this to
        their info pop-ups." Destroying is neither selling (which pays cash, see
        Game._sell_selected_item) nor being spent, so the box has to say what it
        does pay: what it destroys leaves a random pack behind (see
        Game._pack_from_destruction), seated around the START block like
        everything else the player gains. The items that answer are the tables'
        (see components.destroys_other_items), not this file's, so a tile cannot
        promise a pack the game would not hand over.
        """
        if not destroys_other_items(item):
            return []
        return [("Destroying", ("a destroyed item leaves a random pack, centred "
                                "on the Start block"))]

    def _cash_breakdown_rows(self):
        """Sidebar rows for the shop's "Last run cash gained" readout.

        Every dollar a run pays is listed with where it came from: the flat
        base payment, interest on the cash held at the end of the run, the
        bonus for beating the required score, Cash cards, and the Cash/Lucky
        scorers (which pay out as they trigger rather than at the end).
        """
        rows = self.last_run_cash_breakdown
        if not rows:
            return [("Last run", ("No run has been finished yet — finish a "
                                  "run to see where its cash "
                                  "came from."))]
        # A Debt block cancels the interest, so the readout says so.
        interest_note = " (cancelled by a Debt block)" if rows.get("debt") else ""
        return [
            ("Base cash", (f"${rows.get('base', 0)} — the flat payment for "
                           "finishing a run")),
            ("Interest", (f"${rows.get('interest', 0)} — $1 for every $10 you "
                          f"held at the end of the run{interest_note}")),
            ("Beat the required score", (f"${rows.get('score', 0)} — scaled by "
                                         "how far past the target the run's "
                                         "score went")),
            ("Cash cards", (f"${rows.get('cards', 0)} — from Cash-scorer cards "
                            "(paid out with this award)")),
            ("Cash/Lucky scorers", (f"${rows.get('scorers', 0)} — from Cash "
                                    "blocks and Lucky rolls (paid out as they "
                                    "trigger, and undone by a roll reset)")),
            ("Essence", (f"${rows.get('essence', 0)} — the flat "
                          f"${ESSENCE_RUN_CASH} the Essence card pays at the "
                          "end of every run")),
            ("+Cash buffs", (f"${rows.get('buff', 0)} — what the items carrying "
                             "a +Cash buff paid at the end of the run")),
            ("Total", f"${self.last_run_cash_gained} earned on the last run"),
        ]

    def _energy_rows(self):
        """Sidebar rows for the top bar's ENERGY stat box (see ui.draw_stat_boxes).

        Energy is the budget for every card that asks for it — the four
        tools the player starts with, the one-shot tools, and the actions whose
        table names an energy cost (`Action.ENERGY`) — so the readout says what
        it is for, what it stands at right now, and that it is set back to the
        player's max whenever a roll or a level changes (user request: "When the
        roll or level changes, set the player's current energy to its 'max
        energy', which starts at 3 in the game. The player can have a higher
        current energy than their max energy.").
        """
        spenders = ", ".join(
            f"{Action.name(value)} ({Action.energy(value)} energy)"
            for value in Action.ORDER
            if Action.energy(value))
        return [
            ("Energy", (f"{self.energy} of {self.max_energy} left this roll.")),
            ("Spent by", ("Using a card that asks for it: the shovel (digs), "
                          "the flashlight (reveals), the screwdriver (fixes) or "
                          "the hammer (breaks) costs 1 energy a use, and so do "
                          f"{spenders}.")),
            ("Refills", ("Back to full at every roll — and at the start of every "
                         "level, so a build phase always opens on a whole bar. An "
                         "item that grants energy can push the bar past it.")),
        ]


    def _action_hint(self, item, source):
        """A short hint telling the player how to act on the hovered item.

        The info box no longer PRINTS this (user request: "remove the yellow
        helper text at the bottom of the pop-up"), but the wording is still the
        single description of what clicking, right-clicking, hoarding or arming
        a tool on an item does, so it is kept and tested here — a state change
        must still be able to name itself.
        """
        if source == "collection":
            # The codex is a reference: hovering one of its cells shows the very
            # info box the item gets in a game (user request), so the hint is
            # about the page rather than about the item — there is nothing to
            # press here.
            return "Codex entry | scroll to browse, RETURN TO MAIN MENU to leave"
        if source == "shop":
            # A shop offer lies on the board like any other item and is BOUGHT by
            # right-clicking it (user request); its price is only shown here, on
            # hover (see ui.info_layout), so the hint is where the player reads
            # it.
            hint = None
            if getattr(item, "kind", None) == "structure":
                # Structures are FREE (user request): there is nothing to buy, so
                # the hint is how to open one instead of what it costs.
                hint = (f"Free — arm a tool on it and press S "
                        f"({Structure.description(item.value)})")
            elif getattr(item, "kind", None) == "pack":
                hint = (f"Right-click to buy and open for ${self._buy_price(item)} "
                        f"({Pack.size_description(item.size)})")
            else:
                hint = (f"Right-click to buy for ${self._buy_price(item)} | "
                        f"click to pick it up and move it")
            # The Hoard card's middle-click hoards an offer, and the only thing
            # that says so while the tile itself wears the unbought lock is this
            # line (see Game._toggle_shop_lock).
            if self.is_hoarded(item):
                hint = ("Hoarded — no card pulls it down at random | "
                        "middle-click to release | " + hint)
            return hint
        if source == "counter":
            # The SHOP structure's counter (see Game._click_shop_overlay): an
            # offer is bought with a LEFT click there — unlike the shelf, which is
            # right-clicked — and the counter is shut with ESC or the CLOSE
            # button.
            if getattr(item, "kind", None) == "pack":
                hint = (f"Click to buy it and press S to open it for "
                        f"${self._buy_price(item)} "
                        f"({Pack.size_description(item.size)})")
            else:
                hint = f"Click to buy it for ${self._buy_price(item)}"
            return hint + " | ESC closes the counter"
        if source == "deck":
            # The deck overlay's tiles: these are the items waiting in the deck
            # (or the ones already drawn), so the hint says where the item stands
            # and how the overlay closes. While an EYEBALL pick is armed the
            # overlay is a picker, and the hint says what is pickable (see
            # Game.arm_deck_pick).
            if self.deck_pick_armed():
                if item in self.eyeball_cards():
                    return "Click to DRAW this card out of the deck with the Eyeball"
                return ("Eyeball draws a CARD — this one is not | Esc keeps the "
                        "card for later")
            drawn = self.item_cell(item) is not None
            where = ("drawn onto the board this run" if drawn
                     else "in the deck — the next draw may deal it")
            return f"{where} | click anywhere to close the deck"
        if source == "pack":
            # The open pack's overlay: the hovered OPTION is one click away, and
            # it is named by its own kind — a pack deals the same goods the
            # shelf sells — so the player can tell a card from a shape before
            # spending one of the pack's picks on it.
            if getattr(self.open_pack, "pack_type", None) == SHAPE_PICK_PACK:
                # The SHAPE pop-up (see Game._open_shape_pick): keeping a shape
                # BUILDS the plain block with it rather than putting the shape
                # in the inventory, and its one button cancels the choice.
                return ("Left-click to build the block with this shape — "
                        "no effects, no scorer | CANCEL to build nothing")
            kind = getattr(item, "kind", None)
            what = {"card": "this card", "action": "this action",
                    "block": "this block",
                    "resource": "these resource points"}.get(kind)
            if what is None:
                part = {"shape": "shape", "effect": "effect",
                        "scorer": "scorer"}.get(kind, "part")
                what = f"this {part}"
            hint = f"Left-click to keep {what}"
            pack = self.open_pack
            if pack is not None and self.pack_remaining(pack) > 0:
                left = self.pack_remaining(pack)
                plural = "" if left == 1 else "s"
                hint += (f" ({left} pick{plural} left) | "
                         f"SKIP to leave the rest")
            return hint
        if source == "tokens":
            if item.fires_at_end:
                return "Fires at the end of each run it covers (xMult)"
            return "Fires at the start of each run it covers"
        if source == "tray":
            # The marble COLUMN (see ui.draw_marble_column): the one thing to
            # know is which marble a roll takes, and how to choose it.
            return ("The front (left) marble is the one T rolls | drag a marble "
                    "along the row to change the order the marbles fall")
        if source == "energy":
            # The bar is a resource, not an item: its hint is the one thing the
            # player needs to know when it runs dry. It is a ROLL's budget — the
            # bar is set back to the player's max whenever a roll or a level
            # changes (see Game._refill_energy) — so it comes back at the next
            # roll, and the level hands it back too.
            if self.energy <= 0:
                return "No energy left this roll — it refills at the next one"
            return (f"{self.energy} opening{'' if self.energy == 1 else 's'} left "
                    "this roll | one per tool use, refilled at the next roll")
        if source == "board":
            if getattr(item, "kind", None) == "structure":
                hint = Structure.description(item.value)
                if self.owns_item(item):
                    # A door is the player's item (user request: "treat
                    # structures as if the player owns them, with no
                    # exceptions"), so its hint says what selling it pays.
                    hint += f" | B sells it for ${self._sell_price(item)}"
                return hint
            if getattr(item, "kind", None) == "tool":
                verbs = getattr(item, "verbs", None) or (item.verb,)
                return (f"{'/'.join(Verb.name(v) for v in verbs).capitalize()}: "
                        f"select it, then a structure, then press S "
                        f"({Tool.energy(item.value)} energy)")
            if getattr(item, "kind", None) == "pack":
                return "Press S to open it"
            if getattr(item, "kind", None) == "passive":
                # An UNPLAYABLE item: there is nothing to press, and saying so
                # is the whole hint (see components.Keyword).
                return (f"{Keyword.line(item).capitalize()} \u2014 click to move "
                        f"it, B to sell it")
            # Everything the player owns lies on the board, so one hint covers
            # the cards, the actions and the parts (see Game.ensure_board_cells).
            kind = getattr(item, "kind", None)
            if kind == "card":
                # A whole card is never played (see components.Keyword): the
                # hint says so, because "click to select" alone would imply
                # there is something to use it on.
                return ("Unplayable — it pays on its own | click to select, "
                        "B to sell")
            if kind == "action":
                if getattr(item, "value", None) == Action.EYEBALL:
                    return ("Press S to pick a card in your deck to draw "
                            f"({Action.energy(Action.EYEBALL)} energy)")
                if getattr(item, "value", None) == Action.HORSESHOE:
                    return ("Press S to put every item you own on the board back "
                            "in the deck and draw a bigger hand "
                            f"({Action.energy(Action.HORSESHOE)} energy)")
                if getattr(item, "value", None) == Action.RECYCLING:
                    return ("Click the item to recycle, then press S: it goes back "
                            f"in the deck and you draw "
                            f"{Action.MAGNITUDE[Action.RECYCLING]:g} "
                            f"({Action.energy(Action.RECYCLING)} energy)")
                if getattr(item, "value", None) == Action.STORMCLOUD:
                    return ("Click the structure to open, then press S: break, "
                            "fix, dig or reveal works, and the storm tears down "
                            f"a random other one "
                            f"({Action.energy(Action.STORMCLOUD)} energy)")
                if getattr(item, "value", None) == Action.FLOOR_PLANS:
                    return ("Press S to draw "
                            f"{Action.MAGNITUDE[Action.FLOOR_PLANS]:g} blocks out "
                            f"of the deck "
                            f"({Action.energy(Action.FLOOR_PLANS)} energy)")
                if getattr(item, "value", None) == Action.TOAD_JUICE:
                    return ("Click the item to destroy, then press S: it leaves "
                            "the game for good "
                            f"({Action.energy(Action.TOAD_JUICE)} energy)")
                if getattr(item, "value", None) == Action.LACQUER:
                    return ("Click an action or a tool, then press S: it becomes "
                            "reusable and is never discarded "
                            f"({Action.energy(Action.LACQUER)} energy)")
                if getattr(item, "value", None) == Action.REROLL:
                    return ("Click a structure then press S to reroll it, or "
                            "press S with nothing selected to refresh the open "
                            "shop or pack for free")
                if Action.optional_target(getattr(item, "value", None)):
                    return ("Press S with nothing selected to open the board, "
                            "or click a structure to dig or reveal it")
                if Action.targets_structures(getattr(item, "value", None)):
                    return "Click a target structure, then press S to reroll it"
                if not Action.needs_target(getattr(item, "value", None)):
                    return "Press S to use — it needs no target"
                return "Click a target block/card, then press S to use"
            if self.is_wasteful(item):
                # Wasteful is used rather than aimed: the block is the actor and
                # the item selected behind it is what it takes with it.
                hint = ("S with one other item selected: throw both away and draw "
                        "a new item from the deck")
            elif self.is_mime(item):
                # Mime is used with nothing selected (see _use_mime) and the use
                # DISCARDS the block (user request: "When a block with the 'mime'
                # effect is used to draw a tool, discard that block"), so the
                # hint says both.
                hint = ("S to draw a tool out of the deck and discard this block "
                        f"({Ability.energy(Ability.DRAW_TOOL)} energy) "
                        "| click to pick the block up and move it "
                        "(V takes every block up) | F to disassemble")
            elif (isinstance(item, Block)
                    or getattr(item, "placed_cell", None) is not None):
                hint = ("Click to pick the block up and move it "
                        "(V takes every block up) | F to disassemble")
            elif kind == "block":
                hint = ("Click to select it, then click a square to build it "
                        "| F to disassemble")
            else:
                hint = "Click to select it for the next block | S to assemble"
            # A block is the player's item like any other, so the hint says what
            # B would pay for it — unless the game refuses the sale (see
            # _unsellable), where naming a price would be a lie.
            if ((isinstance(item, Block) or kind == "block")
                    and not self._unsellable(item)):
                hint += f" | B sells it for ${self._sell_price(item)}"
            # Odyssey's own verb, where the player is looking when they use it.
            if self._has_card(Card.ODYSSEY) and self.can_bank_selected():
                hint += " | G to put it away for the run"
            return hint
        return ""  # Anything else has no extra action.

    def _wrap_text(self, text, font, max_width):
        """Word-wrap text into lines that fit within max_width pixels."""
        lines = []
        current = ""
        for word in text.split():
            trial = current + (" " if current else "") + word
            if font.size(trial)[0] <= max_width:
                current = trial
            else:
                if current:
                    lines.append(current)
                current = word
        if current:
            lines.append(current)
        return lines

    def _total_price(self, item):
        """A block's full worth: original price plus cash paid for trigger upgrades.

        Returns None for items without a price or without any upgrades.
        """
        if not hasattr(item, "price"):
            return None
        paid = getattr(item, "trigger_paid", 0)
        if not paid:
            return None
        return item.price + paid

    def _is_assigned(self, item):
        """True when a toolbox component is assigned to the next block."""
        return item in self.assigned_toolbox_indexes
