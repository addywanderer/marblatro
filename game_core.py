"""Setting up and resetting the game: the window, the board's locked squares,
the meta-game buttons and the profile menu."""

import contextlib
import math
import random

import pygame

import achievements
import collection
import metagame
import profiles
import rolling
import save_system
import sounds
import tutorial
import ui
from blocks import Block
from components import (
    DEFAULT_DIFFICULTY,
    DEFAULT_MODE,
    MARBLE_START_COUNT,
    MATCH_GROUPS,
    Action,
    Card,
    Component,
    Effect,
    MarbleType,
    Modifier,
    Pack,
    Passive,
    Scorer,
    Shape,
    Structure,
    Tool,
    Trial,
    block_price_for,
)
from config import *
from items import (
    BlockItem,
    ToolItem,
    make_card_item,
)
from marble import MarbleColumn
from rolling import *
from shop import Shop
from toolbox import Toolbox
from ui import make_icon


class CoreMixin:
    """Setting up and resetting the game: the window, the fonts, the
    board's locked squares and the player's menus."""

    def __init__(self):
        # The score state (see the score_chips / score_mult properties below):
        # the marble a payoff is currently being paid to, and the run's base
        # chips x mult that every released marble is seeded from.
        self._score_marble = None
        self._base_chips = RUN_BASE_CHIPS
        self._base_mult = RUN_BASE_MULT
        # The save's master seed (a string, shown/entered on the new-save
        # screen) and the text currently typed into that field. A plain Game
        # starts unseeded; starting a new save always assigns a seed (typed, or
        # generated when the field is left blank).
        self.seed = None
        self.seed_text = ""

        # The window, and the off-screen surface every frame is drawn into.
        # Drawing off-screen and presenting the finished frame in one blit (see
        # _present) is what keeps the CRT filter from flickering: the filter
        # rewrites the whole frame — it clears it and lays the warped bands back
        # down — and those half-finished states must never reach the window.
        self.display = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        self.screen = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))

        # Every font the game draws with, built ONCE here (see FONT_SIZES). The
        # ui's drawing helpers are handed a bare surface rather than the Game,
        # so they adopt this same table through ui.bind_fonts below instead of
        # building a font of their own: they used to build a throwaway embedded
        # default font on every frame — the marble "+" marker, the key/portal
        # numbers, the Spirit token labels, the 8 ball's digit and the letter
        # glyph an id with no art falls back to — a per-frame allocation in the
        # wrong typeface.
        self.fonts = {role: pygame.font.Font(GARET_FONT_PATH,
                                             max(1, int(size * FONT_SCALE)))
                      for role, size in FONT_SIZES.items()}
        # An item's COMMENT is drawn ITALIC under its name in the info box (user
        # request; see ui.draw_item_info). Pygame's italics are a flag on the
        # FONT INSTANCE, so the slanted face has to be a font of its own rather
        # than the shared "small" one slanted for every line that uses it.
        self.fonts["italic"].set_italic(True)
        # The title screens' display face is its own typeface, unscaled.
        self.fonts["title"] = pygame.font.Font(TITLE_FONT_PATH, 90)
        self.tiny_font = self.fonts["tiny"]
        self.small_font = self.fonts["small"]
        self.italic_font = self.fonts["italic"]
        self.font = self.fonts["font"]
        self.required_font = self.fonts["required"]
        self.total_font = self.fonts["total"]
        self.main_title_font = self.fonts["title"]
        ui.bind_fonts(self.fonts)

        pygame.display.set_caption("Marblatro")
        pygame.display.set_icon(make_icon())
        self.clock = pygame.time.Clock()
        self.running = True

        # ...before reset_game(), which hands the player their first items: an
        # item that is BORN negative (see rolling.roll_negative_modifier) is a
        # collection discovery, and a discovery pushes a popup.
        self.popups = []
        self.reset_game()
        # Every save slot's file exists from the start (empty placeholders);
        # saving a game fills one in, loading reads one back.
        save_system.ensure_saves()
        # The title screen shows first: the game's name, the 6 save slots the
        # player loads or starts a game from, and an ACHIEVEMENTS button.
        self.title_screen = True
        # The CRT screen filter (see crt.py): on by default, toggled with F2,
        # remembered per profile (metagame.json). It is a post-process over the
        # finished frame, applied by _present below.
        self.crt_filter = metagame.crt_filter()
        # The active save slot (1..6) chosen on the title screen; P saves to
        # it. None until the player picks one.
        self.save_slot = None
        self.slot_confirm_index = None  # slot (0..5) whose LOAD/WIPE panel is open
        # True while the achievements tab (a grid of all achievements) is open.
        self.achievements_open = False
        # True while the marble-type selection screen (shown when starting a
        # new save) is open; the player picks one marble type per save.
        self.marble_selecting = False
        # True while the UPGRADES tab (spend metagame dice on permanent run
        # bonuses) is open from the title screen.
        self.upgrades_open = False
        # True while the COLLECTION tab (the discovered cards, components,
        # packs, marbles and trials) is open from the title screen.
        self.collection_open = False
        # True while the collection is showing the NEGATIVE version of every
        # entry that has one (the N key — user request: "when the collection is
        # open, allow the player to press "n" to show the negative version of
        # every entry in the collection (if applicable)").
        self.collection_negative = False
        # The collection entry whose pack-style info pop-up is open, or None.
        self.collection_popup_entry = None
        # The compact bottom-of-screen popups (achievement unlocks, collection
        # discoveries) that slide up from under the screen, hold, then slide
        # back down.
        self.popups = []
        # The bottom-left PROFILE switcher on the title screen: the button
        # expands into the current profile's list (each profile owns its own
        # save slots + achievements/collection/metagame files), and its "+"
        # row opens the name-entry prompt that creates a new profile.
        self.profile_menu_open = False
        self.profile_naming = False
        # True while the popup is editing the ACTIVE profile (rename/delete);
        # False while it is creating a brand-new profile.
        self.profile_renaming = False
        # True while the edit popup shows the inline "delete this profile?"
        # confirm (its bottom buttons become Keep / Delete) instead of the
        # name field.
        self.profile_delete_confirm = False
        # True while the edit popup shows the inline "unlock the whole
        # collection?" confirm (its bottom buttons become Keep / Unlock) —
        # this permanently disables achievements for the profile.
        self.profile_unlock_confirm = False
        # True when the last delete attempt could not remove the folder (e.g.
        # Windows has it locked or read-only); shows a note in the confirm.
        self.profile_delete_error = False
        self.profile_name_text = ""

    # --- the purse, and the two records the bar measures it against ----------
    # User request: "the leftmost four boxes should contain a bar that
    # represents the current fraction of that box's number ... divided by a
    # different number, which in order are: (most cash ever held in this save,
    # most last run cash gained in this save, max energy, and runs that the
    # player can fail before losing)". The two records are kept HERE rather than
    # by the (many) places that earn cash: every write to the purse goes through
    # the property below, so nothing can raise the cash without raising the
    # record with it.
    @property
    def cash(self):
        """The player's purse (see the setter, which keeps the save's record)."""
        return self._cash

    @cash.setter
    def cash(self, value):
        """Set the purse, remembering the most this save has ever held.

        The value is stored as it comes (the game already writes whole dollars,
        and nothing here may round a player's money), and the record only
        follows a NUMBER: a test that drops something the save file cannot write
        into the purse must still reach the save path (see
        test_save_integrity), so a non-number is kept but never recorded.
        """
        self._cash = value
        if (isinstance(value, (int, float))
                and value > getattr(self, "max_cash_held", 0)):
            self.max_cash_held = value

    def note_last_run_cash(self, gained):
        """Record a run's earnings, and the most any run has earned this save.

        The end-of-run award writes ``last_run_cash_gained`` through this door
        (see _award_cash), so the record the bar's LAST RUN box measures against
        can never fall behind the number the box prints.
        """
        self.last_run_cash_gained = gained
        if gained > getattr(self, "max_last_run_cash_gained", 0):
            self.max_last_run_cash_gained = gained

    @property
    def energy(self):
        """The player's current energy (see the setter, which keeps the record)."""
        return self._energy

    @energy.setter
    def energy(self, value):
        """Set the energy bar, remembering the most this save has ever held."""
        self._energy = value
        if (isinstance(value, (int, float))
                and value > getattr(self, "max_energy_held", 0)):
            self.max_energy_held = value

    def note_item_obtained(self, count=1):
        """Note items gained for the game-over stats (see ui.draw_game_over)."""
        self.items_obtained = getattr(self, "items_obtained", 0) + int(count)

    def note_item_sold(self):
        """Note an item sold for the game-over stats."""
        self.items_sold = getattr(self, "items_sold", 0) + 1

    def note_reroll_used(self):
        """Note a reroll used for the game-over stats."""
        self.total_rerolls_used = getattr(self, "total_rerolls_used", 0) + 1

    def note_collection_discovery(self):
        """Note a new collection discovery for the game-over stats."""
        self.collection_discoveries = (
            getattr(self, "collection_discoveries", 0) + 1)

    # --- the round's ENERGY BUDGET ------------------------------------------
    # User request: a card that raises the run's energy. MAX_ENERGY is the base
    # every run is given; each Battery the player owns adds its own point
    # (MAGNITUDES.BATTERY_ENERGY), and every Inaction use banks its magnitude
    # (MAGNITUDES.INACTION_ENERGY, 0.5 by default) for good. It is DERIVED
    # rather than stored, so buying a Battery or using an Inaction takes effect
    # immediately and a save has nothing extra to keep in step; what is left of
    # the bar is still `Game.energy` (see _refill_energy, which sets it at every
    # roll and level change).
    @property
    def max_energy(self):
        total = (MAX_ENERGY
                 + self.card_magnitude(Card.BATTERY, "energy")
                 + float(getattr(self, "inaction_used", 0) or 0))
        return int(total) if float(total).is_integer() else total

    def _refill_energy(self):
        """Set the bar to the player's whole budget at a roll or level change.

        User request: "When the roll or level changes, set the player's current
        energy to its 'max energy', which starts at 3 in the game." The bar is
        SET — a build phase that ends with energy unspent does not carry it into
        the next one — and it is set at BOTH boundaries: a roll coming home
        (_end_roll, the build phase the next roll is planned in) and a level
        giving way to the next (_continue_run, and reset_run when a run is laid
        out).

        "The player can have a higher current energy than their max energy": a
        bar past the budget is legal, so nothing here or in the save caps it —
        what GRANTS energy is applied AFTER this (see _pay_next_roll_energy,
        which pays Packed's bank into the fresh bar, and the actions that hand
        energy over for eating a card).
        """
        self.energy = self.max_energy

    # --- the score: one chips/mult pair PER MARBLE ---------------------------
    # Every marble carries its own chips and mult (Marble.chips / Marble.mult),
    # so a block's scorer only moves the score of the marble that collided with
    # it and two marbles on the board can be worth very different amounts.
    #
    # These properties keep every other reader and writer — cards, Spirit
    # tokens, the HUD, saves, the score total — working unchanged: they resolve
    # to "the score being paid", which is the marble the contact loop is
    # currently handling (``_score_marble``, set in _apply_block_score_effect
    # and around each marble's contacts), else the first marble still in play,
    # and finally the run's BASE pair when the board holds no marble at all (a
    # card that pays at the start of a run, before anything is released).
    # Writing before the marbles exist therefore moves the base, and every
    # released marble is seeded from it (see _release_start_marble).
    @property
    def score_marble(self):
        if self._score_marble is not None:
            return self._score_marble
        for marble in self.marbles:
            if not getattr(marble, "finished", False):
                return marble
        return self.marbles[-1] if self.marbles else None

    @property
    def score_chips(self):
        marble = self.score_marble
        return self._base_chips if marble is None else marble.chips

    @score_chips.setter
    def score_chips(self, value):
        marble = self.score_marble
        if marble is None:
            self._base_chips = value
        else:
            marble.chips = value

    @property
    def score_mult(self):
        marble = self.score_marble
        return self._base_mult if marble is None else marble.mult

    @score_mult.setter
    def score_mult(self, value):
        marble = self.score_marble
        if marble is None:
            self._base_mult = value
        else:
            marble.mult = value

    def reset_game(self, difficulty=None):
        """Start a brand-new game: clear the board and reset all progress.

        The TRIAL SYSTEM's on/off switch is the one setting a new game does not
        touch: a player's game always has it on, and a test that switches it off
        before starting a save expects it to stay off — `start_new_game_in_slot`
        resets the game and then lays the first level out, so forcing it back on
        here would deal that level under a random trial (a Slim pickings level
        hands out one structure fewer, an All finishes one stands finish blocks
        on the frontier) and make the level depend on a draw.

        ``difficulty`` is the level the save being started was created at (see
        Difficulty), handed in by start_new_game_in_slot: the opening run's
        trials are drawn below, at that difficulty, so a difficulty-5 save opens
        on the two trials its first level plays (user request: "the first level on
        difficulty 5 has 1 trial, not 2 so fix that"). None — every other reset —
        deals the default level.
        """
        self.marbles = []
        self.grid = {}
        self._score_marble = None
        self._base_chips = RUN_BASE_CHIPS
        self._base_mult = RUN_BASE_MULT
        # A brand-new game carries none of the last one's juice: its bursts, its
        # screen kick, or the numbers the bar was still rolling up.
        self.fx_particles = []
        self.score_particles = []
        self.trail_particles = []
        self.shake_kick_pixels = 0.0
        self.shake_kick_timer = 0.0
        self.score_display = {}
        self.dust_time = 0.0
        self.pack_anim = ui.PACK_ANIM_DONE
        self._pack_anim_pack = None
        self.parallax = (0.0, 0.0)
        self.run_active = False
        self.run_complete = False
        self.run_cleared = False
        # LEVELS: a run IS a level now (see components.LEVELS). The number is
        # what the top bar shows, and a level is cleared by DESTROYING its
        # enemies (see enemies_owed): ``level_enemies_required`` is the cast the
        # level laid out and ``enemies_defeated`` counts the ones a marble has
        # killed. An enemy the player disassembles does not count — it can be
        # rebuilt, and only a marble's damage settles it.
        #
        # None means "no level is laid out yet", which is what makes a brand-new
        # game lay its first level out FRESH (see _begin_level): starting the
        # number at 1 would make level 1 look like a level already in play.
        self.level_number = None
        self.enemies_defeated = 0
        self.level_enemies_required = 0
        # The mode this save plays (see components.Mode): ADVENTURE walks the
        # authored levels, ENDLESS rolls a random wave onto the board the player
        # has unlocked. The new-save screen picks it; a loaded save restores its
        # own (and every save written before the picker existed is adventure).
        self.mode = DEFAULT_MODE
        # The HEIGHT rule's rate (user request: "a block is located 'n' units
        # above the start block ... multiply all of its magnitudes ... by
        # (1 + n/HEIGHT_MAGNITUDE_MULTIPLIER), where HEIGHT_MAGNITUDE_MULTIPLIER
        # starts at 0.04 at the beginning of the game"): each row above the START
        # block is worth this much of a block's magnitude, and each row below
        # takes the same away. It is the GAME's own number (saved) rather than
        # the constant, so something later can raise it.
        self.height_magnitude_multiplier = HEIGHT_MAGNITUDE_MULTIPLIER
        # --- The marble TRAY (user request: "instead of the player choosing one
        # marble and sticking with it for the entire game ...") --------------
        # The marbles the player owns, one entry per marble: its TYPE, and the
        # order they arrived in. A new save starts with MARBLE_START_COUNT plain
        # Vanilla marbles, and every run deals a BALL PACK whose marble options
        # add more (see Game._place_ball_pack / _receive_pack_item).
        self.marbles_owned = [MarbleType.VANILLA] * MARBLE_START_COUNT
        # The COLUMN those marbles stand in (user request: "turn the marble area
        # into just a column of marbles, where the bottom one is used for the run
        # and the other marbles drop to fill its space. the column should be 15
        # marbles high, which is its capacity"): a queue of slots, the run's
        # marble at the bottom. It is a DISPLAY of `marbles_owned` and the bottom
        # slot, never the record of ownership — see Game.sync_marble_column.
        self.marble_column = MarbleColumn(MARBLE_COLUMN_RECT)
        # The marble at the FRONT of the column, waiting for T. Starting a roll
        # takes it out (see Game.start_roll) and the roll CONSUMES it when it
        # ends; the marble above it drops into its place (see
        # sync_marble_column), which is what keeps T ready for the next roll.
        # Resetting the roll (R) puts the roll's own marble back here.
        self.hole_marble = None
        self.sync_marble_column()
        # The marble being DRAGGED along the column, as a slot index, and
        # the slot it was picked up from (user request: "make the player able to
        # change the order that the marbles fall"): see Game.begin_marble_drag.
        # Transient — a drag never survives a frame boundary, let alone a save.
        self.marble_drag_slot = None
        self.marble_drag_from = None
        # The type of the marble the roll in flight is using, or None between
        # rolls. This is what _release_start_marble configures the marble with.
        self.roll_marble = None
        # The score the run's earlier rolls already banked: a run is rolled
        # MORE THAN ONCE now, and each roll's payoff adds to the run's own
        # (see _compute_total_score / Game._end_roll).
        self.score_banked = 0.0
        # Everything the roll in flight can change, captured when it starts, so
        # R can put the board back to just before it (see Game.reset_roll) —
        # and whether that reset has already happened, so pressing R twice
        # cannot hand the same marble back twice.
        self._roll_undo = None
        self._roll_undo_done = False
        # ...and the change the marble cannot undo that closed that rewind, if
        # one has happened since (see Game._block_roll_undo).
        self.roll_undo_blocked = None
        # What the roll DESTROYED or HANDED OVER for good — the block a bomb
        # took with it, the item a satanic block was built from, the structure
        # the marble opened and the pack that came out of it — logged as each
        # one happens, so R puts every one of them back (see
        # Game._undo_roll_changes). The snapshot's own block state cannot carry
        # these: a destroyed item is out of the inventory by then, and the
        # rewind is not a resurrection (see Game._restore_hand).
        self.roll_undone = []
        # True from the moment a run's first roll starts until the run is over:
        # what tells the next roll that the run is already set up (trial applied,
        # per-run counters rolled back, level laid out).
        self.run_started = False
        # The marbles this run has spent, in the order it rolled them: a roll
        # that is reset hands its own marble back (see Game.reset_roll).
        self.roll_marbles_spent = []
        # The wave an endless save's current run plays: its random structures and
        # enemies, as offsets from the board's centre, rolled once per run (see
        # Game._endless_plan_for_run) and saved with the game.
        self.endless_plan = None
        self._endless_level_cache = None
        # The level's cast entries the player has already SETTLED, by plan index:
        # one a marble defeated, and one they took apart (see
        # Game._place_level_enemies). A settled entry is never dealt again, so a
        # disassembled enemy stays in the player's hands until they rebuild it.
        self.spent_enemies = set()
        # ...of which these are the entries the player TOOK APART. A killed foe
        # comes back when the run is reset (user request: "enemies should
        # reappear when the run is reset"); one in the player's hands as parts
        # must not, or R would hand out its pieces a second time (see
        # Game._restore_enemy_cast).
        self.stripped_enemies = set()
        # The level's structures this VISIT has already spent, as
        # (value, x, y): a structure the player opens is gone until the level is
        # laid out anew (a new level, a new game, a load), so no board edit, no
        # R and no T can bring it back (user report: "if the player unlocks a
        # structure using a tool, and then moves the tool, the structure will
        # revert itself back into a locked state").
        self.spent_structures = set()
        # The Picky structures this VISIT has already spent, by bonus index (see
        # _place_bonus_structures). They are the player's reward rather than the
        # level's furniture, so they are remembered apart — but the rule is the
        # same: one that was opened stays gone until the level is laid out anew.
        self.spent_bonus_structures = set()
        # The level's structures this visit has REROLLED, as plan_index -> the
        # value it became (see Game._action_reroll). The level lays its plan out
        # afresh on every board edit, so what a reroll turned a structure into
        # has to be remembered where the plan is written down — otherwise an R
        # would quietly undo the reroll.
        self.structure_rerolls = {}
        # Modifiers already rolled onto a saved level's structures, keyed by
        # ("level", plan_index) / ("bonus", bonus_index). SaveSystem fills this
        # before _begin_level so recreating the structures replays the saved
        # qualities instead of rolling fresh ones.
        self._pending_structure_modifiers = {}
        self.awaiting_after_run = False  # True after a run while the player picks CONTINUE
        self.score_total = 0
        # Round / run progression: 8 rounds of 3 runs each (24 runs total).
        self.run_number = 0  # total runs completed this game (0..TOTAL_RUNS)
        self.round_index = 0  # current round (0-based)
        self.run_in_round = 0  # current run within the round (0-based)
        self.required_score = REQUIRED_SCORES[0]  # the score target for the current run
        # A fresh game starts with a fresh required-score schedule. The module
        # list is persisted in saves, so loading overwrites it afterward.
        REQUIRED_SCORES[:] = [REQUIRED_SCORE_START]
        self.run_results = []  # True when the run met its score target
        self.runs_cleared = 0
        self.failed_runs = 0
        self.game_over = False
        self.game_won = False
        self.game_perfect = False  # True when every one of the 24 runs was cleared
        # Once the player clicks CONTINUE on the game-over screen, the overlay
        # never auto-shows again for this save (the game keeps going endless).
        self.continue_past_game_over = False
        # Dice earned when this game over was a defeat (shown on the game-over
        # screen; 0 for a victory/perfect win).
        self.game_over_dice_gained = 0
        # The items the player picked on the game-over screen to keep for the
        # next game in this save slot (see Game.toggle_kept_item).
        self.kept_for_next_game = []
        # The purse, and the two RECORDS the bar's stat boxes measure against
        # (user requests: "... a bar that represents the current fraction of
        # that box's number ... divided by ... most cash ever held in this save,
        # most last run cash gained in this save"). The records are written by
        # the `cash` setter and by _award_cash, saved with the game and never
        # lowered (see Game.cash / Game.note_last_run_cash).
        self.max_cash_held = 0
        self.max_last_run_cash_gained = 0
        # The game-over screen's stats for this save (see ui.draw_game_over).
        # Like the two cash records above, these run for the whole game and are
        # never lowered.
        self.max_roll_score = 0.0
        self.total_rerolls_used = 0
        self.max_energy_held = 0
        self.collection_discoveries = 0
        self.blocks_triggered = 0
        self.items_obtained = 0
        self.items_sold = 0
        self.total_marbles_spent = 0
        self.highest_row_reached = 0
        self.structures_opened = 0
        self.cash = 60  # Start with finite cash for gameplay
        # The marble type chosen for this save (see MarbleType); a fresh game
        # starts vanilla until the player picks one on the selection screen.
        self.marble_type = MarbleType.VANILLA
        # The difficulty chosen for this save (see Difficulty): how many
        # trials a round is played under and how fast the required score
        # grows. A fresh game starts on the game's original balance until the
        # player picks a level on the selection screen; a loaded save restores
        # its own.
        self.difficulty = (DEFAULT_DIFFICULTY if difficulty is None
                           else difficulty)
        # Whether the permanent metagame upgrade effects (bought with dice on
        # the UPGRADES tab) apply to this save's runs. The player can turn them
        # off for a save on the marble-selection screen; on by default.
        self.upgrades_enabled = True
        # Cash earned during the most recent run: the end-of-run award plus any
        # Cash/Lucky scorer cash paid out during the run (see _award_cash).
        self.last_run_cash_gained = 0
        # Where each dollar of last_run_cash_gained came from: a dict of
        # "base"/"interest"/"score"/"cards"/"scorers" amounts, filled in by
        # _award_cash and shown when the player hovers the shop's cash readout.
        self.last_run_cash_breakdown = {}
        # Cash paid out mid-run by Cash-scorer and Lucky blocks (added to cash
        # at the moment of the trigger). Folded into last_run_cash_gained when
        # the run ends.
        self.run_cash_gained = 0
        # Resource points banked by Shreds/Rubble/Picky scorers. They
        # persist across runs (and saves) and convert into rewards at their
        # thresholds after a run. (Parts banks whole components instead —
        # granted when the run is continued, see parts_run_gain — and Fresh
        # grants a free reroll
        # immediately, so neither banks any points.)
        self.shred_points = 0
        self.rubble_points = 0
        # Free shop rerolls granted by Fresh hits (one per Fresh trigger).
        # Using the shop's REFRESH button spends one instead of the cash fee.
        # They persist across runs and saves; a roll reset takes back only
        # the rerolls that run itself granted (see free_rerolls_run_gain).
        self.free_rerolls = 0
        # How many of the free rerolls above were granted THIS RUN. A roll
        # reset replays the run, so those come back off the bank (the
        # rerolls from earlier runs stay); reset with every fresh run.
        self.free_rerolls_run_gain = 0
        # The Reroll cards this run's own reroll mechanics dealt onto the board
        # (see _spawn_reroll_cards). A roll reset takes them back with
        # the run that dealt them, the way it takes back free_rerolls_run_gain;
        # a card already used is gone and is simply not un-spent. A CONTINUED
        # run keeps them (see _continue_run).
        self.reroll_cards_run_gain = []
        self.option_points = 0
        # PERMANENT STRUCTURES banked by Picky points (one per whole point).
        # Each one puts a new random structure on the board for every run, which
        # the run's layout generates afresh (see _reroll_bonus_structures /
        # _place_bonus_structures): the COUNT is permanent, the structure itself
        # is new every run (user request: "make the 'picky' scorer reward a
        # permanent new random structure generated every run instead of a new
        # 'shop slot'").
        self.bonus_structures = 0
        # The structure each of those is standing as for the run being played,
        # one value per permanent structure (see _reroll_bonus_structures). It is
        # generated at the start of a run and kept for that run's whole length,
        # so a board edit, an R, a T or a load cannot reshuffle it.
        self.bonus_structure_values = []
        # Resource points earned THIS RUN. Like the wrecking ball's per-run
        # gain, they only move into the permanent bank — and convert into
        # rewards — after a run; a roll reset discards them.
        self.shred_run_gain = 0
        self.rubble_run_gain = 0
        self.option_run_gain = 0
        # Bonuses bought with actions (see _action_mass_production,
        # _action_brainstorm and _action_grace).
        #   resource_gain_mult — Mass production v1: a factor on every resource
        #     point THIS RUN banks, set when the action is used and spent when
        #     the run's points are committed (see _commit_resource_points).
        #   resource_gain_bonus — Mass production v2: the same factor, but
        #     permanent for the game (saved).
        #   reroll_discount — the factor a shelf refresh costs (a legacy of the
        #     days when rerolls were shop rerolls; nothing sets it below 1 any
        #     more, and the reroll itself is the Reroll card — see
        #     _spawn_reroll_cards). Kept because saves carry it.
        #   run_xmult_bonus — Grace v1: xMult added to the bank of the run the
        #     action was used for. Read whenever a run starts (see reset_run),
        #     so a restart or a board edit keeps it, and spent when that run
        #     ends (see _continue_run).
        self.resource_gain_mult = 1.0
        self.resource_gain_bonus = 1.0
        self.reroll_discount = 1.0
        self.run_xmult_bonus = 0.0
        # Permanent per-component purchase counts that drive the duplicate-price
        # increase. They only ever go up — never down when a copy is sold or
        # consumed — so a component's price stays elevated once it has risen.
        self.component_purchases = {}
        # Wrecking Ball (Fragile Breaks) permanent bonuses, one per unit scorer.
        # Every Fragile Breaks card permanently grows its scorer's bonus by 3/4
        # of the base every time a fragile block breaks (+3 mult / +23 chips /
        # x1.19 mult); the bonus persists across runs and is SAVED with the
        # game, applied at the start of each run the card is owned. The xMult
        # bonus is the accumulated multiplicative factor (starts at 1.0).
        self.wrecking_bonus = {Scorer.CHIPS_ADD: 0, Scorer.MULT_ADD: 0,
                               Scorer.MULT_MUL: 1.0}
        # The Fragile Breaks gains earned THIS RUN (chips/mult add; xMult is a
        # factor starting at 1.0). They apply live to the run but only become
        # permanent (folded into wrecking_bonus) after the run; a roll reset
        # discards them.
        self.wrecking_run_gain = {Scorer.CHIPS_ADD: 0, Scorer.MULT_ADD: 0,
                                  Scorer.MULT_MUL: 1.0}
        # Tesseract (the whole card): a permanent, saved xMult bonus that grows
        # by TESSERACT_REROLL_XMULT every time the shop is rerolled while the
        # card is owned. It is read at the start of every run and BANKED for the
        # run's end (see cards._apply_tesseract_bonus), so it is an xMult factor
        # starting at 1.0.
        self.tesseract_bonus = 1.0
        # Spirit tokens: one per Spirit action, each keeping a destroyed
        # block's scorer firing at the start of the runs it still covers.
        self.tokens = []
        # Locked board squares earned by Drill-scorer blocks touched THIS RUN.
        # They unlock (one per Drill trigger) after the run only; a roll reset
        # discards them (like cash/resource gains).
        self.drill_run_units = 0
        # Blocks destroyed THIS RUN (a fragile block breaking, or a Satanic
        # block dying): the Undertaker scorer pays +30 mult for each of them
        # before its own touch. Bombs and Sharp blocks destroy themselves AFTER
        # a run, so they never count toward it. Reset every run.
        self.run_blocks_destroyed = 0
        self.discarded_items_run = 0
        # True once a Debt block has triggered THIS RUN: the run then pays no
        # interest (see _award_cash). Reset at the start of every run.
        self.debt_run_triggered = False
        # How many of this run's Procrastination rewinds have been spent, one
        # per copy whose effect applies (see _procrastination_rewind). Reset at
        # the start of every run.
        self.procrastination_rewinds = 0
        # Fresh block contacts THIS RUN (Rally): every fresh non-role block
        # touch counts (re-touches count); a Rally block subtracts its own.
        self.run_fresh_touches = 0
        # Inaction: how many times the do-nothing action has been used. Every
        # INACTION_USES_PER_ENERGY of them buy the run's energy budget one more
        # point, for the rest of the game (saved — see Game.max_energy), and a v2
        # use buys the point outright rather than counting.
        self.inaction_used = 0
        # Packed: the energy its touches have banked for the NEXT roll (user
        # request: "make the 'packed' scorer give the player 1 extra energy on
        # the next roll"). Energy is spent between rolls, so the amount waits
        # here for the roll to end and is paid into the bar then (see
        # Game._pay_next_roll_energy); a roll that is reset hands it back with
        # the rest of the roll (ROLL_STATE_FIELDS), and a run that ends keeps
        # nothing, because there is no next roll to spend it in.
        self.next_roll_energy = 0
        # ...and what the roll that is playing has already paid into the bar, so
        # resetting that roll can take it back out (see _restore_roll).
        self.roll_energy_paid = 0
        # Foresight: the extra items every run's hand holds, one per use of the
        # action (and two for its v2) — saved with the game, because it is a
        # permanent widening of the draw (see Game.hand_size).
        self.foresight_draws = 0
        # The items the player has toggled ON (see _toggle_item_selection: a
        # click selects an item, a second click unselects it).
        self.selection = []
        # Odyssey: the blocks and components the card has put AWAY (see
        # Game._bank_selected_item). They sit out of the inventory — drawn in
        # their own column beside the Spirit tokens — until the run is over,
        # when they come back and pay 7x their sell price. Capped by
        # the card's own count, and saved with the game.
        self.inaccessible = []
        # The first WATCH_BLOCK_LIMIT distinct non-role blocks freshly touched
        # THIS RUN, in touch order: the list is capped at the larger of the two
        # cards' limits, Pedestal retriggers the first PEDESTAL_RETRIGGERS of
        # them and Watch lets only these blocks score at all.
        self.run_first_blocks = []
        # The block freshly touched right before the current one (Echo copies
        # its scorer); None until a second block has been contacted.
        self._prev_contact_block = None
        # The pipe streak in progress (the newest pipe-group touches the marble
        # has just made in a row) and how many sliding groups of three the run
        # has completed — the Fountain whole card's measurement. Both are reset
        # every run; see _count_pipe_streak.
        self.pipe_streak_blocks = []
        self.pipe_streak_run_units = 0
        # The xMult this run has BANKED: the xMult cards and multiplier Spirit
        # tokens multiply into this product and it lands on the multiplier in
        # one go as the run settles (see _apply_xmult / _flush_run_xmult). A
        # scorer never banks — its multiplier lands with the touch that fired it
        # (see _apply_xmult_now).
        self.run_xmult_pending = 1.0
        # Bomb cells primed THIS RUN, keyed by their grid cell, and the blast
        # radius each card's Bomb magnitude carried (a plain set cell defaults
        # to Scorer.blast_radius). A Bomb-scorer block detonates on touch; a
        # Bomb card primes its reference cell for the run's end.
        self.bomb_cells = set()
        self.bomb_radii = {}
        # Seconds the marble(s) spent airborne THIS RUN (plane card). A marble
        # is in the air when it has no block contact that frame.
        self.air_time = 0.0
        # Seconds the marble(s) spent inside a placed block's HITBOX this run,
        # and inside a LOCKED board unit's this run (intangible card). Both are
        # accumulated per marble per frame while the run plays (see
        # _count_inside_time); a locked unit's second counts 30 of an ordinary
        # one, which is the rate ratio the card pays (see cards._named_card_units)
        # and is applied where the measure is read, not here.
        self.inside_block_time = 0.0
        self.inside_locked_time = 0.0
        # Seconds the marble(s) spent inside a LOCKED board unit while the phase
        # effect was OFF this run (the Matrix card). The same overlap test as the
        # line above, gated on the marble not phasing (see
        # _count_locked_no_phase_time).
        self.inside_locked_no_phase_time = 0.0
        # Board units a marble has been IN this roll (see _note_visited_cell).
        # The Explorer card pays for each unit the FIRST time the roll reaches
        # it, and while the card is owned ui.draw_board paints these units in
        # the title screen's own colour — so the set is the card's ledger AND
        # the display. Cleared wherever a roll begins (see
        # _forget_visited_cells), never saved: it is per-roll state like
        # air_time.
        self.visited_cells = set()
        # Strength of the marble-box fire (0..FIRE_MAX_INTENSITY): it grows
        # while the score passes the required score and dies down after the run.
        self.fire_intensity = 0.0
        # The heat-field simulation behind the board fire (see fire.py). It is
        # visual-only, not saved, and created lazily when the fire first lights.
        self._fire_sim = None
        # Seconds left of a HIT's own screen shake — a Bomb going off (see
        # _shake_burst). Kept apart from the fire because the two are separate
        # sources: the fire rumble follows the score, a bang is a fixed burst
        # that dies away wherever the fire is (see ui.shake_offset).
        self.shake_burst_timer = 0.0
        # Block types the marbles have touched THIS RUN, for the cash award.
        # They reset at the start of every run (see reset_run).
        self.touched_shapes = set()
        self.touched_effects = set()
        self.touched_scorers = set()
        # The first/last block freshly contacted this run: Effective cards on
        # Start/End conditions inspect them (first after the start / last
        # before the finish). Reset at the start of every run (reset_run).
        self._first_contact_block = None
        self._last_contact_block = None
        # The touching marble's airborne streak at the run's last fresh block
        # contact (Airball end-condition cards reward it). Run-scoped.
        self._last_contact_air = 0.0
        # The marble's speed at that last fresh contact (an end-condition Quick
        # card measures the run's final block hit with it). Run-scoped.
        self._last_contact_speed = 0.0
        self.run_time = 0.0
        # Director's Cut: seconds since this roll started, and whether its
        # teleport has already fired this roll (see Game._update_directors_cut).
        self.directors_cut_timer = 0.0
        self.directors_cut_fired = False
        # Astronaut: seconds since its last 0.1s check, and whether any marble
        # was pulled by a black hole during that window.
        self.astronaut_timer = 0.0
        self.astronaut_pulled = False
        self.shop = Shop(SHOP_COORDS, self)
        # The dynamic board: which (col, row) squares of the box are playable,
        # and how many Board Units the player holds. It is set up BEFORE the
        # toolbox below, because laying an item out asks whether its square is
        # unlocked (see ensure_board_cells). A fresh game (see
        # save_system.start_new_game_in_slot) locks the board down to its
        # starting region; a Board Unit bought in the shop unlocks any locked
        # square. reset_game starts fully unlocked as a clean base; loading a
        # save then restores its saved unlocked squares and Board Units (see
        # save_system._load_save_data).
        self.unlocked_cells = {
            (x, y) for x in range(GRID_WIDTH) for y in range(GRID_HEIGHT)}
        # Board Units currently in hand (each buys one unlocked square).
        self.board_units = 0
        # Whether the bar's UNLOCK toggle is on (see toggle_board_unlock): on,
        # every click on a locked square opens it, buying the unit it needs when
        # there is none in hand. It is a UI mode, not a resource, so it is not
        # saved — and a new game starts with it off (see _reset_board_to_start).
        self.board_unlock_mode = False
        # ENERGY: the budget for the four TOOLS (user request: "using any
        # of flashlight, screwdriver, shovel, or hammer consumes 1 energy"). It
        # is back to the whole budget whenever the ROLL or the LEVEL changes (see
        # Game._refill_energy), so it is a per-roll resource rather than a
        # permanent licence to open every structure on the board (see
        # Game._apply_tool). The BUDGET itself is derived (see the max_energy
        # property above): the base plus whatever the player's Battery cards add
        # to it.
        self.energy = MAX_ENERGY
        # Whether the TINKERER card's free tool use has been spent this run (see
        # Game._spend_tool_energy): the run's layout hands it back (see
        # Game.reset_run).
        self.tinkerer_used = False
        # Cached solid-wall blocks covering the locked squares (see
        # _board_wall_blocks); rebuilt only when the locked set changes.
        self._board_walls = []
        self._board_walls_dirty = True
        # The camera: how far the window has been scrolled across the infinite
        # board, in WORLD pixels (see cell_to_screen / pan_board). At rest it
        # sits so that square (0, 0) is at the window's top-left corner.
        self.camera = (0, 0)
        # This frame's MOUSE PARALLAX, in world pixels: the world slides by this
        # much with the pointer, and the HUD by a fraction of it (see
        # parallax_target / view_camera / hud_parallax and PARALLAX_WORLD_PIXELS).
        # Derived from the pointer every frame and never saved — a fresh game,
        # and a frame that has not been ticked, sit at (0, 0).
        self.parallax = (0.0, 0.0)
        # How big the board is drawn: SCREEN pixels per world pixel (user
        # request: "allow the player to zoom in and out of the board"). 1.0 is
        # the board at its own size, and the mouse wheel moves it continuously
        # with no zoom-in or zoom-out limit (see zoom_by).
        self.zoom = ZOOM_DEFAULT
        # The VIEW the save was created with — where its HOME button puts the
        # camera and the zoom back to (user request: "add a home button below
        # the board square button that sets the position and zoom to what it was
        # when the save was created"). Recorded when a save begins (see
        # save_system.start_new_game_in_slot) and saved with it.
        self.home_camera = (0, 0)
        self.home_zoom = ZOOM_DEFAULT
        # The player's portable items. There is no inventory panel any more: the
        # board IS the inventory (see ensure_board_cells), so the toolbox is just
        # the list of parts the player owns.
        self.toolbox = Toolbox(self)
        # An item that leaves the inventory takes its placed block with it (see
        # _drop_placed_copy).
        self.toolbox.on_remove = self._drop_placed_copy
        # Bought cards (like Balatro jokers) lie on the board and apply their
        # effects every run while owned.
        self.cards = []
        # Bought actions (one-use power-ups that modify blocks/cards) lie on the
        # board too, and any number of them (see max_actions). An action is used
        # by selecting it, picking a block/card subject, and pressing S.
        self.actions = []
        self.selected_action = None
        self.selected_action_subject = None
        # The TOOL armed to open a structure, or None (see _select_tool /
        # _apply_tool): tools work exactly like actions — select the tool, select
        # the structure, press S — but they are never spent.
        self.selected_tool = None
        # The pack the player is currently choosing from, or None (see
        # _open_pack / _click_pack): buying a pack opens it, and its overlay
        # holds the screen until the player has kept everything the size
        # allows (or skipped the rest).
        self.open_pack = None
        # How long the open pack's overlay has been up, in seconds: the pack
        # DEALS IN when it opens (see ui.draw_pack_overlay / pack_option_progress)
        # and the clock restarts for a reroll. ``_pack_anim_pack`` is the pack
        # the clock belongs to, so a new pack always starts from nothing.
        self.pack_anim = ui.PACK_ANIM_DONE
        self._pack_anim_pack = None
        # The SHOP structure's counter (user request: "add a new structure, the
        # 'shop'. when the right tool is used on it, it shows a pop-up with the
        # original shop from before the game restructure: 10 items plus a reroll
        # button"). ``shop_open`` holds the overlay up and owns the screen's
        # clicks (see _click_shop_overlay) and ``shop_offers`` is what the
        # counter is dealing; neither is saved — a counter is something the
        # player walks up to in a build phase, not a place to reload into.
        self.shop_open = False
        self.shop_offers = []
        # Where the INFO box was drawn this frame: (item, source, rect). While
        # the pointer is inside that rect the box stays put and stays up, which
        # is what lets the player hover a keyword chip in it and read the word's
        # rule (see ui.draw_sidebar / ui.draw_item_info).
        self.info_box_pinned = None
        # COMMENTED OUT with the conditions: the card builder's state. Selecting
        # an owned Condition component used to start card mode, selecting a
        # Scorer paired it up, and S built the (condition x scorer) card. Every
        # card is whole now, so there is nothing to build.
        # self.card_condition = None
        # self.card_scorer = None
        # self.card_builder_indexes = {}
        # Quick-scorer cards that are armed (their condition was satisfied) and
        # waiting for the marble to hit its NEXT block, so their reward can use
        # that block's impact speed. Cleared at the start and end of each run.
        self.armed_quick = set()
        # Cash earned THIS RUN by Cash-scorer cards. It is not paid out when a
        # card fires: it is folded into the run's end-of-run cash award, so it
        # only sticks after a run (a roll reset discards it).
        self.card_cash_run_gain = 0
        # Components earned THIS RUN by Parts-scorer blocks and cards. Like the
        # Cash-card money above, a trigger does not hand anything over: every
        # Parts trigger banks one component (a card banks its own magnitude in
        # components), and the bank is granted only once the player CONTINUES
        # the run (see _continue_run), so a run that is replayed
        # hands over nothing at all.
        self.parts_run_gain = 0
        # The current run's trials (a run plays one, or TWO at difficulty 5 —
        # see _choose_trial; the difficulty decides which of a round's runs have
        # one) and the blocks/card they affect. The trials are CHOSEN before the
        # run starts (at game start and each time a run advances) so the info
        # box can show them during setup; their effects are applied when the run
        # actually begins.
        # The run being set up at game start is run 0 itself (the run_number a
        # fresh game holds), not the run after the last finished one.
        self._choose_trial(self.run_number)
        # Hands tied's chosen blocks: each of them scores one time fewer this
        # run (see _trigger_limit and TRIAL_TRIGGER_PENALTY).
        self.trial_debuffed_blocks = set()
        self.disabled_card = None
        # The deal-breaker trial's gag: while the trial is on and the player
        # has never sold a card, NO block scores (see _deal_breaker_gags). The
        # sale is recorded HERE, on the game, rather than per run — selling a
        # card once frees the board for the rest of the game — and the record
        # is saved with the game, so loading a save cannot put the gag back on
        # a board the player has already freed (see save_system).
        self.card_sold = False
        # The crumbling trial's chosen fragile blocks (see _apply_trial): a
        # random 1/4 of the placed blocks shatter like real fragile blocks.
        self.trial_fragile_blocks = set()
        # The marble-weight trial rolls heavier or lighter once per run; the
        # factor (2.0 heavy / 0.9 light) scales only the DRIVING effects that
        # move the marble (accelerators, pistons, rotating shapes, conveyors,
        # black holes, repulsors), never fall speed or a bounce.
        self.trial_marble_weight = 1.0
        # The vertigo trial's gravity direction, rolled once per run (see
        # _roll_trial_decision / _apply_trial); None means straight down.
        self.trial_gravity_dir = None
        # This run's rolled trial choices (see _roll_trial_decision): every
        # random pick a trial makes is decided ONCE and replayed from here, so
        # resetting the roll (R) can never reroll it. None until the
        # trial is first applied to a run; a new trial or a new run clears it.
        self.trial_decision = None
        # The seed this run's own random choices derive from, and the RNG the
        # run's in-play dice roll on (the 8 ball's retrigger chance, a Random
        # condition's own measure). A roll can be replayed at will (R), so its
        # dice must be a function
        # of the run, not of how many times the player has rolled it. The seed
        # is drawn once per run (see _choose_trial, called just above) and
        # run_rng is re-seeded from it every time the run (re)starts (see
        # reset_run), which makes a replay play the same run instead of
        # rerolling its luck.
        self.run_rng = random.Random(self.run_seed)
        # The repeats-only trial counts distinct fresh touches per block type
        # (shape/effect/scorer) so only types touched twice contribute to the
        # run's uniqueness score. Reset at the start of each run.
        self.touch_shape_counts = {}
        self.touch_effect_counts = {}
        self.touch_scorer_counts = {}
        # The final boss of the 24th run is gone (user request: "make the final
        # bosses just normal bosses ... for the final boss, just use a random
        # normal boss"): its two modifiers are ordinary trials now, so run 24
        # plays like any other run. This flag records that an ACTION owns the
        # run's target (Grace v2 sets it to 0), so re-deriving the target when
        # the run's trial changes leaves such a run alone (see
        # _refresh_run_target).
        self.target_forced = False
        # Trials can be disabled (used by tests so a random trial can't
        # interfere with a test's expected run behavior). A brand-new game keeps
        # whatever the switch was (see reset_game); a plain Game plays with them
        # on, as the game always has.
        self.trials_enabled = getattr(self, "trials_enabled", True)
        # The shop above was built BEFORE this game's opening run drew its
        # trial (see _choose_trial above), so an opening Slim pickings run
        # still has to shed its two options here. Every later shop is a
        # refreshed one, and those trim as they are built (see _refresh_shop
        # and _continue_run).
        self._trim_shop_for_trial()
        # The toolbox starts with one Start block and one Finish block. They
        # are plain Rect blocks with no effects — exactly the shape and price
        # the shop sells a role block in (see Shop._scorer_offer), so a spare
        # role trades at the same value wherever it came from.
        self.toolbox.add(BlockItem(0, 0, Shape.RECT, Effect.NONE, Scorer.START, 0,
                                   block_price_for(Shape.RECT, [], Scorer.START),
                                   "Start Block", effects=[]))
        self.toolbox.add(BlockItem(0, 1, Shape.RECT, Effect.NONE, Scorer.FINISH, 0,
                                   block_price_for(Shape.RECT, [], Scorer.FINISH),
                                   "Finish Block", effects=[]))
        # The player also starts with the four TOOLS (user request: "make the
        # player start with these 4 items"): a shovel digs, a flashlight
        # reveals, a screwdriver fixes and a hammer breaks, and using one on a
        # structure opens it (see Structure / Game._apply_tool). A use DISCARDS
        # the tool into the deck rather than destroying it (user request: "when
        # tools are used, they should be DISCARDED, not destroyed. discarded
        # means they go back into the deck and can be used again from there"),
        # so the four the player starts with keep coming back round with the
        # deck — one begins on the board and the rest are drawn like any item.
        for row, tool in enumerate(Tool.STARTERS):
            self.toolbox.add(ToolItem(tool, 0, row))
        # The Start and Finish run-role scorers need no entry in the player's
        # collection: every game hands the player those two toolbox blocks, so
        # collection.is_component_discovered reports them as known by itself
        # (see collection.ALWAYS_DISCOVERED_COMPONENTS). Building a Game used to
        # record them on disk instead, which wrote a stray collection.json
        # beside main.py whenever a Game was built without an active profile.
        self.shop_message = ""
        self.shop_message_timer = 0

        self.has_selected = False
        self.selected_toolbox_item = None        # The exact toolbox cell of the selection, so a duplicated component only
        # highlights the specific piece that was clicked (see ui.draw).
        self.selected_toolbox_index = None
        # Map of assigned component -> toolbox cell, for the same reason.
        self.assigned_toolbox_indexes = {}
        self.selected_shape = None  # Shape.RECT
        self.selected_effect = None  # Effect.NONE
        self.selected_scorer = None  # Scorer.CHIPS_ADD
        self.selected_scorer_amount = None  # Scorer.DEFAULT_AMOUNT[Scorer.CHIPS_ADD]
        # The numbers the block in hand's scorer declares of its OWN besides its
        # amount (see Scorer.MAGNITUDES: a Lucky block's 20 mult, $40 cash and
        # 0.33/0.11 chances). They travel with the selection so a block built
        # from a piece a Strength raised is put down carrying what it promised.
        self.selected_scorer_magnitudes = {}
        self.current_block_angle = 0
        self.drawing = False
        # The deck overlay (see Game.toggle_deck / ui.draw_deck_overlay) is
        # showing while this is True.
        self.deck_shown = False
        # The items the current run's draw dealt from the deck — at most the
        # player's hand size (Game.hand_size, see Game.draw_deck_hand). The board
        # also shows the role blocks and whatever the player gained this run, so
        # this is what the DECK button reports as "drawn".
        self.deck_drawn = []
        # An Eyeball pick in progress: the action whose cards are being chosen
        # and how many picks it has left (see Game.arm_deck_pick). While one is
        # armed, the deck overlay is a picker rather than a look.
        self.deck_pick_action = None
        self.deck_pick_left = 0
        # True while the game-over deck overlay is picking items to keep for
        # the next game (see Game.open_gameover_keep_picker).
        self.deck_keep_picking = False
        # The pan gesture: a press on board space with no item under it starts
        # one (see InputMixin.handle_events), and a drag from there scrolls the
        # board (see Game.pan_board).
        self.panning = False
        self.pan_from = (0, 0)
        self.pan_moved = False
        self.paused = False
        # The roll-speed toggle's current multiplier (see toggle_roll_speed and
        # FrameMixin.update): 1.0 is the normal physics rate.
        self.roll_speed = DEFAULT_ROLL_SPEED
        # Seconds of play since the last autosave (see _tick_autosave). Reset
        # with every game, and only ever counted while the game is being
        # played — a save needs a slot, and the autosave skips the states it
        # would have to roll back (a run in flight, a run awaiting CONTINUE).
        self.autosave_timer = 0.0
        # Floating score popups spawned by scoring blocks/cards (see
        # ScoreParticle). They are purely cosmetic and clear on a new game.
        self.score_particles = []
        # The juice a score (or a destroyed block, or the finish) throws: the
        # sparks, rings and shards of juice.py, which are drawn UNDER the marble
        # so nothing ever hides where it is going (see _emit_fx). Purely
        # cosmetic, and they all die on their own in under half a second.
        self.fx_particles = []
        # A scoring hit's own screen shake (see Game._shake_kick): the hardest
        # kick it has landed, in pixels, and how long it has left to die away.
        # The third source on ui.shake_offset, beside the fire and a bomb's
        # bang; a game that has landed no hit shakes not at all.
        self.shake_kick_pixels = 0.0
        self.shake_kick_timer = 0.0
        # The three big score numbers as the bar is DRAWING them on their way up
        # to what they really are (see Game._tick_score_display and
        # ui._score_box_text). A display only: the run's own numbers are never
        # touched — the player just watches them roll up instead of jumping.
        self.score_display = {}
        # Seconds of play the board's drifting dust has been drawn for (see
        # ui._draw_dust). The game's own clock rather than the wall clock, so a
        # redrawn screen stands still and only a played frame moves the dust.
        self.dust_time = 0.0
        # Shrinking/fading marble trail dots (see TrailParticle), cleared on
        # each new run. A dot laid while the board's fire is burning carries
        # that fire, so these are also the marble's fire trail: the flames stand
        # where the marble has been rather than following its current heading.
        self.trail_particles = []
        # Compact bottom popups (achievement unlocks, collection discoveries)
        # that slide up from under the screen, hold, then slide back down.
        self.popups = []
        self.collection_scroll = 0
        self.collection_popup_entry = None

    # ---- Dynamic board: unlock state, walls, and expansion ----

    def _reset_board_to_start(self):
        """Lock the board to its starting region and re-lay the inventory.

        Called when a brand-new game begins (see
        save_system.start_new_game_in_slot), so every new game starts with the
        same centered region unlocked (BOARD_START_WIDTH x BOARD_START_HEIGHT
        squares — a 4x4 patch, user request: "make the size of the starting
        unlocked board squares just 4x4 units"), with a locked ring around it.
        An ENDLESS save starts on a 5x5 patch instead (user request: "In endless
        mode, make the board start with a 5x5 grid of unlocked board units, and
        make the start block start in the center of this square"): its board is
        conserved across runs, so this patch is the board it plays on.
        The patch is deliberately small: the level the run plays opens its own
        SHAPE of squares right after this (see _begin_level /
        _open_level_region), so the board the player builds against is the
        level's, and the patch only guarantees a floor under it. Everything the
        player owns is laid out inside the squares that end up unlocked — an
        item is never left on a locked square. The ring is what Board Units open
        up (see _unlock_cell).

        Items that were standing on a square the region does not cover are laid
        out again inside it (see ensure_board_cells).
        """
        if self.is_endless():
            width = height = ENDLESS_BOARD_START
        else:
            width, height = BOARD_START_WIDTH, BOARD_START_HEIGHT
        # The patch is centred on the board's CENTRE square, which is what lets
        # an endless save stand its Start block in the middle of it (user
        # request: "make the start block start in the center of this square"): a
        # 5x5 patch then runs 2 squares either side of the centre square rather
        # than sitting one square off it.
        x0 = GRID_WIDTH // 2 - width // 2
        y0 = GRID_HEIGHT // 2 - height // 2
        self.unlocked_cells = {
            (x0 + dx, y0 + dy)
            for dx in range(width)
            for dy in range(height)}
        self.board_units = 0
        # The bar's UNLOCK toggle (see toggle_board_unlock) goes back to off
        # with the units: a new game opens its own squares, it does not inherit
        # the player's last expansion spree.
        self.board_unlock_mode = False
        # The level the first run plays is laid out NOW, before the first frame
        # and long before the player presses T (user request: "load the level
        # beforehand ... so that the level does not appear to change randomly"):
        # its own squares are opened, its props, structures and enemies stand on
        # their squares, and the items below are laid out around them. A
        # brand-new game therefore opens on the level it is about to play, not on
        # a bare start region that turns into a level when the run begins. The
        # run's SUPPLY is not dealt here (deal_pack=False): it is handed over
        # after the opening draw below, exactly as every later run is given it.
        self._begin_level(deal_pack=False)
        # A square that is locked again cannot hold an item, so the layout is
        # re-made: anything the new region does not cover moves inside it. The
        # items that never leave the board (the role blocks, the marble packs and
        # the level's structures — see _stays_out_of_the_deck) are not the hand
        # and keep the squares the level gave them. The BALL pack is not one of
        # them: it is dealt onto the board by the layout above and then discarded
        # into the opening draw like any other item, so the pack a run is dealt
        # is no different from the one a later level deals.
        for item in self.owned_items():
            if getattr(item, "placed_cell", None) is not None:
                continue
            if self._stays_out_of_the_deck(item):
                continue
            self.set_item_cell(item, None)
        # Everything but the role blocks goes into the deck FIRST, so the opening
        # hand is a real draw: a brand-new game used to keep the four tools on the
        # squares they were built on, which left the deck empty and dealt a hand
        # of nothing (see _return_hand_to_deck).
        self._return_hand_to_deck()
        # The two ENDS of the opening board are seated before anything else: a run
        # releases its marble from the Start block and ends at the Finish, so a
        # new save must open with them standing (see _stand_role_blocks).
        self._stand_role_blocks()
        self.ensure_board_cells()
        # A brand-new game deals its opening hand through the same draw a run
        # does: every item the player starts with (the four TOOLS) is in the deck
        # now (user request: "shovel, flashlight, screwdriver, hammer all count as
        # items, meaning they are part of the condition that only 4 items can be
        # drawn"), so the board holds a full hand of them plus the START and
        # FINISH blocks, and the DECK button's count is honest from the first
        # frame.
        self.deck_drawn = []
        self.draw_deck_hand()
        # The run's SUPPLY is handed over AFTER the draw, not dealt by it: the
        # ball pack (see _place_ball_pack) and the marbles the Marble Bag wins
        # are things a run is GIVEN, which is how every later run is given them
        # (see _begin_level, which deals them once its level is laid out), so a
        # brand-new save opens on the same board a continued one does. The ball
        # pack is an ordinary item from there on — leaving a roll or a level with
        # it unopened discards it into the deck (see _stays_out_of_the_deck; user
        # request: "Currently, ball packs are never discarded. remove this
        # mechanic.").
        self._place_ball_pack()
        self._deal_marble_bag()
        self._board_walls = []
        self._board_walls_dirty = True
        self.reset_camera()

    def _role_block_item(self, scorer):
        """The player's own START or FINISH block item, or None."""
        for item in self.toolbox.every_item():
            if (getattr(item, "kind", None) == "block"
                    and getattr(item, "scorer", None) == scorer):
                return item
        return None

    def _role_block_cells(self):
        """The two squares a brand-new game stands its role blocks on.

        The START square is the LEVEL's, not the layout's: an endless save opens
        its marble from the CENTRE of its 5x5 starting patch (user request: "make
        the start block start in the center of this square") and an adventure
        level fixes it in a part of its own map that changes from level to level
        (user request: "In adventure, make the start block be fixed in a
        different part of the level map for each level"; see
        _level_start_cell). The FINISH takes the free square FARTHEST from the
        Start, so a new save opens on a course with two ends: the level is laid
        out before this runs (see _reset_board_to_start), so what is free is the
        level's own region minus its props, enemies, structures and whatever else
        already stands on it.

        "Free" is the rule the layout itself uses (see _first_free_cell): no
        block stood there and no ITEM lives there, whether the item is the
        player's or one of the level's own structures.
        """
        claimed = set(self.grid)
        for item in list(self.owned_items()) + list(getattr(self.shop, "items", ())):
            cell = self.item_cell(item)
            if cell is not None:
                claimed.add(cell)
        free = [cell for cell in self.unlocked_cells if cell not in claimed]
        start = None
        if self.is_endless():
            centre = (GRID_WIDTH // 2, GRID_HEIGHT // 2)
            if centre in self.unlocked_cells and centre not in claimed:
                start = centre
        else:
            start = self._level_start_cell(self.current_level(), claimed)
        if start is None:
            if not free:
                return None, None
            start = min(free, key=lambda cell: (cell[1], cell[0]))
        rest = [cell for cell in free if cell != start]
        # The FINISH takes the free square FARTHEST from the Start, so the run is
        # a course between two ends wherever the level fixed the Start (a Start
        # in a corner would otherwise put the Finish right beside it).
        finish = (max(rest, key=lambda cell: (abs(cell[0] - start[0])
                                              + abs(cell[1] - start[1]),
                                              cell[1], cell[0]))
                  if rest else None)
        return start, finish

    def _level_start_cell(self, level, claimed=None):
        """Where a level fixes its START block: its own part of the map.

        User request: "In adventure, make the start block be fixed in a
        different part of the level map for each level." The level names an
        ANCHOR (see components.Level.start_offset and Level._start_anchor) — a
        corner, an edge or the
        middle of its own footprint — and the block stands on the nearest square
        of the level's own map to it that nothing else claims, so a save reopens
        a level with its Start exactly where the level puts it and level N+1
        begins somewhere else in its map.

        ``claimed`` is the squares something already stands on (see
        _role_block_cells); a square the level uses for its props, its cast or
        its structures is never good enough for the Start, and neither is a
        locked one.
        """
        cells = sorted(getattr(level, "cells", ()), key=lambda c: (c[1], c[0]))
        if not cells:
            return None
        claimed = set(claimed or ())
        for block in self.board_blocks():
            if (getattr(block, "is_level_prop", False)
                    or self.is_level_enemy(block)):
                claimed.add((block.x, block.y))
        for item in getattr(self.shop, "items", ()):
            if getattr(item, "is_level_structure", False):
                cell = self.item_cell(item)
                if cell is not None:
                    claimed.add(cell)
        target = level._start_anchor()
        nearest = sorted(
            cells,
            key=lambda c: (abs(c[0] - target[0]) + abs(c[1] - target[1]),
                           c[1], c[0]))
        for dx, dy in nearest:
            cell = self._level_cell(dx, dy)
            if cell in self.unlocked_cells and cell not in claimed:
                return cell
        return None

    def _fix_start_block(self, level):
        """Move the START block to the part of the map this level fixes it in.

        User request: "In adventure, make the start block be fixed in a
        different part of the level map for each level." Called as a NEW level is
        laid out (see _begin_level), so advancing to the next level begins the
        run somewhere else: the block is taken up off its old square and put down
        on the level's own anchor square (see _level_start_cell). A level that is
        only being re-laid (a load, an R) keeps the square it is on, and
        endless never moves it — its board is conserved.

        Returns True when the block really moved.
        """
        item = self._role_block_item(Scorer.START)
        if item is None:
            return False
        if getattr(item, "placed_cell", None) is None:
            # A Start block the player has NOT stood (a bare test game, or one
            # they took up) is the player's to place: the level only decides
            # where a STANDING one is fixed, never that one must stand.
            return False
        cell = self._level_start_cell(level)
        if cell is None:
            return False
        if getattr(item, "placed_cell", None) == cell:
            return False
        # Laying a level out is not news the player asked for, and the build
        # door below announces itself ("Selected ..."): the message the game was
        # showing is put back when the block has moved.
        message = self.shop_message
        old_cell = getattr(item, "placed_cell", None)
        if old_cell is not None and isinstance(self.grid.get(old_cell), Block):
            self._unplace_block(self.grid[old_cell])
            self.grid.pop(old_cell, None)
        self.set_item_cell(item, cell)
        self._equip_block(item)
        self._place_block_at(*cell)
        self._clear_toolbox_selection()
        self.shop_message = message
        return True

    def height_reference_row(self):
        """The row a block's HEIGHT is measured FROM: the lowest START block.

        User request: "If a block is located 'n' units above the start block,
        where n can be negative, multiply all of its magnitudes ... by (1 + n/
        HEIGHT_MAGNITUDE_MULTIPLIER)". The START block is the run's opening
        point, and it is IMMOBILE, so its row is a fixed yardstick for the board
        (a spare Start block is measured the same way — the LOWEST one, the row a
        run is actually released from, matching Game._summit_reference_row).

        None when the board holds no START block at all: with nothing to measure
        from there is no height rule, and every block pays exactly what its parts
        say (a board the player has taken the Start off is being rebuilt, not
        measured).
        """
        rows = [block.y for block in self.board_blocks()
                if getattr(block, "scorer", None) == Scorer.START]
        return max(rows) if rows else None

    def height_factor(self, block):
        """The multiplier a block's magnitudes take from its HEIGHT.

        User request: "If a block is located 'n' units above the start block,
        where n can be negative, multiply all of its magnitudes ... by (1 + n/
        HEIGHT_MAGNITUDE_MULTIPLIER), where HEIGHT_MAGNITUDE_MULTIPLIER starts at
        0.04 at the beginning of the game" — read as a per-row RATE (0.04 is 4%
        a row), which is what the constant's name says it is. Rows grow
        DOWNWARD on screen, so "above" is a smaller y: ``n`` is the reference row
        minus the block's own, positive above the Start and negative below. The
        factor is floored at MIN_HEIGHT_FACTOR, so a block far below the Start is
        weak rather than negative.

        The RATE itself is raised by the Joker whole card while it stands on the
        board (user request: "make the 'joker' card ... increase the buff per row
        above the start block that blocks get (which starts at 0.04) by 0.02").
        """
        reference = self.height_reference_row()
        if reference is None:
            return 1.0
        rate = float(getattr(self, "height_magnitude_multiplier",
                             HEIGHT_MAGNITUDE_MULTIPLIER) or 0.0)
        # The JOKER whole card raises that rate for every block on the board
        # (user request: "make the 'joker' card have the 'legendary' rarity and
        # make it increase the buff per row above the start block that blocks get
        # (which starts at 0.04) by 0.02"): one Joker makes the rate
        # 0.04 + 0.02 = 0.06, so a block one row above the Start pays x1.06
        # instead of x1.04. It is read off the cards standing on the board, so
        # selling or cutting the card takes the bonus back (see _card_live).
        rate += float(self.card_magnitude(Card.JOKER, "bonus") or 0.0)
        n = reference - int(getattr(block, "y", 0))
        return max(MIN_HEIGHT_FACTOR, 1.0 + n * rate)

    def height_factor_for(self, item):
        """The height factor of the block an ITEM's magnitudes are paid at.

        A modifier's magnitude rides on the ITEM the player owns (see Modifier),
        and an item built into a block remembers the square its block stands on
        (BlockItem.placed_cell): a graft on a block high on the board is worth
        more like everything else that block has. An item standing for no BLOCK —
        a card, a tool, a block still waiting in the deck — pays at 1.0, even
        though the item itself lies on a board square of its own.
        """
        if isinstance(item, Block):
            return self.height_factor(item)
        cell = getattr(item, "placed_cell", None)
        block = self.grid.get(cell) if cell is not None else None
        if isinstance(block, Block):
            return self.height_factor(block)
        return 1.0

    def _refresh_height_factors(self):
        """Re-derive every block's height factor (see height_factor).

        Called wherever the START block's row can change, a block arrives on a
        new square, or a card that moves the rate comes or goes (the Joker whole
        card, see height_factor): a new level (its Start moves), a run start (the
        layout is settled), a placement, a load, a deal and a card's sale. The
        factor is derived, never saved — it is a reading of the board, and a save
        that carried it could disagree with the board it is loaded onto.
        """
        for block in self.board_blocks():
            block.height_factor = self.height_factor(block)

    def _stand_role_blocks(self):
        """Stand the START and FINISH blocks on a brand-new game's board.

        User report: "when I first create a new save and try to press t to start
        a roll, nothing happens." A run releases its marble from a START block
        and ends at a FINISH one (see reset_run / _handle_block_contacts), and
        the role blocks are never DRAWN — the hand is min(hand_size, deck) items
        "beside them" (see draw_deck_hand) — so they belong on the board from the
        first frame. They used to arrive as two BlockItems lying on adjacent
        squares, waiting to be built: until the player worked out that a marble
        needs a Start block, T did nothing at all, and reset_run's refusal said
        nothing either.

        A brand-new game only. A LOAD restores the board the save holds (see
        _load_save_data), so a player who took a Start block up on purpose does
        not find one standing there again — and the two ends are seated at
        opposite corners of the level rather than side by side, so the opening
        run is a course rather than a step.
        """
        start_cell, finish_cell = self._role_block_cells()
        for scorer, cell in ((Scorer.START, start_cell),
                             (Scorer.FINISH, finish_cell)):
            item = self._role_block_item(scorer)
            if item is None or cell is None:
                continue
            self.set_item_cell(item, cell)
        self.ensure_board_cells()
        for scorer in (Scorer.START, Scorer.FINISH):
            item = self._role_block_item(scorer)
            if item is None:
                continue
            cell = self.item_cell(item)
            if cell is None or cell in self.grid or self.is_cell_locked(*cell):
                continue
            self._equip_block(item)
            self._place_block_at(*cell)
        self._clear_toolbox_selection()
        # A brand-new game says nothing: the "Selected Start Block" line the
        # placement left behind is not news the player asked for.
        self.shop_message = ""


    def board_locked(self):
        """True while any board square is still locked (not yet unlocked).

        The board is infinite, so this asks whether the player has unlocked a
        whole window's worth of it — which is what decides whether the board is
        drawn with a locked region around the playable one at all.
        """
        return len(self.unlocked_cells) < GRID_WIDTH * GRID_HEIGHT

    # ---- The board's window: the camera, and screen <-> square conversions ----

    def board_viewport(self):
        """The screen rect the board is drawn in: the whole window.

        The bar's furniture floats OVER the board rather than reserving a strip
        for itself (user request: "Make each part of the top bar an overlay over
        the board instead of a separate section"), so every pixel is board — and
        the panels are what sits on top of it (see hud_panel_at).
        """
        return pygame.Rect(MARBLE_BOX_COORDS)

    def hud_panel_at(self, pos):
        """The rect of the bar's floating panel (or the marble column) at ``pos``.

        The bar is drawn OVER the board (user request: "Make each part of the top
        bar an overlay over the board instead of a separate section, so each part
        of the top bar should have a gap between it and the edge of the screen"),
        so the board underneath a panel is not the player's to click: a press on a
        panel belongs to the panel's own widgets (a button, the trial box) and to
        nothing else. The marble column is a panel of its own even though it is
        not part of the bar.

        Returns the panel's rect, or None when the position is over the board.
        """
        if pygame.Rect(MARBLE_COLUMN_RECT).collidepoint(pos):
            return pygame.Rect(MARBLE_COLUMN_RECT)
        for panel in (TOP_BAR_LEFT_RECT, SCORE_PANEL_RECT, TOP_BAR_RIGHT_RECT):
            if panel.collidepoint(pos):
                return pygame.Rect(panel)
        return None

    def cell_to_screen(self, gx, gy):
        """The screen position of the top-left corner of board square (gx, gy).

        The board is infinitely large and the camera decides which part of it the
        window shows: dragging the board (see pan_board) moves the camera,
        zooming (see zoom_by) scales it, and every square it brings into view is
        drawn from here.

        Inside the board's own render pass this is the view position the board
        is drawn at — one world pixel per board pixel, which the pass's canvas
        multiplies by the zoom to reach the window (see world_pass).

        The camera read here is ``view_camera`` (the pan plus this frame's mouse
        parallax), NOT the pan itself: the world slides a few pixels with the
        pointer, and every square maps through that same slide, so the square
        the pointer is over is still the square the pointer is over.
        """
        cam = self.view_camera()
        if self.zoom == 1.0:
            # The unzoomed window: whole pixels, exactly as before there was a
            # zoom at all (a pixel position the tests and the mouse read back).
            return (MARBLE_BOX_COORDS[0] + gx * GRID_SIZE - cam[0],
                    MARBLE_BOX_COORDS[1] + gy * GRID_SIZE - cam[1])
        return (
            round(MARBLE_BOX_COORDS[0]
                      + (gx * GRID_SIZE - cam[0]) * self.zoom),
            round(MARBLE_BOX_COORDS[1]
                      + (gy * GRID_SIZE - cam[1]) * self.zoom))

    def screen_to_cell(self, pos):
        """The board square under a screen position — any square, near or far."""
        cam = self.view_camera()
        gx = int(((pos[0] - MARBLE_BOX_COORDS[0]) / self.zoom
                  + cam[0]) // GRID_SIZE)
        gy = int(((pos[1] - MARBLE_BOX_COORDS[1]) / self.zoom
                  + cam[1]) // GRID_SIZE)
        return (gx, gy)

    # ---- Mouse parallax -----------------------------------------------------
    # The frame's layers shift by different amounts as the pointer moves about
    # the window: the world the most, the bar and the marble column a little,
    # and the front layers (an open pack, the shop counter, the info box, the
    # deck, the game-over screen) not at all (see ui._draw_hud).

    def parallax_target(self):
        """The parallax the POINTER asks for this frame, in world pixels.

        User request: "add a parallax effect that moves every element on the
        screen when the player's mouse is in different positions, as if the
        background, board, and its items are in the far back of the screen, with
        the top bar and marble area hovers over the background (meaning that
        they move less than the background as the player moves their mouse)."

        The pointer's offset from the middle of the window as a fraction of half
        the window (clamped to -1..1), times PARALLAX_WORLD_PIXELS: the pointer
        in a corner asks for the whole throw, the pointer in the middle asks for
        none, and the world slides the way the pointer is (the board is pushed a
        little, rather than the view turning away from it).

        Only a pointer that is actually IN the focused window asks for anything:
        with the window unfocused, or the pointer outside it, the frame rests at
        (0, 0), so a game nobody is pointing at (a test's, a screenshot's, the
        headless driver's) draws exactly as it always did.
        """
        pos = pygame.mouse.get_pos()
        if not pygame.mouse.get_focused():
            return (0.0, 0.0)
        if not (0 <= pos[0] < SCREEN_WIDTH and 0 <= pos[1] < SCREEN_HEIGHT):
            return (0.0, 0.0)
        half_w = max(1.0, SCREEN_WIDTH / 2.0)
        half_h = max(1.0, SCREEN_HEIGHT / 2.0)
        nx = max(-1.0, min(1.0, (pos[0] - half_w) / half_w))
        ny = max(-1.0, min(1.0, (pos[1] - half_h) / half_h))
        return (nx * PARALLAX_WORLD_PIXELS, ny * PARALLAX_WORLD_PIXELS)

    def view_camera(self):
        """The camera the frame is DRAWN with: the pan, plus the parallax.

        Everything the board holds is drawn through this — the background's
        scroll, the board's squares (via cell_to_screen), the blocks, the
        shadows, the marbles and the particles — so the whole world moves
        together, by whole pixels (a rounded camera keeps every rect, every
        collision shape's art and every pixel probe where the tests expect
        them). ``self.camera`` is still the PANNING state and is what a save
        carries; the parallax is derived from the pointer and never saved.
        """
        par = getattr(self, "parallax", (0.0, 0.0))
        return (round(self.camera[0] - par[0]),
                round(self.camera[1] - par[1]))

    def hud_parallax(self):
        """How far the bar and the marble column shift this frame, in pixels.

        A fraction of the world's throw (PARALLAX_HUD_PIXELS against
        PARALLAX_WORLD_PIXELS), so the HUD reads as hovering over the board:
        drawn in a layer of its own and blitted a pixel or two off centre (see
        ui._draw_hud). Zero when the pointer is in the middle of the window, so
        a game that has not ticked a frame draws exactly as it always did.
        """
        par = getattr(self, "parallax", (0.0, 0.0))
        if not PARALLAX_WORLD_PIXELS:
            return (0, 0)
        factor = PARALLAX_HUD_PIXELS / PARALLAX_WORLD_PIXELS
        return (round(par[0] * factor), round(par[1] * factor))

    def visible_cells(self, margin=0):
        """Every UNLOCKED board square the window shows right now, in reading order.

        Only the squares the player has opened ever hold anything: every other
        square is the locked void. The zoom has no limit, so a zoomed-out window
        can span a million squares and enumerating the rectangle would be
        impossible — the list is taken from the unlocked region instead (a few
        dozen squares, however far out the view is).

        ``margin`` widens the window by that many squares on every side, for the
        drawing that reaches past the window's edge (the grid's edge lines, the
        shadows a square just out of view casts onto one in it).
        """
        view = self.render_rect()
        if margin:
            view = view.inflate(2 * margin * GRID_SIZE, 2 * margin * GRID_SIZE)
        gx0, gy0 = self.screen_to_cell(view.topleft)
        gx1, gy1 = self.screen_to_cell((view.right - 1, view.bottom - 1))
        return sorted((gx, gy) for gx, gy in self.unlocked_cells
                      if gx0 <= gx <= gx1 and gy0 <= gy <= gy1)

    def pan_board(self, dx, dy):
        """Drag the board by a screen delta: it moves WITH the cursor.

        Only the WINDOW moves: the board's squares keep their own coordinates, so
        an item stays on square (3, 4) however far the player drags the view
        (user request: "if the player clicks down on something that is not an
        item, and drags, the board moves with the cursor"). The board is grabbed,
        not scrolled: dragging right pulls the board right with the cursor, which
        means the camera moves the other way (user request: "reverse the direction
        that the board moves").

        The delta is in SCREEN pixels and the camera is in world pixels, so a
        zoomed-in board (where one screen pixel is less than one world pixel) is
        dragged that much faster in world terms — the square under the cursor
        stays under it at any zoom.
        """
        zoom = self.zoom
        self.camera = (round(self.camera[0] - dx / zoom),
                       round(self.camera[1] - dy / zoom))

    def reset_camera(self):
        """Put the window back where a fresh game starts: square (0, 0) at its corner."""
        self.camera = (0, 0)
        self.zoom = ZOOM_DEFAULT

    # ---- Zoom: how much of the board the window shows ------------------------

    def zoom_by(self, steps, anchor=None):
        """Zoom the board IN (positive steps) or OUT, one ZOOM_STEP each.

        User request: "allow the player to zoom in and out of the board", "make
        zoom continuous instead of discrete" and "remove the zoom in/out limits
        (infinite zoom in or out)": there is no ladder of zoom levels to snap to
        and NO end to stop at — the wheel MULTIPLIES the zoom by ``ZOOM_STEP`` a
        notch (so a notch is the same size of change at any zoom) for as far as
        the player keeps scrolling. The board is drawn at the zoom it lands on,
        so any zoom is a zoom it can be shown at (see ui._draw_world).

        Only a value that is no longer a usable number at all (a float overflow)
        is refused: the zoom then stays where it was. Returns the zoom it
        settled on.
        """
        factor = ZOOM_STEP ** int(steps)
        zoom = self.zoom * factor
        if not math.isfinite(zoom):
            return self.zoom
        self.set_zoom(zoom, anchor)
        return self.zoom

    def set_zoom(self, zoom, anchor=None):
        """Zoom the board to ``zoom`` screen pixels per world pixel, around ANCHOR.

        The world point under ``anchor`` (a screen position; the window's centre
        by default) stays under it, so the board zooms about the cursor instead
        of sliding away from it. There is no zoom limit: any positive zoom is
        kept (``ZOOM_FLOOR`` / ``ZOOM_CEIL`` are only the numerical safety net
        against a zoom that is not a positive number at all). The value is kept
        to six significant figures: the view is a number the save carries (see
        remember_home_view), so it must not drift by the last bit of a float
        every notch of the wheel.
        """
        zoom = float(zoom)
        if not math.isfinite(zoom) or zoom <= 0.0:
            return
        zoom = float(f"{max(ZOOM_FLOOR, min(ZOOM_CEIL, zoom)):.6g}")
        if anchor is None:
            anchor = (MARBLE_BOX_COORDS[0] + SCREEN_WIDTH / 2,
                      MARBLE_BOX_COORDS[1] + SCREEN_HEIGHT / 2)
        # The world pixel under the anchor now...
        world_x = self.camera[0] + ((anchor[0] - MARBLE_BOX_COORDS[0])
                                    / self.zoom)
        world_y = self.camera[1] + ((anchor[1] - MARBLE_BOX_COORDS[1])
                                    / self.zoom)
        self.zoom = zoom
        # ...and where the camera has to stand for it to still be under it.
        self.camera = (round(world_x - (anchor[0] - MARBLE_BOX_COORDS[0]) / zoom),
                       round(world_y - (anchor[1] - MARBLE_BOX_COORDS[1]) / zoom))

    def render_size(self):
        """The board's own (world-pixel) size across the window at this zoom.

        One window pixel shows 1/zoom world pixels, so a zoomed-out window
        spans more of the board than it holds squares and a zoomed-in one less:
        this is the world-pixel extent of the view (see render_rect), which is
        what the board's drawing measures the view by. At zoom 1 it is the
        window itself. The board is drawn straight onto the window at whatever
        zoom this is (see ui._draw_world) — nothing is rendered at another size
        and resized.
        """
        size = getattr(self, "_render_size", None)
        if size is not None:
            return size
        return (max(1, round(SCREEN_WIDTH / self.zoom)),
                max(1, round(SCREEN_HEIGHT / self.zoom)))

    def render_rect(self):
        """The board's world-pixel rect of the view (see render_size)."""
        width, height = self.render_size()
        return pygame.Rect(MARBLE_BOX_COORDS[0], MARBLE_BOX_COORDS[1],
                           width, height)

    @contextlib.contextmanager
    def world_pass(self, surface):
        """Draw the board through ``surface`` at one world pixel per world pixel.

        The board's drawing code places everything in WORLD pixels, so for the
        length of the pass the game's screen is ``surface`` (a ui.ScaledCanvas
        over the window, see ui._draw_world) and the zoom is 1.0: every offset
        the drawing works in is a world pixel, and the canvas multiplies it to
        the window's pixels as it draws. ``render_size`` is the real zoom's
        view, so the drawing covers the whole window at any zoom.
        """
        display = self.screen
        zoom = self.zoom
        previous = getattr(self, "_render_size", None)
        self._render_size = (max(1, round(SCREEN_WIDTH / zoom)),
                             max(1, round(SCREEN_HEIGHT / zoom)))
        self.screen = surface
        self.zoom = 1.0
        try:
            yield
        finally:
            self.zoom = zoom
            self.screen = display
            self._render_size = previous

    def remember_home_view(self):
        """Remember the view the save is being CREATED with (see go_home)."""
        self.home_camera = tuple(self.camera)
        self.home_zoom = float(self.zoom)

    def go_home(self):
        """Put the board's view back where the save began — HOME's click.

        User request: "add a home button below the board square button that sets
        the position and zoom to what it was when the save was created."
        """
        self.home_camera = tuple(getattr(self, "home_camera", (0, 0)))
        self.home_zoom = float(getattr(self, "home_zoom", ZOOM_DEFAULT))
        self.camera = self.home_camera
        self.zoom = self.home_zoom

    def at_home(self):
        """True when the board's view IS the one the save was created with."""
        home = tuple(getattr(self, "home_camera", (0, 0)))
        return (tuple(self.camera) == home
                and self.zoom == float(getattr(self, "home_zoom", ZOOM_DEFAULT)))

    def is_cell_locked(self, x, y):
        """True when the given board square is not yet unlocked."""
        return (x, y) not in self.unlocked_cells

    def _marble_adrift(self, marble):
        """True when the marble has left the unlocked board for the VOID.

        The void is every locked square — the board outside the region the
        player has opened (see _board_wall_blocks). A marble is only ever out
        there on purpose (the Phase effect carries it through the frontier
        wall — see board_pixel_bounds) or by squeezing through a seam, and there
        is nothing out there for it to meet: no block, no wall, no floor. So it
        is not clamped any more (user report: "When the marble has the phase
        effect and is falling through locked board squares, it stops at a
        certain point, even though it isn't colliding with anything. It
        shouldn't do this") — it keeps falling until the player presses R, which
        is the only thing that brings a roll back (see reset_roll).

        "Out there" is the SQUARE THE MARBLE'S CENTRE IS IN: a marble still on
        the board that merely touches the frontier wall stands in an unlocked
        square, and the frame it crosses into the wall is the first frame it is
        adrift — which is a long way from the clamp it used to stop at.
        """
        x = int((marble.position[0] - MARBLE_BOX_COORDS[0]) // GRID_SIZE)
        y = int((marble.position[1] - MARBLE_BOX_COORDS[1]) // GRID_SIZE)
        return self.is_cell_locked(x, y)

    def _unlock_cell(self, x, y):
        """Unlock one board square; returns True if it had been locked.

        A square is the inventory's room as well as the marble's playfield: an
        item waiting in the stash takes the new square at once (see
        ensure_board_cells), so unlocking is how the player makes space for what
        they own.
        """
        if (x, y) in self.unlocked_cells:
            return False
        self.unlocked_cells.add((x, y))
        # A square the all-finishes trial turned into a finish block is the
        # board's WALL, not the player's goal: buying it opens floor, so the
        # block goes with the wall it stood in (see _place_trial_finishes).
        self._clear_trial_finish((x, y))
        self._board_walls_dirty = True
        self.ensure_board_cells()
        return True

    def _locked_adjacent_cells(self):
        """Every locked board square that shares an edge with an unlocked one.

        The frontier the player can expand the board into next: only squares
        touching (up/down/left/right of) an already-unlocked square are
        reachable, matching how Board Units unlock a clicked locked square.
        """
        candidates = []
        for x in range(GRID_WIDTH):
            for y in range(GRID_HEIGHT):
                if (x, y) in self.unlocked_cells:
                    continue
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    if (x + dx, y + dy) in self.unlocked_cells:
                        candidates.append((x, y))
                        break
        return candidates

    def _grant_locked_units(self, count, announce=True):
        """Unlock up to ``count`` random locked squares next to an unlocked one.

        Only the items that state they unlock squares still use this: a Bomb's
        blast, a Dynamite's 10 squares and Expansion's upgrade (see
        _grant_board_units for what the other expansion items hand over now).
        Returns how many squares were actually unlocked (0 when the board is
        already fully unlocked or ``count`` is 0).

        The squares are picked off the frontier (see _locked_adjacent_cells) one
        at a time, so what the caller gets is always ``count`` squares the board
        really gained — but only against the board as it stands HERE. A Bomb
        blast that runs afterwards would cover squares this grant already added,
        which is why _continue_run detonates the bombs first.

        ``announce`` is cleared by _continue_run, which grants every source of
        expansion for the finished run together and reports them in one message
        (see _announce_board_expansion); the sound plays either way.
        """
        if count <= 0:
            return 0
        candidates = self._locked_adjacent_cells()
        random.shuffle(candidates)
        granted = 0
        for x, y in candidates[:count]:
            if self._unlock_cell(x, y):
                granted += 1
        if granted:
            if announce:
                plural = "s" if granted != 1 else ""
                self._set_shop_message(
                    f"Board expanded ({granted} square{plural} unlocked)")
            sounds.play_coin()
        return granted

    def _grant_board_units(self, count, announce=True):
        """Hand over Board Units: what the board-expanding items reward now.

        User request: "make all items that unlock random board squares give
        board squares instead, unless otherwise stated." A Board Unit is what
        the BOARD UNIT button sells (see _buy_board_unit): one unit opens one
        locked square the PLAYER picks (see InputMixin.handle_events), so an
        item that used to pick squares for them hands the choice over instead.
        The items that state otherwise — a Bomb's radius, Dynamite's blast,
        Expansion's upgrade — still unlock squares themselves (see
        _grant_locked_units). Returns how many units were handed over.
        """
        count = int(count)
        if count <= 0:
            return 0
        self.board_units += count
        if announce:
            plural = "" if count == 1 else "s"
            self._set_shop_message(
                f"{count} Board Unit{plural} in hand — click a locked square "
                f"to open it ({self.board_units} left)")
            sounds.play_coin()
        return count

    def _blast_bomb(self, x, y, radius=None):
        """One Bomb goes off at (x, y): unlock its blast radius, then destroy it.

        The blast and the bomb's own destruction are the same wherever a bomb
        fires from, so both doors share this: the BOMB SCORER, which goes off the
        instant the marble touches it (see _apply_block_score_effect), and the
        run's end, which fires the cells a BOMB CARD primed (see _detonate_bombs).
        The blast radius is the bomb's MAGNITUDE (Scorer.blast_radius), in
        Chebyshev cells — diagonals count — and the board is infinite, so a blast
        opens every cell within that radius wherever it is. Returns how many
        board units were newly unlocked.
        """
        bomb = self.grid.get((x, y))
        if radius is None and getattr(bomb, "scorer", None) == Scorer.BOMB:
            radius = getattr(bomb, "scorer_amount", None)
        reach = Scorer.blast_radius(radius)
        unlocked = 0
        for dx in range(-reach, reach + 1):
            for dy in range(-reach, reach + 1):
                if self._unlock_cell(x + dx, y + dy):
                    unlocked += 1
        # A bomb destroys itself, and the item it was built from with it (see
        # _release_block_item): a block whose item stayed behind could be
        # fielded a second time. The LEVEL's enemies are not the blast's
        # business — a bomb card can prime the cell of any block it collides
        # with, and an enemy is not the player's to destroy (user request:
        # "they cannot be destroyed by cards that can destroy the player's own
        # items").
        if bomb is not None and not getattr(bomb, "is_enemy", False):
            self.grid.pop((x, y), None)
            self._forget_item(bomb)
            self._release_block_item(bomb)
            # The bomb goes up in shards as it goes (see juice.burst), drawn
            # under the marble so the bang never hides where it is going.
            self._emit_fx("destroy", bomb.rect.centerx, bomb.rect.centery)
        # A bomb going off kicks the screen (user request: "add screen shake
        # when a bomb goes off"): a bang on top of whatever the fire is doing.
        self._shake_burst()
        return unlocked

    def _detonate_bombs(self, announce=True):
        """Detonate the Bomb cells primed for the run's end (the BOMB CARD).

        A BOMB SCORER no longer waits for this door: it goes off the moment the
        marble touches it (user request: "make the 'bomb' scorer detonate
        immediately when the marble touches it" — see
        _apply_block_score_effect). What is left here is the cell a BOMB CARD
        primes on the block it fires from, which still blasts when the run
        finishes. Returns how many board units were newly unlocked.

        ``announce`` is cleared by _continue_run, which reports the finished
        run's whole expansion — bomb blasts and drill/Conquistador grants — in
        one message (see _announce_board_expansion).
        """
        if not self.bomb_cells:
            return 0
        cells = list(self.bomb_cells)
        radii = getattr(self, "bomb_radii", None) or {}
        blast_radii = {cell: radii.get(cell) for cell in cells}
        self.bomb_cells.clear()
        if hasattr(self, "bomb_radii"):
            self.bomb_radii.clear()
        unlocked = 0
        for cell in cells:
            x, y = cell
            unlocked += self._blast_bomb(x, y, radius=blast_radii[cell])
        if unlocked:
            if announce:
                plural = "s" if unlocked != 1 else ""
                self._set_shop_message(
                    f"Bombs detonated: {unlocked} unit{plural} unlocked")
            sounds.play_coin()
        return unlocked

    def _announce_board_expansion(self, blasted, drilled, conquered):
        """Report what the finished run's board expansion gave, and from where.

        The three sources are Bombs (each primed bomb's own blast radius, which
        still opens squares itself), the Drill scorer and the
        Conquistador card (which hand over Board Units — user request: "make all
        items that unlock random board squares give board squares instead"). They
        are granted as one step and reported as one message naming each that
        contributed, because each grant used to announce itself on its own — and
        with a bomb in the run the blast always went last, so its message
        replaced the drill's and a player whose drill had just expanded the board
        was told only about the bomb.
        """
        squares = blasted
        units = drilled + conquered
        if not squares and not units:
            return
        sources = []
        if blasted:
            sources.append(f"{blasted} from the bomb blast")
        if drilled:
            sources.append(f"{drilled} from the drill")
        if conquered:
            sources.append(f"{conquered} from Conquistador")
        detail = f" ({', '.join(sources)})" if sources else ""
        parts = []
        if squares:
            parts.append(f"{squares} square{'' if squares == 1 else 's'}")
        if units:
            parts.append(f"{units} Board Unit{'' if units == 1 else 's'}")
        self._set_shop_message(
            f"Board expanded by {' and '.join(parts)}{detail}")

    # The Board Unit used to be a tile in the shop panel, then an offer lying on
    # the board; it is a BUTTON in the top bar now (user request: "make board
    # slots a button in the top bar instead of a shop item"), drawn and clicked
    # as ui.BOARD_UNIT_BUTTON_RECT / InputMixin.handle_events.

    def _board_wall_blocks(self):
        """The solid wall Blocks covering the locked squares (cached).

        The board is infinitely large, so "every locked square" is infinite and
        cannot be walled: only the squares on the FRONTIER — the locked squares
        that share an edge with an unlocked one — need a wall, because a marble
        can only reach a locked square through the frontier. That ring closes
        around the unlocked region however it is shaped (an island of unlocked
        squares is walled on every side), so the marble still cannot leave.

        The walls are never added to the grid: the physics engine collides the
        marbles against them so the marble stays inside the unlocked region,
        but they are filtered out of all scoring/contact handling (see
        update/_handle_block_contacts). The cache is rebuilt only when the
        unlocked set changes.
        """
        if self._board_walls_dirty:
            origin = (MARBLE_BOX_COORDS[0], MARBLE_BOX_COORDS[1])
            walls = []
            for x, y in self._locked_adjacent_cells():
                # A square a trial FINISH BLOCK stands on is already solid (the
                # block itself is what the marble meets), so it gets no wall —
                # otherwise the marble would bounce off the invisible wall one
                # frame before the finish it can see (see _place_trial_finishes).
                if self._trial_finish_at((x, y)) is not None:
                    continue
                wall = Block(x, y, shape=Shape.RECT, effect=Effect.NONE,
                             scorer=Scorer.NONE, scorer_amount=0,
                             origin=origin)
                wall.is_board_wall = True
                walls.append(wall)
            self._board_walls = walls
            self._board_walls_dirty = False
        return self._board_walls

    def board_pixel_bounds(self, pad=0):
        """The pixel rect the marble may move in: the unlocked region's bounds.

        The board itself is infinite, so the only bound the simulation has is the
        squares the player has opened up — the region the marble is walled into
        (see _board_wall_blocks). An empty board falls back to the window.

        ``pad`` grows the rect by that many squares on every side. The marble is
        clamped to a padded rect, not the exact region, so that one which
        squeezed or phased a little way into a wall is kept near the board while
        it is pushed back out (Intangible and Matrix both pay for the seconds it
        spends inside one). A marble whose centre has made it all the way into a
        locked square is out in the VOID and is not clamped at all — see
        _marble_adrift and Game.update.
        """
        if not self.unlocked_cells:
            return (MARBLE_BOX_COORDS[0] - pad * GRID_SIZE,
                    MARBLE_BOX_COORDS[1] - pad * GRID_SIZE,
                    MARBLE_BOX_COORDS[2] + 2 * pad * GRID_SIZE,
                    MARBLE_BOX_COORDS[3] + 2 * pad * GRID_SIZE)
        xs = [cell[0] for cell in self.unlocked_cells]
        ys = [cell[1] for cell in self.unlocked_cells]
        x0, y0 = min(xs) - pad, min(ys) - pad
        w = max(xs) - min(xs) + 1 + 2 * pad
        h = max(ys) - min(ys) + 1 + 2 * pad
        return (MARBLE_BOX_COORDS[0] + x0 * GRID_SIZE,
                MARBLE_BOX_COORDS[1] + y0 * GRID_SIZE,
                w * GRID_SIZE, h * GRID_SIZE)

    def _simulation_blocks(self):
        """The block list physics collides with this frame.

        The locked squares on the frontier act as solid invisible walls (see
        _board_wall_blocks) so marbles stay inside the unlocked region; there are
        only ever as many of them as the region has edges, so they are always
        included.

        Only BLOCKS are physical: the board also holds every other item the
        player owns (a component, a card, an action — see ensure_board_cells),
        and those stand on their square without ever touching the marble.
        """
        return self.board_blocks() + self._board_wall_blocks()

    def _marble_sim_blocks(self, marble, sim_blocks=None, adrift=None):
        """The blocks ONE marble collides with this frame.

        The board walls are the one exception to _simulation_blocks: they are
        the region's EDGE, and a marble already out in the void (a locked square
        — see _marble_adrift) is let back in through them (user request: "When a
        marble is in a locked board square and touches the border between a
        locked and unlocked board square, allow it through as if there was
        nothing there, like a one-way gate: the marble can go into an unlocked
        board square, but cannot go from an unlocked board square to inside a
        locked board square (unless it has the phase effect)"). The wall is
        dropped for that marble and for that frame only, so the gate points one
        way: the frame its centre lands in an unlocked square the walls are
        solid again and push it back out to the board.

        A marble still on the unlocked side meets the wall as it always has,
        and a phased one passes both the wall and every other block but a
        Finish or an enemy (see PhysicsEngine.update). ``adrift`` is the answer
        its caller already has (_marble_adrift), so the frame does not ask a
        second time.
        """
        if sim_blocks is None:
            sim_blocks = self._simulation_blocks()
        if adrift is None:
            adrift = self._marble_adrift(marble)
        if adrift:
            return [block for block in sim_blocks
                    if not getattr(block, "is_board_wall", False)]
        return sim_blocks

    # -----------------------------------------------------------------------
    # The board as the player's inventory: every owned item stands on a square.
    # -----------------------------------------------------------------------
    def board_area(self):
        """How many squares the board shows at once (the window's size in squares)."""
        return GRID_WIDTH * GRID_HEIGHT

    def owned_items(self):
        """Every item the player owns OUTSIDE the board's blocks.

        The portable items (blocks waiting to be built, component pieces), the
        cards, the actions, the Spirit tokens — and the STRUCTURES, which the
        level lays out for the player and which are the player's own deck items
        while it lasts (see owned_structures). They all stand on board squares
        now, but ownership is still theirs to hold — a card's effect, a
        component's assembly and an action's target all read these lists.

        One item is listed ONCE, however many lists it is in: a structure lives
        in the level's cast (`shop.items`) and a test or a purchase may have put
        the very same object in the toolbox too, and a second reference would
        give it two board squares (see owns_item).
        """
        listed = (list(self.toolbox.every_item()) + list(self.cards)
                  + list(self.actions) + list(self.tokens)
                  + self.owned_structures())
        seen = set()
        unique = []
        for item in listed:
            if id(item) in seen:
                continue
            seen.add(id(item))
            unique.append(item)
        return unique

    def owned_structures(self):
        """The player's STRUCTURES: the level's cast, owned as deck items.

        User request: "make structures also a kind of item that the player owns
        as part of their deck, but with the keywords 'persistent', and
        'temporary': destroyed after moving on to the next level." They stand
        where the level's cast always has (`shop.items`, so the layout, the
        reroll and the save keep dealing them exactly as before) but they count
        as the player's own: they show in the deck overlay, the layout keeps
        their squares, and a tool opens them (see Game._apply_tool).

        Both words on their tile are true of them: PERSISTENT keeps them where
        they stand while a roll re-deals the hand (see
        Game._return_hand_cards_to_deck), and TEMPORARY is what the level
        boundary does to them — they are destroyed when the player moves on, and
        the next level lays out its own cast (see Game._cycle_deck).
        """
        shop = getattr(self, "shop", None)
        if shop is None:
            return []
        return [item for item in shop.items
                if getattr(item, "is_level_structure", False)]

    def _adopt_card(self, item):
        """Take ownership of a card and deal it a square at once.

        Taking an item is what puts it in the hand: without seating it the card
        would sit with no square until something else happened to run the layout,
        which now means "in the deck" rather than "on the board" (see
        Game._on_item_gained). The very same card object is never owned twice (see
        Game.owns_item): a second reference would share the first one's board
        square and its switch. A purchase returns it to the deck instead (see
        Game._to_deck).

        An ERR 404 card is replaced by a random card when obtained (user request:
        "when the [ERR404: CARDNOTFOUND] card is obtained, replace it with a
        random card"), and this returns the card actually owned.
        """
        if item is None:
            return None
        if self.owns_item(item):
            return item
        if (getattr(item, "kind", None) == "card"
                and getattr(item, "value", None) == Card.ERR_404):
            replacement = self._err_404_replacement(item)
            if replacement is None:
                return None
            item = replacement
        self.cards.append(item)
        self.note_item_obtained()
        self._on_item_gained(item)
        # A card that changes a rule the board's own numbers are derived from —
        # the Joker's height bonus (see height_factor) — has to be read again
        # now that it is on the board.
        self._refresh_height_factors()
        return item

    def _card_grant_pool(self, exclude=()):
        """The card values a random grant may deal in this save's mode.

        User request: "add a keyword, 'adventurous': only obtainable in adventure
        mode." An ENDLESS save's random card doors leave the ADVENTUROUS cards
        out (see Card.obtainable), exactly as the shop and pack pools do. ERR 404
        is left out because it is replaced on sight, and a card the area has no
        room for is withheld (see _card_capacity_for).
        """
        endless = self.is_endless()
        return [value for value in rolling.prebuilt_card_pool(endless=endless)
                if value != Card.ERR_404
                and value not in exclude
                and len(self.cards) < self._card_capacity_for(value)]

    def _err_404_replacement(self, item):
        """The random card that replaces an obtained ERR 404 card.

        Drawn by rarity, like a card pack's deal, from the cards the area can
        hold (see _card_capacity_for) and the mode allows (see
        _card_grant_pool). A card that already has a board square hands it to
        its replacement.
        """
        pool = self._card_grant_pool()
        if not pool:
            return None
        value = rolling.rarity_weighted_choice(pool, Card.rarity)
        replacement = make_card_item(value)
        home = self.item_cell(item)
        if home is not None:
            self.set_item_cell(item, None)
            if self.item_at_cell(home) is None:
                self.set_item_cell(replacement, home)
        return replacement

    def _adopt_action(self, item):
        """Take ownership of an action and deal it a square at once.

        Every door that hands an action over comes through here (a reroll
        mechanic's deal, a pack's pick, a shop's purchase), so this is where
        THE ONE DIE hears that a reroll was gained (see
        Game._settle_one_die_gain). A deal hands over several cards at once and
        answers once, so it silences this door while its loop runs.
        """
        if self.owns_item(item):
            return
        self.actions.append(item)
        self.note_item_obtained()
        self._on_item_gained(item)
        if getattr(item, "value", None) == Action.REROLL:
            self._settle_one_die_gain(1)

    def _adopt_pack(self, pack):
        """Take ownership of a PACK: it is a portable item like any other.

        Packs are items now (user request: "make packs a type of item that open
        when the player selects one and presses 's'"): buying one hands over the
        pack itself, and it sits on the board until the player opens it. Nothing
        is opened here — see Game._open_owned_pack.

        Gaining one reveals its TYPE in the collection, whichever door it came
        through — bought, pulled out of a structure, or made by Deep Pockets
        (see Game._discover_pack; the size is not part of the entry).
        """
        if self.owns_item(pack):
            return
        self.toolbox.add(pack)
        self.note_item_obtained()
        # A ball or marble pack is not one of the SHELF's packs (see
        # items.OfferPack): it has no codex entry, so it is not revealed here.
        if isinstance(getattr(pack, "pack_type", None), int):
            self._discover_pack(pack.pack_type)

    def owns_item(self, item):
        """True when this EXACT object is one of the player's items.

        Identity, not value: two copies of a card are different items, and a shelf
        offer is not the player's until it is bought — at which point the offer
        ITSELF becomes the player's item, unlocked where it lay (see
        Game._unlock_offer). One object is never owned twice — a double click on a
        shop offer is one purchase, not two, and no item can wear two board squares
        or two switches (user report: glitches with several copies of the same
        item).
        """
        if item is None:
            return False
        return any(item is owned for owned in self.owned_items())

    def is_enemy_item(self, item):
        """True when an item is one of the LEVEL's enemies.

        An enemy is a block whose scorer is one of Scorer.ENEMY_SCORERS (user
        request: "make enemies a scorer"), so the question is asked of the
        SCORER — which answers for a block standing on the board AND for a loose
        BlockItem that carries one. Every path that sells, destroys or takes an
        item apart asks this first: the level's cast is not the player's to
        destroy for free (user request: "they cannot be destroyed by cards that
        can destroy the player's own items").
        """
        if item is None:
            return False
        if getattr(item, "is_enemy", False):
            return True
        return Scorer.is_enemy(getattr(item, "scorer", None))

    def is_level_enemy(self, block):
        """True when a block is a member of the LEVEL's cast, not the player's.

        Both are enemies — a disassembled one the player rebuilt is theirs (user
        request: "disassembled enemies can only be reassembled for the player to
        be able to win the level") and wears an enemy scorer all the same. What
        tells them apart is the plan entry the level gave it (see
        Enemy.plan_index): a block without one was built by the player, so it is
        handled like their other blocks — it is cycled with the hand, it counts
        as their square when the level lays itself out, and it can be taken up.
        """
        return (getattr(block, "is_enemy", False)
                and getattr(block, "plan_index", None) is not None)

    def item_cell(self, item):
        """The (x, y) square ``item`` stands on, or None when it has none.

        A Block keeps its square in ``x``/``y`` (it always has); every other item
        keeps the board square it lies on in ``board_cell``. An item whose block
        stands on the board answers with THAT square (see BlockItem.placed_cell):
        the item and its block are one existence, so a square the item used to lie
        on never answers for it — otherwise a block moved elsewhere could still be
        picked up (or a second copy built) on the square it was laid out in.

        ``col``/``row`` are NOT the board square: they are the cell the SHOP draws
        the offer in, and a bought offer keeps them (so a component bought from
        the shelf must not appear on the board square its price tag hung over).
        """
        if isinstance(item, Block):
            x, y = getattr(item, "x", None), getattr(item, "y", None)
        else:
            placed = getattr(item, "placed_cell", None)
            x, y = (tuple(placed) if placed else (None, None))
            if not (isinstance(x, int) and isinstance(y, int)):
                x, y = getattr(item, "board_cell", None) or (None, None)
        if not isinstance(x, int) or not isinstance(y, int):
            return None
        # No range check: the board is infinitely large, so any integer square
        # is a real square. Which of them the player can see is the camera's
        # business (see Game.cell_to_screen), not a bound on the board.
        return (x, y)

    def set_item_cell(self, item, cell):
        """Put ``item`` on a board square (or take it off with ``cell=None``)."""
        x, y = (None, None) if cell is None else cell
        if isinstance(item, Block):
            item.x, item.y = x, y
        else:
            item.board_cell = None if x is None else (x, y)

    def _first_free_cell(self, blocked=()):
        """The first unlocked square nothing stands on, or None.

        ``blocked`` adds squares to avoid (the one an item is about to take, and
        any a caller is about to fill). Every item the player owns and every offer
        on the shelf counts as a claim, so an item re-seated here never lands on
        top of another one — which is how a structure moved onto a tool leaves the
        tool on the board instead of dropping it into the deck (user report).

        The square a PLACED block's item came from is a claim as well: the layout
        pass keeps it for that item, so an item seated on it would be moved off
        again at once (see ensure_board_cells). It is the LAST claim to be honoured
        rather than an absolute one, though: a kept spot is not drawn on, so when
        it is the only square left the seat is taken and the spot given up (see
        _free_seat). The rule that an item is never placed where another item
        LIVES is the absolute one, whether that other item is standing there or
        its block is.
        """
        claimed = set(self.grid) | set(blocked)
        for item in self.owned_items():
            cell = self.item_cell(item)
            if cell is not None:
                claimed.add(cell)
            home = self._item_home(item)
            if home is not None:
                claimed.add(home)
        for offer in getattr(self.shop, "items", ()):
            cell = self.item_cell(offer)
            if cell is not None:
                claimed.add(cell)
        return self._free_seat(claimed)

    def _item_home(self, item):
        """The square a PLACED block's item will come back to, or None.

        A block's item stays in the inventory where it was (see
        BlockItem.placed_cell), so its own ``board_cell`` is the spot it returns
        to when the block is taken up (see _restore_item_from_block): the layout
        pass keeps that square free for it. An item that is not standing as a
        block on the board has no such spot — its ``board_cell`` is where it
        lives right now.
        """
        if getattr(item, "placed_cell", None) is None:
            return None
        home = getattr(item, "board_cell", None)
        return None if home is None else tuple(home)

    def _seat_aside(self, item, cell):
        """Move an item off ``cell``, keeping it ON the board, or say why not.

        Two items never take each other's square away by being moved: the one
        standing there is given ``cell`` when it is free (a swap) and the first
        free square otherwise, and only when the board has no room at all is the
        move refused — a tool that vanished into the deck was a bug (user
        report), not a layout.
        """
        target = self.item_cell(item)
        if target is not None and target != cell and self.item_at_cell(target) is None:
            self.set_item_cell(item, target)
            return True
        free = self._first_free_cell(blocked={cell})
        if free is None:
            return False
        self.set_item_cell(item, free)
        return True

    def _layout_origin(self):
        """The square the player's board furniture is CENTRED on: the START block.

        User request: "Make anything, including items, packs, and structures, the
        player gets or draws, be centered around the start block (instead of the
        top row from left to right)." The Start block is where the run is
        released from, so it is the point the player builds around: a new item is
        seated as close to it as the board allows (see _free_board_cell).

        The LOWEST Start block answers, the same one `height_reference_row`
        measures from (a spare Start block is not the one a run comes from), and
        the board's centre square answers when there is no Start block at all —
        a board the player has taken the Start off is being rebuilt, and its
        furniture still needs somewhere to sit.
        """
        starts = [block for block in self.board_blocks()
                  if getattr(block, "scorer", None) == Scorer.START]
        if starts:
            block = max(starts, key=lambda b: (b.y, -b.x))
            return (int(block.x), int(block.y))
        return (GRID_WIDTH // 2, GRID_HEIGHT // 2)

    def _start_block_seat(self, claimed=None, moving=None):
        """The square a spare START block is seated on: beside an existing one.

        User request: "make start blocks that the player obtains be placed either
        to the left or right of an existing start block." A Start block is where
        a run is released from (see _layout_origin), so a second one the player
        buys, wins or builds is not dealt the first free square around the board
        — it stands next to the Start the board already has, one square to its
        LEFT or, when that square cannot take it (locked, a block standing there,
        or already spoken for), one square to its RIGHT.

        The reference is the same Start block the layout centres on (see
        _layout_origin): the LOWEST one, so a run of spare Starts grows along one
        row rather than scattering. ``claimed`` is the squares already spoken for
        (see ensure_board_cells) and ``moving`` is the item being seated, whose
        own square is never counted against it — buying a Start block that is
        offered on the square next to the Start leaves it exactly where it lies.

        None when the board holds no Start block to stand beside, or when both
        neighbours are unusable: the caller then falls back to its usual seating.
        A kept spot (see _item_home) is not drawn on and so looks like an empty
        square; it is taken over, exactly as _free_seat takes one over.
        """
        starts = [block for block in self.board_blocks()
                  if getattr(block, "scorer", None) == Scorer.START]
        if not starts:
            return None
        anchor = max(starts, key=lambda b: (b.y, -b.x))
        x, y = int(anchor.x), int(anchor.y)
        taken = set(claimed or ()) | set(self.grid)
        if moving is not None:
            own = self.item_cell(moving)
            if own is not None:
                taken.discard(tuple(own))
        for cell in ((x - 1, y), (x + 1, y)):
            if cell in taken or self.is_cell_locked(*cell):
                continue
            if self._home_owner(cell, exclude=moving) is not None:
                self._release_home(cell, exclude=moving)
            return cell
        return None

    def _level_planned_cells(self):
        """The squares the CURRENT level's own furniture is planned for.

        An item is seated in rings around the Start block (see _free_board_cell),
        which stands in the middle of the level — exactly where a level puts its
        props, its cast and its structures. Those squares were planned before the
        player had an item to lay out, so the seating keeps off them and the
        level's own furniture lands where it says it will (see
        _claim_level_square for the belt-and-braces check when one is occupied
        anyway).

        The squares are the level's own offsets, read the way every layout pass
        reads them (see _level_cell); a level with nothing planned gives an empty
        set, and so does a board with no level laid out yet.
        """
        level = self.current_level()
        cells = set()
        for rows in (getattr(level, "props", ()),
                     getattr(level, "enemy_spawns", ()),
                     getattr(level, "structure_spawns", ())):
            for entry in rows:
                if len(entry) >= 3:
                    cells.add(self._level_cell(entry[1], entry[2]))
        return cells

    def _free_board_cell(self, claimed):
        """The first UNLOCKED square nothing stands on, nearest the START block.

        Items only ever lie on unlocked squares (user request: "make sure all
        items are always in an unlocked square"): a locked square is outside the
        region the player has opened up, so an item there would be out of reach —
        the player cannot click, move or assemble it, and once the board is
        unlocked it would be buried under the marble's playfield.

        The board is infinitely large, so the squares to try are the ones the
        player has UNLOCKED, not a rectangle of the window. They are read in
        RINGS around the Start block (user request: "Make anything ... the player
        gets or draws, be centered around the start block (instead of the top row
        from left to right)"), so a hand dealt onto the board gathers around the
        point the run is released from instead of filling the top row of the
        level: the nearest square wins, and inside one ring the reading order
        (down, then rightwards across the ring) keeps the layout stable and easy
        to find. ``claimed`` is the set of squares already spoken for.

        A ring is measured as the CHEBYSHEV distance (the larger of the two axis
        offsets), so the squares it gathers are a solid square block around the
        Start rather than a diamond that leaves gaps between the arms. The
        level's own planned squares are skipped while anything else is free (see
        _level_planned_cells) — and taken only when they are all that is left, so
        the seating can never refuse a board it visibly has.
        """
        ox, oy = self._layout_origin()
        planned = self._level_planned_cells()

        def seat_order(cell):
            dx, dy = cell[0] - ox, cell[1] - oy
            return (max(abs(dx), abs(dy)), dy, dx)

        for cell in sorted(self.unlocked_cells, key=seat_order):
            if cell in claimed or cell in planned:
                continue
            return cell
        for cell in sorted(self.unlocked_cells, key=seat_order):
            if cell in claimed:
                continue
            return cell
        return None

    def _home_owner(self, cell, exclude=None):
        """The item whose kept spot is ``cell`` (see _item_home), or None.

        A kept spot is an item's own board square while its BLOCK stands
        somewhere else. Nothing is drawn there — the item is standing as its
        block, so the square looks empty — which is what makes it worth naming:
        see _free_seat, _release_home and _take_home.
        """
        for item in self.owned_items():
            if item is exclude:
                continue
            home = self._item_home(item)
            if home is not None and tuple(home) == tuple(cell):
                return item
        return None

    def _release_home(self, cell, exclude=None):
        """Give up the kept spot on ``cell``; True when one was given up.

        A kept spot is only ever kept from AUTOMATIC seating (see _free_seat).
        The player comes first: a block built on the square, or an item moved
        onto it, takes it — the item whose spot it was keeps its block and gets a
        square dealt afresh when that block is taken up (see
        _restore_item_from_block), so nothing is lost by giving the spot up.
        ``exclude`` is the item taking the square, whose own spot is never its
        own to give up.
        """
        owner = self._home_owner(cell, exclude=exclude)
        if owner is None:
            return False
        self.set_item_cell(owner, None)
        return True

    def _take_home(self, cell, taker):
        """Hand the kept spot on ``cell`` to ``taker``, which is moving there.

        The mover's own square, when it has one, becomes the spot the placed
        block's item comes back to — a swap, exactly like two items trading
        squares (see _move_item_to) — so the trade costs the block's item nothing.
        A mover with no square of its own (one dealt out of the deck) has none to
        give, so the spot is simply given up there.
        """
        owner = self._home_owner(cell, exclude=taker)
        if owner is None:
            return False
        given = self.item_cell(taker) if taker is not None else None
        if given is not None and tuple(given) != tuple(cell):
            self.set_item_cell(owner, given)
        else:
            self.set_item_cell(owner, None)
        return True

    def _free_seat(self, claimed):
        """The square to seat a waiting item on, or None when the board is full.

        A square nothing claims is preferred. When every square is claimed, a
        KEPT spot (see _item_home) is used instead: it is a square of the board
        the player can see — nothing is drawn on it, because the item that keeps
        it is standing as a block elsewhere — so leaving the waiting item in the
        stash would be the board refusing a square it visibly has (user report:
        "when only one board unit is empty, I can't place items there, but I can
        place blocks there" — a kept spot was that one empty square, and a block
        could be built on it while nothing else could). Taking the spot RELEASES
        it (see _release_home), which is what makes the seat honest: two things
        never end up keeping one square.

        A square a BLOCK stands on is claimed whatever the caller passes: a seat
        is only ever handed out for an empty square, kept or not.
        """
        claimed = set(claimed) | set(self.grid)
        cell = self._free_board_cell(claimed)
        if cell is not None:
            return cell
        homes = self._kept_spots()
        without_homes = {square for square in claimed
                         if tuple(square) not in homes}
        cell = self._free_board_cell(without_homes)
        if cell is not None:
            self._release_home(cell)
        return cell

    def _kept_spots(self):
        """Every square a placed block's item keeps for itself (see _item_home).

        One pass over the player's items answers about every claimed square at
        once. Asking `_home_owner` about each claimed square instead walks the
        whole inventory PER SQUARE, and a full board of owned items made that
        multiplication the entire cost of seating one item: a thousand Spirit
        tokens turned a single sale into a minute of frozen layout (a test
        holding a full token area took 89 s in it).
        """
        spots = set()
        for item in self.owned_items():
            home = self._item_home(item)
            if home is not None:
                spots.add(home)
        return spots

    def ensure_board_cells(self):
        """Keep every item that is ON the board on a valid square; say which are taken.

        The board is the player's HAND now (user request: "create a deck ... draw
        4 random cards from the deck onto the board"), so this no longer deals a
        square to everything the player owns: an item lying on the board keeps the
        square it claims unless a BLOCK has taken it or the square is (or has
        become) LOCKED, and an item that has no square is simply IN THE DECK (see
        Game.deck_items) until a draw deals it one. Only a few kinds are always
        placed: the START and FINISH role blocks (so a run can always begin) and
        the shop's offers (the free structures among them).

        It is idempotent and cheap (a few dozen items over the unlocked squares),
        so the board reads it whenever it draws or hit-tests rather than every
        owner having to remember to call it after a change.

        An item that is standing as its BLOCK (a placed block keeps its item —
        see BlockItem.placed_cell) is not laid out afresh: the block already
        occupies a square, and drawing the item there too would show one block
        twice. Its own spot stays RESERVED for it, though (user request: "when a
        block is placed on the board, make its spot in the inventory still
        occupied with the block"): nothing else may be laid out where the item
        will come back to when its block is taken up. A reserved spot is only the
        inventory's memory of a square, though, so an item that is somehow
        standing on one STEPS ASIDE to a free square rather than being knocked
        into the deck: a spot nothing is drawn on must never make an item
        disappear off the board (user report: a screwdriver standing where a
        start block had come from was deleted when that block was moved).

        A reserved spot is the LAST claim to be honoured, not an absolute one: it
        is not drawn on, so it looks like an empty square, and the board must
        never refuse the player a square it visibly has. When such a spot is all
        that is left, an item is seated ON it and the spot is given up (see
        _free_seat), which is also what a block built there, or an item moved
        onto it, does (user report: "when only one board unit is empty, I can't
        place items there, but I can place blocks there").
        """
        items = []
        claimed = set(self.grid)
        for item in self.owned_items():
            home = self._item_home(item)
            if home is not None:
                claimed.add(home)
                continue
            items.append(item)
        for item in items:
            cell = self.item_cell(item)
            if cell is None:
                continue
            if cell in self.grid or self.is_cell_locked(*cell):
                # A block stands there (or the square is not playable at all),
                # so the item goes back into the deck.
                self.set_item_cell(item, None)
                continue
            if cell in claimed:
                # Only another ITEM's spot is in the way. That square is empty to
                # look at — it is either another item's square or a placed
                # block's home — so this item is moved to a free square and stays
                # on the board instead of dropping into the deck. When no truly
                # free square is left, the seat is a kept spot, taken over (see
                # _free_seat).
                free = self._free_seat(claimed)
                if free is None:
                    self.set_item_cell(item, None)
                    continue
                self.set_item_cell(item, free)
                claimed.add(free)
                continue
            claimed.add(cell)
        # A role block is never in the deck: the START and FINISH blocks stay on
        # the board so the player can always build a run (see _cycle_deck), and a
        # MARBLE pack is the pick a ball pack was opened for, so it stands where
        # it was kept until the player opens it. The BALL pack is an ordinary
        # item now (user request: "Currently, ball packs are never discarded.
        # remove this mechanic."): one that has lost its square (a roll or a
        # level discarded it — see _return_hand_cards_to_deck) waits in the deck
        # for a draw rather than being handed a square back. The TOOLS are
        # dealt with the rest of the deck now (user request: "shovel, flashlight,
        # screwdriver, hammer all count as items"), so an item with no square is
        # in the deck, tools included.
        for item in items:
            if self.item_cell(item) is not None:
                continue
            # A STRUCTURE is never given a square of its own choosing: its square
            # is the LEVEL's (see _place_level_structures), so one whose square a
            # block has taken waits off the board until the level lays its cast
            # out again rather than being dropped somewhere else.
            if getattr(item, "is_level_structure", False):
                continue
            keeps_its_place = (self._stays_out_of_the_deck(item)
                               or getattr(item, "scorer", None) in (
                                   Scorer.START, Scorer.FINISH))
            if not keeps_its_place:
                continue
            cell = (self._start_block_seat(claimed, moving=item)
                    if getattr(item, "scorer", None) == Scorer.START
                    else None)
            if cell is None:
                cell = self._free_seat(claimed)
            if cell is None:
                continue
            self.set_item_cell(item, cell)
            claimed.add(cell)
        # The player's own items come before the shelf's: something that was
        # waiting for a square (see _on_item_gained) takes a newly opened one
        # before an offer is dealt it.
        self._sync_stash(claimed)
        # The shop's offers stand on the board too (user request: "make each
        # shop option an item ... allow shop items to be selected and moved
        # around"), and their squares are claimed BEFORE the offered items are
        # dealt squares: a new hand must never be laid out on top of an offer the
        # player can see and click.
        offers = list(self.shop.items) if getattr(self, "shop", None) else []
        # An offer the player already owns (a purchase that has just been adopted
        # while the shelf still lists it) is laid out as the owned item it now
        # is; treating it as an offer too would strip the square it was unlocked
        # in and deal it somewhere else.
        offers = [offer for offer in offers if not self.owns_item(offer)]
        for offer in offers:
            cell = self.item_cell(offer)
            if cell is None or cell in claimed or self.is_cell_locked(*cell):
                self.set_item_cell(offer, None)
            else:
                claimed.add(cell)
        for offer in offers:
            if self.item_cell(offer) is None:
                cell = self._free_seat(claimed)
                if cell is None:
                    continue
                self.set_item_cell(offer, cell)
                claimed.add(cell)
        return claimed

    def _sync_stash(self, claimed=None):
        """Seat the stashed items the board has room for; keep them owned otherwise.

        An item only ever lands in the stash when the board had no room for it as
        it was gained (see _on_item_gained), so a square opening up — the player
        unlocking one, or a block being taken off the board — is what brings it
        out. Items with no square that are simply IN THE DECK are not stashed, and
        are never seated here: the deck deals them (see Game.draw_deck_hand).
        """
        if claimed is None:
            claimed = set(self.grid)
        for item in list(self.toolbox.stash):
            if self.item_cell(item) is None:
                cell = self._free_seat(claimed)
                if cell is not None:
                    self.set_item_cell(item, cell)
                    claimed.add(cell)
            if (self.item_cell(item) is not None
                    or self.is_item_selected(item)):
                self.toolbox.stash.remove(item)
                self.toolbox.items.append(item)

    def item_at_cell(self, cell):
        """The item standing on a board square, or None.

        Blocks live in ``grid``; every other item laid out on the board — the
        player's own and the shop's offers — is found by the square it claims
        (see ensure_board_cells).
        """
        block = self.grid.get(cell)
        if block is not None:
            return block
        self.ensure_board_cells()
        for item in self.owned_items():
            if self.item_cell(item) == cell:
                return item
        shop = getattr(self, "shop", None)
        return shop.offer_at_cell(cell) if shop is not None else None

    def is_shop_offer(self, item):
        """True when ``item`` is one of the shop's offers (not the player's yet).

        An offer stands on the board and is selected and moved like any other
        item, but it is only UNLOCKED when it is bought (right-click), so the
        rules that treat an item as the player's — selling, banking, assembling
        — check this first.
        """
        return self.shop.is_offer(item)

    def is_free_structure(self, item):
        """True when ``item`` is a structure, which is always the player's to use.

        Structures are free now (user request: "make all structures free (no need
        to buy them for them to be used)"): the shelf hands them over as scenery
        and a tool opens one where it lies (see _apply_tool), so a structure wears
        no padlock, costs nothing, and is never "not yours yet" — even though it
        still stands in the shop's list until it is spent (see _consume_structure).
        """
        return getattr(item, "kind", None) == "structure"

    def board_blocks(self):
        """The BLOCKS standing on the board — the only board items the marble meets.

        The board also holds every other item the player owns (see
        ensure_board_cells), and those are scenery: everything that simulates,
        scores or reads a board square as a block asks this rather than walking
        ``grid.values()``.
        """
        return [item for item in self.grid.values() if isinstance(item, Block)]

    def board_items(self):
        """Every item standing on the board: the blocks and everything else.

        An item whose block is standing for it (see BlockItem.placed_cell) is
        left out: the block already occupies the square, and the item would
        otherwise be drawn twice. The shop's offers are on the board too (user
        request: each shop option is an item you can select and move), so they
        are drawn and hit-tested here like everything else.
        """
        self.ensure_board_cells()
        laid_out = [item for item in self.owned_items()
                    if self.item_cell(item) is not None
                    and getattr(item, "placed_cell", None) is None]
        shop = getattr(self, "shop", None)
        if shop is not None:
            laid_out += [offer for offer in shop.items
                         if self.item_cell(offer) is not None]
        laid_out.sort(key=lambda item: self.item_cell(item)[::-1])
        return list(self.grid.values()) + laid_out

    def _buy_board_unit(self):
        """Buy one Board Unit (see _board_unit_price): an expansion for any locked square.

        The top bar's BUY button calls this (see ui.draw_board_unit_button /
        InputMixin.handle_events). It is always available, buyable as many
        times as the player's cash allows, and units in hand are saved/restored
        with the game (see save_system) and only reset when a NEW game starts.
        """
        price = self._board_unit_price()
        if self.cash < price:
            self._set_shop_message(f"Need ${price} for a Board Unit")
            return
        # A purchase the marble cannot undo: a roll still in flight gives way
        # before the cash leaves the wallet (see _player_changed).
        self._player_changed("a Board Unit was bought")
        self.cash -= price
        self.board_units += 1
        self._set_shop_message(f"Board Unit ready ({self.board_units} in hand)")
        sounds.play_coin()

    def toggle_board_unlock(self):
        """Turn the bar's UNLOCK toggle on or off (see board_unlock_mode).

        The toggle is the player's switch for EXPANDING THE BOARD at all (user
        request: "The toggle for unlocking being on/off turns the player's
        ability to unlock board units on and off"): on, a click on ANY locked
        square opens it — that is the whole point of the toggle (user request:
        "split the board square button into 2 buttons: one that buys a board
        square, and the other that unlocks board squares when toggled"), so
        expanding a row of squares is one click each with no trip to the bar
        between them; off, a locked square is never opened, however many Board
        Units the player is holding. Either way a square is paid for with a unit
        in HAND — the toggle never buys one (user request: "Make the player only
        able to unlock board units when they own board units"), so turning it on
        with an empty hand says so. The mode is not saved: it is a way of using
        the bar, not part of the save's state.
        """
        self.board_unlock_mode = not self.board_unlock_mode
        if self.board_unlock_mode:
            if self.board_units:
                self._set_shop_message(
                    f"UNLOCK on — click a locked square "
                    f"({self.board_units} unit(s) in hand)")
            else:
                self._set_shop_message(
                    f"UNLOCK on — you own no Board Units: buy one for "
                    f"${self._board_unit_price()}")
        else:
            self._set_shop_message("UNLOCK off")
        return self.board_unlock_mode

    def _spend_board_unit_on(self, cell):
        """Open ``cell`` for one Board Unit in hand; refuse otherwise.

        The one place a click opens a square — the UNLOCK toggle's click and the
        bare click on a locked square both end here (see
        InputMixin.handle_events) — so the whole rule for expanding is written
        once:

        * the bar's UNLOCK toggle has to be ON. It is the player's switch for
          expanding the board at all (user request: "If the player tries to
          unlock a board unit and unlock is off, then do not unlock that board
          unit. The toggle for unlocking being on/off turns the player's ability
          to unlock board units on and off"), so with it off a locked square is
          never opened, units in hand or not;
        * the square is paid for with a Board Unit the player is HOLDING: a click
          never buys one (user request: "Make the player only able to unlock
          board units when they own board units").

        The unit is kept when the square turns out to be open already, which is
        what a stray double click does. Unlocking edits the board like placing a
        block does, so the roll it invalidates is reset FIRST — never the run
        (see _reset_roll_for_edit).
        """
        if not self.board_unlock_mode:
            self._set_shop_message(
                "UNLOCK is off — turn it on in the bar to open a locked square")
            return False
        if self.board_units <= 0:
            self._set_shop_message(
                f"Locked square — you own no Board Units: buy one for "
                f"${self._board_unit_price()}")
            return False
        self._reset_roll_for_edit()
        if not self._unlock_cell(*cell):
            # Already open: keep the unit (it is in hand for the next square).
            return False
        self.board_units -= 1
        # The square was PAID FOR, so the roll's rewind keeps it (see
        # _keep_open_cell): R takes back the squares a blast opened, not one the
        # player bought.
        self._keep_open_cell(cell)
        self._set_shop_message(f"Square unlocked ({self.board_units} unit(s) left)")
        sounds.play_mech()
        return True

    def _board_unit_price(self):
        """The Board Unit price: BOARD_UNIT_PRICE, or the Mineshaft fraction.

        The Mineshaft whole card makes expanding the board cheaper: its
        magnitude is the FRACTION of the original price a Board Unit costs
        (0.6 by default, so $7 becomes $4). The bar's BUY button, the UNLOCK
        toggle's messages and every "unlock this square" message read this
        method, so the displayed and charged prices always agree — and the
        INFLATION trial marks the price up like every other one (user request:
        "Make sure the 'inflation' trial increases shop prices"), because a
        Board Unit is bought for cash like anything on the counter.
        """
        fraction = self.card_magnitude(Card.MINESHAFT, "price")
        price = (int(BOARD_UNIT_PRICE * fraction + 0.5) if fraction
                 else BOARD_UNIT_PRICE)
        return self._inflated(max(1, price))

    def _reset_profile_popup(self):
        """Close any profile popup (create/rename/delete/unlock) and reset its fields."""
        self.profile_naming = False
        self.profile_renaming = False
        self.profile_delete_confirm = False
        self.profile_unlock_confirm = False
        self.profile_delete_error = False
        self.profile_name_text = ""

    def _toggle_profile_menu(self):
        """Open/close the expandable profile list (or close the popup)."""
        if self.profile_naming:
            self._reset_profile_popup()
        self.profile_menu_open = not self.profile_menu_open

    def _begin_profile_naming(self):
        """Open the name-entry prompt for a brand-new profile."""
        self._reset_profile_popup()
        self.profile_naming = True
        self.profile_menu_open = False

    def _begin_profile_rename(self):
        """Open the edit popup for the ACTIVE profile: rename it (Enter) or
        delete it (the bottom-left Delete button)."""
        self._reset_profile_popup()
        self.profile_naming = True
        self.profile_renaming = True
        self.profile_name_text = profiles.current_profile()
        self.profile_menu_open = False

    def _cancel_profile_naming(self):
        """Abandon the popup and return to the profile list."""
        self._reset_profile_popup()
        self.profile_menu_open = True

    def _confirm_profile_name(self):
        """Apply the typed name: rename the active profile, or create a new
        one (whichever popup is open)."""
        name = self.profile_name_text.strip()
        if not name:
            return  # a name is required
        if self.profile_renaming:
            profiles.rename_profile(profiles.current_profile(), name)
            self._reset_profile_popup()
            return
        created = profiles.create_profile(name)
        self._switch_profile(created)

    def _request_profile_delete(self):
        """Swap the edit popup's name field for the inline delete confirm."""
        self.profile_delete_confirm = True
        self.profile_delete_error = False  # a fresh attempt hides any old note

    def _confirm_profile_delete(self):
        """Delete the active profile and settle on a remaining one."""
        if not profiles.delete_profile(profiles.current_profile()):
            # The folder could not be removed (a Windows lock or a stubborn
            # read-only folder); keep the confirm open and tell the player so
            # the delete never looks like it worked when it did not.
            self.profile_delete_error = True
            return
        self._reset_profile_popup()
        self.save_slot = None
        self.slot_confirm_index = None
        self.profile_menu_open = False
        self.reset_game()
        self.title_screen = True
        self.achievements_open = False
        self.marble_selecting = False
        self.upgrades_open = False
        self.collection_open = False
        self.collection_negative = False
        self.collection_popup_entry = None

    def _check_modifier_tutorial(self):
        """Queue Pip's lesson for any modifier the player now owns.

        A lesson is only ever given for a modifier that has actually been
        obtained, and each one waits in Pip's queue so Golden, Diamond and
        Negative are never introduced together (user request)."""
        unseen = tutorial.unseen_modifiers()
        if not unseen:
            return False
        owned = self.owned_items()
        changed = False
        for key, modifier in (("golden", Modifier.GOLDEN),
                              ("diamond", Modifier.DIAMOND),
                              ("negative", Modifier.NEGATIVE)):
            if key not in unseen:
                continue
            if any(Modifier.has(item, modifier) for item in owned):
                if tutorial.note_modifier_obtained(key):
                    changed = True
        if changed:
            self._sync_tutorial_message()
        return changed

    def _sync_tutorial_message(self):
        """Show the active tutorial line in the helper text (unless a fresh
        action message is already showing)."""
        if getattr(self, "shop_message_timer", 0) > 0:
            return False
        if tutorial.is_active():
            text = tutorial.current_text()
            if text:
                self.shop_message = text
                self.shop_message_timer = 0
                return True
        elif getattr(self, "shop_message", "") in tutorial.ALL_TEXTS:
            self.shop_message = ""
        return False

    def _advance_tutorial(self):
        """Move Pip's tutorial (the bottom-left character dialogue) one line on."""
        if not tutorial.is_active():
            return False
        tutorial.advance()
        self._sync_tutorial_message()
        return True

    def _request_profile_unlock(self):
        """Swap the edit popup's name field for the unlock-collection confirm."""
        self.profile_unlock_confirm = True

    def _confirm_profile_unlock(self):
        """Reveal every collection entry for the active profile, then disable
        its achievements (no new ones can unlock after this)."""
        self._unlock_entire_collection()
        achievements.disable()
        self._reset_profile_popup()
        self.profile_menu_open = True  # back to the profile list

    def _unlock_entire_collection(self):
        """Discover every entry the COLLECTION tab can show for this profile."""
        for value in Card.ORDER:
            collection.discover_card(value)
        # The condition codex rows are gone; a match group is what a card is
        # built on now, recorded by its index in MATCH_GROUPS.
        for index in range(len(MATCH_GROUPS)):
            collection.discover_match_group(index)
        for value in Action.ORDER:
            collection.discover_action(value)
        for value in Shape.ORDER:
            collection.discover_component(Component.SHAPE, value)
        for value in Effect.ORDER:
            collection.discover_component(Component.EFFECT, value)
        for value in Scorer.ORDER:
            collection.discover_component(Component.SCORER, value)
        for value in Pack.ORDER:
            collection.discover_pack(value)
        for value in Tool.ORDER:
            collection.discover_tool(value)
        for value in Passive.ORDER:
            collection.discover_passive(value)
        for value in Structure.ORDER:
            collection.discover_structure(value)
        for value in MarbleType.ORDER:
            collection.discover_marble(value)
        for value in Trial.ORDER:
            collection.discover_trial(value)
        # COMMENTED OUT with the modifier items: the collection has no Modifier
        # group now; the six kept modifiers are tools discovered with Tool.ORDER.
        # for value in Modifier.ORDER:
        #     collection.discover_modifier(value)

    @property
    def in_hand(self):
        """True when an item is selected to be put down on the board.

        The item in hand is what a click or drag on the board puts down: a BLOCK
        is built into a block (see _place_block_at), and any other item — a
        component, a card, an action, a shop offer — is MOVED to the square the
        player clicks (see _move_item_to). Every item on the board can be picked
        up that way (user request: "cards and actions should be able to be moved
        around" — and shop offers "moved around just like other items"), so this
        is simply "is the item in hand one that is on the board?".
        """
        item = self.selected_toolbox_item
        if item is None:
            return False
        if isinstance(item, Block):
            return True
        if self.owns_item(item):
            return True
        # A shop offer is not owned yet, but it lies on the board and can be
        # arranged like everything else on it.
        return self.is_shop_offer(item)

    def in_hand_is_block(self):
        """True when the item in hand is a BLOCK to build, not an item to move.

        The two gestures a click on a square can mean are "build this block here"
        (see _place_block_at) and "move this item here" (see _move_item_to), and
        only a block the PLAYER has is built. A shop offer is scenery even when
        it is a block offer — it is not the player's yet — so it is arranged on
        the board and bought by right-click, never stamped into the grid.
        """
        item = self.selected_toolbox_item
        if isinstance(item, Block):
            return True
        return (getattr(item, "kind", None) == "block"
                and not self.is_shop_offer(item))

    def _switch_profile(self, name):
        """Make ``name`` the active profile from the title screen.

        profiles.switch_to re-points save_system / achievements / collection /
        metagame at the new profile's files and resets their caches; here we
        clear any game/slot state that belonged to the old profile.
        """
        profiles.switch_to(name)
        self._reset_profile_popup()
        self.save_slot = None
        self.slot_confirm_index = None
        self.profile_menu_open = False
        self.reset_game()
        self.title_screen = True
        self.achievements_open = False
        self.marble_selecting = False
        self.upgrades_open = False
        self.collection_open = False
        self.collection_negative = False
        self.collection_popup_entry = None
        self._sync_tutorial_message()
