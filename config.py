"""The game's tunables: its colours, layout geometry, prices and score scales.

Every number the game is balanced or laid out with lives here. They are plain
module-level values, read by name (the drawing code binds them at import time —
see ui.py), so retuning the game or moving a panel is an edit to this file alone.
"""

# ruff: noqa: F401  re-export hub: consumers star-import these names

import math

import numpy as np
import pygame

import components
from components import (
    CARD_SCORERS,
    COMPONENT_PRICES,
    DEFAULT_DIFFICULTY,
    MAGNITUDE_ATAN_LIMIT,
    MAGNITUDE_MAX_STEPS,
    MAGNITUDE_SCALE,
    MAGNITUDE_STEP_DIVISOR,
    MAGNITUDES,
    MATCH_GROUPS,
    NEGATIVE_CHANCE,
    NEGATIVE_DOUBLE_FACTOR,
    NEGATIVE_FACTOR,
    PACK_STRUCTURE_DIAMOND_CHANCE,
    PACK_STRUCTURE_GOLDEN_CHANCE,
    PACK_STRUCTURE_NEGATIVE_CHANCE,
    PIPE_GROUP_SHAPES,
    RESOURCE_PACK_FACTOR,
    RESOURCE_THRESHOLD,
    SIGNED_MAGNITUDE_UNITS,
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
    Trial,
    block_price_for,
    card_description,
    card_price_for,
    card_scorer,
    effect_component_price,
    effect_description,
    magnitude_is_signed,
    magnitude_precision,
    magnitude_step,
    match_group_card,
    match_group_card_meta,
    match_group_label,
    match_group_trigger,
    negate_item_magnitudes,
    pack_price,
    paired_shape,
    points_text,
    resource_points_for,
    scorer_component_price,
    scorer_description,
    shape_description,
)

BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
GRAY = (128, 128, 128)
RED = (255, 50, 50)
BLUE = (50, 50, 255)
GREEN = (50, 255, 50)
YELLOW = (255, 255, 50)
ORANGE = (255, 165, 0)

SQRT_2 = np.sqrt(2)

# Constants
SCREEN_WIDTH = 1200
SCREEN_HEIGHT = 800
GRID_SIZE = 40  # Size of each grid cell in pixels
# How far (px) the mouse has to move with the button down before a press on the
# board counts as a DRAG that scrolls the view rather than a click (see
# InputMixin.handle_events / Game.pan_board). Small enough to feel immediate,
# large enough that a shaky click never scrolls the board.
PAN_THRESHOLD = 4

# How many cards and how many actions the player may own. The player may hold ANY
# NUMBER of either (user requests: "make the player able to have any number of
# cards", "make the player able to have infinitely many actions", and again "make
# the player able to have unlimited cards"), so Game.max_cards and
# Game.max_actions both answer SLOTS_UNLIMITED and nothing ever refuses a card or
# an action for want of room. MAX_CARDS stays as the FIVE-SLOT AREA Stencil's
# rule was written against — cards.stencil_units counts its empty slots, and the
# card's line says so ("for each of the 5 card slots no other card fills") — so it
# keeps the numbers it promises instead of counting to infinity.
MAX_CARDS = 5
SLOTS_UNLIMITED = 999

MARGIN_TOP = 0
# The top bar's three parts are PANELS floating over the board (user request:
# "Make each part of the top bar an overlay over the board instead of a separate
# section, so each part of the top bar should have a gap between it and the edge
# of the screen"), not one strip: each is a rounded plate with PANEL_GAP of board
# showing between it and the screen's edges, and the BOARD runs underneath all of
# them (see MARBLE_BOX_COORDS). They keep the three-section reading order — the
# player's own numbers on the left, the run's score in the middle and the run's
# rule and the buttons on the right — with an equal gap between neighbours.
PANEL_GAP = 10
# The height of the TALLEST part (the score panel), which is what the panel
# heights are measured from.
TOP_BAR_HEIGHT = 108
# The three panels, left to right. LEFT holds six stat boxes, MIDDLE the nine
# score boxes, RIGHT the trial box and the buttons.
TOP_BAR_LEFT_RECT = pygame.Rect(PANEL_GAP, PANEL_GAP, 373, 86)
TOP_BAR_MIDDLE_RECT = pygame.Rect(393, PANEL_GAP, 483, TOP_BAR_HEIGHT)
TOP_BAR_RIGHT_RECT = pygame.Rect(SCREEN_WIDTH - PANEL_GAP - 304, PANEL_GAP,
                                 304, TOP_BAR_HEIGHT)
# LEFT's six stat boxes: one row, all the same size, reading left to right as
# cash, the last run's cash, energy, runs failed, the level and the roll the
# player is on. The first four carry a bar (see STAT_BAR_HEIGHT); the level and
# roll boxes carry none.
STAT_BOX_COUNT = 6
STAT_BOX_HEIGHT = 74
STAT_BOX_GAP = 4
STAT_BOX_PAD = 6
STAT_BOX_WIDTH = ((TOP_BAR_LEFT_RECT.width - 2 * STAT_BOX_PAD
                   - (STAT_BOX_COUNT - 1) * STAT_BOX_GAP) // STAT_BOX_COUNT)
STAT_BOX_RECTS = tuple(
    pygame.Rect(TOP_BAR_LEFT_RECT.x + STAT_BOX_PAD
                + index * (STAT_BOX_WIDTH + STAT_BOX_GAP),
                TOP_BAR_LEFT_RECT.y + STAT_BOX_PAD,
                STAT_BOX_WIDTH, STAT_BOX_HEIGHT)
    for index in range(STAT_BOX_COUNT))
# The strip along the bottom of the SCREEN that carries the game's message — the
# one line of feedback the shop, a sale or a refusal leaves behind (see
# ui.draw_shop_message).
BAR_MESSAGE_RECT = pygame.Rect(10, SCREEN_HEIGHT - 30, 400, 26)
# The bottom-left speech bubble spoken by the game's character (see
# character.py / ui.draw_shop_message). It holds a portrait on the left, a
# nameplate and up to three wrapped lines of dialogue.
CHARACTER_BOX_RECT = pygame.Rect(10, SCREEN_HEIGHT - 78, 460, 68)
CHARACTER_PORTRAIT_SIZE = 48
CHARACTER_BOX_PAD = 8
CHARACTER_NAME_HEIGHT = 14
CHARACTER_TEXT_WIDTH = (CHARACTER_BOX_RECT.width - CHARACTER_BOX_PAD * 3
                        - CHARACTER_PORTRAIT_SIZE)
CHARACTER_MAX_LINES = 3
# The bar along the bottom of a stat box: a dark trough with a coloured fill
# showing what fraction of the box's own cap the number has reached.
STAT_BAR_HEIGHT = 8
# The runs the player may fail before losing: the third failure ends the game
# (see Game._finish_run), so the "runs failed" bar is full at 3. It is defined
# beside TOTAL_RUNS/REQUIRED_RUNS_TO_WIN below, where those counts are set.
# MIDDLE's nine score boxes: three rows of three, read left to right then down.
SCORE_BOX_GAP = 4
SCORE_BOX_PAD = 6
SCORE_BOX_WIDTH = (TOP_BAR_MIDDLE_RECT.width - 2 * SCORE_BOX_PAD
                   - 2 * SCORE_BOX_GAP) // 3
SCORE_BOX_HEIGHT = (TOP_BAR_HEIGHT - 2 * SCORE_BOX_PAD
                    - 2 * SCORE_BOX_GAP) // 3
SCORE_BOX_RECTS = tuple(
    pygame.Rect(TOP_BAR_MIDDLE_RECT.x + SCORE_BOX_PAD
                + column * (SCORE_BOX_WIDTH + SCORE_BOX_GAP),
                TOP_BAR_MIDDLE_RECT.y + SCORE_BOX_PAD
                + row * (SCORE_BOX_HEIGHT + SCORE_BOX_GAP),
                SCORE_BOX_WIDTH, SCORE_BOX_HEIGHT)
    for row in range(3) for column in range(3))
# The score panel IS the middle section: the nine boxes sit in it.
SCORE_PANEL_RECT = pygame.Rect(TOP_BAR_MIDDLE_RECT)
# The board: the whole screen, UNDERNEATH the panels (user request: "Make each
# part of the top bar an overlay over the board"). It is INFINITELY large (its
# squares are addressed by any integer coordinate — see Game.board_cell_at), and
# this rect is only the WINDOW onto it: the part the player can see at once. The
# camera (Game.camera) decides which squares are in the window, so dragging the
# board scrolls it, and (0, 0) is simply the square at the window's top-left
# corner when the camera is at rest.
MARBLE_BOX_COORDS = (0, 0, SCREEN_WIDTH, SCREEN_HEIGHT)
# The board's zoom (user request: "allow the player to zoom in and out of the
# board"): how many SCREEN pixels one world pixel takes up. 1.0 is the board as
# it has always been drawn, 0.5 shows twice as much of it at half size and 2.0
# twice as little at double. It is CONTINUOUS — the mouse wheel multiplies it by
# ZOOM_STEP a notch, with NO zoom-in or zoom-out limit (user requests: "make
# zoom continuous instead of discrete" and "remove the zoom in/out limits
# (infinite zoom in or out)"). ZOOM_FLOOR / ZOOM_CEIL are not limits the wheel
# stops at: they are only the point where a float zoom could no longer name a
# number of pixels (or would overflow one), so no reachable zoom is refused.
ZOOM_DEFAULT = 1.0
ZOOM_FLOOR = 1e-6
ZOOM_CEIL = 1e6
# How much one mouse-wheel notch zooms: multiplying rather than adding keeps a
# notch the same SIZE of change wherever the zoom happens to be.
ZOOM_STEP = 1.1
# The right-hand column: the trial box at the top, then the shop. The inventory
# panel, the card tray and the action row used to live between them; the board
# IS the inventory now (user request), so those areas are gone and every owned
# item stands on a board square instead.
CARD_COLOR = (210, 180, 60)  # gold card look for cards in the shop and on the board
# The shelf's LOGICAL grid: the shape Shop.refresh deals into (5 item slots,
# 3 pack slots and Picky's bonus offers below them). The
# panel that used to be drawn here is gone (user request: "completely remove the
# shop's box") — every offer is an item lying on the board now — but the grid
# still decides how many offers a shelf holds and which slot each one came from
# (see Shop.reseat / Shop.slot_key). Its height is therefore a slot count, NOT
# the top bar's height: the bar is shorter than this grid, and the offers it
# counts stand on board squares, so the two never had to match.
SHOP_COORDS = (0, 0, 400, 200)  # x, y, width, height of the shelf's logical grid
# The trial box: the LEFT half of the bar's right PANEL (its two buy options are
# its two halves, see ui.draw_trial_display). The panel floats over the board, so
# its contents sit PANEL_GAP + 2 in from the screen's top and right edges.
TRIAL_BOX_COORDS = (SCREEN_WIDTH - PANEL_GAP - 304 + 2, PANEL_GAP + 2, 150, 104)
# ...and the RIGHT half's three rows, from the top down: the main menu, the deck
# view, and the board-square row (user request: "the main menu button, the deck
# view button, and the board square button, in that order"). The board-square
# row is TWO buttons, side by side: the left one BUYS a Board Unit and the right
# one UNLOCKS squares when toggled (user request: "split the board square button
# into 2 buttons: one that buys a board square, and the other that unlocks board
# squares when toggled").
RETURN_TO_MENU_BUTTON_RECT = pygame.Rect(TOP_BAR_RIGHT_RECT.x + 156,
                                        PANEL_GAP + 4, 144, 30)
DECK_BUTTON_RECT = pygame.Rect(TOP_BAR_RIGHT_RECT.x + 156,
                               PANEL_GAP + 38, 144, 30)
BOARD_UNIT_BUTTON_RECT = pygame.Rect(TOP_BAR_RIGHT_RECT.x + 156,
                                     PANEL_GAP + 72, 70, 30)
UNLOCK_BUTTON_RECT = pygame.Rect(TOP_BAR_RIGHT_RECT.x + 230,
                                 PANEL_GAP + 72, 70, 30)
# The HOME button: the board's view put back where the save began (user request:
# "add a home button below the board square button that sets the position and
# zoom to what it was when the save was created"). It hangs under the
# board-square row, outside the bar's right panel, which has room for its three
# rows and no more.
HOME_BUTTON_RECT = pygame.Rect(TOP_BAR_RIGHT_RECT.x + 156,
                               TOP_BAR_RIGHT_RECT.bottom + 4, 144, 30)
# The roll-speed toggle: cycles the physics/simulation rate of a roll through
# these values, under the HOME button.
ROLL_SPEED_VALUES = (0.25, 0.5, 1.0, 2.0, 3.0)
DEFAULT_ROLL_SPEED = 1.0
ROLL_SPEED_BUTTON_RECT = pygame.Rect(HOME_BUTTON_RECT.x,
                                     HOME_BUTTON_RECT.bottom + 4,
                                     HOME_BUTTON_RECT.width, 30)
SHOP_GRID_COLS = SHOP_COORDS[2] // GRID_SIZE
SHOP_GRID_ROWS = SHOP_COORDS[3] // GRID_SIZE

BG_COLOR = (255, 50, 50)
MARBLE_BOX_COLOR = (255, 100, 100)
# The top bar's backplate: a dark strip the game's furniture sits on, so the bar
# reads as a HUD over the board rather than a part of it.
BAR_COLOR = (26, 26, 32)
FONT_SCALE = 0.7
GARET_FONT_PATH = "fonts/garet-heavy.otf"
TITLE_FONT_PATH = "fonts/MARBLERUN.ttf"
# The nominal size behind every font in the game, keyed by the role that draws
# with it: Game.__init__ builds one Font per entry, ONCE, and hands the table
# to ui (see ui.bind_fonts). The numbers are the sizes the ui's own small text
# used to be built at through pygame's EMBEDDED default font — garet-heavy's
# glyphs are a good deal taller than that font's at the same nominal size (an
# 11px garet-heavy "Chips" is as tall as a 16px default-font one), so
# FONT_SCALE is what brings a role's ink back to the size it already had.
FONT_SIZES = {
    "mini": 14,      # a Spirit token's label and badge, the "v1" tag
    "tiny": 16,      # key/portal numbers, the "+" marker, the "v2" tag
    "small": 18,     # the sidebar's text
    # The sidebar's COMMENT line, under the info box's name: the same size as
    # the text it sits above, slanted (see ui.draw_item_info).
    "italic": 18,
    "tile": 20,      # a condition tile's letter glyph (an unknown condition)
    "glyph": 22,     # a card/action letter glyph, and the 8 ball's digit
    "font": 24,      # the standard text
    "required": 34,  # the required score
    "total": 52,     # score totals
}
BORD_WIDTH = 6
# The score the first run asks for, and the start of the schedule every later
# run's target grows from (see main.get_next_required_score). Every required
# score is this number's schedule, so raising it tenfold raises the whole game's
# targets tenfold (user request: "multiply all required scores by 10").
REQUIRED_SCORE_START = 1000
REQUIRED_SCORES = [REQUIRED_SCORE_START]
# The score every run starts from, before a card, scorer or upgrade adds to it:
# the chips and mult that _compute_total_score raises to the exponent. Kept here
# so the reset paths and the tests read one number.
RUN_BASE_CHIPS = 30
RUN_BASE_MULT = 4
# Total-score exponent: total = (chips * mult) ** exponent, where the exponent
# is an EQUAL-weight linear combination of the run's time, distance, and
# uniqueness. Each factor is normalized to 0..1 and more of it is always
# better (no par time).
TIME_IDEAL = 2.0  # ideal time for max time contribution
TIME_SCALE = 50.0  # leniency on how close time can be for more exponent effect
# How much of the quadratic overshoot PAST the ideal time a run has to pay: the
# time factor is 1 - TIME_PENALTY_SHARE * (run_time - ideal) ** 2 / TIME_SCALE,
# so the share is the penalty's own dial (user request: "halve the penalty for
# having time longer than the threshold" — it was 1.0, i.e. the bare curve).
TIME_PENALTY_SHARE = 0.5
# The distance the score's distance factor is measured against: the factor is
# atan(px / DISTANCE_SCALE) * 2 / pi, so this many pixels is a 1/2 contribution
# (see Game._score_factors). User request: "make the distance exponent increase
# 50% faster" — the scale is the original 5000 shrunk by a third, so every pixel
# buys 1.5x the factor it used to and the 1/2 point falls at 3333 px rather than
# 5000. Infinity's straight line reads the same scale (see rolling.infinity_factor),
# so its anchor moves with it.
DISTANCE_SCALE = 10000.0
UNIQUE_SCALE = 20  # unique shape/effect/scorer types for a 1/2 uniqueness contribution
CASH_SCALE = 25
# The time factor's ceiling: the value a run at or under the ideal time earns
# (see Game._score_factors). Nothing can earn more than it, however fast the run;
# the Watch whole card is what slows the DECAY below it (see
# MAGNITUDES.WATCH_TIME_PENALTY), so a long run pays a fifth of the time
# penalty it otherwise would.
TIME_GOOD_MAX = 1.0
# The Infinity whole card swaps the DISTANCE and UNIQUENESS factors — both
# saturating curves, `atan(value / scale) * 2 / pi` — for straight lines. Each
# line is pinned to its curve at the card's anchor magnitude (MAGNITUDES.
# INFINITY_ANCHOR, 0.75 by default): the factor value where the line and the
# curve agree, so the card changes the curve's SHAPE and not its scale. Below
# the anchor the line pays LESS than the curve did, above it more, and it never
# levels off (see infinity_factor / Game._score_factors).
INFINITY_ANCHOR = MAGNITUDES.INFINITY_ANCHOR
# tan() of the angle the anchor sits at, so the pinned point is exact: the
# saturating curve reads INFINITY_ANCHOR at SCALE * tan(INFINITY_ANCHOR * pi/2)
# — 12071 px of travel, or 48.3 types, for the game's own two scales.
INFINITY_ANCHOR_TANGENT = math.tan(INFINITY_ANCHOR * math.pi / 2)
QUICK_SCALE = MAGNITUDES.SCORERS[Scorer.QUICK]  # mult a Quick block grants per px/s
RECENT_SPEED_DECAY = 0.9
# Rule 1 — EFFECT RESONANCE (user request: "make effects scale the scorers of the
# block they are on based on their magnitude"). A block's scorer pays out in
# proportion to the strength of the effects the block was built with:
#
#     factor = 1 + RESONANCE_SHARE * sum(rolled / average - 1)
#
# summed over the block's SCALABLE effects (the ones with a magnitude in
# components.Effect.MAGNITUDE — a piston's launch, a black hole's pull, a
# conveyor's belt, a rotate's spin, and so on). An effect rolled at its average is
# worth exactly 1 (the term is 0), so a block built with plain-average parts pays
# precisely what its scorer says; a strong roll pays more and a weak one less, and
# carrying several strong effects adds their deviations up, which is what makes
# "build one block out of several parts" a decision instead of decoration. On/off
# effects (Fragile, Slippery, Zipper, Splitter) have no magnitude to compare,
# so they neither help nor hurt. The SHARE is the dial: 0 switches the whole
# rule off.
RESONANCE_SHARE = 0.5
# The factor never falls below this. A roll can land at 0.2x its average and a
# block can carry several effects, so the raw sum can go well under -1 — a floor
# keeps a pile of weak effects WEAK instead of turning its payoff negative (or
# letting a bad roll silence a block entirely).
RESONANCE_MIN = 0.25
# Growing/Shrinking blocks multiply the marble's signed size by their own
# magnitude factors on each fresh touch (2 and 0.5 at the catalogue average).
# Shrinking clamps the absolute size at MIN_MARBLE_RADIUS so a marble never
# shrinks to nothing, and Growing stops after GROW_MAX_TRIGGERS touches (user
# request: "make the growing effect trigger a maximum of 4 times") so a marble
# cannot grow without bound. Shrinking may roll a negative factor: the marble's
# size then goes negative, which inverts its colors and negates the magnitudes
# of the blocks it touches.
GROW_RADIUS_FACTOR = 2.0
GROW_MAX_TRIGGERS = 4
SHRINK_RADIUS_FACTOR = 0.5
MIN_MARBLE_RADIUS = 1.0
# Marble trails: small marble-colored dots shrink and fade behind a moving
# marble. TRAIL_SPACING is the distance (px) between dots, TRAIL_LIFE how long
# each dot lasts, and TRAIL_RADIUS_SCALE the dot's starting size as a fraction
# of the marble's radius.
TRAIL_SPACING = 4.0
TRAIL_LIFE = 0.6
TRAIL_RADIUS_SCALE = 0.5
# Trials: exactly one run-wide modifier per run. Hands tied takes this many
# triggers away from a random 1/4 of the marble-box blocks: a block that could
# score 3 times scores twice instead, and one out of triggers entirely (0) is
# silenced for the run (see Game._trigger_limit).
TRIAL_TRIGGER_PENALTY = 1
# The Concert whole card hands every block that is not a plain rect AND has both
# an effect and a scorer one extra trigger per run (see Game._trigger_limit).
CONCERT_TRIGGER_BONUS = 1
SHOP_MESSAGE_DURATION = 90  # Frames a shop purchase message stays visible
# Seconds between autosaves while a game is being played (see
# Game._tick_autosave): the game otherwise only saves when the player presses P
# or quits, so a long session could lose everything since the last one.
AUTOSAVE_INTERVAL = 30.0
# The offer row's old slot layout: SHOP_ITEM_SLOTS structures plus
# SHOP_PACK_SLOTS item packs. The board's shelf deals NOTHING now (structures are
# part of the level and the per-run packs are gone -- see Shop.refresh), so these
# only say where a save written before that change re-seats the offers it still
# holds. The SHOP STRUCTURE's overlay deals its own counter from them (see
# config.SHOP_STRUCTURE_ITEMS / SHOP_STRUCTURE_PACKS).
SHOP_ITEM_SLOTS = 5
SHOP_PACK_SLOTS = 3
SHOP_ITEM_ROW = 1
# The packs share the offer row, to the RIGHT of the item offers: the shelf has
# room for one row of tiles.
SHOP_PACK_ROW = SHOP_ITEM_ROW
SHOP_PACK_COL = SHOP_ITEM_SLOTS + 1
# The row Picky's extra offers start on, below the offers' price row (they fill
# it left to right and wrap onto the rows under it — see Shop.refresh/reseat).
SHOP_BONUS_ROW = 3
# How many times a shelf slot or a pack option re-rolls to avoid repeating
# something already on the shelf (or already in the pack) before accepting the
# duplicate: enough to keep a full shelf varied, few enough that a pool which
# cannot fill every slot (a player who owns most of the cards) still fills them.
OFFER_DUPLICATE_TRIES = 8
# How many times a random BLOCK is rolled before the last one is kept. A block
# has no catalogue entry to draw from — every one is generated — so its own tier
# is applied by keeping a roll with its tier's weight (see
# Shop._random_block_offer): a dear block is kept 1 in 5 times, so a Legendary
# block comes up as rarely as a Legendary card does. The cap only bounds the
# worst case; a Common roll (weight 1.0) is always kept on the first try.
BLOCK_OFFER_TRIES = 8
# The player's DECK: every item they own. The board shows a HAND of
# HAND_SIZE items drawn from it (see Game._cycle_deck), and the rest wait in the
# deck until the next run draws them again. The Start and Finish blocks are
# never in the deck — they stay on the board so a run can always be built.
# This is the STARTING hand size (user request: "draw new items equal to the
# player's hand size, which starts at 6"); Foresight and the Dealer card widen
# it, so the number the game asks for is Game.hand_size.
HAND_SIZE = 6
SHOP_ACTION_SLOTS = 2
# --- The SHOP structure's counter (see Structure.SHOP) ------------------------
# User request: "add a new structure, the 'shop'. when the right tool is used on
# it, it shows a pop-up with the original shop from before the game restructure:
# 10 items plus a reroll button." The overlay deals SHOP_STRUCTURE_ITEMS loose
# offers (a shape, effect, scorer, block, card or action, its kind drawn by that
# pack type's RARITY: see components.Pack.SHELF_KINDS) and SHOP_STRUCTURE_PACKS
# item packs, and its reroll charges SHOP_REFRESH_COST (or spends a free one).
SHOP_STRUCTURE_ITEMS = 7
SHOP_STRUCTURE_PACKS = 3
SHOP_STRUCTURE_OFFERS = SHOP_STRUCTURE_ITEMS + SHOP_STRUCTURE_PACKS
# The overlay's grid: five tiles across, so ten offers read as two rows.
SHOP_OVERLAY_COLS = 5
# --- Pack sizes (user request: "the player can upgrade any pack's size for a
# certain price") --------------------------------------------------------------
# An ITEM pack walks components.Pack.SIZE_ORDER (Normal -> Giga) and an upgrade
# costs what the bigger pack's own price costs extra (see items.pack_price), so
# the step is priced exactly like the goods.
# A BALL pack gives marbles directly: it offers MarbleItems of any rarity, not
# marble packs. Its base pack size is 4 options and it keeps 1 (user request:
# "the ball pack should have a pack size of 4, keep 1"). A size step adds one
# more option (4 -> 5, the top of the ladder) and it still keeps one.
BALL_PACK_BASE_SIZE = 4
BALL_PACK_MIN_SIZE = 4
BALL_PACK_MAX_SIZE = 5
BALL_PACK_KEEP = 1
BALL_PACK_TOP_KEEP = 1
# What one step up the ball pack's ladder costs, keyed by the size it upgrades
# FROM. The old 3-option rung is kept so an old save can still be priced when
# it steps up to the 4-option base.
BALL_PACK_UPGRADE_COSTS = {3: 45, 4: 80}
# The marker pack_type of the SHAPE pop-up S opens with nothing selected — a
# pack of every shape a plain block can be built with (user request: "when the
# player assembles a block with no scorer or effects by just pressing s with
# nothing selected, create a pop-up using the same code as that of a pack, and
# allow the player to assemble that block with any shape of their choice and
# with no effects or scorer"). Typed once in components (a marker string, like
# a ball or a marble pack's) and re-exported here with the rest of the tunables.
SHAPE_PICK_PACK = components.SHAPE_PICK_PACK
# Spirit tokens (see Action.SPIRIT): a token keeps the whole block a Spirit
# destroyed and is drawn as that block (see ui.draw_token). A token is PART of
# the inventory rather than an area of its own: it takes the inventory cell
# right after the items the inventory holds (see Game._token_rect), and the
# panel is drawn large enough to hold both. MAX_TOKENS is how many the
# inventory can hold in all.
MAX_TOKENS = 999
# The "run" a Spirit token's Random/Lucky block is tagged with: the reward was
# decided when the block was sacrificed and is KEPT for every run the token
# covers, so its tag is not a run number and never goes stale — replaying a run
# or loading a save cannot reroll what the token pays (see
# Game._run_random_result / _roll_kept_reward).
KEPT_ROLL_RUN = "kept"
# Service fees and upgrade costs are all 20% lower than the original
# (rounded down): 25->20, 70->56, 50->40, 40->32. Upgrading an action from v1
# to v2 costs ACTION_UPGRADE_COST (was 300, then 240, now a flat 200), times
# that action's own multiplier — only the Expansion's is not 1 (see
# Action.UPGRADE_COST_MULTIPLIER, and Game._action_upgrade_cost for the one
# place the sum is worked out).
ACTION_UPGRADE_COST = 200  # Cash to upgrade an action from v1 to v2
# A shop (or granted) action is usually v1; this often it arrives as v2
# already, which is a straight saving of that action's own upgrade price (see
# random_action_version and Game._v2_shelf_note).
ACTION_V2_CHANCE = 0.01
SHOP_REFRESH_COST = 20  # Cash cost to reroll the shop
# What the four later actions move (see their handlers in Game._action_*).
EXPANSION_SQUARES = MAGNITUDES.EXPANSION_BOARD_UNITS
BRAINSTORM_REROLLS = MAGNITUDES.BRAINSTORM_REROLLS
BRAINSTORM_REROLLS_V2 = MAGNITUDES.BRAINSTORM_REROLLS * 2
MASS_PRODUCTION_RUN_FACTOR = MAGNITUDES.MASS_PRODUCTION_FACTOR
MASS_PRODUCTION_FOREVER_FACTOR = MAGNITUDES.MASS_PRODUCTION_FOREVER_FACTOR
GRACE_RUN_XMULT = MAGNITUDES.GRACE_XMULT
TRIAL_CHANGE_COST = 50  # Cash to swap this run's trial for a different random one
TRIAL_DISABLE_COST = 100  # Cash to play this run with no trial at all
DISASSEMBLE_COST = 30  # Cash cost to break a block back into its parts (user request: "make disassembling cost $30")
# COMMENTED OUT with the conditions: the cash cost to split a splittable card
# back into its two halves. A card is unsplittable now (see the card builder's
# note below), so nothing charges this fee.
# CARD_DISASSEMBLE_COST = 56
DUPLICATE_PRICE_INCREMENT = 0.5  # per-purchase price factor: each copy of a component
                                 # bought (directly or inside a block) raises its price
                                 # by this fraction of the base, with diminishing returns
# Raising a block's trigger limit costs this flat price (see
# _trigger_upgrade_cost). The Coupon card multiplies it by its own magnitude
# (0.75 by default) and the inflation trial marks it up afterwards; each upgrade
# still counts as a purchase of the block's scorer for that scorer's shop price.
TRIGGER_UPGRADE_COST = 100
# A portal pair can be travelled through at most this many times per ROLL (a
# marble teleporting through either portal counts once); once the pair is used
# up it stops teleporting until the next roll hands the budget back (see
# Game._refill_portal_uses). This caps the free movement a portal pair can
# provide each roll (user request: "portals should be able to teleport a marble
# 100 times per roll, not per level", and later "make the "portal" effect have a
# max of 10 uses instead of 100"). The number itself lives in components, because
# the effect's own line states it; this is the same number re-exported.
PORTAL_MAX_ACTIVATIONS = components.PORTAL_MAX_ACTIVATIONS
ROUND_COUNT = 8  # Rounds in a full game
RUNS_PER_ROUND = 3  # Marble runs per round
TOTAL_RUNS = ROUND_COUNT * RUNS_PER_ROUND  # 24 runs per game
REQUIRED_RUNS_TO_WIN = 22  # Meet the score target in at least 22 of the 24 runs to win (failing 3 runs means defeat)
# The runs the player may fail before losing: failing 3 runs ends the game (see
# Game._finish_run), so this is also the cap on the "runs failed" stat box's bar.
FAILURES_ALLOWED = TOTAL_RUNS - REQUIRED_RUNS_TO_WIN + 1
# Marble-box fire: when the player's score passes the required score during
# a run, flat solid-colour flames (see fire.py) rise along the screen's
# BOTTOM edge. The fire is larger the more the score beats the target and
# gradually dies down once the run is over.
FIRE_MAX_INTENSITY = 3.0  # cap on the fire's strength (score-excess ratio)
FIRE_RISE_SPEED = 2.0  # fire strength gained per second while passing the run
FIRE_DECAY_SPEED = 1.5  # fire strength lost per second after the run ends
# The two flat colours every fire in the game is drawn with: an orange body
# with a hotter yellow core. The board fire and a burning marble's halo/trail
# share these so their art never drifts apart.
FIRE_BODY_COLOR = (255, 105, 8)
FIRE_CORE_COLOR = (255, 225, 110)
# Screen shake: while the fire burns, the whole frame is thrown off-centre, and
# the size of the throw follows the fire (user request: "Add screen shake with a
# shake amount proportional to fire intensity"). At FIRE_MAX_INTENSITY the screen
# is off by SHAKE_MAX_PIXELS at most; SHAKE_RATE is how fast the jitter swings,
# which is what makes it a shake rather than a lean.
SHAKE_MAX_PIXELS = 6.0
SHAKE_RATE = 26.0
# A Bomb going off shakes the screen itself, on top of whatever the fire is doing
# (user request: "add screen shake when a bomb goes off"): the burst throws the
# frame SHAKE_BURST_PIXELS at the instant of the bang and dies away in a straight
# line over SHAKE_BURST_SECONDS, so it reads as one sharp hit rather than a
# rumble. It is a separate source from the fire because the fire follows the
# SCORE — a bomb on an unburning board would otherwise shake nothing at all.
SHAKE_BURST_PIXELS = 10.0
SHAKE_BURST_SECONDS = 0.4
# How fast the bar's score boxes roll up to a new value, in 1/s (user request:
# "Start on the juice sprint ..." — see Game._tick_score_display). This is a
# DISPLAY only: Game.score_chips / score_mult / score_total are what the game
# reads (the target, the fire, the save) and are never touched by the roll.
SCORE_TICK_RATE = 14.0
# Mouse parallax (user request: "add a parallax effect that moves every element
# on the screen when the player's mouse is in different positions, as if the
# background, board, and its items are in the far back of the screen, with the
# top bar and marble area hovers over the background (meaning that they move
# less than the background as the player moves their mouse)"): the world — the
# background, the board and everything on it — slides by up to
# PARALLAX_WORLD_PIXELS from the middle of the window to a corner, the top bar
# and the marble column by PARALLAX_HUD_PIXELS (so they read as hovering over
# it), and the front layers — an open pack, the shop counter, the info box, the
# deck, the game-over screen — do not move at all. PARALLAX_RESPONSE is how fast
# the frame eases toward the pointer (1/s), so the slide is smooth rather than
# snapped: see Game.parallax_target / view_camera / hud_parallax.
PARALLAX_WORLD_PIXELS = 9.0
PARALLAX_HUD_PIXELS = 3.0
PARALLAX_RESPONSE = 12.0
# Within this many pixels of what the pointer asks for, the parallax LANDS on
# it rather than easing forever: a pointer left alone comes to rest at exactly
# its own offset (and one in the middle of the window at exactly no shift).
PARALLAX_SNAP = 0.05
# Fixed UI button/overlay rects. These used to be Game methods returning a
# constant rect; they are now module-level constants (the parameterized
# upgrade_card_rect method stays, since it depends on an index).
# COMMENTED OUT: shop rerolling (user request: "comment out shop rerolling for
# now"). The reroll button is not drawn and its click is not wired (see
# ui.draw_bar_readouts / InputMixin.handle_events).
# SHOP_REFRESH_BUTTON_RECT = pygame.Rect(SHOP_COORDS[0] + SHOP_COORDS[2] - 112,
#                                        SHOP_COORDS[1] + 8, 104, 24)
# Where the bar's message strip sits (see BAR_MESSAGE_RECT) and the width the
# bar's readouts are laid out in.
BAR_TEXT_X = 10
BAR_TEXT_Y = 8
BAR_TEXT_WIDTH = 380
# The DECK button: a bar button that opens the deck overlay, showing every item
# the player owns and how many of them were drawn into the hand for the run
# (the player's hand size — see Game.hand_size / ui.draw_deck_button /
# ui.draw_deck_overlay). It is the middle of the right section's three buttons,
# under MAIN MENU and over BOARD UNIT (see RETURN_TO_MENU_BUTTON_RECT).
DECK_OVERLAY_BUTTON_RECT = pygame.Rect(SCREEN_WIDTH // 2 - 90, SCREEN_HEIGHT - 60,
                                      180, 36)
# The BOARD UNIT button, under the DECK button: buying one adds a Board Unit to
# the player's hand, which a click on a locked square spends to open it (see
# Game._buy_board_unit / ui.draw_board_unit_button). It is a bar button rather
# than a shop offer (user request: "make board slots a button in the top bar
# instead of a shop item"), so it is always buyable and never clutters the shelf.
# Its right-hand neighbour, the UNLOCK toggle (see UNLOCK_BUTTON_RECT /
# Game.toggle_board_unlock), is the other half of the old single button: with it
# on, clicking a locked square opens it.
# The trial display in the right section's left half. Its LEFT half buys a
# different random trial and its RIGHT half buys no trial for the run (see
# _click_trial_display); hovering it shows both prices.
TRIAL_BOX_RECT = pygame.Rect(TRIAL_BOX_COORDS)
# Energy: the budget for the four TOOLS (user request). Using the shovel,
# flashlight, screwdriver or hammer spends one (see Game._apply_tool), and it is
# set back to the player's MAX when a ROLL or a LEVEL changes (see
# Game._refill_energy), so opening structures is a per-roll decision. It is the
# third of the bar's six stat boxes, written "now/max" over a bar of the same
# fraction (see ui.draw_stat_boxes).
MAX_ENERGY = 3
ENERGY_COLOR = (110, 205, 255)  # a charged point of energy
# Energy PAST the player's budget — an item granted it on top of the whole bar a
# roll hands back (user request: "The player can have a higher current energy
# than their max energy") — is drawn in this colour, so the extra point reads as
# extra rather than hiding behind a full-looking bar.
ENERGY_BONUS_COLOR = (255, 208, 84)
# The marble COLUMN in the top bar (user request: "turn the marble area into
# just a column of marbles, where the bottom one is used for the run and the
# other marbles drop to fill its space. the column should be 15 marbles high,
# which is its capacity").
#
# It replaces the box the marbles used to be piled in (and the drain sunk into
# that box's floor): the marbles stand in ONE column of 15 SLOTS, the FRONT
# slot holds the marble the next roll uses, and when that one is spent every
# marble above it slides down a slot (see marble.MarbleColumn and
# Game.sync_marble_column). There is no physics any more — the column is a
# queue, and T rolls the marble at its front. Its ORDER is the player's: a
# marble dragged along the column changes which one falls next (see
# Game.begin_marble_drag).
#
# The column stands at the BOTTOM-RIGHT of the screen, VERTICAL, floating over
# the board like the bar's panels (user request: "Move the marble area to the
# bottom-right of the screen, and make it vertical instead of horizontal with the
# marble about to be used at the bottom"). The FRONT marble — the one the next T
# rolls — is the BOTTOM slot, and the marbles behind it stack UPWARDS; the count
# ("9/15") sits to the left of the tube, beside the front slot.
MARBLE_COLUMN_CAPACITY = 15
# What that capacity becomes for a player holding Satoru Gojo ("you can have
# infinite marbles"): a cap no grant can overrun, so nothing is withheld and no
# marble pick is refused (see Game.marble_column_free). The TUBE is still drawn
# MARBLE_COLUMN_CAPACITY slots tall — that is the room the HUD has, not the
# tray's limit — and the marbles behind the last visible slot slide down as the
# run spends the ones in front.
MARBLE_COLUMN_UNLIMITED = float("inf")
MARBLE_COLUMN_SLOT = 24         # px one marble's slot takes, top to bottom
MARBLE_COLUMN_PAD = 2           # px between the tube's wall and the slots
MARBLE_COLUMN_RECT = pygame.Rect(
    SCREEN_WIDTH - PANEL_GAP - (MARBLE_COLUMN_SLOT + 2 * MARBLE_COLUMN_PAD),
    SCREEN_HEIGHT - PANEL_GAP
    - (MARBLE_COLUMN_CAPACITY * MARBLE_COLUMN_SLOT + 2 * MARBLE_COLUMN_PAD),
    MARBLE_COLUMN_SLOT + 2 * MARBLE_COLUMN_PAD,
    MARBLE_COLUMN_CAPACITY * MARBLE_COLUMN_SLOT + 2 * MARBLE_COLUMN_PAD)
MARBLE_TRAY_COLOR = (150, 205, 255)   # the tube's rim and its caption
MARBLE_COLUMN_COLOR = (12, 14, 20)    # the tube's inside
MARBLE_LOADED_COLOR = (255, 215, 0)   # the front slot: the marble T rolls
GAME_OVER_MENU_BUTTON_RECT = pygame.Rect(SCREEN_WIDTH // 2 - 320, 560, 200, 48)
GAME_OVER_NEW_BUTTON_RECT = pygame.Rect(SCREEN_WIDTH // 2 - 100, 560, 200, 48)
GAME_OVER_CONTINUE_BUTTON_RECT = pygame.Rect(SCREEN_WIDTH // 2 + 120, 560, 200, 48)
GAME_OVER_KEEP_BUTTON_RECT = pygame.Rect(SCREEN_WIDTH // 2 - 160, 496, 320, 48)
ACHIEVEMENTS_BUTTON_RECT = pygame.Rect(SCREEN_WIDTH // 2 - 100, 580, 200, 48)
UPGRADES_BUTTON_RECT = pygame.Rect(SCREEN_WIDTH // 2 - 320, 580, 200, 48)
COLLECTION_BUTTON_RECT = pygame.Rect(SCREEN_WIDTH // 2 + 120, 580, 200, 48)
# The bottom-left PROFILE button on the title screen: opens the expandable
# profile-switch list (see ui.profile_menu_geometry).
PROFILE_BUTTON_RECT = pygame.Rect(12, SCREEN_HEIGHT - 52, 220, 42)
COLLECTION_BACK_BUTTON_RECT = pygame.Rect(SCREEN_WIDTH // 2 - 110, SCREEN_HEIGHT - 80, 220, 48)
UPGRADES_BACK_BUTTON_RECT = pygame.Rect(SCREEN_WIDTH // 2 - 110, SCREEN_HEIGHT - 80, 220, 48)
ACHIEVEMENTS_RETURN_BUTTON_RECT = pygame.Rect(SCREEN_WIDTH // 2 - 110, SCREEN_HEIGHT - 80, 220, 48)
MARBLE_BACK_BUTTON_RECT = pygame.Rect(SCREEN_WIDTH // 2 - 100, 658, 200, 44)
# The new-save screen's START button: everything the screen asks for is a
# preference (mode, difficulty, upgrades), so one button begins the game. There
# is no marble to pick — a save is dealt a COLUMN of them and a ball pack every
# run (see config.MARBLE_COLUMN_RECT and Game._place_ball_pack).
MARBLE_START_BUTTON_RECT = pygame.Rect(SCREEN_WIDTH // 2 - 160, 568, 320, 60)
MARBLE_UPGRADES_TOGGLE_RECT = pygame.Rect(SCREEN_WIDTH // 2 - 190, 492, 380, 46)
# The new-save screen's optional SEED text field: typed text seeds the whole
# save's random stream; leaving it blank generates a random seed.
MARBLE_SEED_INPUT_RECT = pygame.Rect(SCREEN_WIDTH // 2 - 190, 444, 380, 34)
SEED_MAX_LENGTH = 32
# The new-save screen's GAME MODE picker (user request: "make saves have 2
# different modes: endless and adventure"): two centred buttons above the
# difficulty row, one per components.Mode. The chosen one is filled gold, so
# the save being started reads as Adventure or Endless before its first marble
# is picked.
MARBLE_MODE_ADVENTURE_RECT = pygame.Rect(SCREEN_WIDTH // 2 - 232, 214, 220, 44)
MARBLE_MODE_ENDLESS_RECT = pygame.Rect(SCREEN_WIDTH // 2 + 12, 214, 220, 44)
# The upgrade button: a tile drawn over the board just under the trial box (the
# left half of the bar's right panel) for the selected action (v1 -> v2), pack
# (one size step) or block (one trigger limit). It sits left of the HOME button,
# which took the column under the board-square row (see HOME_BUTTON_RECT).
ACTION_UPGRADE_RECT = pygame.Rect(TOP_BAR_RIGHT_RECT.x + 4,
                                  TOP_BAR_RIGHT_RECT.bottom + 4, 144, 36)
# --- What the two former "slot" actions give instead (Inaction, Foresight) -----
# User requests: "after using 2 of the 'inaction' card, make the player gain 1 max
# energy. after using the card 'foresight', make the player draw 1 extra item
# each run." Cards are unlimited now (see Game.max_cards) and action slots were
# never the point of these two, so they hand over a permanent RUN bonus instead:
# Inaction does nothing twice and the player's energy budget grows by
# MAGNITUDES.INACTION_ENERGY (a v2 Inaction buys the second use outright), and
# Foresight widens every run's hand by one item (a v2 by two).
INACTION_USES_PER_ENERGY = round(1 / MAGNITUDES.INACTION_ENERGY)
FORESIGHT_EXTRA_DRAWS = MAGNITUDES.FORESIGHT_DRAWS
# The Earthquake whole card: the factor every magnitude a PACK deals is rolled
# at (see Shop._quake -- the packs are the only thing that rolls offers now).
EARTHQUAKE_MAGNITUDE_FACTOR = 1.1
# The Challenger whole card: the factor the trial display's two fees are
# charged at (see Game.trial_change_cost / trial_disable_cost).
CHALLENGER_COST_FACTOR = 0.5
# The Odyssey whole card: the multiple of an item's SELL price the banked item
# pays when it comes back after a run, and the column its banked items are
# shown in. That column is an area of its own, at the right-hand end of the top
# bar, because those items are put AWAY for the run rather than carried.
ODYSSEY_SELL_MULTIPLIER = MAGNITUDES.ODYSSEY_SELL_MULTIPLIER
INACCESSIBLE_COORDS = (1160, 8, GRID_SIZE, GRID_SIZE * 4)
BLOCK_INTERIOR_COLOR = BLACK
MARBLE_COLOR = WHITE
# The board's own extent, in squares: the WINDOW onto the infinite board (see
# MARBLE_BOX_COORDS). Nothing is bounded by it — the board's squares go on for
# ever in every direction — it only says how many of them fit on screen, which
# is what the drawing and the mouse handling walk.
GRID_WIDTH = MARBLE_BOX_COORDS[2] // GRID_SIZE
GRID_HEIGHT = MARBLE_BOX_COORDS[3] // GRID_SIZE
# The dynamic board: a new game starts with a block of squares unlocked
# (BOARD_START_WIDTH x BOARD_START_HEIGHT), centered in the window, leaving a
# locked ring all around it. The start region is a SMALL 4x4 patch (user
# request: "make the size of the starting unlocked board squares just 4x4
# units"): the level the run plays opens its own shape around it (see
# Game._open_level_region), so the patch is the floor the player can always
# count on rather than the whole board. Buying a Board Unit in the shop
# (BOARD_UNIT_PRICE, always offered in the rightmost cell of the shop's offer
# row) lets the player click any locked square to unlock it so the marble can
# travel there and items can be laid out on it. Locked squares act as solid
# walls. The unlocked state (and Board Units in hand) is saved with a game and
# restored when its slot loads; only starting a BRAND-NEW game locks the board
# back down to this starting region.
BOARD_START_WIDTH = 4
BOARD_START_HEIGHT = 4
# ENDLESS saves start on a 5x5 patch instead (user request: "In endless mode, make
# the board start with a 5x5 grid of unlocked board units, and make the start
# block start in the center of this square"): an endless board is conserved
# across runs (see components.EndlessLevel), so its starting patch is the whole
# floor the player will ever have until they buy Board Units.
ENDLESS_BOARD_START = 5
# The HEIGHT rule: a block n rows ABOVE the START block has every magnitude
# multiplied by (1 + n * HEIGHT_MAGNITUDE_MULTIPLIER) — 4% per row, so one row up
# is x1.04 and one row below is x0.96 (user request: "If a block is located 'n'
# units above the start block, where n can be negative, multiply all of its
# magnitudes ... by (1 + n/HEIGHT_MAGNITUDE_MULTIPLIER), where
# HEIGHT_MAGNITUDE_MULTIPLIER starts at 0.04 at the beginning of the game").
# The game keeps its own copy (Game.height_magnitude_multiplier, saved), so a
# later upgrade can raise it; this is the value a new game starts with.
HEIGHT_MAGNITUDE_MULTIPLIER = 0.04
# A block far BELOW the start block would fall through zero, so the factor is
# floored here: a low block is weak, never silent or actively harmful.
MIN_HEIGHT_FACTOR = 0.05
# Unlocking one locked board square costs this much (user request: "make board
# squares cost $7").
BOARD_UNIT_PRICE = 7
# The Mineshaft whole card makes Board Units cost this share of their original
# price (the card's own magnitude).
MINESHAFT_BOARD_UNIT_FACTOR = MAGNITUDES.MINESHAFT_PRICE_FACTOR
# The Coupon whole card multiplies the price of raising a block's trigger limit
# (and shop options) by this share of it; the Market whole card refunds this
# fraction of an item's price when it is sold (the plain sale is a half).
COUPON_PRICE_FACTOR = MAGNITUDES.COUPON_MULTIPLIER
MARKET_SELL_FRACTION = 0.75
# The Pedestal whole card retriggers the scorer of the first this-many blocks
# the marble touches in a run, and the Watch whole card lets only the first
# this-many touched blocks contribute score at all (so one run keeps a list of
# at most the larger of the two: see Game.run_first_blocks).
PEDESTAL_RETRIGGERS = 3
WATCH_BLOCK_LIMIT = 8
# The Brain Loop whole card's chance of handing over a random action on a fresh
# touch of a Sticky block (see Game._brain_loop_roll). It is the card's own
# chance magnitude now, a decimal rather than the fraction 1/3 (user request:
# "for all fractions that an item contains ..., convert that fraction into a
# decimal and make that decimal a magnitude").
BRAIN_LOOP_ACTION_CHANCE = MAGNITUDES.BRAIN_LOOP_CHANCE
# The Gate whole card's reward for one trip through a lock: one standard chips
# unit (+30 chips), paid by Game._gate_key_and_lock every time a marble that
# collected the lock's Key passes through it.
GATE_PASS_CHIPS = MAGNITUDES.GATE_PASS_CHIPS
# The Fountain whole card pays +0.25 xMult for every sliding window of
# this-many PIPE-GROUP touches (Pipe, Drain, Pipe Bend — see
# components.PIPE_GROUP_SHAPES) a marble makes in a row without touching
# anything else. Repeats count and consecutive windows overlap (1, 2, 3, 4
# pays twice); Game._count_pipe_streak counts them, read at the end of the run.
FOUNTAIN_STREAK_LENGTH = 3
# The Inferno whole card adds this to the total-score exponent.
INFERNO_EXPONENT_BONUS = MAGNITUDES.INFERNO_EXPONENT_BONUS
# The Tesseract whole card permanently gains this much xMult for every shop
# reroll (saved with the game; banked at the start of each run and applied when
# the run ends).
TESSERACT_REROLL_XMULT = MAGNITUDES.TESSERACT_REROLL_XMULT
# The Essence whole card: $50 at the end of every run, one card slot fewer in
# the area while it is owned, and this many random permanent Spirit tokens when
# it is sold (see Game._card_sold_message / _grant_permanent_tokens).
ESSENCE_RUN_CASH = MAGNITUDES.ESSENCE_RUN_CASH
ESSENCE_TOKENS = 2
FPS = 60
DT = 1.0 / FPS
# The Procrastination whole card sends a finished run back in time: when every
# marble has finished, each one returns to the motion state it had this many
# seconds ago (its own magnitude, MAGNITUDES.PROCRASTINATION_REWIND_SECONDS)
# and flies again with every block trigger refilled (see
# Game._procrastination_rewind). One snapshot is kept per frame; a marble's
# history is sized for the furthest rewind its player's cards carry, with this
# many seconds as the floor.
PROCRASTINATION_REWIND_SECONDS = MAGNITUDES.PROCRASTINATION_REWIND_SECONDS
PROCRASTINATION_REWIND_FRAMES = max(1, round(PROCRASTINATION_REWIND_SECONDS / DT))

# Physics constants
MAX_MARBLE_RECURSION = 3
MAX_MARBLE_SPEED = 6000  # px/s, clamps runaway speed to bound simulation cost
MAX_SUB_STEPS = 64  # Hard cap on movement sub-steps per update
MAX_STEP_DISTANCE = 4.0  # px per sub-step; <= 2 * MARBLE_RADIUS prevents tunneling
GRAVITY = 2500  # pixels/s^2
# How long a change to a marble's gravity lasts — a GRAVITY block's redirect and
# the Vertigo trial's direction alike (user request: "make the gravity effect
# and vertigo trial only their changes to gravity for 1 second"). Typed once in
# components, because the effect's own line states it (see GRAVITY_CHANGE_SECONDS
# there); it is re-exported here with the rest of the tunables.
GRAVITY_CHANGE_SECONDS = components.GRAVITY_CHANGE_SECONDS
MARBLE_RADIUS = 8
MARBLE_MASS = 1 # scales gravity and air resistance
# The Singularity trial makes the marble gain mass at this rate (mass per
# second), so it falls ever faster over the course of the run. It used to be
# 0.5, a FINAL boss's rate; as an ordinary run modifier it climbs more slowly
# (user request: "make singularity increase mass more slowly").
SINGULARITY_MASS_GROWTH = 0.2
# The Sky High trial's factor on the run's required score (user request: "make
# sky high give 2x required score"; it tripled the target as a final boss).
SKY_HIGH_SCORE_FACTOR = 2.0
FRICTION_COEFFICIENT = 1
ROLLING_FRICTION = 0
RESTITUTION = 0  # Bounciness factor for walls
# Two contact normals at least this parallel (cos 5 degrees) are ONE surface:
# adjacent blocks that make up a single flat floor bounce the marble once,
# not once per block (see PhysicsEngine._resolve_block_overlaps).
SAME_SURFACE_DOT = 0.996
BOUNCY_RESTITUTION = Effect.MAGNITUDE[Effect.BOUNCY] / 100.0  # the AVERAGE: every bouncy block rolls its own % (see roll_effect_magnitude)
# A sticky block holds the marble in place for this long (its own magnitude,
# rolled per block) and then throws it back the way it came at its SECOND
# magnitude — the fraction STICKY_EJECT_FRACTION averages (see
# components.Effect.MAGNITUDES and PhysicsEngine.resolve_collision). The two
# numbers below are the damping the GUM BALL marble springs off with (see
# Game._apply_marble_touch): the kept fraction is 1 / (1 + speed /
# STICKY_SPEED_REF), so STICKY_SPEED_REF is the impact speed that keeps ~half
# the speed.
STICKY_DURATION = Effect.MAGNITUDE[Effect.STICKY]  # seconds the marble is held against a sticky block (the AVERAGE; each sticky block rolls its own)
STICKY_SPEED_REF = 1200.0  # px/s impact at which about half the speed is kept
STICKY_MIN_KEEP = 0.05  # never keep less than this fraction of the speed
# The palette used to pick a rubber ball's two random half-colors.
RUBBER_BALL_COLORS = [
    (235, 70, 70), (70, 150, 235), (70, 210, 120), (240, 200, 60),
    (175, 100, 225), (60, 205, 215),
]
# A ping-pong ball is very light (mass 0.35): it bounces a little off blocks
# and borders (restitution 0.35), falls at the same speed as a normal marble
# (gravity does not scale below mass 1), and effect pushes (pistons, bouncy
# blocks, rotating blocks, accelerators, black holes) act ~1/mass = ~2.86x
# harder on it (all of it from components.MARBLE_STATS).
# The palette used to pick a ping-pong ball's two random half-colors.
PING_PONG_COLORS = [
    (240, 240, 232), (255, 150, 40), (255, 205, 90),
]
# The ping-pong ball's mass and bounciness, read from the ONE marble table that
# says what every type plays like (components.MARBLE_STATS) rather than repeated
# here: these names are kept because the tests and the old notes read them.
PING_PONG_MASS = components.marble_stats(components.MarbleType.PING_PONG)["mass"]
PING_PONG_RESTITUTION = components.marble_stats(
    components.MarbleType.PING_PONG)["restitution"]
# The gum ball's two random half-colours: the bright sweets a gumball machine
# deals (see MARBLE_PALETTE).
GUM_BALL_COLORS = [
    (255, 105, 170), (150, 90, 235), (255, 160, 90), (90, 220, 190),
]
# ONE palette per marble type: the colours its art is drawn with (see
# marble._configure_marble_type). Two or more make a two-tone marble whose two
# halves are picked at random from the list; exactly two are also used as the
# fixed pair of an art that needs its own two shades (the steel ball's metal and
# its shadow). User request: "make each marble have different art that matches
# its name and is unique from each marble's art today."
MARBLE_PALETTE: dict[int, tuple] = {
    MarbleType.VANILLA: ((232, 232, 238),),
    MarbleType.EIGHT_BALL: ((12, 12, 16), (250, 250, 250)),
    MarbleType.RUBBER_BALL: tuple(RUBBER_BALL_COLORS),
    MarbleType.PING_PONG: tuple(PING_PONG_COLORS),
    MarbleType.SPLITTER_BALL: ((120, 235, 255), (40, 90, 160)),
    MarbleType.GUM_BALL: tuple(GUM_BALL_COLORS),
    MarbleType.GHOST_BALL: ((236, 244, 255), (150, 200, 230)),
    MarbleType.STEEL_BALL: ((190, 198, 210), (95, 105, 120)),
    MarbleType.FEATHER_BALL: ((250, 246, 228), (200, 175, 120)),
    MarbleType.GLASS_BALL: ((190, 245, 240), (70, 170, 175)),
    MarbleType.BLUNT_BALL: ((110, 116, 130), (240, 220, 90)),
    MarbleType.LOADED_BALL: ((246, 246, 250), (30, 30, 40)),
    MarbleType.SUPER_BALL: ((255, 90, 160), (255, 220, 60)),
    MarbleType.BOULDER: ((140, 120, 100), (80, 66, 54)),
    MarbleType.ANTIGRAVITY_BALL: ((200, 225, 255), (120, 150, 255)),
    MarbleType.BBAALLLL: ((255, 175, 92), (108, 72, 210)),
    MarbleType.MIDAS_BALL: ((250, 210, 90), (142, 96, 28)),
    MarbleType.MIMIC_BALL: ((160, 120, 250), (255, 130, 190)),
    MarbleType.MONEYBALL: ((120, 220, 145), (30, 95, 65)),
    MarbleType.HEX_BALL: ((190, 70, 220), (70, 20, 80)),
}
# The "|" whole card rewrites the total score as |x| ^ 1.11. The exponent is a
# plain rule constant, not a magnitude (user request: "1.11 is NOT a magnitude").
ABS_CARD_EXPONENT = 1.11
# How long a DISPLAYED marble (a codex cell, a pack's option, the new-save
# screen's ladder) takes for one full turn. A displayed marble is not being
# played, so nothing moves it: it turns slowly instead, which is what shows its
# painted face is a rolling surface (see marble.display_marble).
MARBLE_DISPLAY_TURN_SECONDS = 6.0
# The Gum Ball sticks where it first lands and then springs off (user request:
# "gumball (rare)"): how long it is held, and the fraction of its speed it keeps
# when it lets go (the speed-dependent damping STICKY_SPEED_REF describes).
GUM_STICK_SECONDS = 0.35
GUM_STICK_KEEP = 0.45
# The Ghost Ball re-phases for this long after every blow it lands (its first
# second of phasing comes from components.MARBLE_STATS "phase").
GHOST_PHASE_AFTER_HIT = 0.5
# The Glass Ball's one big blow: what it multiplies its damage by before it
# shatters (user request: "glass ball (rare)").
GLASS_BALL_DAMAGE_FACTOR = 3.0
AIR_RESISTANCE = 0
ACCELERATION_FORCE = Effect.MAGNITUDE[Effect.ACCELERATOR]  # the AVERAGE: every accelerator block rolls its own force
PISTON_FORCE = Effect.MAGNITUDE[Effect.PISTON]  # px/s launch speed; the AVERAGE, each piston block rolls its own
BLACK_HOLE_FORCE = Effect.MAGNITUDE[Effect.BLACK_HOLE]  # px/s^2 of pull at the edge of the range; the AVERAGE, each black hole rolls its own
BLACK_HOLE_RANGE = 160  # px: how far a black-hole block pulls the marble
BLACK_HOLE_MIN_DIST = 40  # px: clamps the pull so it doesn't explode at contact
ROTATE_SPEED = Effect.MAGNITUDE[Effect.ROTATE]  # deg/s; the AVERAGE, each rotate block rolls its own spin
ROTATE_FLING = 10  # px/s tangential launch speed from a rotating shape's surface
# Extra shape geometry. The peg is a small solid circle (a compact obstacle);
# the sawtooth is a row of small upward teeth along the bottom of the unit; the
# platform and corner legs are half a cell thick (see the Block geometry).
PEG_RADIUS = 5
SAWTOOTH_TEETH = 4
SAWTOOTH_HEIGHT = 13
# The cradle's valley: how deep the V is cut from the cell's top edge and how
# wide its flat floor is. The floor is wider than a marble so the marble rests
# on it (a single, stable contact) instead of wedging between the walls, and
# the slab below closes the cell so it can never slip out the bottom.
# COMMENTED OUT with the shape itself (user request: "comment out the cradle
# shape"): the two floor constants and everything that used them.
# CRADLE_FLOOR_DEPTH = 20
# CRADLE_FLOOR_HALF = 12
# Tuning for the newer effects. A conveyor is a BELT: it carries the marble
# along its surface at CONVEYOR_SPEED (a constant, like a real belt, so it does
# not accelerate the marble); a phase block makes the marble pass through every
# block for PHASE_DURATION seconds; a splitter never lets the marble count grow
# past MAX_MARBLES, since every marble is simulated each frame.
CONVEYOR_SPEED = Effect.MAGNITUDE[Effect.CONVEYOR]  # px/s a conveyor carries a marble along at (the AVERAGE; each belt rolls its own)
PHASE_DURATION = Effect.MAGNITUDE[Effect.PHASE]  # seconds of no block collisions after a phase touch (the AVERAGE; each phase block rolls its own)
MAX_MARBLES = 16  # cap on marbles alive at once (splitter copies included)
# The Phantom trial starts every marble inside a block pass-through window for
# this many seconds (see Game._release_start_marble): the same 0.3 seconds a
# phase block's average grants, taken straight from the effect's own magnitude so
# the trial and the block can never drift apart (user request: "Make the 'phantom'
# trial give 0.3 seconds of phase, and make the 'phase' scorer give the same
# amount"). The trial grants it rather than a block the player built, so it is the
# AVERAGE and not a rolled one.
PHANTOM_PHASE_SECONDS = Effect.MAGNITUDE[Effect.PHASE]
# The Vertigo trial's gravity: every direction EXCEPT straight down (the
# trial-free default — a Vertigo run that changed nothing would just be a
# missing trial), as unit vectors. Which one a run pulls in is rolled once by
# Game._roll_trial_decision and stored as an index in the run's trial decision,
# so a replay (R or T) and a loaded save pull the same way.
VERTIGO_DIRECTIONS = ((0.0, -1.0), (-1.0, 0.0), (1.0, 0.0))