"""Card score-effect logic for Marblatro.

The owned-card score effects live here: the measured whole cards that fire at
the start of a run, at the end of it or on a fragile break (see
components.Card.NAMED), the collision-triggered scorer cards (a match group plus
a scorer — see components' MATCH GROUPS section), Blueprint copying, and the
small block/board helpers and per-run measures they use. Each function takes the
``Game`` as its first argument (mirroring the physics.py pattern); main.py's
Game keeps thin wrappers (_apply_cards, _apply_cards_on_finish,
_apply_cards_on_collision, _on_fragile_broken) that delegate to this module, so
the rest of the code and the tests call them as before.
"""

import sys

import components
from components import (
    MAGNITUDES,
    UNIT_CARD_SCORERS,
    _plural,
    magnitude_payoff,
    marble_rarity,
    match_group_card_meta,
    match_group_matches_block,
    points_text,
    resource_points_for,
    scorer_magnitude_scale,
)

# main.py defines the enums, the layout constants, and the Game methods these
# functions call (see physics.py for the sys.modules pattern). Bind whatever
# module is actually running main.py at import time.
if "main" in sys.modules:
    _card_source = sys.modules["main"]
elif "__main__" in sys.modules and hasattr(sys.modules["__main__"], "CardItem"):
    _card_source = sys.modules["__main__"]
else:  # pragma: no cover - only when cards.py is imported standalone
    import main as _card_source

BLUE = _card_source.BLUE
block_resale_price = _card_source.block_resale_price
Card = _card_source.Card
Effect = _card_source.Effect
GREEN = _card_source.GREEN
GRID_HEIGHT = _card_source.GRID_HEIGHT
GRID_SIZE = _card_source.GRID_SIZE
GRID_WIDTH = _card_source.GRID_WIDTH
MARBLE_BOX_COORDS = _card_source.MARBLE_BOX_COORDS
MARBLE_RADIUS = _card_source.MARBLE_RADIUS
MAX_CARDS = _card_source.MAX_CARDS
ORANGE = _card_source.ORANGE
QUICK_SCALE = _card_source.QUICK_SCALE
RED = _card_source.RED
Scorer = _card_source.Scorer
Shape = _card_source.Shape
YELLOW = _card_source.YELLOW
del _card_source


def _card_disabled(game, card):
    """True when a card is disabled for the run.

    The Card-cutter trial disables one random card (game.disabled_card): the
    card's score effect is skipped, and a Blueprint cannot copy it. The
    predicate itself lives on Game so the passive whole-card effects
    (Game._has_card) share this single rule.
    """
    return game._card_disabled(card)


def _card_live(game, card):
    """True when a card's whole-card effect applies right now.

    User request: "make the effects of unplayable cards only apply when they
    are on the board." A card that is not on the board — one waiting in the deck
    — is skipped here exactly as a card the trial cut is: the predicate lives on
    Game (see Game._card_live) so a card's score effect, a Blueprint's copy and
    every passive whole-card effect share the one rule.
    """
    return game._card_live(card)


def apply_cards(game):
    """Apply the start-of-run card effects.

    A Fragile Breaks (Wrecking Ball) card first applies its permanent, saved
    bonus (the +3 mult a break has banked across the game), then every card ON
    THE BOARD whose effect fires at the START
    of a run (Joker's +4 mult, Pillar's fullest column, Banker's cash, Glitch's
    random mult, Ripped Card, Cozy, Painting, Synthesizer, Smelly Socks' two
    currencies) in card-area order,
    so a card's particle pops on the card that paid. End-of-run and
    fragile-break cards fire elsewhere (see apply_cards_on_finish /
    on_fragile_broken), and an xMult a CARD pays is banked for the run's end
    (see Game._apply_xmult) — a SCORER's xMult is paid where the marble touches
    it instead (see Game._apply_xmult_now).
    """
    if _owns_wrecking_ball_card(game):
        _apply_wrecking_bonus(game)
    for i, card in enumerate(game.cards):
        if not _card_live(game, card):
            continue
        value = effective_card_value(game, i)
        if value is None:
            continue
        if value == Card.SMELLY_SOCKS:
            # A card that pays in two currencies at once is read here rather
            # than through a measured row (see _apply_smelly_socks).
            _apply_smelly_socks(game, card)
            continue
        if value == Card.THE_ONE_DIE:
            # ...and so is a card that pays per REROLL held (see _apply_one_die).
            _apply_one_die(game, card)
            continue
        if value == Card.SWASHBUCKLER:
            # ...and so is a card that pays a fraction of the card area's worth
            # (see _apply_swashbuckler).
            _apply_swashbuckler(game, card)
            continue
        apply_card_start(game, card, value)


def _apply_smelly_socks(game, card):
    """Smelly Socks pays fixed chips AND mult at the start of every run.

    User request: "+15 chips and +2 mult at start of run". One measured row
    (Card.NAMED) can only pay one scorer, so a two-currency card is a fixed
    payoff read where its mechanic lives — the same door Gate's chips and
    Essence's cash come through, with both numbers in MAGNITUDES so they are
    typed once. A Blueprint beside the socks copies it (apply_cards reaches here
    through effective_card_value) and the Card cutter trial stops it, exactly as
    it stops every other start-of-run card.
    """
    chips = components.item_magnitude(card, "chips")
    mult = components.item_magnitude(card, "mult")
    game.score_chips += chips
    game.score_mult += mult
    game._spawn_card_particle(card, game._particle_amount_text(chips), GREEN)
    game._spawn_card_particle(card, game._particle_amount_text(mult), BLUE)


def _apply_swashbuckler(game, card):
    """Swashbuckler pays its own FRACTION of the card area's sell value as mult.

    User request: "for all fractions that an item contains (ex. swashbuckler
    converts 1/5 of the sum of cards' sell values into mult), convert that
    fraction into a decimal and make that decimal a magnitude (ex. convert 1/5 to
    0.2 and make 0.2 swashbuckler's magnitude)". The card used to carry a
    measured RATIO (1/20 of a +4 mult unit — the same arithmetic: 4 x 0.05 = 0.2
    a dollar) and its line stated 1/5; the 0.2 it really turns each dollar into
    is the card's magnitude now (MAGNITUDES.SWASHBUCKLER_FRACTION, its "fraction"
    slot), so a Strength on the card raises the share it pays with, exactly as
    Gilded's raised rate does. Read here beside Smelly Socks and the One Die,
    because one measured row pays one fixed scorer.
    """
    fraction = components.item_magnitude(card, "fraction")
    mult = fraction * card_sell_total(game)
    if not mult:
        return
    game.score_mult += mult
    game._spawn_card_particle(card, game._particle_amount_text(mult), BLUE)


def _apply_one_die(game, card):
    """The One Die pays +1 mult for each Reroll card the run starts with.

    User request: "At run start, gain +1 mult for each reroll you have." It is
    read here, beside Smelly Socks, because one measured row (Card.NAMED) pays
    one fixed scorer, and this pays a per-reroll figure instead. The count is the
    one the card's own rerolls are counted by (Game.reroll_card_count), so what
    the rerolls are WORTH and what the die TAKES BACK can never disagree — and a
    Blueprint beside it copies it, while a Card cutter trial silences it, exactly
    as with every other start-of-run card.
    """
    mult = components.item_magnitude(card, "mult") * game.reroll_card_count()
    if not mult:
        return
    game.score_mult += mult
    game._spawn_card_particle(card, game._particle_amount_text(mult), BLUE)


def _owns_wrecking_ball_card(game):
    """True when the player owns a live Wrecking Ball card.

    A Blueprint copy counts (it plays the card it sits next to), and a card the
    run's trial disabled does not — the same rule every other card effect
    follows.
    """
    for i, card in enumerate(game.cards):
        if not _card_live(game, card):
            continue
        if effective_card_value(game, i) == Card.WRECKING_BALL:
            return True
    return False


def _apply_wrecking_bonus(game):
    """Apply the permanent Fragile Breaks (Wrecking Ball) bonus at run start.

    The bonus has grown by +3 mult for every fragile block that broke across the
    whole game (saved with the game, see Game.wrecking_bonus), and its chips and
    mult are added at the start of each run. The chips/xMult keys are still
    carried in that dict for old saves; a Wrecking Ball card only pays mult now,
    so the legacy xMult key is banked for the run's end like every other card
    xMult (see _apply_xmult).
    """
    bonus = getattr(game, "wrecking_bonus", None)
    if not bonus:
        return
    chips = bonus.get(Scorer.CHIPS_ADD, 0)
    mult = bonus.get(Scorer.MULT_ADD, 0)
    factor = bonus.get(Scorer.MULT_MUL, 1.0)
    if chips:
        game.score_chips += chips
    if mult:
        game.score_mult += mult
    if factor != 1.0:
        # A card's xMult is a run-end calculation (see Game._apply_xmult): it is
        # banked and lands when the run settles, exactly as a measured xMult
        # card's factor does.
        game._apply_xmult(factor)


def few_blocks_count(game):
    """How many blocks the player has BUILT on the board (Ripped Card).

    The board's role blocks (START/FINISH), the level's own props and its cast
    of enemies are not the player's build: every board carries them, so counting
    them would make "5 blocks or fewer" almost impossible. An enemy the player
    rebuilt is theirs (no plan entry, see Game.is_level_enemy) and counts.
    """
    return sum(1 for block in game.board_blocks()
               if block.scorer not in (Scorer.START, Scorer.FINISH)
               and not getattr(block, "is_level_prop", False)
               and not game.is_level_enemy(block))


def _named_card_units(game, measure):
    """A named card's magnitude in card-scorer units this run.

    One unit is one standard payoff (+30 chips / +4 mult / +0.25 xMult) and the
    card's own ratio scales it (see components.Card.NAMED). A return of 0 means
    the card's measure came to nothing, which is its gate: no units, no payoff,
    no particle (a Ripped Card on a board of 6 blocks, a Skater with no slippery
    blocks, an empty board for Pillar). The measures are the ones the named
    conditions used:

    * start = 1 (the card simply fires);
    * distance = 4 x the fraction of the board the marble(s) travelled;
    * air_time = seconds spent airborne;
    * fullest_column = the blocks in the fullest column;
    * cash_held = whole dollars held;  slippery = slippery blocks owned;
    * random = the run RNG's 0..6 (so replaying a run pays the same amount —
      see Game.run_rng, the same rule every random output follows);
    * few_blocks = 1 while the player has 5 blocks or fewer built on the board
      (see few_blocks_count: role blocks, level props and enemies do not count);
    * cozy = 1 while 30 or fewer board units are unlocked;
    * painting = the board's total sell price in whole dollars;
    * synthesizer = the cards in the card area;  island = the groups the
      unlocked board units form;
    * pipe_streak = the groups of PIPE-GROUP blocks the run's contacts
      completed (counted live by Game._count_pipe_streak, see
      FOUNTAIN_STREAK_LENGTH — a sliding window of three Pipe/Drain/Pipe Bend
      touches in a row, repeats included, anything else breaking the run);
    * inside_time = the seconds the marbles spent INSIDE a block (any part of
      the marble overlapping the block's hitbox — a position only the phase
      effect can put it in, see PhysicsEngine.overlaps_block). The Intangible
      card's locked-unit rate is its own magnitude (`locked`, 0.5 mult a
      second), paid beside this measure in _apply_named_card (see
      Card.NAMED[Card.INTANGIBLE] and Game._count_inside_time).
      (Swashbuckler's measure — the card area's total sell price, see
      card_sell_total — is not one of these: the card pays its own magnitude's
      fraction of it, see _apply_swashbuckler);
    * stencil_slots = the card slots no OTHER card is filling, less the 1 the
      multiplier already has (see stencil_units), so Stencil alone in a
      five-slot area reads 4 and multiplies the multiplier by 5 (ratio 4.0).
    * plain_rects = the plain walls on the board (see plain_rect_count): a Rect
      block with no effect at all and no scorer — the block S builds when every
      part is left out. Claustrophobia pays ratio 0.75 of it, which is +3 mult
      a wall.
    * inside_locked_no_phase = the seconds the marbles spent inside a LOCKED
      board unit while NOT phasing (see Game._count_locked_no_phase_time): the
      same "any point of the marble inside the unit" test as inside_time's
      locked clause, minus every frame the marble was phasing. Matrix pays
      ratio 1.5 of it, which is +45 chips a second.
    * marbles_spent = the marbles the run has BURNED (see
      Game.roll_marbles_spent): Attrition pays ratio 0.5 of it, which is +2 mult
      a marble.
    * marble_rarities = the rarity tiers the player's marbles cover (see
      marble_rarity_count): Connoisseur pays ratio 2.0 of it, which is +0.5
      xMult a tier.
    """
    if measure == "start":
        return 1.0
    if measure == "air_time":
        return getattr(game, "air_time", 0.0)
    if measure == "fullest_column":
        return fullest_column_count(game)
    if measure == "cash_held":
        # Whole DOLLARS held, not blocks of $10: the Banker pays 0.3 chips a
        # dollar (user request: "Banker: 0.3 chips per $1 held, where 0.3 is its
        # magnitude"), so the measure it multiplies is the dollars themselves.
        return max(0, int(game.cash))
    if measure == "slippery":
        return owned_slippery_block_count(game)
    if measure == "random":
        # Glitch's 0..6 units come from the RUN's own RNG (see Game.run_rng),
        # so replaying the run pays the same amount instead of rerolling until
        # it lands high.
        return game.run_rng.uniform(0, MAGNITUDES.GLITCH_MAX_UNITS)
    if measure == "fragile_breaks":
        return 1.0
    if measure == "few_blocks":
        return 1.0 if few_blocks_count(game) <= 5 else 0.0
    if measure == "cozy":
        return (1.0 if len(getattr(game, "unlocked_cells", set()))
                <= MAGNITUDES.COZY_UNLOCKED_UNITS else 0.0)
    if measure == "painting":
        return board_sell_total(game)
    if measure == "synthesizer":
        return len(game.cards)
    if measure == "island":
        return island_group_count(game)
    if measure == "pipe_streak":
        # Counted as the run goes (the contacts that make a streak happen long
        # before the run ends), never re-derived here: the streak is over by the
        # time this is read, and a replay rolls the same touches
        # (see Game.reset_run).
        return getattr(game, "pipe_streak_run_units", 0)
    if measure == "inside_time":
        # Seconds inside a block. The locked-unit seconds are paid separately
        # through Intangible's own `locked` magnitude (see _apply_named_card).
        return getattr(game, "inside_block_time", 0.0)
    if measure == "stencil_slots":
        return stencil_units(game)
    if measure == "plain_rects":
        return plain_rect_count(game)
    if measure == "items_discarded":
        # Counted as the run discards items back into the deck (see
        # Game._discard_to_deck), so a Lantern is 1 and a swept board counts
        # every item sent back. Read at the end, when the run's discarding is
        # done.
        return getattr(game, "discarded_items_run", 0)
    if measure == "inside_locked_no_phase":
        # Counted as the run plays, per marble, like every other second-based
        # measure: a save or a reset roll never re-derives it from positions.
        return getattr(game, "inside_locked_no_phase_time", 0.0)
    if measure == "marbles_spent":
        # The marbles the run has BURNED (see Game._spend_roll_marble): the one
        # record of what a run has spent, so Attrition cannot count a marble that
        # a reset roll handed back.
        return len(getattr(game, "roll_marbles_spent", ()))
    if measure == "marble_rarities":
        # How many rarity TIERS the player's marbles cover (see
        # marble_rarity_count): every marble in the column, the bottom slot's
        # included, since they are all the player's.
        return marble_rarity_count(game)
    return 0.0


def _apply_named_card(game, card, value, fx=None, fy=None, units=None):
    """Pay one named card's payoff, and say whether it paid anything.

    The card's table row gives the scorer, the ratio and the measure (see
    components.Card.NAMED), and magnitude_payoff turns those into chips / mult /
    an xMult factor. A whole card has no rolled scorer half, so the scale is
    always 1.0: a Joker adds exactly +4 mult. A card whose measure came to 0
    pays nothing and pops nothing. ``fx``/``fy`` place the particle where the
    run ended (an end-of-run card); with none it pops on the card area.
    """
    meta = Card.NAMED.get(value)
    if meta is None:
        return False
    _phase, scorer, ratio, measure = meta
    # The RATIO is the card's own magnitude now (see Card.MAGNITUDES): a Joker
    # reads 1.0 and pays +4 mult, and the same Joker after a Strength reads 1.5
    # and pays +6. ``card`` is the item that fires (a Blueprint copies its
    # neighbour), so a magnified copy is magnified for itself.
    ratio = components.item_magnitude(card, "ratio") or ratio
    if units is None:
        units = _named_card_units(game, measure)
    locked_units = 0.0
    locked_rate = 0.0
    if value == Card.INTANGIBLE:
        # Intangible's locked-unit rate is its own magnitude, so it scales and
        # rolls apart from the block rate the ratio buys.
        locked_units = getattr(game, "inside_locked_time", 0.0)
        locked_rate = (components.item_magnitude(card, "locked")
                       or MAGNITUDES.INTANGIBLE_LOCKED_MULT)
    if not units and not locked_units:
        return False
    # The three standard bases, at scale 1.0 (a whole card has no scorer half to
    # roll) — the same arithmetic _apply_unit_card pays for a unit card. A
    # chips card's RATE is not rounded: Painting pays 0.7 chips a dollar of
    # board and the Banker 0.3 a dollar held (user requests: "make the painting
    # card give 0.7 chips per 1$ of board sell value instead of 3", "Banker: 0.3
    # chips per $1 held, where 0.3 is its magnitude"), so rounding the rate
    # would turn both into a whole chip. The TOTAL is rounded instead, which is
    # what keeps the whole-chip rates whole (20 a discard is 20 a discard).
    if scorer == Scorer.CHIPS_ADD:
        gained = round(MAGNITUDES.CHIPS_PER_UNIT * ratio * units, 2)
        text, color = game._particle_amount_text(gained), GREEN
        game.score_chips += gained
    elif scorer == Scorer.MULT_ADD:
        gained = MAGNITUDES.MULT_PER_UNIT * ratio * units
        if value == Card.INTANGIBLE:
            gained += locked_rate * locked_units
        text, color = game._particle_amount_text(gained), BLUE
        game.score_mult += gained
    else:  # Scorer.MULT_MUL
        factor = 1 + MAGNITUDES.XMULT_PER_UNIT * ratio * units
        text, color = game._particle_amount_text(factor), RED
        game._apply_xmult(factor)
    if fx is None:
        game._spawn_card_particle(card, text, color)
    else:
        game._spawn_score_particle(fx, fy, text, color)
    return True


def apply_card_start(game, card, value):
    """Apply one card value's start-of-run effect (from ``card``).

    Only the named cards do anything here (see Card.NAMED), and only the ones
    whose phase is "start": Joker, Pillar, Banker, Glitch, Ripped Card, Cozy,
    Painting and Synthesizer. `card` is the card that triggers the
    effect (possibly a Blueprint copying its left neighbour), so the particle
    appears on that card in the card area.
    """
    meta = Card.NAMED.get(value)
    if meta is None or meta[0] != "start":
        return
    _apply_named_card(game, card, value)


def _apply_tesseract_bonus(game):
    """Apply the permanent Tesseract bonus at the end of the level.

    The Tesseract whole card permanently gains +0.1 xMult for every shop
    reroll the player makes while owning it (saved with the game, see
    Game._tesseract_reroll_note). The accumulated factor is paid at the end of
    the level (user request: "make tesseract apply its xmult at end of level"),
    through the one door every card xMult goes through (Game._apply_xmult /
    _flush_run_xmult), instead of changing the multiplier at the start.
    """
    if not game._has_card(Card.TESSERACT):
        return
    factor = getattr(game, "tesseract_bonus", 1.0)
    if factor != 1.0:
        game._apply_xmult(factor)


def _card_effect_source(game, index):
    """The card object whose effect fires at ``index``, or None.

    A Blueprint copies the card to its immediate left, so the effect, the value
    AND the scorer magnitude that fires all belong to that card. Returns None
    when there is nothing to copy: no left neighbour, a Blueprint there, or a
    card disabled by the Card cutter / Deal breaker trial.
    """
    card = game.cards[index]
    if card.value != Card.BLUEPRINT:
        return card
    if index == 0:
        return None
    left = game.cards[index - 1]
    if not _card_live(game, left) or left.value == Card.BLUEPRINT:
        return None
    return left


def effective_card_value(game, index):
    """The effective card value at a card-area index, following Blueprint.

    A Blueprint copies the card to its immediate left. If there is no card
    to the left, that card is itself a Blueprint, or it is disabled by the
    Card cutter trial, the Blueprint does nothing. Non-Blueprint cards use
    their own value.
    """
    source = _card_effect_source(game, index)
    return source.value if source is not None else None


def effective_card_amount(game, index):
    """The scorer magnitude the card firing at ``index`` pays with.

    A composed card carries its SCORER half's own rolled magnitude (the shop
    rolls one per offer; a card built from a toolbox scorer keeps that piece's),
    and a Blueprint copies it along with the value. Whole cards have no scorer
    half, and a card that was never rolled has no magnitude: both pay exactly
    as they did before magnitudes existed (see scorer_magnitude_scale).
    """
    source = _card_effect_source(game, index)
    return getattr(source, "amount", 0) or 0 if source is not None else 0


# ---------------------------------------------------------------------------
# The per-run measures the named cards scale by (see _named_card_units): the
# islands the unlocked board units form, the board's total sell value, the
# board units a marble has been in, the fullest column, the slippery blocks
# owned, ... A match-group card measures nothing — it pays one standard unit
# per matching collision.
#
# They used to be read through `_condition_units(game, condition)`: one
# condition id in, a unit count out. The named conditions are whole cards now
# (see components.Card.NAMED), so that dispatch is _named_card_units above and
# only the measures themselves are left here.
# ---------------------------------------------------------------------------
def island_group_count(game):
    """How many separate islands the unlocked board units form.

    An island is a group of unlocked units that reach each other through shared
    SIDES (up/down/left/right). Two groups that only touch at a CORNER are
    different islands — the corner between them is water — so a board cut along
    a diagonal counts as two. The count is of GROUPS, not units: the starting
    region is one island, and so is the whole board once it has been
    unlocked into one continent. A board with nothing unlocked has none.

    Counted with a flood fill rather than by walking the board in order, so a
    group is followed around corners of its own shape (an L-shaped island is
    one, however the rows happen to be ordered).
    """
    remaining = set(getattr(game, "unlocked_cells", ()))
    islands = 0
    while remaining:
        islands += 1
        stack = [remaining.pop()]
        while stack:
            x, y = stack.pop()
            for neighbour in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if neighbour in remaining:
                    remaining.discard(neighbour)
                    stack.append(neighbour)
    return islands


def card_sell_total(game):
    """The total sell price of the player's cards, in dollars.

    Swashbuckler's measure. Every card in the card area counts, the card asking
    included, and each is valued at what a plain sale would refund for it
    (Game._sell_price, i.e. the card's price x the game's sell fraction), so the
    Market card's 75% raises this measure exactly as it raises a sale. A card
    the Card cutter has disabled is still OWNED and still worth what it is
    worth: cutting a card stops its effect, never its resale value.
    """
    return sum(max(0, game._sell_price(card)) for card in game.cards)


def plain_rect_count(game):
    """Claustrophobia's measure: how many plain walls the board holds.

    A "plain rect" is the cheapest thing in the game to field and the one thing
    S builds out of nothing: a RECT-shaped block with no effect at all and no
    scorer (press S with nothing assigned and this is what lands).
    Only blocks ON the board count — the card is about a cramped marble box, so
    a wall waiting in the inventory is not crowding anything — and the locked
    squares' own walls do not count either: the game generates those around the
    locked region rather than the player placing them, and they never sit in
    Game.grid at all (see Game._board_wall_blocks). A block with nothing but a
    scorer, or nothing but an effect, is not plain and pays nothing here.
    """
    return sum(1 for block in game.board_blocks()
               if block.shape == Shape.RECT
               and block.scorer == Scorer.NONE
               and all(effect == Effect.NONE for effect in block.effects))


def marble_rarity_count(game):
    """Connoisseur's measure: how many marble rarity TIERS the player's marbles cover.

    Every marble in the top bar's column (Game.column_marbles — the tray plus the
    marble in the bottom slot), because all of them are the player's. Every tier
    counts ONCE however many marbles the player has of it (see
    components.marble_rarity), so the card measures the RANGE of the collection
    to the ladder's five tiers: five tiers read 1..5, which is the x1..x3.5 the
    card pays at half an xMult a tier.
    """
    kinds = list(getattr(game, "marbles_owned", ()) or ())
    if getattr(game, "hole_marble", None) is not None:
        kinds.append(game.hole_marble)
    return len({marble_rarity(kind) for kind in kinds})


def stencil_units(game):
    """Stencil's unit count: one per card slot no OTHER card is filling.

    The area it reads is MAX_CARDS, the FIVE slots its rule was written against —
    not Game.max_cards, which is unlimited now (user request: "make the player
    able to have any number of cards"): a Stencil counting an endless area would
    multiply the score by an endless number. A slot counts when the card in it is
    not a Stencil, so the Stencil's OWN slot is one of them: alone in a
    five-slot area there are five such slots, which is the x5 the card
    promises. TWO Stencils each read the same number, so a second copy
    multiplies again by the same factor.

    One unit of xMult is +0.25 on the factor and the card's ratio is 4.0, so a
    unit is a whole +1 — and the factor already STARTS at 1, which is why the
    count hands back one fewer than it counted: N slots pay a factor of
    1 + (N - 1) = N, the multiplier multiplied by N. With no headroom at all
    (every other slot taken) the count is 0, which is the card's gate: no
    units, no payoff, no particle — exactly what Island does with no groups.
    """
    others = sum(1 for card in game.cards if card.value != Card.STENCIL)
    return max(0, MAX_CARDS - others - 1)


def board_sell_total(game):
    """The total sell price of every block on the board, in whole dollars.

    A placed block's sell price is the resale value it was placed with, so a
    block assembled from nothing is worth $0 (the game would pay nothing for
    it) while a bought block keeps what it cost. A block carrying no stored
    resale value (one built directly, e.g. in a test) falls back to the price
    of its own parts. The Start/Finish role blocks count like any other block
    (they are free, so they normally add nothing).
    """
    total = 0
    for block in game.board_blocks():
        # The block's own stored price; the helper materializes one for a block
        # that never got a stored value (see main.block_resale_price).
        total += max(0, block_resale_price(block))
    return total


def _apply_unit_card(game, card, value, scorer, fx, fy, units=None, amount=None):
    """Apply one match-group card's UNIT-scorer payoff (+Chips/+Mult/xMult).

    Called once per matching collision (units = 1, see apply_card_on_collision).
    Every unit scorer stays proportional to the standard base: chips add
    round(30 * scale) a unit, +Mult adds 4 * scale a unit, and xMult multiplies
    the multiplier by (1 + 0.25 * scale a unit) — the xMult is an ADD, never a
    stack of x1.25s. ``amount`` is the card's own scorer magnitude, which scales
    the whole payoff (a +Chips card rolled to 45 pays 45 a hit instead of 30),
    and the popup appears on the card in the card area.
    """
    if units is None:
        units = 1.0
    # A match-group card pays ONE standard unit per matching hit: the ratio the
    # old conditions carried (some paid a fraction, some a multiple) is gone.
    ratio = 1.0
    scale = scorer_magnitude_scale(scorer, amount)
    if scorer == Scorer.CHIPS_ADD:
        per_unit = int(MAGNITUDES.CHIPS_PER_UNIT * scale * ratio + 0.5)
        # The per-unit chip count is whole, but a fractional unit count (e.g.
        # air time) keeps its fractional chips: nothing is rounded internally.
        gained = per_unit * units
        if not gained:
            return
        game.score_chips += gained
        text = game._particle_amount_text(gained)
        color = GREEN
    elif scorer == Scorer.MULT_ADD:
        gained = MAGNITUDES.MULT_PER_UNIT * scale * ratio * units
        if not gained:
            return
        game.score_mult += gained
        text = game._particle_amount_text(gained)
        color = BLUE
    else:  # Scorer.MULT_MUL
        factor = 1 + MAGNITUDES.XMULT_PER_UNIT * scale * ratio * units
        if factor == 1.0:
            return
        # Every xMult trigger multiplies, so a card that fires on several
        # matching collisions compounds its factor (see Game._apply_xmult).
        amount = game._apply_xmult(factor)
        text = game._particle_amount_text(amount)
        color = RED
    if fx is None:
        game._spawn_card_particle(card, text, color)
    else:
        game._spawn_score_particle(fx, fy, text, color)


def _card_slot_magnitude(card, key, fallback):
    """One of a card's own magnitude slots, or ``fallback`` when it has none."""
    if card is None:
        return fallback
    if not any(slot.key == key
               for slot in components.item_magnitude_slots(card)):
        return fallback
    return components.item_magnitude(card, key)


def _fire_flat_scorer(game, card, scorer, fx=None, fy=None, amount=None):
    """Fire one trigger of a flat (non +Chips/+Mult/xMult) card scorer.

    Cash pays out, Sharp multiplies the multiplier, Shreds/Rubble/Picky
    bank resource points (converted after a run), Parts banks components (granted
    when the run is continued), Fresh grants free rerolls, and Quick arms a
    payout that resolves at the
    marble's NEXT block hit, keyed to that impact's speed. The board/run
    scorers (Seed, Roomy, Rally, Drill, Undertaker, Gilded, Debt, Voyager,
    Random, Satanic, Lucky) pay from the same state their block version reads.
    ``amount`` is the card's own scorer magnitude (a Cash card rolled to $24
    pays $24); a card with no magnitude uses the scorer's average, exactly as
    before. Particles pop on the card (start/collision) or where the run ended.
    """
    if not amount:
        amount = Scorer.DEFAULT_AMOUNT.get(scorer, 0)
    if scorer == Scorer.CASH:
        gained = int(amount)
        # Cash is deferred: it is paid out with the run's end-of-run award
        # (only sticks after a run), not added the moment the card
        # fires.
        game.card_cash_run_gain += gained
        text, color = f"${gained}", YELLOW
    elif scorer == Scorer.SHARP:
        factor = amount
        # Sharp multiplies the multiplier by its own rolled amount; every
        # trigger multiplies again.
        text, color = game._particle_amount_text(game._apply_xmult(factor)), RED
    elif scorer == Scorer.QUICK:
        # Payoff is deferred: the MULT comes from the speed of the NEXT block
        # the marble hits after this card fired (see Game._handle_block_contacts,
        # which resolves the armed card at the card's own rate per px/s).
        armed = getattr(game, "armed_quick", None)
        if armed is not None:
            armed.add(card)
        return
    elif scorer in (Scorer.SHREDS, Scorer.RUBBLE, Scorer.PICKY):
        # A resource card banks its own fraction of a point (1/2 for most,
        # 1/3 for Shreds, at the average magnitude).
        points = resource_points_for(scorer, amount)
        game._add_resource_points(scorer, points)
        text, color = points_text(points), ORANGE
    elif scorer == Scorer.PARTS:
        # Parts cards bank one component per point of their own magnitude.
        # Like the Cash cards above, the grant is deferred: nothing reaches the
        # toolbox until the player continues the run (see Game._continue_run),
        # so a replayed run hands nothing over.
        game.parts_run_gain += max(1, int(amount))
        text, color = "Component", ORANGE
    elif scorer == Scorer.FRESH:
        # Fresh cards deal their own magnitude in Reroll cards onto the board
        # (see Game._spawn_reroll_cards), and the run owes them: a roll reset
        # takes
        # them back with the run it is replaying.
        rerolls = max(1, int(amount))
        game._spawn_reroll_cards(rerolls, run_granted=True)
        text, color = f"{rerolls}", ORANGE
    elif scorer == Scorer.RANDOM:
        # Random cards pick one of three rewards; the pick is chosen BEFORE
        # the run (see Game._roll_run_random_outputs) and kept on the card, so
        # every trigger of the card gives the same reward and a replay plays it
        # again. Each reward is the card's own magnitude slot.
        reward = game._run_random_result(card, Scorer.RANDOM)["reward"]
        if reward == 0:
            chips = _card_slot_magnitude(card, "chips",
                                         MAGNITUDES.RANDOM_CHIPS)
            game.score_chips += chips
            text, color = game._particle_amount_text(chips), GREEN
        elif reward == 1:
            mult = _card_slot_magnitude(card, "mult", MAGNITUDES.RANDOM_MULT)
            game.score_mult += mult
            text, color = game._particle_amount_text(mult), BLUE
        else:
            xmult = _card_slot_magnitude(card, "xmult",
                                         MAGNITUDES.RANDOM_XMULT)
            factor = 1 + xmult
            text, color = game._particle_amount_text(game._apply_xmult(factor)), RED
    elif scorer == Scorer.VOYAGER:
        # Voyager cards add their own rolled rate per pixel the run's marbles
        # have traveled in total when the card fires (a card has no single
        # touching marble, so it measures the whole run's travel).
        total = sum(getattr(m, "distance", 0.0) for m in game.marbles)
        gained = amount * total
        if gained <= 0:
            return
        game.score_mult += gained
        text, color = game._particle_amount_text(gained), BLUE
    elif scorer == Scorer.SATANIC:
        # Satanic cards multiply the multiplier by their own rolled amount per
        # trigger, and every trigger multiplies again. They are
        # a one-run deal: they are permanently destroyed after a run, whatever
        # they did in it (see _continue_run in main.py).
        factor = amount
        text, color = game._particle_amount_text(game._apply_xmult(factor)), RED
    elif scorer == Scorer.SEED:
        # Seed: the card pays per Seed block on the board, exactly as the block
        # scorer does (the Garden card doubles the per-seed mult).
        per_seed = amount * (game.card_magnitude(Card.GARDEN, "multiplier")
                             or 1)
        gained = per_seed * sum(1 for b in game.board_blocks()
                                if b.scorer == Scorer.SEED)
        if gained <= 0:
            return
        game.score_mult += gained
        text, color = game._particle_amount_text(gained), BLUE
    elif scorer == Scorer.ROOMY:
        # Roomy: chips for each unlocked board unit.
        gained = amount * len(getattr(game, "unlocked_cells", ()))
        if gained <= 0:
            return
        game.score_chips += gained
        text, color = game._particle_amount_text(gained), GREEN
    elif scorer == Scorer.RALLY:
        # Rally: mult for each fresh block touch this run before this trigger.
        gained = amount * max(0, game.run_fresh_touches - 1)
        if gained <= 0:
            return
        game.score_mult += gained
        text, color = game._particle_amount_text(gained), BLUE
    elif scorer == Scorer.DRILL:
        # Drill: marks whole locked board squares to unlock after the run (the
        # rolled magnitude is a rate, so the count is rounded, never 0).
        units = max(1, round(amount))
        game.drill_run_units += units
        text, color = game._particle_amount_text(units), ORANGE
    elif scorer == Scorer.PACKED:
        # Packed: the next roll's build phase gets extra energy (user request:
        # "make the 'packed' scorer give the player 1 extra energy on the next
        # roll"). The card banks it exactly as the block does (see
        # Game._pay_next_roll_energy).
        extra = max(1, round(amount))
        game.next_roll_energy += extra
        text, color = f"+{extra}", ORANGE
    elif scorer == Scorer.UNDERTAKER:
        # Undertaker: mult for each block destroyed this run.
        gained = amount * game.run_blocks_destroyed
        if gained <= 0:
            return
        game.score_mult += gained
        text, color = game._particle_amount_text(gained), BLUE
    elif scorer == Scorer.GILDED:
        # Gilded: converts its own magnitude (0.2 at the average) of the current
        # chips into mult (user request: "make 'gilded''s proportion of
        # converting 1/6 of chips into mult 0.2 instead, and make 0.2 its
        # magnitude").
        gained = game.score_chips * amount
        if gained <= 0:
            return
        game.score_mult += gained
        text, color = game._particle_amount_text(gained), BLUE
    elif scorer == Scorer.DEBT:
        # Debt pays chips now and cancels the run's interest (see _award_cash).
        gained = int(amount)
        game.score_chips += gained
        game.debt_run_triggered = True
        text, color = game._particle_amount_text(gained), GREEN
    elif scorer == Scorer.LUCKY:
        # Lucky: two independent pre-rolled outcomes (0.33 +20 mult, 0.11 $40),
        # chosen before the run like a Lucky block's rolls. Both payoffs and
        # both chances are the card's own magnitude slots.
        result = game._run_random_result(card, Scorer.LUCKY)
        if result["mult"]:
            mult = _card_slot_magnitude(card, "mult", MAGNITUDES.LUCKY_MULT)
            game.score_mult += mult
            text, color = game._particle_amount_text(mult), BLUE
            if fx is None:
                game._spawn_card_particle(card, text, color)
            else:
                game._spawn_score_particle(fx, fy, text, color)
        if result["cash"]:
            cash = round(_card_slot_magnitude(card, "cash",
                                             MAGNITUDES.LUCKY_CASH))
            game.card_cash_run_gain += cash
            cash_text = f"${cash}"
            if fx is None:
                game._spawn_card_particle(card, cash_text, YELLOW)
            else:
                game._spawn_score_particle(fx, fy, cash_text, YELLOW)
        return
    else:
        return
    if fx is None:
        game._spawn_card_particle(card, text, color)
    else:
        game._spawn_score_particle(fx, fy, text, color)


# The scorers whose card payoff reads a BLOCK. A card has no position, row,
# border or marble of its own, so these read "the block the condition hands the
# card" — see _fire_card_scorer and components._reference_block_phrase. A
# start-condition card of this kind cannot fire at run start (no block has been
# hit yet), so it waits for the run's first block (fire_first_block_cards).
_BLOCK_PAYOFF_SCORERS = (Scorer.EFFECTIVE, Scorer.SUMMIT, Scorer.AIRBALL,
                         Scorer.POWERLINE, Scorer.FRONTIER, Scorer.CLUSTER,
                         Scorer.COLOSSUS, Scorer.ECHO, Scorer.BOMB,
                         Scorer.WHISTLE)


# The gate a card used to check ("did the condition happen at all") is gone: a
# named card's own unit count IS its gate (a Ripped Card on a board of six
# blocks measures 0 and pays nothing — see _named_card_units), and a match-group
# card's gate is the collision itself (match_group_matches_block).


def _fire_card_scorer(game, card, scorer, amount=None, block=None, marble=None,
                      air=None, fx=None, fy=None):
    """Fire one card trigger for ANY card scorer.

    Block-relative scorers go through _fire_block_payoff with the block the
    condition handed the card; a block-relative card with no such block (a
    start card before any block is hit, a run that never touched one) grants
    nothing at all. Every other scorer is a flat payoff that reads the board,
    the run or the score (see _fire_flat_scorer).
    """
    if scorer in _BLOCK_PAYOFF_SCORERS:
        if block is None:
            return
        _fire_block_payoff(game, card, scorer, amount, block, marble, air, fx, fy)
        return
    _fire_flat_scorer(game, card, scorer, fx, fy, amount)


def _fire_block_payoff(game, card, scorer, amount, block, marble=None, air=None,
                       fx=None, fy=None):
    """A card payoff that reads ``block`` (the condition's reference block).

    Mirrors the block version of the scorer, with the card's own magnitude in
    place of the block's amount: Powerline counts the blocks in that block's
    row, Frontier its locked/border neighbours, Cluster its neighbours,
    Colossus the marble's grown radius, Echo re-fires that block's scorer and
    Bomb primes its cell to detonate after the run.
    """
    if not amount:
        amount = Scorer.DEFAULT_AMOUNT.get(scorer, 0)
    if scorer == Scorer.EFFECTIVE:
        _fire_effective(game, card, block, fx, fy, amount=amount)
        return
    if scorer == Scorer.SUMMIT:
        _fire_summit(game, card, block, fx, fy, amount=amount)
        return
    if scorer == Scorer.AIRBALL:
        streak = air if air is not None else getattr(marble, "air_streak", 0.0)
        _fire_airball(game, card, streak, fx, fy, block=block, amount=amount)
        return
    if scorer == Scorer.POWERLINE:
        gained = amount * sum(1 for b in game.board_blocks() if b.y == block.y)
        if gained > 0:
            game.score_chips += gained
            _pop(game, card, game._particle_amount_text(gained), GREEN, block, fx, fy)
        return
    if scorer == Scorer.FRONTIER:
        units = 0
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = block.x + dx, block.y + dy
            if not (0 <= nx < GRID_WIDTH and 0 <= ny < GRID_HEIGHT):
                units += 1  # the outer board border
            elif (nx, ny) not in getattr(game, "unlocked_cells", ()):
                units += 1  # a locked board unit
        gained = amount * units
        if gained > 0:
            game.score_mult += gained
            _pop(game, card, game._particle_amount_text(gained), BLUE, block, fx, fy)
        return
    if scorer == Scorer.CLUSTER:
        neighbours = {(near.x, near.y) for near in game.board_blocks()}
        adjacent = sum(1 for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                       if (block.x + dx, block.y + dy) in neighbours)
        gained = amount * adjacent
        if gained > 0:
            game.score_mult += gained
            _pop(game, card, game._particle_amount_text(gained), BLUE, block, fx, fy)
        return
    if scorer == Scorer.WHISTLE:
        # Whistle: an extra trigger to spend to each block adjacent to the
        # reference block (the same neighbours — and the same this-run grant —
        # the block scorer hands out; see Game._whistle_neighbours).
        gained = max(1, round(amount))
        given = game._whistle_neighbours(block)
        for other in given:
            other.triggers_left += gained
        if given:
            _pop(game, card, f"+{gained} trigger{_plural(gained)}", ORANGE,
                 block, fx, fy)
        return
    if scorer == Scorer.COLOSSUS:
        # The marble the trigger involves (the touching one, or the run's if the
        # card fires at run start/end), so a grown marble multiplies harder.
        target = marble if marble is not None else next(iter(game.marbles), None)
        radius = getattr(target, "radius", MARBLE_RADIUS)
        gained = max(0.0, radius - MARBLE_RADIUS) * amount
        if gained > 0:
            factor = game._apply_xmult(1 + gained)
            _pop(game, card, game._particle_amount_text(factor), RED, block, fx, fy)
        return
    if scorer == Scorer.ECHO:
        # Echo re-fires the reference block's own scorer (a card has no "block
        # touched before it", so it copies the block its condition is about).
        # Roles, None and other Echo blocks are skipped so copies can't chain.
        # The card's own magnitude is the FACTOR the copy is paid at, exactly as
        # a block's echo magnitude is (see Game._apply_block_score_effect).
        if (block.scorer not in (Scorer.NONE, Scorer.START, Scorer.FINISH,
                                 Scorer.ECHO)):
            game._apply_block_score_effect(target_marble(game, marble), block,
                                           magnitude=amount or 1)
        return
    # Scorer.BOMB: prime the reference block's cell with this card's blast
    # radius, exactly like a Bomb block's magnitude (see Game._blast_bomb).
    cell = (block.x, block.y)
    game.bomb_cells.add(cell)
    if not hasattr(game, "bomb_radii"):
        game.bomb_radii = {}
    game.bomb_radii[cell] = amount
    _pop(game, card, "Bomb", ORANGE, block, fx, fy)


def target_marble(game, marble):
    """The marble an Echo card re-fires with (the touching one, else the run's)."""
    if marble is not None:
        return marble
    return next(iter(game.marbles), None)


def _pop(game, card, text, color, block=None, fx=None, fy=None):
    """Pop a card particle (on the card area or where the run ended)."""
    if fx is None:
        game._spawn_card_particle(card, text, color, block=block)
    else:
        game._spawn_score_particle(fx, fy, text, color)


def _fire_quick_card(game, card, speed, fx=None, fy=None):
    """A Quick card's payoff: mult from the speed of a block contact.

    A start/collision Quick card arms for the NEXT block hit (the classic
    behaviour, see _fire_flat_scorer); an end-condition Quick card has no next
    block, so it pays from the speed of the run's LAST block contact (see
    apply_card_finish). The reward is the card's own rate of mult per px/s (see
    MAGNITUDES.SCORERS), so a rolled-up Quick card pays more for the same speed.
    """
    rate = getattr(card, "amount", 0) or Scorer.DEFAULT_AMOUNT.get(Scorer.QUICK, 0)
    gained = max(0.0, speed) * rate
    if gained <= 0:
        return
    game.score_mult += gained
    _pop(game, card, game._particle_amount_text(gained), BLUE, None, fx, fy)


def _fire_effective(game, card, block, fx=None, fy=None, amount=None):
    """Effective scorer payoff: +0.4 xMult for each effect that block has.

    Called on a card trigger that involves a block (a matching collision hit, a
    fragile break, the run's first block for a Start-condition card, or the
    run's last block for an End-condition card). The factor is
    ``1 + amount x effects`` — a one-effect block multiplies by 1.4 at the
    average, a two-effect one by 1.8 (user request: "make the 'effective'
    scorer give +0.4 xmult for each effect its block has"). Grants nothing (and
    pops no particle) when the block has no real effect at all. ``amount`` is
    the card's own magnitude, so a rolled-down card pays less per effect; the
    count comes from the game (see Game._effective_units), so the card, the
    block and the info box can never measure different numbers.
    """
    units = game._effective_units(block)
    if not units:
        return
    factor = 1 + (amount or Scorer.DEFAULT_AMOUNT.get(Scorer.EFFECTIVE, 0)) * units
    text = game._particle_amount_text(game._apply_xmult(factor))
    color = RED
    if fx is None:
        game._spawn_card_particle(card, text, color, block=block)
    else:
        game._spawn_score_particle(fx, fy, text, color)


def _fire_summit(game, card, block, fx=None, fy=None, amount=None):
    """Summit scorer payoff: its amount in mult per row above the Start block.

    The measure is the game's own (see Game._summit_units): the rows the block
    stands above the bottommost START block, so a card and a Summit block can
    never disagree about where the mountain starts. A block on the Start's own
    row grants nothing (and pops no particle); one higher up grants the card's
    own amount (0.75 mult at the average) for every row between them. Called on a
    card trigger that involves a block (a matching collision hit, a fragile
    break, the run's first block for a Start-condition card, or the run's last
    block for an End-condition card).
    """
    gained = (amount or Scorer.DEFAULT_AMOUNT.get(Scorer.SUMMIT, 0)) \
        * game._summit_units(block)
    if gained <= 0:
        return
    game.score_mult += gained
    text = game._particle_amount_text(gained)
    color = BLUE
    if fx is None:
        game._spawn_card_particle(card, text, color, block=block)
    else:
        game._spawn_score_particle(fx, fy, text, color)


def _fire_airball(game, card, air_streak, fx=None, fy=None, block=None, amount=None):
    """Airball scorer payoff: its amount in mult per second airborne.

    ``air_streak`` is the touching marble's continuous airborne seconds
    (touching no block, including Shape.None / pipes / portals) immediately
    before the touch the card is rewarding. Fractional seconds count and stay
    a float. ``amount`` is the card's own magnitude (8 mult per second at the
    average). A 0-streak (the marble just touched something else) grants
    nothing and pops no particle.
    """
    gained = (amount or Scorer.DEFAULT_AMOUNT.get(Scorer.AIRBALL, 0)) \
        * max(0.0, air_streak)
    if gained <= 0:
        return
    game.score_mult += gained
    text = game._particle_amount_text(gained)
    color = BLUE
    if fx is None:
        game._spawn_card_particle(card, text, color, block=block)
    else:
        game._spawn_score_particle(fx, fy, text, color)


# The start-of-run path is live again for the named cards (apply_cards /
# apply_card_start, at the top of this file). What is NOT back is
# `fire_first_block_cards`: it existed because a start-phase card could carry a
# BLOCK-relative flat scorer (Effective, Summit, Airball, ...), which cannot
# decide at run start because no block has been hit yet. No named card reads a
# block — they read the run's board, cash, cards and time — so nothing waits for
# the first block any more, and a match-group card fires on a collision when it
# needs a block (see _BLOCK_PAYOFF_SCORERS).


def _block_feeds_collision_cards(block):
    """True while a collided block may still trigger a collision card.

    A shape/effect collision card rides on the block's own triggers: it fires
    only while the block has one left to spend, so a block that has used them
    all up (it wears the used-up red border) stops feeding cards even if the
    marble touches it again.

    Blocks that never spend a trigger can never run out, so they are refused
    outright rather than firing forever:

    - the run's Start/Finish role blocks, which are not scoring blocks at all
      (the shop never sells their scorers, and a role block's triggers are
      never spent); and
    - a Portal block with no scorer, whose pass-through is deliberately exempt
      from the trigger behaviour (it may be travelled through 100 times a ROLL —
      see PORTAL_MAX_ACTIVATIONS).
    """
    if block.scorer in (Scorer.START, Scorer.FINISH):
        return False
    if block.scorer == Scorer.NONE and block.has_effect(Effect.PORTAL):
        return False
    return block.triggers_left > 0


def apply_card_on_collision(game, block, marble=None):
    """Apply owned cards when the marble collides with a block.

    Every card is built on a MATCH GROUP — a group of shapes, or one effect — so
    this fires each owned card whose group matches the collided block: a unit
    scorer (+Chips/+Mult/xMult) pays one standard unit, and every other scorer
    fires one block-style trigger (Cash, Sharp, Quick, a resource point, or any
    board/run/block-relative scorer, with the collided block as its reference
    block). A card only fires while the collided block can still spend a trigger
    (see _block_feeds_collision_cards), so a block feeds cards once per trigger
    it has. A Blueprint copies the card to its immediate left; a card that is
    not ON THE BOARD (in the deck) or is cut by the Card cutter trial is skipped
    (see Game._card_live). Called once per fresh
    collision (the marble newly entering contact with the block). ``marble`` is
    the touching marble (an Airball card rewards its airborne streak).
    """
    if not _block_feeds_collision_cards(block):
        return
    for i, card in enumerate(game.cards):
        if not _card_live(game, card):
            continue
        value = effective_card_value(game, i)
        if value is None:
            continue
        meta = match_group_card_meta(value)
        if meta is None:
            # A card that is not built on a match group is passive: it pays
            # nothing on a collision (Coupon, Tesseract, Showman, ...).
            continue
        group, scorer = meta
        if not match_group_matches_block(group, block):
            continue
        amount = effective_card_amount(game, i)
        if scorer in UNIT_CARD_SCORERS:
            _apply_unit_card(game, card, value, scorer, None, None, units=1.0,
                             amount=amount)
        else:
            _fire_card_scorer(game, card, scorer, amount, block=block,
                              marble=marble)


# ---------------------------------------------------------------------------
# The moments that are NOT a collision: the end of the run and a fragile block
# breaking. The named cards that fire then are Plane, Skater and the
# other measured cards (at the end) and Wrecking Ball (on each break); main.py
# calls apply_cards_on_finish once the run is over and on_fragile_broken from the
# block-shatter path. (Explorer is not one of them: it pays as a marble enters a
# unit, mid-roll — see Game._note_visited_cell. Astronaut is not either: it
# checks every 0.1s while a marble is pulled by a black hole.)
# ---------------------------------------------------------------------------
def run_finish_pos(game):
    """A screen position where the run ended, for the end-of-run popup.

    Uses the first finished marble (resting on its FINISH block) so the popup
    appears where the player is looking — the marble box — instead of at the
    top-of-screen card area, where it would be easy to miss.
    """
    for marble in game.marbles:
        if getattr(marble, "finished", False):
            return (float(marble.position[0]), float(marble.position[1]))
    return (MARBLE_BOX_COORDS[0] + MARBLE_BOX_COORDS[2] // 2,
            MARBLE_BOX_COORDS[1] + MARBLE_BOX_COORDS[3] // 2)


def apply_cards_on_finish(game):
    """Apply the end-of-run card effects.

    The named cards whose phase is "end" pay here — Plane's air-time chips,
    Skater's slippery xMult, Fountain's pipe streaks,
    Island's groups, Stencil's free card slots and Connoisseur's marble rarities
    — because their measures are only final once the marbles have stopped (and,
    for the xMult ones, because a CARD's xMult is a run-end calculation, which
    is every xMult card there is: user request: "make all unplayable cards that
    give xmult apply their xmult at the end of the run" — the finish path
    flushes the whole banked product right after this, see
    Game._flush_run_xmult). Tesseract's permanent reroll xMult is paid here too
    (user request: "make tesseract apply its xmult at end of level"), not at the
    start of the level. A Blueprint copies the card to its immediate left;
    a card that is not ON THE BOARD (in the deck) or is cut by the Card cutter
    trial is skipped, and cannot be copied either (see Game._card_live). Their
    popups appear where the run ended (on the
    finished marble), so they are visible instead of lost at the top-of-screen
    card area.
    """
    fx, fy = run_finish_pos(game)
    _apply_tesseract_bonus(game)
    for i, card in enumerate(game.cards):
        if not _card_live(game, card):
            continue
        value = effective_card_value(game, i)
        if value is not None:
            apply_card_finish(game, card, value, fx, fy)


def apply_card_finish(game, card, value, fx, fy):
    """Apply one card value's end-of-run effect (from ``card``).

    Only the named cards do anything here, and only the ones whose phase is
    "end" (see components.Card.NAMED). Every other card is either a start or a
    fragile-break card, a collision card, or one of the passive whole cards
    (ERR 404 / Blueprint / Showman / Coupon / ...), which do nothing at the end
    of a run.
    """
    meta = Card.NAMED.get(value)
    if meta is None or meta[0] != "end":
        return
    _apply_named_card(game, card, value, fx, fy)


def fullest_column_count(game):
    """The number of blocks in the marble box's fullest column.

    Columns are the grid's x positions; the fullest column is the one with the
    most blocks in it. The Pillar card grants +1 mult per block there.
    """
    counts = {}
    for block in game.board_blocks():
        counts[block.x] = counts.get(block.x, 0) + 1
    return max(counts.values()) if counts else 0


def owned_slippery_block_count(game):
    """The number of blocks the player owns that have the slippery effect.

    Counts blocks in the toolbox and blocks placed in the marble box (each
    block once, even if it also has other effects). The Skater card grants
    xMult based on this count.
    """
    count = 0
    for item in game.toolbox.items:
        # A block standing on the board is counted below; its item is that same
        # block and must not be counted twice (several copies of a slippery
        # block would then pay double their number).
        if getattr(item, "placed_cell", None) is not None:
            continue
        if getattr(item, "kind", None) == "block" and item.has_effect(Effect.SLIPPERY):
            count += 1
    for block in game.board_blocks():
        if block.has_effect(Effect.SLIPPERY):
            count += 1
    return count


def on_fragile_broken(game, block):
    """A fragile block broke: Wrecking Ball cards fire.

    The Wrecking Ball card permanently grows its saved bonus by +3 mult a break
    (its table row: ratio 0.75 of the +4 mult base — see components.Card.NAMED).
    The gain applies live to the running score and is banked into the per-run
    gain, which only becomes permanent when the run is continued —
    a replay
    discards it (main._commit_wrecking_run_gain / _reset_wrecking_run_gain). A
    Blueprint copy plays the card it sits next to, so it banks a second +3.
    """
    for i, card in enumerate(game.cards):
        if not _card_live(game, card):
            continue
        if effective_card_value(game, i) == Card.WRECKING_BALL:
            _accumulate_wrecking_break(game, card, block)


def _accumulate_wrecking_break(game, card, block):
    """A Wrecking Ball card earned one break: +3 mult, live and banked.

    The gain is the card's own payoff (magnitude_payoff of its table row at one
    unit), so the number that pops, the score it adds and the amount it banks
    can never drift apart. It applies to the running score only while the run is
    active — a break outside a run (a board edit) still banks for the next one.
    """
    _phase, scorer, ratio, _measure = Card.NAMED[Card.WRECKING_BALL]
    chips, mult, factor = magnitude_payoff(scorer, ratio, 1.0)
    if scorer == Scorer.CHIPS_ADD:
        text, color = str(chips), GREEN
    elif scorer == Scorer.MULT_ADD:
        text, color = game._particle_amount_text(mult), BLUE
    else:  # Scorer.MULT_MUL
        text, color = game._particle_amount_text(factor), RED
    if game.run_active:
        if scorer == Scorer.CHIPS_ADD:
            game.score_chips += chips
        elif scorer == Scorer.MULT_ADD:
            game.score_mult += mult
        else:
            game.score_mult *= factor
    run_gain = game.wrecking_run_gain
    if scorer == Scorer.CHIPS_ADD:
        run_gain[Scorer.CHIPS_ADD] += chips
    elif scorer == Scorer.MULT_ADD:
        run_gain[Scorer.MULT_ADD] += mult
    else:
        run_gain[Scorer.MULT_MUL] *= factor
    game._spawn_card_particle(card, text, color, block=block)
