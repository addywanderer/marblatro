"""Everything that draws on the screen for Marblatro.

All rendering lives here: the block/marble drawing, the marble box / shop /
card drawing helpers, the floating screen elements (TrailParticle,
ScoreParticle, Popup), and every Game screen (title, game, HUD, game over,
marble select, upgrades, collection, achievements). Functions that used to be
methods take the object they draw as their first argument (``draw_block(block,
...)``, ``draw_marble(marble, ...)``, ``draw(game)``). main.py re-exports the
public names and keeps thin delegating method wrappers (``Block.draw``,
``Marble.draw``, ``Game.draw``, ...), so call sites and tests keep working.
"""

import math
import random
import sys

import numpy as np
import pygame

import fire
import scaled_canvas

# main.py defines the constants/classes/modules these helpers draw and the
# modules the screens need; bind whatever module is actually running main.py at
# import time (the physics.py sys.modules pattern).
if "main" in sys.modules:
    _ui_source = sys.modules["main"]
elif "__main__" in sys.modules and hasattr(sys.modules["__main__"], "Block"):
    _ui_source = sys.modules["__main__"]
else:  # pragma: no cover - only when ui.py is imported standalone
    import main as _ui_source

BG_COLOR = _ui_source.BG_COLOR
BAR_COLOR = _ui_source.BAR_COLOR
BAR_TEXT_X = _ui_source.BAR_TEXT_X
BAR_TEXT_Y = _ui_source.BAR_TEXT_Y
BAR_TEXT_WIDTH = _ui_source.BAR_TEXT_WIDTH
BAR_MESSAGE_RECT = _ui_source.BAR_MESSAGE_RECT
CHARACTER_BOX_RECT = _ui_source.CHARACTER_BOX_RECT
CHARACTER_PORTRAIT_SIZE = _ui_source.CHARACTER_PORTRAIT_SIZE
CHARACTER_BOX_PAD = _ui_source.CHARACTER_BOX_PAD
CHARACTER_NAME_HEIGHT = _ui_source.CHARACTER_NAME_HEIGHT
CHARACTER_TEXT_WIDTH = _ui_source.CHARACTER_TEXT_WIDTH
CHARACTER_MAX_LINES = _ui_source.CHARACTER_MAX_LINES
character = _ui_source.character
tutorial = _ui_source.tutorial
DECK_BUTTON_RECT = _ui_source.DECK_BUTTON_RECT
DECK_OVERLAY_BUTTON_RECT = _ui_source.DECK_OVERLAY_BUTTON_RECT
ENERGY_COLOR = _ui_source.ENERGY_COLOR
ENERGY_BONUS_COLOR = _ui_source.ENERGY_BONUS_COLOR
MAX_ENERGY = _ui_source.MAX_ENERGY
BLACK = _ui_source.BLACK
BLOCK_INTERIOR_COLOR = _ui_source.BLOCK_INTERIOR_COLOR
BLUE = _ui_source.BLUE
BORD_WIDTH = _ui_source.BORD_WIDTH
BOARD_UNIT_BUTTON_RECT = _ui_source.BOARD_UNIT_BUTTON_RECT
UNLOCK_BUTTON_RECT = _ui_source.UNLOCK_BUTTON_RECT
HOME_BUTTON_RECT = _ui_source.HOME_BUTTON_RECT
ROLL_SPEED_BUTTON_RECT = _ui_source.ROLL_SPEED_BUTTON_RECT
DEFAULT_ROLL_SPEED = _ui_source.DEFAULT_ROLL_SPEED
BOARD_UNIT_PRICE = _ui_source.BOARD_UNIT_PRICE
ACTION_UPGRADE_COST = _ui_source.ACTION_UPGRADE_COST
ACTION_UPGRADE_RECT = _ui_source.ACTION_UPGRADE_RECT
CARD_COLOR = _ui_source.CARD_COLOR
Difficulty = _ui_source.Difficulty
Mode = _ui_source.Mode
GRAY = _ui_source.GRAY
GREEN = _ui_source.GREEN
GRID_HEIGHT = _ui_source.GRID_HEIGHT
GRID_SIZE = _ui_source.GRID_SIZE
FONT_SIZES = _ui_source.FONT_SIZES
FONT_SCALE = _ui_source.FONT_SCALE
GARET_FONT_PATH = _ui_source.GARET_FONT_PATH
TITLE_FONT_PATH = _ui_source.TITLE_FONT_PATH
GRID_WIDTH = _ui_source.GRID_WIDTH
INACCESSIBLE_COORDS = _ui_source.INACCESSIBLE_COORDS
MARBLE_BOX_COLOR = _ui_source.MARBLE_BOX_COLOR
MARBLE_BOX_COORDS = _ui_source.MARBLE_BOX_COORDS
MARBLE_RADIUS = _ui_source.MARBLE_RADIUS
ORANGE = _ui_source.ORANGE
PEG_RADIUS = _ui_source.PEG_RADIUS
points_text = _ui_source.points_text
resource_point_label = _ui_source.resource_point_label
RED = _ui_source.RED
ROUND_COUNT = _ui_source.ROUND_COUNT
RUNS_PER_ROUND = _ui_source.RUNS_PER_ROUND
SCREEN_HEIGHT = _ui_source.SCREEN_HEIGHT
SCREEN_WIDTH = _ui_source.SCREEN_WIDTH
SCORE_PANEL_RECT = _ui_source.SCORE_PANEL_RECT
SCORE_BOX_RECTS = _ui_source.SCORE_BOX_RECTS
STAT_BOX_RECTS = _ui_source.STAT_BOX_RECTS
STAT_BAR_HEIGHT = _ui_source.STAT_BAR_HEIGHT
FAILURES_ALLOWED = _ui_source.FAILURES_ALLOWED
TOP_BAR_LEFT_RECT = _ui_source.TOP_BAR_LEFT_RECT
TOP_BAR_MIDDLE_RECT = _ui_source.TOP_BAR_MIDDLE_RECT
TOP_BAR_RIGHT_RECT = _ui_source.TOP_BAR_RIGHT_RECT
SHOP_COORDS = _ui_source.SHOP_COORDS
SHOP_OVERLAY_COLS = _ui_source.SHOP_OVERLAY_COLS
SHOP_STRUCTURE_OFFERS = _ui_source.SHOP_STRUCTURE_OFFERS
TOP_BAR_HEIGHT = _ui_source.TOP_BAR_HEIGHT
PANEL_GAP = _ui_source.PANEL_GAP
FIRE_MAX_INTENSITY = _ui_source.FIRE_MAX_INTENSITY
SHAKE_MAX_PIXELS = _ui_source.SHAKE_MAX_PIXELS
SHAKE_RATE = _ui_source.SHAKE_RATE
SHAKE_BURST_PIXELS = _ui_source.SHAKE_BURST_PIXELS
SHAKE_BURST_SECONDS = _ui_source.SHAKE_BURST_SECONDS
SHOP_REFRESH_COST = _ui_source.SHOP_REFRESH_COST
TOTAL_RUNS = _ui_source.TOTAL_RUNS
TRAIL_LIFE = _ui_source.TRAIL_LIFE
TRAIL_RADIUS_SCALE = _ui_source.TRAIL_RADIUS_SCALE
TRAIL_SPACING = _ui_source.TRAIL_SPACING
TRIAL_BOX_COORDS = _ui_source.TRIAL_BOX_COORDS
TRIAL_CHANGE_COST = _ui_source.TRIAL_CHANGE_COST
TRIAL_DISABLE_COST = _ui_source.TRIAL_DISABLE_COST
WHITE = _ui_source.WHITE
YELLOW = _ui_source.YELLOW
# Fixed UI button/overlay rects (the constant-rect Game methods moved here).
ACHIEVEMENTS_BUTTON_RECT = _ui_source.ACHIEVEMENTS_BUTTON_RECT
ACHIEVEMENTS_RETURN_BUTTON_RECT = _ui_source.ACHIEVEMENTS_RETURN_BUTTON_RECT
ACTION_UPGRADE_RECT = _ui_source.ACTION_UPGRADE_RECT
COLLECTION_BACK_BUTTON_RECT = _ui_source.COLLECTION_BACK_BUTTON_RECT
COLLECTION_BUTTON_RECT = _ui_source.COLLECTION_BUTTON_RECT
PROFILE_BUTTON_RECT = _ui_source.PROFILE_BUTTON_RECT
GAME_OVER_CONTINUE_BUTTON_RECT = _ui_source.GAME_OVER_CONTINUE_BUTTON_RECT
GAME_OVER_KEEP_BUTTON_RECT = _ui_source.GAME_OVER_KEEP_BUTTON_RECT
GAME_OVER_MENU_BUTTON_RECT = _ui_source.GAME_OVER_MENU_BUTTON_RECT
GAME_OVER_NEW_BUTTON_RECT = _ui_source.GAME_OVER_NEW_BUTTON_RECT
MARBLE_BACK_BUTTON_RECT = _ui_source.MARBLE_BACK_BUTTON_RECT
MARBLE_MODE_ADVENTURE_RECT = _ui_source.MARBLE_MODE_ADVENTURE_RECT
MARBLE_MODE_ENDLESS_RECT = _ui_source.MARBLE_MODE_ENDLESS_RECT
MARBLE_START_BUTTON_RECT = _ui_source.MARBLE_START_BUTTON_RECT
MARBLE_SEED_INPUT_RECT = _ui_source.MARBLE_SEED_INPUT_RECT
MARBLE_UPGRADES_TOGGLE_RECT = _ui_source.MARBLE_UPGRADES_TOGGLE_RECT
RETURN_TO_MENU_BUTTON_RECT = _ui_source.RETURN_TO_MENU_BUTTON_RECT
# COMMENTED OUT with shop rerolling (see config.py): the reroll button is gone.
# SHOP_REFRESH_BUTTON_RECT = _ui_source.SHOP_REFRESH_BUTTON_RECT
TRIAL_BOX_RECT = _ui_source.TRIAL_BOX_RECT
UPGRADES_BACK_BUTTON_RECT = _ui_source.UPGRADES_BACK_BUTTON_RECT
UPGRADES_BUTTON_RECT = _ui_source.UPGRADES_BUTTON_RECT
ActionItem = _ui_source.ActionItem
Block = _ui_source.Block
BlockItem = _ui_source.BlockItem
CardItem = _ui_source.CardItem
ModifierItem = _ui_source.ModifierItem
PassiveItem = _ui_source.PassiveItem
StructureItem = _ui_source.StructureItem
ToolItem = _ui_source.ToolItem
MarbleType = _ui_source.MarbleType
Marble = _ui_source.Marble
_configure_marble_type = _ui_source._configure_marble_type
display_marble = _ui_source.display_marble
RUBBER_BALL_COLORS = _ui_source.RUBBER_BALL_COLORS
PING_PONG_COLORS = _ui_source.PING_PONG_COLORS
MARBLE_COLUMN_RECT = _ui_source.MARBLE_COLUMN_RECT
MARBLE_COLUMN_CAPACITY = _ui_source.MARBLE_COLUMN_CAPACITY
MARBLE_COLUMN_SLOT = _ui_source.MARBLE_COLUMN_SLOT
MARBLE_COLUMN_PAD = _ui_source.MARBLE_COLUMN_PAD
MARBLE_TRAY_COLOR = _ui_source.MARBLE_TRAY_COLOR
MARBLE_COLUMN_COLOR = _ui_source.MARBLE_COLUMN_COLOR
MARBLE_LOADED_COLOR = _ui_source.MARBLE_LOADED_COLOR
achievements = _ui_source.achievements
collection = _ui_source.collection
crt = _ui_source.crt
juice = _ui_source.juice
metagame = _ui_source.metagame
profiles = _ui_source.profiles
save_system = _ui_source.save_system

# ---------------------------------------------------------------------------
# The shared fonts. Every font in the game is built ONCE, in Game.__init__,
# which hands the table over here while it is still building itself. Most of
# the drawing helpers below are handed a bare surface rather than the Game, so
# they cannot read game.font: they used to build a throwaway embedded default
# font on every frame instead (the marble "+" marker, the key/portal numbers,
# the Spirit token labels, the 8 ball's digit, the letter glyphs an id with no
# art falls back to) — a per-frame allocation in the wrong typeface.
# ---------------------------------------------------------------------------
FONTS = {}


def bind_fonts(fonts):
    """Adopt the Game's font table. Called once, from Game.__init__."""
    FONTS.clear()
    FONTS.update(fonts)


def font(role):
    """The shared font for a role (a key of main.FONT_SIZES, or "title").

    While the zoomed board is being drawn the role is handed back as a
    _WorldFont instead: the board is drawn at the window's own resolution (see
    scaled_canvas), so text drawn into it is rendered at the zoom's own pixel
    size rather than stretched up from its unzoomed size.
    """
    if role not in FONTS:
        raise KeyError(f"ui.font({role!r}) was asked for before the fonts were "
                       "bound — a Game has to exist before anything draws")
    face = FONTS[role]
    canvas = scaled_canvas.ACTIVE
    if canvas is None:
        return face
    return _WorldFont(face, role, canvas.scale)


# Fonts built for the board's zoom (see _WorldFont), and the runs of text they
# have already rendered. Both are cleared once they grow past their limits,
# since the zoom is continuous and could otherwise keep one of each forever.
_SCALED_FONTS = {}
_SCALED_FONTS_LIMIT = 64
_SCALED_TEXT_CACHE = {}
_SCALED_TEXT_LIMIT = 512


def _scaled_font_size(role, scale):
    """The pixel size a role's typeface is drawn at on a board at ``scale``."""
    if role == "title":
        return max(1, round(90 * scale))
    base = FONT_SIZES.get(role, FONT_SIZES.get("font"))
    return max(1, round(base * FONT_SCALE * scale))


def _scaled_font_face(role, px_size):
    """A font of ROLE's typeface ``px_size`` pixels tall (cached)."""
    key = (role, px_size)
    face = _SCALED_FONTS.get(key)
    if face is None:
        if role == "title":
            face = pygame.font.Font(TITLE_FONT_PATH, px_size)
        else:
            face = pygame.font.Font(GARET_FONT_PATH, px_size)
            if role == "italic":
                face.set_italic(True)
        if len(_SCALED_FONTS) >= _SCALED_FONTS_LIMIT:
            _SCALED_FONTS.clear()
        _SCALED_FONTS[key] = face
    return face


def _render_scaled_text(role, px_size, text, antialias, color, background=None):
    """TEXT in a role's typeface at ``px_size`` pixels, cached by all of it."""
    key = (role, px_size, text, antialias, tuple(color), background)
    surface = _SCALED_TEXT_CACHE.get(key)
    if surface is None:
        face = _scaled_font_face(role, px_size)
        surface = face.render(text, antialias, color, background)
        if len(_SCALED_TEXT_CACHE) >= _SCALED_TEXT_LIMIT:
            _SCALED_TEXT_CACHE.clear()
        _SCALED_TEXT_CACHE[key] = surface
    return surface


def _font_role(face):
    """The role a shared font table entry was bound for, or None."""
    for role, known in FONTS.items():
        if known is face:
            return role
    return None


# The biggest a glyph run is rasterised at, in pixels: the zoom has no limit,
# so a very close zoom would otherwise ask the font engine for letters tens of
# thousands of pixels tall. Past this the run is rendered at the cap and the
# canvas stretches it to the world pixels it stands for (see _crisp_run and
# scaled_canvas.ScaledCanvas._blit_text).
FONT_PIXEL_LIMIT = 1024


def _crisp_run(role, text, antialias, color, background, scale):
    """A run of TEXT in ROLE's typeface rendered for a canvas at ``scale``."""
    px_size = _scaled_font_size(role, scale)
    render_scale, stretched = scale, False
    if px_size > FONT_PIXEL_LIMIT:
        px_size = FONT_PIXEL_LIMIT
        render_scale = px_size / _scaled_font_size(role, 1.0)
        stretched = True
    surface = _render_scaled_text(role, px_size, text, antialias, color,
                                  background)
    return scaled_canvas.CrispText(surface, render_scale, stretched)


class _WorldFont:
    """A shared font rendered at the zoomed board's own pixel size (see font).

    Everything other than ``render`` is the real font's, so code that measures
    with it keeps working; a rendered run comes back as a scaled_canvas.CrispText
    — glyphs at window resolution, measured in world pixels.
    """

    def __init__(self, face, role, scale):
        self._face = face
        self._role = role
        self._scale = float(scale)

    def __getattr__(self, name):
        return getattr(self._face, name)

    def render(self, text, antialias, color, background=None):
        return _crisp_run(self._role, text, antialias, color, background,
                          self._scale)


# NOTE: ``_ui_source`` is kept (not deleted) so block_borders_on() can read
# the LIVE toggle value below.


def block_borders_on():
    """Read the live block-borders toggle from the running main module.

    The game and tests flip ``main.BLOCK_BORDERS_ON`` at runtime, so drawing
    must read the current value rather than a cached snapshot.
    """
    return _ui_source.BLOCK_BORDERS_ON

from components import (
    KEYWORD_ROW_LABEL,
    MATCH_GROUPS,
    SHAPE_PICK_PACK,
    Ability,
    Action,
    Card,
    Component,
    Effect,
    Group,
    Keyword,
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
    Verb,
    item_energy_cost,
    item_roll_signs,
    magnitude_number_texts,
    marble_pack_copies,
    marble_rarity,
    match_group_card_meta,
    match_group_label,
    shade,
)


def _fmt_tenth(value):
    """Format a score value for display, rounded to the nearest tenth.

    The chips/mult/total stay fractional internally; only the on-screen text
    rounds them. A whole number displays plainly (e.g. ``3``), a fractional
    one shows one decimal (e.g. ``3.5``).
    """
    rounded = round(value, 1)
    if float(rounded).is_integer():
        return str(int(rounded))
    return f"{rounded:.1f}"


def draw_marble_box(screen, x, y, w, h, border_color=(30, 30, 30), fill=None):
    """Draw a marble-box-styled grid panel.

    The panel's top-left corner sits at (x, y) pixels and it spans
    GRID_SIZE * w by GRID_SIZE * h pixels, divided into a w x h grid of
    cells. The outer border is thick and the interior lines are thin, the
    same look used for the marble box, the toolbox, and the shop.
    ``border_color`` tints the thick outer border; ``fill`` overrides
    the panel's interior colour, which is how a run's panels take the running
    trial's own colour (see panel_fill). The thick border
    lines are drawn last so they sit in front of the thin interior lines.
    """
    width = GRID_SIZE * w
    height = GRID_SIZE * h
    pygame.draw.rect(screen, MARBLE_BOX_COLOR if fill is None else fill,
                     (x, y, width, height))
    # Thin interior grid lines first.
    for gx in range(1, w):
        gx_x = x + gx * GRID_SIZE
        pygame.draw.line(screen, (30, 30, 30), (gx_x, y), (gx_x, y + height), 1)
    for gy in range(1, h):
        gy_y = y + gy * GRID_SIZE
        pygame.draw.line(screen, (30, 30, 30), (x, gy_y), (x + width - 1, gy_y), 1)
    # The thick outer border, drawn last so it sits in front of the inner
    # lines at the box's edges.
    for gx in (0, w):
        gx_x = x + gx * GRID_SIZE
        bord = -BORD_WIDTH // 2 - 1 if gx == 0 else BORD_WIDTH // 2
        line_w = BORD_WIDTH if gx == 0 else BORD_WIDTH + 1
        pygame.draw.line(screen, border_color, (gx_x + bord, y - BORD_WIDTH),
                         (gx_x + bord, y + height + BORD_WIDTH), line_w)
    for gy in (0, h):
        gy_y = y + gy * GRID_SIZE
        bord = -BORD_WIDTH // 2 - 1 if gy == 0 else BORD_WIDTH // 2
        line_w = BORD_WIDTH if gy == 0 else BORD_WIDTH + 1
        pygame.draw.line(screen, border_color, (x, gy_y + bord),
                         (x + width - 1, gy_y + bord), line_w)


def _draw_locked_boundary(game):
    """Outline the edge between the playable region and the locked squares.

    Every side of an unlocked square that faces a LOCKED square is drawn as a
    thick band in the board's own border colour and weight — the same border
    the box's outer edge gets (both use BORD_WIDTH) — so the playable region
    reads as one solid platform seated in the void instead of as tiles whose
    edges the thin grid lines blur together. Only mixed unlocked/locked sides
    are drawn (each boundary is visited from its unlocked side, so no band is
    drawn twice).

    The band sits ENTIRELY in the void just outside the playable region: its
    inner edge is flush with the shared edge, so a block or a marble sitting on
    the region's edge can never cover it — that is why the band starts a whole
    BORD_WIDTH outside the square instead of straddling the shared edge (and
    why it can be drawn with the board, under the blocks, at all). The outline
    hugs the region the way the outer border hugs the box.

    A band only runs past its own square at an end whose 6x6 corner square
    belongs to a LOCKED square (``up_left`` and friends): that is a corner of
    the region which the two bands meeting there have to fill between them, and
    it is also the only end where running on cannot paint the border over a
    square of the playable region. Everywhere else the bands of the neighbouring
    squares already meet edge to edge, so the outline stays continuous without a
    single pixel of it landing on the region.

    The band is always the dark board border colour, NOT whatever
    ``border_color`` draw_board was handed: the board's frame is a frame, and
    the walls against the locked squares (see Game._board_wall_blocks) are
    invisible physics walls that never finish anything, so they must not be
    painted as if they did.
    """
    def locked(cx, cy):
        """True when that square is still locked.

        The board is infinite, so any square that is not unlocked is locked —
        there is no edge of the board to leave alone any more (the window's own
        edge is just where the drawing stops).
        """
        return game.is_cell_locked(cx, cy)

    x0, y0 = game.cell_to_screen(0, 0)
    for gx, gy in game.visible_cells():
        if game.is_cell_locked(gx, gy):
            continue
        left = x0 + gx * GRID_SIZE
        top = y0 + gy * GRID_SIZE
        right = left + GRID_SIZE
        bottom = top + GRID_SIZE
        # The four squares diagonal to this one: a band covers the 6x6
        # corner square at one of its ends only when that diagonal square
        # is locked, so no band ever reaches onto the playable region.
        over_up = BORD_WIDTH if locked(gx, gy - 1) else 0
        over_down = BORD_WIDTH if locked(gx, gy + 1) else 0
        over_left = BORD_WIDTH if locked(gx - 1, gy) else 0
        over_right = BORD_WIDTH if locked(gx + 1, gy) else 0
        up_left = BORD_WIDTH if locked(gx - 1, gy - 1) else 0
        up_right = BORD_WIDTH if locked(gx + 1, gy - 1) else 0
        down_left = BORD_WIDTH if locked(gx - 1, gy + 1) else 0
        down_right = BORD_WIDTH if locked(gx + 1, gy + 1) else 0
        bands = []
        if over_left:
            bands.append((left - BORD_WIDTH, top - up_left, BORD_WIDTH,
                          GRID_SIZE + up_left + down_left))
        if over_right:
            bands.append((right, top - up_right, BORD_WIDTH,
                          GRID_SIZE + up_right + down_right))
        if over_up:
            bands.append((left - up_left, top - BORD_WIDTH,
                          GRID_SIZE + up_left + up_right, BORD_WIDTH))
        if over_down:
            bands.append((left - down_left, bottom,
                          GRID_SIZE + down_left + down_right, BORD_WIDTH))
        for band in bands:
            pygame.draw.rect(game.screen, (30, 30, 30), band)


def _draw_block_camera(game, block):
    """Draw a board block where the CAMERA puts it.

    Blocks live in world pixels (see Block.rect), so a block is drawn with the
    camera offset applied — to its rect AND to the geometry it cached when it
    was built (see Block.translate_geometry): the drawing code draws those
    cached points, so moving only the rect left every shape whose art comes from
    them — the slope, the curve, the drain, the corner, the key — behind (user
    report: "some blocks do not move to the position they are supposed to be in
    when the player moves the board around"). Both are moved for the length of
    the call and restored immediately, so the simulation's idea of where the
    block is never changes — only where it is seen.
    """
    cam = game.view_camera()
    if cam == (0, 0):
        draw_block(block, game.screen)
        _draw_block_flash(game.screen, block)
        return
    block.rect.move_ip(-cam[0], -cam[1])
    block.translate_geometry(-cam[0], -cam[1])
    try:
        draw_block(block, game.screen)
        _draw_block_flash(game.screen, block)
    finally:
        block.rect.move_ip(cam[0], cam[1])
        block.translate_geometry(cam[0], cam[1])


def _draw_block_flash(screen, block):
    """Mark a block that has just fired: a bright outline that fades away.

    User request: "Start on the juice sprint, but make sure ui effects don't get
    in the way of the player being able to understand ... what is getting
    triggered." The mark is an OUTLINE just inside the block's own cell rather
    than a wash of colour over it, so the shape, the scorer's colour and the
    effect icon all still read while it flashes — and it lasts a quarter of a
    second (see Game._spawn_block_particle, juice.BLOCK_FLASH_SECONDS). It is
    drawn with the blocks, under the marble, so nothing it does can cover the
    ball.
    """
    flash = float(getattr(block, "trigger_flash", 0.0))
    if flash <= 0.0:
        return
    t = min(flash / juice.BLOCK_FLASH_SECONDS, 1.0)
    rect = block.rect.inflate(-4, -4)
    if isinstance(screen, scaled_canvas.ScaledCanvas):
        # The flash is a picture of the block's own square, so it is drawn at
        # the zoom's resolution rather than enlarged with the board.
        surf, layer = screen.layer(rect.size)
        pygame.draw.rect(layer, (255, 250, 210),
                         pygame.Rect(0, 0, rect.width, rect.height), 2,
                         border_radius=4)
        surf.set_alpha(int(230 * t))
        screen.blit_layer(surf, rect)
        return
    surf = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(surf, (255, 250, 210), surf.get_rect(), 2, border_radius=4)
    surf.set_alpha(int(230 * t))
    screen.blit(surf, rect.topleft)


def draw_board(game, border_color=(30, 30, 30)):
    """Draw the board across the whole window, as far as the camera can see.

    The board is infinitely large, so there is no box to draw: the WINDOW is
    filled with the two kinds of square and the player drags the view across the
    rest (see Game.pan_board).

    * An UNLOCKED square gets the normal board fill (the running trial's own
      colour, lightened — see panel_fill).
    * A LOCKED square keeps the BACKGROUND's pattern — the very tessellation the
      screen behind the board is painted with (see draw_background), or the flat
      background colour when no trial is running — so the locked region reads as
      "not board" rather than as a different-coloured board (user request:
      "locked board squares having the background's pattern on them").

    While the Explorer card is owned, every board unit a marble has BEEN IN this
    roll (game.visited_cells) is repainted in BG_COLOR instead — so the player
    watches the card's ledger fill up square by square, one +0.2 mult each (see
    Game._pay_explorer_visits). The thin grid overlay
    covers the playable region and its edge, but NOT the void inside the locked
    region (see _draw_grid_lines). The boundary between the playable region and
    the locked squares gets a thick border of its own (see
    _draw_locked_boundary).
    """
    view = game.render_rect()
    # The locked region first: it covers the window, and the unlocked squares
    # are painted over it, so the two meet exactly on the grid lines.
    _draw_locked_backdrop(game, view)
    cells = game.visible_cells()
    unlocked_fill = panel_fill(game)
    for gx, gy in cells:
        if game.is_cell_locked(gx, gy):
            continue
        pygame.draw.rect(game.screen, unlocked_fill,
                         game._board_item_rect(gx, gy))
    # Explorer's visited units, painted exactly as the card is paid for: the
    # same set Game._note_visited_cell fills in (a unit per board cell a
    # marble's body has been in this roll, cleared by every new roll). Painted
    # after the fills above so the trail reads over the trial's panel and a
    # locked square alike, and before the thin grid lines and every block, so
    # the units' own borders and whatever sits on them are still drawn on top.
    # _has_card, not _owns_card: a card disabled by the Card cutter no longer
    # applies its effect, so it must not paint the trail either.
    if game._has_card(Card.EXPLORER):
        for gx, gy in getattr(game, "visited_cells", ()):
            pygame.draw.rect(game.screen, BG_COLOR,
                             game._board_item_rect(gx, gy))
    # Thin interior grid lines over the board (see _draw_grid_lines).
    _draw_grid_lines(game, view)
    # The locked squares make a wall around the playable region, outlined with
    # the board's own thick border: it lies just outside the region, so the
    # blocks, marbles and particles drawn after the board (see draw) can never
    # cover it.
    if game.board_locked():
        _draw_locked_boundary(game)
    # The window's own frame: the dark board border. The all-finishes trial
    # used to paint it in the finish colour, because every border touched
    # finished the marble; that trial puts finish BLOCKS on the board now, so
    # the frame is just a frame again (see Game._place_trial_finishes).
    if isinstance(game.screen, scaled_canvas.ScaledCanvas):
        # The frame hugs the window itself, whatever fraction of world pixels
        # the rounded view happens to cover at this zoom.
        canvas = game.screen
        pygame.draw.rect(canvas.target, border_color, canvas.target.get_rect(),
                         max(1, round(BORD_WIDTH * canvas.scale)))
    else:
        pygame.draw.rect(game.screen, border_color, view, BORD_WIDTH)


# How far the board's thin grid darkens the square it is drawn on. A fraction of
# the board's own fill rather than a fixed colour, so the grid stays faint on the
# plain board and under a trial's own tint alike.
GRID_LINE_FADE = 0.18


def grid_line_color(game):
    """The board's thin grid-line colour: the panel fill, just a little darker."""
    return _shade(panel_fill(game), 1.0 - GRID_LINE_FADE)


def _draw_grid_lines(game, view):
    """Draw the board's faint grid, and none of it inside the locked void.

    An edge is drawn when at least one of the two squares it separates is
    UNLOCKED — so every square of the playable region stays readable, its edge
    against the void included — while a line buried between two locked squares
    is not drawn at all, where the void should read as one unbroken stretch (user
    request: "remove grid lines that are between locked board squares"). The
    lines are also faint (user request: "make the grid lines more faint"): they
    are the board's own fill, barely darkened (see grid_line_color), instead of
    the near-black they used to be.

    Every edge of every unlocked square in view is drawn, so the playable region
    is what the grid is built from: a zoomed-out view spans far more squares
    than the player has opened, and only the opened ones can have any lines.
    """
    color = grid_line_color(game)
    for gx, gy in game.visible_cells(margin=1):
        x, y = game.cell_to_screen(gx, gy)
        right = x + GRID_SIZE - 1
        bottom = y + GRID_SIZE - 1
        pygame.draw.line(game.screen, color, (x, y), (right, y), 1)
        pygame.draw.line(game.screen, color, (x, y + GRID_SIZE),
                         (right, y + GRID_SIZE), 1)
        pygame.draw.line(game.screen, color, (x, y), (x, bottom), 1)
        pygame.draw.line(game.screen, color, (x + GRID_SIZE, y),
                         (x + GRID_SIZE, bottom), 1)


# --- Item shadows -----------------------------------------------------------
# User request: "add a shadow under and on the right sides of each item and
# locked square if there is an empty, unlocked board square there. if there is a
# shadow on both the bottom and right edges of an item, the bottom-right corner
# of the item should have a shadow too to connect the shadows on the two sides.
# make the shadow simple, geometric, and composed of 5 shade layers instead of
# continuous gradient."
#
# A shadow falls ON THE OPEN BOARD, never over another item: it is laid only on
# the squares the light reaches (below, right and bottom-right), and only while
# they are unlocked, empty board — which is also why two items standing side by
# side shade each other with nothing. It is a flat black wash in five hard steps
# — the darkest against what casts it and each step past it lighter — so the
# fade is banded rather than a gradient.
#
# What casts is the ITEM, not its square (user requests: "make the shadows of
# items be based on the item's shape, not the edges of the unit it is in" and
# "make sure the bottom and right edges or curved surfaces of an item with any
# shape have a shadow, and are not just reflected over the edges of the unit
# they are in"): a shadow is the item's own silhouette SWEPT down and to the
# right — the art stamped once per step, each step SHADOW_STEP px further out
# and a shade lighter — with the item's own art cut out of it, so what shows is
# the shadow lying around the item (see _drop_shadow / _shadow_overlay). A
# circle's is therefore a crescent under its arc and a slope's runs along the
# slope, whatever square the item happens to stand in. The art is swept along
# each axis as well as along the diagonal, so a STRAIGHT edge casts one unbroken
# band that starts flush at its own corner: two blocks standing side by side
# share one shadow under them instead of one each with a seam between (user
# request: "continuous straight edges should have a continuous shadow. for
# example, two rects adjacent to each other should have 1 shadow").
SHADOW_LAYERS = 5                  # the flat steps of the fade
SHADOW_STEP = 2                    # px each step reaches out from the art
SHADOW_DEPTH = SHADOW_LAYERS * SHADOW_STEP
# One alpha per step, nearest the art first (0-255, over whatever is below).
SHADOW_ALPHAS = (92, 68, 46, 27, 12)

# A shadow is built once per silhouette and blitted from there (see
# _shadow_overlay); the full square's is built first and shared by every locked
# square and every item whose square IS its shape.
_SHADOW_OVERLAYS = {"square": None}
# Cleared once it grows past this: a spinning block quantises to a couple of
# dozen angles, and a long game sees every kind there is.
_SHADOW_CACHE_LIMIT = 256


def _tinted(mask, alpha):
    """A black copy of MASK's art at ALPHA."""
    tint = mask.copy()
    tint.fill((0, 0, 0, alpha), special_flags=pygame.BLEND_RGBA_MULT)
    return tint


def _drop_shadow(mask, around=None):
    """MASK's art, swept down and to the right in SHADOW_LAYERS flat steps.

    The art is swept DOWN, RIGHT and DIAGONALLY, and each sweep is given two
    pixels of bloom along the way it travels so that its nearest step lies flat
    against the art:

    * down and right make a straight edge cast a band that starts flush at its
      own corner, so two blocks standing side by side share one unbroken shadow
      under them (user request: "continuous straight edges should have a
      continuous shadow. for example, two rects adjacent to each other should
      have 1 shadow");
    * the diagonal fills the corner the other two leave, as the staircase that
      joins them (see _square_shadow).

    Together they are the shape itself swept out, so a curved surface still
    casts a curve — never a band measured off the edge of a square.

    ``around`` is the art to keep clear, cut out of the result: the item stands
    over its own shadow, so nothing is painted where its art already is (a shape
    whose art leaves a gap shows its shadow in the gap, and a square face's
    shows nothing at all).
    """
    width, height = mask.get_size()
    sweeps = []
    for step_x, step_y in ((0, 1), (1, 0), (1, 1)):
        sweep = pygame.Surface((width + 2 * step_x, height + 2 * step_y),
                               pygame.SRCALPHA)
        for spread in range(3):
            sweep.blit(mask, (spread * step_x, spread * step_y))
        sweeps.append((step_x, step_y, sweep))
    shadow = pygame.Surface((width + SHADOW_DEPTH, height + SHADOW_DEPTH),
                            pygame.SRCALPHA)
    for step in range(SHADOW_LAYERS):
        distance = step * SHADOW_STEP
        for step_x, step_y, sweep in sweeps:
            # MAX, not normal blending: the sweeps overlap, and the nearest one
            # is the one that counts — layering them would darken where they
            # meet.
            shadow.blit(_tinted(sweep, SHADOW_ALPHAS[step]),
                        (distance * step_x, distance * step_y),
                        special_flags=pygame.BLEND_RGBA_MAX)
    if around is not None:
        # 255 - the art's alpha, which is 0 over the art and 255 everywhere else
        clear = pygame.Surface(around.get_size(), pygame.SRCALPHA)
        clear.fill((0, 0, 0, 255))
        clear.blit(around, (0, 0), special_flags=pygame.BLEND_RGBA_SUB)
        shadow.blit(clear, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return shadow


def _square_shadow():
    """The shadow a full square casts, built once: the board's classic band.

    A locked square is a slab with no silhouette of its own, and an item whose
    square IS its shape (a foe, a rolled tile, a dotted NONE outline) has none
    either, so both cast the whole square — which comes out as the five bands
    and the corner staircase they always had, and never onto their own square.
    """
    shadow = _SHADOW_OVERLAYS["square"]
    if shadow is None:
        mask = pygame.Surface((GRID_SIZE, GRID_SIZE), pygame.SRCALPHA)
        mask.fill((255, 255, 255, 255))
        shadow = _drop_shadow(mask)
        _SHADOW_OVERLAYS["square"] = shadow
    return shadow


def _silhouette_mask(item):
    """ITEM's own art, drawn once into a square of its own as a mask."""
    mask = pygame.Surface((GRID_SIZE, GRID_SIZE), pygame.SRCALPHA)
    # The mask is drawn at the item's own 40px size whatever the board's zoom,
    # so it is drawn with the fonts' ordinary faces (see scaled_canvas.paused).
    with scaled_canvas.paused():
        if isinstance(item, Block):
            _draw_block_shape(_local_shadow_block(item), mask,
                              outline=(255, 255, 255, 255),
                              fill=(255, 255, 255, 255))
        else:
            draw_shop_item(mask, item, mask.get_rect())
    return mask


def _shadow_overlay(item):
    """ITEM's drop shadow (see _drop_shadow), or None when it casts its square.

    Cached by the item's face (see _silhouette_key), so the silhouette is drawn
    and dropped once per shape rather than once a frame. None means "this item
    has no silhouette to cast": its square is its shape, so the caller lays the
    full square's shadow in the squares around it instead.
    """
    key = _silhouette_key(item)
    if key is None:
        return None
    if key in _SHADOW_OVERLAYS:
        return _SHADOW_OVERLAYS[key]
    mask = _silhouette_mask(item)
    if not mask.get_bounding_rect().width:
        shadow = None      # a kind this build has no face for: keep its square
    else:
        shadow = _drop_shadow(mask, around=mask)
    if len(_SHADOW_OVERLAYS) > _SHADOW_CACHE_LIMIT:
        _SHADOW_OVERLAYS.clear()
    _SHADOW_OVERLAYS[key] = shadow
    return shadow


def _silhouette_key(item):
    """How to build ITEM's silhouette, or None when its square IS its shape.

    A block's face is its SHAPE (drawn at whatever angle it stands), so the key
    is that shape and a quarter-turn step of its angle: a spinning block
    quantises to a couple of dozen silhouettes rather than one a frame. Every
    other item is drawn in its own square by draw_shop_item, so its kind and
    value are the key. None means "cast from the whole square": a level's foe
    or role block fills its tile, a dotted NONE block is only an outline, and
    anything this build cannot draw on its own keeps the shadow it always had.
    The block-border toggle is part of a block's key as well, because a
    bordered block is drawn a few pixels fatter than a bare one.
    """
    if isinstance(item, Block):
        if getattr(item, "is_enemy", False):
            return None
        if item.scorer in (Scorer.START, Scorer.FINISH):
            return None
        if item.shape == Shape.NONE:
            return None
        angle = getattr(item, "effective_angle", getattr(item, "angle", 0))
        return ("block", item.shape, round(angle / 15.0) % 24,
                block_borders_on())
    kind = getattr(item, "kind", None)
    if kind is None:
        return None
    if kind == "block":
        # A loose block in the hand: draw_shop_item draws its shape at (0, 0).
        if getattr(item, "scorer", None) in (Scorer.START, Scorer.FINISH):
            return None
        if item.shape == Shape.NONE:
            return None
        return ("item", "block", item.shape,
                tuple(getattr(item, "effects", None) or ()),
                getattr(item, "effect", None), block_borders_on())
    return ("item", kind, getattr(item, "value", None))


def _local_shadow_block(block):
    """A copy of BLOCK standing at (0, 0), so its face can be drawn to a mask."""
    local = Block(0, 0, shape=block.shape, effect=Effect.NONE,
                  scorer=block.scorer, origin=(0, 0),
                  effects=list(block.effects),
                  angle=getattr(block, "_angle", 0))
    # The spin has to be in place BEFORE the angle refreshes the geometry, or
    # the copy would stand at the block's unspun angle.
    local.spin = float(getattr(block, "spin", 0.0))
    local.angle = local.angle
    return local


def draw_item_shadows(game, items=None):
    """Cast each item's — and each locked square's — shadow on the open board.

    The board is drawn flat, so an item and the locked region around it looked
    like they were printed ON the squares; a shadow under and to the right of
    each of them lifts them off it. A shadow only appears where the light
    actually lands — on an UNLOCKED square that holds nothing (user request: "add
    a shadow under and on the right sides of each item and locked square if there
    is an empty, unlocked board square there") — so two items standing side by
    side cast no shadow on each other, and an item beside the locked region casts
    none into it.

    Each item lays its OWN drop shadow (see _shadow_overlay): the shape, dropped
    down and to the right with its own art cut out, so a curve casts a curve. It
    is laid over the item's own square too — the item stands on its shadow, and
    the part its art does not cover is what shows. A locked square, and an item
    whose square IS its shape, lay the full square's shadow on the squares
    around it and nothing on themselves.

    Every square is checked once and each shadow is a cached surface, so this
    costs a handful of blits a frame however big the visible board is. Drawn
    straight after draw_board, so the blocks, cards and tokens all sit on top.
    """
    view = game.render_rect()
    if items is None:
        items = game.board_items()
    # What stands where: the blocks in the grid and every other item laid out on
    # a square (the same list draw() paints, see Game.board_items).
    occupied = set(game.grid)
    for item in items:
        if isinstance(item, Block):
            continue                      # already counted, by its grid square
        cell = game.item_cell(item)
        if cell is not None:
            occupied.add(cell)

    def open_board(cell):
        """True when the light can reach that square: unlocked and empty."""
        return cell not in occupied and not game.is_cell_locked(*cell)

    def cast(rect, cell, shadow, own):
        """Lay SHADOW over the squares CELL's shadow may reach.

        ``shadow`` is a drop shadow with its top-left on the item's own top-left
        (see _drop_shadow), so the art casts it and nothing here looks at the
        square's edges. The squares it may land on are the item's own — where
        ``own`` is true, because the item stands on its shadow and only the part
        its art leaves uncovered shows — and, where the light reaches, the open
        squares below, right and bottom-right of it. They are all next to each
        other, so each set of them is one rectangle to blit into.
        """
        cx, cy = cell
        below = open_board((cx, cy + 1))
        right = open_board((cx + 1, cy))
        if own:
            regions = [pygame.Rect(rect.left, rect.top,
                                   rect.width * (2 if right else 1),
                                   rect.height * (2 if below else 1))]
        else:
            # Its whole square is its face, so only the board around it takes
            # the shadow — and the bottom-right square only when both sides are
            # open, since it is the corner the two of them share.
            regions = []
            if below:
                region = game._board_item_rect(cx, cy + 1)
                if right:
                    region = region.union(game._board_item_rect(cx + 1, cy + 1))
                regions.append(region)
            if right:
                regions.append(game._board_item_rect(cx + 1, cy))
        # Only the part of the shadow that falls inside each square is blitted,
        # so nothing is painted over an item or a locked square beside it.
        for region in regions:
            source = region.move(-rect.left, -rect.top).clip(shadow.get_rect())
            if source.width and source.height:
                game.screen.blit(
                    shadow, (rect.left + source.left, rect.top + source.top),
                    source)

    # The locked region casts too, so the playable region reads as a platform
    # sunk into it. Only the locked squares standing above, to the left or up-left
    # of an OPEN square the window shows can lay a shadow in view, and those are
    # read off the open region: the zoom has no limit, so the locked void around
    # it cannot be walked square by square.
    cam = game.view_camera()
    # Nothing lands on the window's own frame (drawn inside the viewport's edge
    # by draw_board), so the border stays one flat colour all the way round.
    previous_clip = game.screen.get_clip()
    game.screen.set_clip(view.inflate(-2 * BORD_WIDTH, -2 * BORD_WIDTH))
    try:
        casters = set()
        for gx, gy in game.visible_cells(margin=1):
            for cell in ((gx, gy - 1), (gx - 1, gy), (gx - 1, gy - 1)):
                if game.is_cell_locked(*cell):
                    casters.add(cell)
        for gx, gy in sorted(casters):
            cast(game._board_item_rect(gx, gy), (gx, gy),
                 _square_shadow(), False)
        for item in items:
            shadow = _shadow_overlay(item)
            # An item with no silhouette of its own — a foe, a rolled tile, a
            # dotted NONE outline — is its square: it casts the square's shadow
            # on the board around it, and never onto itself.
            own = shadow is not None
            if not own:
                shadow = _square_shadow()
            if isinstance(item, Block):
                # A block is drawn where it PHYSICALLY is, not where its square
                # is: a cable car rides along its lane, and its shadow rides
                # with it.
                cast(item.rect.move(-cam[0], -cam[1]), (item.x, item.y),
                     shadow, own)
                continue
            cell = game.item_cell(item)
            if cell is not None:
                cast(game._board_item_rect(*cell), cell, shadow, own)
    finally:
        game.screen.set_clip(previous_clip)


def background_scroll(game):
    """The blit offset that makes the tiled background move with the board.

    The trial tessellation is drawn behind everything (see draw_background) and
    again on the locked squares (see _draw_locked_backdrop). It used to sit still
    while the board was dragged, which made the world slide under a fixed pattern;
    the pattern now scrolls WITH the board — the same place it moves, pixel for
    pixel (user request: "make the background also move, matching the same place
    the board moves"). The pattern repeats every TILE_SIZE, so only the offset
    inside one tile matters, and it is expressed as the negative of the camera:
    the camera moves opposite the board (see Game.pan_board).

    The camera read here is the DRAWN one (Game.view_camera): the backdrop is the
    furthest layer back, so it takes the whole mouse parallax with the board.
    """
    camera = game.view_camera()
    return (-camera[0] % TILE_SIZE, -camera[1] % TILE_SIZE)


def _draw_locked_backdrop(game, view):
    """Fill the window with the background's pattern: the locked squares' look.

    A locked square is not board — it is the void the board floats in — so it is
    painted with exactly what the screen behind the board is painted with (see
    draw_background): the run's tessellation while a modifier is in play, and the
    flat background colour otherwise. Blitting the tiled backdrop once over the
    window keeps the pattern CONTINUOUS across squares, so the locked region
    reads as one surface rather than a mosaic of tiles.
    """
    source, value = game.tile_source
    if isinstance(game.screen, scaled_canvas.ScaledCanvas):
        # The locked squares cover the whole window, so their backdrop is the
        # window's tiled background itself (see _draw_scaled_tiles).
        _draw_scaled_tiles(game, source, value)
        return
    if source is None:
        pygame.draw.rect(game.screen, BG_COLOR, view)
        return
    # Drawn from the same offset as the screen's own background, so the pattern
    # behind the board and the pattern on the locked squares are the same
    # pattern, in phase — and both of them scroll with the board.
    offset = background_scroll(game)
    game.screen.blit(_tile_background(source, value, game.render_size()),
                     (view.left + offset[0] - TILE_SIZE,
                      view.top + offset[1] - TILE_SIZE),
                     view)


# ---------------------------------------------------------------------------
# NEGATIVE items: inverted colours, and a CRT icon.
# ---------------------------------------------------------------------------
# User request: "make negative items have inverted colors, and crt on their
# icon so that they can be easily differentiated from normal items." A NEGATIVE
# item (see components.Modifier.NEGATIVE) is drawn by the same drawers as any
# other: draw_item_tile sends it through a scratch surface the size of its own
# tile, turns every colour over, and runs the CRT icon filter (see
# crt.apply_icon) over the square the item's own art sits in. Nothing inside a
# drawer has to know it is drawing a negative item, so a tile the gate is put
# around looks right the day it is added.

def is_negative(item):
    """True when ITEM wears the NEGATIVE modifier (see components.Modifier)."""
    return Modifier.has(item, Modifier.NEGATIVE)


def _invert_tile(surface):
    """Invert SURFACE's colours in place, leaving its alpha alone."""
    pixels = pygame.surfarray.pixels3d(surface)
    pixels[:] = 255 - pixels
    del pixels


def icon_square(rect, size, lift=0):
    """The square an item's icon is drawn in: SIZE px a side, LIFT px down.

    Every tile drawer centres its own art, so the square the CRT filter covers
    (see draw_item_tile) is asked for with the same numbers the drawer itself
    draws with: one place per kind answers both, and the two can never drift.
    """
    size = max(1, int(size))
    icon = pygame.Rect(0, 0, size, size)
    icon.center = (rect.centerx, rect.centery + lift)
    return icon


def card_icon_rect(rect):
    """Where a card's centre art sits (see _draw_card_icon)."""
    return icon_square(rect, GRID_SIZE * 0.62, 4)


def action_icon_rect(rect):
    """Where an action's own picture sits (see _draw_action_face)."""
    return icon_square(rect, GRID_SIZE * 0.7, 2)


def tool_icon_rect(rect, label=True):
    """Where a tool's own picture sits (see _draw_tool_face)."""
    return icon_square(rect, min(rect.width, rect.height) * 0.62,
                       -3 if label else 0)


def passive_icon_rect(rect, label=True):
    """Where a passive's own picture sits (see _draw_passive_face)."""
    return icon_square(rect, min(rect.width, rect.height) * 0.6,
                       -4 if label else 0)


def scorer_icon_rect(rect):
    """Where a scorer component's mark sits (see _draw_scorer_component)."""
    return icon_square(rect, min(rect.width, rect.height) * 0.62)


def block_icon_rect(rect):
    """Where a block's effect icon sits (see _draw_block_effect_icon)."""
    return icon_square(rect, min(rect.width, rect.height) * 0.66)


def pack_icon_rect(rect):
    """Where a pack's bundle art sits (see draw_pack_bundle)."""
    return icon_square(rect, min(rect.width, rect.height) * 0.62)


def structure_icon_rect(rect):
    """Where a structure's own icon sits (see _draw_structure_icon)."""
    return icon_square(rect, min(rect.width, rect.height) * 0.66)


def draw_item_tile(screen, item, rect, face, icon_of=None):
    """Draw an item's tile through the NEGATIVE gate (see the block above).

    ``face(surface, box)`` paints the tile the ordinary way, and ``icon_of(box)``
    answers the square the item's own art sits in for that tile's box. An
    ordinary item is simply drawn by its own ``face``; a NEGATIVE one is painted
    into a tile-sized scratch surface instead, colour-inverted, and its icon put
    through the CRT filter before the finished tile is blitted into place. When
    the board is zoomed the scratch tile is painted at the zoom's resolution (see
    scaled_canvas), so the CRT filter runs on the sharp tile.
    """
    if not is_negative(item):
        face(screen, rect)
        return
    box = pygame.Rect(0, 0, rect.width, rect.height)
    if isinstance(screen, scaled_canvas.ScaledCanvas):
        tile, layer = screen.layer(rect.size)
        face(layer, box)
        _invert_tile(tile)
        crt.apply_icon(tile, None if icon_of is None
                       else screen.pixel_rect(icon_of(box)))
        screen.blit_layer(tile, rect)
        return
    tile = pygame.Surface(rect.size, pygame.SRCALPHA)
    face(tile, box)
    _invert_tile(tile)
    crt.apply_icon(tile, None if icon_of is None else icon_of(box))
    screen.blit(tile, rect.topleft)


def _wash(screen, rect, color):
    """Lay a translucent flat colour over ``rect`` (a shade or a wash).

    Drawn at the zoom's own resolution on a zoomed board (see scaled_canvas),
    so the wash is the same flat film however far the board is zoomed.
    """
    if isinstance(screen, scaled_canvas.ScaledCanvas):
        pixels, _canvas = screen.layer(rect.size)
        pixels.fill(color)
        screen.blit_layer(pixels, rect)
        return
    wash = pygame.Surface(rect.size, pygame.SRCALPHA)
    wash.fill(color)
    screen.blit(wash, rect.topleft)


def _fit_surface(picture, size):
    """Scale a picture — a rendered surface or zoomed text — to ``size`` world px.

    A scaled_canvas.CrispText re-renders its glyphs at the fitted size rather
    than resampling them (see CrispText.fitted).
    """
    if hasattr(picture, "fitted"):
        return picture.fitted(size[0], size[1])
    return pygame.transform.smoothscale(picture, size)


def _draw_effect_component(screen, item, rect):
    """An EFFECT component's tile: the effect's own icon, in black."""
    _draw_block_effect_icon(
        Block(0, 0, shape=Shape.RECT, effect=item.value, origin=rect.topleft),
        screen, color=BLACK)


def _draw_scorer_component(screen, item, rect):
    """A SCORER component's tile: the scorer's colour, its frame, its mark."""
    pygame.draw.rect(screen, Scorer.color(item.value), rect)
    pygame.draw.rect(screen, WHITE, rect, 2)
    # ...and the scorer's own mark on it (see _scorer_art), so the tile says
    # WHICH scorer it is and not only which colour it is.
    icon = scorer_icon_rect(rect)
    _blit_icon_art(screen, _scorer_art(item.value), icon.center, icon.width)
    # A scorer piece's version (v2, v3, ...) shows in the top-right corner,
    # exactly as an upgraded action's does (see _draw_version_tag).
    version = int(getattr(item, "version", 1) or 1)
    if version >= 2:
        badge = font("mini").render(f"v{version}", True, (255, 215, 0))
        screen.blit(badge, (rect.right - badge.get_width() - 3,
                            rect.top + 2))


def draw_shop_item(screen, item, rect):
    """Draw an item in a cell: full block UI for blocks, minimal UI for components."""
    if getattr(item, "kind", None) == "block":
        block = Block(0, 0, shape=item.shape, effect=item.effect, scorer=item.scorer,
              scorer_amount=item.scorer_amount, origin=rect.topleft,
              portal_number=getattr(item, "portal_number", 0),
              key_number=getattr(item, "key_number", 0),
              effects=getattr(item, "effects", None),
              quality=Quality.of(item))
        # Everything the item is wearing that a block would wear rides over to
        # the block this tile shows (see Modifier.BLOCK_TRANSFER): a NEGATIVE
        # block item is drawn negative, exactly as the block it places is.
        for modifier in Modifier.BLOCK_TRANSFER:
            stacks = Modifier.stacks(item, modifier)
            if stacks:
                block.set_modifier_stacks(modifier, stacks)
        draw_block(block, screen)
    elif item.kind == Component.SHAPE:
        draw_item_tile(
            screen, item, rect,
            lambda surface, box: draw_block_shape_only(
                Block(0, 0, shape=item.value, origin=box.topleft), surface))
    elif item.kind == Component.EFFECT:
        draw_item_tile(screen, item, rect,
                       lambda surface, box: _draw_effect_component(surface, item, box),
                       block_icon_rect)
    elif item.kind == Component.SCORER:
        draw_item_tile(screen, item, rect,
                       lambda surface, box: _draw_scorer_component(surface, item, box),
                       scorer_icon_rect)
    # COMMENTED OUT with the conditions: a condition component was drawn as a
    # trigger tile (a white face with a mini shape/effect or a letter glyph).
    #
    # elif item.kind == Component.CONDITION:
    #     # A condition is a trigger tile: its white face with a center mini
    #     # shape/effect (collision conditions) or letter glyph (named ones).
    #     pygame.draw.rect(screen, condition_color(item.value), rect)
    #     pygame.draw.rect(screen, WHITE, rect, 2)
    #     _draw_condition_center(screen, item.value, rect)
    elif getattr(item, "kind", None) == "card":
        draw_card(screen, item, rect)
    elif getattr(item, "kind", None) == "action":
        draw_action(screen, item, rect)
    elif getattr(item, "kind", None) == "resource":
        draw_resource_option(screen, item, rect)
    elif getattr(item, "kind", None) == "pack":
        draw_item_tile(screen, item, rect,
                       lambda surface, box: draw_pack(surface, item, box),
                       pack_icon_rect)
    elif getattr(item, "kind", None) == "marble":
        draw_item_tile(screen, item, rect,
                       lambda surface, box: draw_marble_icon(
                           surface, item.value, box))
    elif getattr(item, "kind", None) == "structure":
        draw_item_tile(screen, item, rect,
                       lambda surface, box: draw_structure(surface, item, box),
                       structure_icon_rect)
    elif getattr(item, "kind", None) == "tool":
        draw_tool(screen, item, rect)
    elif getattr(item, "kind", None) == "passive":
        draw_passive(screen, item, rect)
    # COMMENTED OUT with the modifier items (user request: "convert golden,
    # diamond, negative, version 2, reusable, token into tools and comment out
    # all other modifier items").
    # elif getattr(item, "kind", None) == "modifier":
    #     draw_modifier(screen, item, rect)
    # A combined item wears its tier (see components.Quality): a frame in the
    # tier's colour and a gem in the corner, so a golden or diamond item is
    # picked out of the board at a glance. A block is marked by draw_block,
    # which draws the item's own face.
    if getattr(item, "kind", None) != "block":
        _draw_modifier_marks(screen, rect, item)


def _draw_modifier_marks(screen, rect, item):
    """Mark an item with everything riding on it (see components.Modifier).

    Two halves, because they answer different questions: the TIER gets the frame
    and the gem (a golem's work is worth something, see _draw_quality_mark), and
    the modifiers that run on a clock get a small plate in the bottom-left --
    "F3" for three stacks of forgotten, "T" for a temporary item -- so a board
    reads what has been done to an item at a glance.
    """
    _draw_quality_mark(screen, rect, Quality.of(item))
    plates = [(Modifier.FORGOTTEN, f"F{Modifier.stacks(item, Modifier.FORGOTTEN)}"),
              (Modifier.TEMPORARY, "T")]
    x = rect.left + 3
    for modifier, label in plates:
        colour = Modifier.color(modifier)
        if not colour or not Modifier.has(item, modifier):
            continue
        plate = pygame.Rect(x, rect.bottom - 12, 14 if len(label) > 1 else 10, 9)
        pygame.draw.rect(screen, colour, plate, border_radius=2)
        pygame.draw.rect(screen, (30, 30, 30), plate, 1, border_radius=2)
        text = font("tiny").render(label, True, (25, 25, 25))
        screen.blit(text, text.get_rect(center=plate.center))
        x += plate.width + 2


def _draw_quality_mark(screen, rect, quality):
    """Mark a golem-combined item with its tier's colour and a gem.

    Nothing is drawn for a plain item, so ordinary tiles look exactly as they
    always did; a golden or diamond one wears the colour of its tier on an inset
    frame plus a small gem in its top-right corner (see components.Quality).
    """
    color = Quality.color(quality)
    if color is None:
        return
    pygame.draw.rect(screen, color, rect.inflate(-4, -4), 2)
    size = max(4, min(rect.width, rect.height) // 6)
    center = (rect.right - size - 4, rect.top + size + 4)
    gem = [(center[0], center[1] - size), (center[0] + size, center[1]),
           (center[0], center[1] + size), (center[0] - size, center[1])]
    pygame.draw.polygon(screen, color, gem)
    pygame.draw.polygon(screen, (30, 30, 30), gem, 1)


def draw_passive(screen, item, rect, label=True):
    """Draw an unplayable item: a plain slab with its glyph and its word.

    It has no verb and no trigger, so its tile says the one thing that matters:
    UNPLAYABLE (see components.Keyword).
    """
    draw_item_tile(screen, item, rect,
                   lambda surface, box: _draw_passive_face(
                       surface, item, box, label),
                   lambda box: passive_icon_rect(box, label))


def _draw_passive_face(screen, item, rect, label=True):
    """A passive's tile with no NEGATIVE look on it (see draw_passive)."""
    color = Passive.COLORS.get(item.value, (140, 140, 140))
    pygame.draw.rect(screen, color, rect, border_radius=2)
    pygame.draw.rect(screen, (40, 40, 40), rect, 2, border_radius=2)
    icon = passive_icon_rect(rect, label)
    if not _blit_icon_art(screen, _passive_art(item.value), icon.center,
                          icon.width):
        glyph = font("glyph").render(Passive.GLYPHS.get(item.value, "?"), True,
                                     (30, 30, 30))
        screen.blit(glyph, glyph.get_rect(center=icon.center))
    if label:
        text = font("tiny").render("PASSIVE", True, (30, 30, 30))
        screen.blit(text, text.get_rect(midbottom=(rect.centerx, rect.bottom - 2)))


def draw_modifier(screen, item, rect, label=True):
    """Draw a MODIFIER item: the graft's colour, its mark, and its name.

    User request: "add 'modifier packs', which have modifiers in them." A graft
    is used like a tool but it is not one — it is a change waiting for a target —
    so its tile wears the modifier's own colour and mark (see
    Modifier.TILE_COLORS / GLYPHS) with a dashed inner border, which is the one
    thing on the board that says "this is poured onto something" rather than
    "this does something by itself".
    """
    color = Modifier.tile_color(item.value)
    pygame.draw.rect(screen, color, rect, border_radius=3)
    pygame.draw.rect(screen, WHITE, rect, 2, border_radius=3)
    _draw_dashed_border(screen, rect.inflate(-6, -6), _shade(color, 0.55))
    icon_size = int(min(rect.width, rect.height) * 0.56)
    centre = (rect.centerx, rect.centery - (3 if label else 0))
    glyph = font("glyph").render(Modifier.glyph(item.value), True, WHITE)
    if glyph.get_width() > icon_size or glyph.get_height() > icon_size:
        glyph = _fit_surface(glyph, (max(1, icon_size), max(1, icon_size)))
    screen.blit(glyph, glyph.get_rect(center=centre))
    if label and rect.height >= 26:
        text = font("tiny").render(item.name.upper(), True, (238, 232, 246))
        # Only as much of the name as the tile holds: "RETRIGGER" is wider than
        # one square, and a label that spilled would sit on its neighbours.
        area = pygame.Rect(0, 0, min(text.get_width(), max(1, rect.width - 4)),
                           text.get_height())
        screen.blit(text, (rect.x + 2, rect.bottom - 2 - text.get_height()),
                    area=area)


def _draw_dashed_border(screen, rect, color, dash=3, gap=3):
    """A dashed outline inside a rectangle (see draw_modifier)."""
    if rect.width < 6 or rect.height < 6:
        return
    x, y, w, h = rect.x, rect.y, rect.width, rect.height
    step = dash + gap
    for offset in range(0, w, step):
        length = min(dash, w - offset)
        pygame.draw.line(screen, color, (x + offset, y), (x + offset + length, y))
        pygame.draw.line(screen, color, (x + offset, y + h - 1),
                         (x + offset + length, y + h - 1))
    for offset in range(0, h, step):
        length = min(dash, h - offset)
        pygame.draw.line(screen, color, (x, y + offset), (x, y + offset + length))
        pygame.draw.line(screen, color, (x + w - 1, y + offset),
                         (x + w - 1, y + offset + length))


def draw_structure(screen, item, rect):
    """Draw a structure: a solid block of its own material, with its ICON.

    A structure is not a component or a card — it is a THING on the board that a
    tool opens (see Structure) — so it wears its material (earth, water, glass)
    and a small drawing of what it is (see _draw_structure_icon), with the verbs
    that open it badged in its top-left corner (see draw_structure_verbs).
    """
    color = Structure.COLORS.get(item.value, (90, 90, 90))
    pygame.draw.rect(screen, color, rect, border_radius=4)
    pygame.draw.rect(screen, WHITE, rect, 2, border_radius=4)
    if not _draw_structure_icon(screen, item.value, rect):
        # No art for this value (a save from a build that had another kind): the
        # tile's glyph still says something rather than leaving a blank face.
        glyph = font("glyph").render(Structure.GLYPHS.get(item.value, "?"),
                                     True, WHITE)
        screen.blit(glyph, glyph.get_rect(center=rect.center))
    draw_structure_verbs(screen, item, rect)


# The chip a structure wears for each VERB that opens it (see
# draw_structure_verbs), in the top-left corner of its tile. The letter and the
# colour are the ones a +break/+fix/+dig/+reveal card wears (see
# Modifier.GLYPHS / TILE_COLORS), so a player holding one of those cards reads a
# door at a glance. The plate itself is LIGHT rather than the verb's own colour,
# because a structure's material is always a mid-to-dark one (dug earth, water,
# clay, iron) and a dark chip would sink into half of the doors — the verb's
# colour goes on the letter and the rim, where it always reads.
VERB_BADGE_FILL = (238, 240, 246)
VERB_BADGE_SIZE = 12        # the widest one chip gets, in pixels
VERB_BADGE_MIN_SIZE = 7     # below this a chip is skipped rather than squeezed
VERB_BADGE_INSET = 2
VERB_BADGE_GAP = 1


def structure_verb_badges(item, rect):
    """Where the verb chips on a structure sit: a (verb, rect) pair per verb.

    User request: "in the top left corner of any structure, put an icon that
    shows whether fixing, revealing, digging, or breaking will unlock it. if
    there are multiple varbs, put multiple icons." They run left to right across
    the corner in Verb.ORDER, which is the order the info box lists a door's
    verbs in too (see Structure.verbs), so a pit wears dig then reveal and a
    mirror fix then break. A structure that answers NO verb wears none at all —
    the Bellows, which the marble opens rather than a tool (see
    Structure.MARBLE_OPENS) — and the chips shrink to fit a tile that has to
    hold all four (the Golem and the Rift) so they never crowd the icon in the
    middle of the tile.
    """
    verbs = Structure.verbs(item.value)
    if not verbs:
        return []
    room = (min(rect.width, rect.height) - 2 * VERB_BADGE_INSET
            - VERB_BADGE_GAP * (len(verbs) - 1))
    size = min(VERB_BADGE_SIZE, room // len(verbs))
    if size < VERB_BADGE_MIN_SIZE:
        return []
    return [(verb, pygame.Rect(
        rect.left + VERB_BADGE_INSET + index * (size + VERB_BADGE_GAP),
        rect.top + VERB_BADGE_INSET, size, size))
        for index, verb in enumerate(verbs)]


def draw_structure_verbs(screen, item, rect):
    """Badge a structure with the verbs that open it.

    The board itself could not tell a pit (shovel) from a vault (hammer) without
    being read one tile at a time. One chip per verb, so a door with two ways in
    wears both, and the letter is the verb's own (see Modifier.VERB_MODIFIERS).
    """
    for verb, plate in structure_verb_badges(item, rect):
        modifier = Modifier.VERB_MODIFIERS.get(verb)
        colour = (Modifier.tile_color(modifier) if modifier is not None
                  else (60, 60, 60))
        # A verb the modifier table has no row for still gets a chip: the verb's
        # own first letter is a better badge than an empty plate.
        letter = (Modifier.glyph(modifier) if modifier is not None
                  else Verb.name(verb)[:1])
        if not letter or letter == "+":
            letter = Verb.name(verb)[:1]
        pygame.draw.rect(screen, VERB_BADGE_FILL, plate, border_radius=2)
        pygame.draw.rect(screen, colour, plate, 1, border_radius=2)
        label = font("mini").render(letter, True, colour)
        # A tile holding all four chips has only eight pixels to a chip, so the
        # letter is scaled down to fit — keeping its shape, so it still reads as
        # a letter rather than a smear across the plate.
        inner = (max(1, plate.width - 2), max(1, plate.height - 2))
        if label.get_width() > inner[0] or label.get_height() > inner[1]:
            ratio = min(inner[0] / label.get_width(),
                        inner[1] / label.get_height())
            label = _fit_surface(
                label, (max(1, int(label.get_width() * ratio)),
                        max(1, int(label.get_height() * ratio))))
        screen.blit(label, label.get_rect(center=plate.center))


def preview_pack_type(kind, value):
    """The pack type an opening previews, or None when it gives no pack.

    A "pack" result names its components.Pack type, a "trade" names the pack
    it pays for the item sunk into it, and "ball"/"marble" are the two marker
    packs (see ui.MARKER_PACK_COLORS) — all of them drawn as a sealed bundle by
    draw_pack_bundle. Everything else (cash, squares, a shop counter, a
    merge/gild) is not a pack and keeps its structure face.
    """
    if kind == "pack":
        return value
    if kind in ("ball", "marble"):
        return kind
    if kind == "trade":
        return value
    return None


def draw_structure_reward_preview(screen, item, rect, preview):
    """Draw a structure as the reward the selected tool would open it for.

    User request: "when a tool that can break, fix, dig, or reveal is selected,
    change the icon of all structures that can be unlocked with that tool to
    the icon of the pack that they give when that tool is used on them, and box
    them in a blue color." A pack-opening door wears that pack's normal sealed
    bundle in the structure's square; a door that pays an action (a mirror's
    Recognition or Strength, the dice tower's Rerolls) wears that action's card
    face; the rest keep their own structure icon.
    """
    _verb, kind, value = preview
    pack_type = preview_pack_type(kind, value)
    if pack_type is not None:
        draw_pack_bundle(screen, pack_type, rect)
        return True
    if kind == "action":
        draw_action(screen, ActionItem(value, Action.PRICES.get(value, 24)), rect)
        return True
    if kind == "rerolls":
        draw_action(screen, ActionItem(Action.REROLL,
                                       Action.PRICES.get(Action.REROLL, 26)), rect)
        return True
    draw_structure(screen, item, rect)
    return False


def _draw_structure_icon(screen, value, rect):
    """Draw a structure's own icon inside its tile.

    User request: "give each structure an icon." Every structure used to wear
    one geometric glyph; each now has a little drawing of its own — a hole, a
    pool, a mirror, a clay figure, cut stone, a glimmering shrine, a vault door,
    a workbench, stacked crates, shelves of books, drawers, a coin, a tear in the
    world, a shed — drawn in pale ink over the tile's material, so a board of
    structures reads at a glance and two of them are never confused.

    Returns True when it drew something, and False for a value it has no art for
    (draw_structure then falls back to the glyph).
    """
    if rect.width < 10 or rect.height < 10:
        return False
    light = (240, 242, 246)
    mid = (196, 202, 210)
    ink = (44, 42, 40)
    x, y, w, h = rect.x, rect.y, rect.width, rect.height
    u = max(2, min(w, h) // 8)          # one unit of the drawing
    cx, cy = rect.center

    def box(gx, gy, gw, gh, colour, radius=0):
        pygame.draw.rect(screen, colour,
                         pygame.Rect(int(gx), int(gy), int(gw), int(gh)),
                         border_radius=radius)

    def ring(gx, gy, r, colour, thickness=1):
        pygame.draw.circle(screen, colour, (int(gx), int(gy)), int(r), thickness)

    def disc(gx, gy, r, colour):
        pygame.draw.circle(screen, colour, (int(gx), int(gy)), int(r))

    if value == Structure.PIT:
        # A hole in the ground, with a rim of dug earth and a stone falling in.
        disc(cx, cy + u // 2, u * 2.6, ink)
        ring(cx, cy + u // 2, u * 2.6, mid, max(1, u // 2))
        disc(cx - u, cy - u, max(1, u // 2), mid)
        disc(cx + u * 2, cy - u - u // 2, max(1, u // 3), mid)
        return True
    if value == Structure.MIRROR:
        # A looking glass: a silvered oval in a frame, with a shine across it.
        box(cx - u * 2, y + u * 2, u * 4, h - u * 4, mid, radius=u * 2)
        box(cx - u, y + u * 3, u * 2, h - u * 6, light, radius=u)
        pygame.draw.line(screen, light, (cx - u * 2, y + u * 3),
                         (cx - u, y + u * 2), 2)
        return True
    if value == Structure.GOLEM:
        # A figure of river clay: a head, a body and two heavy arms.
        disc(cx, y + u * 2, u * 1.4, mid)
        box(cx - u * 1.5, y + u * 3, u * 3, h - u * 5, mid, radius=u)
        box(cx - u * 3, y + u * 4, u, u * 3, mid, radius=u // 2)
        box(cx + u * 2, y + u * 4, u, u * 3, mid, radius=u // 2)
        disc(cx - u // 2, y + u * 2, max(1, u // 3), ink)
        disc(cx + u // 2, y + u * 2, max(1, u // 3), ink)
        return True
    if value == Structure.QUARRY:
        # Cut stone: three stepped blocks of a quarry face.
        box(x + u, y + u * 4, u * 3, u * 3, mid)
        box(x + u * 4, y + u * 3, u * 3, u * 4, light, )
        box(x + u * 2, y + u, u * 4, u * 2, mid)
        pygame.draw.line(screen, ink, (x + u * 2, y + u * 3),
                         (x + u * 6, y + u * 3), 1)
        return True
    if value == Structure.SHRINE:
        # An altar with something glimmering above it.
        box(cx - u * 2, y + h - u * 3, u * 4, u * 2, mid, radius=u // 2)
        pygame.draw.polygon(screen, light,
                            [(cx, y + u), (cx + u, y + u * 3),
                             (cx, y + u * 5), (cx - u, y + u * 3)])
        ring(cx, y + u * 3, u * 2, light)
        return True
    if value == Structure.VAULT:
        # A strongbox door: a round wheel with four spokes on a heavy frame.
        box(x + u, y + u, w - u * 2, h - u * 2, mid, radius=u // 2)
        ring(cx, cy, u * 2, ink, 2)
        for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
            pygame.draw.line(screen, ink, (cx, cy),
                             (cx + dx * u * 2, cy + dy * u * 2), 2)
        disc(cx, cy, max(1, u // 2), light)
        return True
    if value == Structure.WORKBENCH:
        # A bench top on two legs, with a hammer lying on it.
        box(x + u, cy, w - u * 2, u, light)
        box(x + u, cy + u, u, u * 3, mid)
        box(x + w - u * 2, cy + u, u, u * 3, mid)
        box(cx - u * 2, cy - u * 2, u * 2, u, light)
        box(cx + u // 2, cy - u * 3, u // 2, u * 3, mid)
        return True
    if value == Structure.LIBRARY:
        # Shelves of books: a shelf line with three spines on it.
        box(x + u, y + u * 2, w - u * 2, u, mid)
        for index, height in enumerate((u * 4, u * 5, u * 3)):
            left = x + u * 2 + index * u * 2
            box(left, y + h - u * 2 - height, u * 1.5, height, light)
        box(x + u, y + h - u * 2, w - u * 2, u, mid)
        return True
    if value == Structure.MINT:
        # A stamped coin, with the press mark on it.
        disc(cx, cy, u * 3, light)
        ring(cx, cy, u * 3, ink, 2)
        ring(cx, cy, u * 2, ink)
        box(cx - u // 2, cy - u, u, u * 2, ink)
        return True
    if value == Structure.RIFT:
        # A tear in the world: a bright seam between two dark jaws.
        pygame.draw.polygon(screen, ink,
                            [(cx - u * 2, y + u), (cx, cy - u),
                             (cx - u, cy + u), (cx - u * 2, y + h - u),
                             (cx + u, cy + u), (cx + u * 2, y + u * 2)])
        pygame.draw.line(screen, light, (cx, cy - u * 2), (cx, cy + u * 2), 2)
        return True
    if value == Structure.SHED:
        # A little shed: a pitched roof over a door.
        pygame.draw.polygon(screen, light,
                            [(cx, y + u), (x + w - u, cy), (x + u, cy)])
        box(x + u * 2, cy, w - u * 4, h - u * 4, mid)
        box(cx - u, cy + u, u * 2, h - u * 5, ink)
        return True
    if value == Structure.SHOP:
        # A market stall: a striped awning over a counter, with a coin on it.
        for step in range(4):
            colour = light if step % 2 == 0 else (186, 96, 82)
            box(x + u + step * (w - u * 2) / 4, y + u,
                (w - u * 2) / 4, u * 2, colour)
        box(x + u, cy - u // 2, w - u * 2, u // 2, mid)
        box(x + u * 2, cy + u, w - u * 4, h - u * 5, mid)
        disc(cx, cy + u * 2, max(1, u // 2), ink)
        return True
    if value == Structure.SPRING:
        # A bubbling spring: a stone ring with water rising out of it.
        ring(cx, cy + u, u * 2, mid, max(2, u // 3))
        disc(cx, cy + u, max(2, u * 2 - u // 2), ink)
        for step, height in enumerate((u * 3, u * 4, u * 2)):
            left = cx - u + step * u
            top = max(y + u, cy + u - height)
            pygame.draw.line(screen, light, (left, cy),
                             (left, top), 2)
        return True
    if value == Structure.DICE_TOWER:
        # A tower with a die tumbling out of its door.
        box(cx - u * 2, y + u, u * 4, h - u * 3, mid, radius=u // 2)
        box(cx - u, y + u * 2, u * 2, u * 2, ink)
        box(cx - u * 2, y + u * 4, u * 4, u, light)
        box(x + u, cy + u, u * 2, u * 2, light, radius=u // 2)
        disc(x + u + u, cy + u + u, max(1, u // 3), ink)
        return True
    if value == Structure.CHEST:
        # A banded chest: a rounded lid on a body, with a latch.
        box(x + u, y + u * 3, w - u * 2, h - u * 5, mid, radius=u // 2)
        box(x + u, y + u, w - u * 2, u * 2, light, radius=u // 2)
        pygame.draw.line(screen, ink, (x + u, y + u * 3), (x + w - u, y + u * 3), 2)
        box(cx - u // 2, y + u * 3, u, u * 2, ink)
        return True
    if value == Structure.SURVEY_STONE:
        # A standing stone with a surveyor's mark, and a plotted square beside it.
        box(cx - u * 2, y + u, u * 3, h - u * 2, mid, radius=u // 2)
        pygame.draw.line(screen, ink, (cx - u * 2, y + u * 3),
                         (cx + u, y + u * 3), 2)
        pygame.draw.line(screen, ink, (cx - u // 2, y + u * 2),
                         (cx - u // 2, y + u * 5), 2)
        box(x + w - u * 3, cy, u * 2, u * 3, light)
        pygame.draw.line(screen, ink, (x + w - u * 3, cy + u * 2),
                         (x + w - u, cy + u * 2), 1)
        return True
    if value == Structure.WISHING_WELL:
        # A well: a round mouth under two posts and a little pitched roof.
        pygame.draw.polygon(screen, light,
                            [(cx, y + u), (x + w - u, cy - u), (x + u, cy - u)])
        box(x + u, cy - u, u // 2 + 1, u * 2, mid)
        box(x + w - u - u // 2, cy - u, u // 2 + 1, u * 2, mid)
        ring(cx, cy + u, u * 2, mid, max(2, u // 2))
        disc(cx, cy + u, max(2, u * 2 - u // 2), ink)
        return True
    if value == Structure.SINKHOLE:
        # A hole with the ground spiralling down into it.
        disc(cx, cy + u, u * 3, ink)
        for step in range(3):
            angle = step * u
            pygame.draw.arc(screen, mid,
                            pygame.Rect(cx - u * 3 + step * u, cy + u - u * 3 + step * u,
                                        u * 6 - step * u * 2, u * 6 - step * u * 2),
                            angle, angle + 2.2, 2)
        disc(cx, cy + u, max(1, u), ink)
        return True
    if value == Structure.ORACLE:
        # A tripod bowl with three sparks rising out of it.
        pygame.draw.polygon(screen, mid,
                            [(cx - u * 2, cy + u * 2), (cx + u * 2, cy + u * 2),
                             (cx, cy + u * 3)])
        box(cx - u * 2, cy + u, u * 4, u, light)
        for dx, dy, size in ((-u, -u * 2, max(1, u // 2)), (0, -u * 3, u // 3),
                             (u, -u, max(1, u // 3))):
            disc(cx + dx, cy + dy, max(1, size), light)
        return True
    if value == Structure.ANVIL:
        # An anvil: a heavy waist, a horn and a foot.
        pygame.draw.polygon(screen, mid,
                            [(x + u, cy - u), (x + w - u * 2, cy - u),
                             (x + w - u, cy), (cx + u, cy + u),
                             (cx + u * 2, cy + u * 3),
                             (cx - u * 2, cy + u * 3), (cx - u, cy + u),
                             (x + u, cy + u)])
        box(x + u, cy + u * 3, w - u * 2, u, mid)
        pygame.draw.line(screen, ink, (x + u, cy - u), (x + w - u * 2, cy - u), 2)
        return True
    if value == Structure.BELLOWS:
        # A pair of bellows: two boards on a hinge, with a nozzle.
        pygame.draw.polygon(screen, mid,
                            [(x + u, cy - u * 2), (x + w - u * 3, cy - u * 3),
                             (x + w - u * 3, cy + u * 3), (x + u, cy + u * 2)])
        pygame.draw.polygon(screen, light,
                            [(x + u, cy - u * 2), (x + w - u * 3, cy - u),
                             (x + w - u * 3, cy + u), (x + u, cy + u * 2)])
        box(x + w - u * 3, cy - u // 2, u * 2, u, ink)
        pygame.draw.line(screen, ink, (x + u * 2, cy - u * 3 + 1),
                         (x + u * 2, cy + u * 3 - 1), 1)
        return True
    # COMMENTED OUT with the reliquary (user request: "remove modifier pack and
    # reliquary").
    # if value == Structure.RELIQUARY:
    #     # A shrine box of grafts: a little case with a lid, and a mark floating
    #     # above it — the one door whose contents are written rather than made.
    #     box(x + u * 2, cy - u, w - u * 4, u * 4 + u, mid, radius=u // 2)
    #     box(x + u, cy - u * 2, w - u * 2, u, light, radius=u // 2)
    #     pygame.draw.line(screen, ink, (x + u * 2, cy + u * 2),
    #                      (x + w - u * 2, cy + u * 2), 1)
    #     box(cx - u // 4, cy, u // 2 + 1, u * 2, light)
    #     box(cx - u, cy + u * 3 // 4, u * 2, u // 2 + 1, light)
    #     pygame.draw.polygon(screen, light,
    #                         [(cx, y + u), (cx + u // 2, y + u * 2),
    #                          (cx, y + u * 3), (cx - u // 2, y + u * 2)])
    #     return True
    return False


def draw_tool(screen, item, rect, label=True):
    """Draw a tool as a mini card of the CARDS family (see _draw_card_frame).

    A tool, an action and a whole card are one group (user request: "merge
    cards, actions, and tools into the same group, called 'cards' ... give them
    all the same ui style"), so a tool wears the same rounded face and the same
    RARITY frame the other two do, in its own colour, with its own picture (and
    its name, when there is room for it: see the board and the hand, where the
    label is drawn and the collection's icon, where it is not).
    """
    draw_item_tile(screen, item, rect,
                   lambda surface, box: _draw_tool_face(surface, item, box, label),
                   lambda box: tool_icon_rect(box, label))


def _draw_tool_face(screen, item, rect, label=True):
    """A tool's tile with no NEGATIVE look on it (see draw_tool)."""
    color = Tool.COLORS.get(item.value, (110, 110, 110))
    pygame.draw.rect(screen, color, rect, border_radius=6)
    _draw_card_frame(screen, rect, Rarity.color(Rarity.of_kind("tool", item.value)))
    icon = tool_icon_rect(rect, label)
    if not _blit_icon_art(screen, _tool_art(item.value), icon.center, icon.width):
        glyph = font("glyph").render(Tool.GLYPHS.get(item.value, "?"), True, WHITE)
        screen.blit(glyph, glyph.get_rect(center=icon.center))
    if label:
        text = font("tiny").render(Tool.name(item.value).upper()[:6], True, WHITE)
        screen.blit(text, text.get_rect(midbottom=(rect.centerx, rect.bottom - 2)))


def board_unit_button_label(game):
    """The text on the BUY half of the bar's board-square row: what it buys,
    and what it costs."""
    return f"BUY ${game._board_unit_price()}"


def unlock_button_label(game):
    """The text on the UNLOCK half: the switch, and the units it will spend.

    "UNLOCK x2" while the player holds two Board Units. With none in hand it
    says which way the switch is thrown instead — an UNLOCK that is on can open
    nothing until a Board Unit is bought, because a square is only ever paid for
    with a unit already in hand (see Game._spend_board_unit_on). The switch
    itself gates expanding at all: off, no locked square opens.
    """
    units = getattr(game, "board_units", 0)
    if units:
        return f"UNLOCK x{units}"
    return "UNLOCK ON" if getattr(game, "board_unlock_mode", False) else "UNLOCK OFF"


def _draw_bar_button_text(game, text, rect, colour, lift=0):
    """Centre one line of button text, in the biggest font that fits ``rect``.

    ``lift`` moves the text up (a hover) or down (a press) by that many pixels:
    the button's own rect never moves, so what the pointer clicks is still what
    the pointer sees.
    """
    face = _fit_font(game, text, rect.width - 8, (font("mini"), game.tiny_font))
    label = face.render(text, True, colour)
    game.screen.blit(label, label.get_rect(
        center=(rect.centerx, rect.centery + lift)))


# How a button reads: idle, under the pointer (the label lifts a pixel and the
# button brightens), or HELD DOWN (the label sinks and the button darkens).
# User requests: "add hover/press on bar buttons ..." and "spread the
# button hover/press code to pack options, collection entries, and every button
# in the start menu."
BUTTON_HOVER_LIFT = 1
BUTTON_PRESS_DROP = 1


def button_state(rect, mouse_pos=None):
    """How any button reads this frame: ``(hovered, pressed)``.

    HOVERED is the pointer standing on the button, and PRESSED is a click being
    HELD DOWN on it. Both are questions about the mouse alone (see
    ``pygame.mouse.get_pressed``) rather than state the game has to remember:
    every button acts the moment it is pressed, so the press is exactly what
    has to show, and nothing here can be left switched on by an event that never
    arrived (a window losing focus mid-click included).

    One reading for every button in the game — the bar's, the pack's options,
    the collection's cells and the start menu's — so they all lift and sink
    together (see button_fill / draw_button).
    """
    pos = pygame.mouse.get_pos() if mouse_pos is None else mouse_pos
    hovered = rect.collidepoint(pos)
    if not hovered:
        return False, False
    try:
        held = bool(pygame.mouse.get_pressed()[0])
    except pygame.error:                   # pragma: no cover - a bare dummy video
        held = False
    return True, held


def button_fill(rect, fill, hover_fill, pressed_fill):
    """A button's fill this frame, from its state: ``(colour, hovered, pressed)``.

    For the buttons drawn in their own way rather than through draw_button — a
    collection cell, a save slot, a profile row — which want the same three
    fills the bar's buttons wear without the centred label.
    """
    hovered, pressed = button_state(rect)
    if pressed:
        return pressed_fill, hovered, pressed
    if hovered:
        return hover_fill, hovered, pressed
    return fill, hovered, pressed


def button_lift(hovered, pressed):
    """The pixel a button's content rides at: up on hover, down on press."""
    if pressed:
        return BUTTON_PRESS_DROP
    if hovered:
        return -BUTTON_HOVER_LIFT
    return 0


def draw_button(game, rect, label, fill, hover_fill, pressed_fill,
                text_color=WHITE, border_color=WHITE, border_width=1,
                radius=6, label_font=None):
    """Draw a rect-and-label button with its hover and press states.

    The three fills are the button's own (idle, under the pointer, held down),
    so every button keeps its own colour language — the unlock switch's gold,
    the buy button's green — while all of them brighten and thicken their
    border under the pointer, lift their label a pixel when hovered and sink it
    a pixel while held.
    """
    colour, hovered, pressed = button_fill(rect, fill, hover_fill, pressed_fill)
    border_width = max(2, border_width) if (hovered or pressed) else border_width
    lift = button_lift(hovered, pressed)
    pygame.draw.rect(game.screen, colour, rect, border_radius=radius)
    pygame.draw.rect(game.screen, border_color, rect, border_width,
                     border_radius=radius)
    if label_font is None:
        _draw_bar_button_text(game, label, rect, text_color, lift=lift)
    else:
        text = label_font.render(label, True, text_color)
        game.screen.blit(text, text.get_rect(
            center=(rect.centerx, rect.centery + lift)))


def draw_board_unit_button(game):
    """Draw the bar's BUY button: one Board Unit for a locked square.

    A Board Unit is not an item the player owns — it is counted in
    ``Game.board_units`` and spent by clicking a locked square — so it needs no
    art and no shelf slot: it is a button in the top bar (user request: "make
    board slots a button in the top bar instead of a shop item"). It used to be
    one button reading "BOARD UNIT $16 x2", and it is now the LEFT half of a
    two-button row (user request: "split the board square button into 2 buttons:
    one that buys a board square, and the other that unlocks board squares when
    toggled"): this half carries what it buys and its price, red when the purse
    cannot reach it, and its neighbour (draw_unlock_button) carries the switch
    and the units in hand.
    """
    rect = BOARD_UNIT_BUTTON_RECT
    price = game._board_unit_price()
    affordable = game.cash >= price
    draw_button(game, rect, board_unit_button_label(game),
                    (45, 95, 55), (58, 118, 70), (34, 72, 42),
                    text_color=WHITE if affordable else RED, radius=4)


def draw_unlock_button(game):
    """Draw the bar's UNLOCK toggle, right of the BUY button.

    With the toggle ON a click on any locked square opens it — for a Board Unit
    the player is HOLDING (see Game._spend_board_unit_on), so expanding several
    squares in a row is one click each instead of a trip to the bar between
    them; with none in hand the square stays shut and the message says to buy
    one. With it OFF no locked square opens at all: the switch is what turns
    expanding on and off. The button is gold, and gold-framed, while it is on and
    grey while it is off, so the frame reads as a switch rather than a press, and
    its label carries the units in hand beside the switch's name.
    """
    rect = UNLOCK_BUTTON_RECT
    on = getattr(game, "board_unlock_mode", False)
    if on:
        fill, hover, pressed = (120, 98, 30), (150, 125, 40), (92, 76, 24)
    else:
        fill, hover, pressed = (52, 52, 62), (70, 70, 80), (40, 40, 50)
    draw_button(game, rect, unlock_button_label(game), fill, hover, pressed,
                    text_color=YELLOW if on else WHITE,
                    border_color=YELLOW if on else WHITE,
                    border_width=2 if on else 1, radius=4)


def home_button_label(game):
    """The text on the HOME button: HOME, and the zoom it would put back.

    The button also reports the zoom it returns to, so a player who has zoomed
    the board can see what HOME is about to do (see Game.go_home).
    """
    return f"HOME {_fmt_zoom(getattr(game, 'home_zoom', 1.0))}x"


def _fmt_zoom(zoom):
    """A zoom level as the button prints it: "1x", "1.25x", "0.8x", "0.004x".

    The zoom has no zoom-out limit, so a zoomed-far-out view is printed to two
    significant figures instead of rounding away to "0".
    """
    zoom = float(zoom)
    if 0.0 < zoom < 0.1:
        return f"{zoom:.2g}"
    text = f"{zoom:.2f}".rstrip("0").rstrip(".")
    return text or "1"


def draw_home_button(game):
    """Draw the HOME button: the board's view back where the save began.

    User request: "add a home button below the board square button that sets the
    position and zoom to what it was when the save was created." It hangs under
    the board-square row (see HOME_BUTTON_RECT), gold while the board is away
    from home and grey once it is already there — the same reading as the
    UNLOCK switch beside it: lit means the click does something.
    """
    rect = HOME_BUTTON_RECT
    away = not getattr(game, "at_home", lambda: True)()
    if away:
        fill, hover, pressed = (120, 98, 30), (150, 125, 40), (92, 76, 24)
    else:
        fill, hover, pressed = (52, 52, 62), (70, 70, 80), (40, 40, 50)
    draw_button(game, rect, home_button_label(game), fill, hover, pressed,
                    text_color=YELLOW if away else WHITE,
                    border_color=YELLOW if away else WHITE,
                    border_width=2 if away else 1, radius=4)


def roll_speed_label(game):
    """The text on the roll-speed toggle, e.g. ``SPEED 0.25x``."""
    speed = float(getattr(game, "roll_speed", DEFAULT_ROLL_SPEED))
    return f"SPEED {_fmt_zoom(speed)}x"


def draw_roll_speed_button(game):
    """Draw the roll-speed toggle under HOME (see Game.toggle_roll_speed)."""
    rect = ROLL_SPEED_BUTTON_RECT
    speed = float(getattr(game, "roll_speed", DEFAULT_ROLL_SPEED))
    normal = abs(speed - DEFAULT_ROLL_SPEED) < 1e-9
    if normal:
        fill, hover, pressed = (52, 52, 62), (70, 70, 80), (40, 40, 50)
        text_color = border_color = WHITE
        border_width = 1
    else:
        fill, hover, pressed = (48, 82, 120), (66, 108, 154), (36, 62, 92)
        text_color = border_color = YELLOW
        border_width = 2
    draw_button(game, rect, roll_speed_label(game), fill, hover, pressed,
                    text_color=text_color, border_color=border_color,
                    border_width=border_width, radius=4)


def draw_resource_option(screen, option, rect):
    """Draw a resource pack option: a resource tile in its scorer's colour.

    A resource option is not a component — it is POINTS — so it wears the
    scorer's own colour (the same colour the scorer component and its blocks
    wear, see Scorer.color) with the points written on it, which is what the
    choice is actually about: how many points, and of which resource.
    """
    pygame.draw.rect(screen, Scorer.color(option.scorer), rect)
    pygame.draw.rect(screen, WHITE, rect, 2)
    text = font("tiny").render(points_text(option.points), True, BLACK)
    screen.blit(text, text.get_rect(center=(rect.centerx, rect.centery + 4)))
    label = font("tiny").render(resource_point_label(option.scorer)[:4], True, BLACK)
    screen.blit(label, label.get_rect(center=(rect.centerx, rect.top + 9)))


# The BALL and MARBLE packs are not shelf packs (see items.OfferPack): they have
# no row in the components.Pack tables, so their face is drawn from these two.
# The SHAPE pop-up (see Game._open_shape_pick) is a marker pack too, and wears
# the Shape pack's own colour and letter.
MARKER_PACK_COLORS = {"ball": (198, 162, 92), "marble": (150, 120, 220),
                      SHAPE_PICK_PACK: (90, 140, 200)}
MARKER_PACK_GLYPHS = {"ball": "B", "marble": "M", SHAPE_PICK_PACK: "S"}


def pack_color(pack_type):
    """A pack's face colour, for a shelf pack or one of the two marker packs."""
    if isinstance(pack_type, str):
        return MARKER_PACK_COLORS.get(pack_type, (120, 120, 130))
    return Pack.color(pack_type)


def pack_glyph(pack_type):
    """A pack's fallback glyph (drawn when its icon art is missing)."""
    if isinstance(pack_type, str):
        return MARKER_PACK_GLYPHS.get(pack_type, "?")
    return Pack.glyph(pack_type)


def pack_rule_text(game, pack):
    """The one-line rule under a pack's name: what it deals and what is kept.

    A shelf pack reads from its SIZE (see Pack.options / Pack.size_description);
    a ball pack is a choice of marbles of any rarity and keeps one, and a marble
    pack hands over the copies its own tier is worth (see
    components.MARBLE_PACK_COPIES) — halved in an endless save (see
    Game.marble_pack_grant), so the line and the pick agree.

    The SHAPE pop-up (see Game._open_shape_pick) is not dealt at all: every shape
    in the game is on the table for the player to pick the block's shape from.
    """
    pack_type = getattr(pack, "pack_type", None)
    count = len(getattr(pack, "options", ()) or ())
    if pack_type == "ball":
        return (f"{count} options, keep 1 — any marble type, of any rarity")
    if pack_type == "marble":
        copies = marble_pack_copies(pack.rarity) if pack.rarity is not None else 1
        copies = game.marble_pack_grant(copies)
        plural = "" if copies == 1 else "s"
        return (f"{count} options, keep 1 — {copies} marble{plural} of the type "
                f"you pick")
    if pack_type == SHAPE_PICK_PACK:
        return ("Pick the shape of the block you build — no effects, "
                "no scorer")
    return f"{Pack.options(pack.size)} options, {Pack.size_description(pack.size)}"


def draw_pack_bundle(screen, pack_type, rect):
    """Draw a pack's sealed bundle: the box, its band and the type's glyph.

    What a pack LOOKS like before its contents are known — the type's colour
    and letter, and no size at all (see draw_pack for the size pips and the option
    count, and ui.draw_collection_icon for the codex entry, which is about the
    TYPE rather than any one size). Returns the band rect, which is where the
    size's pips go.
    """
    colour = pack_color(pack_type)
    screen.fill((38, 38, 44), rect)
    pygame.draw.rect(screen, colour, rect, 3)
    # What the pack HOLDS, drawn on the box itself (see _build_pack_art): the
    # type's letter used to sit here. It goes UNDER the band, so the band still
    # runs across the bundle as a strap and the pips still land on it.
    icon = pack_icon_rect(rect)
    if not _blit_icon_art(screen, _pack_art(pack_type),
                          icon.center, icon.width):
        glyph = font("tile").render(pack_glyph(pack_type), True, WHITE)
        screen.blit(glyph, glyph.get_rect(center=(rect.centerx, rect.top + 11)))
    band = pygame.Rect(rect.x + 2, rect.centery - 3, rect.width - 4, 7)
    screen.fill(colour, band)
    return band


def draw_pack(screen, pack, rect):
    """Draw a pack: a sealed bundle in its type's colour, in the cell's box.

    A pack is DRAWN as a box rather than as its contents (the contents are a
    surprise until it is opened): a dark bundle with a band across it in the
    type's colour, the size pip, and the type's glyph. A pack being kept from
    (mid-choice) draws the same bundle, so the shop slot still reads as the
    pack it holds. The pips are the pack's own SIZE count; how many options the
    player may actually take is the game's (a Bulk Order widens it ? see
    Game.pack_keep), and the overlay's header and the hover row say that one.
    """
    band = draw_pack_bundle(screen, pack.pack_type, rect)
    keep_big = pack.keep > 1
    pips = pack.keep
    for index in range(pips):
        cx = rect.centerx + (index - (pips - 1) / 2) * 9
        pygame.draw.circle(screen, (30, 30, 34), (int(cx), band.centery), 2)
    size = font("tiny").render(
        f"{len(getattr(pack, 'options', ()) or ())}", True,
        (235, 235, 235) if not keep_big else (255, 215, 0))
    screen.blit(size, size.get_rect(midbottom=(rect.centerx, rect.bottom - 3)))


def draw_marble_icon(screen, marble_type, rect):
    """Draw a marble of the given TYPE into a small cell (see draw_marble_column).

    The column's slots, the marble packs' options and the codex all want the same
    little sphere the board draws, so this is the one place that draws one: the
    type's own marble ON SHOW (see marble.display_marble) — its own art in the
    colours it always wears, turning slowly — parked in the cell's middle and
    drawn by draw_marble.
    """
    display = display_marble(marble_type)
    display.position = np.array([float(rect.centerx), float(rect.centery)])
    display.radius = max(3.0, min(rect.width, rect.height) / 2 - 3)
    draw_marble(display, screen, 0.0)


# The open pack's overlay: a panel over the middle of the play screen with one
# cell per option (see Game._click_pack). The option cells are laid out in a
# grid of at most PACK_OPTION_COLS per row, so a giga pack's six options read as
# two rows of three, and each cell carries the option's own art plus its name.
# The SHAPE pop-up (see Game._open_shape_pick) puts every shape in the game on
# the table at once, so it uses the wider row PACK_SHAPE_OPTION_COLS to keep the
# panel on the screen.
PACK_OPTION_COLS = 3
PACK_SHAPE_OPTION_COLS = 7
PACK_OPTION_CELL = 132
PACK_OPTION_GAP = 12
PACK_OPTION_HEADER = 44
PACK_OPTION_FOOTER = 40
# The footer's buttons: REROLL (the counter's own price), REROLL (CARD) when the
# player holds a Reroll card to spend, and SKIP. They are laid out as one
# centred row, so however many there are they never overlap.
PACK_BUTTON_WIDTH = 116
PACK_BUTTON_GAP = 8
PACK_BUTTON_HEIGHT = 24


def pack_option_cols(game):
    """How many option cells the open pack lays out per row (see PACK_OPTION_COLS)."""
    pack = getattr(game, "open_pack", None)
    if getattr(pack, "pack_type", None) == SHAPE_PICK_PACK:
        return PACK_SHAPE_OPTION_COLS
    return PACK_OPTION_COLS


def pack_panel_rect(game):
    """The panel the open pack's options are drawn in."""
    pack = game.open_pack
    options = max(1, len(pack.options))
    cols = min(pack_option_cols(game), options)
    rows = (options + cols - 1) // cols
    width = cols * PACK_OPTION_CELL + (cols - 1) * PACK_OPTION_GAP + 40
    height = (rows * PACK_OPTION_CELL + (rows - 1) * PACK_OPTION_GAP
              + PACK_OPTION_HEADER + PACK_OPTION_FOOTER)
    return pygame.Rect((SCREEN_WIDTH - width) // 2,
                       (SCREEN_HEIGHT - height) // 2, width, height)


def pack_footer_rects(game):
    """The open pack's footer buttons, keyed by what they do.

    ``reroll`` is the paid reroll (the counter's own price — user request: "add
    rerolls to packs for the same price as in the shop"), ``reroll_card`` is the
    free one that spends a Reroll card the player has in hand, and ``skip``
    closes the pack. The card button only exists while the player HAS one to
    spend (see Game.can_reroll_with_card), so the row never offers a button that
    cannot do anything.

    The SHAPE pop-up (see Game._open_shape_pick) is the one pack with nothing to
    reroll — every shape is on the table — so its row is CANCEL alone.
    """
    panel = pack_panel_rect(game)
    if getattr(game.open_pack, "pack_type", None) == SHAPE_PICK_PACK:
        names = ["skip"]
    else:
        names = ["reroll", "skip"]
        if game.can_reroll_with_card():
            names.insert(1, "reroll_card")
    total = (len(names) * PACK_BUTTON_WIDTH
             + (len(names) - 1) * PACK_BUTTON_GAP)
    left = panel.centerx - total // 2
    top = panel.bottom - PACK_OPTION_FOOTER + (PACK_OPTION_FOOTER
                                               - PACK_BUTTON_HEIGHT) // 2
    return {name: pygame.Rect(
                left + index * (PACK_BUTTON_WIDTH + PACK_BUTTON_GAP), top,
                PACK_BUTTON_WIDTH, PACK_BUTTON_HEIGHT)
            for index, name in enumerate(names)}


def pack_option_rects(game):
    """One rect per option of the open pack, in the order they are drawn.

    The order is the pack's own (``pack.options``), so a click can be mapped
    straight back to the option it landed on: index i of this list is index i of
    the pack's options (see Game.pack_option_at).
    """
    if game.open_pack is None:
        return []
    panel = pack_panel_rect(game)
    cols = pack_option_cols(game)
    rects = []
    for index in range(len(game.open_pack.options)):
        col = index % cols
        row = index // cols
        rects.append(pygame.Rect(
            panel.x + 20 + col * (PACK_OPTION_CELL + PACK_OPTION_GAP),
            panel.y + PACK_OPTION_HEADER + row * (PACK_OPTION_CELL + PACK_OPTION_GAP),
            PACK_OPTION_CELL, PACK_OPTION_CELL))
    return rects


def pack_skip_rect(game):
    """The open pack's SKIP button: leave the options that are still on the table."""
    return pack_footer_rects(game)["skip"]


def pack_reroll_rect(game):
    """The open pack's paid REROLL button (priced exactly like the counter's).

    None for the SHAPE pop-up, which has no reroll at all (see
    Game._open_shape_pick).
    """
    return pack_footer_rects(game).get("reroll")


def pack_reroll_card_rect(game):
    """The open pack's spend-a-Reroll-card button, or None without one in hand."""
    return pack_footer_rects(game).get("reroll_card")


def pack_button_label(game, name):
    """The words on one of the open pack's footer buttons.

    The SHAPE pop-up's one button cancels the shape choice (see
    Game._open_shape_pick): nothing was dealt, so there is no rest to skip.
    """
    if name == "skip":
        if getattr(game.open_pack, "pack_type", None) == SHAPE_PICK_PACK:
            return "CANCEL"
        return "SKIP THE REST"
    if name == "reroll_card":
        return "REROLL (CARD)"
    return game.reroll_price_label()


def marble_pick_loss(game, option):
    """How many marbles a marble option would lose to the column's CAPACITY.

    User request: "the column should be 15 marbles high, which is its capacity",
    and a grant beyond it is withheld — so a marble pack's option that would not
    fit whole has to say how many copies are lost BEFORE the pick is made (see
    draw_pack_overlay). 0 for every other kind of option, and for a marble pick
    the column can take whole.

    The copies counted are what the pick would really hand over, which in an
    endless save is half the pack's own figure (see Game.marble_pack_grant), so
    the warning and the grant can never disagree.
    """
    if getattr(option, "kind", None) != "marble":
        return 0
    copies = game.marble_pack_grant(max(1, int(getattr(option, "amount", 1) or 1)))
    return max(0, copies - max(0, game.marble_column_free()))


# How the open pack deals itself in (see draw_pack_overlay): the dimmed backdrop
# fades up over PACK_FADE_SECONDS, then each option flips face-up in turn, one
# every PACK_DEAL_STAGGER seconds and PACK_DEAL_SECONDS each, rising
# PACK_DEAL_RISE px as it lands. User request: "add hover/press on bar buttons
# and pack opening animations."
PACK_FADE_SECONDS = 0.14
PACK_DEAL_SECONDS = 0.26
PACK_DEAL_STAGGER = 0.05
PACK_DEAL_RISE = 10
# What Game.pack_anim reads before a pack has ever been opened: past every
# option's deal-in, so a pack nobody has ticked (a test drawing the overlay
# straight after filling it) is drawn exactly as it always was, fully dealt.
PACK_ANIM_DONE = 1e9


def pack_fade(game):
    """How far the pack's dimmed backdrop has faded in: 0 to 1."""
    elapsed = float(getattr(game, "pack_anim", 1.0))
    if PACK_FADE_SECONDS <= 0.0:
        return 1.0
    return max(0.0, min(1.0, elapsed / PACK_FADE_SECONDS))


def pack_option_progress(game, index):
    """How far along one option's deal-in is: 0 not started, 1 landed.

    The options deal in one after the next (see PACK_DEAL_STAGGER), each taking
    PACK_DEAL_SECONDS to flip face-up. Before its turn an option is 0, so the
    cell draws as an empty socket; once it has landed it is 1 and the cell draws
    exactly as it always did. The clock is the GAME's (``pack_anim``, counted up
    by Game.update), so a screen that is merely redrawn does not restart it.
    """
    elapsed = (float(getattr(game, "pack_anim", 1e9))
               - PACK_FADE_SECONDS - index * PACK_DEAL_STAGGER)
    if elapsed <= 0.0:
        return 0.0
    if elapsed >= PACK_DEAL_SECONDS:
        return 1.0
    return elapsed / PACK_DEAL_SECONDS


ROLL_SIGN_MARGIN = 5


def _roll_sign_run_color(signs):
    """Green for a rolled-up magnitude, red for a rolled-down one."""
    return GREEN if signs.startswith("+") else RED


def draw_option_roll_signs(game, item, rect, surface=None, lift=0):
    """Paint an option's rolled-magnitude signs in its top-right corner.

    The marks sit on loaded options in the packs and the shop counter: green
    "+" signs for an above-average roll, red "-" signs below it, with the run
    growing as the roll moves further from the average (see
    components.item_roll_signs). Returns the rect drawn, or None without a
    roll to show.
    """
    signs = item_roll_signs(item)
    if not signs:
        return None
    target = game.screen if surface is None else surface
    label = font("tiny").render(signs, True, _roll_sign_run_color(signs))
    box = pygame.Rect(rect.right - ROLL_SIGN_MARGIN - label.get_width(),
                      rect.top + ROLL_SIGN_MARGIN + lift,
                      label.get_width(), label.get_height())
    target.blit(label, box.topleft)
    return box


def _draw_pack_option_cell(game, option, rect, mouse):
    """One option of the open pack, drawn onto a surface of its own cell.

    Drawn onto its own surface so the deal-in can FLIP it (see
    draw_pack_overlay): the cell is built at full size and then scaled, which is
    what a card turning face-up is. The cell shows only the option's icon and
    its name; the details live in the hover info box.

    ``rect`` is the cell's place on the SCREEN (the pointer is tested against
    it); the surface drawn is the size of that rect. The option is a BUTTON like
    any other (user request: "spread the button hover/press code to pack options,
    collection entries, and every button in the start menu"): its fill brightens
    under the pointer and darkens while a click is held on it, and the card's
    art and name ride a pixel up or down with the state.
    """
    cell = pygame.Surface(rect.size, pygame.SRCALPHA)
    box = pygame.Rect(0, 0, rect.width, rect.height)
    hovered, pressed = button_state(rect, mouse)
    fill, border = (46, 46, 54), (90, 90, 100)
    if pressed:
        fill, border = (34, 34, 42), (210, 210, 220)
    elif hovered:
        fill, border = (60, 60, 72), WHITE
    lift = button_lift(hovered, pressed)
    pygame.draw.rect(cell, fill, box, border_radius=6)
    pygame.draw.rect(cell, border, box, 2, border_radius=6)
    inner = pygame.Rect(46, 10 + lift, GRID_SIZE, GRID_SIZE)
    draw_shop_item(cell, option, inner)
    # The option's name, wrapped into the cell's two lines under its art.
    lines = game._wrap_text(game._item_name(option), font("tiny"),
                            box.width - 10)[:2]
    y = 58 + lift
    for line in lines:
        text = font("tiny").render(line, True, (235, 235, 235))
        cell.blit(text, text.get_rect(midtop=(box.centerx, y)))
        y += text.get_height() + 1
    draw_option_roll_signs(game, option, box, surface=cell, lift=lift)
    return cell


def draw_pack_overlay(game):
    """Draw the open pack: its options, its rule and its SKIP button.

    The overlay is what the player is choosing from, so it goes over the whole
    play screen (a dimmed backdrop included) and holds the clicks until the
    pack's picks are made (see Game._click_pack). The header says what the pack
    is and how many picks are left, each cell carries the option's own art with
    its name under it, and an option that cannot be taken right now (a full
    inventory, say) is drawn dimmed with a refusal note instead of being hidden,
    so the choice the player pays for is always the choice they see.

    User request: "add hover/press on bar buttons and pack opening animations."
    The pack DEALS IN as it opens: the backdrop fades up and the options flip
    face-up one after another (see pack_option_progress) — a pure animation on
    top of the same cells, so once they have landed the overlay is pixel for
    pixel what it always was.
    """
    pack = game.open_pack
    if pack is None:
        return
    backdrop = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
    backdrop.fill((0, 0, 0, int(150 * pack_fade(game))))
    game.screen.blit(backdrop, (0, 0))
    panel = pack_panel_rect(game)
    pygame.draw.rect(game.screen, (28, 28, 34), panel, border_radius=10)
    pygame.draw.rect(game.screen, pack_color(pack.pack_type), panel, 3,
                     border_radius=10)
    title = font("small").render(game._item_name(pack), True,
                                 pack_color(pack.pack_type))
    game.screen.blit(title, title.get_rect(midtop=(panel.centerx, panel.y + 8)))
    # The SHAPE pop-up (see Game._open_shape_pick) is one shape and one block,
    # so it states its rule alone rather than a count of picks left to keep.
    rule = pack_rule_text(game, pack)
    if getattr(pack, "pack_type", None) != SHAPE_PICK_PACK:
        rule = f"{rule} — {pack.remaining} left to keep"
    rule_surf = font("tiny").render(rule, True, (215, 215, 215))
    game.screen.blit(rule_surf,
                     rule_surf.get_rect(midtop=(panel.centerx, panel.y + 26)))
    mouse = pygame.mouse.get_pos()
    for index, (option, rect) in enumerate(zip(pack.options,
                                               pack_option_rects(game))):
        progress = pack_option_progress(game, index)
        if progress <= 0.0:
            # Not dealt yet: the socket it will land in, so the row still reads
            # as cards to come rather than an empty panel.
            pygame.draw.rect(game.screen, (34, 34, 40), rect, border_radius=6)
            pygame.draw.rect(game.screen, (70, 70, 80), rect, 2, border_radius=6)
            continue
        cell = _draw_pack_option_cell(game, option, rect, mouse)
        if progress >= 1.0:
            game.screen.blit(cell, rect.topleft)
            continue
        # Mid-deal: the card turns face-up — its width grows out from the
        # middle — while it rises the last few pixels into place.
        ease = 1.0 - (1.0 - progress) ** 3
        width = max(3, int(rect.width * ease))
        scaled = pygame.transform.smoothscale(cell, (width, rect.height))
        lift = int((1.0 - ease) * PACK_DEAL_RISE)
        game.screen.blit(scaled, scaled.get_rect(
            center=(rect.centerx, rect.centery + lift)))
    for name, rect in pack_footer_rects(game).items():
        hovered, pressed = button_state(rect)
        fill = ((62, 62, 72) if pressed else
                ((96, 96, 108) if hovered else (70, 70, 80)))
        pygame.draw.rect(game.screen, fill, rect, border_radius=6)
        pygame.draw.rect(game.screen, WHITE, rect, 2, border_radius=6)
        label = font("tiny").render(pack_button_label(game, name), True,
                                    (255, 255, 255))
        lift = (BUTTON_PRESS_DROP if pressed
                else (-BUTTON_HOVER_LIFT if hovered else 0))
        # A pack's reroll is charged the ORDINARY price (see Game.refresh_cost:
        # only the counter carries a rolled one), so its button has no deviation
        # to show.
        game.screen.blit(label, label.get_rect(
            center=(rect.centerx, rect.centery + lift)))


# The SHOP structure's counter (see Game.open_shop): a panel over the play
# screen with one cell per offer, a REROLL button and a CLOSE button, exactly as
# the game's shelf was laid out before the levels took the structures over.
SHOP_OVERLAY_CELL = 132
SHOP_OVERLAY_GAP = 12
SHOP_OVERLAY_HEADER = 44
SHOP_OVERLAY_FOOTER = 52
# The footer buttons are tall enough for a label AND the price deviation under
# it (two tiny lines with a pixel of padding above and between), so a rolled
# price never spills out of its own button.
SHOP_OVERLAY_BUTTON_HEIGHT = 34


def shop_panel_rect(game):
    """The panel the SHOP structure's offers are drawn in.

    The rows are worked out from the offers that were actually DEALT rather than
    from SHOP_STRUCTURE_OFFERS, because a Shopkeeper run deals more than a fresh
    counter holds (see Game._deal_shop_offers) and the panel has to grow with
    them.
    """
    cols = max(1, int(SHOP_OVERLAY_COLS))
    count = len(game.shop_offers) if game.shop_open and game.shop_offers else SHOP_STRUCTURE_OFFERS
    rows = (count + cols - 1) // cols
    width = cols * SHOP_OVERLAY_CELL + (cols - 1) * SHOP_OVERLAY_GAP + 40
    height = (rows * SHOP_OVERLAY_CELL + (rows - 1) * SHOP_OVERLAY_GAP
              + SHOP_OVERLAY_HEADER + SHOP_OVERLAY_FOOTER)
    return pygame.Rect((SCREEN_WIDTH - width) // 2,
                       (SCREEN_HEIGHT - height) // 2, width, height)


def shop_offer_rects(game):
    """One rect per offer of the counter, in the order they were dealt.

    Index i of this list is index i of ``game.shop_offers``, so a click maps
    straight back to the offer it landed on (see Game.shop_offer_at).
    """
    if not game.shop_open:
        return []
    panel = shop_panel_rect(game)
    cols = max(1, int(SHOP_OVERLAY_COLS))
    rects = []
    for index in range(len(game.shop_offers)):
        col = index % cols
        row = index // cols
        rects.append(pygame.Rect(
            panel.x + 20 + col * (SHOP_OVERLAY_CELL + SHOP_OVERLAY_GAP),
            panel.y + SHOP_OVERLAY_HEADER + row * (SHOP_OVERLAY_CELL
                                                  + SHOP_OVERLAY_GAP),
            SHOP_OVERLAY_CELL, SHOP_OVERLAY_CELL))
    return rects


def shop_footer_rects(game):
    """The counter's footer buttons, keyed by what they do.

    ``close`` shuts the counter, ``reroll`` deals its offers again for the cash
    (or a banked free reroll), and ``reroll_card`` does the same for free by
    spending a Reroll card the player has in hand (user request: "make the item
    'reroll' also able to be used to refresh the shop and packs for free, but
    destroy the item"). The card button only exists while the player HAS one to
    spend, and the row is centred, so it never offers a button that cannot do
    anything.
    """
    panel = shop_panel_rect(game)
    names = ["close", "reroll"]
    if game.can_reroll_with_card():
        names.insert(1, "reroll_card")
    width, gap = 170, 8
    total = len(names) * width + (len(names) - 1) * gap
    left = panel.centerx - total // 2
    top = panel.bottom - SHOP_OVERLAY_FOOTER + 10
    return {name: pygame.Rect(left + index * (width + gap), top, width,
                              SHOP_OVERLAY_BUTTON_HEIGHT)
            for index, name in enumerate(names)}


def shop_reroll_rect(game):
    """The counter's paid REROLL button."""
    return shop_footer_rects(game)["reroll"]


def shop_reroll_card_rect(game):
    """The counter's spend-a-Reroll-card button, or None without one in hand."""
    return shop_footer_rects(game).get("reroll_card")


def shop_button_label(game, name):
    """The words on one of the counter's footer buttons."""
    if name == "close":
        return "CLOSE (ESC)"
    if name == "reroll_card":
        return "REROLL (CARD)"
    return game.reroll_price_label()


def shop_close_rect(game):
    """The counter's CLOSE button."""
    return shop_footer_rects(game)["close"]


def draw_shop_overlay(game):
    """Draw the SHOP structure's counter: ten offers, its cash and its buttons.

    The overlay is what the player walked up to, so it goes over the whole play
    screen (a dimmed backdrop included) and holds the clicks until it is closed
    (see Game._click_shop_overlay). Each cell carries the offer's own art, its
    name and its price, drawn exactly as the shelf drew it — the counter IS the
    shop the game had before its levels took the structures over (user request),
    and an offer the player cannot afford is priced in red rather than hidden.
    """
    if not game.shop_open:
        return
    backdrop = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
    backdrop.fill((0, 0, 0, 150))
    game.screen.blit(backdrop, (0, 0))
    panel = shop_panel_rect(game)
    pygame.draw.rect(game.screen, (28, 28, 34), panel, border_radius=10)
    pygame.draw.rect(game.screen, (168, 120, 84), panel, 3, border_radius=10)
    title = font("small").render("SHOP", True, (235, 205, 150))
    game.screen.blit(title, title.get_rect(midtop=(panel.centerx, panel.y + 8)))
    rule = (f"Click an offer to buy it  •  you hold ${game.cash}")
    rule_surf = font("tiny").render(rule, True, (215, 215, 215))
    game.screen.blit(rule_surf,
                     rule_surf.get_rect(midtop=(panel.centerx, panel.y + 28)))
    mouse = pygame.mouse.get_pos()
    for offer, rect in zip(game.shop_offers, shop_offer_rects(game)):
        hovered = rect.collidepoint(mouse)
        price = game._buy_price(offer)
        affordable = game.cash >= price
        pygame.draw.rect(game.screen, (46, 46, 54), rect, border_radius=6)
        pygame.draw.rect(game.screen, WHITE if hovered else (90, 90, 100),
                         rect, 2, border_radius=6)
        inner = pygame.Rect(rect.x + 46, rect.y + 10, GRID_SIZE, GRID_SIZE)
        draw_shop_item(game.screen, offer, inner)
        draw_option_roll_signs(game, offer, rect)
        lines = game._wrap_text(game._item_name(offer), font("tiny"),
                                rect.width - 10)[:2]
        y = rect.y + 58
        for line in lines:
            text = font("tiny").render(line, True, (235, 235, 235))
            game.screen.blit(text, text.get_rect(midtop=(rect.centerx, y)))
            y += text.get_height() + 1
        tag = font("tiny").render(
            f"${price}" if affordable else f"need ${price}", True,
            YELLOW if affordable else RED)
        tag_rect = tag.get_rect(midtop=(rect.centerx, y + 1))
        game.screen.blit(tag, tag_rect)
        # How this offer's price rolled against the catalogue's sits directly
        # UNDER the price (user request: "Display the increase/decrease of the
        # cost of an item or reroll below the item/reroll's original cost ... red
        # if it increases, green if it is lower than normal").
        deviation = game.offer_price_deviation(offer)
        if deviation:
            token = font("tiny").render(deviation, True,
                                        _price_deviation_color(deviation))
            game.screen.blit(token, token.get_rect(midtop=(rect.centerx,
                                                           tag_rect.bottom)))
    for name, rect in shop_footer_rects(game).items():
        hovered = rect.collidepoint(mouse)
        pygame.draw.rect(game.screen,
                         (70, 70, 80) if not hovered else (96, 96, 108),
                         rect, border_radius=6)
        pygame.draw.rect(game.screen, WHITE, rect, 2, border_radius=6)
        label = font("tiny").render(shop_button_label(game, name), True, WHITE)
        # THIS shop's reroll was priced when it opened (see Game.open_shop), so
        # the button says what it costs and, under it, how that sits against the
        # ordinary price — red dearer, green cheaper (user request: "Display the
        # increase/decrease of the cost of an item or reroll below the
        # item/reroll's original cost ... red if it increases, green if it is
        # lower than normal"). Without a difference the label stays centred.
        # A banked free reroll means the button costs nothing, so there is no
        # price for a deviation to sit under.
        deviation = (game.shop_reroll_deviation()
                     if name == "reroll" and game.free_rerolls <= 0 else "")
        if not deviation:
            game.screen.blit(label, label.get_rect(center=rect.center))
            continue
        game.screen.blit(label, label.get_rect(midtop=(rect.centerx, rect.y + 1)))
        token = font("tiny").render(deviation, True,
                                    _price_deviation_color(deviation))
        game.screen.blit(token, token.get_rect(midtop=(rect.centerx,
                                                       rect.y + 17)))


# ---------------------------------------------------------------------------
def _draw_condition_mini(screen, shape, effect, center, size):
    """Draw a miniature image of a shape or effect, centered at ``center``.

    The shape is drawn as its black silhouette (the plain-block look) and the
    effect as its black icon — both read clearly on the light condition-tile
    and card faces that used to carry a letter glyph.
    """
    block = Block(0, 0,
                  shape=(Shape.RECT if effect is not None else shape),
                  effect=(effect if effect is not None else Effect.NONE),
                  scorer=Scorer.NONE,
                  origin=(0, 0))
    if isinstance(screen, scaled_canvas.ScaledCanvas):
        # Drawn at the zoom's resolution: the 40px icon space is mapped onto the
        # world pixels the miniature is shown at (the layer copes with a zoom so
        # close the shown size would be enormous — see ScaledCanvas.layer).
        art, _sized = screen.layer((size, size))
        layer = scaled_canvas.ScaledCanvas(art, art.get_width() / GRID_SIZE)
        if effect is not None:
            _draw_block_effect_icon(block, layer, color=BLACK)
        else:
            _draw_block_shape(block, layer, outline=BLACK, fill=BLACK)
        screen.blit_layer_centered(art, (size, size), center)
        return
    art = pygame.Surface((GRID_SIZE, GRID_SIZE), pygame.SRCALPHA)
    if effect is not None:
        _draw_block_effect_icon(block, art, color=BLACK)
    else:
        _draw_block_shape(block, art, outline=BLACK, fill=BLACK)
    scaled = pygame.transform.smoothscale(art, (size, size))
    screen.blit(scaled, scaled.get_rect(center=center))


# ---------------------------------------------------------------------------
# Name-based icon art for the named conditions and the indivisible whole cards.
# Each icon is a small 40x40 black-on-transparent drawing that illustrates the
# item's NAME in the same hand-drawn style as the effect icons — a pillar for
# the Pillar condition, a paper plane for the Plane condition, a top hat for
# Showman, and so on — replacing the old single-letter glyph. The art is built
# once per item, cached, and scaled to the target size when drawn.
# ---------------------------------------------------------------------------
_ICON_ART_CACHE = {}
_ICON_INK = (0, 0, 0, 255)


def _icon_art_drawers(art, ink=_ICON_INK):
    """Small helpers that draw thick marks onto a 40x40 icon ``art``.

    ``ink`` defaults to the black used by the condition and whole-card icons;
    the action icons pass WHITE because an action's face is a saturated colour
    that black would sink into (the action tiles already draw white text and a
    white border).
    """
    def circle(x, y, rad, width=0):
        pygame.draw.circle(art, ink, (x, y), rad, width)

    def rect(x, y, w, h):
        pygame.draw.rect(art, ink, (x, y, w, h))

    def outline(x, y, w, h, width=3):
        pygame.draw.rect(art, ink, (x, y, w, h), width)

    def line(x1, y1, x2, y2, width=2):
        pygame.draw.line(art, ink, (x1, y1), (x2, y2), width)

    def polygon(points):
        pygame.draw.polygon(art, ink, points)

    def arc(x, y, w, h, start, end, width=3):
        """An elliptical arc, angles in degrees (pygame's own convention)."""
        pygame.draw.arc(art, ink, (x, y, w, h), math.radians(start),
                        math.radians(end), width)
    return circle, rect, outline, line, polygon, arc


def _art_canvas(scale=1.0):
    """The surface an icon-art builder draws on.

    At scale 1 it is the plain 40x40 art surface the icon has always been (see
    _ICON_ART_CACHE). At a larger scale it is a scaled_canvas.ScaledCanvas over
    a bigger surface: the very same drawing code then rasterises the icon at
    that resolution with vector-sharp shapes, which is how a zoomed-in board
    draws its icons instead of enlarging the 40px art (see _icon_art_at).
    """
    size = max(1, round(GRID_SIZE * scale))
    surface = pygame.Surface((size, size), pygame.SRCALPHA)
    if size == GRID_SIZE:
        return surface
    return scaled_canvas.ScaledCanvas(surface, scale)


def _art_result(art):
    """The finished picture of an art builder's canvas (see _art_canvas)."""
    return art.target if isinstance(art, scaled_canvas.ScaledCanvas) else art


# ---------------------------------------------------------------------------
# PARKED HISTORY: the name-based icon art for the fourteen named conditions,
# kept verbatim in the codebase's parked-code style. The fourteen named CARDS
# wear these very drawings now — they are LIVE in _build_whole_card_art above,
# which is the copy to edit (each branch there is keyed on the card id instead
# of the condition id); this string is the condition-era original.
# ---------------------------------------------------------------------------
_COMMENTED_OUT_NAMED_CONDITION_ART = r'''
def _build_named_condition_art(condition):
    """Draw the name-based icon art for a NAMED condition (a fresh surface)."""
    art = pygame.Surface((GRID_SIZE, GRID_SIZE), pygame.SRCALPHA)
    c, r, rr, l, p, _arc = _icon_art_drawers(art)
    if condition == Condition.START:          # Joker -> a jester's hat
        p([(20, 3), (14, 19), (26, 19)])
        p([(6, 10), (10, 19), (17, 19)])
        p([(34, 10), (30, 19), (23, 19)])
        r(5, 19, 30, 4)
        c(8, 25, 3)
        c(32, 25, 3)
    elif condition == Condition.DISTANCE:     # Explorer -> a compass rose
        p([(20, 4), (15, 19), (25, 19)])
        p([(20, 36), (15, 21), (25, 21)])
        p([(36, 20), (21, 15), (21, 25)])
        p([(4, 20), (19, 15), (19, 25)])
        c(20, 20, 2)
    elif condition == Condition.BLACK_HOLE:   # Astronaut -> a suited astronaut figure
        c(20, 9, 5)                     # helmet (filled)
        r(14, 13, 12, 9)                # torso
        l(14, 15, 10, 21, 3)            # arm (left)
        l(26, 15, 30, 21, 3)            # arm (right)
        r(16, 22, 3, 7)                 # leg (left)
        r(21, 22, 3, 7)                 # leg (right)
        l(20, 4, 20, 1, 2)              # antenna
    elif condition == Condition.AIR_TIME:     # Plane -> a paper plane
        p([(36, 10), (6, 27), (21, 33)])
        p([(36, 10), (21, 33), (11, 25)])
    elif condition == Condition.FULLEST_COLUMN:  # Pillar -> a fluted column
        r(10, 4, 20, 3)                 # abacus
        p([(13, 7), (27, 7), (29, 13), (11, 13)])  # capital (flares down)
        l(15, 13, 15, 26, 2)            # shaft flute
        l(20, 13, 20, 26, 2)            # shaft flute
        l(25, 13, 25, 26, 2)            # shaft flute
        p([(11, 26), (29, 26), (31, 30), (9, 30)])  # base (flares down)
        r(8, 30, 24, 4)                 # plinth
    elif condition == Condition.CASH_HELD:    # Banker -> a coin
        c(20, 20, 13, 4)                # raised edge
        c(20, 20, 9, 2)                 # inner rim
    elif condition == Condition.FRAGILE_BREAKS:  # Wrecking Ball -> a ball smashing a wall
        r(30, 6, 6, 28)                 # the wall being broken
        l(32, 12, 34, 16, 2)            # cracks in the wall
        l(34, 16, 31, 21, 2)
        l(31, 21, 33, 25, 2)
        l(15, 4, 20, 11, 2)             # chain from a crane
        c(20, 20, 9)                    # the heavy ball
        l(4, 14, 10, 16, 2)             # motion lines behind the swing
        l(3, 22, 9, 23, 2)
    elif condition == Condition.SLIPPERY:     # Skater -> a skateboard
        pygame.draw.rect(art, _ICON_INK, (6, 14, 28, 6), border_radius=3)  # deck
        c(13, 26, 3)                     # wheel (back)
        c(29, 26, 3)                     # wheel (front)
        l(20, 20, 20, 23, 2)             # truck between the wheels
    elif condition == Condition.RANDOM:       # Glitch -> corrupted scan bars
        r(6, 8, 27, 5)                  # long bar
        r(5, 17, 12, 5)                 # middle row is split by a gap
        r(23, 17, 10, 5)
        r(13, 26, 22, 5)                # lower bar
    elif condition == Condition.FEW_BLOCKS:   # Ripped Card -> a card torn in two
        # Two separated card halves whose facing edges are jagged tears.
        p([(7, 9), (18, 9), (18, 22), (16, 28), (14, 22), (12, 28),
           (10, 23), (8, 28), (7, 24), (7, 9)])
        p([(23, 9), (33, 9), (33, 24), (31, 28), (30, 23), (28, 28),
           (26, 22), (24, 28), (23, 22), (23, 9)])
    elif condition == Condition.ISLAND:       # Island -> a palm on a lone island
        # The island is a mound sitting on the waterline, with a palm on it and
        # open water on both sides — one small group of land, which is exactly
        # what the card counts on the board. The palm's fronds are thin lines
        # rather than shapes: drawn as filled polygons they merge with the
        # trunk into one blob at icon size, while four strokes radiating from
        # the crown read as a palm tree.
        p([(6, 30), (12, 24), (28, 24), (34, 30)])   # the mound
        r(6, 29, 28, 3)                 # its flat top
        l(4, 36, 15, 36, 2)             # water (left)
        l(25, 36, 36, 36, 2)            # water (right)
        l(20, 29, 20, 11, 3)            # the palm's trunk
        l(20, 12, 9, 6, 3)              # frond (up-left)
        l(20, 12, 31, 6, 3)             # frond (up-right)
        l(20, 13, 13, 18, 3)            # frond (low-left)
        l(20, 13, 27, 18, 3)            # frond (low-right)
    elif condition == Condition.COZY:         # Cozy -> a small warm house
        p([(7, 20), (20, 9), (33, 20)])
        r(12, 20, 16, 14)
        r(24, 11, 5, 9)
        c(26, 8, 2)
        c(30, 5, 2)
    elif condition == Condition.PAINTING:     # Painting -> a canvas on an easel
        rr(8, 6, 24, 19, 3)             # canvas
        p([(13, 22), (20, 12), (27, 22)])   # a painted landscape on it
        c(25, 11, 2)                    # a painted sun
        l(20, 25, 13, 37, 3)            # easel leg (left)
        l(20, 25, 27, 37, 3)            # easel leg (right)
        l(20, 25, 20, 33, 2)            # easel leg (centre)
    elif condition == Condition.SYNTHESIZER:  # Synthesizer -> a waveform over a keyboard
        l(5, 13, 11, 6, 2)              # the waveform it generates
        l(11, 6, 17, 16, 2)
        l(17, 16, 23, 6, 2)
        l(23, 6, 29, 16, 2)
        l(29, 16, 35, 9, 2)
        rr(5, 21, 30, 13, 2)            # the keyboard body
        r(12, 21, 3, 8)                 # black keys
        r(20, 21, 3, 8)
        r(28, 21, 3, 8)
    return art
'''
# --- end of the commented-out named-condition art ----------------------------


def _build_action_art(action, scale=1.0):
    """Draw the icon art for an action (a fresh, white-ink surface).

    Action faces are saturated colours, so these icons are drawn in WHITE like
    the tile's own text and border; every other icon in the game is black on a
    lighter face. Each action gets a picture of what it does rather than a
    letter.
    """
    art = _art_canvas(scale)
    # The line drawer is used by the eyelashes and the knuckle cuts below.
    c, r, rr, l, p, arc = _icon_art_drawers(art, WHITE)

    # Punching a fully transparent mark CUTS a hole in what has been drawn, so
    # an icon can be a solid silhouette with holes (a skull's sockets, a
    # ghost's eyes). draw writes the colour straight through, alpha included.
    def punch_circle(x, y, rad):
        pygame.draw.circle(art, (0, 0, 0, 0), (x, y), rad)

    def punch_rect(x, y, w, h):
        pygame.draw.rect(art, (0, 0, 0, 0), (x, y, w, h))

    def punch_polygon(points):
        pygame.draw.polygon(art, (0, 0, 0, 0), points)

    if action == Action.DEATH:                # a skull
        c(20, 15, 10)                   # cranium (solid)
        r(14, 22, 12, 9)                # jaw
        punch_circle(16, 14, 4)         # eye sockets
        punch_circle(24, 14, 4)
        punch_polygon([(20, 18), (18, 23), (22, 23)])   # nose
        punch_rect(17, 26, 2, 5)        # tooth gaps
        punch_rect(21, 26, 2, 5)
    elif action == Action.RECOGNITION:        # two sheets: a duplicate
        rr(6, 7, 16, 20, 3)             # the original
        rr(18, 13, 16, 20, 3)           # its copy, offset
    elif action == Action.DEJA_VU:            # an arrow looping back on itself
        arc(8, 8, 24, 24, -60, 250, 4)  # the loop (an almost-closed ring)
        p([(28, 3), (36, 10), (26, 13)])    # arrowhead at the open end
    elif action == Action.ANOINTMENT:         # sparkles (a blessing)
        p([(18, 5), (22, 18), (35, 22), (22, 26), (18, 39), (14, 26),
           (1, 22), (14, 18)])          # the big four-point sparkle
        p([(31, 26), (33, 31), (38, 33), (33, 35), (31, 40), (29, 35),
           (24, 33), (29, 31)])         # a smaller one beside it
    elif action == Action.STRENGTH:           # a barbell
        r(16, 17, 8, 6)                 # the bar's middle
        r(8, 12, 7, 16)                 # weight plate (left)
        r(25, 12, 7, 16)                # weight plate (right)
        r(4, 16, 4, 8)                  # outer collar (left)
        r(32, 16, 4, 8)                 # outer collar (right)
    elif action == Action.SPIRIT:             # a ghost
        p([(20, 4), (29, 11), (30, 20), (30, 33), (26, 27), (22, 33),
           (18, 27), (14, 33), (10, 27), (10, 20), (11, 11)])
        punch_circle(16, 17, 3)         # eyes, cut out of the body
        punch_circle(24, 17, 3)
    elif action == Action.CLEANSWEEP:         # a broom sweeping cards away
        p([(30, 2), (34, 6), (22, 21), (18, 18)])   # the handle
        p([(22, 21), (13, 31), (29, 32)])           # the broom head
        r(12, 31, 18, 3)                # its flat edge
        for i in range(5):              # ...and its bristles
            r(13 + i * 4, 34, 2, 5)
        rr(3, 5, 9, 12, 2)              # a card being swept away
        rr(2, 21, 9, 12, 2)             # ...and another
    elif action == Action.EXPANSION:          # board squares, with one being added
        r(4, 4, 14, 14)                 # the squares the player has
        r(4, 21, 14, 14)
        r(21, 4, 14, 14)
        r(26, 20, 5, 19)                # a plus in the empty quadrant: the
        r(19, 27, 19, 5)                # square about to open up
    elif action == Action.BRAINSTORM:         # a lightbulb thinking
        c(20, 18, 9)                    # the bulb
        r(16, 26, 9, 4)                 # its neck
        r(17, 31, 7, 3)                 # the screw base
        r(18, 2, 4, 5)                  # rays all round it
        r(18, 36, 4, 3)
        r(2, 16, 6, 4)
        r(32, 16, 6, 4)
    elif action == Action.MASS_PRODUCTION:    # boxes rolling off a conveyor
        r(2, 26, 36, 6)                 # the belt
        c(9, 35, 3)                     # its rollers
        c(20, 35, 3)
        c(31, 35, 3)
        r(6, 12, 12, 12)                # a box
        r(22, 12, 12, 12)               # ...and another, and another
        r(1, 3, 9, 3)                   # an arrow driving the line on
        p([(10, 0), (10, 9), (17, 4.5)])
    elif action == Action.GRACE:              # a pass: this one is on the house
        p([(11, 22), (19, 30), (33, 10), (28, 7), (18, 23), (14, 18)])
    elif action == Action.INACTION:           # an empty slot: a hollow frame
        # The action does nothing, so the icon is the nothing it does: the
        # outline of a cell drawn in dashes, with the middle left empty.
        for x in (4, 15, 26):           # the top and bottom edges, dashed
            r(x, 5, 9, 3)
            r(x, 32, 9, 3)
        for y in (14, 25):              # the side edges, dashed
            r(5, y, 3, 9)
            r(32, y, 3, 9)
    elif action == Action.LANTERN:            # a lantern, lit
        # A hanging lamp: the ring, the cap, the glass body drawn as an OUTLINE
        # (so the flame shows through it) and the base. The card draws items out
        # of the dark, so the flame is the point of the picture.
        c(20, 4, 3, 2)                  # the hanging ring
        r(13, 7, 14, 3)                 # cap
        rr(10, 11, 20, 20, 3)           # the glass body
        r(8, 32, 24, 4)                 # base
        p([(20, 15), (24, 21), (20, 27), (16, 21)])   # the flame
    elif action == Action.FORESIGHT:          # an eye, looking ahead
        # A pointed almond (two crescents meeting at the corners), an iris that
        # touches both lids, and three lashes. Rounded arcs read as a ring or a
        # flying saucer on the 4x sheet; the POINTS are what make it an eye.
        p([(2, 20), (11, 10), (20, 7), (29, 10), (38, 20),
           (29, 13), (20, 11), (11, 13)])          # the upper lid
        p([(2, 20), (11, 30), (20, 33), (29, 30), (38, 20),
           (29, 27), (20, 29), (11, 27)])          # the lower lid
        c(20, 20, 5)                    # the iris
        l(9, 9, 6, 3, 2)                # lashes
        l(20, 4, 20, 1, 2)
        l(31, 9, 34, 3, 2)
    elif action == Action.EYEBALL:            # a whole eyeball, ball and all
        # The Eyeball draws a card out of the deck, so the picture is the organ
        # itself rather than Foresight's flat almond: a filled ball with the
        # iris and pupil CUT out of it, and three veins running back from it,
        # which is what tells the two eyes apart at tile size.
        c(20, 20, 14)                   # the ball
        punch_circle(20, 20, 8)         # the iris...
        c(20, 20, 4)                    # ...its rim, drawn back in...
        punch_circle(20, 20, 2)         # ...and the pupil, a hole
        l(2, 6, 8, 12, 2)               # veins trailing off the ball
        l(38, 6, 32, 12, 2)
        l(2, 32, 8, 27, 2)
    elif action == Action.DEEP_POCKETS:       # a coat with full pockets
        # A coat: shoulders, two lapels and a pocket on each side bulging with
        # what is inside, plus a coin spilling out of one — the card buys a pack
        # by giving up a structure.
        p([(12, 6), (28, 6), (36, 36), (4, 36)])    # the coat's body
        l(20, 6, 20, 36, 2)             # its front opening
        r(6, 22, 10, 11)                # pocket (left)...
        c(11, 24, 3)                    # ...with something in it
        r(24, 22, 10, 11)               # pocket (right)...
        c(29, 24, 3)
        c(20, 15, 3)                    # a button
    elif action == Action.NASTY_COCKTAIL:     # a cocktail glass, something in it
        # A martini glass with a dubious drink in it and two things sticking
        # out: the card's strength is the modifiers riding on it, so it is
        # drawn as a drink with extras in it.
        p([(6, 8), (34, 8), (20, 24)])  # the bowl
        l(20, 24, 20, 33, 3)            # the stem
        l(12, 34, 28, 34, 3)            # the foot
        l(20, 12, 12, 3, 2)             # a straw, at an angle
        c(15, 6, 2)                     # an olive on the rim
        punch_circle(20, 14, 2)         # a bubble in the drink
    elif action == Action.REROLL:             # a die, ready to be rolled again
        # The card turns a structure into a random other one, so the picture is
        # the thing that decides it: a solid die with its pips cut out, which
        # no other action wears (Deja Vu's loop is an arrow, not a die).
        r(4, 4, 32, 32)                 # the die itself
        punch_circle(13, 13, 3)         # its pips, cut out of it
        punch_circle(27, 13, 3)
        punch_circle(20, 20, 3)
        punch_circle(13, 27, 3)
        punch_circle(27, 27, 3)
    elif action == Action.DYNAMITE:           # a bound bundle of sticks, lit
        # Dynamite opens the board itself, so its icon is the charge: three
        # sticks bound together, with a fuse curling off the middle one and a
        # spark at its end.
        rr(6, 15, 7, 21, 2)             # left stick
        rr(16, 13, 8, 23, 2)            # middle stick (the fuse is lit on it)
        rr(27, 15, 7, 21, 2)            # right stick
        r(6, 21, 28, 3)                 # the band binding the bundle
        l(20, 13, 25, 6, 2)             # the fuse...
        l(25, 6, 31, 4, 2)
        p([(33, 0), (34, 3), (37, 4), (34, 5), (33, 8),
           (32, 5), (29, 4), (32, 3)])  # ...and the spark at its end
    elif action == Action.HORSESHOE:          # a horseshoe, for luck
        # The card is a redraw, and what it redraws is a hand: a horseshoe,
        # open at the bottom, with its nail holes cut out and a calk on each
        # foot. The arch is the top half of a ring, so the shoe curves rather
        # than sitting square like the Expansion icon's grid.
        arc(6, 4, 28, 28, 0, 180, 7)    # the arch over the top
        r(6, 16, 7, 17)                 # leg (left)
        r(27, 16, 7, 17)                # leg (right)
        r(3, 32, 13, 4)                 # the calks the legs stand on
        r(24, 32, 13, 4)
        punch_circle(20, 8, 2)          # nail holes, cut out of the iron
        punch_circle(9, 26, 2)
        punch_circle(31, 26, 2)
    elif action == Action.RECYCLING:          # three arrows chasing each other
        # Recycling turns one item into a draw, so the picture is the mark for
        # it: a triangle of three arrows, each chasing the next, with the
        # corners left open so the arrowheads read at tile size. Deja Vu's loop
        # is a single round arrow and Foresight's an eye, so the triangle is
        # what tells this one apart.
        def arrow(x1, y1, x2, y2):
            """A shaft ending in a head that points the way it travels."""
            l(x1, y1, x2, y2, 3)
            dx, dy = x2 - x1, y2 - y1
            length = math.hypot(dx, dy) or 1.0
            ux, uy = dx / length, dy / length
            tip = (x2 + ux * 6, y2 + uy * 6)
            back = (x2 - ux * 1, y2 - uy * 1)
            p([tip, (back[0] - uy * 4.5, back[1] + ux * 4.5),
               (back[0] + uy * 4.5, back[1] - ux * 4.5)])

        arrow(18, 9, 28.5, 25.5)        # top side, running down to the right
        arrow(29, 29.5, 11.5, 29.5)     # bottom side, running left
        arrow(11, 25.5, 19, 8.5)        # left side, running back up
    elif action == Action.STORMCLOUD:         # a cloud with a lightning bolt
        # The card does a tool's four jobs and then wrecks something, so the
        # picture is the weather: a bank of cloud with a bolt out of it, cut
        # clear of the cloud so the two shapes read apart even in one colour.
        c(13, 15, 8)                    # the cloud's puff (left)
        c(24, 12, 9)                    # ...its tall middle...
        c(32, 17, 6)                    # ...and a smaller one (right)
        r(8, 16, 26, 7)                 # the flat underside
        punch_rect(0, 23, GRID_SIZE, 2)  # the gap the bolt starts in
        p([(25, 22), (14, 33), (20, 33), (16, 39),
           (29, 27), (22, 27), (28, 22)])   # the bolt
    elif action == Action.FLOOR_PLANS:        # a plan of rooms, seen from above
        # The card deals the blocks a run is BUILT from, so the picture is the
        # drawing those blocks make: an outer wall, two partitions dividing it
        # into rooms, and a doorway punched out of one of them.
        l(7, 6, 33, 6, 3)               # the outer wall: top...
        l(33, 6, 33, 34, 3)             # ...right...
        l(33, 34, 7, 34, 3)             # ...bottom...
        l(7, 34, 7, 6, 3)               # ...and left
        l(7, 20, 23, 20, 3)             # a partition across the left rooms
        l(23, 20, 23, 34, 3)            # one down the middle-right
        l(23, 6, 23, 13, 3)             # a short wall off the top
        punch_rect(11, 18, 6, 5)        # a doorway through the partition
        punch_rect(20, 26, 7, 5)        # ...and one through the middle wall
    elif action == Action.TOAD_JUICE:         # a stoppered flask, something in it
        # The card destroys an item, so the picture is the bottle that does it: a
        # corked flask with a heavy body, the surface of the brew cut across the
        # glass and two bubbles rising out of it. The Nasty Cocktail is an OPEN
        # glass with a straw and the Lantern a hanging lamp, so a stoppered
        # bottle is what tells this one apart at tile size.
        r(16, 2, 8, 5)                  # the cork
        r(17, 7, 6, 6)                  # the neck
        rr(9, 12, 22, 24, 6)            # the flask's body
        punch_rect(9, 22, 22, 2)        # the surface of what is in it
        punch_circle(16, 29, 2)         # a bubble...
        punch_circle(25, 32, 2)         # ...and another, rising
    elif action == Action.LACQUER:            # a brush laying a coat on a card
        # The card makes something permanently reusable, so the picture is the
        # coat going on: a card at an angle, a brush stroke laid across it and
        # the brush itself coming off the top-right corner. The Floor plans is a
        # plan viewed square on and the Recognition's sheets are two cards, so a
        # diagonal card under a stroke is what tells this one apart.
        p([(7, 12), (25, 7), (34, 27), (16, 32)])       # the item being lacquered
        l(10, 22, 27, 17, 3)            # the coat, laid across it
        l(24, 14, 33, 6, 4)             # the brush handle
        p([(21, 17), (28, 12), (31, 18), (24, 22)])     # its bristles
    elif action == Action.JUG_OF_INFINITE_LIQUIDS:   # a jug pouring, and pouring
        # The card empties the board and deals twice as much back, so the picture
        # is the trick itself: a jug tipped onto its side, the stream leaving its
        # lip and more drops falling than the jug ever held. The Toad juice's
        # flask is upright and corked and the Nasty Cocktail an open glass, so a
        # jug ON ITS SIDE is what tells this one apart at tile size.
        rr(5, 9, 20, 23, 5)             # the jug's body (tipped over)
        r(23, 12, 8, 4)                 # its neck, toward the right
        c(33, 14, 3, 2)                 # the lip
        c(29, 23, 2)                    # a drop from the lip...
        c(34, 30, 2)                    # ...another...
        c(25, 33, 2)                    # ...and a third, falling
        l(11, 14, 11, 27, 2)            # a highlight down the belly
    elif action == Action.MULTICARD:          # three cards, and a plus
        # The card cycles one card into another and grows a verb at a time, so
        # the picture is a small HAND of cards rather than one: three of them in
        # a row, the middle one standing taller, with the plus that says "more
        # than one" in the corner. The Recognition's two sheets are the same
        # size and offset like a copy, so three cards of three heights is what
        # tells this one apart at tile size.
        rr(4, 14, 9, 18, 2)             # the left card
        rr(15, 8, 10, 24, 2)            # the middle one, standing taller
        rr(27, 14, 9, 18, 2)            # the right card
        l(20, 3, 23, 3, 2)              # the plus: its bar...
        l(21, 2, 21, 5, 2)              # ...and its stem
    elif action == Action.LIGHTNING_IN_A_BOTTLE:   # a bottle with a bolt in it
        # The card hands back more energy than it charged, so the picture is the
        # bottle the storm is kept in: a stoppered bottle, a bolt bouncing inside
        # it and the cork blown off above. The Toad juice's flask is corked and
        # full and the Nasty Cocktail an open glass, so a bolt INSIDE a bottle is
        # what tells this one apart at tile size.
        r(15, 5, 10, 4)                 # the neck
        rr(9, 9, 22, 24, 6)             # the bottle's body
        p([(22, 12), (14, 23), (19, 23), (17, 30), (26, 19), (21, 19)])  # the bolt
        c(20, 2, 2)                     # the cork, blown off...
        l(26, 5, 29, 2, 2)              # ...and a spark of it leaving
    elif action == Action.DEEPSEEK:           # a card with its price filed down
        # The card makes another card cheaper, so the picture is the price being
        # rubbed OUT: a card, a bar through it where its energy cost is written,
        # and the little arrow that means "one less". The Multicard's fan is
        # three cards and the Lacquer lays a coat on one, so a single card with a
        # mark struck off is what tells this one apart.
        rr(7, 8, 20, 26, 3)             # the card
        l(11, 25, 23, 25, 2)            # the energy it used to cost, struck out
        p([(26, 26), (34, 22), (30, 30)])   # the arrow: cheaper
        l(29, 31, 34, 31, 2)
    elif action in (Action.PLUS_CHIPS, Action.PLUS_MULT,
                    Action.PLUS_BREAK, Action.PLUS_FIX,
                    Action.PLUS_DIG, Action.PLUS_REVEAL,
                    Action.PLUS_XMULT, Action.PLUS_REROLL, Action.PLUS_CASH):
        # The six +BUFF cards are one family, so they share one picture: a card
        # drawn as an OUTLINE with a PLUS on it, and the little sign of what the
        # plus hands over beside it — two coins (chips), an "x" (mult), a crack
        # (break), a crossed bandage (fix), a spade (dig) or a small light with
        # rays (reveal). The outline and the plus are what make them read as one
        # set at tile size, and the sign says which one it is.
        l(6, 11, 34, 11, 2)             # the card's top edge
        l(34, 11, 34, 37, 2)            # ...right...
        l(34, 37, 6, 37, 2)             # ...bottom...
        l(6, 37, 6, 11, 2)              # ...and left
        l(9, 17, 15, 17, 2)             # the plus: its bar...
        l(12, 14, 12, 20, 2)            # ...and its stem
        if action == Action.PLUS_CHIPS:
            l(20, 25, 31, 25, 3)        # a coin...
            l(20, 31, 31, 31, 3)        # ...and another under it
        elif action == Action.PLUS_MULT:
            l(20, 24, 30, 34, 3)        # the "x": one stroke...
            l(30, 24, 20, 34, 3)        # ...and the other, crossed over it
        elif action == Action.PLUS_BREAK:
            l(25, 22, 21, 28, 2)        # a crack, stroke by stroke
            l(21, 28, 26, 30, 2)
            l(26, 30, 22, 35, 2)
        elif action == Action.PLUS_FIX:
            l(20, 29, 31, 29, 3)        # the bandage...
            l(25, 24, 25, 34, 3)        # ...crossed over the wound
        elif action == Action.PLUS_DIG:
            p([(19, 23), (32, 23), (29, 32), (22, 32)])   # a spade's blade
            l(25, 32, 25, 36, 2)        # its handle
        elif action == Action.PLUS_REVEAL:
            c(25, 29, 4)                # a small light...
            l(25, 22, 25, 24, 2)        # ...with three rays about it
            l(18, 25, 20, 26, 2)
            l(30, 25, 32, 26, 2)
        elif action == Action.PLUS_XMULT:
            l(19, 26, 31, 36, 3)        # the "x", larger than +Mult's...
            l(31, 26, 19, 36, 3)
            p([(25, 18), (29, 22), (21, 22)])   # ...with a caret above it: MORE
        elif action == Action.PLUS_REROLL:
            arc(18, 24, 14, 14, 40, 330, 2)     # a ring, open at its top...
            p([(30, 22), (34, 28), (27, 28)])   # ...and the arrowhead that turns it
        elif action == Action.PLUS_CASH:
            rr(18, 25, 14, 10, 2)       # a banknote...
            punch_circle(25, 30, 2)     # ...and the hole a coin sits in
    return _art_result(art)


# --- Tile art: tessellations, not icons ---------------------------------------
# A run modifier's tile is a square LATTICE CELL whose art is a TESSELLATION of
# one or a few shapes — rows of triangles, interlocked rings, packed circles,
# chevron bands, fish scales, diamonds, octagons, split cells — in the few
# shades of the modifier's own colour (see components.TileArt.palette). Trials
# wear one (components.Trial), and
# NO TWO OF THEM SHARE A FAMILY, so a pattern names what is in play. Two rules
# shape them:
#
# * they must tile SEAMLESSLY, because the whole screen is covered in them while
#   that modifier is in play. Every family is periodic inside the tile (its
#   shapes repeat with a period that DIVIDES the tile size), so the seam between
#   two tiles is just another edge of the same lattice;
# * the shapes are never plain rectangles, and the family is chosen to echo what
#   the modifier does (rings for chained hands, circles for a bouncy castle,
#   chevrons for speed, scales for repetition, cut cells for a cutter, a
#   climbing ramp for inflation, rings closing on a black core for the
#   singularity ...).
TILE_SIZE = 80            # divides 1200x800, so the background tiles exactly


def _tess_triangles(art, size, pal, rows=4):
    """Rows of up/down triangles: the tightest tessellation in the set.

    Every row is a strip of triangles all pointing the same way, and the next
    row points the other way, so the strips interlock. The pattern's period is
    two rows vertically and one triangle horizontally, both of which divide the
    tile size, so the lattice continues across a seam.
    """
    cell_h = size / rows
    cell_w = 2 * cell_h
    cols = int(size // cell_w)
    for row in range(rows):
        for col in range(cols):
            x, y = col * cell_w, row * cell_h
            if row % 2 == 0:                      # pointing up
                points = [(x, y + cell_h), (x + cell_w, y + cell_h),
                          (x + cell_w / 2, y)]
            else:                                 # pointing down, filling the strip
                points = [(x, y), (x + cell_w, y), (x + cell_w / 2, y + cell_h)]
            face = (pal["base"] if row % 2 == 0 else pal["dark"]) \
                if col % 2 == 0 else pal["light"]
            pygame.draw.polygon(art, face, points)


def _tess_chevrons(art, size, pal, bands=2):
    """Full-width V bands (speed, and the dead zone's bands).

    Each band is one V whose apex sits mid-tile, so the band ends at the seam
    with the same height and slope it started with: the next tile's V simply
    continues the zigzag.
    """
    band_h = size / bands
    thickness = band_h * 0.34
    for index in range(bands):
        top = index * band_h + band_h * 0.2
        apex = top + band_h * 0.42
        colour = pal["base"] if index % 2 == 0 else pal["dark"]
        pygame.draw.polygon(art, colour, [
            (0, top), (size / 2, apex), (size, top),
            (size, top + thickness), (size / 2, apex + thickness),
            (0, top + thickness)])
        # The band's leading edge, both slopes of the V, so it reads as a
        # chevron rather than a lone diagonal.
        pygame.draw.lines(art, pal["light"], False,
                          [(0, top), (size / 2, apex), (size, top)],
                          max(2, int(size / 34)))


def _tess_checker(art, size, pal, cells=2):
    """The finish checkerboard, rebuilt out of triangles.

    Each cell is one square of the checkerboard (the two extremes of the palette
    — near-black and near-white for the all-finishes trial), split along its
    diagonal into two triangles a shade apart, so the block's checkerboard still
    reads as the finish quadrant pattern while every shape in it is a triangle.
    """
    dark = shade(pal["base"], -0.92)
    cell = size / cells
    for row in range(cells):
        for col in range(cells):
            x, y = col * cell, row * cell
            if (row + col) % 2 == 0:
                colour = dark
                halves = ([(x, y), (x + cell, y), (x + cell, y + cell)],
                          [(x, y), (x + cell, y + cell), (x, y + cell)])
            else:
                colour = pal["base"]
                halves = ([(x, y), (x + cell, y), (x, y + cell)],
                          [(x + cell, y), (x + cell, y + cell), (x, y + cell)])
            pygame.draw.polygon(art, colour, halves[0])
            pygame.draw.polygon(art, shade(colour, -0.22), halves[1])


def _tess_splits(art, size, pal, cells=2):
    """Cells split corner to corner by one continuous diagonal CUT.

    All the diagonals run the same way, so they line up across cells (and across
    tiles) into one long cut. Each cell is self-contained, which is what makes
    the family periodic.
    """
    cell = size / cells
    for row in range(cells):
        for col in range(cells):
            x, y = col * cell, row * cell
            lower, upper = pal["base"], pal["light"]
            if (row + col) % 2:
                lower, upper = pal["dark"], pal["base"]
            pygame.draw.polygon(art, lower, [(x, y + cell), (x + cell, y + cell),
                                             (x + cell, y)])
            pygame.draw.polygon(art, upper, [(x, y), (x + cell, y), (x, y + cell)])
            pygame.draw.line(art, pal["accent"], (x, y + cell), (x + cell, y),
                             max(2, int(size / 32)))


def _tess_tears(art, size, pal, cells=2):
    """Like splits, but the cut is a jagged tear through the cell."""
    cell = size / cells
    step = cell / 4
    for row in range(cells):
        for col in range(cells):
            x, y = col * cell, row * cell
            zig = [(x, y + cell), (x + step, y + step * 3), (x + step * 2, y + cell),
                   (x + step * 3, y + step * 3), (x + cell, y + cell),
                   (x + cell, y), (x + step * 3, y + step), (x + step * 2, y),
                   (x + step, y + step), (x, y)]
            pygame.draw.polygon(art, pal["base"] if (row + col) % 2 == 0
                                else pal["dark"], zig)
            pygame.draw.lines(art, pal["accent"], False,
                              [(x, y + cell), (x + step, y + step * 3),
                               (x + step * 2, y + cell), (x + step * 3, y + step * 3),
                               (x + cell, y + cell)], max(2, int(size / 32)))


def _tess_pinwheel(art, size, pal, cells=2):
    """Cells cut both ways into four triangles, each turned a little further."""
    cell = size / cells
    corners = ((0, 0), (1, 0), (1, 1), (0, 1))
    shades = (pal["base"], pal["light"], pal["dark"], pal["accent"])
    for row in range(cells):
        for col in range(cells):
            x, y = col * cell, row * cell
            centre = (x + cell / 2, y + cell / 2)
            turn = (row + col) % 4
            for index in range(4):
                a = corners[index]
                b = corners[(index + 1) % 4]
                pygame.draw.polygon(
                    art, shades[(index + turn) % len(shades)],
                    [centre, (x + a[0] * cell, y + a[1] * cell),
                     (x + b[0] * cell, y + b[1] * cell)])


def _tess_circles(art, size, pal, n=2):
    """Packed circles, touching at the cell corners: balls in a lattice."""
    cell = size / n
    radius = cell / 2
    for row in range(n):
        for col in range(n):
            cx, cy = col * cell + radius, row * cell + radius
            pygame.draw.rect(art, pal["dark"], (col * cell, row * cell, cell, cell))
            pygame.draw.circle(art, pal["base"] if (row + col) % 2 == 0
                               else pal["light"], (cx, cy), radius)
            pygame.draw.circle(art, pal["accent"], (cx - radius * 0.3,
                                                    cy - radius * 0.3),
                               max(2, radius * 0.22))


def _tess_dots(art, size, pal, n=2):
    """Big and small circles side by side: the marble made heavier or lighter."""
    cell = size / n
    for row in range(n):
        for col in range(n):
            big = (row + col) % 2 == 0
            cx, cy = col * cell + cell / 2, row * cell + cell / 2
            pygame.draw.rect(art, pal["dark"], (col * cell, row * cell, cell, cell))
            pygame.draw.circle(art, pal["base"] if big else pal["light"],
                               (cx, cy), cell * (0.46 if big else 0.24))
            pygame.draw.line(art, pal["accent"], (col * cell, row * cell + cell / 2),
                             (col * cell + cell, row * cell + cell / 2),
                             max(1, int(size / 60)))


def _tess_rings(art, size, pal, n=2):
    """Interlocked rings on a half-drop lattice: the links of a chain.

    The rows are offset by half a cell, so the rings of one row drop into the
    gaps of the row above — the lattice's period is two rows by two cells, which
    divides the tile, so the chain runs on across a seam.
    """
    cell = size / n
    radius = cell * 0.46
    width = max(2, int(size / 16))
    for row in range(n):
        offset = cell / 2 if row % 2 else 0
        for col in range(n + 1):
            cx = col * cell + offset + cell / 2 - cell / 2
            cy = row * cell + cell / 2
            pygame.draw.rect(art, pal["dark"],
                             (col * cell + offset - cell / 2, row * cell, cell, cell))
            pygame.draw.circle(art, pal["base"], (cx, cy), radius, width)


def _tess_scales(art, size, pal, rows=2):
    """Overlapping fish scales: the same arc, repeated.

    A row of half-circles offset by half a scale from the row above reproduces
    itself every two rows, and the tile is two rows tall, so the scales continue
    over a seam.
    """
    row_h = size / rows
    scale_w = size / 2
    for row in range(rows + 1):
        offset = scale_w / 2 if row % 2 else 0
        for col in range(-1, 3):
            cx = col * scale_w + offset + scale_w / 2
            cy = row * row_h
            radius = scale_w * 0.62
            pygame.draw.circle(art, pal["base"] if (row + col) % 2 == 0
                               else pal["light"], (cx, cy), radius)
            pygame.draw.circle(art, pal["dark"], (cx, cy), radius,
                               max(2, int(size / 40)))


def _tess_octagons(art, size, pal, n=2):
    """Octagons in a square lattice with small square gaps between them."""
    pitch = size / n
    side = pitch / (1 + math.sqrt(2))
    half = pitch / 2
    for row in range(n):
        for col in range(n):
            cx, cy = col * pitch + half, row * pitch + half
            colour = pal["base"] if (row + col) % 2 == 0 else pal["light"]
            pygame.draw.polygon(art, colour, [
                (cx - half, cy - side / 2), (cx - side / 2, cy - half),
                (cx + side / 2, cy - half), (cx + half, cy - side / 2),
                (cx + half, cy + side / 2), (cx + side / 2, cy + half),
                (cx - side / 2, cy + half), (cx - half, cy + side / 2)])


def _tess_cracked(art, size, pal, rows=4):
    """A triangle lattice split by a jagged crack that runs through the tile."""
    _tess_triangles(art, size, pal, rows)
    crack = [(0, size * 0.2), (size * 0.25, size * 0.42), (size * 0.1, size * 0.62),
             (size * 0.4, size * 0.8), (size * 0.3, size), (size * 0.5, size * 0.86)]
    pygame.draw.lines(art, shade(pal["base"], -0.8), False, crack,
                      max(2, int(size / 26)))
    for x, y, r in ((0.62, 0.28, 0.05), (0.72, 0.66, 0.035), (0.86, 0.18, 0.03)):
        pygame.draw.circle(art, shade(pal["base"], -0.6),
                           (size * x, size * y), size * r)


def _tess_bars(art, size, pal, n=4):
    """Vertical bars, all the same height: a long, even track."""
    bar_w = size / n
    for col in range(n):
        top = 0
        colour = pal["base"] if col % 2 == 0 else pal["light"]
        pygame.draw.polygon(art, colour, [
            (col * bar_w, top), (col * bar_w + bar_w * 0.72, top - bar_w * 0.18),
            (col * bar_w + bar_w * 0.72, size), (col * bar_w, size)])
        pygame.draw.line(art, pal["accent"], (col * bar_w, size), (col * bar_w, top),
                         max(1, int(size / 60)))


def _tess_pockets(art, size, pal, n=3):
    """Hollow rings on a PLAIN square lattice: pockets, and nothing in them.

    The empty pockets' pattern: a thin ring in every cell with the cell's own
    shade showing through the middle — nothing inside it, which is the whole
    point. The lattice is the plain one (no half-drop, unlike the chain of
    rings), so the two patterns never read as each other.
    """
    cell = size / n
    width = max(2, int(size / 26))
    radius = max(3, int(cell * 0.34))
    for row in range(n):
        for col in range(n):
            pygame.draw.rect(art, pal["dark"],
                             (int(col * cell), int(row * cell),
                              int(cell) + 1, int(cell) + 1))
            colour = pal["base"] if (row + col) % 2 == 0 else pal["light"]
            pygame.draw.circle(art, colour,
                               (int(col * cell + cell / 2),
                                int(row * cell + cell / 2)), radius, width)


def _tess_ramps(art, size, pal, cols=4):
    """Rows of upward triangles that grow across the tile: prices climbing.

    Inflation's ramp: four sizes of arrow, smallest first, and the tile is a
    whole number of them wide, so the series repeats and the ramp continues over
    a seam.
    """
    col_w = size / cols
    for col in range(cols):
        x = col * col_w
        height = size * (col + 1) / cols
        colour = pal["base"] if col % 2 == 0 else pal["light"]
        pygame.draw.polygon(art, colour, [
            (x, size), (x + col_w, size), (x + col_w / 2, size - height)])
        pygame.draw.lines(art, pal["accent"], False,
                          [(x, size), (x + col_w / 2, size - height),
                           (x + col_w, size)], max(1, int(size / 64)))


def _tess_mesh(art, size, pal, cells=4):
    """A crossed scan grid with one lit node in every other cell.

    The X-ray's mesh: thin lines through the tile in its dark shade, so the
    pattern reads as a pane the player looks through, and a lit node at the
    crossings of a checkerboard of cells. The lines sit on cell boundaries and
    the tile holds a whole number of cells, so the grid continues over a seam.
    """
    cell = size / cells
    width = max(1, int(size / 40))
    for index in range(cells + 1):
        pos = round(index * cell)
        pygame.draw.line(art, pal["dark"], (pos, 0), (pos, int(size)), width)
        pygame.draw.line(art, pal["dark"], (0, pos), (int(size), pos), width)
    for row in range(cells):
        for col in range(cells):
            if (row + col) % 2:
                continue
            node = (int((col + 0.5) * cell), int((row + 0.5) * cell))
            pygame.draw.circle(art, pal["light"], node, max(2, int(cell * 0.30)))
            pygame.draw.circle(art, pal["accent"], node, max(1, int(cell * 0.13)))


def _tess_crescents(art, size, pal, rows=2):
    """Rows of crescents on the half-drop lattice: a moon, there and gone.

    Each cell holds a disc with a second disc bitten out of its side, so the
    shape left behind is a crescent. The rows drop half a cell into the gaps of
    the row above (the chain of rings' lattice), which is what makes the pattern
    repeat every two rows and carry over a seam.
    """
    cell = size / rows
    for row in range(rows + 1):
        offset = cell / 2 if row % 2 else 0
        for col in range(-1, rows + 2):
            x, y = col * cell + offset, row * cell
            pygame.draw.rect(art, pal["dark"],
                             (int(x), int(y), int(cell) + 1, int(cell) + 1))
            cx, cy = int(x + cell / 2), int(y + cell / 2)
            radius = max(3, int(cell * 0.36))
            colour = pal["base"] if (row + col) % 2 == 0 else pal["light"]
            pygame.draw.circle(art, colour, (cx, cy), radius)
            pygame.draw.circle(art, pal["dark"],
                               (cx + int(radius * 0.62), cy),
                               max(1, int(radius * 0.85)))


def _tess_gyres(art, size, pal, n=2):
    """Concentric arcs around each cell's centre, turned a quarter each cell.

    Vertigo's dials: every cell carries an outer and an inner arc, and the pair
    is rotated a quarter turn from cell to cell, so the lattice reads as a set of
    dials all spinning at once. The quarter turns cycle every four cells, which
    is what makes the whole tile periodic.
    """
    cell = size / n
    width = max(2, int(size / 26))
    for row in range(n):
        for col in range(n):
            x, y = col * cell, row * cell
            pygame.draw.rect(art, pal["dark"],
                             (int(x), int(y), int(cell) + 1, int(cell) + 1))
            cx, cy = x + cell / 2, y + cell / 2
            turn = ((row * n + col) % 4) * math.pi / 2
            for index, radius in enumerate((cell * 0.40, cell * 0.23)):
                colour = (pal["base"] if (row + col) % 2 == 0 else pal["light"])
                if index:
                    colour = pal["accent"]
                radius = max(2, radius)
                start = turn + index * math.pi / 2
                pygame.draw.arc(
                    art, colour,
                    pygame.Rect(int(cx - radius), int(cy - radius),
                                int(radius * 2), int(radius * 2)),
                    start, start + math.pi * 1.25, width)


def _tess_plates(art, size, pal, n=2):
    """Heavy rounded slabs, one per cell, the next row stepping half across.

    The elephant's slabs: a wide, weighty mass rather than a circle. The
    half-drop lattice (rows offset by half a cell) is the one the chain of rings
    and the scales use, so the pattern repeats every two rows and continues over
    a seam.
    """
    cell = size / n
    inset = cell * 0.11
    corner = max(2, int(cell * 0.26))
    side = int(cell - 2 * inset)
    for row in range(n + 1):
        offset = cell / 2 if row % 2 else 0
        for col in range(-1, n + 1):
            rect = pygame.Rect(int(col * cell + offset + inset),
                               int(row * cell + inset), side, side)
            face = pal["base"] if (row + col) % 2 == 0 else pal["light"]
            pygame.draw.rect(art, face, rect, border_radius=corner)
            pygame.draw.rect(art, pal["accent"], rect, max(1, int(size / 64)),
                             border_radius=corner)


def _tess_cores(art, size, pal, n=2):
    """A black core with rings closing on it, one to a cell.

    The singularity's pull: each cell has a filled near-black core and two rings
    closing in on it. Every cell is identical, so the tile repeats and the pull
    carries on across a seam.
    """
    cell = size / n
    width = max(2, int(size / 30))
    core = shade(pal["base"], -0.85)
    for row in range(n):
        for col in range(n):
            x, y = col * cell, row * cell
            pygame.draw.rect(art, pal["light"],
                             (int(x), int(y), int(cell) + 1, int(cell) + 1))
            centre = (int(x + cell / 2), int(y + cell / 2))
            for radius, colour in ((cell * 0.44, pal["base"]),
                                   (cell * 0.30, pal["accent"])):
                pygame.draw.circle(art, colour, centre, max(2, int(radius)), width)
            pygame.draw.circle(art, core, centre, max(2, int(cell * 0.14)))


def _tess_towers(art, size, pal, n=4):
    """Unit blocks stacked into a stair: each column one block taller.

    Sky High triples the required score, so the pattern climbs: four columns of
    blocks rise a step at a time, and the tile is a whole number of blocks wide
    and tall, so the stair repeats and the blocks continue over a seam.
    """
    unit = size / n
    gap = unit * 0.12
    for col in range(n):
        for index in range(col + 1):
            rect = pygame.Rect(int(col * unit + gap),
                               int(size - (index + 1) * unit + gap),
                               int(unit - 2 * gap), int(unit - 2 * gap))
            face = pal["base"] if index % 2 == 0 else pal["light"]
            pygame.draw.rect(art, face, rect)
            pygame.draw.rect(art, pal["accent"], rect, max(1, int(size / 64)))


def _tess_bands(art, size, pal, bands=5):
    """Stacked full-width bands, each one thicker than the band above it.

    The dead zone's bands: gravity is tripled in the board's bottom third, so
    the pattern gets heavier as it goes down. The thicknesses are the band
    numbers themselves (1, 2, 3 ... up to the band count), so the stack of them
    fills the tile exactly and the same run of bands repeats over a seam.
    """
    weights = [index + 1 for index in range(bands)]
    total = sum(weights)
    cuts = [0]
    running = 0
    for weight in weights:
        running += weight
        cuts.append(round(size * running / total))
    for index in range(bands):
        colour = pal["base"] if index % 2 == 0 else pal["dark"]
        top, bottom = cuts[index], cuts[index + 1]
        pygame.draw.rect(art, colour, (0, top, int(size), bottom - top))
        pygame.draw.line(art, pal["light"], (0, top), (int(size), top),
                         max(1, int(size / 64)))


_TILE_TESSELLATIONS = {
    # Each family draws one tile; the arrow-style ones tilt their shapes so the
    # pattern reads as movement even before the colours are taken in. Every
    # name belongs to its own drawer, so two modifiers can never share a
    # pattern (see components.Trial.TILE_STYLES).
    "rings": _tess_rings,
    "triangles": _tess_triangles,
    "chevrons": _tess_chevrons,
    "checker": _tess_checker,
    "splits": _tess_splits,
    "tears": _tess_tears,
    "pinwheel": _tess_pinwheel,
    "circles": _tess_circles,
    "dots": _tess_dots,
    "scales": _tess_scales,
    "octagons": _tess_octagons,
    "cracked": _tess_cracked,
    "bars": _tess_bars,
    "bands": _tess_bands,
    "pockets": _tess_pockets,
    "ramps": _tess_ramps,
    "mesh": _tess_mesh,
    "crescents": _tess_crescents,
    "gyres": _tess_gyres,
    "plates": _tess_plates,
    "cores": _tess_cores,
    "towers": _tess_towers,
}

# The classes that own tile art, by the kind name the collection uses for their
# entries (see Game._collection_entries and draw_collection_icon).
_TILE_SOURCES = {"trial": Trial}


def _build_tile(source, value, size=TILE_SIZE):
    """Draw one run modifier's tile: a seamless tessellation in its colours.

    ``source`` is the class the art belongs to (components.Trial) and the
    tile is BOTH that modifier's icon and the pattern the whole screen is
    covered in while it is in play (see draw_tile, draw_background and
    draw_collection_icon). Its family comes from the source's TILE_STYLES and
    its few colours from the source's palette, so a modifier is recognisable by
    its shapes and its hue at once, at 40px (the collection icon) and at 80px
    (the background) alike.

    ``size`` is how many pixels a side the tile is drawn at. The tessellations
    are drawn in proportion to it, so the zoomed board's background is built at
    the pixel size it is shown at and stays sharp (see _pixel_tile) instead of
    enlarging an 80px tile.

    ``value`` may be a TUPLE of trial ids: a run playing two trials at once
    (difficulty 5) wears their merged tile instead (see _build_combined_tile).
    """
    if isinstance(value, tuple):
        return _build_combined_tile(source, value, size)
    palette = source.palette(value)
    art = pygame.Surface((size, size))
    art.fill(palette["base"])
    style = source.TILE_STYLES.get(value, "triangles")
    _TILE_TESSELLATIONS[style](art, size, palette)
    return art


def _pattern_art(source, value, palette, size=TILE_SIZE):
    """One trial's tessellation drawn edge to edge, in ``palette``."""
    art = pygame.Surface((size, size))
    art.fill(palette["base"])
    style = source.TILE_STYLES.get(value, "triangles")
    _TILE_TESSELLATIONS[style](art, size, palette)
    return art


def _build_combined_tile(source, values, size=TILE_SIZE):
    """Two trials' tiles MERGED into one — the tile a difficulty-5 run wears.

    User request: "For their backgrounds, combine the background of each one
    such that the tile's background color is the average of the two trials, and
    each trial's shapes are included in the new background so that the player
    can see each of the individual shapes and be able to tell which trials the
    new background tile originated from."

    The tile is a 2x2 checkerboard of cells: the trial whose id comes first
    keeps the diagonal pair (top-left, bottom-right) and the second keeps the
    other pair, each drawn from its own tessellation in the SAME palette — the
    shades of the two colours' AVERAGE (see TileArt.base_color) — so the field
    behind the board reads as one average colour and both trials' shapes are on
    every tile, each in a cell the player can see whole.
    """
    palette = source.palette(values)
    art = pygame.Surface((size, size))
    art.fill(palette["base"])
    patterns = [_pattern_art(source, value, palette, size) for value in values]
    half = size // 2
    for row in range(2):
        for col in range(2):
            cell = pygame.Rect(col * half, row * half,
                               half if col == 0 else size - half,
                               half if row == 0 else size - half)
            art.blit(patterns[(row + col) % len(patterns)], cell.topleft, cell)
    return art


def _tile_art(source, value):
    """The cached tile for one modifier (see _build_tile).

    The cache key carries the SOURCE as well as the id, so the cache stays
    correct if another class with its own tile art is ever added.
    """
    art = _ICON_ART_CACHE.get((source, value))
    if art is None:
        art = _build_tile(source, value)
        _ICON_ART_CACHE[(source, value)] = art
    return art


_TILE_SCALED_CACHE = {}


def draw_tile(surface, source, value, rect):
    """Blit a modifier's tile into ``rect``, scaled to fit it.

    This is the ONE place a tile is drawn, and a tile appears in exactly two
    places: the whole screen is tiled with it while the modifier is in play
    (see draw_background) and the collection shows one as the modifier's entry
    icon (see draw_collection_icon). The background passes a TILE_SIZE rect and
    gets the full tile; the collection's 40px icon rect gets the tile scaled to
    half so it fits its box instead of spilling past it. Nothing else in the
    game uses it.
    """
    if rect.width <= 0 or rect.height <= 0:
        return
    art = _tile_art(source, value)
    if rect.size != art.get_size():
        key = (source, value, rect.size)
        scaled = _TILE_SCALED_CACHE.get(key)
        if scaled is None:
            scaled = pygame.transform.smoothscale(art, rect.size)
            _TILE_SCALED_CACHE[key] = scaled
        art = scaled
    surface.blit(art, rect.topleft)


_TILE_BACKGROUND_CACHE = {}


def _tile_background(source, value, size=None):
    """The cached tiled background for a modifier: its tile edge to edge.

    Built once per modifier and SIZE instead of every frame, because it is 15x10
    tile blits; the unzoomed window uses it (a zoomed board builds its own at
    the zoom's tile size — see _pixel_background). The tile size divides the
    surface, so no partial tile is left at the edges and no shading pass is
    needed on top: the tessellation IS the background (the panels drawn over it
    echo it in a lighter shade — see panel_fill).

    It is built one tile WIDER and TALLER than the surface, so the whole surface
    can still be covered by one blit when the pattern is scrolled by up to a tile
    (see background_scroll).
    """
    if size is None:
        size = (SCREEN_WIDTH, SCREEN_HEIGHT)
    background = _TILE_BACKGROUND_CACHE.get((source, value, size))
    if background is None:
        width = size[0] + TILE_SIZE
        height = size[1] + TILE_SIZE
        background = pygame.Surface((width, height))
        for y in range(0, height, TILE_SIZE):
            for x in range(0, width, TILE_SIZE):
                draw_tile(background, source, value,
                          pygame.Rect(x, y, TILE_SIZE, TILE_SIZE))
        _TILE_BACKGROUND_CACHE[(source, value, size)] = background
    return background


_PIXEL_TILE_CACHE = {}
_PIXEL_TILE_LIMIT = 12
_PIXEL_BACKGROUND_CACHE = {}
PIXEL_BACKGROUND_CACHE = 4


def _pixel_tile(source, value, size):
    """A modifier's tile rasterised ``size`` pixels a side (see _build_tile).

    The zoomed board's background is built from these instead of from the 80px
    tile (see draw_background), so the pattern's shapes are drawn at the size
    the window shows them and never look grain or blurred.
    """
    key = (source, value, size)
    tile = _PIXEL_TILE_CACHE.get(key)
    if tile is None:
        if len(_PIXEL_TILE_CACHE) >= _PIXEL_TILE_LIMIT:
            _PIXEL_TILE_CACHE.clear()
        tile = _build_tile(source, value, size)
        _PIXEL_TILE_CACHE[key] = tile
    return tile


def _pixel_background(source, value, size, tile_px):
    """The tiled background at ``tile_px`` pixels a tile, one tile over-wide."""
    key = (source, value, size, tile_px)
    background = _PIXEL_BACKGROUND_CACHE.get(key)
    if background is None:
        while len(_PIXEL_BACKGROUND_CACHE) >= PIXEL_BACKGROUND_CACHE:
            _PIXEL_BACKGROUND_CACHE.pop(next(iter(_PIXEL_BACKGROUND_CACHE)))
        width, height = size[0] + tile_px, size[1] + tile_px
        background = pygame.Surface((width, height))
        tile = _pixel_tile(source, value, tile_px)
        for y in range(0, height, tile_px):
            for x in range(0, width, tile_px):
                background.blit(tile, (x, y))
        _PIXEL_BACKGROUND_CACHE[key] = background
    return background


def _draw_scaled_tiles(game, source, value):
    """Fill the window with the run's tessellation at the zoom's own tile size.

    The tile is as many pixels as the zoom shows it at (TILE_SIZE * zoom) and
    scrolls with the board in pixels, so the patterned background of a zoomed
    board keeps its shapes sharp in either direction. A tile bigger than the
    window (a close zoom) is painted straight onto the window one visible piece
    of the tile at a time — building it whole would be an enormous surface.
    """
    screen = game.screen
    surface = screen.target
    width, height = surface.get_size()
    if source is None:
        surface.fill(BG_COLOR)
        return
    tile_px = max(1, round(TILE_SIZE * screen.scale))
    if tile_px < 4:
        # Zoomed so far out a tile is a pixel or two: the tessellation cannot
        # be read at all, so the pattern is its own base colour.
        surface.fill(source.palette(value)["base"])
        return
    camera = game.view_camera()
    offset_x = round(-camera[0] * screen.scale) % tile_px
    offset_y = round(-camera[1] * screen.scale) % tile_px
    if tile_px >= max(width, height):
        _paint_scaled_tiles(surface, source, value, tile_px, offset_x, offset_y)
        return
    background = _pixel_background(source, value, (width, height), tile_px)
    surface.blit(background, (offset_x - tile_px, offset_y - tile_px))


def _paint_scaled_tiles(surface, source, value, tile_px, offset_x, offset_y):
    """Paint the tessellation onto ``surface`` when one tile fills the window.

    The pattern is drawn straight onto the window (see _paint_scaled_tile) at
    the few tile positions that cover it, so no surface bigger than the window
    is ever built whatever the zoom is.
    """
    width, height = surface.get_size()
    surface.fill(source.palette(value)["base"])
    columns = []
    x = offset_x - tile_px
    while x < width:
        columns.append(x)
        x += tile_px
    rows = []
    y = offset_y - tile_px
    while y < height:
        rows.append(y)
        y += tile_px
    for y in rows:
        for x in columns:
            _paint_scaled_tile(surface, source, value, tile_px, x, y)


def _paint_scaled_tile(surface, source, value, tile_px, x, y):
    """Draw one tile of the run's tessellation with its corner at (x, y) px."""
    palette = source.palette(value)
    trials = value if isinstance(value, tuple) else (value,)
    if len(trials) == 1:
        style = source.TILE_STYLES.get(trials[0], "triangles")
        canvas = scaled_canvas.ScaledCanvas(surface, 1.0, offset=(x, y))
        _TILE_TESSELLATIONS[style](canvas, tile_px, palette)
        return
    # A merged tile is a 2x2 checkerboard of the trials' patterns (see
    # _build_combined_tile): each cell is one quadrant of its own trial's
    # pattern, clipped to that cell of the tile.
    half = tile_px // 2
    previous = surface.get_clip()
    try:
        for row in range(2):
            for col in range(2):
                cell = pygame.Rect(x + col * half, y + row * half,
                                   half if col == 0 else tile_px - half,
                                   half if row == 0 else tile_px - half)
                surface.set_clip(previous.clip(cell))
                trial = trials[(row + col) % len(trials)]
                style = source.TILE_STYLES.get(trial, "triangles")
                canvas = scaled_canvas.ScaledCanvas(
                    surface, 1.0, offset=(x - col * half, y - row * half))
                _TILE_TESSELLATIONS[style](canvas, tile_px, palette)
    finally:
        surface.set_clip(previous)


def panel_fill(game):
    """The fill for the board, inventory, shop and info-box panels of a run.

    While a run modifier is in play these panels are filled with that
    modifier's tile colour, a little lighter (components.TileArt.panel_color),
    so the play areas read as part of the run's palette instead of a separate
    colour. With no modifier — not even a switched-off one, see Game.tile_source
    and Game.active_trial — it is the game's own panel colour.
    """
    source, value = game.tile_source
    tint = None if source is None else source.panel_color(value)
    return MARBLE_BOX_COLOR if tint is None else tint


def draw_background(game):
    """Paint the screen behind everything the game draws onto it.

    While a run modifier is in play (a trial — see Game.tile_source) the WHOLE
    screen is tiled with that modifier's tessellation, so what the player sees
    around the board is the run's modifier; with none (and on the title,
    collection and other full-screen tabs, which fill their own background) it
    is the plain background colour. This is one of the two places a tile is ever
    drawn — see draw_tile.

    The tessellation scrolls with the board (see background_scroll), so dragging
    the board carries the pattern along with it instead of sliding the world
    under a fixed backdrop. On a zoomed board the tiles are drawn at the size
    the zoom shows them at, straight onto the window (see _draw_scaled_tiles).
    """
    source, value = game.tile_source
    if isinstance(game.screen, scaled_canvas.ScaledCanvas):
        _draw_scaled_tiles(game, source, value)
        return
    if source is None:
        game.screen.fill(BG_COLOR)
        return
    offset = background_scroll(game)
    game.screen.blit(_tile_background(source, value, game.render_size()),
                     (offset[0] - TILE_SIZE, offset[1] - TILE_SIZE))


# The dust that drifts over the board: how many motes, how fast they wander
# (px/s) and how much of the camera's pan they take (0 pinned to the window, 1
# moving with the board — a quarter of it is enough to give the pan a depth).
DUST_MOTES = 26
DUST_SPEED = (5.0, 15.0)
DUST_PARALLAX = 0.25


def _frac(value):
    """The part of a number after its point: a stable pseudo-random 0..1."""
    return value - int(value)


def _dust_motes(view, now, camera):
    """The background's drifting motes this frame: (x, y, radius, shade).

    User request: "all item designs and background tiles feel flat and boring."
    Each mote's speed, heading, place and brightness are folded out of its own
    index, so the field is the same on every run and nothing has to be stored:
    the same index always wanders the same way. They are drawn over the board's
    empty squares and UNDER everything that stands on it (see
    _draw_world_contents), so the board is never a dead sheet of colour — and
    faintly enough (a shade of the board's own fill) that no square, block or
    marble ever reads as anything other than itself.
    """
    motes = []
    for index in range(DUST_MOTES):
        speed = (DUST_SPEED[0]
                 + (DUST_SPEED[1] - DUST_SPEED[0]) * _frac(index * 0.6180339887))
        heading = _frac(index * 0.7548776662) * math.tau
        x = (index * 0.6180339887 * view.width
             + now * speed * math.cos(heading)
             - camera[0] * DUST_PARALLAX) % max(1, view.width)
        y = (_frac(index * 0.3819660113) * view.height
             + now * speed * math.sin(heading)
             - camera[1] * DUST_PARALLAX) % max(1, view.height)
        radius = 1 if index % 4 else 2
        shade = 1.06 + 0.10 * _frac(index * 0.2718281828)
        motes.append((view.left + x, view.top + y, radius, shade))
    return motes


def _draw_dust(game):
    """Draw the drifting dust over the board (see _dust_motes).

    The clock is the GAME's own (`dust_time`, counted up by the frame — see
    Game.update), not the wall clock, so the field is a function of the game's
    own time: a screen that is merely redrawn stands still, and only a frame
    that was actually PLAYED moves the dust on.
    """
    if DUST_MOTES <= 0:
        return
    view = game.render_rect()
    base = panel_fill(game)
    now = float(getattr(game, "dust_time", 0.0))
    screen = game.screen
    # On a zoomed board a mote is kept the same size on SCREEN (its radius is
    # divided by the zoom, which the canvas multiplies back), so the dust stays
    # a faint speckle at any zoom instead of turning into a blot or vanishing.
    zoom = screen.scale if isinstance(screen, scaled_canvas.ScaledCanvas) else 1.0
    for x, y, radius, shade_amount in _dust_motes(
            view, now, game.view_camera()):
        pygame.draw.circle(screen, _shade(base, shade_amount),
                           (int(x), int(y)), radius / zoom)


def _build_whole_card_art(card, scale=1.0):
    """Draw the name-based icon art for an indivisible whole card.

    The named cards' art is the art their named conditions were drawn with (the
    Joker's jester hat, the Explorer's compass rose, the Pillar's column, ...),
    so the classic cards look the way they always did.
    """
    art = _art_canvas(scale)
    c, r, rr, l, p, _arc = _icon_art_drawers(art)

    # Punching a fully transparent mark CUTS a hole in what has been drawn, so an
    # icon can be a solid silhouette with holes (the Bounty's mug shot, the
    # Battery's charge bars). The action icons have had these all along; the
    # whole cards gained them with the fight-shaped cards.
    def punch_rect(x, y, w, h):
        pygame.draw.rect(art, (0, 0, 0, 0), (x, y, w, h))

    def punch_circle(x, y, rad):
        pygame.draw.circle(art, (0, 0, 0, 0), (x, y), rad)

    if card == Card.JOKER:                    # a jester's hat
        p([(20, 3), (14, 19), (26, 19)])
        p([(6, 10), (10, 19), (17, 19)])
        p([(34, 10), (30, 19), (23, 19)])
        r(5, 19, 30, 4)
        c(8, 25, 3)
        c(32, 25, 3)
    elif card == Card.EXPLORER:               # a compass rose
        p([(20, 4), (15, 19), (25, 19)])
        p([(20, 36), (15, 21), (25, 21)])
        p([(36, 20), (21, 15), (21, 25)])
        p([(4, 20), (19, 15), (19, 25)])
        c(20, 20, 2)
    elif card == Card.ASTRONAUT:              # a suited astronaut figure
        c(20, 9, 5)                     # helmet (filled)
        r(14, 13, 12, 9)                # torso
        l(14, 15, 10, 21, 3)            # arm (left)
        l(26, 15, 30, 21, 3)            # arm (right)
        r(16, 22, 3, 7)                 # leg (left)
        r(21, 22, 3, 7)                 # leg (right)
        l(20, 4, 20, 1, 2)              # antenna
    elif card == Card.PLANE:                  # a paper plane
        p([(36, 10), (6, 27), (21, 33)])
        p([(36, 10), (21, 33), (11, 25)])
    elif card == Card.PILLAR:                 # a fluted column
        r(10, 4, 20, 3)                 # abacus
        p([(13, 7), (27, 7), (29, 13), (11, 13)])  # capital (flares down)
        l(15, 13, 15, 26, 2)            # shaft flute
        l(20, 13, 20, 26, 2)            # shaft flute
        l(25, 13, 25, 26, 2)            # shaft flute
        p([(11, 26), (29, 26), (31, 30), (9, 30)])  # base (flares down)
        r(8, 30, 24, 4)                 # plinth
    elif card == Card.BANKER:                 # a coin
        c(20, 20, 13, 4)                # raised edge
        c(20, 20, 9, 2)                 # inner rim
    elif card == Card.WRECKING_BALL:          # a ball smashing a wall
        r(30, 6, 6, 28)                 # the wall being broken
        l(32, 12, 34, 16, 2)            # cracks in the wall
        l(34, 16, 31, 21, 2)
        l(31, 21, 33, 25, 2)
        l(15, 4, 20, 11, 2)             # chain from a crane
        c(20, 20, 9)                    # the heavy ball
        l(4, 14, 10, 16, 2)             # motion lines behind the swing
        l(3, 22, 9, 23, 2)
    elif card == Card.SKATER:                 # a skateboard
        pygame.draw.rect(art, _ICON_INK, (6, 14, 28, 6), border_radius=3)  # deck
        c(13, 26, 3)                    # wheel (back)
        c(29, 26, 3)                    # wheel (front)
        l(20, 20, 20, 23, 2)            # truck between the wheels
    elif card == Card.GLITCH:                 # corrupted scan bars
        r(6, 8, 27, 5)                  # long bar
        r(5, 17, 12, 5)                 # middle row is split by a gap
        r(23, 17, 10, 5)
        r(13, 26, 22, 5)                # lower bar
    elif card == Card.RIPPED_CARD:            # a card torn in two
        # Two separated card halves whose facing edges are jagged tears.
        p([(7, 9), (18, 9), (18, 22), (16, 28), (14, 22), (12, 28),
           (10, 23), (8, 28), (7, 24), (7, 9)])
        p([(23, 9), (33, 9), (33, 24), (31, 28), (30, 23), (28, 28),
           (26, 22), (24, 28), (23, 22), (23, 9)])
    elif card == Card.ISLAND:                 # a palm on a lone island
        # The island is a mound sitting on the waterline, with a palm on it and
        # open water on both sides — one small group of land, which is exactly
        # what the card counts on the board. The palm's fronds are thin lines
        # rather than shapes: drawn as filled polygons they merge with the
        # trunk into one blob at icon size, while four strokes radiating from
        # the crown read as a palm tree.
        p([(6, 30), (12, 24), (28, 24), (34, 30)])   # the mound
        r(6, 29, 28, 3)                 # its flat top
        l(4, 36, 15, 36, 2)             # water (left)
        l(25, 36, 36, 36, 2)            # water (right)
        l(20, 29, 20, 11, 3)            # the palm's trunk
        l(20, 12, 9, 6, 3)              # frond (up-left)
        l(20, 12, 31, 6, 3)             # frond (up-right)
        l(20, 13, 13, 18, 3)            # frond (low-left)
        l(20, 13, 27, 18, 3)            # frond (low-right)
    elif card == Card.FOUNTAIN:               # a tiered fountain, running
        # The marble's pipe chain, as water: a jet over a top bowl, the arcs
        # of water spilling off both bowls' rims, and the basin the whole
        # thing stands in. The arcs are the tell — as plain bowls the tiers
        # read as a monument (the Pillar) rather than a fountain.
        l(20, 2, 20, 7, 2)              # the spout
        p([(15, 7), (25, 7), (22, 12), (18, 12)])    # the top bowl
        l(15, 8, 9, 13, 2)              # water arcing off its rim (left)
        l(25, 8, 31, 13, 2)             # ... (right)
        c(9, 15, 1.5)                   # a droplet falling from each arc
        c(31, 15, 1.5)
        r(19, 12, 2, 6)                 # the stem between the bowls
        p([(8, 18), (32, 18), (27, 26), (14, 26)])   # the lower bowl
        l(8, 19, 4, 24, 2)              # its rim spills too (left)
        l(32, 19, 36, 24, 2)            # ... (right)
        r(19, 26, 2, 5)                 # the stem into the basin
        r(3, 30, 34, 3)                 # the basin's rim
        p([(3, 33), (37, 33), (32, 38), (8, 38)])    # the basin
        l(10, 35, 16, 35, 2)            # the water standing in it
        l(24, 35, 30, 35, 2)
    elif card == Card.INTANGIBLE:             # a ghost, half here
        # The marble passes through what it touches, so the card is a ghost: a
        # domed sheet with a wavy hem and two punched-out eye holes. The eyes
        # are holes rather than dots because the ink is a single colour — a
        # transparent mark CUTS the silhouette, exactly as the action icons'
        # skull sockets do (see _build_action_art).
        p([(9, 30), (9, 13), (13, 6), (20, 4), (27, 6), (31, 13), (31, 30),
           (28, 35), (25, 30), (22, 35), (19, 30), (16, 35), (13, 30),
           (11, 33)])
        pygame.draw.circle(art, (0, 0, 0, 0), (16, 16), 2)   # eye (left)
        pygame.draw.circle(art, (0, 0, 0, 0), (25, 16), 2)   # eye (right)
    elif card == Card.COZY:                   # a small warm house
        p([(7, 20), (20, 9), (33, 20)])
        r(12, 20, 16, 14)
        r(24, 11, 5, 9)
        c(26, 8, 2)
        c(30, 5, 2)
    elif card == Card.PAINTING:               # a canvas on an easel
        rr(8, 6, 24, 19, 3)             # canvas
        p([(13, 22), (20, 12), (27, 22)])   # a painted landscape on it
        c(25, 11, 2)                    # a painted sun
        l(20, 25, 13, 37, 3)            # easel leg (left)
        l(20, 25, 27, 37, 3)            # easel leg (right)
        l(20, 25, 20, 33, 2)            # easel leg (centre)
    elif card == Card.SYNTHESIZER:            # a waveform over a keyboard
        l(5, 13, 11, 6, 2)              # the waveform it generates
        l(11, 6, 17, 16, 2)
        l(17, 16, 23, 6, 2)
        l(23, 6, 29, 16, 2)
        l(29, 16, 35, 9, 2)
        rr(5, 21, 30, 13, 2)            # the keyboard body
        r(12, 21, 3, 8)                 # black keys
        r(20, 21, 3, 8)
        r(28, 21, 3, 8)
    elif card == Card.ERR_404:                # a card that was not found
        rr(11, 8, 18, 24, 3)
        l(15, 12, 25, 28, 3)
        l(25, 12, 15, 28, 3)
    elif card == Card.BLUEPRINT:              # a drawing sheet with a plan
        rr(9, 6, 22, 26, 3)             # the sheet
        p([(17, 6), (9, 6), (9, 14)])   # folded top-left corner
        l(13, 28, 27, 14, 2)            # a diagonal plan line
        l(15, 24, 17, 26, 2)            # measurement tick
        l(23, 16, 25, 18, 2)            # measurement tick
    elif card == Card.SHOWMAN:                # a top hat
        pygame.draw.rect(art, _ICON_INK, (16, 4, 8, 20), border_radius=2)  # tall crown
        pygame.draw.rect(art, _ICON_INK, (6, 22, 28, 4), border_radius=2)  # wide brim
    elif card == Card.GARDEN:                 # a flower on a stem
        for cx, cy in ((20, 5.5), (25.3, 7.8), (27.5, 13), (25.3, 18.2),
                       (20, 20.5), (14.7, 18.2), (12.5, 13), (14.7, 7.8)):
            c(cx, cy, 3)
        c(20, 13, 4.5)
        l(20, 20.5, 20, 33, 3)
        p([(20, 26), (10, 24), (9, 30), (20, 32)])
        p([(20, 26), (30, 24), (31, 30), (20, 32)])
    elif card == Card.RIGGED_CASINO:          # a die
        rr(9, 9, 22, 22, 4)
        c(15, 15, 2.5)
        c(25, 15, 2.5)
        c(20, 20, 2.5)
        c(15, 25, 2.5)
        c(25, 25, 2.5)
    elif card == Card.CONQUISTADOR:           # a banner claiming the board
        l(10, 5, 10, 35, 3)
        p([(13, 6), (35, 6), (30, 12), (35, 18), (13, 18)])
    elif card == Card.PEDESTAL:               # a trophy on a plinth
        p([(13, 6), (27, 6), (24, 17), (16, 17)])   # the cup
        l(13, 7, 8, 12, 2)              # handle (left)
        l(27, 7, 32, 12, 2)             # handle (right)
        r(18, 17, 4, 4)                 # stem
        r(11, 21, 18, 4)                # plinth cap
        r(15, 25, 10, 6)                # plinth shaft
        r(9, 31, 22, 4)                 # plinth base
    elif card == Card.INFERNO:                # flames rising
        p([(20, 3), (27, 21), (13, 21)])          # centre flame
        p([(8, 11), (14, 23), (4, 23)])           # left flame
        p([(32, 11), (36, 23), (26, 23)])         # right flame
        r(3, 27, 34, 4)                 # burning ground
    elif card == Card.DOPPELGANGER:           # two marbles instead of one
        c(13, 15, 8)                    # the original
        c(28, 24, 8)                    # its double
        l(4, 33, 11, 33, 2)             # motion ticks behind the double
        l(6, 37, 13, 37, 2)
    elif card == Card.COMPOUND_INTEREST:      # growing bars with an up arrow
        r(5, 28, 30, 5)                 # year one
        r(9, 22, 22, 5)                 # year two
        r(13, 16, 14, 5)                # year three
        l(31, 13, 31, 4, 3)             # arrow shaft
        p([(31, 1), (27, 8), (35, 8)])  # arrow head
    elif card == Card.COUPON:                 # a clipped coupon
        rr(6, 12, 28, 16, 3)            # the coupon
        l(20, 12, 20, 16, 2)            # perforation (top half)
        l(20, 24, 20, 28, 2)            # perforation (bottom half)
        l(11, 18, 16, 18, 2)            # printed lines
        l(11, 22, 16, 22, 2)
        l(24, 18, 29, 18, 2)
        l(24, 22, 29, 22, 2)
    elif card == Card.FACTORY:                # a factory with a sawtooth roof
        r(5, 26, 30, 8)                 # the hall
        p([(5, 26), (5, 16), (12, 21), (12, 16), (19, 21),
           (19, 16), (26, 21), (26, 26)])          # sawtooth roof
        r(29, 10, 5, 13)                # chimney
        c(31, 5, 2)                     # smoke
        c(35, 3, 2)
    elif card == Card.MINESHAFT:              # a shaft with a ladder down it
        l(11, 6, 11, 37, 3)             # shaft wall (left)
        l(29, 6, 29, 37, 3)             # shaft wall (right)
        for ry in (13, 20, 27, 34):     # ladder rungs
            l(11, ry, 29, ry, 2)
        c(20, 3, 2)                     # a winch wheel above the shaft
    elif card == Card.MARKET:                 # a market stall
        p([(3, 12), (37, 12), (33, 21), (7, 21)])     # awning
        l(13, 12, 13, 21, 2)            # awning stripes
        l(20, 12, 20, 21, 2)
        l(27, 12, 27, 21, 2)
        r(7, 25, 26, 4)                 # counter
        l(9, 29, 9, 36, 3)              # legs
        l(31, 29, 31, 36, 3)
    elif card == Card.WATCH:                  # a pocket watch
        c(20, 23, 13, 3)                # case
        c(20, 23, 10, 2)                # dial
        l(20, 23, 20, 15, 3)            # minute hand
        l(20, 23, 26, 23, 3)            # hour hand
        r(17, 6, 6, 5)                  # stem
        c(20, 3, 2, 2)                  # bow
    elif card == Card.TESSERACT:              # a cube inside a cube
        rr(4, 11, 32, 26, 2)            # the outer cube
        rr(13, 17, 14, 14, 2)           # the inner cube, nested inside it
        l(4, 11, 13, 17, 2)             # the four edges joining the corners
        l(36, 11, 27, 17, 2)
        l(36, 37, 27, 31, 2)
        l(4, 37, 13, 31, 2)
    elif card == Card.THOUSAND_HANDED:        # the thousand-armed bodhisattva
        # A haloed, seated figure with a fan of arms out of its shoulders (a
        # hand at each tip) on a lotus throne. The bare limbs alone read as a
        # beetle / plant / rook when rendered, so the halo ring, the neck, the
        # wide shoulder bar and the throne all carry the "deity" read.
        for hx, hy in ((4, 6), (2, 12), (2, 18), (5, 24)):
            l(15, 19, hx, hy, 2)            # the left arms
            c(hx, hy, 1)                    # a hand at each tip
            l(25, 19, 40 - hx, hy, 2)       # the right arms (mirrored)
            c(40 - hx, hy, 1)
        pygame.draw.circle(art, _ICON_INK, (20, 10), 7, 2)    # halo
        c(20, 10, 4)                        # head
        r(19, 13, 3, 3)                     # neck
        r(13, 16, 14, 5)                    # broad shoulders
        p([(14, 21), (26, 21), (27, 31), (13, 31)])   # seated robed torso
        p([(9, 32), (31, 32), (27, 37), (13, 37)])    # lotus throne
    elif card == Card.PROCRASTINATION:        # an hourglass, sand still falling
        r(6, 3, 28, 4)                  # top frame
        r(6, 33, 28, 4)                 # bottom frame
        l(11, 7, 20, 20, 2)             # glass (top left wall)
        l(29, 7, 20, 20, 2)             # glass (top right wall)
        l(11, 33, 20, 20, 2)            # glass (bottom left wall)
        l(29, 33, 20, 20, 2)            # glass (bottom right wall)
        p([(14, 8), (26, 8), (20, 17)])          # sand left above
        p([(15, 31), (25, 31), (20, 24)])        # sand piled below
        c(20, 20, 1.5)                  # the grain falling now
    elif card == Card.ESSENCE:                # a stoppered vial of distilled stuff
        rr(14, 6, 12, 5, 2)             # the stopper
        r(17, 10, 6, 3)                 # the neck
        p([(13, 13), (27, 13), (30, 20), (10, 20)])     # shoulders
        rr(11, 19, 18, 16, 4)           # the body
        r(13, 26, 14, 7)                # the essence filling the lower half
        c(20, 24, 1.5)                  # a bubble rising
        c(24, 22, 1)                    # a smaller one
    elif card == Card.CONCERT:                # a beamed pair of eighth notes
        c(12, 30, 6)                    # the lower note head
        c(27, 27, 6)                    # the higher one
        r(16, 8, 3, 22)                 # its stem, up to the beam
        r(31, 5, 3, 22)                 # the other stem
        r(16, 8, 18, 4)                 # the beam joining them
    elif card == Card.HOARD:                  # a strongbox with its lid shut
        rr(6, 16, 28, 18, 3)            # the box
        rr(6, 6, 28, 11, 3)             # the lid, sitting on it
        r(4, 15, 32, 3)                 # the band between lid and box
        r(18, 13, 4, 9)                 # the hasp over the band
        r(17, 22, 6, 7)                 # the latch
        c(20, 25, 1.5)                  # its keyhole
    elif card == Card.INFINITY:               # a lemniscate: two rings in a row
        c(12, 20, 9, 3)                 # the left loop
        c(28, 20, 9, 3)                 # the right one, crossing at the middle
        c(20, 20, 1.5)                  # where they cross
    elif card == Card.SWASHBUCKLER:           # a cutlass
        p([(14, 26), (29, 5), (32, 7), (17, 29)])   # the blade, swept back
        p([(28, 4), (33, 2), (34, 8), (30, 9)])     # its point
        l(8, 30, 20, 34, 3)                         # the crossguard
        l(13, 28, 9, 37, 3)                         # the grip
        c(8, 38, 2)                                 # the pommel
    elif card == Card.STENCIL:                # a stencil plate with an A cut out
        rr(4, 6, 32, 28, 3)             # the plate
        # The letter, punched clean through the plate with a transparent ink so
        # the card's own face shows in the cut (the same trick the Lock's
        # padlock and the action icons' eyes use). The A is the card's glyph.
        pygame.draw.polygon(art, (0, 0, 0, 0),
                            [(20, 11), (15, 27), (18, 27), (20, 21),
                             (25, 21), (27, 27), (30, 27)])
        pygame.draw.rect(art, (0, 0, 0, 0), (18, 23, 9, 3))   # its crossbar
    elif card == Card.BRAIN_LOOP:             # a brain inside a loop of cable
        c(20, 20, 14, 3)                # the loop
        p([(32, 26), (37, 20), (30, 17)])   # its arrowhead
        rr(7, 16, 26, 10, 5)            # the brain, sitting inside the loop
        for x in (7, 16, 25):
            c(x + 4, 17, 4)             # the bumps along its top
        # Its folds, punched through so the card's own face shows in them: the
        # midline and a pair of crevices are what make the blob read as a brain
        # rather than as a face (the padlock/action-eye trick again).
        pygame.draw.line(art, (0, 0, 0, 0), (20, 12), (20, 26), 2)
        pygame.draw.line(art, (0, 0, 0, 0), (11, 20), (17, 20), 2)
    elif card == Card.CLAUSTROPHOBIA:         # walls with a sliver of room left
        # A massively thick-walled box with the smallest of rooms cut out of it
        # and no space in there for the marble: the room is PUNCHED through the
        # walls (the stencil's letter trick) and the marble is drawn after it.
        rr(2, 2, 36, 36, 3)             # walls on every side
        pygame.draw.rect(art, (0, 0, 0, 0), (13, 13, 14, 14))   # the space left
        c(20, 20, 5)                    # ...barely fit for the marble
    elif card == Card.EARTHQUAKE:             # the ground split in two
        p([(1, 24), (16, 24), (14, 39), (1, 39)])     # the ground, this side
        p([(39, 24), (24, 24), (26, 39), (39, 39)])   # ...and the far side
        # A block shaken off the top of it, falling into the fault.
        p([(12, 4), (26, 4), (28, 19), (14, 19)])
        l(2, 12, 9, 15, 2)              # its motion, trailing behind it
        l(3, 20, 10, 22, 2)
    elif card == Card.CHALLENGER:             # a raised fist
        rr(12, 14, 17, 16, 4)           # the hand
        for x in (15, 20, 25):          # the fingers, cut into its back
            pygame.draw.line(art, (0, 0, 0, 0), (x, 15), (x, 20), 2)
        c(14, 12, 3)                    # the knuckles
        c(19, 12, 3)
        c(24, 12, 3)
        c(28, 12, 3)
        rr(6, 19, 7, 9, 3)              # the thumb across the front
        p([(14, 30), (28, 30), (26, 38), (16, 38)])   # the forearm
    elif card == Card.ODYSSEY:                # a boat sailing away
        p([(20, 4), (20, 24), (33, 24)])     # the sail
        l(20, 4, 20, 26, 2)             # the mast
        p([(6, 26), (34, 26), (28, 33), (12, 33)])   # the hull
        l(3, 35, 13, 35, 2)             # the waves it rides
        l(20, 35, 30, 35, 2)
        l(29, 35, 37, 35, 2)
    elif card == Card.MATRIX:                 # a marble inside the falling code
        # The card is about a marble buried in a locked square, and the film
        # image of "inside the grid" is columns of falling code, so the art is
        # three columns of dashes with the marble landing among them — the
        # dashes that would have crossed it are left out, so the marble reads
        # as INSIDE the code rather than in front of it.
        for col_x, lengths in ((7, (4, 6, 3)), (20, (6, 4, 7)), (33, (3, 5, 4))):
            y = 4
            for length in lengths:
                r(col_x - 2, y, 4, length)
                y += length + 4
        # The marble, with the column it sits in cut around it.
        pygame.draw.rect(art, (0, 0, 0, 0), (14, 12, 12, 12))
        c(20, 18, 6)
    elif card == Card.GATE:                   # a key passing under an arch
        # An archway (two posts and a lintel) with an open passage through it,
        # a key hanging off the left post and the marble mid-passage under the
        # lintel with a motion tick behind it: the card's whole rule is "a
        # marble carrying its key goes through the lock".
        r(4, 10, 4, 24)                 # post (left)
        r(32, 10, 4, 24)                # post (right)
        r(4, 6, 32, 4)                  # lintel
        # The key, hanging on the left post: a bow, a shaft and one tooth.
        c(11, 15, 4, 3)
        l(14, 15, 20, 15, 3)
        l(18, 16, 18, 20, 2)
        # The marble, passing through, with the tick of its motion behind it.
        c(27, 25, 6)
        l(19, 31, 25, 31, 2)
    elif card == Card.TRASH_CAN:              # a bin, lid on, ribs showing
        # A tapered bin: the lid across the top, the base narrower than the
        # brim, and two ribs down the body. The card pays for what the run
        # threw away, so the picture is the thing things are thrown into.
        r(5, 9, 30, 4)                  # lid
        r(16, 4, 8, 3)                  # handle
        l(9, 15, 12, 34, 3)             # body, left side
        l(31, 15, 28, 34, 3)            # body, right side
        l(11, 34, 29, 34, 3)            # base
        l(16, 18, 17, 30, 2)            # ribs
        l(24, 18, 23, 30, 2)
    elif card == Card.SMELLY_SOCKS:           # a pair of socks, and the stink
        # Two socks (a leg bending into a foot each) with stink lines rising off
        # them: the card pays chips and mult every run, and the smell is the
        # cost it charges. The pair is offset so it reads as two socks rather
        # than one shape at icon size.
        p([(5, 18), (14, 18), (14, 31), (20, 31), (20, 36), (5, 36)])
        p([(18, 14), (27, 14), (27, 27), (33, 27), (33, 32), (18, 32)])
        l(8, 12, 8, 7, 2)               # stink, off the left sock
        l(8, 7, 12, 4, 2)
        l(23, 9, 23, 5, 2)              # stink, off the right sock
        l(23, 5, 27, 2, 2)
    elif card == Card.BOUNTY:                 # a wanted poster, torn corner and all
        # The card pays cash for every foe the marble destroys, so the picture is
        # the poster that names the price: a sheet with its upper corner torn
        # away, a mug-shot square and "$" stamped at the foot.
        p([(6, 4), (30, 4), (34, 8), (34, 36), (6, 36)])   # the sheet, corner torn
        punch_rect(9, 7, 8, 9)          # the mug shot
        punch_rect(19, 8, 12, 2)        # the name line...
        punch_rect(19, 12, 9, 2)        # ...and the charge
        punch_rect(15, 20, 11, 2)       # the reward line, under which the "$"
        c(20, 29, 4)                    # the coin...
        punch_rect(19, 26, 2, 6)        # ...with the dollar's bar cut through...
        punch_rect(17, 28, 6, 2)
    elif card == Card.BLUNT_INSTRUMENT:       # a hammer head, dead weight
        # One blow that is not halved: a heavy head on a short haft, drawn blunt
        # and square so it reads as weight rather than as the Wrecking Ball's
        # breaking hammer (which is drawn with a claw).
        rr(6, 8, 28, 14, 2)             # the head
        r(17, 22, 6, 15)                # the haft
        r(13, 33, 14, 4)                # its butt
        punch_rect(10, 12, 4, 6)        # two notches, so the head reads as steel
        punch_rect(26, 12, 4, 6)
    elif card == Card.BATTERY:                # a cell, posts and a charge
        # Energy is the run's budget, and this is the only thing that raises it:
        # a cell with a post at each end, the level marks down one side and a
        # full bar of charge.
        r(14, 3, 12, 4)                 # the positive post
        rr(8, 7, 24, 29, 3)             # the body
        punch_rect(12, 12, 3, 19)       # the charge column, cut out of it
        punch_rect(17, 12, 3, 19)
        punch_rect(22, 12, 3, 19)
        punch_rect(8, 31, 24, 2)        # the seam above the floor
        r(17, 36, 6, 3)                 # the negative post
    elif card == Card.BULK_ORDER:             # a crate, split by its tape
        # Every pack keeps one more option while this is owned, so the picture is
        # the crate full of them: slats, a strap across the middle and the tape
        # over the seam.
        rr(5, 10, 30, 25, 2)            # the crate
        l(5, 17, 35, 17, 2)             # slats...
        l(5, 27, 35, 27, 2)
        r(18, 10, 4, 25)                # the strap over the seam
        punch_rect(18, 6, 4, 4)         # the tape's ends, standing proud
        punch_rect(18, 34, 4, 4)
    elif card == Card.PROSPECTOR:             # a gold pan with a nugget in it
        # The ball pack dealt one rung up: a shallow pan tilted in running water,
        # with the nuggets it has caught sitting in the bottom of it.
        p([(5, 20), (35, 20), (28, 33), (12, 33)])   # the pan
        punch_rect(11, 23, 18, 6)       # its hollow
        c(17, 27, 2)                    # a caught nugget...
        c(23, 25, 2)
        l(4, 15, 12, 19, 2)             # water running in (left)
        l(36, 15, 28, 19, 2)            # ...and out (right)
        l(20, 6, 20, 17, 2)             # the handle's riser
    elif card == Card.DEALER:                 # a hand of cards being dealt
        # The hand grows by one item a run: three cards fanned in a hand with a
        # fourth sliding off the top of the deck.
        rr(6, 18, 12, 18, 1)            # card (left)
        rr(13, 13, 12, 18, 1)           # card (middle)
        rr(20, 18, 12, 18, 1)           # card (right)
        l(26, 4, 33, 12, 2)             # the card being dealt...
        r(27, 11, 7, 10)                # ...standing on its corner
    elif card == Card.CONTRACTOR:             # a scaffold over a pit
        # One more structure a run: three poles and the boards across them, with
        # the hole being worked on underneath.
        l(9, 6, 9, 34, 2)               # left pole
        l(31, 6, 31, 34, 2)             # right pole
        l(9, 14, 31, 14, 2)             # top board...
        l(9, 24, 31, 24, 2)             # ...and the one below it
        punch_rect(14, 28, 12, 5)       # the opening being built over
    elif card == Card.MARBLE_BAG:             # a drawstring pouch of marbles
        # The tray a run starts with, two marbles richer: a pouch gathered at the
        # neck, its tie pulled tight and a few marbles showing at the mouth.
        p([(8, 17), (32, 17), (27, 35), (13, 35)])   # the pouch
        r(8, 16, 24, 3)                 # its neck
        l(13, 10, 27, 10, 2)            # the drawstring, pulled across...
        l(13, 10, 9, 5, 2)              # ...and its two ends
        l(27, 10, 31, 5, 2)
        c(16, 25, 2)                    # marbles in the body of the pouch
        c(24, 25, 2)
        c(20, 30, 2)
    elif card == Card.ATTRITION:              # a marble worn down to a pebble
        # The run's spent marbles, ground away one by one: a marble with a bite
        # taken out of it, chippings falling away beneath.
        c(19, 17, 10, 3)                # the marble, its edge worn thin
        punch_circle(28, 12, 5)         # the bite taken out of it
        c(13, 30, 2)                    # the chippings
        c(21, 33, 2)
        c(27, 28, 2)
    elif card == Card.TINKERER:               # a wrench over a bolt
        # The first tool use of a run costs nothing: a spanner round a nut, with
        # the little spark of a job done.
        l(14, 26, 28, 12, 4)            # the handle
        c(29, 10, 7, 3)                 # the jaw...
        punch_circle(29, 10, 3)         # ...open round a bolt
        c(29, 10, 1)                    # the bolt itself
        l(9, 8, 13, 12, 2)              # the spark
        l(8, 14, 12, 15, 2)
    elif card == Card.WHOLESALER:             # a price tag cut in half
        # Size upgrades for less: a tag on a string with its old price struck out
        # and the cut written under it.
        p([(8, 8), (30, 8), (34, 13), (30, 30), (8, 30)])   # the tag
        punch_circle(13, 13, 2)         # its punch hole
        l(16, 20, 28, 20, 2)            # the struck-out old price...
        l(16, 20, 24, 26, 2)            # ...diagonal through
        l(22, 26, 30, 26, 2)            # the new one, shorter
        l(24, 4, 28, 8, 2)              # the string
    elif card == Card.SHOPKEEPER:             # an awning over a counter
        # The Shop structure's counter, open for business: a striped awning, the
        # counter under it and a coin on the top.
        p([(4, 8), (36, 8), (32, 17), (8, 17)])      # the awning
        punch_rect(14, 8, 3, 9)         # its stripes, cut out of it
        punch_rect(23, 8, 3, 9)
        r(6, 22, 28, 5)                 # the counter top
        r(10, 27, 4, 9)                 # its legs...
        r(26, 27, 4, 9)
        c(20, 28, 3)                    # a coin, paid
    elif card == Card.CONNOISSEUR:            # a marble under a loupe
        # Rarity, appraised: a loupe held over a marble, the glass ringed and its
        # handle angled away.
        c(17, 16, 9, 3)                 # the lens...
        c(17, 16, 6)                    # ...its glass
        l(23, 22, 32, 33, 4)            # the handle
        c(30, 28, 2)                    # a marble being looked at
    elif card == Card.ANCHOR:                 # an anchor on its chain
        # Nothing moves while this is down: a stock, a shank and the two flukes,
        # with the chain run up out of the top of it.
        c(20, 8, 3, 2)                  # the ring
        r(19, 11, 3, 17)                # the shank
        r(11, 16, 18, 3)                # the stock
        p([(8, 30), (13, 24), (18, 30), (14, 30), (8, 34)])    # fluke (left)
        p([(32, 30), (27, 24), (22, 30), (26, 30), (32, 34)])  # fluke (right)
        punch_circle(20, 8, 1)          # the ring's hole
    elif card == Card.SATORU_GOJO:            # a blindfold, and an infinity of marbles
        # Domain Expansion: INFINITE MARBLES. The white-haired sorcerer's spiked
        # hair, his blindfold across the eyes, and the two rings of the infinity
        # he opens under it -- the marbles never run out.
        p([(7, 16), (11, 4), (16, 13), (20, 2), (24, 13), (29, 4), (33, 16)])
        r(6, 16, 28, 5)                 # the blindfold over his eyes
        c(13, 29, 6, 2)                 # the infinity's two rings...
        c(27, 29, 6, 2)                 # ...drawn as marbles
    elif card == Card.COMPULSIVE_GAMBLER:     # a die, and the arrow that goes round
        # AGAIN! AGAIN! AGAIN!: one more roll of the die, and the two arrows
        # chasing each other round it -- the card that keeps handing you another
        # go.
        r(9, 9, 22, 22)                 # the die's face
        punch_circle(15, 15, 2)         # one pip...
        punch_circle(25, 15, 2)         # ...two...
        punch_circle(20, 20, 2)         # ...three...
        punch_circle(15, 25, 2)         # ...four...
        punch_circle(25, 25, 2)         # ...five
        _arc(3, 3, 34, 34, 100, 200)    # the arrow round the die...
        p([(3, 20), (8, 15), (8, 25)])  # ...and its head
    elif card == Card.THE_ONE_DIE:            # one die, one pip, rolled for ever
        # rerolling dice since 13,800,000,000 BCE: a hollow die showing its one
        # pip, with the two rolls that came before it fading off to the corner —
        # the same throw, over and over.
        rr(14, 6, 20, 20, 4)            # the die's face
        c(24, 16, 3.5)                  # the one
        c(9, 29, 2)                     # ...the roll before it...
        c(4, 34, 1)                     # ...and the one before that
    elif card == Card.TIME_MACHINE:           # an hourglass, keeping another item
        r(7, 4, 26, 4)                  # top frame
        r(7, 32, 26, 4)                 # bottom frame
        p([(11, 8), (29, 8), (20, 18)])  # upper glass
        p([(11, 32), (29, 32), (20, 22)])  # lower glass
        r(19, 17, 2, 6)                 # falling sand
        p([(13, 31), (27, 31), (20, 25)])  # sand pile
    elif card == Card.DIRECTORS_CUT:          # a film clapperboard
        # A slate with its hinged clapper raised and the striped cut across it:
        # the card that cuts the roll straight to the finish.
        p([(5, 10), (35, 4), (36, 10), (6, 17)])   # the raised clapper
        r(5, 17, 30, 17)                           # the slate
        l(11, 20, 29, 20, 2)                       # writing lines
        l(11, 24, 25, 24, 2)
        l(11, 28, 29, 28, 2)
        l(12, 12, 15, 15, 2)                       # stripes on the clapper
        l(20, 10, 23, 13, 2)
        l(28, 9, 31, 12, 2)
    elif card == Card.ABS_CARD:               # absolute-value bars and a power
        l(8, 6, 8, 34, 3)                       # left bar
        l(20, 6, 20, 34, 3)                     # middle bar
        l(32, 6, 32, 34, 3)                     # right bar
        l(11, 24, 17, 16, 2)                    # the x
        l(17, 24, 11, 16, 2)
        l(24, 24, 29, 16, 2)                    # the little exponent
        l(29, 24, 24, 16, 2)
        c(35, 12, 1.5)
    return _art_result(art)


# COMMENTED OUT with the conditions: the cached-art and drawing wrappers for
# the named conditions above.
#
# def _named_condition_art(condition):
#     """The cached 40x40 art icon for a named condition (None when unknown)."""
#     if condition not in Condition.NAMES:
#         return None
#     art = _ICON_ART_CACHE.get(("cond", condition))
#     if art is None:
#         art = _build_named_condition_art(condition)
#         _ICON_ART_CACHE[("cond", condition)] = art
#     return art


# How to rebuild an item's icon art bigger: id of the cached 40px art -> (that
# art, a builder(scale)). Registered as each icon is first built (see
# _cached_item_art / _whole_card_art / _action_art) and read by _icon_art_at.
_ICON_ART_BUILDERS = {}
# Icons rebuilt at a zoomed board's resolution: (art id, kind, size) -> (art,
# picture). Holds the art beside the picture so its id cannot be reused.
_ICON_ART_SCALED = {}
_ICON_ART_SCALED_LIMIT = 128
# The biggest an icon is rasterised at, in pixels per side: the zoom has no
# limit, so a very close zoom would otherwise rebuild a small drawing at an
# enormous size. Past this the capped raster is stretched to the size the icon
# stands for (see _blit_icon_art).
ICON_PIXEL_LIMIT = 512


def _register_art_builder(art, builder):
    """Remember how to rebuild ``art`` at another scale (see _icon_art_at)."""
    _ICON_ART_BUILDERS[id(art)] = (art, builder)


def _icon_art_at(art, pixels):
    """The icon ``art`` rasterised for a ``pixels``-square on a zoomed board.

    The 40px art is a small drawing; scaling it up is what made zoomed-in icons
    look grainy, so the icon is REBUILT at a master scale that covers the size
    it is shown at (see _art_canvas) and only then scaled to the exact pixel
    size. Cached per size, since the zoom is continuous; capped at
    ICON_PIXEL_LIMIT pixels a side.
    """
    pixels = max(1, min(ICON_PIXEL_LIMIT, int(pixels)))
    key = (id(art), "pixels", pixels)
    entry = _ICON_ART_SCALED.get(key)
    if entry is not None and entry[0] is art:
        return entry[1]
    known = _ICON_ART_BUILDERS.get(id(art))
    if known is None or known[0] is not art:
        picture = pygame.transform.smoothscale(art, (pixels, pixels))
    else:
        builder = known[1]
        master_scale = 1.0
        while GRID_SIZE * master_scale < pixels:
            master_scale *= 2.0
        master_key = (id(art), "master", master_scale)
        master = _ICON_ART_SCALED.get(master_key)
        if master is None or master[0] is not art:
            master = (art, builder(master_scale))
            _ICON_ART_SCALED[master_key] = master
        picture = master[1]
        if picture.get_width() != pixels:
            picture = pygame.transform.smoothscale(picture, (pixels, pixels))
    if len(_ICON_ART_SCALED) >= _ICON_ART_SCALED_LIMIT:
        _ICON_ART_SCALED.clear()
    _ICON_ART_SCALED[key] = (art, picture)
    return picture


def _whole_card_art(card):
    """The cached 40x40 art icon for an indivisible whole card."""
    art = _ICON_ART_CACHE.get(("card", card))
    if art is None:
        art = _build_whole_card_art(card)
        _ICON_ART_CACHE[("card", card)] = art
        _register_art_builder(art,
                              lambda scale=1.0: _build_whole_card_art(card, scale))
    return art


def _action_art(action):
    """The cached 40x40 art icon for an action (None when unknown)."""
    if action not in Action.NAMES:
        return None
    art = _ICON_ART_CACHE.get(("action", action))
    if art is None:
        art = _build_action_art(action)
        _ICON_ART_CACHE[("action", action)] = art
        _register_art_builder(art,
                              lambda scale=1.0: _build_action_art(action, scale))
    return art


def _draw_action_icon(surface, action, center, size):
    """Blit an action's icon (scaled) onto ``surface``; False when unknown."""
    art = _action_art(action)
    if art is None or art.get_bounding_rect().width == 0:
        return False
    return _blit_icon_art(surface, art, center, size)


def _blit_icon_art(surface, art, center, size):
    """Blit a cached 40x40 art icon, scaled to ``size``, centered on surface.

    On a zoomed board (a scaled_canvas.ScaledCanvas) the icon is rebuilt at the
    size the window shows it (see _icon_art_at) and blitted at its own
    resolution, rather than enlarging the 40px drawing.
    """
    if art is None:
        return False
    if isinstance(surface, scaled_canvas.ScaledCanvas):
        wanted = max(1, round(size * surface.scale))
        pixels = _icon_art_at(art, wanted)
        if pixels.get_width() == wanted:
            surface.blit_pixels_centered(pixels, center)
        else:
            # A zoom so close the icon was capped (see ICON_PIXEL_LIMIT): it is
            # stretched to the world pixels it stands for.
            surface.blit_layer_centered(pixels, (size, size), center)
        return True
    scaled = pygame.transform.smoothscale(art, (size, size))
    surface.blit(scaled, scaled.get_rect(center=center))
    return True


# COMMENTED OUT with the conditions: the named-condition icon blitter and the
# condition-tile center art (a mini shape/effect, or the named icon above).
#
# def _draw_named_condition_icon(surface, condition, center, size):
#     """Blit a named condition's name-based icon (scaled) onto ``surface``."""
#     return _blit_icon_art(surface, _named_condition_art(condition),
#                           center, size)


def _cached_item_art(key, build):
    """The cached 40x40 art for one item value, built on first use.

    ``build(scale)`` draws the icon at that scale (see _art_canvas): the 40px
    version is cached here, and the builder is remembered so a zoomed board can
    rebuild the icon at the size it shows it at (see _icon_art_at).
    """
    art = _ICON_ART_CACHE.get(key)
    if art is None:
        art = build()
        _ICON_ART_CACHE[key] = art
        _register_art_builder(art, build)
    return art


def _tool_art(tool):
    """The 40x40 icon art for a tool, or None for a value with no art."""
    if tool not in Tool.NAMES:
        return None
    return _cached_item_art(("tool", tool),
                            lambda scale=1.0: _build_tool_art(tool, scale))


def _build_tool_art(tool, scale=1.0):
    """Draw a tool's icon: what the tool IS, not its verb's letter.

    A tool used to wear one letter (d / r / f / b / k / m). Each now shows its
    own picture -- a spade, a torch, a screwdriver, a hammer, a brick and a lit
    match -- drawn in WHITE because a tool's tile is a saturated colour (see
    draw_tool).
    """
    art = _art_canvas(scale)
    c, r, _rr, l, p, _arc = _icon_art_drawers(art, WHITE)

    def punch(x, y, w, h):
        pygame.draw.rect(art, (0, 0, 0, 0), (x, y, w, h))

    if tool == Tool.SHOVEL:                   # a spade: grip, shaft, blade
        r(12, 2, 16, 4)                       # the grip
        r(18, 6, 4, 13)                       # the shaft
        p([(6, 19), (34, 19), (34, 25), (20, 38), (6, 25)])   # the blade
        punch(18, 23, 4, 9)                   # the blade's slot
    elif tool == Tool.FLASHLIGHT:             # a torch throwing a cone of light
        r(3, 15, 9, 10)                       # the body
        p([(12, 11), (21, 11), (21, 29), (12, 29)])   # the head
        p([(22, 14), (37, 4), (37, 36), (22, 26)])    # the beam
    elif tool == Tool.SCREWDRIVER:            # a handle, a shaft, a flat tip
        pygame.draw.rect(art, WHITE, (12, 2, 16, 14), border_radius=5)
        l(20, 16, 20, 32, 4)                  # the shaft
        r(15, 32, 10, 6)                      # the tip
    elif tool == Tool.HAMMER:                 # a hammer with a claw
        r(5, 6, 22, 10)                       # the head
        p([(27, 6), (37, 11), (27, 16)])      # the claw
        l(16, 16, 16, 37, 5)                  # the handle
    elif tool == Tool.BRICK:                  # a brick, its mortar punched out
        r(4, 11, 32, 18)
        punch(4, 19, 32, 3)                   # the course line
        punch(15, 11, 3, 8)                   # a joint above the course
        punch(26, 22, 3, 7)                   # a joint below it
    elif tool == Tool.MATCH:                  # a match, its head alight
        l(13, 21, 27, 37, 3)                  # the stick
        c(12, 15, 6)                          # the head
        l(4, 7, 1, 4, 2)                      # sparks
        l(19, 4, 22, 1, 2)
        l(4, 13, 1, 11, 2)
    elif tool == Tool.GLOWSTICK:              # a bent tube, snapping bright
        l(9, 32, 27, 14, 6)                   # the tube
        c(29, 12, 6)                          # the lit end
        l(16, 6, 13, 2, 2)                    # rays
        l(36, 22, 39, 20, 2)
        l(33, 4, 33, 1, 2)
    elif tool == Tool.PRY_BAR:                # a bar with a hooked claw
        l(13, 33, 30, 9, 5)                   # the shaft
        p([(30, 9), (38, 3), (36, 12), (32, 15)])   # the hook
        p([(13, 33), (7, 39), (4, 34), (9, 28)])    # the wedge
    elif tool == Tool.CHISEL:                 # a bevelled blade on a handle
        p([(10, 4), (30, 4), (25, 20), (15, 20)])   # the blade
        r(17, 20, 6, 6)                       # the neck
        pygame.draw.rect(art, WHITE, (12, 26, 16, 12), border_radius=4)
        l(15, 8, 25, 8, 2)                    # the bevel
    elif tool == Tool.GILDING_CLOTH:          # a folded cloth and a sparkle
        p([(3, 30), (10, 20), (19, 26), (28, 16), (36, 22), (36, 34), (3, 34)])
        p([(28, 3), (30, 10), (37, 12), (30, 14), (28, 21), (26, 14),
           (19, 12), (26, 10)])               # the shine
    elif tool == Tool.WRECKING_BAR:           # a heavy bar splitting a wall
        l(10, 36, 26, 8, 6)                   # the bar
        p([(26, 8), (36, 2), (37, 12), (30, 16)])   # the split claw
        l(4, 8, 9, 12, 2)                     # cracks in what it hit
        l(9, 12, 4, 17, 2)
        l(2, 16, 7, 19, 2)
    elif tool == Tool.MULTI_TOOL:             # one handle, three tools out
        pygame.draw.rect(art, WHITE, (17, 22, 6, 16), border_radius=3)
        p([(20, 4), (26, 20), (14, 20)])      # a blade
        l(30, 8, 24, 20, 3)                   # a screwdriver
        l(8, 12, 16, 20, 3)                   # a saw
        c(20, 20, 4)                          # the pivot
    elif tool == Tool.DIRT:                   # a lump of soil, clods and all
        p([(3, 32), (8, 20), (16, 15), (25, 18), (33, 25), (37, 32)])
        c(12, 27, 3)                          # clods
        c(24, 24, 3)
        c(30, 29, 2)
    elif tool == Tool.DRILL:                  # a drill body over its bit
        pygame.draw.rect(art, WHITE, (6, 8, 20, 12), border_radius=3)
        r(26, 11, 8, 6)                       # the chuck
        l(20, 20, 20, 34, 4)                  # the bit
        p([(16, 34), (24, 34), (20, 38)])     # its point
        l(9, 23, 15, 27, 3)                   # the handle
    elif tool == Tool.PICKAXE:                # a curved head on a shaft
        _arc(4, 2, 32, 26, 20, 160, 5)        # the pick head
        l(20, 12, 20, 37, 4)                  # the handle
    elif tool == Tool.SPARK:                  # a struck spark
        p([(20, 3), (24, 16), (37, 20), (24, 24), (20, 37), (16, 24),
           (3, 20), (16, 16)])
        l(6, 6, 2, 2, 2)                      # the struck splinters
        l(34, 6, 38, 2, 2)
    elif tool == Tool.VODKA:                  # a bottle, neck and label
        r(17, 2, 6, 8)                        # the neck
        pygame.draw.rect(art, WHITE, (11, 10, 18, 26), border_radius=4)
        pygame.draw.rect(art, (0, 0, 0, 0), (14, 18, 12, 6))   # the label gap
    elif tool == Tool.SHEER_LUCK:             # a lucky die showing a five
        pygame.draw.rect(art, WHITE, (4, 4, 32, 32), 4, border_radius=8)
        c(12, 12, 3)                          # the pips: 1, 2, 3, 4 and 5
        c(28, 12, 3)
        c(20, 20, 3)
        c(12, 28, 3)
        c(28, 28, 3)
    elif tool == Tool.GOLDEN:                 # a star
        p([(20, 3), (25, 14), (37, 15), (28, 23), (31, 36),
           (20, 29), (9, 36), (12, 23), (3, 15), (15, 14)])
    elif tool == Tool.DIAMOND:                # a cut gem
        p([(10, 5), (30, 5), (36, 15), (20, 36), (4, 15)])
        l(10, 5, 16, 15, 2)
        l(30, 5, 24, 15, 2)
        l(4, 15, 36, 15, 2)
    elif tool == Tool.NEGATIVE:               # a barred circle
        pygame.draw.circle(art, WHITE, (20, 20), 14, 5)
        l(10, 30, 30, 10, 4)
    elif tool == Tool.VERSION_2:              # the numeral 2
        l(9, 10, 29, 10, 5)
        l(29, 10, 31, 19, 5)
        l(31, 19, 9, 32, 5)
        l(9, 32, 32, 32, 5)
    elif tool == Tool.REUSABLE:               # an infinity loop
        pygame.draw.circle(art, WHITE, (13, 20), 8, 4)
        pygame.draw.circle(art, WHITE, (27, 20), 8, 4)
    elif tool == Tool.TOKEN:                  # a kept coin
        pygame.draw.circle(art, WHITE, (20, 20), 14, 5)
        c(20, 20, 5)
        r(18, 3, 4, 5)
    return _art_result(art)


def _passive_art(passive):
    """The 40x40 icon art for a passive item, or None for a value with no art."""
    if passive not in Passive.NAMES:
        return None
    return _cached_item_art(("passive", passive),
                            lambda scale=1.0: _build_passive_art(passive, scale))


def _build_passive_art(passive, scale=1.0):
    """Draw a passive item's icon: a poured slab, aggregate and all.

    Black ink, because a passive's tile is the pale grey of its material (see
    draw_passive).
    """
    art = _art_canvas(scale)
    c, _r, rr, l, _p, _arc = _icon_art_drawers(art)
    if passive == Passive.CONCRETE:
        rr(4, 9, 32, 22, 3)                   # the slab
        c(12, 17, 2)                          # the aggregate
        c(27, 15, 2)
        c(19, 25, 2)
        c(30, 24, 1)
        l(8, 21, 14, 26, 2)                   # a crack across it
        l(14, 26, 17, 22, 2)
    return _art_result(art)


def _pack_art(pack_type):
    """The 40x40 icon art for a pack type, or None for a value with no art."""
    if isinstance(pack_type, str):
        return _cached_item_art(
            ("markerpackart", pack_type),
            lambda scale=1.0: _build_marker_pack_art(pack_type, scale))
    if pack_type not in Pack.NAMES:
        return None
    return _cached_item_art(("packart", pack_type),
                            lambda scale=1.0: _build_pack_art(pack_type, scale))


def _build_marker_pack_art(pack_type, scale=1.0):
    """What a BALL or MARBLE pack holds: a marble, and a fan of them for a ball.

    Neither is a shelf pack (see items.OfferPack), so neither has a row in the
    Pack tables: a marble pack holds one marble of its own tier, and a ball pack
    a choice of marbles of any rarity — drawn as a fan of them.
    """
    art = _art_canvas(scale)
    c, _r, rr, l, _p, _arc = _icon_art_drawers(art, WHITE)
    if pack_type == "ball":
        for index, cx in enumerate((10, 20, 30)):
            c(cx, 12 if index != 1 else 8, 5, 2)
        rr(6, 18, 28, 16, 3)
    else:
        c(20, 20, 9, 2)
        l(20, 11, 20, 20, 2)
    return _art_result(art)


def _build_pack_art(pack_type, scale=1.0):
    """Draw what a pack HOLDS: the one thing its bundle's letter used to say.

    The bundle and its band are the type's colour (see draw_pack_bundle); the
    icon on the box says what is inside -- shapes, effects, scorers, parts,
    blocks, cards, actions, resource points, anything at all, or tools.
    """
    art = _art_canvas(scale)
    c, r, rr, l, p, _arc = _icon_art_drawers(art, WHITE)
    if pack_type == Pack.SHAPE:               # a square and a circle
        rr(5, 8, 15, 15, 3)
        c(26, 26, 8, 3)
    elif pack_type == Pack.EFFECT:            # a spark
        p([(20, 3), (24, 16), (37, 20), (24, 24), (20, 37), (16, 24),
           (3, 20), (16, 16)])
    elif pack_type == Pack.SCORER:            # a starred tile
        p([(20, 3), (31, 14), (35, 28), (20, 37), (5, 28), (9, 14)])
        c(20, 20, 4)
    elif pack_type == Pack.PART:              # a gear
        c(20, 20, 9, 4)
        r(17, 2, 6, 7)
        r(17, 31, 6, 7)
        r(2, 17, 7, 6)
        r(31, 17, 7, 6)
    elif pack_type == Pack.BLOCK:             # a block with a corner cut
        p([(6, 6), (24, 6), (34, 16), (34, 34), (6, 34)])
        l(6, 6, 24, 6, 3)
    elif pack_type == Pack.CARD:              # two cards, fanned
        pygame.draw.rect(art, WHITE, (5, 9, 19, 26), 3, border_radius=3)
        pygame.draw.rect(art, WHITE, (17, 5, 19, 26), 3, border_radius=3)
    elif pack_type == Pack.RESOURCE:          # a cut gem
        p([(20, 4), (33, 15), (20, 36), (7, 15)])
        l(7, 15, 33, 15, 2)
        l(20, 4, 20, 36, 2)
    elif pack_type == Pack.RANDOM:            # a die
        rr(6, 6, 28, 28, 3)
        c(13, 13, 3)
        c(27, 13, 3)
        c(20, 20, 3)
        c(13, 27, 3)
        c(27, 27, 3)
    elif pack_type == Pack.TOOL:              # a wrench
        c(12, 28, 9, 5)
        p([(9, 21), (3, 15), (3, 5), (11, 3), (16, 9), (21, 15)])
        l(17, 23, 30, 10, 5)
        c(31, 8, 6, 4)
    # COMMENTED OUT with the modifier pack (user request: "remove modifier pack
    # and reliquary").
    # elif pack_type == Pack.MODIFIER:          # a plus with four marks around it
    #     r(17, 8, 6, 24)
    #     r(8, 17, 24, 6)
    #     for px, py in ((7, 7), (33, 7), (7, 33), (33, 33)):
    #         c(px, py, 2)
    return _art_result(art)


def _scorer_art(scorer):
    """The 40x40 icon art for a scorer, or None for a value with no art.

    The three run roles have faces of their own (a marble, a checkerboard, a
    plain tile), so they have no art here.
    """
    if scorer not in Scorer.NAMES or scorer in (Scorer.NONE, Scorer.START,
                                                Scorer.FINISH):
        return None
    return _cached_item_art(("scorerart", scorer),
                            lambda scale=1.0: _build_scorer_art(scorer, scale))


def _build_scorer_art(scorer, scale=1.0):
    """Draw a scorer's icon: WHAT IT PAYS, as a small white drawing.

    A scorer component used to be a plain colour tile -- the colour is still its
    own (see Scorer.color), and the mark on top says which scorer it is, so two
    scorers that sit near each other in hue are still told apart in the shop, on
    the board and in the collection.
    """
    art = _art_canvas(scale)
    c, r, rr, l, p, arc = _icon_art_drawers(art, WHITE)
    if scorer == Scorer.CHIPS_ADD:            # a coin with a plus
        c(20, 20, 14, 3)
        r(18, 11, 4, 18)
        r(11, 18, 18, 4)
    elif scorer == Scorer.MULT_ADD:           # an up arrow
        p([(20, 4), (34, 21), (26, 21), (26, 36), (14, 36), (14, 21), (6, 21)])
    elif scorer == Scorer.MULT_MUL:           # a times sign
        l(9, 9, 31, 31, 6)
        l(31, 9, 9, 31, 6)
    elif scorer == Scorer.QUICK:              # speed chevrons
        p([(3, 8), (15, 20), (3, 33), (9, 33), (21, 20), (9, 8)])
        p([(18, 8), (30, 20), (18, 33), (24, 33), (36, 20), (24, 8)])
    elif scorer == Scorer.CASH:               # a banknote
        rr(3, 10, 34, 20, 3)
        c(20, 20, 6, 3)
        l(8, 20, 8, 20, 3)
    elif scorer == Scorer.SHARP:              # a blade
        p([(6, 31), (30, 5), (36, 11), (12, 37)])
        l(9, 31, 13, 35, 2)
    elif scorer == Scorer.PARTS:              # a gear
        c(20, 20, 9, 4)
        r(17, 2, 6, 7)
        r(17, 31, 6, 7)
        r(2, 17, 7, 6)
        r(31, 17, 7, 6)
    elif scorer == Scorer.SHREDS:             # torn strips
        p([(6, 6), (14, 6), (13, 34), (5, 34)])
        p([(17, 6), (25, 6), (24, 34), (16, 34)])
        p([(28, 6), (36, 6), (35, 34), (27, 34)])
    elif scorer == Scorer.RUBBLE:             # a heap of stones
        p([(4, 34), (12, 20), (20, 34)])
        p([(14, 34), (24, 14), (33, 34)])
        c(30, 30, 4)
    elif scorer == Scorer.RANDOM:             # a die
        rr(6, 6, 28, 28, 3)
        c(13, 13, 3)
        c(27, 13, 3)
        c(20, 20, 3)
        c(13, 27, 3)
        c(27, 27, 3)
    elif scorer == Scorer.EFFECTIVE:          # two sparkles
        p([(16, 3), (19, 15), (31, 18), (19, 21), (16, 33), (13, 21),
           (1, 18), (13, 15)])
        p([(30, 24), (32, 31), (38, 33), (32, 35), (30, 41), (28, 35),
           (22, 33), (28, 31)])
    elif scorer == Scorer.FRESH:              # a broom
        l(28, 4, 16, 22, 5)                   # the handle
        p([(6, 22), (20, 26), (16, 38), (2, 34)])   # the head
        l(10, 30, 8, 36, 2)                   # bristles
        l(15, 31, 14, 37, 2)
    elif scorer == Scorer.PICKY:              # a funnel
        p([(4, 6), (36, 6), (24, 20), (24, 36), (16, 36), (16, 20)])
    elif scorer == Scorer.VOYAGER:            # a compass needle
        p([(20, 4), (26, 20), (20, 36), (14, 20)])
        c(20, 20, 3)
    elif scorer == Scorer.SATANIC:            # horns
        p([(4, 20), (10, 4), (18, 18)])
        p([(36, 20), (30, 4), (22, 18)])
        l(8, 26, 32, 26, 4)
        l(12, 32, 28, 32, 4)
    elif scorer == Scorer.SUMMIT:             # a mountain
        p([(2, 34), (16, 8), (26, 24), (32, 14), (38, 34)])
        l(16, 8, 12, 20, 2)
    elif scorer == Scorer.AIRBALL:            # a ball on a puff of air
        c(20, 8, 6)
        arc(6, 18, 14, 14, 0, 180, 3)
        arc(20, 18, 14, 14, 0, 180, 3)
        arc(13, 24, 14, 14, 0, 180, 3)
    elif scorer == Scorer.SEED:               # a sprout
        l(20, 20, 20, 38, 3)                  # the stem
        p([(20, 22), (8, 14), (8, 24)])       # a leaf
        p([(20, 16), (32, 8), (32, 18)])      # the other leaf
    elif scorer == Scorer.DRILL:              # a drill bit
        p([(10, 4), (30, 4), (20, 38)])
        l(12, 10, 28, 10, 2)
        l(14, 18, 26, 18, 2)
        l(16, 26, 24, 26, 2)
    elif scorer == Scorer.LUCKY:              # a four-leaf clover
        c(13, 13, 8)
        c(27, 13, 8)
        c(13, 27, 8)
        c(27, 27, 8)
        l(20, 20, 24, 34, 3)
    elif scorer == Scorer.ROOMY:              # a grid of squares
        rr(4, 4, 14, 14, 3)
        rr(22, 4, 14, 14, 3)
        rr(4, 22, 14, 14, 3)
        rr(22, 22, 14, 14, 3)
    elif scorer == Scorer.RALLY:              # a flag
        l(10, 4, 10, 37, 4)                   # the pole
        p([(12, 6), (34, 13), (12, 21)])      # the pennant
    elif scorer == Scorer.ECHO:               # rings echoing out
        arc(9, 9, 22, 22, 300, 240, 3)
        arc(5, 5, 30, 30, 300, 240, 3)
        c(20, 20, 4)
    elif scorer == Scorer.POWERLINE:          # a lightning bolt
        p([(24, 3), (9, 22), (18, 22), (14, 37), (31, 16), (21, 16)])
    elif scorer == Scorer.FRONTIER:           # a fence
        l(6, 14, 34, 14, 4)
        l(6, 26, 34, 26, 4)
        r(8, 6, 5, 28)
        r(23, 6, 5, 28)
    elif scorer == Scorer.GILDED:             # a coin with a shine
        c(18, 22, 12, 3)
        p([(30, 4), (33, 12), (40, 15), (33, 18), (30, 26), (27, 18),
           (20, 15), (27, 12)])
    elif scorer == Scorer.BOMB:               # a bomb, fuse lit
        c(18, 24, 12)                         # the body
        r(22, 8, 4, 8)                        # the neck
        l(24, 8, 32, 2, 3)                    # the fuse
        c(33, 3, 3)                           # the spark
    elif scorer == Scorer.CLUSTER:            # a cluster of blocks
        r(4, 4, 12, 12)
        r(24, 4, 12, 12)
        r(4, 24, 12, 12)
        r(24, 24, 12, 12)
        c(20, 20, 4)
    elif scorer == Scorer.COLOSSUS:           # something far bigger than it looks
        c(20, 20, 16, 3)
        c(20, 20, 5)
        l(2, 20, 38, 20, 1)
        l(20, 2, 20, 38, 1)
    elif scorer == Scorer.UNDERTAKER:         # a gravestone
        p([(8, 36), (8, 14), (20, 4), (32, 14), (32, 36)])
        l(20, 14, 20, 28, 3)
        l(13, 20, 27, 20, 3)
    elif scorer == Scorer.DEBT:               # a coin with a minus
        c(20, 20, 14, 3)
        r(11, 18, 18, 4)
    elif scorer == Scorer.PACKED:             # a bag, full
        rr(6, 14, 28, 22, 3)
        arc(12, 2, 16, 20, 0, 180, 3)
        l(14, 20, 14, 30, 3)
        l(26, 20, 26, 30, 3)
    elif scorer == Scorer.WHISTLE:            # a pea whistle
        c(14, 26, 11, 3)                      # the barrel
        c(14, 26, 4)                          # the pea
        r(25, 23, 12, 7)                      # the mouthpiece
        c(9, 9, 6, 3)                         # the lanyard ring
    return _art_result(art)


def _draw_whole_card_icon(surface, card, center, size):
    """Blit an indivisible whole card's name-based icon onto ``surface``."""
    return _blit_icon_art(surface, _whole_card_art(card), center, size)


# COMMENTED OUT with the conditions: the condition-tile center art. A tile used
# to show a mini shape/effect (a collision condition) or the named condition's
# icon; the mini shape/effect drawer survives as _draw_condition_mini, which a
# match-group card uses for its own icon.
#
# def _draw_condition_center(screen, condition, rect):
#     """A condition tile's center art: a mini image of the shape/effect a
#     collision condition acts on, or a name-based icon for the named ones (the
#     Joker's jester hat, the Pillar condition's pillar, ...)."""
#     shape = condition_shape(condition)
#     effect = condition_effect(condition)
#     if shape is None and effect is None:
#         if _draw_named_condition_icon(
#                 screen, condition, center=rect.center,
#                 size=max(6, int(rect.width * 0.66))):
#             return
#         glyph = font("tile").render(condition_glyph(condition), True, BLACK)
#         screen.blit(glyph, glyph.get_rect(center=rect.center))
#         return
#     _draw_condition_mini(screen, shape=shape, effect=effect,
#                          center=rect.center, size=max(6, int(rect.width * 0.66)))


def _draw_match_group_mini(screen, group, center, size):
    """Draw a match group's art: a mini shape (its first member) or effect.

    The group is what the card triggers on, so it is what the card's face
    shows, exactly as a splittable card used to show its condition. A shape
    group draws its FIRST member as the plain-block silhouette (a Pipe group
    shows a pipe; the other members are named in the card's text), and the
    No Shape group draws nothing at all, so the caller falls back to the card's
    letter glyph.
    """
    kind, values = group
    if kind == "effect":
        _draw_condition_mini(screen, shape=None, effect=values[0],
                             center=center, size=size)
        return True
    if values == (Shape.NONE,):
        return False
    _draw_condition_mini(screen, shape=values[0], effect=None,
                         center=center, size=size)
    return True


def _draw_card_icon(screen, value, rect):
    """Draw a card's center art.

    A match-group card shows its GROUP's icon: a mini image of the first shape
    in the group, or of the effect it triggers on (see _draw_match_group_mini).
    Every card that is not built on a group (ERR 404, Blueprint, Showman, ...
    the Essence card's stoppered vial) shows its own name-based icon, and only
    an id with no art at all falls back to its letter glyph.
    """
    icon = card_icon_rect(rect)
    meta = match_group_card_meta(value)
    if meta is not None:
        group, _scorer = meta
        if _draw_match_group_mini(screen, group, center=icon.center,
                                  size=icon.width):
            return
    if _draw_whole_card_icon(screen, value, center=icon.center,
                             size=icon.width):
        return
    glyph = font("glyph").render(
        Card.GLYPHS.get(value, "?"), True, BLACK)
    screen.blit(glyph, glyph.get_rect(center=icon.center))


def draw_card(screen, item, rect, selected=False):
    """Draw a card as a mini playing card.

    A colored face with a center art (a shape/effect icon for shape/effect
    cards, or a letter glyph) and a BORDER IN THE CARD'S RARITY COLOUR (see
    components.Rarity — grey for the common match-group cards, gold for a
    legendary whole card), plus a green outline when the card is selected. The
    face is components.Card.face_color, which moves a colour that is too close
    to that border aside so the border still reads.

    A card the Shuffled trial has flipped (see CardItem.flipped) is drawn the
    same way, upside down: drawn to its own surface and turned as one piece, so
    the face, its rarity border and its icon all turn over together.

    A card that is NEGATIVE wears the negative look too (see draw_item_tile),
    turned over with the rest of it when the card is face down.
    """
    if getattr(item, "flipped", False):
        box = pygame.Rect(0, 0, *rect.size)
        if isinstance(screen, scaled_canvas.ScaledCanvas):
            # The turned-over face is painted at the zoom's own resolution and
            # only then rotated, so the turned card is as sharp as an upright one.
            face, layer = screen.layer(rect.size)
            _draw_card_face(layer, item, box, selected)
            if is_negative(item):
                _invert_tile(face)
                crt.apply_icon(face, screen.pixel_rect(card_icon_rect(box)))
            screen.blit_layer(pygame.transform.rotate(face, 180), rect)
            return
        face = pygame.Surface(rect.size, pygame.SRCALPHA)
        _draw_card_face(face, item, box, selected)
        if is_negative(item):
            _invert_tile(face)
            crt.apply_icon(face, card_icon_rect(face.get_rect()))
        screen.blit(pygame.transform.rotate(face, 180), rect.topleft)
        return
    draw_item_tile(screen, item, rect,
                   lambda surface, box: _draw_card_face(surface, item, box,
                                                        selected),
                   card_icon_rect)


def _draw_card_frame(screen, rect, border, selected=False):
    """The frame every card in the CARDS family wears: a whole card, an action
    and a tool (see draw_card / draw_action / draw_tool).

    A 1px pass under a 2px ring, both rounded, in the item's RARITY colour (see
    components.Rarity.of_kind) — the one style a player reads as "this is a card"
    wherever the family is shown: the board, the hand, an action area, a pack's
    options, the deck and the collection. A green outline marks a selection.
    """
    pygame.draw.rect(screen, border, rect, 1, border_radius=6)
    pygame.draw.rect(screen, border, rect, 2, border_radius=6)
    if selected:
        pygame.draw.rect(screen, GREEN, rect, 3, border_radius=6)


def _draw_card_face(screen, item, rect, selected=False):
    """The card itself, right way up (see draw_card, which handles the flip)."""
    value = getattr(item, "value", None)
    pygame.draw.rect(screen, Card.face_color(value), rect, border_radius=6)
    # The 2px frame is the card's tier; the 1px pass under it rounds the corners
    # of the same ring, as the white frame used to.
    _draw_card_frame(screen, rect, Card.rarity_color(value), selected)
    _draw_card_icon(screen, value, rect)


def draw_card_back(screen, rect):
    """Draw the slot back of an EMPTY card or action slot.

    Both trays use it — an action slot is the same slot as a card slot, so an
    empty slot looks the same wherever it is — and its corners are SQUARE: a
    slot is a cell of the tray panel (see draw_marble_box), not a card face.

    The slot's own background is BLACK (the shop panels are black too), so the
    empty slots read as black cells with
    the back's border and dot pattern on them, matching the trays they sit in.
    """
    pygame.draw.rect(screen, BLACK, rect)
    pygame.draw.rect(screen, (130, 120, 170), rect, 2)
    for gx in range(rect.left + 7, rect.right - 4, 8):
        for gy in range(rect.top + 7, rect.bottom - 4, 8):
            pygame.draw.circle(screen, (100, 90, 140), (gx, gy), 1)


def draw_action(screen, item, rect, selected=False):
    """Draw an action as a mini card of the CARDS family (see _draw_card_frame).

    Its face is the action's own colour and its frame is its RARITY, exactly as a
    whole card's is: a card, an action and a tool are one family (user request:
    "merge cards, actions, and tools into the same group, called 'cards' ... give
    them all the same ui style"), so they are drawn the same way wherever they
    are shown.

    A v2 action is gold-framed and gold-tagged, because it is either one the
    player paid its own upgrade price to upgrade (see Game._action_upgrade_cost)
    or one of the rare ones the shop
    rolled ALREADY upgraded (see random_action_version) — a windfall worth the
    whole upgrade, and one the player has to be able to spot in a full shop. The
    frame breathes between two golds so it catches the eye and the tag is a
    solid gold plate with dark text; a v1 keeps the family's rarity frame and the
    small gold "v1" label it always had. A card with NO upgrade (see
    Action.can_upgrade) wears no tag at all: there is no version to tell the
    player about (user request: "only show the 'v1' UI on a card if that card
    can be upgraded").

    The center shows the action's own picture (a skull for Death, a loop for
    Deja Vu, ...); the old letter glyph is only a fallback for an action with
    no art yet. A NEGATIVE action wears the negative look as well (see
    draw_item_tile).
    """
    draw_item_tile(screen, item, rect,
                   lambda surface, box: _draw_action_face(surface, item, box,
                                                          selected),
                   action_icon_rect)


def _draw_action_face(screen, item, rect, selected=False):
    """An action's tile with no NEGATIVE look on it (see draw_action)."""
    value = getattr(item, "value", None)
    color = Action.COLORS.get(value, (90, 60, 120))
    version = getattr(item, "version", 1)
    pygame.draw.rect(screen, color, rect, border_radius=6)
    if version >= 2:
        # The pulse only moves between two golds (a saturated gold and a paler
        # one), so the tile stays gold on every frame while still drawing the
        # eye to a rare already-upgraded action.
        pulse = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() / 260.0)
        pygame.draw.rect(screen, (255, int(215 + 35 * pulse), int(140 * pulse)),
                         rect, 3, border_radius=6)
        if selected:
            pygame.draw.rect(screen, GREEN, rect, 3, border_radius=6)
    else:
        _draw_card_frame(screen, rect,
                         Rarity.color(Rarity.of_kind("action", value)),
                         selected)
    icon = action_icon_rect(rect)
    if not _draw_action_icon(screen, value, center=icon.center, size=icon.width):
        glyph = font("glyph").render(
            Action.GLYPHS.get(value, "?"), True, WHITE)
        screen.blit(glyph, glyph.get_rect(center=icon.center))
    _draw_version_tag(screen, rect, version, value)


def action_version_tag_rect(rect):
    """The corner plate a mini action card's version tag is drawn in.

    Exposed (like difficulty_button_rect) so callers and tests can ask where
    the v2 tag is without repeating the arithmetic.
    """
    return pygame.Rect(rect.right - 21, rect.top + 1, 20, 14)


def _draw_version_tag(screen, rect, version, value=None):
    """Draw the v1/v2 tag in a mini action card's top-right corner.

    v2 is a solid gold plate with dark text, so an upgraded action reads as
    upgraded at a glance wherever the card is drawn (shop, action area, info
    box); v1 stays the small gold label it always was. An action with no upgrade
    has only ever had one version, so it wears nothing: a "v1" there would name
    a version the player cannot leave (user request: "only show the 'v1' UI on a
    card if that card can be upgraded").
    """
    if not Action.can_upgrade(value):
        return
    if version >= 2:
        tag = action_version_tag_rect(rect)
        pygame.draw.rect(screen, (255, 215, 0), tag, border_radius=4)
        pygame.draw.rect(screen, (70, 45, 0), tag, 1, border_radius=4)
        text = font("tiny").render("v2", True, (60, 38, 0))
        screen.blit(text, text.get_rect(center=tag.center))
        return
    badge = font("mini").render(f"v{version}", True, (255, 215, 0))
    screen.blit(badge, (rect.right - badge.get_width() - 3, rect.top + 2))


def make_icon():
    """Build the window icon: a block with a random shape, a real effect, and
    a random scorer. A real effect keeps the icon showing an effect glyph (a
    no-effect block would render as a plain scorer-colored tile)."""
    icon = pygame.Surface([GRID_SIZE] * 2, pygame.SRCALPHA)
    draw_block(Block(0, 0,
          shape=random.choice(Shape.ORDER),
          effect=random.choice([e for e in Effect.ORDER if e != Effect.NONE]),
          scorer=random.choice(Scorer.ORDER),
          origin=(0, 0)), icon)
    return icon


class TrailParticle:
    """A shrinking dot where the marble passed — or the fire left burning there.

    Rendered once onto an SRCALPHA surface at its starting size; each frame the
    surface is scaled down to the current (shrinking) radius and its overall
    alpha is lowered, so the trail shrinks and fades out together.

    A dot laid while the marble-box fire was burning carries that fire instead
    (see ``fire`` / ``velocity`` below and _draw_trail_flame): it draws as a
    small flame, standing where the marble was and streaming back the way the
    marble was travelling THEN. That is what keeps the marble's fire trail glued
    to the path it actually took — a marble that bounces off a block leaves the
    fire it has already laid behind it, still pointing the way it was laid, and
    only the dots laid afterwards take the new direction. (A trail re-derived
    from the marble's current heading instead swings about the instant it hits
    anything.)
    """

    def __init__(self, x, y, radius, color, life=TRAIL_LIFE, fire=0.0,
                 velocity=None):
        self.x = float(x)
        self.y = float(y)
        self.radius = float(radius)
        self.color = color
        self.life = life
        self.age = 0.0
        # The fire's strength when this dot was laid (0 = an ordinary dot) and
        # the direction the marble was moving then. Both are baked in at spawn:
        # they belong to the particle, so nothing the marble does afterwards can
        # change how this dot burns.
        self.fire = float(fire)
        vx, vy = ((0.0, 0.0) if velocity is None
                  else (float(velocity[0]), float(velocity[1])))
        speed = math.hypot(vx, vy)
        self.direction = ((vx / speed, vy / speed) if speed > 1e-6
                          else (1.0, 0.0))
        size = max(2, int(radius * 2) + 2)
        self._surf = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.circle(self._surf, color, (size // 2, size // 2),
                           int(max(radius, 1.0)))

    def update(self, dt):
        self.age += dt

    def dead(self):
        return self.age >= self.life

    def draw(self, screen, camera=(0, 0)):
        t = min(self.age / self.life, 1.0)
        radius = self.radius * (1.0 - t)
        if radius < 0.5:
            return
        x = self.x - camera[0]
        y = self.y - camera[1]
        if self.fire > 0.01:
            # A burning dot IS its flame: drawing the marble-coloured dot under
            # it would only put a coloured rim around the fire.
            _draw_trail_flame(screen, x, y, radius, self.direction,
                              self.fire)
            return
        size = max(2, int(radius * 2) + 2)
        surf = pygame.transform.smoothscale(self._surf, (size, size))
        surf.set_alpha(int(255 * (1.0 - t)))
        screen.blit(surf, surf.get_rect(center=(int(x), int(y))))


class ScoreParticle:
    """A floating score popup spawned when a block or card contributes score.

    The popup shows "+10" (chips, green), "x2" (add-mult, blue), or "X1.5"
    (mult-mult, red). It jumps upward out of its spawn point, drifts slightly,
    and fades out over its lifetime. The text is rendered once onto an
    antialiased SRCALPHA surface; each frame that surface's overall alpha is
    lowered so the popup gradually fades away.

    User request: "Start on the juice sprint ..." A number now POPS as it leaves
    the block: it swells to SWELL of its own size in POP seconds and settles
    back onto it in SETTLE, so a hit reads as a hit and the value is easier to
    catch with the eye. The pop is over in a quarter of a second and the number
    keeps its old rise and fade, so it never sits on the board any longer than
    it did — which is what keeps it out of the way of the marble.
    """

    POP = 0.11      # seconds to swell out to its biggest
    SETTLE = 0.12   # seconds to come back down to its resting size
    SHRINK = 0.78   # how small it starts (a fraction of its resting size)
    SWELL = 1.18    # how big it gets at the top of the pop

    def __init__(self, x, y, text, color, font, life=1.1):
        self.x = float(x)
        self.y = float(y)
        self.text = text
        self.color = color
        self.life = life
        self.age = 0.0
        self.vy = -70.0  # px/s initial upward jump
        self.vx = random.uniform(-12.0, 12.0)  # slight sideways drift
        self._font = font
        self._surf = font.render(text, True, color)

    def update(self, dt):
        self.age += dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += 55.0 * dt  # gravity eases the jump to a stop

    def dead(self):
        return self.age >= self.life

    def scale(self):
        """How much the number is enlarged right now (see the class docstring)."""
        if self.age >= self.POP + self.SETTLE:
            return 1.0
        if self.age < self.POP:
            t = self.age / self.POP
            return self.SHRINK + (self.SWELL - self.SHRINK) * (1.0 - (1.0 - t) ** 2)
        t = (self.age - self.POP) / self.SETTLE
        return self.SWELL + (1.0 - self.SWELL) * t

    def draw(self, screen, camera=(0, 0)):
        # Fade by scaling the whole SRCALPHA text surface's alpha with its
        # remaining life (0 at the end -> fully gone), and pop by scaling the
        # surface itself while the pop lasts.
        t = min(self.age / self.life, 1.0)
        alpha = int(255 * (1.0 - t))
        scale = self.scale()
        if isinstance(screen, scaled_canvas.ScaledCanvas):
            # The number is rendered at the window's resolution, at the size the
            # pop has it at, so a zoomed-in score reads sharp (see ui.font).
            role = _font_role(self._font)
            if role is not None:
                run = _crisp_run(role, self.text, True, self.color, None,
                                 screen.scale * scale)
                picture = run.surface.copy()
                picture.set_alpha(alpha)
                where = (int(self.x - camera[0]), int(self.y - camera[1]))
                if run.stretched:
                    screen.blit_layer_centered(picture, run.world_size(), where)
                else:
                    screen.blit_pixels_centered(picture, where)
                return
        surf = self._surf
        if abs(scale - 1.0) > 0.02:
            surf = pygame.transform.smoothscale(
                surf, (max(1, int(surf.get_width() * scale)),
                       max(1, int(surf.get_height() * scale))))
        surf.set_alpha(alpha)
        screen.blit(surf, surf.get_rect(
            center=(int(self.x - camera[0]), int(self.y - camera[1]))))
        self._surf.set_alpha(255)  # reset so the cached surface is reusable


class Popup:
    """A compact popup at the bottom of the screen.

    It slides up from below the screen, holds in view for a moment, then slides
    back down. When several are queued they stack upward so none covers another
    (the newest sits at the very bottom).
    """
    HEIGHT = 46
    GAP = 8
    ENTER = 0.35  # seconds to slide up into view
    HOLD = 2.6    # seconds it stays fully visible
    EXIT = 0.4    # seconds to slide back down

    def __init__(self, title, description, color):
        self.title = title
        self.description = description
        self.color = color
        self.age = 0.0

    def update(self, dt):
        self.age += dt

    def dead(self):
        return self.age >= self.ENTER + self.HOLD + self.EXIT

    def offset(self):
        """How far below its resting spot the popup sits (0 = fully in view)."""
        if self.age < self.ENTER:
            t = self.age / self.ENTER
            return (1.0 - t) * (self.HEIGHT + self.GAP)
        if self.age < self.ENTER + self.HOLD:
            return 0.0
        t = (self.age - self.ENTER - self.HOLD) / self.EXIT
        return t * (self.HEIGHT + self.GAP)


# --- Block rendering ---------------------------------------------------------

def _block_has_effect(block):
    """True when a block carries at least one real (non-NONE) effect."""
    return any(e != Effect.NONE for e in block.effects)


def _draw_checkerboard(surface, rect, square_size=8):
    """Fill a rect with alternating white and black squares.

    Used as the Finish block's face (a checkerboard goal instead of a plain
    gold square)."""
    for y in range(rect.top, rect.bottom, square_size):
        for x in range(rect.left, rect.right, square_size):
            parity = ((x - rect.left) // square_size
                      + (y - rect.top) // square_size) % 2
            color = WHITE if parity == 0 else BLACK
            pygame.draw.rect(surface, color,
                             (x, y, min(square_size, rect.right - x),
                              min(square_size, rect.bottom - y)))


def draw_block(block, screen, ghost=False):
    """Draw a block: its shape, its effect icon, and its pairing number."""
    if ghost:
        # A PREVIEW is never drawn as a placed thing, whatever parts it is made
        # of: the translucent shape is what says "this is not on the board yet".
        # An enemy SCORER among the parts would otherwise draw the preview as a
        # solid foe tile — and a plain Block wearing one has no roster colour or
        # health to draw it with (user report: clicking an enemy crashed the
        # preview).
        if isinstance(screen, scaled_canvas.ScaledCanvas):
            # The ghost covers the whole window, so its layer is the window's
            # own pixels, drawn through a canvas at the same zoom.
            overlay = pygame.Surface(screen.target.get_size(), pygame.SRCALPHA)
            layer = scaled_canvas.ScaledCanvas(overlay, screen.scale)
            _draw_block_shape(block, layer, outline=(255, 255, 255, 200), fill=(255, 255, 255, 36))
            _draw_block_effect_icon(block, layer, alpha=170)
            _draw_block_pair_number(block, layer)
            screen.blit_pixels(overlay, (0, 0))
            return
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        _draw_block_shape(block, overlay, outline=(255, 255, 255, 200), fill=(255, 255, 255, 36))
        _draw_block_effect_icon(block, overlay, alpha=170)
        _draw_block_pair_number(block, overlay)
        screen.blit(overlay, (0, 0))
        return
    if getattr(block, "is_enemy", False):
        _draw_enemy(block, screen)
        return
    # A block with no scoring triggers left gets a red border. When block
    # borders are turned off (BLOCK_BORDERS_ON = False), the used state is
    # shown by turning the block's interior red instead, so the player can
    # still tell which blocks have run out of triggers.
    # A block with no scoring triggers left is marked used-up: a red border
    # (borders on) or, when block borders are turned off, a red interior. A
    # level's own PROP is scenery for the whole run, so it never reads as used.
    exhausted = (block.triggers_left <= 0
                 and not getattr(block, "is_level_prop", False))
    has_scorer = block.scorer != Scorer.NONE
    # Outline for LINE shapes and the NONE dotted square (RED once used up).
    outline = RED if exhausted else WHITE
    # A block with a real scorer fills its shape with that scorer's color (the
    # shape advertises the reward); a block with no scorer keeps the dark
    # black shape. A used-up block keeps the red used-state indicator over the
    # scorer color.
    if exhausted and not block_borders_on():
        fill = RED
    elif has_scorer:
        fill = Scorer.color(block.scorer)
    else:
        fill = BLACK
    # Shape.NONE has no fill; its dotted square is always drawn (it IS the
    # block's face) and takes the scorer's color (gray when the block has no
    # scorer). The thin "line" shapes (Line, Flat Line, Curved Slope Line,
    # Half Pipe), the Key, and an opened Lock draw only a stroke with no fill,
    # so the stroke
    # carries the block's face color the way a filled shape's area does: the
    # scorer's color when the block has a scorer, or plain black when it is a
    # bare no-scorer wall (matching the black fill of no-scorer solid shapes).
    # A used-up block keeps the red used indicator over all of these.
    if not exhausted:
        if block.shape in (Shape.LINE, Shape.FLAT_LINE, Shape.KEY,
                           Shape.CURVED_SLOPE_LINE, Shape.HALF_PIPE):
            outline = Scorer.color(block.scorer) if has_scorer else BLACK
        elif block.shape == Shape.LOCK and not getattr(block, "locked", True):
            # An opened door has no fill either, so its frame + padlock carry
            # the face colour like a line shape's stroke does.
            outline = Scorer.color(block.scorer) if has_scorer else BLACK
        elif block.shape == Shape.NONE:
            outline = Scorer.color(block.scorer)
    # The run-role blocks get their own faces instead of a scorer-colored
    # shape: a Start block is an empty unit with a marble in its center, and a
    # Finish block is a white-and-black checkerboard (a goal flag).
    if block.scorer == Scorer.START:
        _draw_marble_icon(screen, block.rect.center, MARBLE_RADIUS)
        return
    if block.scorer == Scorer.FINISH:
        _draw_checkerboard(screen, block.rect)
        if block_borders_on():
            pygame.draw.rect(screen, RED if exhausted else WHITE, block.rect, 3)
        _draw_block_pair_number(block, screen)
        return
    if is_negative(block):
        # A block built from a NEGATIVE item wears the same bruise its item does
        # (see Modifier.BLOCK_TRANSFER and _draw_negative_block): the same tile,
        # its colours inverted and its effect icon on a CRT.
        _draw_negative_block(block, screen, outline, fill)
    else:
        _draw_block_face(block, screen, outline=outline, fill=fill)
    # A block built from a combined item is golden or a diamond, exactly as the
    # item in the hand is (see components.Quality).
    _draw_modifier_marks(screen, block.rect, block)


def _draw_block_face(block, screen, outline, fill):
    """A block's own tile — shape, effect icon, pairing number — with no
    NEGATIVE look and no modifier marks on it (see draw_block)."""
    _draw_block_shape(block, screen, outline=outline, fill=fill)
    _draw_block_effect_icon(block, screen)
    _draw_block_pair_number(block, screen)


def _draw_negative_block(block, screen, outline, fill):
    """Draw a NEGATIVE block's face: inverted colours, its icon on a CRT.

    The block is drawn into a scratch surface the size of its own square: it is
    moved to that surface's corner for the length of the drawing (exactly as
    _draw_block_camera moves it for the camera), so the ordinary block drawer
    needs no idea that this one is negative, and every cached bit of geometry is
    moved with it and put back afterwards.
    """
    rect = pygame.Rect(block.rect)
    if isinstance(screen, scaled_canvas.ScaledCanvas):
        # The tile is painted at the zoom's own resolution: the block is moved
        # to the tile's corner, drawn through the zoomed layer canvas, inverted
        # and CRT-filtered at that resolution, and blitted back as it is.
        tile, layer = screen.layer(rect.size)
        block.rect.move_ip(-rect.x, -rect.y)
        block.translate_geometry(-rect.x, -rect.y)
        try:
            _draw_block_face(block, layer, outline, fill)
        finally:
            block.rect.move_ip(rect.x, rect.y)
            block.translate_geometry(rect.x, rect.y)
        _invert_tile(tile)
        crt.apply_icon(tile, screen.pixel_rect(
            block_icon_rect(pygame.Rect(0, 0, rect.width, rect.height))))
        screen.blit_layer(tile, rect)
        return
    tile = pygame.Surface(rect.size, pygame.SRCALPHA)
    block.rect.move_ip(-rect.x, -rect.y)
    block.translate_geometry(-rect.x, -rect.y)
    try:
        _draw_block_face(block, tile, outline, fill)
    finally:
        block.rect.move_ip(rect.x, rect.y)
        block.translate_geometry(rect.x, rect.y)
    _invert_tile(tile)
    crt.apply_icon(tile, block_icon_rect(tile.get_rect()))
    screen.blit(tile, rect.topleft)


def _draw_block_pair_number(block, surface):
    """Draw a pairing number in a paired block's bottom-left corner.

    Portals and Key/Lock blocks come in numbered pairs (two blocks sharing a
    number); the number sits in the block's bottom-left corner (user request:
    "For keys, locks, and portals, show their id in their bottom left corner"),
    out of the way of the shape's art and the effect icon at the centre, so the
    matching half can be found at a glance.
    """
    if block.has_effect(Effect.PORTAL):
        number = getattr(block, "portal_number", 0)
    elif block.shape in (Shape.KEY, Shape.LOCK):
        number = getattr(block, "key_number", 0)
    else:
        return
    if not number:
        return
    num = font("tiny").render(str(number), True, WHITE)
    # The number's corner is the block's own: two pixels in, so the glyph does
    # not touch the block's border.
    surface.blit(num, num.get_rect(bottomleft=(block.rect.left + 2,
                                              block.rect.bottom - 1)))


def _draw_key_glyph(block, surface, color):
    """Draw the Key shape's figure: a bow (ring), a shaft, and two teeth.

    The key has no hitbox (it is a pass-through pickup), so it is drawn as a
    bare stroke in the given color — the way the thin line shapes carry their
    face in their stroke instead of a fill.
    """
    bow = _icon_point(block, -11, 0)
    pygame.draw.circle(surface, color, (int(bow[0]), int(bow[1])), 5, 4)
    pygame.draw.line(surface, color, _icon_point(block, -7, 0),
                     _icon_point(block, 12, 0), 4)
    # The bit: two teeth hanging off the shaft's far end.
    pygame.draw.line(surface, color, _icon_point(block, 5, 0),
                     _icon_point(block, 5, 8), 4)
    pygame.draw.line(surface, color, _icon_point(block, 12, 0),
                     _icon_point(block, 12, 8), 4)


def _draw_padlock_glyph(block, surface, color, cut=False):
    """Draw the Lock shape's padlock: a body with a shackle above it.

    With ``cut`` the padlock is ERASED out of the (already filled) door instead
    of stroked, so a locked door reads as a solid slab with a keyhole — the
    trick works on any fill color, including the flat black the condition and
    card tiles use. Otherwise the padlock is stroked in ``color`` (an opened
    lock keeps its padlock, drawn hollow, inside the empty doorway).
    """
    cx, cy = block.rect.center
    ring = (int(cx), int(cy) - 8)
    body = pygame.Rect(block.rect.left + 9, block.rect.top + 18,
                       block.rect.width - 18, 13)
    if cut:
        # Erase the shackle band and the body: their union is the padlock.
        pygame.draw.circle(surface, (0, 0, 0, 0), ring, 7, 4)
        pygame.draw.rect(surface, (0, 0, 0, 0), body)
        return
    pygame.draw.circle(surface, color, ring, 7, 4)
    pygame.draw.rect(surface, color, body, 3)


def _draw_enemy(enemy, screen):
    """Draw an enemy tile: its colour and its remaining health.

    A real `Enemy` knows its roster colour and its health. A plain Block that
    merely WEARS an enemy scorer — a part standing on the board, a block item in
    a shop cell — is still drawn as a foe, in its scorer's colour and with no
    health bar, because it has neither of those of its own (user report: clicking
    an enemy crashed drawing one).
    """
    if not getattr(enemy, "alive", True):
        return
    rect = enemy.rect.copy()
    rect.inflate_ip(-4, -4)
    color = getattr(enemy, "color", None) or Scorer.color(enemy.scorer)
    if getattr(enemy, "hit_flash", 0) > 0:
        color = tuple(min(255, c + 110) for c in color)
    pygame.draw.rect(screen, color, rect, border_radius=6)
    pygame.draw.rect(screen, BLACK, rect, width=2, border_radius=6)
    max_hp = getattr(enemy, "max_hp", None)
    if not max_hp:
        return
    # Health bar across the bottom of the tile: the share of its HP left.
    bar = pygame.Rect(rect.x + 4, rect.bottom - 11, rect.width - 8, 7)
    pygame.draw.rect(screen, (24, 24, 28), bar)
    share = max(0.0, getattr(enemy, "hp", 0)) / max_hp
    if share > 0:
        filled = bar.copy()
        filled.width = max(1, int(bar.width * share))
        pygame.draw.rect(screen, (240, 240, 240), filled)


def _draw_block_shape(block, surface, outline, fill):
    """Draw a block's shape fill and (optionally) its outline border."""
    if block.shape == Shape.RECT:
        if block.has_effect(Effect.ROTATE):
            # A rotating rectangle is drawn as its rotated corners so the
            # spin is visible (collision uses the oriented rect too).
            pts = [block._rotate_point(p, block.angle) for p in [
                (block.rect.left, block.rect.top),
                (block.rect.right, block.rect.top),
                (block.rect.right, block.rect.bottom),
                (block.rect.left, block.rect.bottom),
            ]]
            pygame.draw.polygon(surface, fill, pts)
            if block_borders_on():
                pygame.draw.polygon(surface, outline, pts, 3)
        else:
            pygame.draw.rect(surface, fill, block.rect)
            if block_borders_on():
                pygame.draw.rect(surface, outline, block.rect, 3)
    elif block.shape == Shape.SLOPE:
        if block_borders_on():
            pygame.draw.polygon(surface, outline, block.get_slope_points)
            pygame.draw.polygon(surface, fill, block.get_slope_border_points)
        else:
            pygame.draw.polygon(surface, fill, block.get_slope_points)
    elif block.shape == Shape.LINE:
        start, end = block.get_slope_line_points
        pygame.draw.line(surface, outline, start, end, 5)
    elif block.shape == Shape.FLAT_LINE:
        start, end = block.get_flat_line_points
        pygame.draw.line(surface, outline, start, end, 5)
    elif block.shape == Shape.CURVED_SLOPE_LINE:
        pygame.draw.lines(surface, outline, False, block.get_curved_arc, 5)
    elif block.shape == Shape.HALF_PIPE:
        pygame.draw.lines(surface, outline, False, block.get_half_pipe_points, 5)
    elif block.shape == Shape.CIRCLE:
        pygame.draw.circle(surface, fill, block.rect.center, GRID_SIZE // 2)
        if block_borders_on():
            pygame.draw.circle(surface, outline, block.rect.center, GRID_SIZE // 2, 3)
    elif block.shape == Shape.CURVED_SLOPE:
        # Inward-curving quarter-circle surface (rotated by the angle) plus
        # the right and bottom legs, like the slope triangle.
        pygame.draw.polygon(surface, fill, block.get_curved_fill)
        if block_borders_on():
            pygame.draw.lines(surface, outline, False, block.get_curved_arc, 3)
    elif block.shape == Shape.CONVEX_SLOPE:
        # Outward-curving quarter circle: a solid quarter disk at the cell's
        # top-left corner (rotated by the angle).
        pygame.draw.polygon(surface, fill, block.get_convex_fill)
        if block_borders_on():
            pygame.draw.lines(surface, outline, False, block.get_convex_arc, 3)
    elif block.shape == Shape.PIPE:
        # Two vertical pillars with a marble-diameter gap down the middle.
        for pts in block._get_pipe_pillar_points():
            pygame.draw.polygon(surface, fill, pts)
            if block_borders_on():
                pygame.draw.polygon(surface, outline, pts, 3)
    elif block.shape == Shape.DRAIN:
        # A square exterior with a funnel cavity: two curved walls framing
        # a marble-width drain at the bottom.
        for pts in block.get_drain_walls:
            pygame.draw.polygon(surface, fill, pts)
            if block_borders_on():
                pygame.draw.polygon(surface, outline, pts, 3)
    elif block.shape == Shape.PIPE_BEND:
        # A marble-wide channel enters the top edge and exits the right
        # edge (adjacent sides), curving 90 degrees around the corner core.
        # The solid is drawn with exact circles: the cell is filled, the
        # outer quarter-disk at the corner is cut out (the channel's outer
        # side), then the corner core inside the inner radius is re-filled.
        # Drawing the cutout circles at the rotated corner keeps the drawn
        # channel aligned with the (rotated) hitbox.
        corner = block._rotate_point((block.rect.right, block.rect.top), block.angle)
        local_corner = (corner[0] - block.rect.left, corner[1] - block.rect.top)
        if isinstance(surface, scaled_canvas.ScaledCanvas):
            bend_fill, bend_layer = surface.layer((GRID_SIZE, GRID_SIZE))
            bend_fill.fill(fill)
            pygame.draw.circle(bend_layer, (0, 0, 0, 0), local_corner,
                               GRID_SIZE // 2 + MARBLE_RADIUS)
            pygame.draw.circle(bend_layer, fill, local_corner,
                               GRID_SIZE // 2 - MARBLE_RADIUS)
            surface.blit_layer(bend_fill, block.rect)
        else:
            bend_fill = pygame.Surface((GRID_SIZE, GRID_SIZE), pygame.SRCALPHA)
            bend_fill.fill(fill)
            pygame.draw.circle(bend_fill, (0, 0, 0, 0), local_corner,
                               GRID_SIZE // 2 + MARBLE_RADIUS)
            pygame.draw.circle(bend_fill, fill, local_corner,
                               GRID_SIZE // 2 - MARBLE_RADIUS)
            surface.blit(bend_fill, block.rect.topleft)
        if block_borders_on():
            for pts in (block.get_pipe_bend_inner_arc, block.get_pipe_bend_outer_arc):
                pygame.draw.lines(surface, outline, False, pts, 3)
            for p1, p2, _ in block.get_pipe_bend_legs:
                pygame.draw.line(surface, outline, p1, p2, 3)
    elif block.shape == Shape.NONE:
        # No hitbox: draw the cell as a square of dotted lines. The dotted
        # outline always shows (it is the NONE block's face) even when block
        # borders are turned off.
        _draw_block_dotted_square(block, surface, outline)
    elif block.shape == Shape.SPIKE:
        # An upward triangle: base on the bottom edge, apex top-center.
        pts = block.get_spike_points
        pygame.draw.polygon(surface, fill, pts)
        if block_borders_on():
            pygame.draw.polygon(surface, outline, pts, 3)
    elif block.shape == Shape.PLATFORM:
        # A thick shelf filling the bottom half of the unit.
        pts = block.get_platform_points
        pygame.draw.polygon(surface, fill, pts)
        if block_borders_on():
            pygame.draw.polygon(surface, outline, pts, 3)
    elif block.shape == Shape.CORNER:
        # An L bracket: a left column plus a bottom row.
        for pts in block.get_corner_points:
            pygame.draw.polygon(surface, fill, pts)
            if block_borders_on():
                pygame.draw.polygon(surface, outline, pts, 3)
    elif block.shape == Shape.PEG:
        # A small solid circle (PEG_RADIUS) at the cell's center.
        pygame.draw.circle(surface, fill, block.rect.center, PEG_RADIUS)
        if block_borders_on():
            pygame.draw.circle(surface, outline, block.rect.center, PEG_RADIUS, 3)
    elif block.shape == Shape.SAWTOOTH:
        # A row of small upward teeth along the bottom edge.
        for pts in block.get_sawtooth_teeth:
            pygame.draw.polygon(surface, fill, pts)
            if block_borders_on():
                pygame.draw.polygon(surface, outline, pts, 3)
    # COMMENTED OUT with the shape itself: two side wedges framing a downward V
    # valley, backed by a floor slab.
    # elif block.shape == Shape.CRADLE:
    #     for pts in block.get_cradle_pieces:
    #         pygame.draw.polygon(surface, fill, pts)
    #         if block_borders_on():
    #             pygame.draw.polygon(surface, outline, pts, 3)
    elif block.shape == Shape.BUMP:
        # A solid dome (half-disc) sitting on the cell's bottom edge.
        pts = block.get_bump_points
        pygame.draw.polygon(surface, fill, pts)
        if block_borders_on():
            pygame.draw.polygon(surface, outline, pts, 3)
    elif block.shape == Shape.KEY:
        # A pass-through key pickup: a key figure, with no fill behind it.
        _draw_key_glyph(block, surface, outline)
    elif block.shape == Shape.LOCK:
        # A locked door is the whole unit filled solid with a padlock cut out
        # of it (a keyhole — cutting works on any fill colour, including the
        # flat black a condition/card tile draws) and the padlock stroked over
        # the cut so it reads against the board too. Once its key has been
        # touched this run the door opens: only the doorway's frame and the
        # hollow padlock remain.
        if getattr(block, "locked", True):
            if isinstance(surface, scaled_canvas.ScaledCanvas):
                door, door_layer = surface.layer(block.rect.size)
                door.fill(fill)
                _draw_padlock_glyph(block, door_layer, fill, cut=True)
                surface.blit_layer(door, block.rect)
            else:
                door = pygame.Surface((block.rect.width, block.rect.height),
                                      pygame.SRCALPHA)
                door.fill(fill)
                _draw_padlock_glyph(block, door, fill, cut=True)
                surface.blit(door, block.rect.topleft)
            _draw_padlock_glyph(block, surface, outline)
            if block_borders_on():
                pygame.draw.rect(surface, outline, block.rect, 3)
        else:
            pygame.draw.rect(surface, outline, block.rect, 3)
            _draw_padlock_glyph(block, surface, outline)


def _draw_block_dotted_square(block, surface, color, dot_length=4, gap_length=4,
                              inset=3):
    """Draw the block's cell as a square of evenly spaced dots.

    The square is inset a few pixels from the cell edges so the thick dashes
    sit inside the unit instead of sticking out past its area.
    """
    x, y = block.rect.left + inset, block.rect.top + inset
    w = block.rect.width - 2 * inset
    h = block.rect.height - 2 * inset
    step = dot_length + gap_length
    # Top and bottom edges.
    for start_x in range(x, x + w, step):
        end_x = min(start_x + dot_length, x + w)
        pygame.draw.line(surface, color, (start_x, y), (end_x, y), 3)
        pygame.draw.line(surface, color, (start_x, y + h), (end_x, y + h), 3)
    # Left and right edges.
    for start_y in range(y, y + h, step):
        end_y = min(start_y + dot_length, y + h)
        pygame.draw.line(surface, color, (x, start_y), (x, end_y), 3)
        pygame.draw.line(surface, color, (x + w, start_y), (x + w, end_y), 3)


def _icon_point(block, dx, dy):
    """An effect-icon point (offset from the cell center), rotated by the block's angle.

    Rotating with the block (and any ROTATE spin) keeps the icon aligned
    with the drawn shape when the A key turns the block.
    """
    cx, cy = block.rect.center
    return block._rotate_point((cx + dx, cy + dy), block.angle)


def _draw_block_effect_icon(block, surface, alpha=255, color=None):
    """Draw a block's effect icon (rotated with the block's angle).

    Blocks with no real effect draw nothing here — their shape is colored by
    the scorer instead (see draw_block).
    """
    if not _block_has_effect(block):
        return
    if color is None:
        # The shape is filled with the scorer's color, so a black glyph reads
        # clearly; a block with no scorer keeps the original gray icon on its
        # black shape.
        color = BLACK if block.scorer != Scorer.NONE else Scorer.color(block.scorer)
    if alpha < 255:
        color = (color[0], color[1], color[2], alpha)
    cx, cy = block.rect.center
    if block.effect == Effect.BOUNCY:
        pygame.draw.line(surface, color, _icon_point(block, -4, 0), _icon_point(block, 4, 0), 2)
        pygame.draw.line(surface, color, _icon_point(block, 0, -6), _icon_point(block, 0, 6), 2)
        pygame.draw.polygon(surface, color, [_icon_point(block, 0, -9), _icon_point(block, -3, -5), _icon_point(block, 3, -5)])
        pygame.draw.polygon(surface, color, [_icon_point(block, 0, 9), _icon_point(block, -3, 5), _icon_point(block, 3, 5)])
    elif block.effect == Effect.ACCELERATOR:
        direction = block._get_angle_vector()
        direction = direction / np.linalg.norm(direction)
        tip = (cx + direction[0] * 8, cy + direction[1] * 8)
        pygame.draw.line(surface, color, (cx, cy), tip)
        perp = np.array([-direction[1], direction[0]])
        p1 = (tip[0] - direction[0] * 4 + perp[0] * 4, tip[1] - direction[1] * 4 + perp[1] * 4)
        p2 = (tip[0] - direction[0] * 4 - perp[0] * 4, tip[1] - direction[1] * 4 - perp[1] * 4)
        pygame.draw.polygon(surface, color, [tip, p1, p2])
    elif block.effect == Effect.PISTON:
        # A spring (zigzag) with an upward arrowhead.
        pts = [_icon_point(block, 0, 6), _icon_point(block, 5, 3), _icon_point(block, -5, 0),
               _icon_point(block, 5, -3), _icon_point(block, 0, -6)]
        pygame.draw.lines(surface, color, False, pts, 2)
        pygame.draw.line(surface, color, _icon_point(block, 0, -8), _icon_point(block, 0, -10), 2)
        pygame.draw.polygon(surface, color, [_icon_point(block, 0, -13), _icon_point(block, -4, -8), _icon_point(block, 4, -8)])
    elif block.effect == Effect.GRAVITY:
        # A planet dot with an arrow showing the direction gravity pulls.
        direction = block._get_angle_vector()
        direction = direction / np.linalg.norm(direction)
        pygame.draw.circle(surface, color, (cx, cy), 4)
        tip = (cx + direction[0] * 15, cy + direction[1] * 15)
        pygame.draw.line(surface, color, (cx + direction[0] * 4.5, cy + direction[1] * 4.5), tip)
        perp = np.array([-direction[1], direction[0]])
        p1 = (tip[0] - direction[0] * 4 + perp[0] * 4, tip[1] - direction[1] * 4 + perp[1] * 4)
        p2 = (tip[0] - direction[0] * 4 - perp[0] * 4, tip[1] - direction[1] * 4 - perp[1] * 4)
        pygame.draw.polygon(surface, color, [tip, p1, p2])
    elif block.effect == Effect.BLACK_HOLE:
        # Saturn: a filled planet with a ring that rotates with the block.
        pygame.draw.circle(surface, color, (cx, cy), 6)
        ring = [_icon_point(block, 10 * math.cos(math.radians(a)),
                            4 * math.sin(math.radians(a)))
                for a in range(0, 360, 15)]
        pygame.draw.polygon(surface, color, ring, 2)
    elif block.effect == Effect.PORTAL:
        # A portal mouth: two concentric rings around the center (rotating
        # a circle is a no-op, so no rotation is needed here).
        pygame.draw.circle(surface, color, (cx, cy), 9, 2)
        pygame.draw.circle(surface, color, (cx, cy), 5, 2)
    elif block.effect == Effect.ROTATE:
        # A circular arrow: two arcs with arrowheads that rotate with the block.
        ring = (cx - 8, cy - 8, 16, 16)
        pygame.draw.arc(surface, color, ring, math.radians(20), math.radians(160), 2)
        pygame.draw.arc(surface, color, ring, math.radians(200), math.radians(340), 2)
        pygame.draw.polygon(surface, color, [_icon_point(block, 8, -1), _icon_point(block, 4, -5), _icon_point(block, 4, 3)])
        pygame.draw.polygon(surface, color, [_icon_point(block, -8, 1), _icon_point(block, -4, -3), _icon_point(block, -4, 5)])
    elif block.effect == Effect.SLIPPERY:
        # Three speed lines that rotate with the block's angle.
        pygame.draw.line(surface, color, _icon_point(block, -8, -5), _icon_point(block, 8, -5), 2)
        pygame.draw.line(surface, color, _icon_point(block, -8, 0), _icon_point(block, 8, 0), 2)
        pygame.draw.line(surface, color, _icon_point(block, -8, 5), _icon_point(block, 8, 5), 2)
    elif block.effect == Effect.FRAGILE:
        # A jagged crack that rotates with the block's angle.
        pygame.draw.lines(surface, color, False, [
            _icon_point(block, -6, -8), _icon_point(block, -2, -3), _icon_point(block, 3, -6),
            _icon_point(block, 0, 0), _icon_point(block, 5, 2), _icon_point(block, 2, 6),
            _icon_point(block, 6, 8)], 2)
    elif block.effect == Effect.GROWING:
        # Four outward-pointing arrows: the marble expands.
        for ax, ay in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            tip = _icon_point(block, ax * 8, ay * 8)
            base = _icon_point(block, ax * 3, ay * 3)
            pygame.draw.line(surface, color, base, tip, 2)
            d = (ax, ay)
            perp = (-ay, ax)
            p1 = (tip[0] - d[0] * 3 + perp[0] * 2.5, tip[1] - d[1] * 3 + perp[1] * 2.5)
            p2 = (tip[0] - d[0] * 3 - perp[0] * 2.5, tip[1] - d[1] * 3 - perp[1] * 2.5)
            pygame.draw.polygon(surface, color, [tip, p1, p2])
    elif block.effect == Effect.SHRINKING:
        # Four inward-pointing arrows: the marble contracts.
        for ax, ay in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            tip = _icon_point(block, ax * 3, ay * 3)
            base = _icon_point(block, ax * 8, ay * 8)
            pygame.draw.line(surface, color, base, tip, 2)
            d = (-ax, -ay)  # arrowhead points back toward the center
            perp = (-d[1], d[0])
            p1 = (tip[0] - d[0] * 3 + perp[0] * 2.5, tip[1] - d[1] * 3 + perp[1] * 2.5)
            p2 = (tip[0] - d[0] * 3 - perp[0] * 2.5, tip[1] - d[1] * 3 - perp[1] * 2.5)
            pygame.draw.polygon(surface, color, [tip, p1, p2])
    elif block.effect == Effect.STICKY:
        # A glue drop: a teardrop with two small stuck-on dots around it.
        pygame.draw.circle(surface, color, _icon_point(block, 0, 2), 5)
        pygame.draw.polygon(surface, color,
                            [_icon_point(block, 0, -9), _icon_point(block, -4, 1),
                             _icon_point(block, 4, 1)])
        pygame.draw.circle(surface, color, _icon_point(block, 9, -6), 2)
        pygame.draw.circle(surface, color, _icon_point(block, -9, -4), 2)
    elif block.effect == Effect.REPULSOR:
        # Radiating waves: a solid core with two arcs bowing away from it.
        pygame.draw.circle(surface, color, _icon_point(block, 0, 3), 4)
        for radius in (8, 13):
            arc = [_icon_point(block, radius * math.sin(math.radians(a)),
                               3 - radius * math.cos(math.radians(a)))
                   for a in range(-55, 56, 5)]
            pygame.draw.lines(surface, color, False, arc, 2)
    elif block.effect == Effect.CONVEYOR:
        # A belt: two rails with chevrons showing which way it carries marbles.
        pygame.draw.line(surface, color, _icon_point(block, -9, -7),
                         _icon_point(block, 9, -7), 2)
        pygame.draw.line(surface, color, _icon_point(block, -9, 7),
                         _icon_point(block, 9, 7), 2)
        for dx in (-5, 2):
            pygame.draw.lines(surface, color, False, [
                _icon_point(block, dx - 3, -4), _icon_point(block, dx + 2, 0),
                _icon_point(block, dx - 3, 4)], 2)
    elif block.effect == Effect.ZIPPER:
        # A one-way gate: an arrow through a barrier with a gap in it, drawn
        # along the block's arrow (the direction marbles may pass).
        for x0, x1 in ((-11, -4), (4, 11)):
            pygame.draw.line(surface, color, _icon_point(block, x0, 4),
                             _icon_point(block, x1, 4), 3)
        pygame.draw.line(surface, color, _icon_point(block, 0, 9),
                         _icon_point(block, 0, -5), 2)
        pygame.draw.polygon(surface, color, [_icon_point(block, 0, -10),
                                             _icon_point(block, -4, -4),
                                             _icon_point(block, 4, -4)])
    elif block.effect == Effect.PHASE:
        # A ghost marble: a dashed ring with a dashed path running through it.
        for a in range(0, 360, 30):
            pygame.draw.line(surface, color,
                             _icon_point(block, 10 * math.cos(math.radians(a)),
                                         10 * math.sin(math.radians(a))),
                             _icon_point(block, 10 * math.cos(math.radians(a + 18)),
                                         10 * math.sin(math.radians(a + 18))), 2)
        for x in (-13, -6, 1, 8):
            pygame.draw.line(surface, color, _icon_point(block, x, 0),
                             _icon_point(block, x + 4, 0), 2)
    elif block.effect == Effect.SPLITTER:
        # One marble becoming two: a core with arrows leaving opposite ways.
        pygame.draw.circle(surface, color, (cx, cy), 3)
        for sign in (1, -1):
            pygame.draw.line(surface, color, _icon_point(block, sign * 5, 0),
                             _icon_point(block, sign * 12, 0), 2)
            pygame.draw.polygon(surface, color, [
                _icon_point(block, sign * 13, 0), _icon_point(block, sign * 7, -4),
                _icon_point(block, sign * 7, 4)])
    elif block.effect == Effect.GONDOLA:
        # A cable car: a rail, a wheel riding it, and a cabin hanging under it.
        # The icon turns with the block's arrow, so the rail IS the direction
        # the car travels (and the lane the cables are drawn along).
        pygame.draw.line(surface, color, _icon_point(block, -13, -6),
                         _icon_point(block, 13, -6), 2)
        pygame.draw.circle(surface, color, _icon_point(block, 0, -6), 3)
        pygame.draw.line(surface, color, _icon_point(block, 0, -3),
                         _icon_point(block, 0, 1), 2)
        pygame.draw.polygon(surface, color, [
            _icon_point(block, -6, 1), _icon_point(block, 6, 1),
            _icon_point(block, 6, 9), _icon_point(block, -6, 9)])
    elif block.effect == Effect.WASTEFUL:
        # A bin with an arrow dropping into it: the block throws itself away.
        pygame.draw.line(surface, color, _icon_point(block, -8, -6),
                         _icon_point(block, 8, -6), 2)
        pygame.draw.lines(surface, color, False, [
            _icon_point(block, -6, -4), _icon_point(block, -4, 9),
            _icon_point(block, 4, 9), _icon_point(block, 6, -4)], 2)
        pygame.draw.line(surface, color, _icon_point(block, 0, -12),
                         _icon_point(block, 0, -8), 2)
        pygame.draw.polygon(surface, color, [_icon_point(block, -3, -9),
                                             _icon_point(block, 3, -9),
                                             _icon_point(block, 0, -6)])
    elif block.effect == Effect.MIME:
        # A copy of a copy: two overlapping frames, the back one a bare outline
        # and the front one filled (the block copies a block, then a tool).
        pygame.draw.rect(surface, color, pygame.Rect(0, 0, 13, 13).move(
            cx - 11, cy - 11), 2)
        pygame.draw.rect(surface, color, pygame.Rect(0, 0, 13, 13).move(
            cx - 2, cy - 2), 2)
        pygame.draw.rect(surface, color, pygame.Rect(0, 0, 5, 5).move(
            cx + 2, cy + 2))
    elif block.effect == Effect.YEETUS:
        # The chase: a marble, and an arrow closing on it (the block runs the
        # marble down — see Effect.YEETUS).
        pygame.draw.circle(surface, color, _icon_point(block, 6, 0), 4, 2)
        pygame.draw.line(surface, color, _icon_point(block, -13, 0),
                         _icon_point(block, -4, 0), 2)
        pygame.draw.polygon(surface, color, [
            _icon_point(block, -2, 0), _icon_point(block, -7, -4),
            _icon_point(block, -7, 4)])
    else:
        pygame.draw.circle(surface, color, (cx, cy), 7.5, 3)

    # A "+" marks a block with more than one effect (bottom-right of the icon).
    if len(block.effects) > 1:
        plus = font("tiny").render("+", True, WHITE)
        surface.blit(plus, plus.get_rect(center=(cx + 10, cy + 10)))


def draw_block_shape_only(block, surface):
    """Draw just the shape outline (no center icon or color)."""
    if block.shape == Shape.RECT:
        pygame.draw.rect(surface, WHITE, block.rect, 3)
    elif block.shape == Shape.SLOPE:
        pygame.draw.polygon(surface, WHITE, block.get_slope_points, 3)
    elif block.shape == Shape.LINE:
        start, end = block.get_slope_line_points
        pygame.draw.line(surface, WHITE, start, end, 5)
    elif block.shape == Shape.FLAT_LINE:
        start, end = block.get_flat_line_points
        pygame.draw.line(surface, WHITE, start, end, 5)
    elif block.shape == Shape.CURVED_SLOPE_LINE:
        pygame.draw.lines(surface, WHITE, False, block.get_curved_arc, 5)
    elif block.shape == Shape.HALF_PIPE:
        pygame.draw.lines(surface, WHITE, False, block.get_half_pipe_points, 5)
    elif block.shape == Shape.CIRCLE:
        pygame.draw.circle(surface, WHITE, block.rect.center, GRID_SIZE // 2, 3)
    elif block.shape == Shape.CURVED_SLOPE:
        pygame.draw.lines(surface, WHITE, False, block.get_curved_arc, 3)
        for p1, p2, _ in block.get_curved_legs:
            pygame.draw.line(surface, WHITE, p1, p2, 3)
    elif block.shape == Shape.CONVEX_SLOPE:
        pygame.draw.lines(surface, WHITE, False, block.get_convex_arc, 3)
        for p1, p2, _ in block.get_convex_legs:
            pygame.draw.line(surface, WHITE, p1, p2, 3)
    elif block.shape == Shape.PIPE:
        for pts in block._get_pipe_pillar_points():
            pygame.draw.polygon(surface, WHITE, pts, 3)
    elif block.shape == Shape.DRAIN:
        for pts in block.get_drain_walls:
            pygame.draw.polygon(surface, WHITE, pts, 3)
    elif block.shape == Shape.PIPE_BEND:
        for pts in (block.get_pipe_bend_inner_arc, block.get_pipe_bend_outer_arc):
            pygame.draw.lines(surface, WHITE, False, pts, 3)
        for p1, p2, _ in block.get_pipe_bend_legs:
            pygame.draw.line(surface, WHITE, p1, p2, 3)
    elif block.shape == Shape.NONE:
        _draw_block_dotted_square(block, surface, WHITE)
    elif block.shape == Shape.SPIKE:
        pygame.draw.polygon(surface, WHITE, block.get_spike_points, 3)
    elif block.shape == Shape.PLATFORM:
        pygame.draw.polygon(surface, WHITE, block.get_platform_points, 3)
    elif block.shape == Shape.CORNER:
        # ONE L-shaped outline: a component/ghost image shows the shape alone,
        # with no line drawn where the two overlapping legs meet.
        pygame.draw.polygon(surface, WHITE, block.get_corner_silhouette, 3)
    elif block.shape == Shape.PEG:
        pygame.draw.circle(surface, WHITE, block.rect.center, PEG_RADIUS, 3)
    elif block.shape == Shape.SAWTOOTH:
        for pts in block.get_sawtooth_teeth:
            pygame.draw.polygon(surface, WHITE, pts, 3)
    # COMMENTED OUT with the shape itself: ONE silhouette (a component/ghost
    # image showed the shape alone, with no line where a wedge met the slab).
    # elif block.shape == Shape.CRADLE:
    #     pygame.draw.polygon(surface, WHITE, block.get_cradle_silhouette, 3)
    elif block.shape == Shape.BUMP:
        pygame.draw.polygon(surface, WHITE, block.get_bump_points, 3)
    elif block.shape == Shape.KEY:
        _draw_key_glyph(block, surface, WHITE)
    elif block.shape == Shape.LOCK:
        # The lock as a shape: its doorway frame with the padlock inside.
        pygame.draw.rect(surface, WHITE, block.rect, 3)
        _draw_padlock_glyph(block, surface, WHITE)


# --- Marble rendering --------------------------------------------------------

# The fire's palette — the ONE pair of colours the board fire and a burning
# marble's own flames are drawn with (see draw_fire and _draw_trail_flame), so
# the two can never drift apart: an orange body with a hotter yellow core.
FIRE_BODY_COLOR = _ui_source.FIRE_BODY_COLOR
FIRE_CORE_COLOR = _ui_source.FIRE_CORE_COLOR

# The fire's drawn size stops growing at this strength. The intensity itself
# keeps climbing to main.FIRE_MAX_INTENSITY, so a monstrous score makes the fire
# burn hotter (brighter, longer flames) without letting it swallow the board —
# see draw_fire, and the flames a burning marble's trail particles carry in
# _draw_trail_flame.
FIRE_VISUAL_CAP = 5

# ONE look per marble type (user request: "make each marble have different art
# that matches its name and is unique from each marble's art today"): the BASE
# the sphere is shaded as, and the painted FEATURE that rolls around on it. The
# colours are the type's own (config.MARBLE_PALETTE, picked in
# marble._configure_marble_type), so this table only says what SHAPE the paint
# is — which is what makes a Steel Ball read as steel and a Ghost Ball as a ghost.
#
# Bases: "sphere" (a plain shaded ball), "metal" (a polished band and a hard
# rim), "glass" (translucent, with a lit rim), "pebble" (mottled stone),
# "two_tone" (two halves whose boundary sweeps as it rolls).
# Features: a key of MARBLE_PATTERNS below.
MARBLE_ART: dict[int, tuple] = {
    MarbleType.VANILLA: ("sphere", "speck"),
    MarbleType.EIGHT_BALL: ("sphere", "eight"),
    MarbleType.RUBBER_BALL: ("two_tone", None),
    MarbleType.PING_PONG: ("two_tone", None),
    MarbleType.SPLITTER_BALL: ("metal", "seam"),
    MarbleType.GUM_BALL: ("sphere", "candy"),
    MarbleType.GHOST_BALL: ("glass", "face"),
    MarbleType.STEEL_BALL: ("metal", "rivets"),
    MarbleType.FEATHER_BALL: ("sphere", "vane"),
    MarbleType.GLASS_BALL: ("glass", "crack"),
    MarbleType.BLUNT_BALL: ("metal", "bar"),
    MarbleType.LOADED_BALL: ("sphere", "pips"),
    MarbleType.SUPER_BALL: ("sphere", "bolt"),
    MarbleType.BOULDER: ("pebble", "cracks"),
    MarbleType.ANTIGRAVITY_BALL: ("glass", "arrow"),
    MarbleType.BBAALLLL: ("sphere", "double"),
    MarbleType.MIDAS_BALL: ("metal", "crown"),
    MarbleType.MIMIC_BALL: ("glass", "mask"),
    MarbleType.MONEYBALL: ("sphere", "coin"),
    MarbleType.HEX_BALL: ("glass", "hex"),
}


def draw_marble(marble, screen, fire=0.0):
    """Draw a marble with its 3D rolling surface (a look of its own per type).

    ``fire`` is the marble-box fire's current strength (main.FIRE_MAX_INTENSITY
    is its ceiling, see Game._fire_target): while the run's score is past its
    target the board burns, and every marble burns with it — a warm halo behind
    the sphere and a heat wash over it. The marble's fire TRAIL is the trail of
    burning particles it leaves behind it (see TrailParticle / main.update),
    which is what keeps the fire lying along the path the marble really took.
    Zero (the default) draws the plain marble, which is what the new-save
    screen's marble previews want (see draw_marble_select).
    """
    burning = fire > 0.01
    pos = (int(marble.position[0]), int(marble.position[1]))
    r = int(marble.radius)
    if burning:
        # The halo is drawn BEHIND the sphere, so the heat reads as coming from
        # under the marble rather than over its face.
        _draw_marble_burn_glow(screen, pos, r, fire)
    md, sin_a, cos_a = _marble_roll(marble)
    style, feature = MARBLE_ART.get(marble.marble_type, ("sphere", "speck"))
    if style == "two_tone":
        # Two halves whose boundary sweeps with the roll (the rubber ball, the
        # ping-pong ball): the base IS the two-tone art, so there is no feature.
        _draw_marble_rubber_ball(marble, screen, pos, r, md, sin_a, cos_a)
    else:
        _draw_marble_base(marble, screen, pos, r, style)
        pattern = MARBLE_PATTERNS.get(feature)
        if pattern is not None:
            _blit_marble_rolling_feature(marble, screen, pos, r, md, sin_a,
                                         cos_a, pattern)
    _draw_marble_gloss(marble, screen, pos, r)
    if burning:
        # The heat wash sits ON the sphere (the marble's painted feature still
        # reads through it); its fire trail is the particles it left behind it.
        _draw_marble_burn_wash(screen, pos, r, fire)
    if getattr(marble, "phase_timer", 0.0) > 0:
        # A phasing marble wears a dashed halo so the player can see that it is
        # currently passing through every block.
        _draw_marble_phase_ring(screen, pos, r)


def _draw_marble_base(marble, screen, pos, r, style):
    """Shade the sphere itself in one of the bases MARBLE_ART names.

    "sphere" is the plain ball every marble used to be; "metal" adds a polished
    band and a hard dark rim (steel, blunt, splitter); "glass" is translucent
    with a lit rim (ghost, glass, antigravity); "pebble" is mottled stone (the
    boulder).
    """
    color = marble.color
    if style == "metal":
        _draw_marble_shaded_sphere(marble, screen, pos, r, color)
        if r >= 3:
            band = pygame.Rect(0, 0, max(3, int(r * 1.1)), max(2, int(r * 1.7)))
            band.center = (pos[0] - int(r * 0.25), pos[1] - int(r * 0.1))
            pygame.draw.ellipse(screen, _shade(color, 1.35), band)
            pygame.draw.arc(screen, _shade(color, 0.5),
                            (pos[0] - r, pos[1] - r, r * 2, r * 2),
                            math.radians(200), math.radians(340), 2)
    elif style == "glass":
        if r < 2:
            pygame.draw.circle(screen, color, pos, max(1, r))
            return
        if isinstance(screen, scaled_canvas.ScaledCanvas):
            # The translucent body is a scratch layer painted at the zoom's own
            # resolution (see scaled_canvas), so the glass stays round and sharp.
            surf, layer = screen.layer((r * 2, r * 2))
            pygame.draw.circle(layer, tuple(color) + (150,), (r, r), r)
            pygame.draw.circle(layer, _shade(color, 0.55) + (170,), (r, r),
                               max(1, int(r * 0.6)))
            screen.blit_layer_centered(surf, (r * 2, r * 2), pos)
        else:
            surf = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
            pygame.draw.circle(surf, tuple(color) + (150,), (r, r), r)
            pygame.draw.circle(surf, _shade(color, 0.55) + (170,), (r, r),
                               max(1, int(r * 0.6)))
            screen.blit(surf, surf.get_rect(center=pos))
        pygame.draw.circle(screen, _shade(color, 1.25), pos, r, 1)
    elif style == "pebble":
        _draw_marble_shaded_sphere(marble, screen, pos, r, color)
        for dx, dy, size in ((-0.45, -0.3, 0.28), (0.35, -0.5, 0.22),
                             (0.1, 0.45, 0.3), (-0.5, 0.4, 0.2),
                             (0.5, 0.15, 0.18)):
            if r >= 3:
                pygame.draw.circle(
                    screen, _shade(color, 0.72),
                    (int(pos[0] + dx * r), int(pos[1] + dy * r)),
                    max(1, int(size * r)))
    else:
        _draw_marble_shaded_sphere(marble, screen, pos, r, color)


def _draw_marble_burn_glow(screen, pos, r, fire):
    """The warm halo drawn BEHIND a burning marble (see draw_marble).

    Two stacked translucent oranges make a soft ring of heat around the sphere;
    its size and opacity follow the fire's strength.
    """
    scale = min(fire, FIRE_VISUAL_CAP)
    radius = int(r + 3 + 4 * scale)
    if radius < 2:
        return
    alpha = int(45 + 35 * scale)
    _draw_round_layer(
        screen, pos, (radius * 2, radius * 2),
        ((FIRE_BODY_COLOR + (alpha,), (radius, radius), radius),
         (FIRE_CORE_COLOR + (alpha,), (radius, radius), max(1, radius - 3))))


def _draw_marble_burn_wash(screen, pos, r, fire):
    """A translucent heat wash over the marble itself (see draw_marble).

    Faint enough that the marble's painted feature still reads through it (the
    8 ball's "8", the vanilla marble's speck, a ping-pong ball's two halves),
    and stronger as the fire burns hotter.
    """
    if r < 2:
        return
    scale = min(fire, FIRE_VISUAL_CAP)
    _draw_round_layer(
        screen, pos, (r * 2, r * 2),
        ((FIRE_BODY_COLOR + (int(30 + 45 * scale),), (r, r), r),))


def _draw_round_layer(screen, center, size, discs):
    """Blit a translucent scratch square of ``size`` world px centred on CENTER.

    ``discs`` is a sequence of ``(color, (cx, cy), radius)`` circles painted onto
    it in order. The layer is painted at the zoom's own resolution on a zoomed
    board (see scaled_canvas), so a soft blob like a marble's heat halo stays
    round instead of being enlarged.
    """
    if isinstance(screen, scaled_canvas.ScaledCanvas):
        surf, layer = screen.layer(size)
        for color, at, radius in discs:
            pygame.draw.circle(layer, color, at, radius)
        screen.blit_layer_centered(surf, size, center)
        return
    surf = pygame.Surface(size, pygame.SRCALPHA)
    for color, at, radius in discs:
        pygame.draw.circle(surf, color, at, radius)
    screen.blit(surf, surf.get_rect(center=center))


def _draw_trail_flame(screen, x, y, radius, direction, fire):
    """The flame ONE burning trail particle carries (see TrailParticle.draw).

    The particle IS the flame: it stands where the marble was when the dot was
    laid and streams fire AGAINST the direction the marble was travelling then,
    so a chain of them lies along the path the marble took. A bounce cannot
    swing the fire about — the particles already laid down keep their own place
    and their own direction, and only the ones laid afterwards take the new way.

    Drawn from the board fire's two colours only (FIRE_BODY_COLOR /
    FIRE_CORE_COLOR, the pair draw_fire uses): a short orange body tapering out
    behind the dot, with a hotter yellow core inside its first half. The flame
    is a few times MAIN's trail spacing long, so neighbouring particles (laid
    TRAIL_SPACING apart) overlap into one unbroken stream, and each flickers on
    its OWN phase — taken from where it lies — so the shimmer does not run down
    the whole trail as a single wave. Its size follows the fire's strength at
    the moment the dot was laid and the dot's own shrinking radius, so the trail
    tapers away and dies out behind the marble.
    """
    if radius < 0.5:
        return
    scale = min(fire, FIRE_VISUAL_CAP)
    dx, dy = -float(direction[0]), -float(direction[1])  # against the motion
    wx, wy = -dy, dx  # across the flame, for the flicker's wander
    now = pygame.time.get_ticks() / 1000.0
    phase = (x * 0.07 + y * 0.11) % (2.0 * math.pi)
    # The orange body first, then the hotter yellow core on top of it — shorter
    # and thinner, exactly like the core inside the board fire's flames.
    for index, (thickness, reach, color) in enumerate(
            ((1.0, 1.0, FIRE_BODY_COLOR), (0.6, 0.6, FIRE_CORE_COLOR))):
        width = radius * thickness * (0.8 + 0.3 * scale)
        span = radius * reach * (1.0 + 0.8 * scale)
        steps = 2
        for i in range(steps + 1):
            t = i / steps
            flick = (0.85 + 0.15 * math.sin(now * 7.0 + phase + i + index)) * scale
            rad = width * (1.0 - 0.7 * t) * flick
            if rad < 0.6:
                continue
            off = math.sin(now * 6.0 + phase + i) * width * 0.2
            pygame.draw.circle(screen, color,
                               (int(x + dx * t * span + wx * off),
                                int(y + dy * t * span + wy * off)),
                               max(1, round(rad)))


def _draw_marble_phase_ring(screen, pos, r):
    """A dashed halo marking a marble that is phasing (no block collisions)."""
    if r < 2:
        return
    radius = r + 3
    box = (pos[0] - radius, pos[1] - radius, radius * 2, radius * 2)
    for a in range(0, 360, 30):
        pygame.draw.arc(screen, (200, 230, 255), box,
                        math.radians(a), math.radians(a + 16), 2)


def _marble_roll(marble):
    """(move_dir, sin_a, cos_a): the marble's current 3D roll.

    A ball rolls around an axis perpendicular to its motion, so the painted
    feature slides along the direction of travel, foreshortens, then hides as
    it turns around the side of the ball — a tilted 3D axis rather than a flat
    spin around the circle's center. ``sin_a`` drives the feature's sweep along
    the motion axis; ``cos_a`` drives its visibility and foreshortening (front
    when positive).
    """
    speed = np.linalg.norm(marble.velocity)
    if speed > 1e-6:
        marble._move_dir = marble.velocity / speed
    move_dir = marble._move_dir
    a = getattr(marble, "spin_angle", 0.0)
    return move_dir, math.sin(a), math.cos(a)


def _shade(color, factor):
    """Brighten (factor > 1) or darken (factor < 1) an RGB color.

    A plain multiply, unlike components.shade (which blends a fraction of the
    way toward white or black): the marble shading below wants the multiply, the
    trial tessellations want the blend.
    """
    return tuple(max(0, min(255, int(c * factor))) for c in color)


def _draw_marble_shaded_sphere(marble, screen, pos, r, color):
    """Draw a flat-shaded sphere base (darker rim + fill)."""
    pygame.draw.circle(screen, _shade(color, 0.55), pos, r)
    pygame.draw.circle(screen, color, pos, max(1, r - 1))


def _draw_marble_gloss(marble, screen, pos, r):
    """A glossy highlight near the top-left for a 3D sphere look.

    The highlight is a light reflection, so it stays put as the ball rolls
    (it does not ride the painted pattern).
    """
    if r < 2:
        return
    hr = max(2, int(r * 0.3))
    hx = pos[0] - int(r * 0.35)
    hy = pos[1] - int(r * 0.4)
    _draw_round_layer(
        screen, (hx, hy), (hr * 2, hr * 2),
        (((255, 255, 255, 120), (hr, hr), hr),
         ((255, 255, 255, 70), (hr, hr), max(1, hr - 1))))


def _draw_marble_icon(surface, center, radius):
    """A small shaded vanilla marble, drawn in a Start block's empty cell."""
    _draw_marble_shaded_sphere(None, surface, center, radius, (232, 232, 238))
    _draw_marble_gloss(None, surface, center, radius)


def _blit_marble_rolling_feature(marble, screen, pos, r, md, sin_a, cos_a, pattern_fn):
    """Blit a painted feature onto BOTH opposite sides of the rolling sphere.

    Each feature is painted once on the front hemisphere and once at the
    antipode: while the front copy rolls around the back, the opposite copy
    rolls into view, so a marble like the 8 ball always shows its design instead
    of going blank for half a turn. Each copy is squished along the motion axis
    by its own facing (``cos_a`` / ``-cos_a``), rotated to align with the motion
    direction, and slid along that axis by ``sin_a`` / ``-sin_a``.
    """
    for side in (1, -1):
        facing = cos_a * side
        if facing <= 0.0:
            continue
        size = max(6, int(r * 2))
        ang = math.degrees(math.atan2(md[1], md[0]))
        off = r * sin_a * side
        px = int(marble.position[0] + off * md[0])
        py = int(marble.position[1] + off * md[1])
        if isinstance(screen, scaled_canvas.ScaledCanvas):
            # The painted face is drawn at the zoom's own resolution, then
            # foreshortened and turned as pixels: the marking keeps its edges.
            surf, layer = screen.layer((size, size))
            pattern_fn(marble, layer, size // 2, size // 2, size)
            w = max(2, round(size * abs(facing) * layer.scale))
            surf = pygame.transform.smoothscale(surf, (w, surf.get_height()))
            surf = pygame.transform.rotate(surf, -ang)
            if layer.scale < screen.scale:
                # A deeply zoomed layer was drawn smaller (see ScaledCanvas.layer).
                grow = screen.scale / layer.scale
                surf = pygame.transform.smoothscale(
                    surf, (max(1, round(surf.get_width() * grow)),
                           max(1, round(surf.get_height() * grow))))
            screen.blit_pixels_centered(surf, (px, py))
            continue
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        pattern_fn(marble, surf, size // 2, size // 2, size)
        w = max(2, int(size * abs(facing)))
        surf = pygame.transform.smoothscale(surf, (w, size))
        surf = pygame.transform.rotate(surf, -ang)
        screen.blit(surf, surf.get_rect(center=(px, py)))


_DIGIT_ART_CACHE = {}


def _eight_digit(nominal_size):
    """The 8 ball's "8", at the size the old default font was asked for.

    The digit is drawn into the marble's roll surface, whose size follows the
    marble's own radius — Growing and Shrinking blocks change it — so the digit
    needs a size of its own and the old code built a font per marble per frame
    for it. Instead the glyph is rendered once from the shared font and scaled
    here (cached per size, like the other icon art). ``nominal_size`` is what
    that font used to be asked for, and the ink ends up half that tall, which
    is what the default font's own ink measured (a 14px "8" was 7px tall).
    """
    art = _DIGIT_ART_CACHE.get(nominal_size)
    if art is None:
        # The shared table's own face, not font(): the digit is scaled here, so
        # it must be a plain surface even while a zoomed board is being drawn.
        source = FONTS["glyph"].render("8", True, BLACK)
        ink = source.get_bounding_rect()
        scale = max(3, round(nominal_size * 0.5)) / max(1, ink.height)
        size = (max(1, round(source.get_width() * scale)),
                max(1, round(source.get_height() * scale)))
        art = pygame.transform.smoothscale(source, size)
        _DIGIT_ART_CACHE[nominal_size] = art
    return art


def _draw_marble_eight_feature(marble, surf, cx, cy, size):
    """Paint the 8 ball's white circle with a black 8 (centered at cx, cy)."""
    wr = max(2, int(size * 0.28))
    pygame.draw.circle(surf, WHITE, (cx, cy), wr)
    digit = _eight_digit(max(8, int(size * 0.4)))
    surf.blit(digit, digit.get_rect(center=(cx, cy)))


def _draw_marble_speck_feature(marble, surf, cx, cy, size):
    """Paint a small contrasting dot so a vanilla marble's roll is visible."""
    pygame.draw.circle(surf, _shade(marble.color, 0.55), (cx, cy),
                       max(2, int(size * 0.13)))


# --- The painted features (see MARBLE_ART) -----------------------------------
#
# Each one paints a marble's own marking into the small rolling surface that
# _blit_marble_rolling_feature foreshortens, so the marking turns with the ball
# exactly like the 8 ball's "8" does. They are keyed by the name MARBLE_ART uses.

def _draw_marble_rivets_feature(marble, surf, cx, cy, size):
    """Steel: four rivets around the middle of a plate."""
    r = max(1, int(size * 0.07))
    reach = size * 0.22
    for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        pygame.draw.circle(surf, _shade(marble.color, 0.45),
                           (int(cx + dx * reach), int(cy + dy * reach)), r)
    pygame.draw.circle(surf, _shade(marble.color, 1.4), (cx, cy),
                       max(1, int(size * 0.09)))


def _draw_marble_cracks_feature(marble, surf, cx, cy, size):
    """Boulder: a jagged crack running across the stone."""
    dark = _shade(marble.color, 0.5)
    pts = [(int(cx - size * 0.28), int(cy - size * 0.18)),
           (int(cx - size * 0.06), int(cy - size * 0.02)),
           (int(cx - size * 0.14), int(cy + size * 0.14)),
           (int(cx + size * 0.1), int(cy + size * 0.2)),
           (int(cx + size * 0.28), int(cy + size * 0.06))]
    pygame.draw.lines(surf, dark, False, pts, max(1, int(size * 0.06)))


def _draw_marble_arrow_feature(marble, surf, cx, cy, size):
    """Antigravity: an arrow pointing straight up (it does not fall)."""
    up = _shade(marble.color2, 0.9)
    width = max(1, int(size * 0.08))
    pygame.draw.line(surf, up, (cx, int(cy + size * 0.26)),
                     (cx, int(cy - size * 0.16)), width)
    head = [(int(cx - size * 0.16), int(cy - size * 0.08)),
            (cx, int(cy - size * 0.3)),
            (int(cx + size * 0.16), int(cy - size * 0.08))]
    pygame.draw.lines(surf, up, False, head, width)


def _draw_marble_face_feature(marble, surf, cx, cy, size):
    """Ghost: two hollow eyes and a small 'o' mouth."""
    ink = _shade(marble.color2, 0.55)
    eye = max(1, int(size * 0.1))
    for dx in (-1, 1):
        pygame.draw.circle(surf, ink, (int(cx + dx * size * 0.18),
                                       int(cy - size * 0.06)), eye)
    pygame.draw.circle(surf, ink, (cx, int(cy + size * 0.16)),
                       max(1, int(size * 0.08)), 1)


def _draw_marble_candy_feature(marble, surf, cx, cy, size):
    """Gum Ball: a scatter of sweets in the ball's own colours."""
    dot = max(1, int(size * 0.11))
    spots = ((-0.22, -0.14), (0.16, -0.2), (0.02, 0.12), (0.26, 0.16),
             (-0.2, 0.2))
    for index, (dx, dy) in enumerate(spots):
        colour = (_shade(marble.color2, 1.15) if index % 2
                  else _shade(marble.color, 1.5))
        pygame.draw.circle(surf, colour,
                           (int(cx + dx * size), int(cy + dy * size)), dot)


def _draw_marble_crack_feature(marble, surf, cx, cy, size):
    """Glass: a bright zigzag crack."""
    light = _shade(marble.color, 1.6)
    pts = [(int(cx - size * 0.24), int(cy - size * 0.2)),
           (int(cx - size * 0.02), int(cy - size * 0.04)),
           (int(cx - size * 0.12), int(cy + size * 0.06)),
           (int(cx + size * 0.08), int(cy + size * 0.14)),
           (int(cx + size * 0.22), int(cy + size * 0.3))]
    pygame.draw.lines(surf, light, False, pts, max(1, int(size * 0.06)))


def _draw_marble_pips_feature(marble, surf, cx, cy, size):
    """Loaded Ball: the five-pip face of a die."""
    ink = _shade(marble.color2, 0.8)
    pip = max(1, int(size * 0.09))
    for dx, dy in ((0, 0), (-1, -1), (1, -1), (-1, 1), (1, 1)):
        pygame.draw.circle(surf, ink,
                           (int(cx + dx * size * 0.2), int(cy + dy * size * 0.2)),
                           pip)


def _draw_marble_seam_feature(marble, surf, cx, cy, size):
    """Splitter: the seam it comes apart on, with a notch either side."""
    seam = _shade(marble.color2, 0.8)
    width = max(1, int(size * 0.07))
    pygame.draw.line(surf, seam, (cx, int(cy - size * 0.3)),
                     (cx, int(cy + size * 0.3)), width)
    for dy in (-0.16, 0.16):
        pygame.draw.circle(surf, seam, (cx, int(cy + dy * size)),
                           max(1, int(size * 0.07)))


def _draw_marble_vane_feature(marble, surf, cx, cy, size):
    """Feather: the shaft of a quill with barbs along it."""
    ink = _shade(marble.color2, 0.9)
    width = max(1, int(size * 0.06))
    pygame.draw.line(surf, ink, (int(cx - size * 0.06), int(cy + size * 0.3)),
                     (int(cx + size * 0.14), int(cy - size * 0.3)), width)
    for i in range(3):
        y = cy - size * 0.16 + i * size * 0.13
        pygame.draw.line(surf, ink, (int(cx + size * 0.02), int(y)),
                         (int(cx - size * 0.2), int(y - size * 0.1)), width)
        pygame.draw.line(surf, ink, (int(cx + size * 0.06), int(y)),
                         (int(cx + size * 0.24), int(y - size * 0.16)), width)


def _draw_marble_bar_feature(marble, surf, cx, cy, size):
    """Blunt: a heavy bar across the face, capped at both ends."""
    bar = _shade(marble.color2, 0.95)
    height = max(3, int(size * 0.2))
    rect = pygame.Rect(int(cx - size * 0.3), int(cy - height / 2),
                       int(size * 0.6), height)
    pygame.draw.rect(surf, bar, rect)
    for x in (rect.left, rect.right - max(2, height // 3)):
        pygame.draw.rect(surf, _shade(marble.color, 0.5),
                         (x, rect.top - 1, max(2, height // 3), height + 2))


def _draw_marble_bolt_feature(marble, surf, cx, cy, size):
    """Super Ball: a lightning bolt (it speeds up instead of slowing down)."""
    bolt = _shade(marble.color2, 1.1)
    pts = [(int(cx + size * 0.06), int(cy - size * 0.3)),
           (int(cx - size * 0.16), int(cy + size * 0.04)),
           (int(cx - size * 0.02), int(cy + size * 0.04)),
           (int(cx - size * 0.1), int(cy + size * 0.3)),
           (int(cx + size * 0.18), int(cy - size * 0.06)),
           (int(cx + size * 0.02), int(cy - size * 0.06))]
    pygame.draw.polygon(surf, bolt, pts)


def _draw_marble_double_feature(marble, surf, cx, cy, size):
    """bbaallll: two overlapping dots, the copy it keeps making."""
    back = _shade(marble.color2, 1.1)
    front = _shade(marble.color, 1.5)
    r = max(2, int(size * 0.16))
    pygame.draw.circle(surf, back, (int(cx - size * 0.12), int(cy)), r)
    pygame.draw.circle(surf, front, (int(cx + size * 0.12), int(cy)), r)


def _draw_marble_crown_feature(marble, surf, cx, cy, size):
    """Midas Ball: a small crown for the golden touch."""
    gold = _shade(marble.color, 1.35)
    pts = [(int(cx - size * 0.25), int(cy + size * 0.16)),
           (int(cx - size * 0.28), int(cy - size * 0.14)),
           (int(cx - size * 0.1), int(cy + size * 0.02)),
           (cx, int(cy - size * 0.22)),
           (int(cx + size * 0.1), int(cy + size * 0.02)),
           (int(cx + size * 0.28), int(cy - size * 0.14)),
           (int(cx + size * 0.25), int(cy + size * 0.16))]
    pygame.draw.polygon(surf, gold, pts)
    pygame.draw.line(surf, _shade(marble.color2, 0.8),
                     (int(cx - size * 0.24), int(cy + size * 0.18)),
                     (int(cx + size * 0.24), int(cy + size * 0.18)),
                     max(1, int(size * 0.06)))


def _draw_marble_mask_feature(marble, surf, cx, cy, size):
    """Mimic Ball: a little two-eyed mask, copying the face it meets."""
    ink = _shade(marble.color2, 0.85)
    w = max(2, int(size * 0.5))
    h = max(2, int(size * 0.3))
    mask = pygame.Rect(int(cx - w / 2), int(cy - h / 2), w, h)
    pygame.draw.ellipse(surf, _shade(marble.color, 1.45), mask)
    pygame.draw.ellipse(surf, ink, mask, max(1, int(size * 0.05)))
    eye = max(1, int(size * 0.07))
    for dx in (-0.12, 0.12):
        pygame.draw.circle(surf, ink,
                           (int(cx + dx * size), int(cy)), eye)


def _draw_marble_coin_feature(marble, surf, cx, cy, size):
    """Moneyball: a gold coin with a small dollar mark."""
    coin = max(2, int(size * 0.22))
    pygame.draw.circle(surf, _shade(marble.color2, 1.1), (cx, cy), coin)
    pygame.draw.circle(surf, _shade(marble.color, 1.5), (cx, cy), coin,
                       max(1, int(size * 0.05)))
    mark = max(1, int(size * 0.12))
    pygame.draw.line(surf, _shade(marble.color2, 0.7),
                     (cx, int(cy - mark)), (cx, int(cy + mark)),
                     max(1, int(size * 0.05)))


def _draw_marble_hex_feature(marble, surf, cx, cy, size):
    """Hex Ball: a stitched hexagon sigil."""
    ink = _shade(marble.color2, 0.8)
    light = _shade(marble.color, 1.45)
    radius = max(2.0, size * 0.25)
    pts = []
    for step in range(6):
        angle = math.radians(60 * step - 30)
        pts.append((int(cx + radius * math.cos(angle)),
                    int(cy + radius * math.sin(angle))))
    pygame.draw.polygon(surf, light, pts)
    pygame.draw.polygon(surf, ink, pts, max(1, int(size * 0.06)))
    pygame.draw.circle(surf, ink, (cx, cy), max(1, int(size * 0.06)))


# The painted features MARBLE_ART names, by key.
MARBLE_PATTERNS = {
    "speck": _draw_marble_speck_feature,
    "eight": _draw_marble_eight_feature,
    "rivets": _draw_marble_rivets_feature,
    "cracks": _draw_marble_cracks_feature,
    "arrow": _draw_marble_arrow_feature,
    "face": _draw_marble_face_feature,
    "candy": _draw_marble_candy_feature,
    "crack": _draw_marble_crack_feature,
    "pips": _draw_marble_pips_feature,
    "seam": _draw_marble_seam_feature,
    "vane": _draw_marble_vane_feature,
    "bar": _draw_marble_bar_feature,
    "bolt": _draw_marble_bolt_feature,
    "double": _draw_marble_double_feature,
    "crown": _draw_marble_crown_feature,
    "mask": _draw_marble_mask_feature,
    "coin": _draw_marble_coin_feature,
    "hex": _draw_marble_hex_feature,
}


def _draw_marble_rubber_ball(marble, screen, pos, r, md, sin_a, cos_a):
    """Draw a two-tone rubber ball whose color boundary sweeps with the roll.

    One half is ``marble.color``, the other ``marble.color2``. The boundary
    between them sits at ``sin_a * R`` along the motion axis (through the
    center at rest) and runs perpendicular to it, so as the ball rolls one
    half is revealed from the side — a 3D roll rather than a flat spin around
    the circle's center.
    """
    c1 = marble.color
    c2 = marble.color2
    _draw_marble_shaded_sphere(marble, screen, pos, r, c1)
    d = r * sin_a  # signed distance from the center to the boundary line
    if d >= r:
        pygame.draw.circle(screen, _shade(c2, 0.92), pos, r)
        return
    if d <= -r:
        return  # color1 fills the whole face
    ang_md = math.atan2(md[1], md[0])
    alpha = math.acos(max(-1.0, min(1.0, d / r)))
    a0 = ang_md + alpha
    a1 = ang_md - alpha + 2 * math.pi
    pts = []
    steps = 20
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        pts.append((int(marble.position[0] + r * math.cos(a)),
                    int(marble.position[1] + r * math.sin(a))))
    pygame.draw.polygon(screen, _shade(c2, 0.92), pts)
    pygame.draw.circle(screen, _shade(c1, 0.7), pos, r, 1)


# --- Game screens -------------------------------------------------------------

# The two cables a Gondola block rides along (see _draw_gondola_cables): a
# muted steel that reads as a wire over any trial's panel colour.
GONDOLA_CABLE_COLOR = (150, 155, 165)


def _draw_gondola_cables(game):
    """Draw the cables every cable car rides: two lines along its own lane.

    Each gondola gets a pair of lines running the length of the span its car can
    actually reach — from one of its turning points to the other, as the board
    stands (see Game._gondola_lane) — set at the two sides of its own cell, and
    drawn UNDER the blocks, so the car rides on top of them. Both ends of the
    pair are turning points rather than the board's edges: a car that meets a
    wall or a locked square's edge a third of the way along its row has a cable
    a third of a row long, and the squares it can never visit have none. The
    cables belong to the LANE, not to the car: they stay where they are while
    the car slides between them, which is what makes them read as the track —
    and another cable car is not one of the ends, so two cars sharing a lane
    have one pair of cables stretching the whole way down it (see
    Game._gondola_solids).
    """
    cars = [block for block in game.board_blocks()
            if block.has_effect(Effect.GONDOLA)]
    if not cars:
        return
    for block in cars:
        axis, _sign = game._gondola_axis(block)
        low, high = game._gondola_lane(block)
        home = game._gondola_home_rect(block)
        # floored exactly as the motion floors it (see Game._gondola_rect), so
        # the cables end where the car's own rect can end.
        near = math.floor(low)
        far = math.floor(high)
        # The rect is in WORLD pixels, so the camera offset is taken off here —
        # the cables are drawn through the same window as everything else.
        cam = game.view_camera()
        if axis == "x":
            for y in (home.top + 3, home.bottom - 3):
                pygame.draw.line(game.screen, GONDOLA_CABLE_COLOR,
                                 (home.left + near - cam[0], y - cam[1]),
                                 (home.right - 1 + far - cam[0], y - cam[1]), 2)
        else:
            for x in (home.left + 3, home.right - 3):
                pygame.draw.line(game.screen, GONDOLA_CABLE_COLOR,
                                 (x - cam[0], home.top + near - cam[1]),
                                 (x - cam[0], home.bottom - 1 + far - cam[1]), 2)


def draw(game):
    """Draw the current screen: a title/menu tab, or the full game frame."""
    if game.title_screen:
        draw_title_screen(game)
        return
    if game.achievements_open:
        draw_achievements(game)
        draw_shop_message(game)
        return
    if game.marble_selecting:
        draw_marble_select(game)
        draw_shop_message(game)
        return
    if game.upgrades_open:
        draw_upgrades(game)
        draw_shop_message(game)
        return
    if game.collection_open:
        draw_collection(game)
        draw_shop_message(game)
        return
    # The board and everything on it first, through the camera and at the run's
    # zoom (see _draw_world); the HUD then draws over it at its own size.
    _draw_world(game)
    _draw_hud(game)


def _draw_world(game):
    """Draw the board and everything the board holds, at the run's zoom.

    User requests: "allow the player to zoom in and out of the board", and
    "instead of rendering the board at a normal size and then resizing it,
    render the board at the intended size so that the board does not look grainy
    and made of pixels when zoomed in, or blurry when zoomed out."

    The board's drawing code works in WORLD pixels (through the camera, see
    Game.world_pass). While the board is zoomed it draws through a
    scaled_canvas.ScaledCanvas over the window instead of onto the window
    directly: every shape it draws is rasterised at the zoom's own resolution
    and every picture it blits is either rebuilt at that size or scaled as it
    lands, so the board IS drawn at the size the window shows it — nothing is
    rendered at one size and resized afterwards. Every block, marble, shadow,
    particle and the fire zoom together, while the HUD drawn after them (the
    bar, the marble column, the info box) keeps its own size.

    With no zoom the board is drawn straight onto the window, so an unzoomed
    frame is pixel for pixel what it was before there was a zoom at all.
    """
    zoom = game.zoom
    mouse = pygame.mouse.get_pos()
    # The idle-board work only needs to know when the pointer is over the board,
    # which is a SCREEN question (the panels float over it — see hud_panel_at);
    # the board's own drawing asks where it is in the board's pixels.
    inside_grid = (game.board_viewport().collidepoint(mouse)
                   and game.hud_panel_at(mouse) is None)
    if zoom == 1.0:
        _draw_world_contents(game, mouse, inside_grid)
        return
    render_mouse = ((mouse[0] - MARBLE_BOX_COORDS[0]) / zoom
                    + MARBLE_BOX_COORDS[0],
                    (mouse[1] - MARBLE_BOX_COORDS[1]) / zoom
                    + MARBLE_BOX_COORDS[1])
    canvas = scaled_canvas.ScaledCanvas(game.screen, zoom)
    previous = scaled_canvas.ACTIVE
    with game.world_pass(canvas):
        # The shared fonts render at the canvas's resolution while the pass
        # runs (see font).
        scaled_canvas.ACTIVE = canvas
        try:
            _draw_world_contents(game, render_mouse, inside_grid)
        finally:
            scaled_canvas.ACTIVE = previous


def _draw_world_contents(game, mouse_pos, inside_grid):
    """Everything the board holds, drawn through the camera in world pixels.

    ``mouse_pos`` is the pointer in the board's own pixels and ``inside_grid``
    says whether it is over the board at all (see _draw_world); the render pass
    hands both in so the ghost of the block in hand stands on the square the
    player is pointing at however the board is zoomed. Whatever surface the
    board is drawn on — the window at zoom 1, a ScaledCanvas when zoomed — the
    coordinates here are world pixels.
    """
    draw_background(game)
    draw_board(game)
    # The drifting dust sits on the board's empty squares and under everything
    # that stands on it (see _dust_motes).
    _draw_dust(game)

    # Everything the board holds is drawn through the CAMERA: the board is
    # infinitely large, so a square (or a marble) is drawn wherever the window
    # shows it (see Game.cell_to_screen / Game.pan_board).
    cam = game.view_camera()

    # The board holds EVERY item the player owns (see Game.ensure_board_cells):
    # a block is drawn as a block, and a component, card, action or Spirit token
    # lying on a square is drawn as the item it is. Only the blocks are physical
    # — the marble never meets the rest (see Game.board_blocks). The list is
    # taken once: the shadows below need the same squares.
    board_items = game.board_items()

    # Each item and each locked square casts a shadow under and to the right of
    # itself, onto the open board (see draw_item_shadows).
    draw_item_shadows(game, board_items)

    # The cables a cable car rides (see _draw_gondola_cables) go under the
    # blocks, so each car rides along its own lane.
    _draw_gondola_cables(game)
    # The ghost of the block in hand (drawn at the end) stands in for the block
    # it would build, so the block it would rebuild is left out while the cursor
    # is over its own square: a turned block then shows one angle, not two (see
    # Game._rotation_pending).
    if inside_grid:
        grid_x, grid_y = game.screen_to_cell(mouse_pos)
    else:
        grid_x = grid_y = None
    standing_in = None
    if (inside_grid and game.in_hand
            and game._rotation_pending(game.selected_toolbox_item)):
        standing_in = (grid_x, grid_y)
    # The structures the selected verb tool can open, so they can be boxed in
    # blue after the ordinary selection frames are drawn (see below).
    preview_rects = []
    for item in board_items:
        if isinstance(item, Block):
            if standing_in == (item.x, item.y):
                continue
            _draw_block_camera(game, item)
        elif getattr(item, "kind", None) in (None, "token"):
            continue          # a Spirit token draws itself (see draw_tokens)
        else:
            cell = game.item_cell(item)
            rect = game._board_item_rect(*cell)
            if not game.render_rect().colliderect(rect):
                continue
            preview = (game.structure_reward_preview(item)
                       if getattr(item, "kind", None) == "structure" else None)
            if preview is not None:
                # While a verb tool is selected, a structure it can open swaps
                # its icon for the pack that opening gives (user request) and
                # is boxed in blue below.
                draw_structure_reward_preview(game.screen, item, rect, preview)
                preview_rects.append(rect)
            else:
                draw_shop_item(game.screen, item, rect)
            if game.is_shop_offer(item) and not game.is_free_structure(item):
                # A shop offer is not the player's yet: it wears a padlock and
                # a chain until it is bought (user request: "add a lock-and
                # chain ui icon over a shop item to show that has not been
                # bought yet"). Its price is only shown on hover (see
                # info_layout).
                draw_locked_marker(game, rect)
                continue
            if (getattr(item, "kind", None) == "card"
                    and game._card_disabled(item)):
                # A card the Card cutter trial cut is dimmed, so the player can
                # see which one stopped working for the run.
                _wash(game.screen, rect, (0, 0, 0, 140))
    # Selected items are colour-coded by their role in the selection (see
    # Game.selection_color): green for the actor about to be used, red for the
    # targets behind it, and yellow for an actor whose independent use needs no
    # targets.
    for item in game.selection:
        cell = game.item_cell(item)
        if cell is None:
            continue
        rect = game._board_item_rect(*cell)
        pygame.draw.rect(game.screen, game.selection_color(item), rect, 3)
    # Every structure the selected tool can open is boxed in blue, over the
    # role frame above, so a door that tool reaches reads blue while its face
    # shows the pack it holds (user request).
    for rect in preview_rects:
        pygame.draw.rect(game.screen, BLUE, rect, 3)

    # The board title used to sit at the top-left of the window; it is gone
    # (user request: "Remove the board's label").

    # Fire along the top edge of the board while the score passes the run.
    draw_fire(game)

    # The juice a score threw — sparks, rings and shards (see
    # Game._emit_fx) — is drawn HERE: over the blocks, so a hit reads, and
    # UNDER the ghost of the block in hand and UNDER the marble, so nothing it
    # draws can ever hide where the ball is or where it is going (user request:
    # "make sure ui effects don't get in the way of the player being able to
    # understand where the marble is going and what is getting triggered").
    for particle in getattr(game, "fx_particles", ()):
        particle.draw(game.screen, cam)

    if (inside_grid and game.in_hand
            and not game.is_cell_locked(grid_x, grid_y)):
        held = game.selected_toolbox_item
        if not game.in_hand_is_block():
            # Any other item — a component, a card, an action, a shop offer of
            # any kind — is MOVED to the cell as itself (see _move_item_to), so
            # the preview is the item in the cell, not a block built from it.
            cell = game._board_item_rect(grid_x, grid_y)
            draw_shop_item(game.screen, held, cell)
            pygame.draw.rect(game.screen, WHITE, cell, 1)
        else:
            ghost = Block(
                grid_x,
                grid_y,
                shape=game.selected_shape,
                effect=game.selected_effect,
                scorer=game.selected_scorer,
                scorer_amount=game.selected_scorer_amount,
                angle=game.current_block_angle,
                portal_number=getattr(game.selected_toolbox_item, "portal_number", 0),
                key_number=getattr(game.selected_toolbox_item, "key_number", 0),
                quality=Quality.of(getattr(game, "selected_toolbox_item", None)),
                origin=(MARBLE_BOX_COORDS[0] - cam[0], MARBLE_BOX_COORDS[1] - cam[1]),
            )
            draw_block(ghost, game.screen, ghost=True)

    # The X-ray trial: the marble and its trail are still SIMULATED (they score
    # and leave their dots) but nothing of them is drawn, so the player has to
    # reason about where the marble is instead of watching it.
    hidden = game._has_trial(Trial.X_RAY)
    if not hidden:
        for particle in game.trail_particles:
            particle.draw(game.screen, cam)
        for marble in game.marbles:
            _draw_marble_camera(game, marble)
    for particle in game.score_particles:
        particle.draw(game.screen, cam)
    draw_tokens(game)


def _draw_hud(game):
    """Draw the HUD over the board: the bar, the message line, the overlays.

    None of this is part of the board, so none of it is zoomed with it (see
    _draw_world): the plates, the marble column and the info box keep the size
    they have always had, however far the board behind them is zoomed.

    The HUD is two layers for the mouse parallax (user request: "add a parallax
    effect ... with the top bar and marble area hovers over the background
    (meaning that they move less than the background as the player moves their
    mouse)"): the BAR and marble column are drawn into a layer of their own and
    blitted `Game.hud_parallax` off centre — a pixel or two, a third of the
    world's slide, so they read as hovering over the board — while everything
    that must stay readable, and the open pack's pop-up above all, is drawn on
    the screen itself and never moves.
    """
    _draw_hud_bar(game)
    _draw_hud_front(game)


def _draw_hud_bar(game):
    """The hovering layer: the bar's plates, the marble column and the tiles.

    Drawn straight onto the screen when the pointer is in the middle of the
    window (the parallax is nothing), and into a layer of its own blitted
    `Game.hud_parallax` off centre when it is not (see _hud_layer).
    """
    offset = game.hud_parallax()
    if offset == (0, 0):
        _draw_hud_bar_contents(game)
        return
    screen = game.screen
    layer = _hud_layer(screen.get_size())
    layer.set_clip(None)
    layer.fill((0, 0, 0, 0))
    game.screen = layer
    try:
        _draw_hud_bar_contents(game)
    finally:
        game.screen = screen
    screen.blit(layer, offset)


def _draw_hud_bar_contents(game):
    """Everything that hovers over the board: the bar, its tiles, the message."""
    # The bar is three PANELS floating over the board (user request: "Make each
    # part of the top bar an overlay over the board instead of a separate
    # section, so each part of the top bar should have a gap between it and the
    # edge of the screen"): the player's own numbers on the left, the run's score
    # in the middle (which only exists while a roll is being played — see
    # draw_score_panel), the run's trial and the buttons on the right, and the
    # marble column down in the bottom-right corner.
    draw_top_bar(game)
    # The HOME button hangs under the bar's board-square row, outside the panel
    # (see HOME_BUTTON_RECT), so it draws with the HUD rather than inside the
    # panel's clip. The roll-speed toggle sits directly under it.
    draw_home_button(game)
    draw_roll_speed_button(game)
    # The bar is the three sections and nothing else, so the game's message line
    # draws in the bottom-left corner of the screen (see draw_shop_message).
    draw_shop_message(game)
    # The action-upgrade tile is a tile of its own rather than bar furniture, so
    # it draws over the board under the bar's right end (see its own note).
    draw_inaccessible(game)
    draw_action_upgrade_button(game)


def _draw_hud_front(game):
    """The front layer: what sits over the board and must not shift at all."""
    # An OPEN PACK's overlay goes over the play screen but UNDER the sidebar:
    # the sidebar is the info box that follows the mouse, so hovering an option
    # in the overlay reads out what that option is (see draw_pack_overlay). It
    # is the FRONT of the screen (user request: "If a pack is open, its pop-up
    # should be shown as in the very front of the screen"), so it takes no part
    # in the parallax.
    draw_pack_overlay(game)
    # The SHOP structure's counter draws in the same layer: over the play screen
    # and under the sidebar, so hovering an offer reads it out.
    draw_shop_overlay(game)
    draw_sidebar(game)
    draw_game_over(game)
    # The DECK overlay is a look at everything the player owns: it covers the
    # play screen (and the pack overlay's own panel) until it is closed. At game
    # over it is only drawn as the KEEP picker (see Game.open_gameover_keep_picker),
    # over the game-over screen so the player can choose items to carry forward.
    if game.deck_open() and (not game.game_over or game.gameover_keep_picking()):
        draw_deck_overlay(game)
    # The bottom popups (achievement unlocks, collection discoveries) draw
    # last so they sit on top of the HUD.
    draw_popups(game)


_HUD_LAYERS = {}
# How many HUD layers are kept: one per window size, and the window is one size.
HUD_LAYER_CACHE = 2


def _hud_layer(size):
    """A reusable transparent surface of ``size`` for the hovering HUD layer.

    The bar and marble column are drawn into it and blitted a pixel or two off
    centre (see _draw_hud_bar), which needs a surface that can hold them with
    NOTHING behind them — so it is per-pixel alpha and cleared before each
    frame.
    """
    layer = _HUD_LAYERS.get(size)
    if layer is None:
        while len(_HUD_LAYERS) >= HUD_LAYER_CACHE:
            _HUD_LAYERS.pop(next(iter(_HUD_LAYERS)))
        layer = pygame.Surface(size, pygame.SRCALPHA)
        _HUD_LAYERS[size] = layer
    return layer


def draw_fire(game):
    """Draw the flat, solid-colour marble-box fire along the board's BOTTOM edge.

    The animation lives in fire.py and uses the same two solid fire colours as
    a burning marble's halo/trail (see FIRE_BODY_COLOR / FIRE_CORE_COLOR). The
    fire rises from the bottom edge of the board, stays inside the board's
    width, and sits UNDER the HUD so the plates and message line stay readable.

    The fire used to rise from the top edge of the screen (user request: "Move
    the fire, which is currently on the top edge of the screen, to the bottom
    edge of the screen").
    """
    fire.draw(game)


def shake_amount(intensity):
    """How far the screen is thrown off-centre, in pixels, at this fire strength.

    User request: "Add screen shake with a shake amount proportional to fire
    intensity." The throw grows in a straight line with the intensity, from
    nothing at a cold board to `SHAKE_MAX_PIXELS` at `FIRE_MAX_INTENSITY` (the
    cap the fire itself stops at), so no flame can shake the screen harder than a
    maximal fire does.
    """
    scale = max(0.0, min(intensity, FIRE_MAX_INTENSITY)) / FIRE_MAX_INTENSITY
    return SHAKE_MAX_PIXELS * scale


def burst_amount(timer):
    """How far a HIT throws the screen, in pixels, with ``timer`` seconds left.

    User request: "add screen shake when a bomb goes off." A bang is its own
    source of shake — the fire's throw follows the score, so a bomb on a board
    that is not burning would otherwise shake nothing — and it is a one-off: the
    throw is `SHAKE_BURST_PIXELS` at the instant of the bang and falls in a
    straight line to nothing over `SHAKE_BURST_SECONDS` (see Game._shake_burst,
    which sets the timer).
    """
    timer = max(0.0, float(timer))
    if timer <= 0.0:
        return 0.0
    return SHAKE_BURST_PIXELS * min(1.0, timer / SHAKE_BURST_SECONDS)


def kick_amount(timer, pixels):
    """How far a landing HIT throws the screen, in pixels, with ``timer`` left.

    The juice sprint's own source (user request: "Start on the juice sprint,
    but make sure ui effects don't get in the way ... and what is getting
    triggered"): a scoring hit throws the screen by at most
    ``juice.SHAKE_KICK_MAX_PIXELS`` (3 px — half the fire's hardest throw and
    less than a third of a bomb's), falling in a straight line to nothing over
    ``juice.SHAKE_KICK_SECONDS``. ``pixels`` is the hardest kick the game has
    landed (see Game._shake_kick). A game that has landed no hit reads (0, 0).
    """
    timer = max(0.0, float(timer))
    if timer <= 0.0 or pixels <= 0.0:
        return 0.0
    return float(pixels) * min(1.0, timer / juice.SHAKE_KICK_SECONDS)


def shake_offset(game):
    """The screen's shake this frame: (dx, dy) pixels to present the frame at.

    Three sources throw the frame, and the bigger one wins: the FIRE, whose
    throw is `shake_amount` long while the score is over the run; a BOMB's own
    burst (`burst_amount` — user request: "add screen shake when a bomb goes
    off"); and a scoring HIT's kick (`kick_amount`, bounded by
    juice.SHAKE_KICK_MAX_PIXELS). The direction is wherever the clock's jitter
    currently points — two swings at different speeds, so the screen never
    settles into a lean — and all of them die away to (0, 0), which is what
    makes this free to call every frame.
    """
    amount = shake_amount(getattr(game, "fire_intensity", 0.0))
    amount = max(amount, burst_amount(getattr(game, "shake_burst_timer", 0.0)))
    amount = max(amount, kick_amount(getattr(game, "shake_kick_timer", 0.0),
                                     getattr(game, "shake_kick_pixels", 0.0)))
    if amount <= 0.0:
        return (0, 0)
    now = pygame.time.get_ticks() / 1000.0
    dx = math.sin(now * SHAKE_RATE) * amount
    dy = math.cos(now * SHAKE_RATE * 1.7) * amount
    return (round(dx), round(dy))


def draw_top_bar(game):
    """Draw the bar's PANELS over the board, and what lives in them.

    The bar is no longer one plate across the top of the screen (user request:
    "Make each part of the top bar an overlay over the board instead of a separate
    section, so each part of the top bar should have a gap between it and the edge
    of the screen"): each part is a rounded panel floating over the board with
    `PANEL_GAP` of board showing around it. The left panel holds the player's
    six stat boxes, the right one the trial box and the buttons, and the score
    panel in the middle holds the run's numbers (see draw_score_panel). The
    marble column hangs in the bottom-right corner, outside the bar altogether
    (see draw_marble_column).
    """
    for panel in (TOP_BAR_LEFT_RECT, TOP_BAR_RIGHT_RECT):
        _draw_panel(game.screen, panel)
    previous_clip = game.screen.get_clip()
    try:
        game.screen.set_clip(TOP_BAR_LEFT_RECT)
        draw_stat_boxes(game)                    # LEFT: the six stat boxes
        game.screen.set_clip(TOP_BAR_RIGHT_RECT)
        draw_bar_buttons(game)                   # RIGHT: trial + the buttons
    finally:
        game.screen.set_clip(previous_clip)
    draw_score_panel(game)                       # MIDDLE: the nine score boxes
    draw_marble_column(game)                     # the bottom-right column


def _draw_panel(screen, rect):
    """One of the bar's floating panels: a dark plate with a lit edge."""
    pygame.draw.rect(screen, BAR_COLOR, rect, border_radius=8)
    pygame.draw.rect(screen, (64, 64, 78), rect, 2, border_radius=8)


def draw_score_panel(game):
    """Draw the score panel: the middle plate with the nine score boxes in it."""
    _draw_panel(game.screen, SCORE_PANEL_RECT)
    previous_clip = game.screen.get_clip()
    game.screen.set_clip(SCORE_PANEL_RECT)
    try:
        draw_score_boxes(game)
    finally:
        game.screen.set_clip(previous_clip)


def draw_bar_buttons(game):
    """Draw the bar's RIGHT section: the trial box and the button rows.

    The trial display takes the section's left half — it is the run's rule, and
    its two halves are its two buy options (see draw_trial_display) — and the
    right half stacks three rows: MAIN MENU, DECK, and the board-square row, in
    that order from the top (user request: "In its right half, from the top, it
    contains the main menu button, the deck view button, and the board square
    button, in that order"). That last row is the old single board-square button
    split in two — BUY on the left, UNLOCK on the right (user request: "split the
    board square button into 2 buttons: one that buys a board square, and the
    other that unlocks board squares when toggled").
    """
    draw_trial_box(game)
    draw_button(game, RETURN_TO_MENU_BUTTON_RECT, "MAIN MENU",
                    (60, 60, 80), (82, 82, 108), (46, 46, 62), border_width=2,
                    label_font=game.small_font)
    draw_deck_button(game)
    draw_board_unit_button(game)
    draw_unlock_button(game)


# The trial display's description: how many tiny-font lines the box has room
# for under its title and above its tier (see draw_trial_box).
TRIAL_DESC_LINES = 3


def _draw_trial_pair(game, box, trials):
    """Draw the TWO trials a difficulty-5 run plays at once, stacked.

    User request: "add a difficulty, difficulty 5, which has 2 trials per
    level." The display is one trial wide and one trial tall, so each trial
    takes half of it: its name in its own tier's colour (the rarity still
    shows) over its rule, wrapped to the two lines that half has room for.
    """
    mini = font("mini")
    band = (box.height - 6) // len(trials)
    for index, trial in enumerate(trials):
        top = box.top + 4 + index * band
        tier = Rarity.of_kind("trial", trial)
        colour = Rarity.color(tier) if tier is not None else (255, 215, 0)
        name = Trial.name(trial)
        name_surf = _fit_font(game, name, box.width - 12).render(
            name, True, colour)
        game.screen.blit(name_surf, name_surf.get_rect(midtop=(box.centerx, top)))
        y = top + name_surf.get_height() + 1
        lines = game._wrap_text(Trial.description(trial), mini, box.width - 12)
        for line in lines[:2]:
            line_surf = mini.render(line, True, (220, 220, 220))
            game.screen.blit(line_surf,
                             line_surf.get_rect(midtop=(box.centerx, y)))
            y += line_surf.get_height() + 1


def draw_trial_box(game):
    """Draw the current run's trial in the bar's right section, left half.

    The trial's own TIER is written under its rule, in the tier's colour: a trial
    has a rarity like every other entry in the collection (user request: "give
    each trial a rarity"), and the tier is also how often the draw hands it over
    (see Game._roll_trial), so the display is where the player learns that a
    doubled target is the rarest kind of run modifier and a longer run the
    commonest.

    A difficulty-5 run plays TWO trials at once (see Game.active_trials), so the
    display splits in half and names both (see _draw_trial_pair).
    """
    trials = game.active_trials
    if not trials and not game.trials_enabled:
        # No trial, and no way to buy one back: nothing worth a display.
        return
    box = TRIAL_BOX_RECT
    # The display is a panel like the inventory and the shop (see panel_fill),
    # so it takes the run's palette with them: the trial's tile is the SCREEN's
    # background (see draw_background), not the box's own fill.
    pygame.draw.rect(game.screen, panel_fill(game), box, border_radius=8)
    pygame.draw.rect(game.screen, (255, 215, 0), box, 2, border_radius=8)
    if len(trials) > 1:
        _draw_trial_pair(game, box, trials)
    else:
        tier = (Rarity.of_kind("trial", trials[0]) if trials else None)
        if not trials:
            title = "NO TRIAL"
            desc = "This level is played without a trial."
        else:
            title = Trial.name(trials[0])
            desc = Trial.description(trials[0])
        title_surf = _fit_font(game, title, box.width - 12).render(
            title, True, (255, 215, 0))
        game.screen.blit(title_surf, title_surf.get_rect(
            center=(box.centerx, box.top + 13)))
        lines = game._wrap_text(desc, game.tiny_font, box.width - 16)
        y = box.top + 31
        for line in lines[:TRIAL_DESC_LINES]:
            line_surf = game.tiny_font.render(line, True, (220, 220, 220))
            game.screen.blit(line_surf,
                             line_surf.get_rect(midtop=(box.centerx, y)))
            y += line_surf.get_height() + 2
        if tier is not None:
            # ...and the trial's tier along the bottom of the display, in its own
            # colour, so the box says how rare this run's rule is.
            label = game.tiny_font.render(Rarity.name(tier), True,
                                          Rarity.color(tier))
            game.screen.blit(label, label.get_rect(midbottom=(box.centerx,
                                                              box.bottom - 4)))
    # While the trial can still be bought, hovering the display reveals its two
    # options: the left half swaps the trial, the right half turns it off.
    if game.trial_options_available() and box.collidepoint(pygame.mouse.get_pos()):
        draw_trial_options(game, box)


def draw_trial_options(game, box):
    """Overlay the trial display's two buy options (drawn while hovering it).

    The left half buys a DIFFERENT random trial for game.trial_change_cost() and
    the right half buys no trial at all for game.trial_disable_cost() — the fees
    the game will actually charge, so the Challenger card's half-price trials
    show as half price (see Card.CHALLENGER). An affordable, meaningful option is
    blue like the trigger-limit upgrade overlay; an unaffordable one (or the
    right half while there is no trial to remove) is grey. Returns the two rects
    it drew, (left, right).
    """
    half = box.width // 2
    rects = (pygame.Rect(box.x, box.y, half, box.height),
             pygame.Rect(box.x + half, box.y, box.width - half, box.height))
    options = ((rects[0], "CHANGE", game.trial_change_cost(), True),
               (rects[1], "DISABLE", game.trial_disable_cost(),
                bool(game.active_trials)))
    for rect, label, cost, meaningful in options:
        usable = meaningful and game.cash >= cost
        # The two halves are buttons too, so they read like the bar's own: lit
        # under the pointer, darker and a pixel down while one is held (user
        # request: "add hover/press on bar buttons").
        hovered, pressed = button_state(rect)
        if usable:
            fill = (34, 42, 135, 250) if pressed else (
                (60, 74, 215, 250) if hovered else (45, 55, 175, 250))
        else:
            fill = (56, 56, 62, 250) if pressed else (72, 72, 78, 250)
        lift = (BUTTON_PRESS_DROP if pressed
                else (-BUTTON_HOVER_LIFT if hovered else 0))
        # Nearly opaque: the option replaces what the display showed, so the
        # trial's own text never reads through the label.
        overlay = pygame.Surface(rect.size, pygame.SRCALPHA)
        overlay.fill(fill)
        game.screen.blit(overlay, rect.topleft)
        pygame.draw.rect(game.screen, WHITE, rect, 2)
        text = game.tiny_font.render(label, True, WHITE)
        game.screen.blit(text, text.get_rect(
            center=(rect.centerx, rect.top + 15 + lift)))
        price = game.tiny_font.render(f"${cost}", True,
                                      YELLOW if usable else (255, 120, 120))
        game.screen.blit(price, price.get_rect(
            center=(rect.centerx, rect.bottom - 15 + lift)))
    return rects


# The nine score boxes of the bar's middle section, in reading order: the key,
# the label written over the box, and the colour its number is drawn in. The top
# row is distance, required score and time; the middle row chips, total and mult
# (user request: "Make the top row of the middle section in the top bar have the
# following order: distance, required score, time. the middle row should have the
# following order: chips, total score, mult."); the bottom row is the three
# score factors.
SCORE_BOXES = (
    ("distance", "DISTANCE", (220, 220, 230)),
    ("required", "REQUIRED", RED),
    ("time", "TIME", BLUE),
    ("chips", "CHIPS", GREEN),
    ("total", "TOTAL", WHITE),
    ("mult", "MULT", BLUE),
    ("distance_score", "DIST SCORE", BLUE),
    ("time_score", "TIME SCORE", BLUE),
    ("unique_score", "UNIQUE", BLUE),
)

# The filled score boxes: background and the contrasting ink for both their
# caption and number. User request: "make the background of the CHIPS box
# green, the MULT box blue, the TOTAL white, and the REQUIRED red. change the
# color of the text inside so they are still visible."
SCORE_BOX_STYLES = {
    "required": (RED, BLACK),
    "chips": (GREEN, BLACK),
    "total": (WHITE, BLACK),
    "mult": (BLUE, WHITE),
}


def score_box_style(key):
    """(background, text) for a filled score box, or None for a plain one."""
    return SCORE_BOX_STYLES.get(key)


def score_box_key(index):
    """The reading a score box shows (see SCORE_BOXES)."""
    return SCORE_BOXES[index][0]


def _marble_distance(game):
    """How far the run's marble has travelled (px), or 0 before a roll."""
    return sum(getattr(marble, "distance", 0.0) for marble in game.marbles)


def _fmt_score(value):
    """A score number as the bar prints it: a tenth, or scientific notation.

    User request: "If the player's total score, chips, and/or mult cannot fit in
    its box and is over 1 billion, convert it to scientific notation." A
    billion is where a score stops being readable at a glance (and where the
    box runs out of room), so anything past it is written as "1.23e+09" rather
    than a wall of digits.
    """
    if abs(value) >= 1e9:
        return f"{value:.2e}"
    return _fmt_tenth(value)


def score_box_value(game, key):
    """The number a score box shows, as text (see SCORE_BOXES).

    DISTANCE and TIME are what the marble did, REQUIRED is the score the level
    asks for, CHIPS and MULT are the pair that decide the sort
    TOT = (chips x mult) ^ exponent with TOTAL as their product raised, and the
    last three rows are the three factors the run earns for its distance, its
    pace and how many different things it touched — each a share of its full
    credit, 1.00 being the best (see Game._score_factors). The three big score
    numbers turn scientific past a billion (see _fmt_score).
    """
    time_good, dist_good, uniq_good, _unique_types = game._score_factors()
    if key == "distance":
        return f"{_marble_distance(game):.0f}px"
    if key == "time":
        return f"{game.run_time:.1f}s"
    if key == "chips":
        return _fmt_score(game.score_chips)
    if key == "mult":
        return _fmt_score(game.score_mult)
    if key == "total":
        return _fmt_score(game.score_total)
    if key == "required":
        return _fmt_tenth(max(int(getattr(game, "required_score", 0) or 0), 0))
    if key == "distance_score":
        return f"{dist_good:.2f}"
    if key == "time_score":
        return f"{time_good:.2f}"
    if key == "unique_score":
        return f"{uniq_good:.2f}"
    raise KeyError(key)


def _score_box_text(game, key):
    """The text one score box shows, with the three big numbers rolling up.

    User request: "Start on the juice sprint ..." The count-up is a DISPLAY
    only: `score_box_value` still answers the number the run has really got (and
    everything that reads the score — the target, the fire, the save — reads
    that), while the box shows the value travelling up to it (see
    Game._tick_score_display). The required score, the distance, the pace and
    the three factors are drawn as they are.
    """
    if key in ("chips", "mult", "total"):
        shown = getattr(game, "score_display", {}).get(key)
        if shown is not None:
            return _fmt_score(shown)
    return score_box_value(game, key)


def draw_score_box(game, index):
    """Draw one of the middle section's nine score boxes."""
    key, label, colour = SCORE_BOXES[index]
    rect = pygame.Rect(SCORE_BOX_RECTS[index])
    style = score_box_style(key)
    if style is None:
        fill, border, caption_colour = (34, 34, 42), (64, 64, 78), (150, 150, 166)
    else:
        fill, text_colour = style
        border = shade(fill, -0.45)
        caption_colour = colour = text_colour
    pygame.draw.rect(game.screen, fill, rect, border_radius=4)
    pygame.draw.rect(game.screen, border, rect, 1, border_radius=4)
    caption = game.tiny_font.render(label, True, caption_colour)
    if caption.get_width() > rect.width - 4:
        caption = font("mini").render(label, True, caption_colour)
    game.screen.blit(caption, caption.get_rect(midtop=(rect.centerx, rect.top + 1)))
    text = _score_box_text(game, key)
    value = _fit_font(game, text, rect.width - 6).render(text, True, colour)
    game.screen.blit(value, value.get_rect(center=(rect.centerx, rect.top + 20)))


def draw_score_boxes(game):
    """Draw the middle panel's nine score boxes (see SCORE_BOXES).

    User request: "the middle box contains the score display ... separate each
    part of the display into organized boxes: these are distance, time, chips,
    mult, total score, required score, distance score, time score, and
    uniqueness score."
    """
    for index in range(len(SCORE_BOXES)):
        draw_score_box(game, index)


def draw_token(screen, token, rect):
    """Draw one Spirit token as the block it kept.

    A token IS a block (see ScorerToken), so it is drawn the way that block was
    drawn on the board — its shape, its effect icons and its scorer colour —
    moved into the token slot for the drawing alone (see _token_visual). A
    limited token carries a small gold number badge showing the runs it has
    left; a PERMANENT token (a v2 Spirit) gets a gold frame instead.
    """
    draw_block(_token_visual(token, rect), screen)
    if token.runs_left is None:
        pygame.draw.rect(screen, (255, 215, 0), rect, 2)
        return
    badge = font("mini").render(str(token.runs_left), True, (255, 215, 0))
    screen.blit(badge, (rect.right - badge.get_width() - 1, rect.top + 1))


def _token_visual(token, rect):
    """A copy of a token's block, sitting in the token slot, for drawing.

    The copy carries the block's look (shape, effects, scorer, angle, rolled
    magnitudes) but its rect is the slot's, so draw_block renders it in the
    token column without moving the stored block — the stored block's own cell
    is what the board-relative payoffs still read.
    """
    block = token.block
    visual = Block(0, 0, shape=block.shape, effect=Effect.NONE,
                   scorer=block.scorer, scorer_amount=block.scorer_amount,
                   angle=block.angle, effects=list(block.effects),
                   effect_amounts=dict(getattr(block, "effect_amounts", None) or {}))
    visual.rect = pygame.Rect(rect)
    # A token is never "used up": it fires again next run, so it never wears a
    # block's red spent outline.
    visual.triggers_left = 1
    visual.spin = getattr(block, "spin", 0.0)
    visual._refresh_geometry()
    return visual


def draw_tokens(game):
    """Draw the Spirit tokens where they lie on the board.

    A token is part of what the player owns, so it stands on a board square like
    every other item (see Game._token_rect) and is drawn there as the block it
    kept (see ScorerToken). Each fires once per run it covers, as if the marble
    had collided with it: the payoffs that belong to the run's start fire then,
    and a multiplier block is held for the run's END instead (see ScorerToken).
    """
    for i, token in enumerate(game.tokens):
        rect = game._token_rect(i)
        if rect is not None:
            draw_token(game.screen, token, rect)


def _draw_upgrade_tile(game, rect, label_text, cost):
    """The shared look of the upgrade button under the trial box."""
    pygame.draw.rect(game.screen, (60, 60, 90), rect)
    pygame.draw.rect(game.screen, WHITE, rect, 2)
    label = game.tiny_font.render(label_text, True, WHITE)
    game.screen.blit(label, label.get_rect(
        center=(rect.centerx, rect.centery - 6)))
    price = game.tiny_font.render(f"${cost}", True,
                                  WHITE if game.cash >= cost else RED)
    game.screen.blit(price, price.get_rect(
        center=(rect.centerx, rect.centery + 7)))


def draw_action_upgrade_button(game):
    """Draw the UPGRADE button for the selected action, pack or block.

    The action row it used to sit beside is gone — actions lie on the board now
    — so the button keeps its own small tile in the right-hand column, and it is
    drawn only while something upgradeable is selected, which is exactly when it
    can be clicked. The question is Game.can_buy_action_upgrade, so a card with
    no upgrade (see Action.can_upgrade), one already at v2 and one still packed
    and unspent all get no button: there would be nothing for the cash to buy
    (user request: "some actions have a 'v2' ui that shows that they can be
    upgraded to have more abilities. if they cannot be upgraded, then the ui is
    lying ... remove that ui for that action").

    A selected PACK gets the same tile (user request: "the player can upgrade any
    pack's size for a certain price"): it shows what one size step costs and
    what it buys, and nothing is drawn once the pack is at the top of its ladder
    (a ball pack's top is its max level).

    A selected BLOCK gets it too (user request: "add a button below the trial
    box when a block is selected that raises that block's trigger limit"): the
    tile names the trigger upgrade and its price (see Game._trigger_upgrade_cost,
    so Coupon and Inflation show the real cost). An unowned shop offer gets no
    tile, since the upgrade would be refused anyway.
    """
    action = game.selected_action
    rect = ACTION_UPGRADE_RECT
    if action is None:
        selected = getattr(game, "selected_toolbox_item", None)
        if getattr(selected, "kind", None) == "pack" and game.pack_next_size(selected):
            _draw_upgrade_tile(game, rect, "UPGRADE PACK",
                               game.pack_upgrade_cost(selected))
            return
        if (isinstance(selected, (Block, BlockItem))
                and not game.is_shop_offer(selected)):
            _draw_upgrade_tile(game, rect, "TRIGGER +1",
                               game._trigger_upgrade_cost(selected))
        return
    if not game.can_buy_action_upgrade(action):
        return
    _draw_upgrade_tile(game, rect, "UP", game._action_upgrade_cost(action))


def draw_inaccessible(game):
    """Draw the items the Odyssey card has put away, right of the tokens.

    One slot per banked item, in the order they were put away, each drawn the
    way it was drawn in the inventory (draw_shop_item) so a banked block looks
    like the block it is. The column is the same panel the tokens use, one
    column further right (see Game.inaccessible_rect), and nothing is drawn
    while the player has banked nothing.
    """
    if not game.inaccessible:
        return
    x, y = INACCESSIBLE_COORDS[0], INACCESSIBLE_COORDS[1]
    draw_marble_box(game.screen, x, y, 1, len(game.inaccessible))
    for i, item in enumerate(game.inaccessible):
        draw_shop_item(game.screen, item, game.inaccessible_rect(i))
    label = game.small_font.render("AWAY", True, WHITE)
    game.screen.blit(label, (x, y + len(game.inaccessible) * GRID_SIZE + 4))


def cash_caption_rect(game):
    """The screen rect of the bar's CASH stat box (the leftmost of the six).

    The box holds the purse and the bar under it (see draw_stat_boxes); hovering
    it is not a thing of its own, so the rect is only needed by the drawing.
    """
    return pygame.Rect(STAT_BOX_RECTS[0])


def last_run_cash_rect(game):
    """The screen rect of the bar's LAST RUN stat box (the second of the six).

    The box is what the player hovers to see where the last run's cash came from
    (Game._info_target_at turns it into a hover target), so the rect is measured
    here and shared by the drawing and the hit test.
    """
    return pygame.Rect(STAT_BOX_RECTS[1])


def character_box_rect(game):
    """Where the character's speech bubble sits on the current screen."""
    rect = pygame.Rect(CHARACTER_BOX_RECT)
    if getattr(game, "title_screen", False):
        # The title screen's own PROFILE button occupies the bottom-left
        # corner, so Pip speaks just above it instead.
        rect.bottom = PROFILE_BUTTON_RECT.top - 8
    return rect


def character_line(game):
    """What the character is saying: a fresh helper line, or the tutorial."""
    if getattr(game, "shop_message", ""):
        return game.shop_message
    if tutorial.is_active():
        return tutorial.current_text()
    return ""


def _character_text_area(box):
    size = CHARACTER_PORTRAIT_SIZE
    left = box.x + CHARACTER_BOX_PAD * 2 + size
    width = max(1, box.right - CHARACTER_BOX_PAD - left)
    top = box.y + CHARACTER_BOX_PAD + CHARACTER_NAME_HEIGHT
    bottom = box.bottom - CHARACTER_BOX_PAD
    return pygame.Rect(left, top, width, max(1, bottom - top))


def shop_message_layout(game, message):
    """Lay one of the character's lines out inside the speech bubble.

    The yellow helper text is Pip's dialogue now (see character.py): a short
    line uses the small font, while a longer one wraps onto up to three tiny
    lines inside the bubble's text area. Returns (lines, rect): the rendered
    line surfaces and the rect they fill.
    """
    box = character_box_rect(game)
    area = _character_text_area(box)
    msg = game.small_font.render(message, True, YELLOW)
    if msg.get_width() <= area.width and msg.get_height() <= area.height:
        lines = [msg]
        face = game.small_font
    else:
        face = game.tiny_font
        lines = [face.render(line, True, YELLOW)
                 for line in game._wrap_text(message, face, area.width)]
        lines = lines[:CHARACTER_MAX_LINES]
    height = sum(line.get_height() + 1 for line in lines) - 1
    top = area.y + max(0, (area.height - height) // 2)
    rect = pygame.Rect(area.x, top, area.width, max(1, height))
    return lines, rect


def _draw_character_portrait(screen, box):
    """Draw the little marble face who owns the helper text."""
    size = CHARACTER_PORTRAIT_SIZE
    portrait = pygame.Rect(box.x + CHARACTER_BOX_PAD,
                           box.y + (box.height - size) // 2, size, size)
    cx, cy = portrait.center
    radius = size // 2 - 2
    pygame.draw.circle(screen, character.ACCENT, (cx, cy), radius)
    pygame.draw.circle(screen, (26, 24, 18), (cx, cy), radius, 2)
    pygame.draw.circle(screen, character.COLOR, (cx, cy), radius - 3)
    # A soft highlight and two eyes give Pip a readable little face.
    pygame.draw.circle(screen, (255, 255, 190), (cx - 8, cy - 9), 5)
    eye = (32, 28, 18)
    pygame.draw.circle(screen, eye, (cx - 8, cy - 2), 3)
    pygame.draw.circle(screen, eye, (cx + 8, cy - 2), 3)
    mouth = pygame.Rect(cx - 10, cy - 1, 20, 14)
    pygame.draw.arc(screen, eye, mouth, math.radians(200), math.radians(340), 2)


def draw_shop_message(game):
    """Draw Pip's speech bubble in the bottom-left helper area."""
    message = character_line(game)
    if not message:
        return
    box = character_box_rect(game)
    bubble = pygame.Surface(box.size, pygame.SRCALPHA)
    bubble.fill((0, 0, 0, 0))
    pygame.draw.rect(bubble, (18, 18, 24, 215), bubble.get_rect(),
                     border_radius=8)
    pygame.draw.rect(bubble, character.ACCENT, bubble.get_rect(), 2,
                     border_radius=8)
    game.screen.blit(bubble, box.topleft)
    _draw_character_portrait(game.screen, box)
    area = _character_text_area(box)
    name = game.tiny_font.render(character.DISPLAY_NAME, True, character.ACCENT)
    game.screen.blit(name, (area.x, box.y + 5))
    if tutorial.is_active():
        hint = game.tiny_font.render(tutorial.ADVANCE_HINT, True,
                                     (155, 155, 172))
        game.screen.blit(hint, hint.get_rect(
            topright=(box.right - CHARACTER_BOX_PAD, box.y + 5)))
    lines, rect = shop_message_layout(game, message)
    y = rect.top
    for line in lines:
        game.screen.blit(line, (rect.x, y))
        y += line.get_height() + 1


def draw_locked_marker(game, rect):
    """Mark a shop offer as still LOCKED: a padlock and a chain across it.

    Every offer lies on the board until it is bought (see Game._buy_shop_item),
    so the tile has to say "not yours yet" by itself. The padlock is the one the
    Lock shape and the locked board squares are drawn with, and the chain run
    diagonally across the tile reads as "sealed" at a glance without hiding the
    item's own art (user request: "add a lock-and-chain ui icon over a shop item
    to show that has not been bought yet").
    """
    # A soft dark wash so the art behind the icon reads as pinned down, not
    # merely decorated.
    _wash(game.screen, rect, (0, 0, 0, 90))
    # The chain: three links running corner to corner, plus the two end studs.
    start = (rect.left + 5, rect.bottom - 5)
    end = (rect.right - 5, rect.top + 5)
    pygame.draw.line(game.screen, (200, 205, 215), start, end, 3)
    for ratio in (0.2, 0.5, 0.8):
        cx = int(start[0] + (end[0] - start[0]) * ratio)
        cy = int(start[1] + (end[1] - start[1]) * ratio)
        pygame.draw.circle(game.screen, (20, 20, 28), (cx, cy), 4)
        pygame.draw.circle(game.screen, (200, 205, 215), (cx, cy), 4, 2)
    # The padlock, centred: a shackle over a solid body.
    body = pygame.Rect(0, 0, 16, 12)
    body.center = (rect.centerx, rect.centery + 3)
    pygame.draw.arc(game.screen, (255, 215, 0),
                    (body.x + 3, body.y - 9, body.width - 6, 14),
                    0, math.pi, 2)
    pygame.draw.rect(game.screen, (255, 215, 0), body, border_radius=2)
    pygame.draw.rect(game.screen, (20, 20, 28), body, 1, border_radius=2)
    keyhole = (body.centerx, body.centery)
    pygame.draw.circle(game.screen, (20, 20, 28), keyhole, 2)


def draw_bar_readouts(game):
    """Draw the bar's LEFT panel: the player's six stat boxes.

    User request: "In the left section, the bottom third should be taken up by
    the marble area, with its size unchanged. Above the marble area, put 6 boxes
    of equal size, each with a number or numbers in it. In order from left to
    right the boxes should contain: current cash, last run cash gained, [current
    energy]/[max energy], number of runs failed so far, current level, current
    round." The marble area has moved to the bottom-right of the screen and the
    ROUND box is gone (user requests: "Move the marble area to the bottom-right of
    the screen" and "Remove the 'round' box ui"), so the panel is the row of
    five plus the ROLL box showing which roll the player is on, and the first
    four carry a bar of their own fraction (see stat_box_fraction).
    """
    draw_stat_boxes(game)


# The six stat boxes of the bar's left panel, in reading order: the key that
# answers with the box's number and the short label written over it.
STAT_BOXES = (("cash", "CASH"), ("last_run", "LAST RUN"),
              ("energy", "ENERGY"), ("failures", "FAILED"),
              ("level", "LEVEL"), ("roll", "ROLL"))
# The boxes that carry a bar: (the number, the cap it is measured against).
BARRED_STATS = ("cash", "last_run", "energy", "failures")


def stat_box_key(index):
    """The stat one of the left panel's six boxes shows (see STAT_BOXES)."""
    return STAT_BOXES[index][0]


def stat_box_rect(key):
    """The rect of the stat box showing ``key`` (see STAT_BOXES)."""
    for index, (name, _label) in enumerate(STAT_BOXES):
        if name == key:
            return pygame.Rect(STAT_BOX_RECTS[index])
    raise KeyError(key)


def stat_box_label(key):
    """The label written over the stat box showing ``key``."""
    for name, label in STAT_BOXES:
        if name == key:
            return label
    raise KeyError(key)


def stat_box_value(game, key):
    """The number (or numbers) a stat box shows, as text.

    Cash and the last run's earnings are dollars, energy is "now/max" (user
    request: "[current energy]/[max energy]"), the failures are a count, and the
    level and roll say where the run stands (user request: show which roll the
    player is on in the left section of the top bar).
    """
    if key == "cash":
        return f"${game.cash}"
    if key == "last_run":
        return f"${game.last_run_cash_gained}"
    if key == "energy":
        return energy_bar_label(game).replace("ENERGY ", "")
    if key == "failures":
        return f"{game.failed_runs}"
    if key == "level":
        return f"{game.current_level().number}"
    if key == "roll":
        return f"{game.current_roll_number()}"
    raise KeyError(key)


def stat_box_cap(game, key):
    """The number a stat box's bar measures its value against, or None.

    User request: "the leftmost four boxes should contain a bar that represents
    the current fraction of that box's number ... divided by a different number,
    which in order are: (most cash ever held in this save, most last run cash
    gained in this save, max energy, and runs that the player can fail before
    losing)".
    """
    if key == "cash":
        return max(0, game.max_cash_held)
    if key == "last_run":
        return max(0, game.max_last_run_cash_gained)
    if key == "energy":
        return max(0, game.max_energy)
    if key == "failures":
        return FAILURES_ALLOWED
    return None


def stat_box_fraction(game, key):
    """(value, cap) for a barred stat box, or None for the two that carry none."""
    cap = stat_box_cap(game, key)
    if cap is None:
        return None
    if key == "cash":
        value = game.cash
    elif key == "last_run":
        value = game.last_run_cash_gained
    elif key == "energy":
        value = game.energy
    else:
        value = game.failed_runs
    return value, cap


def stat_bar_rect(rect):
    """The trough along the bottom of a stat box (see STAT_BAR_HEIGHT)."""
    return pygame.Rect(rect.x + 6, rect.bottom - STAT_BAR_HEIGHT - 8,
                       rect.width - 12, STAT_BAR_HEIGHT)


def _fit_font(game, text, width, fonts=None):
    """The biggest readout font that renders ``text`` inside ``width``.

    A stat's number can grow past its box (a purse of six figures, a level in the
    hundreds), so the number is drawn in the small font while it fits and in the
    tiny one when it does not — the box is a fixed size, and a clipped number
    would be a lie. ``fonts`` overrides the pair to choose from.
    """
    for font_face in (fonts or (game.small_font, game.tiny_font)):
        if font_face.size(text)[0] <= width:
            return font_face
    return (fonts or (game.small_font, game.tiny_font))[-1]


def draw_stat_box(game, index):
    """Draw one of the left panel's six stat boxes: its label, number and bar."""
    key = stat_box_key(index)
    rect = pygame.Rect(STAT_BOX_RECTS[index])
    pygame.draw.rect(game.screen, (38, 38, 46), rect, border_radius=4)
    pygame.draw.rect(game.screen, (72, 72, 86), rect, 1, border_radius=4)
    label_text = stat_box_label(key)
    label = _fit_font(game, label_text, rect.width - 10,
                      (game.tiny_font, font("mini"))).render(
        label_text, True, (168, 168, 184))
    game.screen.blit(label, label.get_rect(midtop=(rect.centerx, rect.top + 4)))
    colour = {"cash": WHITE, "last_run": GREEN, "energy": ENERGY_COLOR,
              "failures": RED, "level": (255, 215, 0),
              "roll": (190, 210, 255)}[key]
    if key == "energy" and game.energy > game.max_energy:
        colour = ENERGY_BONUS_COLOR
    text = stat_box_value(game, key)
    value = _fit_font(game, text, rect.width - 8).render(text, True, colour)
    game.screen.blit(value, value.get_rect(center=(rect.centerx, rect.top + 36)))
    fraction = stat_box_fraction(game, key)
    if fraction is None:
        return
    bar = stat_bar_rect(rect)
    pygame.draw.rect(game.screen, (24, 24, 30), bar, border_radius=2)
    held, cap = fraction
    share = 0.0 if cap <= 0 else max(0.0, min(1.0, held / cap))
    if share > 0:
        fill = pygame.Rect(bar.x, bar.y, max(1, int(bar.width * share)), bar.height)
        pygame.draw.rect(game.screen, colour, fill, border_radius=2)
    pygame.draw.rect(game.screen, (88, 88, 100), bar, 1, border_radius=2)


def draw_stat_boxes(game):
    """Draw all six of the left panel's stat boxes (see STAT_BOXES)."""
    for index in range(len(STAT_BOXES)):
        draw_stat_box(game, index)


def energy_bar_rect(game=None):
    """The hover rect of the bar's ENERGY stat box (see STAT_BOXES).

    The name is kept from the bar's old energy PIP strip: it is the one place
    the hover, the drawing and the tests all ask "where is the energy readout",
    and the answer is a box of the bar's left section now.
    """
    return stat_box_rect("energy")


def energy_bar_label(game):
    """The text of the energy readout: "ENERGY 2/3" (the box shows "2/3")."""
    return f"ENERGY {getattr(game, 'energy', 0)}/{getattr(game, 'max_energy', MAX_ENERGY)}"


def marble_column_rect(game=None):
    """The screen rect of the top bar's marble COLUMN (see marble.MarbleColumn)."""
    return pygame.Rect(MARBLE_COLUMN_RECT)


def draw_marble_column(game):
    """Draw the marble COLUMN: 15 slots stacked up, the run's marble at the bottom.

    User request: "turn the marble area into just a column of marbles, where the
    bottom one is used for the run and the other marbles drop to fill its space.
    the column should be 15 marbles high, which is its capacity" — drawn as a
    VERTICAL tube in the screen's bottom-right corner (user request: "Move the
    marble area to the bottom-right of the screen, and make it vertical instead of
    horizontal with the marble about to be used at the bottom").

    The column is a tube with one socket per slot: the slots are empty from the
    top until the marbles reach them, and the marbles are drawn from the BOTTOM,
    so the front socket — the marble the next T rolls — is always the bottom one.
    That marble wears a gold ring and the T prompt beside it; when a roll spends
    it the whole column slides down a slot and the ring stays at the bottom.
    """
    screen = game.screen
    column = game.marble_column
    rect = column.rect
    pygame.draw.rect(screen, MARBLE_COLUMN_COLOR, rect, border_radius=8)
    pygame.draw.rect(screen, MARBLE_TRAY_COLOR, rect, 2, border_radius=8)
    filled = column.used
    for index in range(column.capacity):
        cell = column.slot_rect(index)
        # Every slot is a socket, so the column always reads as 15 places; the
        # filled ones are drawn below (the FRONT of the column first).
        pygame.draw.circle(screen, (30, 34, 44), cell.center,
                           max(1, cell.width // 2), 1)
    for index in range(filled):
        cell = column.slot_rect(index)
        marble_type = column.type_at(index)
        if marble_type is None:
            continue
        _draw_column_marble(screen, marble_type, cell.center, cell.width / 2 - 1)
    if filled:
        # The front marble is the one the run uses (user request: "the bottom
        # one is used for the run"): a gold ring marks it, the ring the loaded
        # marble always wore.
        loaded = column.slot_rect(0)
        pygame.draw.circle(screen, MARBLE_LOADED_COLOR, loaded.center,
                           max(1, loaded.width // 2), 2)
        prompt = game.tiny_font.render("T", True, MARBLE_LOADED_COLOR)
        screen.blit(prompt, prompt.get_rect(
            midright=(rect.left - 4, loaded.centery)))
    dragged = getattr(game, "marble_drag_slot", None)
    if dragged is not None and 0 <= dragged < filled:
        # A marble being carried along the column is ringed: the stack under it
        # reorders as the cursor moves (see Game.drag_marble_to), and the ring
        # says which one is in the player's hand.
        held = column.slot_rect(dragged)
        pygame.draw.circle(screen, WHITE, held.center,
                           max(1, held.width // 2), 2)
    # The count says how full the column is, and the CAPACITY with it: 15 is the
    # most it holds (user request: "the column should be 15 marbles high, which
    # is its capacity"). A player holding Satoru Gojo has no ceiling to report
    # (see Game.has_infinite_marbles), so the denominator reads "inf" and the
    # count is the whole tray — the tube is only as tall as the HUD's room.
    total = len(game.column_marbles())
    ceiling = ("inf" if game.has_infinite_marbles() else str(column.capacity))
    caption = game.tiny_font.render(f"{total}/{ceiling}", True,
                                    MARBLE_TRAY_COLOR)
    # The count sits to the LEFT of the tube, level with the front (bottom) slot,
    # so it reads as the label of the marble the run is about to use.
    loaded = column.slot_rect(0)
    screen.blit(caption, caption.get_rect(midright=(rect.left - 22,
                                                  loaded.centery)))


def _draw_column_marble(screen, marble_type, centre, radius):
    """Draw one of the column's marbles: the type's own face, at slot size.

    The column's slots are smaller than the cells draw_marble_icon serves (a
    pack's option, the codex), so the shared display body is placed and sized
    here and drawn by the one draw_marble: the marble still turns slowly and
    keeps its own colours, it is simply small.
    """
    display = display_marble(marble_type)
    display.position = np.array([float(centre[0]), float(centre[1])])
    display.radius = max(2.0, float(radius))
    draw_marble(display, screen, 0.0)


def deck_button_label(game):
    """The text on the DECK button: how many items the deck holds, and the draw.

    The deck is the player's whole collection (user request: "a button in the top
    bar that shows the player's whole deck"), so the button counts every item they
    own and reports how many of them this run DREW (see Game.drawn_items) — the
    role blocks, the tools and anything gained during the run stand on the board
    without having been drawn.
    """
    total = len(game.owned_items())
    drawn = len(game.drawn_items())
    return f"DECK {total} ({drawn} drawn)"


def draw_deck_button(game):
    """Draw the bar's DECK button (see Game.toggle_deck).

    It is the way into the deck overlay: the board shows only the hand, so the
    player needs one place to see what they actually own.
    """
    rect = DECK_BUTTON_RECT
    draw_button(game, rect, deck_button_label(game),
                    (52, 60, 92), (74, 86, 132), (40, 46, 70), radius=4,
                    label_font=game.tiny_font)


def deck_grid(game=None):
    """The (columns, rows, cell size) the deck overlay lays its items out in."""
    per_row = 12
    rows = 6
    return per_row, rows, GRID_SIZE


def deck_panel_rect(game=None):
    """The panel the deck overlay draws its items on."""
    columns, rows, size = deck_grid(game)
    width = columns * size + 32
    height = rows * size + 74
    return pygame.Rect((SCREEN_WIDTH - width) // 2, 70, width, height)


def deck_overlay_rect(game=None):
    """The panel the deck overlay draws its items on (see deck_panel_rect)."""
    return deck_panel_rect(game)


def deck_item_rect(index):
    """The screen rect of the deck overlay's ``index``th item."""
    columns, _rows, size = deck_grid()
    panel = deck_panel_rect()
    column = index % columns
    row = index // columns
    return pygame.Rect(panel.x + 16 + column * size,
                       panel.y + 56 + row * size, size, size)


def draw_deck_overlay(game):
    """Draw the player's whole deck: every item they own, drawn once.

    The HAND — the items drawn onto the board for this run — is framed green, so
    the overlay answers both questions at once: what the deck holds, and which
    part of it the player is playing with (see Game.deck_items / hand_items).
    """
    screen = game.screen
    shade = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
    shade.fill((0, 0, 0, 170))
    screen.blit(shade, (0, 0))
    panel = deck_overlay_rect(game)
    pygame.draw.rect(screen, BAR_COLOR, panel, border_radius=6)
    pygame.draw.rect(screen, WHITE, panel, 2, border_radius=6)
    items = game.deck_overlay_items()
    drawn = {id(item) for item in game.hand_items()}
    title = game.font.render(f"DECK — {len(items)} item(s)", True, WHITE)
    screen.blit(title, (panel.x + 16, panel.y + 8))
    # While an EYEBALL pick is armed the overlay is a PICKER: the hint says what
    # to click and how to back out, and every card the action could draw is
    # framed so the choice is visible without hovering each tile (see
    # Game.arm_deck_pick). The game-over keep picker reuses this same overlay.
    keep_picking = game.gameover_keep_picking()
    chosen_ids = set()
    if keep_picking:
        limit = game.gameover_keep_limit()
        chosen = list(getattr(game, "kept_for_next_game", []) or [])
        chosen_ids = {id(item) for item in chosen}
        hint_text = (f"Click up to {limit} item{'' if limit == 1 else 's'} "
                     f"to keep for the next game — Esc closes")
        pickable = []
    elif game.deck_pick_armed():
        left = game.deck_pick_left
        hint_text = (f"{game.deck_pick_action.name}: click a card to draw it "
                     f"({left} pick{'' if left == 1 else 's'} left) — Esc keeps "
                     f"the card")
        pickable = game.eyeball_cards()
    else:
        hint_text = (f"{len(drawn)} drawn onto the board this roll — click "
                     f"anywhere to close")
        pickable = []
    hint = game.tiny_font.render(hint_text, True, YELLOW)
    screen.blit(hint, (panel.x + 16, panel.y + 8 + title.get_height() + 2))
    for index, item in enumerate(items):
        rect = deck_item_rect(index)
        if not panel.collidepoint(rect.topleft) or not rect.colliderect(panel):
            break                      # more items than the overlay has slots
        draw_shop_item(screen, item, rect)
        if keep_picking:
            if not game.keepable_for_next_game(item):
                wash = pygame.Surface(rect.size, pygame.SRCALPHA)
                wash.fill((0, 0, 0, 150))
                screen.blit(wash, rect.topleft)
                pygame.draw.rect(screen, (90, 90, 100), rect, 1)
            elif id(item) in chosen_ids:
                highlight = pygame.Surface(rect.size, pygame.SRCALPHA)
                highlight.fill((255, 215, 0, 80))
                screen.blit(highlight, rect.topleft)
                pygame.draw.rect(screen, YELLOW, rect.inflate(4, 4), 4)
            else:
                pygame.draw.rect(screen, (80, 140, 170), rect, 1)
        elif id(item) in drawn:
            pygame.draw.rect(screen, GREEN, rect, 2)
        else:
            wash = pygame.Surface(rect.size, pygame.SRCALPHA)
            wash.fill((0, 0, 0, 110))
            screen.blit(wash, rect.topleft)
        if any(item is card for card in pickable):
            pygame.draw.rect(screen, YELLOW, rect.inflate(2, 2), 3)
    close = DECK_OVERLAY_BUTTON_RECT
    pygame.draw.rect(screen, (52, 60, 92), close, border_radius=4)
    pygame.draw.rect(screen, WHITE, close, 1, border_radius=4)
    label = game.small_font.render("CLOSE", True, WHITE)
    screen.blit(label, label.get_rect(center=close.center))


# ---------------------------------------------------------------------------
# The shop PANEL is gone (user request: "completely remove the shop's box"):
# every offer is an item lying on the BOARD now, drawn with the rest of the
# board's items and marked with a padlock and chain while it is unbought (see
# draw_locked_marker). Its price is only shown on hover (see info_layout), it is
# bought by right-clicking it (InputMixin.handle_events), and what is left of the
# old panel in the bar is draw_bar_readouts above.
#
# COMMENTED OUT with the panel, kept as history: the SHOP title, the price
# labels under each offer, the Hoard hold marker (_toggle_shop_lock pins a
# structure against a card's random take-down now, which the item's own hint
# says — see Game._action_hint). The Board Unit is a BUTTON in the bar now, not
# a tile (see draw_board_unit_button / BOARD_UNIT_BUTTON_RECT).
#
# def draw_shop(game):
#     """Draw the shop panel, its items, prices, refresh button, and messages."""
#     ...


def draw_sidebar(game):
    """Draw the info box for the item the mouse is hovering over.

    The box appears only while the cursor is over a shop item, toolbox
    item, owned card, or placed block, and its size is based on the length
    of the item's description rather than a fixed panel. It is drawn in the
    screen's bottom-left corner (see info_box_rect).

    Moving the pointer ONTO the box keeps it up instead of dropping it (a
    PINNED box, see draw_item_info): that is what lets the player put the cursor
    on a keyword chip and read that word's rule. What the pointer is over
    decides which box that is — a chip, then the item under the pointer, then
    the pinned box itself (see info_box_hover).
    """
    mouse_pos = pygame.mouse.get_pos()
    item, source, rect = info_box_hover(game, mouse_pos, game._info_target_at)
    if item is None:
        game.info_box_pinned = None
        return
    game._draw_item_info(item, source, mouse_pos, rect=rect)


# The highlighted box that names an item's group (see _draw_group_badge).
GROUP_BADGE_PAD = 5         # pixels inside the box, on every side
GROUP_BADGE_NAME_LINE = 17  # the group's own name
GROUP_BADGE_LINE = 15       # one wrapped line of what the group is for
GROUP_BADGE_GAP = 8         # space between the box and the lines around it

# The info box's inner margin: its text starts this far in from the panel's
# edge, and info_layout's measured width carries one more of them, so the badge
# spans `rect.width - 3 * INFO_BOX_INSET` (see draw_item_info).
INFO_BOX_INSET = 12
# How far the box's own edges sit from the SCREEN's, now that it is pinned to
# the bottom-left corner rather than drawn near the cursor (user request: "put
# the info pop-up in the bottom-left corner with a 10px margin"; see
# info_box_rect).
INFO_BOX_MARGIN = 10
# The widest a line of the info box's text gets before it wraps. The keyword
# CHIPS are laid out against the same number, so the chips and the text they sit
# among wrap at the same place (see keyword_chip_layout).
INFO_TEXT_MAX_WIDTH = 240
# An item's COMMENT: the flavour line the catalogue carries for it, drawn italic
# and in quotes directly under the item's name (user request: "in an item's info
# box, put its comment italicized in quotes directly under its name"). It is the
# only thing the box says about an item that is not its function, so it sits
# between the name and everything else.
INFO_COMMENT_LINE_HEIGHT = 19   # one wrapped comment line
INFO_COMMENT_GAP = 5            # between the comment and what follows it
INFO_COMMENT_COLOR = (208, 208, 216)

# The keyword CHIPS: an item's keywords are drawn as small boxes the player
# hovers to read that word's rule (user request: "instead of including the
# entire description of each keyword for an item, show the description of a
# keyword when the player hovers over that keyword in the item's info pop-up").
KEYWORD_CHIP_HEIGHT = 16
KEYWORD_CHIP_PAD = 5        # pixels either side of the word, inside the chip
KEYWORD_CHIP_GAP = 4        # between two chips
KEYWORD_ROW_GAP = 4         # between two rows of chips, when they wrap
# The gap above the first row of chips. A description line's underline sits on
# its own bottom pixel row, exactly where the chips would otherwise start, so
# without this the chip boxes paint over the underlined magnitude (user report:
# "the underlines are blocked by the keyword display").
KEYWORD_ROW_TOP_GAP = 3
KEYWORD_CHIP_COLOR = (120, 210, 235)
# The box a hovered keyword's rule is read in.
KEYWORD_TOOLTIP_PAD = 6
KEYWORD_TOOLTIP_LINE = 14
KEYWORD_TOOLTIP_GAP = 4     # between the chip and its box
KEYWORD_TOOLTIP_MAX_WIDTH = 240


def info_comment_lines(game, item):
    """The COMMENT lines the info box draws under an item's name.

    User request: "in an item's info box, put its comment italicized in quotes
    directly under its name", then "I mean move it there, so delete the instance
    of where it currently is" — so the flavour line no longer ends the rows (see
    Game._item_comment) and is drawn here instead: in the slanted face, wrapped
    at the box's own width, with the quotes the box adds around it.

    Both the measuring (see info_layout / rarity_tag_rect / group_badge_rect) and
    the drawing read this one list, so a wrapped comment can never push the group
    box or the rows onto the wrong line.
    """
    comment = game._item_comment(item)
    if not comment:
        return []
    return game._wrap_text(f'"{comment}"', font("italic"), INFO_TEXT_MAX_WIDTH)


def info_comment_height(game, item):
    """How much room an item's comment takes under its name, gap included."""
    lines = info_comment_lines(game, item)
    if not lines:
        return 0
    return len(lines) * INFO_COMMENT_LINE_HEIGHT + INFO_COMMENT_GAP


def keyword_chip_layout(game, item, max_width):
    """Lay an item's keyword chips out, one row at a time.

    Returns (chips, height) where each chip is (keyword, word, x, y, width) with
    x/y measured from the row's top-left corner. Both the measuring (see
    info_layout) and the drawing read this, so the words and the boxes around
    them — which is what a hover is tested against — cannot disagree.
    """
    chips = []
    x = y = 0
    height = KEYWORD_CHIP_HEIGHT
    for keyword, word in Keyword.tokens(item):
        width = game.tiny_font.size(word)[0] + 2 * KEYWORD_CHIP_PAD
        if chips and x + width > max_width:
            x = 0
            y += KEYWORD_CHIP_HEIGHT + KEYWORD_ROW_GAP
            height = y + KEYWORD_CHIP_HEIGHT
        chips.append((keyword, word, x, y, width))
        x += width + KEYWORD_CHIP_GAP
    return chips, height


def keyword_chip_rects(game, item, rect, source):
    """The on-screen rect of every keyword chip in an info box at ``rect``.

    The one place the chips' SCREEN positions are worked out: drawing a chip and
    testing the pointer against it both come from here, so a word can never be
    drawn somewhere other than where it is hovered.
    """
    chips, _height = keyword_chip_layout(game, item, INFO_TEXT_MAX_WIDTH)
    top = None
    for line, kind, y in info_description_rows(game, item, rect, source):
        if kind == "label" and line == KEYWORD_ROW_LABEL:
            top = y
            break
    if top is None:
        return []
    left = rect.x + INFO_BOX_INSET
    return [(keyword, word, pygame.Rect(left + x, top + y, width,
                                        KEYWORD_CHIP_HEIGHT))
            for keyword, word, x, y, width in chips]


def info_description_rows(game, item, rect, source):
    """Every description row of an info box at ``rect``, with its y.

    Returns [(text, kind, y)] where kind is "label" or "body" — the same rows
    info_layout measured — so the drawing and the hover test walk ONE list
    instead of each working the box's heights out for itself. The keyword row is
    one "label" entry whose words are drawn as chips rather than text, so it
    advances the walk by the chips' own height (see keyword_chip_layout).
    """
    _width, _height, name_lines, desc_lines, _hints = info_layout(game, item,
                                                                  source)
    y = rect.y + INFO_BOX_INSET
    y += info_face_height(item)
    # An item with no card face has the corner boxes (targets, energy) on a row
    # of their own above the name, and the drawing makes room for them (see
    # draw_info_box) — so the rows must count that row too, or every description
    # line lands a row too high and the group's box overlaps the first of them.
    y += info_badge_reserved_height(game, item)
    y += len(name_lines) * 26
    # The comment sits directly under the name (see info_comment_lines), so the
    # rows it pushes down start below it.
    y += info_comment_height(game, item)
    # The tier's tag, when the item has no face to wear one beside (see
    # info_tier_reserved_height), then the box naming its group.
    y += info_tier_reserved_height(game, item)
    y += group_badge_height(group_badge(game, item))
    if getattr(item, "price", 0) > 0:
        y += 20
        if game.offer_price_deviation(item):
            y += 16
        if game._total_price(item) is not None:
            y += 20
    rows = []
    for line, kind in desc_lines:
        if kind == "label" and line == KEYWORD_ROW_LABEL:
            # Leave room for the underline of the line above the chips (see
            # KEYWORD_ROW_TOP_GAP).
            y += KEYWORD_ROW_TOP_GAP
            rows.append((line, kind, y))
            _chips, chips_height = keyword_chip_layout(game, item,
                                                       INFO_TEXT_MAX_WIDTH)
            y += chips_height
        else:
            rows.append((line, kind, y))
            y += 17
    return rows


# The two boxes in the info box's top-right corner: how many things the item's
# use takes, and what it costs in energy (see info_badges).
INFO_BADGE_HEIGHT = 20
INFO_BADGE_PAD = 5          # pixels either side of the box's contents
INFO_BADGE_ICON = 10        # the little icon at the box's left
INFO_BADGE_ICON_GAP = 4     # between that icon and the number
INFO_BADGE_GAP = 6          # between the targets box and the energy box
INFO_BADGE_FACE_GAP = 8     # between the card face and the boxes beside it
INFO_TARGETS_COLOR = (230, 230, 235)


def info_energy_cost(item):
    """The energy the item's USE costs, or None when it costs none of it.

    A tool's opening costs the tool's own energy (0 for a brick, which is still
    worth showing); an action asks whatever its row asks, and an action that asks
    nothing shows no box at all (see components.Action.energy). Anything else
    shows the price its ABILITY names, if any: a Mime block's S is one energy
    even though a block never pays for anything else (see
    components.Ability.ENERGY).

    The number is components.item_energy_cost's, so the badge falls with every
    discount the item carries (a DeepSeek in the deck makes this box cheaper the
    moment it lands — see Game._action_deepseek).
    """
    kind = getattr(item, "kind", None)
    if kind == "tool":
        return item_energy_cost(item)
    if kind == "action":
        return item_energy_cost(item) or None
    return Ability.energy(Ability.of(item)) or None


def info_target_count(game, item):
    """How many targets the item's USE takes, or None when nothing is aimed.

    The number the info box puts beside the energy cost: 1 for a tool (one
    structure), whatever an action asks for, "0-1" for the action that takes a
    structure if there is one (see components.Action.optional_target), 0 for a
    Mime block (its use needs nothing beside it), and nothing for a pack or an
    item with no ability at all.
    """
    ability = Ability.of(item)
    if ability is None:
        return None
    if ability == Ability.APPLY:
        value = getattr(item, "value", None)
        if (Action.optional_target(value)
                or (not Action.needs_target(value)
                    and Action.carried_verbs(item))):
            # The Dynamite takes a structure if there is one, and so does any
            # card a BUFF taught a verb: bare, or on one door.
            return "0-1"
        return game.required_targets(item)
    if ability in (Ability.OPEN, Ability.MODIFY, Ability.DISCARD,
                   Ability.DRAW_TOOL):
        return Ability.NEEDS[ability][1]
    return None


def info_badges(game, item):
    """The corner boxes an item's info box shows: [(kind, text)], left to right.

    The TARGETS box sits directly left of the ENERGY box (user request: "put an
    item's energy cost in the top-right corner of the info pop-up, and its number
    of targets directly to the left of its energy cost box"), so the energy is
    always the rightmost thing in the box's top-right corner.
    """
    badges = []
    targets = info_target_count(game, item)
    if targets is not None:
        badges.append(("targets", f"{targets}"))
    energy = info_energy_cost(item)
    if energy is not None:
        badges.append(("energy", f"{energy}"))
    return badges


def info_badge_layout(game, item):
    """The corner boxes with their widths: [(kind, text, width)]."""
    layout = []
    for kind, text in info_badges(game, item):
        width = (INFO_BADGE_ICON + INFO_BADGE_ICON_GAP
                 + game.tiny_font.size(text)[0] + 2 * INFO_BADGE_PAD)
        width = max(width, INFO_BADGE_HEIGHT + 6)
        layout.append((kind, text, width))
    return layout


def info_badge_row_width(game, item):
    """How wide the whole row of corner boxes is (0 when there are none)."""
    layout = info_badge_layout(game, item)
    if not layout:
        return 0
    return (sum(width for _kind, _text, width in layout)
            + INFO_BADGE_GAP * (len(layout) - 1))


def info_badge_reserved_height(game, item):
    """How much room the corner boxes take AWAY from the text, in pixels.

    An item with a card FACE has the corner free beside it, so the boxes cost
    the text nothing. An item without one — a block wearing an ability, say —
    would have its name under them, so the boxes get their own row above it.
    """
    if not info_badges(game, item):
        return 0
    if info_face_height(item):
        return 0
    return INFO_BADGE_HEIGHT + 6


def info_badge_rects(game, item, rect):
    """The on-screen rects of the corner boxes, right to left."""
    layout = info_badge_layout(game, item)
    rects = []
    right = rect.right - INFO_BOX_INSET
    for kind, text, width in reversed(layout):
        rects.append((kind, text,
                      pygame.Rect(right - width, rect.y + INFO_BOX_INSET,
                                  width, INFO_BADGE_HEIGHT)))
        right -= width + INFO_BADGE_GAP
    return list(reversed(rects))


def info_face_height(item):
    """How tall the mini face at the top of an info box is (0 for no face).

    Every card in the Cards family wears one — a whole card, an action and a
    tool alike (user request: "make all cards homogenous, and treat them the
    same way") — so the height is measured here once and used both by the
    layout and by the drawing, and nothing can disagree about where the name
    starts.
    """
    if getattr(item, "kind", None) in ("card", "action", "tool"):
        return 62  # the face (40x52) + the gap under it
    return 0


# The RARITY tag: the item's tier, written beside its card face (or under its
# name when it has none). User request: "put an item's rarity directly to the
# right of its card ui in the top of the info pop-up, or right under its name."
RARITY_TAG_HEIGHT = 16
RARITY_TAG_PAD = 5          # pixels either side of the tier's name
RARITY_TAG_GAP = 8          # between the card face and the tag, or the name
RARITY_TAG_FACE_LIFT = 4    # the tag's foot sits this far up from the face's
SELL_TAG_GAP = 6            # between the tier's tag and the sell value's


def sell_tag(game, item):
    """What a plain sale of the item refunds, as the tag beside its tier.

    User request: "to the right of any item's rarity displayed in its info box,
    show its sell value." It reads the same door the sale itself charges through
    (Game._sell_price), so the number shown is the number `B` pays — half the
    item's worth, three quarters with the Market card — and it says "sells" so it
    can never be mistaken for the price the item costs.

    None when there is nothing to show: an item with no tier (the bar's Cash and
    Energy readouts are not items), one worth nothing to sell (a marble option, a
    graft, a free door, a block assembled out of nothing), and one the game
    refuses to sell at all — a Start or Finish block, a prop, and the level's own
    enemies (see _unsellable).
    """
    if rarity_tag(game, item) is None:
        return None
    if game._unsellable(item):
        return None
    price = game._sell_price(item)
    if price <= 0:
        return None
    return f"sells ${price}"


def sell_tag_width(game, text):
    """How wide a sell tag is (0 when there is none)."""
    if text is None:
        return 0
    return game.tiny_font.size(text)[0] + 2 * RARITY_TAG_PAD


def sell_tag_rect(game, item, rect):
    """Where the sell tag is drawn: directly right of the item's tier's tag.

    User request: "to the right of any item's rarity displayed in its info box".
    It shares the tier tag's row and its height, whichever row the tier tag
    itself is on — beside a card's face, or under a face-less item's name — so it
    never costs the box a line of its own. Returns None when the item has no tier
    or nothing to sell (see sell_tag).
    """
    text = sell_tag(game, item)
    tag_box = rarity_tag_rect(game, item, rect)
    if text is None or tag_box is None:
        return None
    return pygame.Rect(tag_box.right + SELL_TAG_GAP, tag_box.y,
                       sell_tag_width(game, text), RARITY_TAG_HEIGHT)


def rarity_tag(game, item):
    """The item's tier as a tag: (name, colour), or None when it has none.

    The words and the colour are the tier's own (see components.Rarity), so the
    tag reads like the card's stripe, the codex's tag and the shop's border.
    The bar's Cash and Energy readouts are not items and have no tier.
    """
    tier = Rarity.of(item)
    if tier is None:
        return None
    return Rarity.name(tier), Rarity.color(tier)


def rarity_tag_width(game, tag):
    """How wide a tier's tag is (0 when there is no tag)."""
    if tag is None:
        return 0
    return game.tiny_font.size(tag[0])[0] + 2 * RARITY_TAG_PAD


def rarity_tag_rect(game, item, rect):
    """Where the tier's tag is drawn inside an info box at ``rect``.

    User request: "put an item's rarity directly to the right of its card ui in
    the top of the info pop-up, or right under its name." An item with a card
    face wears it to the face's right, on the face's last row (so it never
    fights the targets/energy boxes in the corner); an item without one — a
    block, a part, a pack, a structure — wears it right under its name.
    """
    tag = rarity_tag(game, item)
    if tag is None:
        return None
    width = rarity_tag_width(game, tag)
    if info_face_height(item):
        face = pygame.Rect(rect.x + INFO_BOX_INSET, rect.y + INFO_BOX_INSET,
                           40, 52)
        return pygame.Rect(face.right + RARITY_TAG_GAP,
                           face.bottom - RARITY_TAG_HEIGHT - RARITY_TAG_FACE_LIFT,
                           width, RARITY_TAG_HEIGHT)
    top = rect.y + INFO_BOX_INSET + info_badge_reserved_height(game, item)
    top += len(game._wrap_text(game._item_name(item), game.font,
                               INFO_TEXT_MAX_WIDTH)) * 26
    # The comment sits under the name (see info_comment_lines), so the tag that
    # follows the name has to clear it.
    top += info_comment_height(game, item)
    return pygame.Rect(rect.x + INFO_BOX_INSET, top, width, RARITY_TAG_HEIGHT)


def info_tier_reserved_height(game, item):
    """How much room the tier's tag takes AWAY from the text, in pixels.

    An item with a card FACE wears its tag beside the face, so it costs the
    text nothing; an item without one wears it under its name (see
    rarity_tag_rect), which pushes everything below down by the tag's height.
    """
    if rarity_tag(game, item) is None or info_face_height(item):
        return 0
    return RARITY_TAG_HEIGHT + RARITY_TAG_GAP


def group_badge(game, item):
    """The text of an item's group box: the family's name in capitals, or None.

    The name is the group's own and is the ONLY thing the box shows: what the
    family is for (see components.Group) is read by HOVERING the box (user
    request: "only show the description of the item's group on hover"), so the
    box names the family on one line instead of spending three on it. An item
    with no group — the top bar's Cash and Energy readouts are not items — has no
    box at all, so this is None for them.
    """
    group = Group.of(item)
    if group is None:
        return None
    return Group.name(group).upper()


def group_badge_height(badge):
    """How many pixels a group box takes, gap included (see group_badge).

    Only the NAME's line counts: the meaning is the hover box's job now, so it
    costs the info box nothing.
    """
    if badge is None:
        return 0
    return 2 * GROUP_BADGE_PAD + GROUP_BADGE_NAME_LINE + GROUP_BADGE_GAP


def group_badge_rect(game, item, rect):
    """Where an item's group box is drawn inside the info box at ``rect``.

    The box sits directly under the name (user request), and under the tier's
    tag too when the item has no card face to wear one beside — so the tag and
    the family's name never land on the same pixels. Returns None for an item
    with no group (the bar's Cash and Energy readouts).
    """
    width = rect.width - 3 * INFO_BOX_INSET
    badge = group_badge(game, item)
    if badge is None:
        return None
    y = rect.y + INFO_BOX_INSET + info_face_height(item)
    y += info_badge_reserved_height(game, item)
    y += len(game._wrap_text(game._item_name(item), game.font,
                             INFO_TEXT_MAX_WIDTH)) * 26
    y += info_comment_height(game, item)
    y += info_tier_reserved_height(game, item)
    return pygame.Rect(rect.x + INFO_BOX_INSET, y, width,
                       group_badge_height(badge) - GROUP_BADGE_GAP)


def info_layout(game, item, source):
    """Measure an item's info box content.

    Returns (width, height, name_lines, desc_lines, hint_lines). width/height
    are the box's content size (before padding), based on the length of the
    item's description: lines are word-wrapped at a maximum width and the box
    grows to fit the widest line and the total number of lines. desc_lines are
    (text, kind) pairs where kind is "label" or "body".

    hint_lines is always empty now: the yellow suggestion under the description
    was removed (user request: "remove the yellow helper text at the bottom of
    the pop-up"), so there is nothing to measure or draw. The value is still
    returned so every caller reads the same five-part answer.

    The item's GROUP is not in desc_lines: it is drawn as a highlighted box
    directly under the name (see draw_group_badge), and its height is counted
    here so the box is always big enough for it — and the item's TIER is not in
    them either, because it is the tag beside the card face (see
    draw_rarity_tag), which is measured here too. Nor is the item's COMMENT: it
    is drawn italic in quotes directly under the name (user request), and its
    lines are counted here (see info_comment_height).
    """
    max_text_width = INFO_TEXT_MAX_WIDTH  # a line wider than this wraps onto the next
    name_lines = game._wrap_text(game._item_name(item), game.font, max_text_width)
    _group_row, rows = game._describe_item_rows(item)
    desc_lines = []
    chip_width = 0
    chips_height = 0
    for label, text in rows:
        desc_lines.append((label, "label"))
        if label == KEYWORD_ROW_LABEL:
            # An item's keywords are CHIPS rather than a line of text (see
            # keyword_chip_layout): the player hovers one to read its rule.
            chips, chips_height = keyword_chip_layout(game, item, max_text_width)
            chip_width = max([x + width for _k, _w, x, _y, width in chips] or [0])
            continue
        desc_lines.extend((line, "body")
                          for line in game._wrap_text(text, game.small_font, max_text_width))
    hint_lines = []

    width = max([game.font.size(line)[0] for line in name_lines] or [0])
    width = max(width, chip_width)
    width = max(width, max([game.small_font.size(line)[0] for line, _ in desc_lines] or [0]))
    # The comment under the name is its own face and its own lines (see
    # info_comment_lines), so it is measured with the font it is DRAWN with.
    width = max(width, max([font("italic").size(line)[0]
                            for line in info_comment_lines(game, item)] or [0]))
    if getattr(item, "price", 0) > 0:
        width = max(width, game.small_font.size(f"${item.price}")[0])
        total = game._total_price(item)
        if total is not None:
            width = max(width, game.small_font.size(f"TOTAL ${total}")[0])
    width = min(width, max_text_width)
    # The corner boxes (targets and energy) sit beside the item's card FACE, or
    # on a row of their own above the name when it has none (see info_badges):
    # either way the box has to be wide enough to hold them.
    badge_width = info_badge_row_width(game, item)
    if badge_width:
        width = max(width, badge_width)
        if info_face_height(item):
            width = max(width, 40 + INFO_BADGE_FACE_GAP + badge_width)

    height = len(name_lines) * 26
    # ...and the comment that sits directly under them (user request).
    height += info_comment_height(game, item)
    height += info_face_height(item)
    height += info_badge_reserved_height(game, item)
    # The group's box is measured at the width the text above it settled on, so
    # its own name can never push the box wider than this (the meaning is a
    # hover box, so it costs the info box nothing).
    badge = group_badge(game, item)
    if badge is not None:
        width = max(width, game.small_font.size(badge)[0]
                    + 2 * GROUP_BADGE_PAD)
        width = min(width, max_text_width)
        height += group_badge_height(badge)
    # The tier's tag: beside the card face, or under the name when there is
    # none (see rarity_tag_rect), so the box has to be wide enough either way —
    # and wide enough for the SELL tag that sits to its right (user request: "to
    # the right of any item's rarity displayed in its info box, show its sell
    # value").
    tag = rarity_tag(game, item)
    if tag is not None:
        tag_width = rarity_tag_width(game, tag)
        sell = sell_tag_width(game, sell_tag(game, item))
        if sell:
            tag_width += SELL_TAG_GAP + sell
        width = max(width, tag_width)
        if info_face_height(item):
            width = max(width, 40 + RARITY_TAG_GAP + tag_width)
        else:
            height += RARITY_TAG_HEIGHT + RARITY_TAG_GAP
    if getattr(item, "price", 0) > 0:
        height += 20
        if game.offer_price_deviation(item):
            height += 16
        if game._total_price(item) is not None:
            height += 20
    # A keyword row is drawn as chips rather than as a line of text, so it
    # counts for the height of its chips instead of one 17px line (and keeps the
    # gap above it that clears the previous line's underline).
    if chips_height:
        height += (len(desc_lines) - 1) * 17 + chips_height + KEYWORD_ROW_TOP_GAP
    else:
        height += len(desc_lines) * 17
    height += len(rows) * 6  # the gap under each row
    return width + INFO_BOX_INSET, height, name_lines, desc_lines, hint_lines


def info_box_rect(game, item, source):
    """The on-screen rect for an item's info box: the bottom-left corner.

    Sized to the item's description (via info_layout) and anchored to the
    screen's bottom-left corner with INFO_BOX_MARGIN of space around it (user
    request: "put the info pop-up in the bottom-left corner with a 10px
    margin"), so the box is always in the same place: it never covers the item
    the pointer is reading, and it never chases the cursor. What it does NOT do
    is grow past the corner — a box taller than the screen allows keeps its
    bottom edge where it belongs and is cut off at the top instead, since the
    rows under the name are the ones worth reading.
    """
    width, height, _, _, _ = info_layout(game, item, source)
    rect = pygame.Rect(0, 0, width + 2 * INFO_BOX_INSET,
                       height + 2 * INFO_BOX_INSET)
    rect.left = INFO_BOX_MARGIN
    rect.bottom = SCREEN_HEIGHT - INFO_BOX_MARGIN
    rect.top = max(rect.top, INFO_BOX_MARGIN)
    return rect


def _info_box_owns_pointer(game, pinned, mouse_pos):
    """True while the pointer is on a part of the pinned box it can HOVER.

    The box is pinned to a corner now (see info_box_rect), so a pointer inside
    it is usually also over board the player has built on. The two parts of the
    box that are READ rather than skimmed — a keyword chip and the group's box
    (see draw_item_info) — are the ones the box must keep the pointer for, so
    they are what decide it; everything else about the box is just a panel, and
    an item under the pointer wins over it.
    """
    item, source, rect = pinned
    for _keyword, _word, chip in keyword_chip_rects(game, item, rect, source):
        if chip.collidepoint(mouse_pos):
            return True
    group = group_badge_rect(game, item, rect)
    return group is not None and group.collidepoint(mouse_pos)


def info_box_hover(game, mouse_pos, item_at):
    """What the info box shows for the pointer's position.

    Returns (item, source, rect), where ``rect`` is the pinned box's own rect to
    redraw it in, or None to measure a fresh one; (None, None, None) means
    nothing is shown and the pin is dropped. ``item_at`` is the caller's own
    lookup — the game's board/shop/readout one, or the codex cell one.

    Three rules, in this order: a keyword chip or the group's box under the
    pointer always wins (that is what pinning the box is for); then the ITEM
    under the pointer, because the box sits in a corner over board the player
    builds on and would otherwise keep showing whichever item was read first;
    and only then the pinned box itself, which is what keeps it up while the
    pointer crosses its blank space on the way to a chip.
    """
    pinned = getattr(game, "info_box_pinned", None)
    on_box = pinned is not None and pinned[2].collidepoint(mouse_pos)
    item, source = item_at(mouse_pos)
    if item is not None and not (on_box and _info_box_owns_pointer(game, pinned,
                                                                  mouse_pos)):
        # The item under the pointer wins — unless the pointer is on a part of
        # the pinned box the player is reading, which is what the pin is for.
        return item, source, None
    if on_box:
        return pinned[0], pinned[1], pinned[2]
    return None, None, None


def draw_item_info(game, item, source, mouse_pos, rect=None):
    """Draw a content-sized info box for the given item in the bottom-left.

    The box is a panel like the inventory and the shop, so it is filled with
    the same colour they are (see panel_fill) — the running trial's own tint —
    and outlined in black. It always sits in the screen's bottom-left corner
    (see info_box_rect), so the pointer can stay on the item it is reading.

    Two things in it are READ rather than skimmed. The energy a use costs sits in
    the box's top-right corner with the number of targets it takes directly to
    its left (see info_badges), and the item's KEYWORDS are chips the player
    hovers to read that word's rule (see keyword_chip_layout) instead of every
    rule being spelled out under them — the group's box under the name works the
    same way (see draw_group_badge). Its TIER is a tag beside the card face (or
    under the name when it has none), and the yellow suggestion once drawn at the
    bottom is gone (user requests for this box's cleanup). Its COMMENT — the
    catalogue's flavour line — is italic and in quotes, directly under the name
    (user request), and is no longer the last row of the box.

    ``rect`` pins the box where it already was: the caller has seen the pointer
    move ONTO the box, so it must stay put and stay up long enough to be read
    (see draw_sidebar).
    """
    if rect is None:
        rect = info_box_rect(game, item, source)
    # Remember where this box was drawn, so the pointer can come inside it and
    # read a keyword without the box being taken away (see draw_sidebar).
    game.info_box_pinned = (item, source, pygame.Rect(rect))
    _, _, name_lines, _desc_lines, _hint_lines = info_layout(game, item, source)
    rows = info_description_rows(game, item, rect, source)
    pygame.draw.rect(game.screen, panel_fill(game), rect)
    pygame.draw.rect(game.screen, BLACK, rect, 5)
    x = rect.x + INFO_BOX_INSET
    y = rect.y + INFO_BOX_INSET

    # The corner boxes go down first, before the face they sit beside, so
    # nothing drawn later can cover them (they are in the top-right, so nothing
    # does — but the order says so).
    _draw_info_badges(game, item, rect)
    # ...and the tier's tag, to the right of the face or under the name, with
    # what the item sells for to the right of that (user request: "to the right
    # of any item's rarity displayed in its info box, show its sell value").
    _draw_rarity_tag(game, item, rect)
    _draw_sell_tag(game, item, rect)

    # Every card in the Cards family gets a mini face at the top of the box: a
    # whole card, an action and a tool alike (user request: "make all cards
    # homogenous, and treat them the same way").
    if info_face_height(item):
        face = pygame.Rect(x, y, 40, 52)
        if getattr(item, "kind", None) == "card":
            draw_card(game.screen, item, face)
        elif getattr(item, "kind", None) == "action":
            draw_action(game.screen, item, face)
        else:
            draw_tool(game.screen, item, face, label=False)
        # ...wearing the tier a golem left it at, like its tile on the board.
        _draw_modifier_marks(game.screen, face, item)
        y += face.height + 10
    else:
        # Without a face the corner boxes are on their own row above the name.
        y += info_badge_reserved_height(game, item)

    # The name can be long (every effect + shape + scorer + trigger limit),
    # so wrap it onto multiple lines to keep it inside the box.
    for line in name_lines:
        game.screen.blit(game.font.render(line, True, (255, 215, 0)), (x, y))
        y += 26

    # ...and DIRECTLY under it, the item's COMMENT: italic, in quotes (user
    # request: "in an item's info box, put its comment italicized in quotes
    # directly under its name"). It is the one line of the box that is flavour
    # rather than function, so it is set apart from the rows below by the slant,
    # the quotes and its own dimmer white.
    comment_lines = info_comment_lines(game, item)
    for line in comment_lines:
        game.screen.blit(font("italic").render(line, True, INFO_COMMENT_COLOR),
                         (x, y))
        y += INFO_COMMENT_LINE_HEIGHT
    if comment_lines:
        y += INFO_COMMENT_GAP

    # ...and directly under it, the highlighted box naming the item's GROUP
    # (user request). It spans the width info_layout measured the text against,
    # which is the rect less three of its inner margins (see INFO_BOX_INSET).
    # Only the family's NAME is on it: what the family is for is read by
    # hovering it (user request: "only show the description of the item's group
    # on hover").
    y += info_tier_reserved_height(game, item)
    group_box = _draw_group_badge(game, item, rect)
    if group_box is not None:
        y = group_box.bottom + GROUP_BADGE_GAP
    group_hover = (group_box if group_box is not None
                   and group_box.collidepoint(mouse_pos) else None)

    if getattr(item, "price", 0) > 0:
        # Original price (without trigger-limit upgrades). A FREE item (a
        # structure) has nothing to pay, so it shows no price at all.
        price = game.small_font.render(f"${item.price}", True, WHITE)
        game.screen.blit(price, (x, y))
        y += 20
        # ...and, under it, how that price rolled against the catalogue's (a
        # counter offer is priced by the magnitude draw — see
        # Game._roll_offer_prices). Dearer is red, cheaper is green: the price's
        # own rule, the other way round from a magnitude's.
        deviation = game.offer_price_deviation(item)
        if deviation:
            token = game.tiny_font.render(
                deviation, True, _price_deviation_color(deviation))
            game.screen.blit(token, (x, y - 3))
            y += 16
        # Blocks with trigger upgrades also show their total price.
        total = game._total_price(item)
        if total is not None:
            total_text = game.small_font.render(f"TOTAL ${total}", True, (255, 215, 0))
            game.screen.blit(total_text, (x, y))
            y += 20

    hovered = None
    magnitudes = magnitude_number_texts(item)
    for line, kind, row_y in rows:
        if kind == "label" and line == KEYWORD_ROW_LABEL:
            # The words are CHIPS: each one is its own little box, and the one
            # the pointer is over has its rule drawn under it.
            for keyword, word, chip in keyword_chip_rects(game, item, rect,
                                                          source):
                _draw_keyword_chip(game, word, chip,
                                   hover=chip.collidepoint(mouse_pos))
                if chip.collidepoint(mouse_pos):
                    hovered = (keyword, word, chip)
            continue
        if kind == "label":
            color = GREEN
        else:
            color = WHITE
        indent = 0 if kind == "label" else 8
        _draw_description_line(game, line, color, x + indent, row_y,
                               magnitudes=magnitudes)

    # The hover boxes last, so they lie over everything they explain.
    if hovered is not None:
        draw_keyword_tooltip(game, hovered[0], hovered[2])
    _draw_info_hover(game, item, group_hover)


def _draw_keyword_chip(game, word, chip, hover=False):
    """Draw one keyword chip, lit while the pointer is on it."""
    color = (255, 255, 255) if hover else KEYWORD_CHIP_COLOR
    fill = shade(KEYWORD_CHIP_COLOR, -0.72 if not hover else -0.55)
    pygame.draw.rect(game.screen, fill, chip, border_radius=3)
    pygame.draw.rect(game.screen, color, chip, 1, border_radius=3)
    label = game.tiny_font.render(word, True, color)
    game.screen.blit(label, label.get_rect(center=chip.center))


def keyword_tooltip_layout(game, keyword, anchor):
    """Where a hovered keyword's rule is drawn, and what it says.

    Returns (rect, lines): the panel goes under the chip it explains, or above
    it when there is no room below, and never off the screen — the same rule the
    info box itself follows (see info_box_rect).
    """
    return hover_tooltip_layout(game, Keyword.name(keyword).capitalize(),
                                Keyword.description(keyword), anchor,
                                KEYWORD_CHIP_COLOR)


def hover_tooltip_layout(game, title_text, body_text, anchor,
                         color=KEYWORD_CHIP_COLOR):
    """Where a hovered box's explanation goes, and what it says.

    One reading for every hover in the info box: a keyword chip's rule and an
    item's group meaning (see draw_keyword_tooltip / _draw_info_hover). The panel
    goes under the box it explains, or above it when there is no room below, and
    never off the screen — the same rule the info box itself follows (see
    info_box_rect).
    """
    width = KEYWORD_TOOLTIP_MAX_WIDTH
    lines = game._wrap_text(body_text, game.tiny_font,
                            width - 2 * KEYWORD_TOOLTIP_PAD)
    title = game.tiny_font.render(title_text, True, color)
    width = min(width, max([title.get_width()]
                           + [game.tiny_font.size(line)[0] for line in lines])
                + 2 * KEYWORD_TOOLTIP_PAD)
    height = (2 * KEYWORD_TOOLTIP_PAD + title.get_height() + 2
              + len(lines) * KEYWORD_TOOLTIP_LINE)
    rect = pygame.Rect(anchor.x, anchor.bottom + KEYWORD_TOOLTIP_GAP,
                       width, height)
    if rect.bottom > SCREEN_HEIGHT - 8:
        rect.bottom = anchor.top - KEYWORD_TOOLTIP_GAP
    rect.right = min(rect.right, SCREEN_WIDTH - 8)
    rect.left = max(rect.left, 8)
    rect.top = max(rect.top, 8)
    return rect, title, lines


def draw_keyword_tooltip(game, keyword, anchor):
    """Draw the rule of the keyword chip the pointer is over."""
    draw_hover_tooltip(game, Keyword.name(keyword).capitalize(),
                       Keyword.description(keyword), anchor,
                       KEYWORD_CHIP_COLOR)


def draw_hover_tooltip(game, title_text, body_text, anchor,
                       color=KEYWORD_CHIP_COLOR):
    """Draw one hover panel: its title, then the words that explain it."""
    rect, title, lines = hover_tooltip_layout(game, title_text, body_text,
                                              anchor, color)
    pygame.draw.rect(game.screen, panel_fill(game), rect)
    pygame.draw.rect(game.screen, color, rect, 2)
    game.screen.blit(title,
                     (rect.x + KEYWORD_TOOLTIP_PAD, rect.y + KEYWORD_TOOLTIP_PAD))
    y = rect.y + KEYWORD_TOOLTIP_PAD + title.get_height() + 2
    for line in lines:
        game.screen.blit(game.tiny_font.render(line, True, WHITE),
                         (rect.x + KEYWORD_TOOLTIP_PAD, y))
        y += KEYWORD_TOOLTIP_LINE


def _draw_rarity_tag(game, item, rect):
    """Draw the item's tier beside its card face, or under its name.

    User request: "put an item's rarity directly to the right of its card ui in
    the top of the info pop-up, or right under its name." The tag wears the
    tier's own colour, so it reads like the card's stripe and the codex's tag.

    Returns the tag's rect (None when the item has no tier).
    """
    tag = rarity_tag(game, item)
    box = rarity_tag_rect(game, item, rect)
    if tag is None or box is None:
        return None
    name, color = tag
    pygame.draw.rect(game.screen, shade(color, -0.78), box, border_radius=3)
    pygame.draw.rect(game.screen, color, box, 1, border_radius=3)
    label = game.tiny_font.render(name, True, color)
    game.screen.blit(label, label.get_rect(center=box.center))
    return box


def _draw_sell_tag(game, item, rect):
    """Draw what a sale of the item refunds, right of its tier's tag.

    User request: "to the right of any item's rarity displayed in its info box,
    show its sell value." It wears the same pill as the tier beside it, in the
    colour the bar gives money coming in (GREEN, the last-run readout's), so the
    row reads as "this is what it is, and this is what it is worth".

    Returns the tag's rect (None when the item has nothing to sell, see sell_tag).
    """
    box = sell_tag_rect(game, item, rect)
    text = sell_tag(game, item)
    if box is None or text is None:
        return None
    pygame.draw.rect(game.screen, shade(GREEN, -0.78), box, border_radius=3)
    pygame.draw.rect(game.screen, GREEN, box, 1, border_radius=3)
    label = game.tiny_font.render(text, True, GREEN)
    game.screen.blit(label, label.get_rect(center=box.center))
    return box


def _draw_info_hover(game, item, group_anchor):
    """Draw the meaning of the item's group while its box is hovered.

    User request: "only show the description of the item's group on hover" — the
    box under the name says which family the item is in, and the sentence saying
    what that family is FOR is read by hovering it.
    """
    group = Group.of(item)
    if group_anchor is None or group is None:
        return
    draw_hover_tooltip(game, Group.name(group).capitalize(),
                       Group.description(group), group_anchor,
                       Group.color(group))


def _draw_info_badges(game, item, rect):
    """Draw the corner boxes: the targets, then the energy, rightmost last.

    User request: "put an item's energy cost in the top-right corner of the info
    pop-up, and its number of targets directly to the left of its energy cost
    box." Each box is its icon and the number, in the colour the top bar uses
    for that currency, so the energy box reads like the energy stat box it is
    spent from (see draw_stat_boxes).
    """
    for kind, text, badge in info_badge_rects(game, item, rect):
        color = ENERGY_COLOR if kind == "energy" else INFO_TARGETS_COLOR
        pygame.draw.rect(game.screen, shade(color, -0.78), badge,
                         border_radius=4)
        pygame.draw.rect(game.screen, color, badge, 2, border_radius=4)
        icon = pygame.Rect(badge.x + INFO_BADGE_PAD,
                           badge.centery - INFO_BADGE_ICON // 2,
                           INFO_BADGE_ICON, INFO_BADGE_ICON)
        _draw_info_badge_icon(game, kind, icon, color)
        label = game.tiny_font.render(text, True, color)
        game.screen.blit(label, (icon.right + INFO_BADGE_ICON_GAP,
                                 badge.centery - label.get_height() // 2))


def _draw_info_badge_icon(game, kind, rect, color):
    """Draw a badge's icon: a bolt for energy, a crosshair for targets."""
    if kind == "energy":
        # The same bolt shape the energy bar's pip row is named after: a
        # lightning strike, small enough to sit in the box.
        points = [(rect.x + 6, rect.y), (rect.x + 1, rect.y + 6),
                  (rect.x + 4, rect.y + 6), (rect.x + 3, rect.y + 10),
                  (rect.x + 9, rect.y + 4), (rect.x + 5, rect.y + 4)]
        pygame.draw.polygon(game.screen, color, points)
        return
    # Targets: a ring around a dot, which is what a target looks like.
    pygame.draw.circle(game.screen, color, rect.center, 4, 1)
    pygame.draw.circle(game.screen, color, rect.center, 1)


def _draw_group_badge(game, item, rect):
    """Draw the box naming an item's group, under its name.

    User request: "show an item's group in a highlighted box directly under the
    item's name." The box wears its group's own colour on a dark tint of it (see
    components.Group) and says the family's NAME; what the family is for is read
    by hovering the box (user request: "only show the description of the item's
    group on hover", see _draw_info_hover).

    Returns the box's rect (see group_badge_rect, which places it); an item with
    no group (the bar's Cash and Energy readouts) gives no box.
    """
    box = group_badge_rect(game, item, rect)
    if box is None:
        return None
    group = Group.of(item)
    color = Group.color(group)
    pygame.draw.rect(game.screen, shade(color, -0.72), box, border_radius=4)
    pygame.draw.rect(game.screen, color, box, 2, border_radius=4)
    name_surf = game.small_font.render(Group.name(group).upper(), True, color)
    game.screen.blit(name_surf, (box.x + GROUP_BADGE_PAD,
                                 box.y + GROUP_BADGE_PAD // 2))
    return box


def _price_deviation_color(text):
    """The colour for a PRICE deviation token like "(+2)", or None.

    The opposite rule to `_deviation_color`: on a magnitude, more is better, but
    on a PRICE the dearer roll is the worse one — so an increase is RED and a
    saving is GREEN (user request: "red if it increases, green if it is lower
    than normal").
    """
    if not text:
        return None
    return RED if text.lstrip().startswith("(+") else GREEN


def _deviation_color(word):
    """The colour for a magnitude deviation token like "(+2)", or None.

    A magnitude describes itself with the deviation right after it — "Adds +6
    mult (+2) when touched" — and the sidebar colours that token: green when
    the item rolled above its average, red when below, and grey when it landed
    exactly on it. Only a bare signed number counts, so the other parentheses
    in the game's text ("(including itself)", "base size (8 px)") stay plain.
    A trailing ".", "," or ";" belongs to the sentence rather than the token
    ("Gives 0.7 rubble point (+0.2). 1 point converts into a random block"), so
    it is set aside before the token itself is read.
    """
    token = word.rstrip(".,;:")
    if len(token) < 3 or token[0] != "(" or token[-1] != ")":
        return None
    inner = token[1:-1]
    if inner[0] in "+-":
        return GREEN if inner[0] == "+" else RED
    return GRAY if inner == "0" else None


def _roll_sign_color(word):
    """The colour for a repeated roll-sign token like "(++)" or "(--)", or None.

    A ratio card's calculation closes the outer factor right after the token
    ("... rolled (++))"), so only the token's own closing parenthesis is
    required.
    """
    if not word.startswith("("):
        return None
    inner = word[1:]
    count = 0
    while count < len(inner) and inner[count] in "+-":
        count += 1
    if not count or count >= len(inner) or inner[count] != ")":
        return None
    return GREEN if inner[0] == "+" else RED


def _description_word_colors(line):
    """Per-word colours for a description line (None where the caller's applies).

    A magnitude calculation prints its roll grade after "rolled" ("+1.0 rolled
    (++)"), and the whole rolled clause shares the grade's green/red tint.
    """
    words = line.split()
    colors = [None] * len(words)
    for index, word in enumerate(words):
        roll_tint = _roll_sign_color(word)
        if roll_tint is None:
            continue
        colors[index] = roll_tint
        if index >= 1 and words[index - 1].rstrip(".,;:") == "rolled":
            colors[index - 1] = roll_tint
            if index >= 2:
                colors[index - 2] = roll_tint
                if index >= 3 and words[index - 3] in ("+", "-"):
                    colors[index - 3] = roll_tint
    return words, colors


def _draw_description_line(game, line, color, x, y, font=None, magnitudes=None):
    """Draw one description line, colouring any deviation token in it.

    ``font`` defaults to the sidebar's small_font; the collection screen passes
    its own tiny font so its descriptions follow the same colouring rule.

    ``magnitudes`` is the set of number words this item's magnitudes are written
    as (see components.magnitude_number_texts): each is UNDERLINED, so a card's
    own numbers stand out from the prose around them (user request: "in any
    item's info box, underline that item's magnitude number").
    """
    font = font or game.small_font
    space = font.size(" ")[0]
    words, roll_colors = _description_word_colors(line)
    for index, word in enumerate(words):
        tint = roll_colors[index] or _deviation_color(word) or color
        surface = font.render(word, True, tint)
        game.screen.blit(surface, (x, y))
        if _is_magnitude_word(word, magnitudes):
            bottom = y + surface.get_height() - 1
            pygame.draw.line(game.screen, tint, (x, bottom),
                             (x + surface.get_width() - 1, bottom), 1)
        x += surface.get_width() + space


def _is_magnitude_word(word, magnitudes):
    """True when this word IS one of the item's magnitude numbers.

    Punctuation around it is ignored ("+30," and "30" are the same number) and a
    deviation token — the "(+2)" the box prints after a rolled magnitude — is
    never underlined: it is a difference, not the magnitude itself.
    """
    if not magnitudes or word.startswith("("):
        return False
    token = word.strip(".,;:!?()[]").lstrip("+$")
    # A multiplier may be written with its x before or after the number: a
    # Tesseract's x1.5, a Rigged Casino's 3x more often.
    if token[:1] in ("x", "X", "\u00d7"):
        token = token[1:]
    while len(token) > 1 and token[-1] in ("x", "X", "\u00d7"):
        token = token[:-1]
    if token in magnitudes:
        return True
    return token.endswith("%") and token in magnitudes


def _draw_difficulty_picker(game):
    """Draw the new-save screen's difficulty picker (a centred row of five).

    The chosen level is outlined in gold and its own rules are spelled out
    underneath, so the player can see what each level changes: how many trials
    a round is played under and how fast the required score grows (see
    Difficulty).
    """
    label = game.tiny_font.render("DIFFICULTY", True, WHITE)
    first = game.difficulty_button_rect(0)
    game.screen.blit(label, label.get_rect(
        center=(SCREEN_WIDTH // 2, first.top - 16)))
    for i, level in enumerate(Difficulty.ORDER):
        rect = game.difficulty_button_rect(i)
        chosen = level == game.difficulty
        pygame.draw.rect(game.screen, (30, 32, 46), rect, border_radius=10)
        pygame.draw.rect(game.screen,
                         (255, 215, 0) if chosen else (120, 120, 140),
                         rect, 3 if chosen else 2, border_radius=10)
        name = game.font.render(Difficulty.name(level), True,
                                (255, 215, 0) if chosen else WHITE)
        game.screen.blit(name, name.get_rect(center=rect.center))
    y = game.difficulty_button_rect(len(Difficulty.ORDER) - 1).bottom + 10
    for line in game._wrap_text(Difficulty.description(game.difficulty),
                                game.tiny_font, 900):
        surf = game.tiny_font.render(line, True, (220, 220, 220))
        game.screen.blit(surf, surf.get_rect(
            midtop=(SCREEN_WIDTH // 2, y)))
        y += 16


def _draw_marble_camera(game, marble):
    """Draw a marble where the CAMERA puts it (see Game.view_camera).

    The marble's position is world pixels, so the camera offset is applied to it
    for the length of the call and taken off again straight after: the
    simulation's idea of where the marble is never changes, only where it is
    seen.
    """
    cam = game.view_camera()
    if cam == (0, 0):
        draw_marble(marble, game.screen, fire=game.fire_intensity)
        return
    marble.position = marble.position - np.array(cam, dtype=float)
    try:
        draw_marble(marble, game.screen, fire=game.fire_intensity)
    finally:
        marble.position = marble.position + np.array(cam, dtype=float)


def draw_marble_select(game):
    """Draw the new-save screen: the mode, the difficulty and the upgrade toggle.

    The player picks this save's MODE (Adventure's authored levels or the
    level-less Endless) and its difficulty (how many trials a round is played
    under and how fast the required score grows — see Difficulty); both are
    persisted with the save. No marble display is shown here: the tray and the
    ball pack every run deals have replaced a fixed marble for the whole game.
    """
    game.screen.fill(BG_COLOR)
    heading = game.main_title_font.render("NEW SAVE", True, (255, 215, 0))
    game.screen.blit(heading, heading.get_rect(center=(SCREEN_WIDTH // 2, 90)))
    sub = game.font.render(
        "Pick a mode, a difficulty and an optional seed, then press START",
        True, WHITE)
    game.screen.blit(sub, sub.get_rect(center=(SCREEN_WIDTH // 2, 150)))
    _draw_mode_picker(game)
    _draw_difficulty_picker(game)
    _draw_seed_input(game)
    start = MARBLE_START_BUTTON_RECT
    start_color = ((40, 130, 65) if start.collidepoint(pygame.mouse.get_pos())
                   else (30, 96, 52))
    pygame.draw.rect(game.screen, start_color, start, border_radius=12)
    pygame.draw.rect(game.screen, WHITE, start, 2, border_radius=12)
    label = game.font.render("START", True, WHITE)
    game.screen.blit(label, label.get_rect(center=start.center))
    draw_button(game, MARBLE_BACK_BUTTON_RECT, "BACK",
                (60, 60, 80), (84, 84, 112), (44, 44, 60), border_width=2,
                radius=0, label_font=game.font)
    # Toggle for this save's permanent metagame upgrade effects (on by
    # default; off gives a clean, upgrade-free run).
    toggle = MARBLE_UPGRADES_TOGGLE_RECT
    toggle_color = (40, 130, 65) if game.upgrades_enabled else (130, 60, 50)
    pygame.draw.rect(game.screen, toggle_color, toggle, border_radius=10)
    pygame.draw.rect(game.screen, WHITE, toggle, 2, border_radius=10)
    label = game.small_font.render(
        f"UPGRADE EFFECTS: {'ON' if game.upgrades_enabled else 'OFF'}",
        True, WHITE)
    game.screen.blit(label, label.get_rect(center=toggle.center))


def _draw_seed_input(game):
    """Draw the new-save screen's optional seed field."""
    rect = MARBLE_SEED_INPUT_RECT
    text = getattr(game, "seed_text", "")
    hovered = rect.collidepoint(pygame.mouse.get_pos())
    pygame.draw.rect(game.screen, (18, 22, 34), rect, border_radius=8)
    pygame.draw.rect(game.screen, YELLOW if (hovered or text) else (120, 120, 140),
                     rect, 2, border_radius=8)
    label = game.tiny_font.render("SEED", True, WHITE)
    game.screen.blit(label, label.get_rect(
        midleft=(rect.x + 12, rect.centery)))
    display = text or "leave blank for a random seed"
    colour = WHITE if text else (150, 150, 160)
    area = pygame.Rect(rect.x + 64, rect.y + 4,
                       rect.width - 74, rect.height - 8)
    previous_clip = game.screen.get_clip()
    game.screen.set_clip(area)
    try:
        game.screen.blit(game.tiny_font.render(display, True, colour),
                         (area.x, area.centery - game.tiny_font.get_height() // 2))
    finally:
        game.screen.set_clip(previous_clip)


def _draw_mode_picker(game):
    """Draw the new-save screen's GAME MODE picker (see components.Mode).

    Two centred buttons above the difficulty row: Adventure (the authored
    levels) and Endless (no levels — the board the player unlocked is the board
    every run, with random structures and random enemies). The chosen one is
    filled gold and spells its rule out underneath, the way the difficulty
    picker does, so the choice is legible before the save exists (user request:
    "make saves have 2 different modes").
    """
    label = game.tiny_font.render("GAME MODE", True, WHITE)
    game.screen.blit(label, label.get_rect(
        center=(SCREEN_WIDTH // 2, MARBLE_MODE_ADVENTURE_RECT.top - 16)))
    chosen = getattr(game, "mode", Mode.ADVENTURE)
    for value, rect in ((Mode.ADVENTURE, MARBLE_MODE_ADVENTURE_RECT),
                        (Mode.ENDLESS, MARBLE_MODE_ENDLESS_RECT)):
        picked = value == chosen
        pygame.draw.rect(game.screen, (255, 215, 0) if picked else (30, 32, 46),
                         rect, border_radius=10)
        pygame.draw.rect(game.screen,
                         (255, 215, 0) if picked else (120, 120, 140),
                         rect, 3 if picked else 2, border_radius=10)
        name = game.font.render(Mode.name(value).upper(), True,
                                (30, 30, 30) if picked else WHITE)
        game.screen.blit(name, name.get_rect(center=rect.center))
    y = MARBLE_MODE_ADVENTURE_RECT.bottom + 8
    for line in game._wrap_text(Mode.description(chosen), game.tiny_font, 780):
        caption = game.tiny_font.render(line, True, (200, 200, 200))
        game.screen.blit(caption, caption.get_rect(
            midtop=(SCREEN_WIDTH // 2, y)))
        y += 16
def draw_upgrades(game):
    """Draw the UPGRADES tab: the dice balance and the three permanent
    run-start upgrades the player can spend dice on (click a card to buy)."""
    game.screen.fill(BG_COLOR)
    heading = game.main_title_font.render("UPGRADES", True, (255, 215, 0))
    game.screen.blit(heading, heading.get_rect(center=(SCREEN_WIDTH // 2, 70)))
    dice_text = game.font.render(f"DICE: {metagame.dice()}", True, WHITE)
    game.screen.blit(dice_text, dice_text.get_rect(center=(SCREEN_WIDTH // 2, 145)))
    for i, upgrade in enumerate(metagame.UPGRADES):
        rect = game.upgrade_card_rect(i)
        pygame.draw.rect(game.screen, (30, 32, 46), rect, border_radius=14)
        pygame.draw.rect(game.screen, (255, 215, 0), rect, 3, border_radius=14)
        name = game.total_font.render(upgrade["name"], True, WHITE)
        game.screen.blit(name, name.get_rect(center=(rect.centerx, rect.top + 36)))
        bonus = game.small_font.render(metagame.bonus_text(upgrade["id"]),
                                       True, (200, 200, 200))
        game.screen.blit(bonus, bonus.get_rect(center=(rect.centerx, rect.top + 80)))
        for j, line in enumerate(game._wrap_text(upgrade["desc"], game.tiny_font,
                                                 rect.width - 24)):
            surf = game.tiny_font.render(line, True, (150, 150, 160))
            game.screen.blit(surf, surf.get_rect(center=(rect.centerx, rect.top + 110 + j * 16)))
        afford = metagame.dice() >= upgrade["cost"]
        cost = game.font.render(f"{upgrade['cost']} DICE",
                                True, GREEN if afford else (220, 80, 80))
        game.screen.blit(cost, cost.get_rect(center=(rect.centerx, rect.bottom - 26)))
    if game.shop_message:
        msg = game.small_font.render(game.shop_message, True, YELLOW)
        game.screen.blit(msg, msg.get_rect(center=(SCREEN_WIDTH // 2, 205)))
    draw_button(game, UPGRADES_BACK_BUTTON_RECT, "RETURN TO MAIN MENU",
                (60, 60, 80), (84, 84, 112), (44, 44, 60), border_width=2,
                radius=0, label_font=game.font)
def draw_collection_icon(game, kind, value, rect, item=None):
    """Draw an entry's icon (a mini card, a shape outline, an effect icon, a
    scorer tile, a tool, a passive, a structure, a pack bundle, a marble, or a
    trial's or final boss's own tile) into the given rect.

    ``item`` is the ITEM the cell is showing when it is not the plain table
    entry: the collection's NEGATIVE view hands in the negative copy (see
    Game._collection_negative_item), and the tile is drawn from it — so it goes
    through the NEGATIVE look like any other item tile (see draw_item_tile).
    """
    if kind in _TILE_SOURCES:
        # A trial's or a final boss's icon is its tile: the same square the
        # screen is covered in while that modifier is in play (see _build_tile).
        draw_tile(game.screen, _TILE_SOURCES[kind], value, rect)
        pygame.draw.rect(game.screen, WHITE, rect, 1)
        return
    if kind == "card":
        draw_card(game.screen, item or CardItem(value, 0), rect)
        return
    if kind == "pack":
        # A pack's icon is its sealed bundle, in its type's colour with the
        # type's glyph: the codex entry is about the TYPE, so no size is drawn
        # (see draw_pack_bundle).
        if item is not None:
            draw_item_tile(
                game.screen, item, rect,
                lambda surface, box: draw_pack_bundle(surface, value, box),
                pack_icon_rect)
        else:
            draw_pack_bundle(game.screen, value, rect)
        return
    if kind == "marble":
        # A marble's icon is the sphere the board and the top bar's box draw
        # (see draw_marble_icon), on a tile of its TIER's colour so each marble
        # reads apart from its neighbours at a glance.
        tier = Rarity.COLORS[marble_rarity(value)]
        pygame.draw.rect(game.screen, _shade(tier, 0.28), rect)
        pygame.draw.rect(game.screen, tier, rect, 2)
        draw_marble_icon(game.screen, value, rect.inflate(-6, -6))
        return
    if kind == "action":
        draw_action(game.screen, item or ActionItem(value, 0), rect)
        return
    if kind == "tool":
        # A tool's icon is its tile face: the tool's colour and its own drawing
        # (see draw_tool), with no label at this size.
        draw_tool(game.screen, item or ToolItem(value), rect, label=False)
        return
    if kind == "passive":
        draw_passive(game.screen, item or PassiveItem(value), rect,
                     label=False)
        return
    # COMMENTED OUT with the modifier items (user request: "convert golden,
    # diamond, negative, version 2, reusable, token into tools and comment out
    # all other modifier items").
    # if kind == "modifier":
    #     # A modifier's icon is its own tile face: the graft's colour and mark
    #     # (see draw_modifier), with no label at this size.
    #     draw_modifier(game.screen, ModifierItem(value), rect, label=False)
    #     return
    if kind == "structure":
        shown = item or StructureItem(value, 0)
        if is_negative(shown):
            draw_item_tile(
                game.screen, shown, rect,
                lambda surface, box: draw_structure(surface, shown, box),
                structure_icon_rect)
        else:
            draw_structure(game.screen, shown, rect)
        return
    if kind == "match_group":
        # A match group's icon: the mini shape (its first member) or effect its
        # cards trigger on, on a white tile like the condition tiles used to be.
        pygame.draw.rect(game.screen, WHITE, rect)
        pygame.draw.rect(game.screen, BLACK, rect, 2)
        if not _draw_match_group_mini(
                game.screen, MATCH_GROUPS[value], center=rect.center,
                size=int(rect.width * 0.66)):
            glyph = font("tile").render(
                match_group_label(MATCH_GROUPS[value])[0].upper(), True, BLACK)
            game.screen.blit(glyph, glyph.get_rect(center=rect.center))
        return
    # COMMENTED OUT with the conditions: a condition tile's icon (its white face
    # with a mini shape/effect or a letter glyph). A match group's icon above
    # replaces it.
    #
    # if kind == "condition":
    #     pygame.draw.rect(game.screen, condition_color(value), rect)
    #     pygame.draw.rect(game.screen, BLACK, rect, 2)
    #     _draw_condition_center(game.screen, value, rect)
    #     return
    if kind == Component.SCORER:
        if value == Scorer.START:
            # A Start block: an empty unit with a marble in its center.
            _draw_marble_icon(game.screen, rect.center, MARBLE_RADIUS)
            return
        if value == Scorer.FINISH:
            # A Finish block: a white-and-black checkerboard goal.
            _draw_checkerboard(game.screen, rect)
            pygame.draw.rect(game.screen, WHITE, rect, 2)
            return
        # Other scorers: a square filled with the scorer's color inside a
        # white border (the same look as the in-game scorer component), with the
        # scorer's mark on it (see _scorer_art).
        def scorer_face(screen, box):
            pygame.draw.rect(screen, Scorer.color(value), box)
            pygame.draw.rect(screen, WHITE, box, 2)
            _blit_icon_art(screen, _scorer_art(value), box.center,
                           int(min(box.width, box.height) * 0.66))

        if item is not None:
            # The NEGATIVE copy: the very same tile through the gate (see
            # draw_item_tile), so a negative scorer piece wears its look here too.
            draw_item_tile(game.screen, item, rect, scorer_face,
                           scorer_icon_rect)
        else:
            scorer_face(game.screen, rect)
        return
    shape = Shape.RECT if kind == "effect" else value
    block = Block(0, 0, shape=shape,
                  effect=(value if kind == "effect" else Effect.NONE),
                  scorer=Scorer.NONE,
                  origin=(rect.x, rect.y))
    if kind == "effect":
        if item is not None:
            # An effect PIECE's negative copy: the effect's art through the gate.
            draw_item_tile(
                game.screen, item, rect,
                lambda screen, box: _draw_block_effect_icon(
                    Block(0, 0, shape=Shape.RECT, effect=value,
                          origin=box.topleft), screen),
                block_icon_rect)
        else:
            _draw_block_effect_icon(block, game.screen)
    else:
        draw_block_shape_only(block, game.screen)


# The collection's entry cells. A cell shows ONLY its icon now (user request:
# "make each collection entry only show the item's icon, nothing else"); the
# name, rarity, group and description live in the hover/click info box. The
# cells are therefore icon-sized and packed closely together.
COLLECTION_CARD_W, COLLECTION_CARD_H = 48, 48
COLLECTION_DESC_LINES = 5
COLLECTION_DESC_WIDTH = 150    # the width the catalogue descriptions were written for
COLLECTION_COLS = 18       # entries per row
COLLECTION_GAP = 6         # space between cells, both ways
COLLECTION_TOP = 110       # the top of the first row
COLLECTION_ICON_SIZE = 40
COLLECTION_ICON_INSET = 4
COLLECTION_ICON_TOP = 4
# The bands the page paints over its own cells — the heading at the top and the
# RETURN button's row at the bottom. A cursor over either reads nothing (see
# Game.collection_entry_at), because no cell is really showing there.
COLLECTION_HOVER_TOP = 110
COLLECTION_HOVER_BOTTOM = 96

# Codex entry kinds that are not item kinds (see Game._collection_entries): a
# match-group entry stands for the cards built on that group, so it belongs to
# the same family a card does. Every other entry kind is its own kind (a trial
# included — see Group.TRIAL), so this is the only translation needed.
COLLECTION_ENTRY_GROUPS = {"match_group": Group.CARDS}


def collection_entry_group(kind):
    """The group a collection ENTRY belongs to, or None for something no
    family covers (nothing in the codex is: every entry is labelled)."""
    if kind in COLLECTION_ENTRY_GROUPS:
        return COLLECTION_ENTRY_GROUPS[kind]
    return Group.of_kind(kind)


def collection_entry_rect(index):
    """The rect of the collection's ``index``th entry cell, before scrolling."""
    column = index % COLLECTION_COLS
    row = index // COLLECTION_COLS
    x0 = (SCREEN_WIDTH - (COLLECTION_COLS * COLLECTION_CARD_W
                          + (COLLECTION_COLS - 1) * COLLECTION_GAP)) // 2
    return pygame.Rect(
        x0 + column * (COLLECTION_CARD_W + COLLECTION_GAP),
        COLLECTION_TOP + row * (COLLECTION_CARD_H + COLLECTION_GAP),
        COLLECTION_CARD_W, COLLECTION_CARD_H)


# The pack-style pop-up that opens when an entry in the collection is clicked:
# a dimmed backdrop around a centred panel, with the entry's own info box
# inside and a CLOSE button in the pack footer style.
COLLECTION_POPUP_PAD = 20
COLLECTION_POPUP_HEADER = 44
COLLECTION_POPUP_FOOTER = 44
COLLECTION_POPUP_MIN_W = 340
COLLECTION_POPUP_MARGIN = 20
COLLECTION_POPUP_CLOSE_W = 140
COLLECTION_POPUP_CLOSE_H = 26


def collection_popup_display_item(game, entry, negative_view):
    """The item a collection entry shows in the negative view or normally."""
    if entry is None:
        return None
    item = game._collection_entry_item(entry)
    if item is None:
        return None
    if negative_view:
        item = game._collection_negative_item(entry) or item
    return item


def collection_popup_geometry(game, item):
    """The panel, inner info box and CLOSE button of an entry's pop-up."""
    width, height, _name_lines, _desc_lines, _hint_lines = info_layout(
        game, item, "collection")
    info_rect = pygame.Rect(0, 0, width + 2 * INFO_BOX_INSET,
                            height + 2 * INFO_BOX_INSET)
    panel = pygame.Rect(
        0, 0,
        max(info_rect.width + 2 * COLLECTION_POPUP_PAD,
            COLLECTION_POPUP_MIN_W),
        COLLECTION_POPUP_HEADER + info_rect.height + COLLECTION_POPUP_FOOTER)
    panel.center = (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2)
    panel.top = max(panel.top, COLLECTION_POPUP_MARGIN)
    panel.bottom = min(panel.bottom,
                       SCREEN_HEIGHT - COLLECTION_POPUP_MARGIN)
    info_rect.topleft = (panel.centerx - info_rect.width // 2,
                         panel.y + COLLECTION_POPUP_HEADER)
    close_rect = pygame.Rect(0, 0, COLLECTION_POPUP_CLOSE_W,
                             COLLECTION_POPUP_CLOSE_H)
    close_rect.centerx = panel.centerx
    close_rect.top = (panel.bottom - COLLECTION_POPUP_FOOTER
                      + (COLLECTION_POPUP_FOOTER
                         - COLLECTION_POPUP_CLOSE_H) // 2)
    return panel, info_rect, close_rect


def collection_popup_panel_rect(game, item):
    """The pack-style panel of an entry's pop-up."""
    return collection_popup_geometry(game, item)[0]


def collection_popup_close_rect(game, item):
    """The CLOSE button of an entry's pop-up."""
    return collection_popup_geometry(game, item)[2]


def draw_collection_popup(game, entry, negative_view=False):
    """Draw the clicked collection entry as a pack-style modal info pop-up."""
    item = collection_popup_display_item(game, entry, negative_view)
    if item is None:
        return
    panel, info_rect, close_rect = collection_popup_geometry(game, item)
    backdrop = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
    backdrop.fill((0, 0, 0, 150))
    game.screen.blit(backdrop, (0, 0))
    tier = Rarity.of(item)
    border = Rarity.color(tier) if tier is not None else (255, 215, 0)
    pygame.draw.rect(game.screen, (28, 28, 34), panel, border_radius=10)
    pygame.draw.rect(game.screen, border, panel, 3, border_radius=10)
    title = font("small").render(game._item_name(item), True, border)
    game.screen.blit(title, title.get_rect(midtop=(panel.centerx,
                                                   panel.y + 8)))
    mouse = pygame.mouse.get_pos()
    draw_item_info(game, item, "collection", mouse, rect=info_rect)
    hovered, pressed = button_state(close_rect, mouse)
    fill = ((62, 62, 72) if pressed else
            ((96, 96, 108) if hovered else (70, 70, 80)))
    pygame.draw.rect(game.screen, fill, close_rect, border_radius=6)
    pygame.draw.rect(game.screen, WHITE, close_rect, 2, border_radius=6)
    label = font("tiny").render("CLOSE", True, (255, 255, 255))
    lift = (BUTTON_PRESS_DROP if pressed
            else (-BUTTON_HOVER_LIFT if hovered else 0))
    game.screen.blit(label, label.get_rect(
        center=(close_rect.centerx, close_rect.centery + lift)))


def draw_collection(game):
    """Draw the COLLECTION tab: every card, component, pack, marble and trial the
    player can encounter. Entries are revealed only once bought (cards,
    components and packs), held (marbles) or beaten (trials); the rest show \"???\"
    with a black question-mark icon. Each cell shows only the entry's icon; its
    name, rarity, group and description are in the hover/click info box.
    Scrollable with the mouse wheel."""
    game.screen.fill(BG_COLOR)
    entries = game._collection_entries()
    rows = (len(entries) + COLLECTION_COLS - 1) // COLLECTION_COLS
    total_h = COLLECTION_TOP + rows * (COLLECTION_CARD_H + COLLECTION_GAP)
    max_scroll = max(0, total_h - (SCREEN_HEIGHT - 96))
    game.collection_scroll = max(0, min(game.collection_scroll, max_scroll))
    pointer = pygame.mouse.get_pos()
    # A cell is a button (user request: "spread the button hover/press code to
    # pack options, collection entries, and every button in the start menu"):
    # it brightens under the pointer, darkens while a click is held on it, and
    # its icon and text ride a pixel with the state. The bands the page paints
    # over the top and the bottom are not cells (see Game.collection_entry_at),
    # so the pointer over them lights nothing.
    on_page = (COLLECTION_HOVER_TOP <= pointer[1]
               <= SCREEN_HEIGHT - COLLECTION_HOVER_BOTTOM)
    # N (user request: "when the collection is open, allow the player to press
    # "n" to show the negative version of every entry in the collection (if
    # applicable)"): every unlocked entry that HAS a negative version is shown
    # as that copy — its tile through the NEGATIVE look (see draw_item_tile) and
    # its sentence at the numbers the curse leaves it with. An entry with no
    # magnitude at all (a shape, a marble, a trial, a modifier) is left exactly
    # as it was.
    negative_view = getattr(game, "collection_negative", False)
    for i, entry in enumerate(entries):
        kind, value, _name, _desc, has_icon, discovered = entry
        negative_item = None
        if negative_view and discovered:
            negative_item = game._collection_negative_item(entry)
        rect = collection_entry_rect(i)
        rect.y -= game.collection_scroll
        if rect.bottom < 96 or rect.top > SCREEN_HEIGHT - 90:
            continue
        hovered, pressed = (button_state(rect, pointer) if on_page
                            else (False, False))
        if discovered:
            fill, hover_fill, press_fill = (30, 32, 46), (46, 50, 74), (20, 22, 32)
            edge, hover_edge, press_edge = ((255, 215, 0), (255, 238, 130),
                                            (196, 166, 0))
        else:
            fill, hover_fill, press_fill = (20, 20, 28), (32, 32, 44), (14, 14, 20)
            edge, hover_edge, press_edge = ((110, 110, 120), (168, 168, 184),
                                            (84, 84, 94))
        colour = press_fill if pressed else (hover_fill if hovered else fill)
        border = press_edge if pressed else (hover_edge if hovered else edge)
        pygame.draw.rect(game.screen, colour, rect, border_radius=10)
        pygame.draw.rect(game.screen, border, rect, 3 if (hovered or pressed)
                         else 2, border_radius=10)
        lift = button_lift(hovered, pressed)
        cell = rect.move(0, lift)
        icon_rect = pygame.Rect(cell.left + COLLECTION_ICON_INSET,
                                cell.top + COLLECTION_ICON_TOP,
                                COLLECTION_ICON_SIZE, COLLECTION_ICON_SIZE)
        if discovered and has_icon:
            draw_collection_icon(game, kind, value, icon_rect,
                                 item=negative_item)
        else:
            # A locked entry's icon is a black square with a white "???".
            pygame.draw.rect(game.screen, BLACK, icon_rect)
            pygame.draw.rect(game.screen, (90, 90, 100), icon_rect, 1)
            q = game.tiny_font.render("???", True, WHITE)
            game.screen.blit(q, q.get_rect(center=icon_rect.center))
    pygame.draw.rect(game.screen, BG_COLOR, (0, 0, SCREEN_WIDTH, 110))
    pygame.draw.rect(game.screen, BG_COLOR, (0, SCREEN_HEIGHT - 96, SCREEN_WIDTH, 96))
    heading = game.main_title_font.render("COLLECTION", True, (255, 215, 0))
    game.screen.blit(heading, heading.get_rect(center=(SCREEN_WIDTH // 2, 46)))
    if negative_view:
        # The bar says the page is showing the curse, and how to leave it
        # (user request: "when the collection is open, allow the player to
        # press "n" to show the negative version of every entry in the
        # collection (if applicable)").
        hint_text = ("NEGATIVE VIEW — every entry that can be negative is shown with its magnitudes turned over  •  press N to go back  •  scroll to browse")
        hint_color = (255, 140, 190)
    else:
        hint_text = ("Buy a card (a card, an action or a tool), a component or a pack, open a structure, hold a marble, or beat a level with a trial to reveal it  •  N: show the negative of every entry  •  scroll to browse")
        hint_color = (180, 180, 180)
    hint = game.tiny_font.render(hint_text, True, hint_color)
    game.screen.blit(hint, hint.get_rect(center=(SCREEN_WIDTH // 2, 92)))
    draw_button(game, COLLECTION_BACK_BUTTON_RECT, "RETURN TO MAIN MENU",
                (60, 60, 80), (84, 84, 112), (44, 44, 60), border_width=2,
                radius=0, label_font=game.font)
    popup_entry = getattr(game, "collection_popup_entry", None)
    if popup_entry is not None:
        draw_collection_popup(game, popup_entry, negative_view)
        return
    # Hovering a cell shows the SAME info box the item gets in a game (user
    # request: "when hovering over an item in the collection, show the same
    # pop-up info box as when the player hovers over the same item in a real
    # game"). It is drawn last, so it sits over the page like it sits over the
    # board, in the same bottom-left corner; a locked cell has no item to
    # describe, so it shows nothing at all. The box PINS like the game's does, so
    # a keyword chip can be hovered for its rule here too (see draw_sidebar /
    # info_box_hover).
    mouse_pos = pygame.mouse.get_pos()

    def collection_item_at(pos):
        entry = game.collection_entry_at(pos)
        if entry is None or not entry[5]:
            return None, None
        item = collection_popup_display_item(game, entry, negative_view)
        return item, "collection"

    item, source, rect = info_box_hover(game, mouse_pos, collection_item_at)
    if item is None:
        game.info_box_pinned = None
        return
    game._draw_item_info(item, source, mouse_pos, rect=rect)
def profile_menu_geometry(names):
    """Rects for the expandable profile list stacked above the PROFILE button.

    Returns (panel, [one row rect per profile], '+' row rect). The list grows
    upward from the bottom-left button so it never runs off the screen bottom.
    """
    button = PROFILE_BUTTON_RECT
    width = 260
    row_h = 40
    gap = 2
    pad = 6
    count = len(names) + 1  # the profiles plus the '+' row
    panel_h = count * row_h + (count - 1) * gap + 2 * pad
    panel = pygame.Rect(button.left, button.top - 8 - panel_h, width, panel_h)
    rows = []
    y = panel.top + pad
    for _ in range(count):
        rows.append(pygame.Rect(panel.left + 4, y, panel.width - 8, row_h))
        y += row_h + gap
    return panel, rows[:-1], rows[-1]


def profile_name_panel_rects():
    """Rects for the profile name/edit popup:
    (panel, entry, cancel, delete, unlock)."""
    box = pygame.Rect(SCREEN_WIDTH // 2 - 280, 250, 560, 320)
    entry = pygame.Rect(box.left + 70, box.top + 86, box.width - 140, 46)
    cancel = pygame.Rect(box.right - 160, box.bottom - 52, 130, 38)
    delete = pygame.Rect(box.left + 22, box.bottom - 52, 150, 38)
    unlock = pygame.Rect(box.left + 181, box.bottom - 52, 210, 38)
    return box, entry, cancel, delete, unlock


def profile_name_cancel_rect():
    """The Cancel (bottom-right) button on the profile popup; while confirming
    a delete or unlock it acts as the Keep button."""
    return profile_name_panel_rects()[2]


def profile_name_delete_rect():
    """The red Delete (bottom-left) button on the profile edit popup; while
    confirming an unlock it acts as the Unlock button."""
    return profile_name_panel_rects()[3]


def profile_name_unlock_rect():
    """The Unlock-collection (center-bottom) button on the profile edit popup."""
    return profile_name_panel_rects()[4]


def _draw_profile_button(game):
    """The bottom-left PROFILE button showing the active profile's name."""
    rect = PROFILE_BUTTON_RECT
    colour, hovered, pressed = button_fill(rect, (45, 45, 70), (66, 66, 98),
                                           (32, 32, 52))
    pygame.draw.rect(game.screen, colour, rect)
    pygame.draw.rect(game.screen,
                     (255, 215, 0) if game.profile_menu_open else WHITE,
                     rect, 2)
    label = f"Profile: {profiles.current_profile()}"
    while game.small_font.size(label)[0] > rect.width - 16 and len(label) > 9:
        label = label[:-1]
    lift = button_lift(hovered, pressed)
    text = game.small_font.render(label, True, WHITE)
    game.screen.blit(text, text.get_rect(
        midleft=(rect.left + 10, rect.centery + lift)))


def _draw_profile_menu(game):
    """The expandable profile list (current highlighted) plus the '+' row."""
    names = profiles.list_profiles()
    panel, name_rows, plus = profile_menu_geometry(names)
    pygame.draw.rect(game.screen, (22, 22, 38), panel, border_radius=8)
    pygame.draw.rect(game.screen, WHITE, panel, 2, border_radius=8)
    current = profiles.current_profile()
    for i, name in enumerate(names):
        row = name_rows[i]
        if name == current:
            colour, hovered, pressed = button_fill(row, (70, 62, 20),
                                                   (98, 88, 30), (52, 46, 14))
            pygame.draw.rect(game.screen, colour, row)
            pygame.draw.rect(game.screen, (255, 215, 0), row, 2)
        else:
            colour, hovered, pressed = button_fill(row, (48, 48, 78),
                                                   (68, 68, 108), (36, 36, 58))
            pygame.draw.rect(game.screen, colour, row)
            pygame.draw.rect(game.screen, (120, 120, 140), row, 1)
        lift = button_lift(hovered, pressed)
        row_text = game.small_font.render(name, True, WHITE)
        game.screen.blit(row_text, row_text.get_rect(
            midleft=(row.left + 12, row.centery + lift)))
    # The '+' row creates a brand-new profile (its name is typed in the prompt).
    colour, hovered, pressed = button_fill(plus, (28, 80, 44), (38, 110, 60),
                                           (18, 58, 32))
    pygame.draw.rect(game.screen, colour, plus)
    pygame.draw.rect(game.screen, (110, 190, 130), plus, 2)
    lift = button_lift(hovered, pressed)
    plus_glyph = game.total_font.render("+", True, WHITE)
    game.screen.blit(plus_glyph, plus_glyph.get_rect(
        midleft=(plus.left + 14, plus.centery + lift)))
    new_label = game.small_font.render("New profile", True, WHITE)
    game.screen.blit(new_label, new_label.get_rect(
        midleft=(plus.left + 46, plus.centery + lift)))


def _draw_profile_delete_confirm(game, box, keep_rect, delete_rect):
    """The inline confirm shown after Delete is clicked in the edit popup."""
    heading = game.total_font.render("DELETE PROFILE?", True, WHITE)
    game.screen.blit(heading, heading.get_rect(center=(box.centerx, box.top + 44)))
    name = game.profile_name_text.strip() or profiles.current_profile()
    msg = f"Delete '{name}' and all of its data?"
    y = box.top + 112
    for line in game._wrap_text(msg, game.font, box.width - 90):
        surf = game.font.render(line, True, (235, 235, 235))
        game.screen.blit(surf, surf.get_rect(center=(box.centerx, y)))
        y += 30
    if getattr(game, "profile_delete_error", False):
        note = game.small_font.render(
            "Couldn't delete the folder — it may be in use. Try again.",
            True, (255, 130, 130))
        game.screen.blit(note, note.get_rect(center=(box.centerx, box.top + 170)))
    # Bottom-right Keep (cancel rect).
    draw_button(game, keep_rect, "Keep", (70, 70, 95), (94, 94, 124),
                (52, 52, 72), border_width=2, radius=0, label_font=game.font)
    # Bottom-left Delete.
    draw_button(game, delete_rect, "Delete", (190, 45, 45), (224, 72, 72),
                (150, 30, 30), border_width=2, radius=0, label_font=game.font)


def _draw_profile_unlock_confirm(game, box, keep_rect, unlock_rect):
    """The inline confirm shown after the Unlock-collection button is clicked.

    Explains that unlocking everything permanently disables achievements; the
    bottom buttons become Keep (bottom-right) / Unlock (bottom-left).
    """
    heading = game.total_font.render("UNLOCK COLLECTION?", True, WHITE)
    game.screen.blit(heading,
                     heading.get_rect(center=(box.centerx, box.top + 44)))
    msg = ("Reveal every entry in the collection for this profile? This "
           "permanently disables ALL achievements — no new ones can unlock "
           "after this (already-earned ones stay).")
    y = box.top + 112
    for line in game._wrap_text(msg, game.font, box.width - 90):
        color = (255, 190, 150) if "disables ALL" in line else (235, 235, 235)
        surf = game.font.render(line, True, color)
        game.screen.blit(surf, surf.get_rect(center=(box.centerx, y)))
        y += 30
    # Bottom-right Keep (cancel rect).
    draw_button(game, keep_rect, "Keep", (70, 70, 95), (94, 94, 124),
                (52, 52, 72), border_width=2, radius=0, label_font=game.font)
    # Bottom-left Unlock (the edit popup's delete rect).
    draw_button(game, unlock_rect, "Unlock", (190, 110, 45), (224, 144, 70),
                (150, 86, 30), border_width=2, radius=0, label_font=game.font)


def _draw_profile_name_prompt(game):
    """The modal popup for creating or editing (renaming/deleting) a profile.

    Create mode shows an empty name field. Edit mode (clicking the active
    profile) pre-fills the field with its name, swaps the heading to RENAME
    PROFILE, and adds a red Delete button (bottom-left) plus an
    Unlock-collection button (center) that disables achievements. Clicking
    Delete or Unlock collection swaps the field for an inline confirm whose
    bottom buttons become Keep (bottom-right) / Delete or Unlock (bottom-left).
    """
    box, entry, cancel, delete, unlock = profile_name_panel_rects()
    overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 175))
    game.screen.blit(overlay, (0, 0))
    pygame.draw.rect(game.screen, (30, 30, 46), box, border_radius=12)
    pygame.draw.rect(game.screen, (255, 215, 0), box, 3, border_radius=12)
    if game.profile_delete_confirm:
        _draw_profile_delete_confirm(game, box, cancel, delete)
        return
    if game.profile_unlock_confirm:
        _draw_profile_unlock_confirm(game, box, cancel, delete)
        return
    if game.profile_renaming:
        heading = game.total_font.render("RENAME PROFILE", True, WHITE)
        hint_text = "Type a new name, then press Enter"
    else:
        heading = game.total_font.render("NEW PROFILE", True, WHITE)
        hint_text = "Type a name, then press Enter"
    game.screen.blit(heading,
                     heading.get_rect(center=(box.centerx, box.top + 40)))
    pygame.draw.rect(game.screen, (8, 8, 18), entry)
    pygame.draw.rect(game.screen, WHITE, entry, 2)
    shown = game.profile_name_text
    while (game.font.size(shown)[0] > entry.width - 24 and len(shown) > 1):
        shown = shown[:-1]
    surf = game.font.render(shown, True, WHITE)
    game.screen.blit(surf,
                     surf.get_rect(midleft=(entry.left + 10, entry.centery)))
    # A static caret so the player can see where typing lands.
    caret_x = entry.left + 12 + surf.get_width()
    pygame.draw.line(game.screen, WHITE, (caret_x, entry.top + 8),
                     (caret_x, entry.bottom - 8), 2)
    hint = game.small_font.render(hint_text, True, (200, 200, 212))
    game.screen.blit(hint, hint.get_rect(center=(box.centerx, box.top + 160)))
    # Bottom-right Cancel (kept from the original create popup).
    draw_button(game, cancel, "Cancel", (70, 70, 95), (94, 94, 124),
                (52, 52, 72), border_width=2, radius=0, label_font=game.font)
    # Edit mode only: Delete (bottom-left) and the Unlock-collection button
    # (center) with a caution line above it.
    if game.profile_renaming:
        caution = ("Unlock collection reveals everything, but disables "
                   "achievements for this profile (permanent).")
        cy = box.bottom - 96
        for line in game._wrap_text(caution, game.small_font, box.width - 120):
            note = game.small_font.render(line, True, (255, 175, 130))
            game.screen.blit(note, note.get_rect(center=(box.centerx, cy)))
            cy += 18
        draw_button(game, delete, "Delete", (180, 45, 45), (214, 72, 72),
                    (140, 30, 30), border_width=2, radius=0,
                    label_font=game.font)
        draw_button(game, unlock, "Unlock collection", (40, 60, 90),
                    (60, 88, 128), (28, 42, 64), border_width=2, radius=0,
                    label_font=game.small_font)


def draw_title_screen(game):
    """Draw the title screen: the game's name, the 6 save slots, and the
    ACHIEVEMENTS button.

    The save slots are shown directly here — there is no separate
    PLAY-then-slots step anymore.
    """
    game.screen.fill(BG_COLOR)
    title = game.main_title_font.render("MARBLE RUN", True, (255, 215, 0))
    game.screen.blit(title, title.get_rect(center=(SCREEN_WIDTH // 2, 110)))
    subtitle = game.font.render("Choose a save slot to play", True, WHITE)
    game.screen.blit(subtitle, subtitle.get_rect(center=(SCREEN_WIDTH // 2, 160)))
    if game.slot_confirm_index is not None:
        save_system._draw_slot_confirm(game, game.slot_confirm_index)
    else:
        for i in range(save_system.SAVE_SLOT_COUNT):
            save_system._draw_slot_box(game, i, save_system.slot_rect(i))
        up = UPGRADES_BUTTON_RECT
        draw_button(game, up, "UPGRADES", (60, 60, 80), (84, 84, 112),
                    (44, 44, 60), border_width=2, radius=0,
                    label_font=game.font)
        draw_button(game, ACHIEVEMENTS_BUTTON_RECT, "ACHIEVEMENTS",
                    (60, 60, 80), (84, 84, 112), (44, 44, 60), border_width=2,
                    radius=0, label_font=game.font)
        draw_button(game, COLLECTION_BUTTON_RECT, "COLLECTION",
                    (60, 60, 80), (84, 84, 112), (44, 44, 60), border_width=2,
                    radius=0, label_font=game.font)
        # Bottom-left profile switcher (button + expandable list), with Pip's
        # speech bubble just above it unless a profile menu/prompt hides it.
        _draw_profile_button(game)
        if not game.profile_menu_open and not game.profile_naming:
            draw_shop_message(game)
        if game.profile_menu_open:
            _draw_profile_menu(game)
    if game.profile_naming:
        _draw_profile_name_prompt(game)
def draw_achievements(game):
    """Draw the achievements tab: a grid of every achievement (name and
    description; secret descriptions hide as '???' until unlocked) with a
    RETURN TO MAIN MENU button."""
    game.screen.fill(BG_COLOR)
    heading = game.main_title_font.render("ACHIEVEMENTS", True, (255, 215, 0))
    game.screen.blit(heading, heading.get_rect(center=(SCREEN_WIDTH // 2, 70)))
    if achievements.is_disabled():
        note = game.small_font.render(
            "Achievements disabled for this profile — the collection was fully "
            "unlocked. No new achievements can unlock.",
            True, (255, 175, 130))
        game.screen.blit(note, note.get_rect(center=(SCREEN_WIDTH // 2, 116)))
    cols = 2
    card_w, card_h = 440, 130
    gap_x, gap_y = 30, 22
    x0 = (SCREEN_WIDTH - (cols * card_w + gap_x)) // 2
    y0 = 150
    for i, ach in enumerate(achievements.all_achievements()):
        col = i % cols
        row = i // cols
        rect = pygame.Rect(x0 + col * (card_w + gap_x), y0 + row * (card_h + gap_y), card_w, card_h)
        unlocked = achievements.is_unlocked(ach.id)
        if unlocked:
            pygame.draw.rect(game.screen, (35, 40, 60), rect, border_radius=10)
            pygame.draw.rect(game.screen, (255, 215, 0), rect, 3, border_radius=10)
        else:
            pygame.draw.rect(game.screen, (25, 25, 35), rect, border_radius=10)
            pygame.draw.rect(game.screen, (120, 120, 130), rect, 2, border_radius=10)
        name_color = WHITE if unlocked else (150, 150, 160)
        name = game.font.render(ach.name, True, name_color)
        game.screen.blit(name, name.get_rect(midtop=(rect.centerx, rect.top + 16)))
        desc = game.small_font.render(achievements.display_description(ach), True,
                                      (200, 200, 200) if unlocked else (120, 120, 130))
        game.screen.blit(desc, desc.get_rect(midtop=(rect.centerx, rect.top + 52)))
        if unlocked:
            mark = game.small_font.render("UNLOCKED", True, GREEN)
            game.screen.blit(mark, mark.get_rect(midbottom=(rect.centerx, rect.bottom - 12)))
    draw_button(game, ACHIEVEMENTS_RETURN_BUTTON_RECT, "RETURN TO MAIN MENU",
                (60, 60, 80), (84, 84, 112), (44, 44, 60), border_width=2,
                radius=0, label_font=game.font)
def draw_popups(game):
    """Draw the compact bottom-of-screen popups (achievement unlocks,
    collection discoveries). The newest sits at the bottom touching the screen
    edge; older ones stack above it without overlapping, and each slides up
    from under the screen, holds, then slides back down."""
    count = len(game.popups)
    for i, popup in enumerate(game.popups):
        idx_from_bottom = count - 1 - i
        rest_y = SCREEN_HEIGHT - popup.HEIGHT - idx_from_bottom * (popup.HEIGHT + popup.GAP)
        draw_popup(game, popup, int(rest_y + popup.offset()))


def draw_popup(game, popup, y):
    """Draw one compact popup bar (title on the left, description beside it)."""
    width = 380
    height = popup.HEIGHT
    x = (SCREEN_WIDTH - width) // 2
    rect = pygame.Rect(x, y, width, height)
    pygame.draw.rect(game.screen, (25, 25, 45), rect, border_radius=8)
    pygame.draw.rect(game.screen, popup.color, rect, 2, border_radius=8)
    title = game.small_font.render(popup.title, True, popup.color)
    game.screen.blit(title, title.get_rect(midleft=(rect.left + 12, rect.centery)))
    desc_x = rect.left + 14 + title.get_width()
    max_desc_w = max(20, rect.right - 12 - desc_x)
    desc = popup.description
    while game.tiny_font.size(desc)[0] > max_desc_w and len(desc) > 1:
        desc = desc[:-1]
    desc_surf = game.tiny_font.render(desc, True, WHITE)
    game.screen.blit(desc_surf, desc_surf.get_rect(midleft=(desc_x, rect.centery)))


def draw_game_over(game):
    """Draw the game-over overlay with the player's stats and four options:
    keep items for the next game, return to the main menu, start a new game, or
    keep playing. The run-24 end reads "VICTORY!" / "PERFECT WIN!"; a defeat
    reads "GAME OVER"."""
    if not game.game_over:
        return
    overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 210))
    game.screen.blit(overlay, (0, 0))

    if game.game_perfect:
        title = "PERFECT WIN!"
        color = (255, 215, 0)  # gold
    elif game.game_won:
        title = "VICTORY!"
        color = GREEN
    else:
        title = "GAME OVER"
        color = (255, 80, 80)
    title_surf = game.total_font.render(title, True, color)
    game.screen.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 160)))

    left_stats = [
        f"Runs met: {game.runs_cleared} / {min(game.run_number, TOTAL_RUNS)}",
        f"Runs failed: {game.failed_runs}",
        f"Best total: {_fmt_tenth(game.score_total)}",
        f"Cash: {game.cash}",
        (f"Highest score for one roll: "
        f"{_fmt_tenth(getattr(game, 'max_roll_score', 0.0))}"),
        f"Total rerolls used: {getattr(game, 'total_rerolls_used', 0)}",
        f"Most cash owned: ${getattr(game, 'max_cash_held', 0)}",
        (f"Most last run cash gained: "
        f"${getattr(game, 'max_last_run_cash_gained', 0)}"),
        f"Most energy: {getattr(game, 'max_energy_held', 0)}",
    ]
    right_stats = [
        (f"New collection discoveries: "
        f"{getattr(game, 'collection_discoveries', 0)}"),
        f"Blocks triggered: {getattr(game, 'blocks_triggered', 0)}",
        f"Items obtained: {getattr(game, 'items_obtained', 0)}",
        f"Items sold: {getattr(game, 'items_sold', 0)}",
        f"Marbles spent: {getattr(game, 'total_marbles_spent', 0)}",
        (f"Highest row above Start: "
        f"{getattr(game, 'highest_row_reached', 0)}"),
        f"Board squares unlocked: {len(game.unlocked_cells)}",
        f"Structures opened: {getattr(game, 'structures_opened', 0)}",
    ]
    if not game.game_won and game.game_over_dice_gained:
        right_stats.append(f"Dice earned: {game.game_over_dice_gained}")
    left_x = SCREEN_WIDTH // 2 - 280
    right_x = SCREEN_WIDTH // 2 + 280
    y = 210
    for index in range(max(len(left_stats), len(right_stats))):
        if index < len(left_stats):
            surf = game.font.render(left_stats[index], True, WHITE)
            game.screen.blit(
                surf, surf.get_rect(center=(left_x, y)))
        if index < len(right_stats):
            surf = game.font.render(right_stats[index], True, WHITE)
            game.screen.blit(
                surf, surf.get_rect(center=(right_x, y)))
        y += 32

    kept = list(getattr(game, "kept_for_next_game", []) or [])
    keep_limit = game.gameover_keep_limit()
    for rect, label, color in (
        (GAME_OVER_KEEP_BUTTON_RECT,
         f"KEEP FOR NEXT GAME ({len(kept)}/{keep_limit})",
         (120, 90, 40) if kept else (80, 70, 50)),
        (GAME_OVER_MENU_BUTTON_RECT, "MAIN MENU", (70, 70, 90)),
        (GAME_OVER_NEW_BUTTON_RECT, "NEW GAME", (40, 160, 40)),
        (GAME_OVER_CONTINUE_BUTTON_RECT, "CONTINUE", (60, 90, 170)),
    ):
        pygame.draw.rect(game.screen, color, rect)
        pygame.draw.rect(game.screen, WHITE, rect, 2)
        text = game.font.render(label, True, WHITE)
        game.screen.blit(text, text.get_rect(center=rect.center))
