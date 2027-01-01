"""Save system for Marblatro.

Owns the 6 save slots (JSON text files under SAVES_DIR), the serialization of
every shop/toolbox/grid item, and the save-slot selection screen the player
sees after clicking PLAY. The game (main.py) imports the functions here and
passes the ``Game`` instance as the first argument where a function needs to
read or change game state.

- Pressing P calls ``save_game(game)`` to write the active slot.
- The title screen shows the save slots directly; its clicks live here as
  ``handle_slot_click(game, pos)`` and the slot boxes / confirm panel render as
  ``_draw_slot_box(game, index, rect)`` / ``_draw_slot_confirm(game, index)``.
"""

import json
import os
import random
import sys
import time

import pygame

import player_paths
import tutorial

# main.py defines the Block/BlockItem/CardItem classes, the component enums,
# and the drawing constants used below. Reuse whichever module is actually
# running main.py — a plain `from main import ...` here would import a second,
# independent copy of main.py, which re-enters this module's import mid-way
# and raises ImportError (see physics.py for the same pattern).
if "main" in sys.modules:
    _save_source = sys.modules["main"]
elif "__main__" in sys.modules and hasattr(sys.modules["__main__"], "Block"):
    _save_source = sys.modules["__main__"]
else:  # pragma: no cover - only when save_system.py is imported on its own
    import main as _save_source

BG_COLOR = _save_source.BG_COLOR
ZOOM_DEFAULT = _save_source.ZOOM_DEFAULT
Action = _save_source.Action
ActionItem = _save_source.ActionItem
Block = _save_source.Block
BlockItem = _save_source.BlockItem
CardItem = _save_source.CardItem
Component = _save_source.Component
DEFAULT_DIFFICULTY = _save_source.DEFAULT_DIFFICULTY
DEFAULT_MODE = _save_source.DEFAULT_MODE
SEED_MAX_LENGTH = _save_source.SEED_MAX_LENGTH
Difficulty = _save_source.Difficulty
Effect = _save_source.Effect
Enemy = _save_source.Enemy
GREEN = _save_source.GREEN
HEIGHT_MAGNITUDE_MULTIPLIER = _save_source.HEIGHT_MAGNITUDE_MULTIPLIER
ItemPack = _save_source.ItemPack
MarbleItem = _save_source.MarbleItem
ModifierItem = _save_source.ModifierItem
OfferPack = _save_source.OfferPack
Mode = _save_source.Mode
PassiveItem = _save_source.PassiveItem
StructureItem = _save_source.StructureItem
ToolItem = _save_source.ToolItem
HAND_SIZE = _save_source.HAND_SIZE
MAX_ENERGY = _save_source.MAX_ENERGY
PORTAL_MAX_ACTIVATIONS = _save_source.PORTAL_MAX_ACTIVATIONS
MARBLE_START_COUNT = _save_source.MARBLE_START_COUNT
REQUIRED_SCORES = _save_source.REQUIRED_SCORES
REQUIRED_SCORE_START = _save_source.REQUIRED_SCORE_START
ResourceOption = _save_source.ResourceOption
ROUND_COUNT = _save_source.ROUND_COUNT
RUNS_PER_ROUND = _save_source.RUNS_PER_ROUND
SCREEN_HEIGHT = _save_source.SCREEN_HEIGHT
SCREEN_WIDTH = _save_source.SCREEN_WIDTH
ScorerToken = _save_source.ScorerToken
Scorer = _save_source.Scorer
Shape = _save_source.Shape
Modifier = _save_source.Modifier
Quality = _save_source.Quality
Trial = _save_source.Trial
WHITE = _save_source.WHITE
# Item identity: an id is what lets one card remember another across a load (see
# components.item_uid and the DeepSeek's list of cards it has cheapened).
item_uid = _save_source.item_uid
claim_item_uid = _save_source.claim_item_uid
del _save_source

# The 6 save slots, each a JSON text file. The player picks the active slot on
# the title screen; pressing P writes the whole game state to that slot. Tests
# redirect this, and it defaults INSIDE profiles/ (see player_paths) so the
# empty slot files a Game creates can never land beside main.py.
SAVES_DIR = player_paths.default_saves_dir()
SAVE_SLOT_COUNT = 6

# A slot keeps TWO files: the save itself (`save3.txt`) and the save before it
# (`save3.bak`). This project lives in a cloud-synced folder (OneDrive), where a
# file written in place can be left half-written by a crash or be replaced by a
# version the sync client still had lying around — and a run that silently
# rewinds to an older state is indistinguishable from losing it. So the write is
# atomic (temp file + replace) and the previous save is kept, and the READ takes
# whichever of the two was written last (see _write_slot / _read_slot).
# User report: "every so often some of my save files are replaced with older
# save files."
SAVE_STAMP_KEY = "saved_at"

# What a slot's files currently say. The title screen re-reads all six slots on
# every frame, and each read is two files now; the cache is keyed on the files'
# own signatures, so any change on disk (the game's, the player's, the sync
# client's) is picked up on the next frame.
_slot_cache = {}

# A slot's three states (see _slot_status).
SLOT_EMPTY = "empty"
SLOT_SAVED = "saved"
SLOT_DAMAGED = "damaged"


def _slot_file_path(slot):
    """Absolute path to a save slot's file (slot is 1-based)."""
    return os.path.join(SAVES_DIR, f"save{slot}.txt")


def _slot_backup_path(slot):
    """Absolute path to a slot's backup: the save that came before it."""
    return os.path.join(SAVES_DIR, f"save{slot}.bak")


def _forget_slot(slot):
    """Drop what the cache remembers about a slot (called after a write)."""
    _slot_cache.pop(slot, None)


def _file_signature(path):
    """``(path, mtime_ns, size)`` for a file, or None when it is not there.

    Two reads with the same signature are the same bytes as far as the game is
    concerned, which is what makes the per-frame slot reads free.
    """
    try:
        info = os.stat(path)
    except OSError:
        return None
    return (path, info.st_mtime_ns, info.st_size)


def _parse_slot_file(path):
    """A save dict read from a file, or None when it is missing/unreadable."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _is_save(data):
    """True when a parsed file holds a real saved run (not a placeholder)."""
    return isinstance(data, dict) and "cash" in data


def _save_stamp(data):
    """When a save was written (0.0 for one written before the stamp existed)."""
    try:
        return float(data.get(SAVE_STAMP_KEY) or 0.0)
    except (AttributeError, TypeError, ValueError):
        return 0.0


def _slot_files(slot):
    """A slot's ``(save, backup)`` dicts, through the cache (None when absent)."""
    path = _slot_file_path(slot)
    backup = _slot_backup_path(slot)
    key = (_file_signature(path), _file_signature(backup))
    cached = _slot_cache.get(slot)
    if cached is not None and cached[0] == key:
        return cached[1]
    parsed = (_parse_slot_file(path), _parse_slot_file(backup))
    _slot_cache[slot] = (key, parsed)
    return parsed


def _slot_status(slot):
    """One of SLOT_EMPTY, SLOT_SAVED or SLOT_DAMAGED (see the constants).

    A file that is PRESENT but will not parse is DAMAGED, never empty: offering
    to start a new game over it (which deletes it — see handle_slot_click) would
    turn a transient disk or sync error into a lost run. A damaged slot is
    occupied until the player says otherwise.
    """
    path = _slot_file_path(slot)
    backup = _slot_backup_path(slot)
    save, spare = _slot_files(slot)
    if _is_save(save) or _is_save(spare):
        return SLOT_SAVED
    if ((_file_signature(path) is not None and save is None)
            or (_file_signature(backup) is not None and spare is None)):
        return SLOT_DAMAGED
    return SLOT_EMPTY


def _slot_has_save(slot):
    """True when the given slot holds a real saved run (not an empty placeholder).

    Every slot's file exists (it is created empty at startup), so a slot only
    counts as occupied when its file parses to actual game data (it has cash).
    """
    return _slot_status(slot) == SLOT_SAVED


def _read_slot(slot):
    """The slot's save dict, or None when the slot holds no run.

    The NEWEST of the slot's two files wins (see SAVE_STAMP_KEY): a save file
    that was replaced with an older version — by a crash mid-write, or by the
    cloud-synced folder handing back a version it still had — is answered by the
    newer backup instead of quietly rewinding the player's run. A save written
    before the stamp existed counts as oldest, so it never beats a backup.
    """
    save, spare = _slot_files(slot)
    if not _is_save(spare):
        return save if _is_save(save) else None
    if not _is_save(save):
        return spare
    return spare if _save_stamp(spare) > _save_stamp(save) else save


def _serialize_effect_amounts(item):
    """A block's own effect magnitudes as a JSON-safe {effect id: magnitude} map.

    Each scaleable effect carries the strength the item was rolled with (a
    1500 px/s piston, a 2100 px/s one), so a save must keep it or a loaded
    block would silently snap back to the averages. Effect ids become strings
    because JSON object keys are strings (and are read back as ints).
    """
    amounts = getattr(item, "effect_amounts", None) or {}
    return {str(int(e)): value for e, value in amounts.items()}


def _deserialize_effect_amounts(data):
    """Read a save's effect-magnitude map back (an old save has none)."""
    return {int(e): value for e, value in (data.get("effect_amounts") or {}).items()}


def _serialize_midas_golden_state(state):
    """Save a temporarily golden block's ORIGINAL numbers, or None.

    Midas Ball's golden state belongs to one level, so a save taken in the middle
    of that level has to keep both the effective golden numbers and the numbers
    _restore_midas_golden_block must put back at the level boundary.
    """
    if not state:
        return None
    data = {
        "scorer_amount": state.get("scorer_amount"),
        "effect_amounts": {
            str(int(e)): value
            for e, value in (state.get("effect_amounts") or {}).items()},
        "quality": int(state.get("quality", Quality.NORMAL)),
    }
    magnitudes = state.get("_magnitudes")
    if magnitudes:
        data["magnitudes"] = {str(key): value
                              for key, value in magnitudes.items()}
    steps = state.get("_magnitude_steps")
    if steps:
        data["magnitude_steps"] = {
            str(key): [[op, value, label] for op, value, label in chain]
            for key, chain in steps.items() if chain}
    return data


def _deserialize_midas_golden_state(data):
    """Read a Midas Ball block's saved original state back (or None)."""
    raw = data.get("midas_golden_state")
    if not isinstance(raw, dict):
        return None
    state = {
        "scorer_amount": raw.get("scorer_amount"),
        "effect_amounts": {
            int(e): value
            for e, value in (raw.get("effect_amounts") or {}).items()},
        "quality": raw.get("quality", Quality.NORMAL),
        "_magnitudes": None,
        "_magnitude_steps": None,
    }
    magnitudes = raw.get("magnitudes")
    if magnitudes:
        state["_magnitudes"] = {str(key): value
                                for key, value in magnitudes.items()}
    steps = raw.get("magnitude_steps")
    if steps:
        state["_magnitude_steps"] = {
            str(key): [(str(op), value, str(label))
                       for op, value, label in chain]
            for key, chain in steps.items() if chain}
    return state


def _serialize_random_rolls(item):
    """An item's pre-rolled RANDOM/LUCKY outcome, or None (see main.py).

    A Random/Lucky block or card has its reward chosen once for the run and
    kept on the item, tagged with the run it belongs to (see
    main.Game._roll_run_random_outputs / _run_random_result). Saving it means
    loading a save is never a reroll: without it the outcome would be lost on
    the way out (a loaded save draws a fresh run seed, so the block would roll
    again the next time it triggered).
    """
    rolls = getattr(item, "random_rolls", None)
    return dict(rolls) if rolls else None


def _restore_random_rolls(item, data):
    """Give a rebuilt item back the outcome a save stored for it (if any)."""
    rolls = data.get("random_rolls")
    if rolls:
        item.random_rolls = dict(rolls)
    return item


def _serialize_modifiers(item):
    """The MODIFIERS on an item, as JSON: [[modifier, stacks], ...].

    One list covers them all (see components.Modifier): the golem's tiers, the
    forgotten stacks a vodka poured, a spark's temporary, an action's v2, a
    token's runs and a retriggerable block's extra triggers. The legacy fields
    that describe the same state (``quality``, ``version``, ``trigger_limit``,
    ``runs_left``) are still written, so an older build can still read the file.
    """
    entries = list(Modifier.of(item)) if hasattr(item, "modifier_stacks") else []
    # A spent EXHAUST count stays at zero so the item still remembers that its
    # next use discards it (see Modifier.set_stacks / Keyword.exhaust_left), so
    # the zero entry has to ride the save too.
    modifiers = getattr(item, "_modifiers", None) or {}
    if (Modifier.EXHAUST in modifiers
            and not any(modifier == Modifier.EXHAUST
                        for modifier, _stacks in entries)):
        entries.append((Modifier.EXHAUST, 0))
    return [[int(modifier), int(stacks)] for modifier, stacks in entries]


def _restore_modifiers(item, data):
    """Give a rebuilt item back the modifiers a save stored for it."""
    setter = getattr(item, "set_modifier_stacks", None)
    if setter is None:
        return item
    for modifier, stacks in data.get("modifiers") or ():
        setter(int(modifier), int(stacks))
    return item


def _serialize_level_structure_modifiers(game):
    """The born modifiers of the level's and bonus structures.

    Structures are not saved in the shop (see _save_data): a load lays the
    level out afresh, which would roll their golden/diamond/negative state
    again. Those rolled modifiers are saved apart, keyed by where the structure
    sits in the level plan / bonus list, so the layout can replay them.
    """
    entries = []
    for item in game.shop.items:
        if not getattr(item, "is_level_structure", False):
            continue
        if getattr(item, "is_bonus_structure", False):
            kind, index = "bonus", getattr(item, "bonus_index", None)
        else:
            kind, index = "level", getattr(item, "plan_index", None)
        if index is None:
            continue
        entries.append({
            "kind": kind,
            "index": int(index),
            "value": int(item.value),
            "modifiers": _serialize_modifiers(item),
            "negative_rolled": bool(getattr(item, "negative_rolled", False)),
        })
    return entries


def _restore_level_structure_modifiers(game, data):
    """Queue the structures' saved born modifiers for the layout to replay."""
    pending = {}
    for entry in data.get("level_structure_modifiers") or ():
        if not isinstance(entry, dict):
            continue
        kind = entry.get("kind")
        index = entry.get("index")
        if kind not in ("level", "bonus") or index is None:
            continue
        modifiers = []
        for pair in entry.get("modifiers") or ():
            if isinstance(pair, (list, tuple)) and len(pair) == 2:
                modifiers.append((int(pair[0]), int(pair[1])))
        pending[(str(kind), int(index))] = {
            "value": entry.get("value"),
            "modifiers": modifiers,
            "negative_rolled": bool(entry.get("negative_rolled", False)),
        }
    game._pending_structure_modifiers = pending


def _serialize_item(item):
    """Turn a toolbox/shop/grid item into a JSON-safe dict.

    Every owned item stands on a board square, and the square is the item's
    ``col``/``row`` (a Block keeps its own ``x``/``y``), so it rides through the
    save with the item like every other field. Whatever MODIFIERS the item
    carries are added to the dict last, by one helper, so a new item kind cannot
    forget to save them. Its ID is added here for the same reason: one card
    remembering another (a DeepSeek's list of the cards it has cheapened — see
    components.item_uid) must still match after a load.
    """
    data = _serialize_item_fields(item)
    data["modifiers"] = _serialize_modifiers(item)
    data["uid"] = item_uid(item)
    # The magnitudes the item carries of its own (a Strength-magnified card, a
    # golem-doubled action) — one helper here so no item kind can forget them,
    # exactly as mods and the uid are added here.
    magnitudes = getattr(item, "_magnitudes", None)
    if magnitudes:
        data["magnitudes"] = {str(key): value for key, value in magnitudes.items()}
    # ...and HOW those numbers got there: the calculation the info box reads out
    # (see components.magnitude_stages, and magnitude_calculation). One list per
    # slot, in the order the stages were applied; absent for an item nothing has
    # happened to, so an older save simply reads as one.
    steps = getattr(item, "_magnitude_steps", None)
    if steps:
        data["magnitude_steps"] = {
            str(key): [[op, value, label] for op, value, label in chain]
            for key, chain in steps.items() if chain}
    # Whether this item has already taken its ONE roll for the NEGATIVE modifier
    # (see rolling.roll_negative_modifier): the roll is made once per item, so a
    # loaded item must not take it again — a second -6 on an item that is already
    # negative would turn its numbers back the right way round.
    if getattr(item, "negative_rolled", False):
        data["negative_rolled"] = True
    # The catalogue price this item's PRICE rolled against (see
    # Game._roll_offer_prices), so a loaded item still shows the same deviation
    # token instead of being re-rolled. Absent for anything never sold.
    base_price = getattr(item, "base_price", None)
    if base_price is not None:
        data["base_price"] = int(base_price)
    return data


def _serialize_item_fields(item):
    """The item's own fields (see _serialize_item, which adds its modifiers)."""
    if isinstance(item, Block):
        return {
            "kind": "block",
            "placed": True,
            "x": item.x, "y": item.y,
            "shape": int(item.shape),
            "effects": [int(e) for e in item.effects],
            "effect_amounts": _serialize_effect_amounts(item),
            "scorer": int(item.scorer),
            "scorer_amount": float(item.scorer_amount) if item.scorer_amount is not None else None,
            # The tier a golem left it at (see components.Quality).
            "quality": int(getattr(item, "quality", Quality.NORMAL)),
            "angle": int(item.angle),
            "portal_number": int(getattr(item, "portal_number", 0)),
            "key_number": int(getattr(item, "key_number", 0)),
            "trigger_limit": int(getattr(item, "trigger_limit", 1)),
            "trigger_paid": int(getattr(item, "trigger_paid", 0)),
            "spin": float(getattr(item, "spin", 0.0)),
            "triggers_left": int(getattr(item, "triggers_left", item.trigger_limit)),
            "portal_uses_left": int(getattr(item, "portal_uses_left",
                                            PORTAL_MAX_ACTIVATIONS)),
            "fragile_shape": (int(item._fragile_shape)
                              if getattr(item, "_fragile_shape", None) is not None else None),
            # The price the block was placed with: a loaded block is never
            # repriced from its parts (see main.block_resale_price).
            "resale_price": getattr(item, "resale_price", None),
            # A Midas Ball temporary golden block keeps its original numbers so
            # the level boundary can still undo the gilding after a load.
            "midas_golden": bool(getattr(item, "midas_golden", False)),
            "midas_golden_state": _serialize_midas_golden_state(
                getattr(item, "_midas_golden_state", None)),
            # This run's RANDOM/LUCKY outcome, so loading cannot reroll it.
            "random_rolls": _serialize_random_rolls(item),
            # An enemy the PLAYER built (a disassembled one put back together) is
            # a block like any other, and its fight has to survive the save: which
            # roster entry it is, and how much of its health is left.
            "enemy_type": (int(item.enemy_type)
                           if getattr(item, "enemy_type", None) is not None else None),
            "enemy_hp": float(item.hp) if getattr(item, "hp", None) is not None else None,
            "enemy_max_hp": (float(item.max_hp)
                             if getattr(item, "max_hp", None) is not None else None),
        }
    kind = getattr(item, "kind", None)
    if kind == "block":
        return {
            "kind": "block",
            "placed": False,
            "col": item.col, "row": item.row,
            "board_cell": _serialize_board_cell(item),
            "shape": int(item.shape),
            "effects": [int(e) for e in item.effects],
            "effect_amounts": _serialize_effect_amounts(item),
            "scorer": int(item.scorer),
            "scorer_amount": float(item.scorer_amount) if item.scorer_amount is not None else None,
            "price": int(item.price),
            "name": item.name,
            "quality": int(getattr(item, "quality", Quality.NORMAL)),
            "portal_number": int(getattr(item, "portal_number", 0)),
            "key_number": int(getattr(item, "key_number", 0)),
            "trigger_limit": int(getattr(item, "trigger_limit", 1)),
            "trigger_paid": int(getattr(item, "trigger_paid", 0)),
            # A block erased to the toolbox carries the triggers it had left,
            # this run's RANDOM/LUCKY outcome (see main._refund_block) and the
            # rotation it had, so putting it back down after a save is still a
            # move in every respect. A shop block has no angle of its own.
            "angle": (None if getattr(item, "angle", None) is None
                      else int(item.angle)),
            "triggers_left": (int(item.triggers_left)
                              if getattr(item, "triggers_left", None) is not None
                              else None),
            "random_rolls": _serialize_random_rolls(item),
            # The board square this item's block stands on, if it is placed: a
            # placed block keeps its inventory spot (see main._place_block_at),
            # so the link has to survive a save.
            "placed_cell": (list(item.placed_cell)
                            if getattr(item, "placed_cell", None) else None),
        }
    return _serialize_item_as_item(item)


def _serialize_item_as_item(item):
    """The JSON for an item that is not a Block (a component, card, action, ...)."""
    kind = getattr(item, "kind", None)
    if kind == "card":
        return {
            "kind": "card",
            "value": int(item.value),
            "price": int(item.price),
            # The card's own scorer magnitude (a composed card pays, prices and
            # describes itself with it); 0 for a whole card.
            "amount": item.amount,
            "quality": int(getattr(item, "quality", Quality.NORMAL)),
            "col": item.col, "row": item.row,
            "board_cell": _serialize_board_cell(item),
            "name": item.name,
            # This run's RANDOM/LUCKY outcome (see _serialize_random_rolls).
            "random_rolls": _serialize_random_rolls(item),
        }
    if kind == "action":
        return {
            "kind": "action",
            "value": int(item.value),
            "price": int(item.price),
            "version": int(getattr(item, "version", 1)),
            # The action's own magnitude (the Lantern's draws); 0 for an action
            # that carries none.
            "amount": item.amount,
            "quality": int(getattr(item, "quality", Quality.NORMAL)),
            "col": item.col, "row": item.row,
            "board_cell": _serialize_board_cell(item),
            "name": item.name,
            # The cards this DeepSeek has already made cheaper, by item id. Only
            # a DeepSeek fills it (see Game._action_deepseek), and it is left out
            # entirely when it has none, so every other action saves as it did.
            **({"discounts": sorted(item.deepseek_taught)}
               if getattr(item, "deepseek_taught", None) else {}),
            # How many free uses a golden/negative/diamond Cleansweep, Toad
            # juice or Lacquer has already spent (see Game._free_uses_left).
            **({"free_uses_spent": int(item.modifier_free_uses_spent)}
               if getattr(item, "modifier_free_uses_spent", 0) else {}),
        }
    if kind == "structure":
        # A structure on the board: what it is and where it lies. Its table
        # (what opens it, what it gives) lives in components.Structure, so
        # nothing else has to be saved.
        return {
            "kind": "structure",
            "value": int(item.value),
            "price": int(item.price),
            "col": item.col, "row": item.row,
            "board_cell": _serialize_board_cell(item),
            "name": item.name,
        }
    if kind == "tool":
        return {
            "kind": "tool",
            "value": int(item.value),
            # What the tool's amount shapes (a chisel's pack sizes, a gilding
            # cloth's quality tiers): a golem can fold two of them together, so
            # the number is the item's own.
            "amount": float(item.amount),
            "col": item.col, "row": item.row,
            "board_cell": _serialize_board_cell(item),
            "name": item.name,
            # The verbs the ITEM itself still holds. Normally the catalogue's
            # own (see Tool.VERBS), but a Multicard that learned one off this
            # card took it away for good (see Game._action_multicard), so the
            # list is the item's and not the table's.
            "verbs": [int(verb) for verb in item.verbs],
        }
    if kind == "passive":
        # An UNPLAYABLE item (Concrete): which one it is, the magnitude it pays
        # with and where it lies. It reaches a save through a pack's options (a
        # Tool Pack holds one) as well as through the hand.
        return {
            "kind": "passive",
            "value": int(item.value),
            "price": int(item.price),
            # The chips it adds: a golem can fold two Concretes into one of 60
            # (see Game._combine_items), so the number is the item's own.
            "amount": float(item.amount),
            "col": item.col, "row": item.row,
            "board_cell": _serialize_board_cell(item),
            "name": item.name,
        }
    if kind == "resource":
        # A resource pack option: points of one scorer, at the magnitude the
        # option rolled (the points themselves are stored, so a save cannot
        # reroll what the option is worth).
        return {
            "kind": "resource",
            "scorer": int(item.scorer),
            "amount": float(item.amount),
            "points": float(item.points),
            "name": item.name,
        }
    if kind == "pack":
        # A pack, with everything it holds: the shop's pack slots and a pack the
        # player is in the middle of choosing from are the same object (see
        # Game.open_pack), so one branch covers both.
        return {
            "kind": "pack",
            # A shelf pack's type is a components.Pack constant; a BALL or MARBLE
            # pack's is one of the marker strings (see items.OfferPack), which is
            # stored as it is so the load hands it back unchanged.
            "pack_type": (item.pack_type if isinstance(item.pack_type, str)
                          else int(item.pack_type)),
            "size": int(item.size),
            "keep": int(item.keep),
            "kept": int(item.kept),
            "price": int(item.price),
            "rarity": getattr(item, "rarity", None),
            "col": item.col, "row": item.row,
            "board_cell": _serialize_board_cell(item),
            "name": item.name,
            "options": [_serialize_item(option) for option in item.options],
        }
    if kind == "marble":
        # A marble pack's option: the marble's TYPE and the copies one pick
        # hands over (see items.MarbleItem).
        return {
            "kind": "marble",
            "value": int(item.value),
            "amount": int(item.amount),
            "name": item.name,
        }
    # A save written while the Board Unit was still a shelf offer. It is a
    # top-bar button now (see BOARD_UNIT_BUTTON_RECT), so the offer is dropped
    # before it is restored (see _load's shop restore).
    # A Component (shape/effect/scorer piece). EVERY item carries an `amount`
    # (see items: a block's is its scorer magnitude, a passive's is what it
    # pays, a structure's or a tool's is 0), so the shape below can read it
    # without asking whether it is there. A scorer piece's version is its
    # trigger limit (stored with the modifiers too; written here for old builds).
    data = {
        "kind": item.kind,
        "value": int(item.value),
        "amount": float(item.amount) if item.amount else 0,
        "price": int(item.price),
        "name": item.name,
        "quality": int(getattr(item, "quality", Quality.NORMAL)),
        "col": item.col, "row": item.row,
        "board_cell": _serialize_board_cell(item),
    }
    if getattr(item, "kind", None) == Component.SCORER:
        data["trigger_limit"] = int(getattr(item, "trigger_limit", 1))
    return data


def _serialize_board_cell(item):
    """The board square an owned item lies on, as JSON, or None.

    ``col``/``row`` are the SHOP cell an offer is drawn in and survive a save for
    the shelf's sake; the square a bought item actually lies on is this (see
    Game.item_cell).
    """
    cell = getattr(item, "board_cell", None)
    return list(cell) if cell else None


def _restore_board_cell(item, data):
    """Give a loaded item back the board square it was saved on."""
    cell = data.get("board_cell")
    if cell:
        item.board_cell = tuple(cell)
    return item


def _deserialize_item(data):
    """Rebuild a toolbox/shop/grid item from a serialized dict.

    The modifiers go on LAST, so what the save stored wins over whatever the
    legacy fields (a quality, a version, a trigger limit) put there while the
    item was being built. Its ID is claimed here, past the session's counter, so
    an item that remembers another by id (see components.item_uid) still finds
    the same one after a load.
    """
    item = _restore_modifiers(_deserialize_item_kind(data), data)
    if item is not None:
        # The magnitudes the item carried of its own — a card a Strength has
        # magnified, a One Die with one number raised (see items.Modifiable).
        # Absent in an older save, which reads the catalogue's bases instead.
        stored = data.get("magnitudes")
        if stored:
            item._magnitudes = {str(key): value for key, value in stored.items()}
        # ...and the stages each of those numbers went through, so the info box
        # still reads out the same calculation after a load (see
        # components.magnitude_stages).
        steps = data.get("magnitude_steps")
        if steps:
            item._magnitude_steps = {
                str(key): [(str(op), value, str(label))
                           for op, value, label in chain]
                for key, chain in steps.items() if chain}
        # ...and that the item has already taken its one roll for the NEGATIVE
        # modifier (see rolling.roll_negative_modifier): a loaded item keeps the
        # curse it was written with and never rolls a second one.
        if data.get("negative_rolled"):
            item.negative_rolled = True
        # The catalogue price its price rolled against, so the deviation token it
        # showed in the shop (see Game.offer_price_deviation) survives the load.
        base_price = data.get("base_price")
        if base_price is not None:
            item.base_price = int(base_price)
    uid = data.get("uid")
    if uid is not None and item is not None:
        claim_item_uid(item, uid)
    return item


def _restored_shape(data):
    """The block shape a save carries, defaulting to the free Rect.

    A block is always SOMETHING: a save that lost its shape (or one written by a
    build that could stamp a shapeless block) comes back as the free Rect rather
    than as a block nothing can draw, price or save again.
    """
    value = data.get("shape")
    return Shape.RECT if value is None else value


def _deserialize_item_kind(data):
    if data["kind"] == "resource":
        return ResourceOption(data["scorer"], data.get("amount", 0),
                              data.get("points", 0))
    if data["kind"] == "pack":
        pack_type = data["pack_type"]
        if isinstance(pack_type, str):
            # A BALL or MARBLE pack (see items.OfferPack): its options are packs
            # and marbles, not the shelf's goods.
            return _restore_board_cell(
                OfferPack(pack_type,
                          [_deserialize_item(option)
                           for option in data.get("options", [])],
                          data.get("name", "Pack"),
                          data.get("price", 0),
                          keep=data.get("keep", 1),
                          kept=data.get("kept", 0),
                          rarity=data.get("rarity")), data)
        return _restore_board_cell(
            ItemPack(data["pack_type"], data["size"],
                     [_deserialize_item(option)
                      for option in data.get("options", [])],
                     data.get("price", 0),
                     col=data.get("col", 0), row=data.get("row", 0),
                     keep=data.get("keep"),
                     kept=data.get("kept", 0)), data)
    if data["kind"] == "marble":
        return MarbleItem(data.get("value", 0), data.get("amount", 1))
    if data["kind"] == "card":
        return _restore_random_rolls(
            _restore_board_cell(
                CardItem(data["value"], data.get("price", 20),
                         col=data.get("col", 0), row=data.get("row", 0),
                         amount=data.get("amount", 0),
                         quality=data.get("quality", Quality.NORMAL)), data), data)
    if data["kind"] == "action":
        amount = data.get("amount")
        if amount is None or (not amount and data["value"] in Action.MAGNITUDE):
            amount = None
        item = _restore_board_cell(
            ActionItem(data["value"], data.get("price", 60),
                       version=data.get("version", 1),
                       col=data.get("col", 0), row=data.get("row", 0),
                       amount=amount,
                       quality=data.get("quality", Quality.NORMAL)), data)
        # The cards a DeepSeek has already made cheaper, by item id: it may only
        # ever do that once to any one card, however many times it is reused
        # (see Game._action_deepseek).
        taught = data.get("discounts")
        if taught:
            item.deepseek_taught = {int(uid) for uid in taught}
        spent = data.get("free_uses_spent")
        if spent:
            item.modifier_free_uses_spent = int(spent)
        return item
    if data["kind"] == "structure":
        return _restore_board_cell(
            StructureItem(data["value"], data.get("price", 0),
                          col=data.get("col", 0), row=data.get("row", 0)), data)
    if data["kind"] == "tool":
        tool = _restore_board_cell(
            ToolItem(data["value"], col=data.get("col", 0),
                     row=data.get("row", 0),
                     amount=data.get("amount")), data)
        # The verbs the item still has can be FEWER than its catalogue's: a
        # Multicard that learned one off this card took it away for good (see
        # Game._action_multicard). An older save has no list at all, and then
        # the catalogue's own answer stands.
        verbs = data.get("verbs")
        if verbs is not None:
            tool.verbs = tuple(int(verb) for verb in verbs)
            tool.verb = tool.verbs[0] if tool.verbs else None
        return tool
    if data["kind"] == "passive":
        return _restore_board_cell(
            PassiveItem(data["value"], data.get("price", 0),
                        col=data.get("col", 0), row=data.get("row", 0),
                        amount=data.get("amount")), data)
    if data["kind"] == "modifier":
        # A GRAFT kept from a Modifier Pack (see items.ModifierItem): its amount
        # is how many stacks it pours, which a golem fold can have doubled.
        return _restore_board_cell(
            ModifierItem(data["value"], data.get("price", 0),
                         col=data.get("col", 0), row=data.get("row", 0),
                         amount=data.get("amount", 1)), data)
    if data["kind"] == "block":
        if data.get("placed"):
            if data.get("enemy_type") is not None:
                # An enemy the PLAYER built is restored as the fight it was: its
                # roster entry (shape, effects and enemy scorer) and the health
                # it had left (see _serialize_item_fields).
                enemy = Enemy(data["x"], data["y"], data["enemy_type"],
                              hp=data.get("enemy_max_hp"))
                enemy.hp = data.get("enemy_hp", enemy.max_hp)
                enemy.spin = data.get("spin", 0.0)
                enemy._refresh_geometry()
                return _restore_random_rolls(enemy, data)
            block = Block(
                data["x"], data["y"],
                shape=_restored_shape(data),
                effect=Effect.NONE,
                scorer=data["scorer"],
                scorer_amount=data.get("scorer_amount"),
                angle=data.get("angle", 0),
                portal_number=data.get("portal_number", 0),
                key_number=data.get("key_number", 0),
                trigger_limit=data.get("trigger_limit", 1),
                trigger_paid=data.get("trigger_paid", 0),
                effects=data.get("effects") or [Effect.NONE],
                effect_amounts=_deserialize_effect_amounts(data),
                quality=data.get("quality", Quality.NORMAL),
            )
            block.spin = data.get("spin", 0.0)
            block._refresh_geometry()  # include the restored spin
            block.triggers_left = data.get("triggers_left", block.trigger_limit)
            block.portal_uses_left = data.get("portal_uses_left",
                                              PORTAL_MAX_ACTIVATIONS)
            block._fragile_shape = data.get("fragile_shape")
            block.midas_golden = bool(data.get("midas_golden", False))
            block._midas_golden_state = _deserialize_midas_golden_state(data)
            # The price it was placed with; a save from before this was stored
            # leaves it unset, and the first read materializes one (see
            # main.block_resale_price).
            block.resale_price = data.get("resale_price")
            return _restore_random_rolls(block, data)
        item = BlockItem(
            data.get("col", 0), data.get("row", 0),
            _restored_shape(data), data.get("effect", Effect.NONE), data["scorer"],
            data.get("scorer_amount", 0), data.get("price", 0), data.get("name", ""),
            portal_number=data.get("portal_number", 0),
            key_number=data.get("key_number", 0),
            trigger_limit=data.get("trigger_limit", 1),
            trigger_paid=data.get("trigger_paid", 0),
            effects=data.get("effects") or [Effect.NONE],
            effect_amounts=_deserialize_effect_amounts(data),
            angle=data.get("angle"),
            quality=data.get("quality", Quality.NORMAL),
        )
        # A block refunded to the toolbox keeps what it had left (see
        # main._refund_block); a save from before this simply has none.
        if data.get("triggers_left") is not None:
            item.triggers_left = int(data["triggers_left"])
        if data.get("placed_cell"):
            item.placed_cell = tuple(data["placed_cell"])
        return _restore_random_rolls(_restore_board_cell(item, data), data)
    item = Component(
        data["kind"], data["value"],
        amount=data.get("amount", 0),
        price=data.get("price", 0),
        name=data.get("name", ""),
        col=data.get("col", 0),
        row=data.get("row", 0),
        quality=data.get("quality", Quality.NORMAL),
    )
    if (data["kind"] == Component.SCORER
            and int(data.get("trigger_limit", 1)) > 1):
        item.trigger_limit = int(data["trigger_limit"])
    return _restore_board_cell(item, data)


def ensure_saves():
    """Create the saves folder and its 6 empty slot files if missing."""
    os.makedirs(SAVES_DIR, exist_ok=True)
    for slot in range(1, SAVE_SLOT_COUNT + 1):
        path = _slot_file_path(slot)
        if os.path.exists(path):
            continue
        # A slot whose save vanished but whose BACKUP is still there is not
        # empty: the backup is the run (see _read_slot), so no placeholder is
        # written over the player's chance of it.
        if _is_save(_slot_files(slot)[1]):
            continue
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"version": 1}, f)
        _forget_slot(slot)


def _serialize_one_trial_decision(game, decision):
    """ONE trial's decided picks as a JSON-safe dict (see
    _serialize_trial_decision)."""
    out = {"trial": (None if decision.get("trial") is None
                     else int(decision["trial"]))}
    if "cells" in decision:
        out["cells"] = [[int(x), int(y)] for x, y in sorted(decision["cells"])]
    if "finish_cells" in decision:
        out["finish_cells"] = [[int(x), int(y)]
                               for x, y in sorted(decision["finish_cells"])]
    if "card_index" in decision:
        out["card_index"] = int(decision["card_index"])
    if "order" in decision:
        out["order"] = [game.cards.index(card) for card in decision["order"]
                        if card in game.cards]
    if "weight" in decision:
        out["weight"] = decision["weight"]
    if "gravity" in decision:
        out["gravity"] = int(decision["gravity"])
    return out


def _serialize_trial_decision(game):
    """The run's decided trial picks as a JSON-safe dict, or None.

    A trial decides every random choice it makes ONCE for the run (which cells
    Hands tied debuffs, which slot Card cutter cuts, the order Shuffled leaves
    the cards in, which cells Crumbling makes fragile, Marble weight's heavier
    or lighter factor, which way Vertigo pulls gravity — see
    main.Game._roll_trial_decision) and then replays that decision, so it has to
    ride through a save: without it, loading the save would hand the player a
    free reroll of the very picks a replay is not allowed to change.

    The picks are stored the way they are held: cells as [x, y] pairs, the
    Shuffled order as card-area SLOT numbers (the card items themselves are
    rebuilt on load, so a slot is what keeps pointing at the same card), and
    Vertigo's direction as an index into main.VERTIGO_DIRECTIONS. All finishes'
    finish-block squares are cells too (`finish_cells`, see
    main.Game._place_trial_finishes), so a load puts the same goals back.

    A difficulty-5 run plays TWO trials at once (see main.Game.active_trials):
    the second trial's picks ride under the ``second`` key, each one serialized
    exactly as the first's are.
    """
    decision = getattr(game, "trial_decision", None)
    if not decision:
        return None
    out = _serialize_one_trial_decision(game, decision)
    second = decision.get("second")
    if isinstance(second, dict):
        out["second"] = _serialize_one_trial_decision(game, second)
    return out


def _restore_one_trial_decision(saved, game):
    """One saved trial's picks, pointed back at the loaded cards (see
    _restore_trial_decision)."""
    decision = {"trial": saved.get("trial")}
    if "cells" in saved:
        decision["cells"] = {(int(x), int(y)) for x, y in saved["cells"]}
    if "finish_cells" in saved:
        decision["finish_cells"] = {(int(x), int(y))
                                    for x, y in saved["finish_cells"]}
    if "card_index" in saved:
        decision["card_index"] = int(saved["card_index"])
    if "order" in saved:
        decision["order"] = [game.cards[index] for index in saved["order"]
                             if 0 <= index < len(game.cards)]
    if "weight" in saved:
        decision["weight"] = saved["weight"]
    if "gravity" in saved:
        decision["gravity"] = int(saved["gravity"])
    return decision


def _restore_trial_decision(data, game):
    """Read a save's decided trial picks back (an old save has none).

    Called AFTER the save's cards are rebuilt: the Shuffled order is stored as
    card-area slots, so it is pointed back at the loaded card items here. A
    difficulty-5 run's SECOND trial is restored under the ``second`` key (see
    _serialize_trial_decision).
    """
    saved = data.get("trial_decision")
    if not saved:
        return None
    decision = _restore_one_trial_decision(saved, game)
    second = saved.get("second")
    if isinstance(second, dict):
        decision["second"] = _restore_one_trial_decision(second, game)
    return decision


def _save_data(game):
    """Collect the game's whole persistent state into a JSON-safe dict.

    Records the current trial, the toolbox and marble-box blocks, the round/run
    plus which runs were passed/lost, owned cards, cash, and the shop's current
    options (plus the component-purchase counts that drive shop prices).
    """
    return {
        "version": 1,
        "cash": game.cash,
        # The view the save was CREATED with — HOME returns the camera and the
        # zoom to it (see Game.go_home / remember_home_view). A save written
        # before the zoom existed has neither, and reads as the default view.
        "home_camera": [int(value) for value in
                        getattr(game, "home_camera", (0, 0))],
        "home_zoom": float(getattr(game, "home_zoom", ZOOM_DEFAULT)),
        # The bar's two records (see Game.max_cash_held /
        # max_last_run_cash_gained): what the stat boxes' bars measure against.
        "max_cash_held": getattr(game, "max_cash_held", game.cash),
        "max_last_run_cash_gained": getattr(game, "max_last_run_cash_gained", 0),
        # The game-over screen's run stats (see ui.draw_game_over).
        "max_roll_score": float(getattr(game, "max_roll_score", 0.0)),
        "total_rerolls_used": int(getattr(game, "total_rerolls_used", 0)),
        "max_energy_held": int(getattr(game, "max_energy_held", 0)),
        "collection_discoveries": int(getattr(game, "collection_discoveries", 0)),
        "blocks_triggered": int(getattr(game, "blocks_triggered", 0)),
        "items_obtained": int(getattr(game, "items_obtained", 0)),
        "items_sold": int(getattr(game, "items_sold", 0)),
        "total_marbles_spent": int(getattr(game, "total_marbles_spent", 0)),
        "highest_row_reached": int(getattr(game, "highest_row_reached", 0) or 0),
        "structures_opened": int(getattr(game, "structures_opened", 0)),
        # The items picked on the game-over screen to keep for this slot's next
        # game (see Game.toggle_kept_item). Stored as whole item dicts so a wipe
        # from the title screen can still recover the choice.
        "kept_for_next_game": [
            _serialize_item(item)
            for item in (getattr(game, "kept_for_next_game", None) or [])
            if game.owns_item(item)
        ],
        "run_number": game.run_number,
        "round_index": game.round_index,
        "run_in_round": game.run_in_round,
        "required_score": game.required_score,
        # True while an ACTION owns this run's target (Grace v2's 0), so loading
        # does not re-derive it from the schedule (see _refresh_run_target).
        "target_forced": bool(game.target_forced),
        "required_scores": list(REQUIRED_SCORES),
        "run_results": list(game.run_results),
        "runs_cleared": game.runs_cleared,
        "failed_runs": game.failed_runs,
        "current_trial": (int(game.current_trial)
                          if game.current_trial is not None else None),
        # The run's SECOND trial: what a difficulty-5 run plays beside the first
        # (see Game.active_trials). Every other difficulty saves None.
        "second_trial": (int(game.second_trial)
                         if getattr(game, "second_trial", None) is not None
                         else None),
        # The trials' decided random picks for this run (see
        # _serialize_trial_decision): loading a save must not reroll them.
        "trial_decision": _serialize_trial_decision(game),
        # The save's difficulty (chosen when it was started): how many of a
        # round's runs play a trial and the score growth per run.
        "difficulty": int(game.difficulty),
        "cards": [_serialize_item(c) for c in game.cards],
        "actions": [_serialize_item(a) for a in game.actions],
        "toolbox": [_serialize_item(i) for i in game.toolbox.items],
        # The toolbox's overflow: owned parts the board had no square for. A
        # save written before the stash existed has none.
        "toolbox_stash": [_serialize_item(i) for i in game.toolbox.stash],
        # The LEVEL's cast is not saved: a level lays it out when it becomes
        # current — on a new game, on the CONTINUE between runs, and here, when
        # a save is loaded — so a load lands in the build phase with the level
        # already standing (see _begin_level). An enemy the PLAYER rebuilt IS
        # saved, like the block it is (it has no plan index; see
        # Game.is_level_enemy).
        "grid": [_serialize_item(b) for b in game.grid.values()
                 if not (getattr(b, "is_enemy", False)
                         and getattr(b, "plan_index", None) is not None)
                 and not getattr(b, "is_level_prop", False)],
        # Laying the cast out RESETS every enemy to its whole share of health
        # (see Game._place_level_enemies), but a run is saved BETWEEN its rolls
        # now, so the damage the run has already done is saved on its own — keyed
        # by PLAN INDEX, the enemy's identity, which survives the player moving
        # it (see Game._level_enemy_hp / _restore_level_enemy_hp).
        "level_enemy_hp": {str(index): float(hp) for index, hp
                           in game._level_enemy_hp().items()},
        # The LEVEL's own structures are not saved either: the level being played
        # puts them back on their own squares every time it is laid out (see
        # Game._place_level_structures), exactly like its props and its enemies.
        "shop": [_serialize_item(i) for i in game.shop.items
                 if not getattr(i, "is_level_structure", False)],
        # The modifiers those structures were dealt (see
        # _serialize_level_structure_modifiers): the layout replays them so a
        # load cannot reroll a normal structure into a diamond one.
        "level_structure_modifiers": _serialize_level_structure_modifiers(game),
        # The pack the player is choosing from, if any (it has already left the
        # shelf, so it is saved on its own — see Game.open_pack).
        "open_pack": (_serialize_item(game.open_pack)
                      if game.open_pack is not None else None),
        # The structures the Hoard whole card is pinning, as the BOARD SQUARES
        # they stand on (see main.Game.hold_key): the structures themselves are
        # already in the key above, so this is what keeps them hoarded through a
        # load rather than merely on the board.
        "shop_locked": [int(slot) for slot in game.shop.locked],
        "component_purchases": [[k, v, c] for (k, v), c in game.component_purchases.items()],
        # Fragile Breaks (Wrecking Ball) permanent bonuses, one per unit scorer
        # (chips/mult add; the xMult bonus is a multiplicative factor).
        "wrecking_bonus": [[int(s), game.wrecking_bonus[s]]
                           for s in game.wrecking_bonus],
        # Tesseract's permanent reroll bonus: an xMult factor (starts at 1.0).
        "tesseract_bonus": game.tesseract_bonus,
        # Spirit tokens: each is a whole kept block plus the runs it has left
        # (None = permanent, a v2 Spirit), stored as an item dict so the block
        # comes back exactly as it was (see _serialize_item).
        "tokens": [{"block": _serialize_item(t.block),
                    "runs_left": (None if t.runs_left is None
                                  else int(t.runs_left))}
                   for t in game.tokens],
        "shred_points": game.shred_points,
        "rubble_points": game.rubble_points,
        "free_rerolls": game.free_rerolls,
        "option_points": game.option_points,
        # The two permanent gifts the "do nothing" actions hand over: Inaction's
        # banked uses (every INACTION_USES_PER_ENERGY of them buys a point of run
        # energy — see Game.max_energy) and the extra items every run's hand
        # holds (see Game.hand_size). Both are permanent for the game.
        "inaction_used": game.inaction_used,
        "foresight_draws": game.foresight_draws,
        # The energy Packed has banked for the next roll (user request: "make
        # the 'packed' scorer give the player 1 extra energy on the next roll"):
        # a roll in flight when the save was written still owes it.
        "next_roll_energy": int(getattr(game, "next_roll_energy", 0)),
        # Whether the player has ever sold a card. Not a run or trial effect:
        # the Deal breaker trial's gag checks it (see Game._deal_breaker_gags),
        # so keeping it in the save is what stops a reload from gagging a board
        # the player has already freed.
        "card_sold": game.card_sold,
        # Odyssey's banked items, as whole items (see _serialize_item), in the
        # order they were put away: they are out of the inventory until the run
        # they are waiting out is continued, so a save has to keep them.
        "inaccessible": [_serialize_item(i) for i in game.inaccessible],
        # Action bonuses (see Game._action_mass_production / _action_brainstorm
        # / _action_grace): Mass production's factor for the run being played
        # and its permanent one, Brainstorm's reroll-price factor, and the
        # xMult Grace banked for that run.
        "resource_gain_mult": game.resource_gain_mult,
        "resource_gain_bonus": game.resource_gain_bonus,
        "reroll_discount": game.reroll_discount,
        "run_xmult_bonus": game.run_xmult_bonus,
        "marble_type": game.marble_type,
        # The marble TRAY (see Game.marbles_owned) and the marble loaded in the
        # slots, in the order the player got them: a save that did not keep them
        # would restock the tray every load — which is exactly the "one marble
        # for the whole game" the tray replaced.
        "marbles_owned": [int(t) for t in getattr(game, "marbles_owned", [])],
        "hole_marble": (None if getattr(game, "hole_marble", None) is None
                        else int(game.hole_marble)),
        # What the run's earlier rolls already banked, and how many marbles it has
        # spent (a roll reset hands its own back, see Game.reset_roll).
        "score_banked": float(getattr(game, "score_banked", 0.0)),
        "roll_marbles_spent": [int(t) for t in
                               getattr(game, "roll_marbles_spent", [])],
        "upgrades_enabled": game.upgrades_enabled,
        # The MODE this save plays (see components.Mode): an endless save reads
        # it back to know that a run is a random wave rather than an authored
        # level, and every save written before the picker existed reads as
        # adventure.
        "mode": int(getattr(game, "mode", DEFAULT_MODE)),
        # The save's typed/generated master seed and the exact random streams
        # it is currently at, so a seeded run is reproducible and a load
        # continues the same stream.
        "seed": getattr(game, "seed", None),
        "rng_state": (_serialize_rng_state(random)
                      if getattr(game, "seed", None) is not None else None),
        "run_seed": int(getattr(game, "run_seed", 0)),
        "run_rng_state": (_serialize_rng_state(game.run_rng)
                          if getattr(game, "seed", None) is not None
                          and hasattr(game, "run_rng") else None),
        # The rate the HEIGHT rule pays at (see Game.height_factor): each row a
        # block stands above the START block is worth this much of its
        # magnitudes. A new game starts it at HEIGHT_MAGNITUDE_MULTIPLIER and
        # only something that raises it writes a different number, so a save has
        # to keep it — and a save from before the rule reads the starting value.
        "height_magnitude_multiplier": float(
            getattr(game, "height_magnitude_multiplier",
                    HEIGHT_MAGNITUDE_MULTIPLIER)),
        # The wave this run of an endless save plays: its random structures and
        # enemies, as [value, dx, dy] entries (see Game._roll_endless_plan). A
        # load deals the SAME wave, so the random layout cannot be rerolled by
        # saving and reloading; an adventure save stores None.
        "endless_plan": (dict(game.endless_plan)
                         if getattr(game, "endless_plan", None) else None),
        "game_over": game.game_over,
        "game_won": game.game_won,
        "game_perfect": game.game_perfect,
        "continue_past_game_over": game.continue_past_game_over,
        "score_chips": game.score_chips,
        "score_mult": game.score_mult,
        "last_run_cash_gained": game.last_run_cash_gained,
        # Where that cash came from (base/interest/score/cards/scorers), shown
        # when the player hovers the shop's cash readout.
        "last_run_cash_breakdown": dict(getattr(game, "last_run_cash_breakdown", {})),
        # The dynamic board's unlocked squares (which parts of the board the
        # marble can reach) persist, so a partially-locked board stays locked
        # after a save/load instead of snapping back to fully unlocked.
        "unlocked_cells": [list(c) for c in game.unlocked_cells],
        # Board Units still in hand (each buys one locked square) persist too.
        "board_units": game.board_units,
        # The energy the tools have left THIS RUN: a load is not a new run, so it
        # must not hand back what the run has already spent (see reset_run for
        # the refill). Tinkerer's free use is part of the same budget, so whether
        # it has been spent rides with it.
        "energy": game.energy,
        "tinkerer_used": bool(getattr(game, "tinkerer_used", False)),
        # Which LEVEL the game is on, how many of its enemies this level has
        # already seen off (see components.LEVELS), how many it owes in all, and
        # which cast entries the player has SETTLED — killed, or taken apart and
        # still holding the parts (see Game.enemies_owed / spent_enemies). The
        # debt is what a level is cleared against, so it has to ride through a
        # save: a disassembled enemy must not come back with the load, nor must
        # the level forget that it is still owed a kill.
        "level_number": game.level_number,
        "enemies_defeated": game.enemies_defeated,
        "level_enemies_required": game.level_enemies_required,
        "spent_enemies": sorted(getattr(game, "spent_enemies", ())),
        # ...and which of those the player TOOK APART. A killed foe comes back
        # when the run is reset, one in the player's hands as parts does not (see
        # Game._restore_enemy_cast), so the two have to be told apart through a
        # load as well.
        "stripped_enemies": sorted(getattr(game, "stripped_enemies", ())),
        # The structures this level visit has already spent, as
        # [value, plan entry, x, y]: a structure the player opened stays opened
        # through a save and load instead of being dealt again (see
        # Game.spent_structures). The PLAN ENTRY is what the level's next layout
        # pass matches, so a structure opened after the player moved it is not
        # dealt again at the square the level authored for it.
        "spent_structures": [list(entry) for entry in
                             sorted(getattr(game, "spent_structures", ()))],
        # Picky's permanent structures: how many the player has banked, which
        # random structure each one is standing as this run, and which of them
        # this level visit has already spent (user request: "a permanent new
        # random structure generated every run"). The count is permanent, the
        # values are this run's roll, and the spent ones stay gone (see
        # Game.bonus_structures / _place_bonus_structures).
        "bonus_structures": getattr(game, "bonus_structures", 0),
        "bonus_structure_values": list(
            getattr(game, "bonus_structure_values", ())),
        "spent_bonus_structures": sorted(
            getattr(game, "spent_bonus_structures", ())),
        # The level's plan entries the player has REROLLED, as [index, value]:
        # the layout deals what the reroll made of a structure, so a load does
        # not quietly undo one (see Game.structure_rerolls).
        "structure_rerolls": [[index, value] for index, value in
                              sorted(getattr(game, "structure_rerolls",
                                             {}).items())],
    }


def _replace_file(source, target, attempts=5):
    """``os.replace`` retried, because Windows can hold a file open a moment.

    The folder is cloud-synced: the sync client, a virus scanner or another
    handle on the file makes the replace fail with PermissionError for a moment
    and then succeed. A save must ride that out rather than be abandoned.
    """
    for attempt in range(attempts):
        try:
            os.replace(source, target)
            return True
        except PermissionError:
            if attempt == attempts - 1:
                return False
            time.sleep(0.01 * (attempt + 1))
    return False


def _write_slot(slot, data):
    """Write a slot atomically, keeping the save it replaces as its backup.

    The JSON is built BEFORE the disk is touched (a value that cannot be
    serialized used to truncate the save first and then raise, leaving an empty
    file where the run was), it is written to a `.tmp` beside the slot, flushed
    to the platter and then REPLACED onto the slot — so the file the game reads
    is always a whole save, never half of one.

    The save that is being replaced becomes the slot's `.bak` in the same step,
    which is what lets a read answer a reversed or half-written file with the
    newest good copy (see _read_slot). Returns True when the save landed.
    """
    path = _slot_file_path(slot)
    backup = _slot_backup_path(slot)
    temp = path + ".tmp"
    try:
        text = json.dumps(data, indent=2)
    except (TypeError, ValueError):
        return False
    try:
        player_paths.ensure_parent(path)
        with open(temp, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        if os.path.exists(path):
            # Best effort: the backup is a rescue copy, not a promise. If it
            # cannot be made the new save still has to land.
            _replace_file(path, backup)
        if not _replace_file(temp, path):
            # The new save never landed, and the old one is in the backup: the
            # slot still reads as it did before this write.
            return False
        _forget_slot(slot)
        return True
    except OSError:
        return False
    finally:
        if os.path.exists(temp):
            try:
                os.remove(temp)
            except OSError:
                pass


def save_game(game, announce=True):
    """Write the game's state to its active slot (the P key).

    ``announce`` is cleared by the AUTOSAVE (see Game._tick_autosave): the
    autosave is not something the player did, and a "Saved to slot N" message
    every 30 seconds would sit over the shop. A FAILED save speaks either way:
    silence is how a player loses an evening without noticing.

    A game with no slot chosen writes nothing. It used to fall back to slot 1,
    which is a run the player never picked to overwrite.
    """
    slot = game.save_slot
    if slot is None:
        if announce:
            game._set_shop_message(
                "No save slot chosen — pick one on the title screen")
        return False
    ensure_saves()
    data = _save_data(game)
    data[SAVE_STAMP_KEY] = time.time()
    if not _write_slot(slot, data):
        game._set_shop_message(
            f"Could not write slot {slot} — the save before it is untouched")
        return False
    if announce:
        game._set_shop_message(f"Saved to slot {slot}")
    return True


def load_slot(game, slot):
    """Load the given slot's saved run (1-based), or start fresh if empty.

    A slot whose file will not parse is REFUSED, not started over: the player
    may be able to rescue that file by hand, and the one thing a load must never
    do is replace a damaged save with a brand-new game. Returns True when the
    slot is usable (loaded or fresh), False when it was refused.
    """
    status = _slot_status(slot)
    if status == SLOT_DAMAGED:
        game._set_shop_message(
            f"Slot {slot}'s save file is damaged — it was left alone")
        return False
    data = _read_slot(slot)
    if data is None or not _is_save(data):
        start_new_game_in_slot(game, slot)
        return True
    _load_save_data(game, data, slot)
    return True


def _load_save_data(game, data, slot):
    """Restore a saved game state (a slot's dict) into the given Game."""
    seed = data.get("seed")
    game.seed = seed
    game.seed_text = ""
    game.reset_game()  # a clean base; every field below is overwritten
    game.save_slot = slot
    # The board's unlocked squares and Board Units in hand persist (a loaded
    # save keeps the board exactly as it was locked/unlocked). Old saves made
    # before the dynamic board have no such key, so they keep reset_game's
    # fully-unlocked default. reset_game (above) just wiped the wall cache, so
    # mark it dirty to rebuild around the restored locked squares.
    cells = data.get("unlocked_cells")
    if cells is not None:
        game.unlocked_cells = {tuple(c) for c in cells}
        game._board_walls_dirty = True
    game.board_units = data.get("board_units", 0)
    # A save written before energy existed reads as a full bar, and a corrupt
    # count can never leave the player owing energy. The count is NOT capped to
    # the budget, because a bar above it is legal (user request: "The player can
    # have a higher current energy than their max energy"). The BUDGET
    # is not saved: it is derived from the player's Battery cards (see
    # Game.max_energy), so it is read here from the game itself.
    game.energy = max(0, int(data.get("energy", game.max_energy)))
    # A save from before Tinkerer has no flag to read, and a run that has not
    # used a tool still owes its free use — which is what False means here.
    game.tinkerer_used = bool(data.get("tinkerer_used", False))
    # The bar's two records are read BEFORE the purse, so the purse's own setter
    # (which raises the cash record as it is written) starts from the save's own
    # number rather than from a fresh game's. A save from before the records
    # existed reads them as "as much as it holds now" — the honest answer, since
    # nothing tells us the player ever held more.
    game.max_cash_held = max(0, int(data.get("max_cash_held",
                                             data.get("cash", game.cash))))
    game.max_last_run_cash_gained = max(0, int(data.get(
        "max_last_run_cash_gained", data.get("last_run_cash_gained", 0))))
    game.max_roll_score = max(0.0, float(data.get("max_roll_score", 0.0)))
    game.total_rerolls_used = max(0, int(data.get("total_rerolls_used", 0)))
    game.collection_discoveries = max(0, int(data.get(
        "collection_discoveries", 0)))
    game.blocks_triggered = max(0, int(data.get("blocks_triggered", 0)))
    game.items_obtained = max(0, int(data.get("items_obtained", 0)))
    game.items_sold = max(0, int(data.get("items_sold", 0)))
    game.total_marbles_spent = max(0, int(data.get("total_marbles_spent", 0)))
    game.highest_row_reached = max(0, int(data.get("highest_row_reached", 0)))
    game.structures_opened = max(0, int(data.get("structures_opened", 0)))
    game.cash = data.get("cash", game.cash)
    game.run_number = data.get("run_number", 0)
    game.round_index = data.get("round_index", 0)
    game.run_in_round = data.get("run_in_round", 0)
    game.required_score = data.get("required_score", game.required_score)
    game.target_forced = bool(data.get("target_forced", False))
    # The lazily-grown required-score schedule persists so a loaded game
    # continues the same targets. reset_game (called above) clears it first;
    # a save that predates the schedule starts from the game's opening target.
    REQUIRED_SCORES[:] = data.get("required_scores", [REQUIRED_SCORE_START])
    game.run_results = list(data.get("run_results", []))
    game.runs_cleared = data.get("runs_cleared", sum(game.run_results))
    game.failed_runs = data.get("failed_runs", len(game.run_results) - sum(game.run_results))
    game.game_over = data.get("game_over", False)
    game.game_won = data.get("game_won", False)
    game.game_perfect = data.get("game_perfect", False)
    game.continue_past_game_over = data.get("continue_past_game_over", False)
    game.score_chips = data.get("score_chips", 1)
    game.score_mult = data.get("score_mult", 1)
    # The MODE and, for an endless save, the wave its current run plays. Both
    # are restored BEFORE the level is laid out below, because `current_level`
    # reads them to know what this run's layout IS (see Game._endless_level).
    game.mode = int(data.get("mode", DEFAULT_MODE))
    # The HEIGHT rule's rate rides with the game (see Game.height_factor); a save
    # from before the rule reads the value every new game starts at. The
    # per-block FACTORS are derived, not saved — the layout below re-reads them.
    game.height_magnitude_multiplier = float(
        data.get("height_magnitude_multiplier", HEIGHT_MAGNITUDE_MULTIPLIER))
    game.endless_plan = data.get("endless_plan") or None
    game._endless_level_cache = None
    game.level_number = data.get("level_number", None)
    # The structures this level visit has already spent (see
    # Game.spent_structures): restored BEFORE the level is laid out below, so
    # the layout does not hand them out again. An entry written by an older save
    # is [value, x, y] — it names no plan entry, so it is read as -1 and matches
    # by its square alone (see Game._structure_is_spent).
    spent_structures = set()
    for entry in data.get("spent_structures") or ():
        entry = tuple(int(part) for part in entry)
        if len(entry) == 3:
            value, x, y = entry
            entry = (value, -1, x, y)
        spent_structures.add(entry)
    game.spent_structures = spent_structures
    # What the player REROLLED into what, restored for the same reason and in
    # the same place: the level is laid out below, and its plan must deal the
    # structures the player turned them into.
    game.structure_rerolls = {int(index): int(value) for index, value in
                              data.get("structure_rerolls") or ()}
    game.enemies_defeated = data.get("enemies_defeated", 0)
    # The cast this level owes, and the entries already settled. A save written
    # before the debt existed owes its level's whole cast (the level is laid out
    # below, so its spawn list is known here).
    game.level_enemies_required = data.get(
        "level_enemies_required", len(game.current_level().enemy_spawns))
    game.spent_enemies = {int(index) for index in
                          data.get("spent_enemies") or ()}
    # A save written before the two were told apart treats every settled entry as
    # TAKEN APART: that way a reset can never deal a foe again while the save also
    # holds the parts it was made of (see Game._restore_enemy_cast).
    game.stripped_enemies = ({int(index) for index in data["stripped_enemies"]}
                             if "stripped_enemies" in data
                             else set(game.spent_enemies))
    game.last_run_cash_gained = data.get("last_run_cash_gained", 0)
    # The record follows the number it belongs to (see note_last_run_cash), so a
    # loaded save can never print a run's earnings above its own bar's cap.
    game.max_last_run_cash_gained = max(game.max_last_run_cash_gained, game.last_run_cash_gained)
    game.last_run_cash_breakdown = dict(data.get("last_run_cash_breakdown", {}))
    game.current_trial = data.get("current_trial")
    # The second trial of a difficulty-5 run (an older save has none).
    game.second_trial = data.get("second_trial")
    game.component_purchases = {}
    for k, v, c in data.get("component_purchases", []):
        game.component_purchases[(k, v)] = c
    # Fragile Breaks (Wrecking Ball) permanent bonuses persist across saves:
    # chips/mult are added, xMult is a factor that multiplies (starts at 1.0).
    game.wrecking_bonus = {Scorer.CHIPS_ADD: 0, Scorer.MULT_ADD: 0,
                           Scorer.MULT_MUL: 1.0}
    for _s, _v in data.get("wrecking_bonus", []):
        game.wrecking_bonus[int(_s)] = _v
    # Tesseract's permanent reroll bonus persists too (a factor; 1.0 when the
    # save predates the card).
    game.tesseract_bonus = data.get("tesseract_bonus", 1.0)
    # Spirit tokens persist: each keeps the whole block it was made from, so a
    # save from before tokens stored their block (a plain [scorer, amount,
    # shape, effects, x, y, runs_left] list) is read back into one.
    game.tokens = []
    for entry in data.get("tokens", []):
        if isinstance(entry, dict):
            game.tokens.append(ScorerToken(
                _deserialize_item(entry["block"]),
                runs_left=entry.get("runs_left")))
            continue
        _s, _a, _sh, _ef, _x, _y, _runs = entry
        game.tokens.append(ScorerToken(
            Block(_x, _y, shape=_sh, effect=Effect.NONE, scorer=_s,
                  scorer_amount=_a, effects=_ef),
            runs_left=None if _runs < 0 else _runs))
    # Resource points from Shreds/Rubble/Picky scorers persist too, as do free
    # rerolls (granted by Fresh). Legacy keys are ignored: part_points from
    # before Parts granted components directly, and idea_points from the Ideas
    # scorer (out of the game — user request: "remove the "ideas" scorer"). Picky's
    # reward is now a permanent STRUCTURE generated every run (user request), so
    # a save that still counts "bonus shop slots" has them carried over as
    # structures: the reward changed shape, not the points spent on it.
    game.shred_points = data.get("shred_points", 0)
    game.rubble_points = data.get("rubble_points", 0)
    game.free_rerolls = data.get("free_rerolls", 0)
    game.option_points = data.get("option_points", 0)
    game.bonus_structures = data.get(
        "bonus_structures", data.get("bonus_slots", 0))
    game.bonus_structure_values = [int(value) for value in
                                   data.get("bonus_structure_values") or ()]
    game.spent_bonus_structures = {int(index) for index in
                                   data.get("spent_bonus_structures") or ()}
    # The permanent gifts persist (Inaction's uses and the items Foresight
    # draws); a save written before any of them existed simply has none of them.
    game.inaction_used = data.get("inaction_used", 0)
    game.foresight_draws = data.get("foresight_draws", 0)
    # The energy Packed banked for the next roll rides with the run (see
    # Game._pay_next_roll_energy). Nothing is owed as ALREADY PAID: the roll a
    # save interrupts is not the roll a load replays (R has nothing to reset
    # after a load — see _load_save_data's _roll_undo).
    game.next_roll_energy = int(data.get("next_roll_energy", 0) or 0)
    game.roll_energy_paid = 0
    # A sale recorded before the save keeps the Deal breaker trial beaten, so a
    # save written before the record existed just reads as "never sold".
    game.card_sold = data.get("card_sold", False)
    # The action bonuses above: a save written before they existed reads as an
    # untouched game (no factor, full reroll price, no banked xMult).
    game.resource_gain_mult = data.get("resource_gain_mult", 1.0)
    game.resource_gain_bonus = data.get("resource_gain_bonus", 1.0)
    game.reroll_discount = data.get("reroll_discount", 1.0)
    game.run_xmult_bonus = data.get("run_xmult_bonus", 0.0)
    # The marble type chosen for this save (one per save).
    game.marble_type = data.get("marble_type", 0)
    # The marble TRAY, the marble in the front slot and what the run's earlier rolls
    # banked. A save written before the tray existed owns the save's marbles —
    # the one marble the game used to give the whole save (MARBLE_START_COUNT
    # copies of its chosen type) — so an old save keeps playing exactly as it did.
    owned = data.get("marbles_owned")
    if owned is None:
        game.marbles_owned = [int(game.marble_type)] * MARBLE_START_COUNT
    else:
        game.marbles_owned = [int(t) for t in owned]
    hole = data.get("hole_marble")
    game.hole_marble = None if hole is None else int(hole)
    game.score_banked = float(data.get("score_banked", 0.0))
    game.roll_marbles_spent = [int(t) for t in
                              (data.get("roll_marbles_spent") or [])]
    game.run_started = bool(data.get("run_started", False))
    game._roll_undo = None
    game._roll_undo_done = False
    game.roll_undo_blocked = None
    game.roll_undone = []
    game.roll_marble = data.get("roll_marble")
    # The column is a VIEW of the tray (see Game.sync_marble_column), so it is
    # refilled from what the save restored — and an empty front slot is filled
    # from the tray, so the marble the save's last roll left waiting is ready for
    # T again.
    game.sync_marble_column()
    # The save's difficulty (see Difficulty): how many of a round's runs play a
    # trial and how fast the required score grows. A save written before the
    # difficulty existed reads as the game's original balance.
    game.difficulty = data.get("difficulty", DEFAULT_DIFFICULTY)
    # Whether the permanent upgrade effects apply to this save's runs.
    game.upgrades_enabled = data.get("upgrades_enabled", True)
    # The trial's applied effects re-apply when a run starts, so the state they
    # derive is cleared here. The DECIDED picks they derive from are not: a
    # trial decides every random choice it makes once for the run (see
    # main.Game._roll_trial_decision) and then replays it, so dropping the
    # decision on load would be a free reroll. It is restored below, once the
    # save's cards are back (a Shuffled order is stored as card-area slots and
    # has to be pointed at the rebuilt cards). A SEEDED save restores its run
    # seed and exact RNG state, so replaying and loading the seed keep the same
    # stream; an older unseeded save keeps the original behaviour of drawing a
    # fresh run seed. The rewards an item already rolled are not dropped either:
    # a Random/Lucky block, card or Spirit token carries its own outcome through
    # the save (see _serialize_random_rolls), so loading is never a reroll of a
    # reward the player could already see.
    game.trial_debuffed_blocks = set()
    game.disabled_card = None
    game.trial_fragile_blocks = set()
    game.trial_marble_weight = 1.0
    # Nothing of the deal-breaker gag is cleared here on purpose: whether the
    # player has sold a card is restored from the save (see card_sold, restored
    # with the other permanent gains), so a load cannot re-gag a board a sale
    # has already freed.
    game.trial_gravity_dir = None
    for card in game.cards:
        card.flipped = False
    game.trial_decision = None
    if seed is None:
        # Older saves have no master seed: keep their original behaviour of
        # rolling a fresh in-play seed on load.
        game.run_seed = random.randrange(1 << 31)
        game.run_rng = random.Random(game.run_seed)
    else:
        saved_run_seed = data.get("run_seed")
        if saved_run_seed is None:
            saved_run_seed = random.Random(
                f"{seed}:run:{game.run_number}").randrange(1 << 31)
        game.run_seed = int(saved_run_seed)
        game.run_rng = random.Random(game.run_seed)
        _restore_rng_state(game.run_rng, data.get("run_rng_state"))
    game.touch_shape_counts = {}
    game.touch_effect_counts = {}
    game.touch_scorer_counts = {}
    # Rebuild the owned/shop collections from the save. The toolbox comes back
    # as it was left: the part the panel was showing, and the stash behind it
    # (a save written before the inventory was unbounded has no stash).
    game.toolbox.items = [_deserialize_item(d) for d in data.get("toolbox", [])]
    game.toolbox.stash = [_deserialize_item(d)
                          for d in data.get("toolbox_stash", [])]
    game.selection = []
    # Odyssey's banked items come back before anything asks the toolbox for
    # room (see Game._return_inaccessible), and a save written before the card
    # existed banks nothing.
    game.inaccessible = [_deserialize_item(d) for d in data.get("inaccessible", [])]
    # A save written while the Board Unit was still a shelf OFFER drops that
    # offer: it is a top-bar button now (see BOARD_UNIT_BUTTON_RECT).
    game.shop.items = [_deserialize_item(d) for d in data.get("shop", [])
                       if d.get("kind") != "unit"]
    game.cards = [_deserialize_item(d) for d in data.get("cards", [])]
    game.actions = [_deserialize_item(d) for d in data.get("actions", [])]
    # The game-over screen's kept-for-next-game picks point at the same owned
    # items the deck overlay shows, matched back by their saved uid.
    kept_entries = data.get("kept_for_next_game") or []
    if kept_entries:
        owned_by_uid = {item_uid(item): item for item in game.owned_items()}
        game.kept_for_next_game = [
            owned_by_uid[entry["uid"]]
            for entry in kept_entries
            if (isinstance(entry, dict)
                and entry.get("uid") in owned_by_uid)
        ]
    # The energy a save holds is read again now that the Battery cards are back:
    # the budget is derived (see Game.max_energy), so a save from before energy
    # existed deserves the bar it now has rather than the base 3. The count is
    # never capped to the budget — a bonus that pushed the bar past it is the
    # player's to keep (user request: "The player can have a higher current
    # energy than their max energy").
    game.energy = max(0, int(data.get("energy", game.max_energy)))
    game.max_energy_held = max(
        int(data.get("max_energy_held", game.energy)), int(game.energy))
    # The Tinkerer card's free use is part of the same budget, so a load is not
    # a re-arm either (see Game.reset_run, which refills both together).
    game.tinkerer_used = bool(data.get("tinkerer_used", False))
    # The shelf's CELLS belong to the layout rather than to the save: re-seat the
    # offers the save hands back, so a save written under a different shelf — an
    # older one, or one whose offers all sat in a single row — cannot bring
    # offers back in cells this layout does not have, drawn over the cash header
    # or past the panel's edge (see Shop.reseat).
    reseated = game.shop.reseat()
    # Hoard's pins are item uids, so they come back once the items themselves
    # are restored. Older saves stored board cells instead; map those to the
    # item standing there if one still is. The pins are clipped once the cards
    # are back, so a pin can never outlive the Hoard that pays for it (see
    # Game.shop_lock_cap / Game.hold_key).
    owned_by_cell = {game.item_cell(item): item for item in game.owned_items()}
    held = []
    for slot in data.get("shop_locked", []):
        if isinstance(slot, int):
            held.append(slot)
        elif isinstance(slot, (list, tuple)) and len(slot) == 2:
            cell = reseated.get((int(slot[0]), int(slot[1])),
                                (int(slot[0]), int(slot[1])))
            item = owned_by_cell.get(cell)
            if item is not None:
                held.append(game.hold_key(item))
    game.shop.locked = held
    game._clip_shop_locks()
    # A pack the player was choosing from comes back open, with the options it
    # had left (it is saved on its own — see Game.open_pack).
    open_pack = data.get("open_pack")
    game.open_pack = _deserialize_item(open_pack) if open_pack else None
    # The SHOP structure's counter is not saved: walking up to a shop is a build
    # phase thing, and its offers belong to the structure that is spent once it
    # opens (see Game.open_shop), so a load comes back with the counter shut.
    game.shop_open = False
    game.shop_offers = []
    game.grid = {}
    for d in data.get("grid", []):
        block = _deserialize_item(d)
        game.grid[(block.x, block.y)] = block
    # A placed block and the inventory item it came from are one existence (see
    # main._place_block_at): point each restored block back at its item, so
    # erasing it makes that same item placeable again instead of refunding a
    # second copy. An item whose square holds no block any more (a save from
    # before the two were linked) simply comes back unplaced.
    for item in game.toolbox.every_item():
        cell = getattr(item, "placed_cell", None)
        block = game.grid.get(tuple(cell)) if cell else None
        if block is not None:
            block.source_item = item
        else:
            item.placed_cell = None
    # The decided trial picks come back now that the items above exist: a
    # Shuffled order is stored as card-area slots and is resolved against the
    # loaded cards here (see _restore_trial_decision).
    game.trial_decision = _restore_trial_decision(data, game)
    # Pairing numbers (Key/Lock and Portal) are handed out by a counter that
    # lives in the running game while the numbers themselves live in this save,
    # so the loaded board claims its numbers before any new pair is built:
    # otherwise a pair bought after a reload reuses a number the save already
    # has and one key opens the locks of two different pairs (see
    # Game._adopt_pairing_numbers).
    game._adopt_pairing_numbers()
    # A loaded game starts in the build state: no active run.
    game.marbles = []
    game.run_active = False
    game.run_complete = False
    game.run_cleared = False
    game.awaiting_after_run = False
    game.run_time = 0.0
    game.directors_cut_timer = 0.0
    game.directors_cut_fired = False
    game.assigned_toolbox_indexes = {}
    game._clear_toolbox_selection()
    # The level being played is laid out NOW, in the build phase (user request:
    # "load the level beforehand ... so that the level does not appear to change
    # randomly"): a save deliberately does not store the level's props, enemies
    # or structures, so they are put back on their own squares here — before the
    # items are laid out below, so nothing lands on them. No BALL PACK is dealt:
    # a load is not a run start, and the packs the save already held come back
    # with the items below (see _serialize_item).
    _restore_level_structure_modifiers(game, data)
    game._begin_level(deal_pack=False)
    game._pending_structure_modifiers = {}
    # ...with the DAMAGE the run had already done put back on: the layout pass
    # above healed the cast, and a save taken between a run's rolls has to
    # resume a half-fought level rather than a fresh one (see
    # Game._restore_level_enemy_hp).
    game._restore_level_enemy_hp(data.get("level_enemy_hp") or {})
    # Items only ever stand on UNLOCKED squares (see ensure_board_cells), so the
    # loaded layout is re-made: a save whose board was locked down again — or one
    # whose items sat where this layout cannot put them — comes back with every
    # item on a square the player can reach.
    game.ensure_board_cells()
    # The DECK button reports how many items this run DREW (see
    # Game.drawn_items). A save does not record the draw itself, so the loaded
    # board stands in for it: at most a run's hand (Game.hand_size, which
    # Foresight widens) of items that are not always on the board.
    game.deck_drawn = [item for item in game.hand_items()
                       if not game._stays_out_of_the_deck(item)][:game.hand_size]
    # The board's view: the save's HOME view is what the save carries (an older
    # save has none, which is the view a brand-new game opens on — see
    # Game.home_camera), and a load starts the player there.
    home = data.get("home_camera") or (0, 0)
    game.home_camera = (int(home[0]), int(home[1]))
    game.home_zoom = float(data.get("home_zoom", ZOOM_DEFAULT))
    game.go_home()
    if seed is not None and not _restore_rng_state(random, data.get("rng_state")):
        random.seed(seed)


def _delete_slot_files(slot):
    """Remove a slot's save AND its backup, so a wipe cannot be undone.

    Both files have to go: the backup is a whole run (see _read_slot), so
    deleting only the save would leave the slot reading as if the wipe had
    never happened.
    """
    for path in (_slot_file_path(slot), _slot_backup_path(slot)):
        if os.path.exists(path):
            try:
                os.remove(path)
            except OSError:
                pass
    _forget_slot(slot)


def wipe_slot(game, slot):
    """Delete a slot's save and start a brand-new game in it."""
    _delete_slot_files(slot)
    start_new_game_in_slot(game, slot)


def _normalize_seed_text(text):
    """The typed seed, trimmed and capped; blank stays blank."""
    value = "" if text is None else str(text).strip()
    return value[:SEED_MAX_LENGTH]


def _random_seed_text():
    """A fresh random seed for a new save left blank."""
    return str(random.randrange(1 << 31))


def _resolve_seed_text(text):
    return _normalize_seed_text(text) or _random_seed_text()


def _serialize_rng_state(rng):
    """A JSON-safe snapshot of a random.Random/module random state."""
    version, internal, gauss = rng.getstate()
    return {"version": int(version), "state": [int(v) for v in internal],
            "gauss": gauss}


def _restore_rng_state(rng, state):
    """Restore a snapshot from _serialize_rng_state; False if unusable."""
    if not isinstance(state, dict):
        return False
    try:
        rng.setstate((int(state["version"]),
                      tuple(int(v) for v in state["state"]),
                      state.get("gauss")))
    except (KeyError, TypeError, ValueError):
        return False
    return True


def start_new_game_in_slot(game, slot, seed=None):
    """Start a fresh game assigned to the given slot (no save written yet).

    The MODE the new-save screen picked is kept: ``reset_game`` clears it (a
    plain Game is an adventure), so the choice is put back before the board is
    laid out — the first thing an endless save must do is deal a random wave
    rather than level 1 (see Game._reset_board_to_start / Game._endless_level).

    The DIFFICULTY the screen picked is handed to ``reset_game``, which deals
    the opening run's trials AT that difficulty: a difficulty-5 save has to open
    on the two trials its first level plays (user request: "the first level on
    difficulty 5 has 1 trial, not 2 so fix that"), and a difficulty-3 one on the
    clean run a round opens with (see Game._choose_trial / Game.trials_per_run).

    The new-save screen's SEED text seeds the save's random stream; leaving it
    blank generates a random seed. The chosen seed is stored on the game and in
    the save so the run can be replayed or continued deterministically.
    """
    raw_seed = seed if seed is not None else getattr(game, "seed_text", "")
    seed_value = _resolve_seed_text(raw_seed)
    game.seed = seed_value
    game.seed_text = ""
    random.seed(seed_value)
    kept = list(getattr(game, "kept_for_next_game", None) or [])
    if kept:
        game._prepare_kept_items(kept)
    mode = getattr(game, "mode", DEFAULT_MODE)
    difficulty = getattr(game, "difficulty", DEFAULT_DIFFICULTY)
    game.reset_game(difficulty=difficulty)
    game.mode = mode
    game.endless_plan = None
    game._endless_level_cache = None
    if kept:
        game._restore_kept_items(kept)
    # Every new game begins with the board locked to its starting centered
    # region; buying Board Units unlocks squares. (Starting a NEW game always
    # resets the board to this start — an existing game's unlocked state is
    # only restored when its slot is loaded, not when another game begins.)
    game._reset_board_to_start()
    # The view this save is CREATED with: HOME puts the camera and the zoom
    # back to it (user request: "add a home button below the board square button
    # that sets the position and zoom to what it was when the save was created").
    game.remember_home_view()
    game.save_slot = slot
    game.slot_confirm_index = None
    game.title_screen = False


def begin_new_game_selection(game, slot):
    """Start a brand-new save in ``slot``: clear any existing save and open the
    new-save screen, where the player picks the save's mode and difficulty and
    marble type and whether permanent upgrade effects apply (on by default)."""
    # Wiping a slot from the title screen still honours any items that slot's
    # finished game picked to keep for its next game.
    if (getattr(game, "title_screen", False)
            and not getattr(game, "kept_for_next_game", None)):
        data = _read_slot(slot)
        if isinstance(data, dict):
            game.kept_for_next_game = [
                _deserialize_item(entry)
                for entry in data.get("kept_for_next_game") or ()
                if isinstance(entry, dict)
            ]
    _delete_slot_files(slot)
    game.save_slot = slot
    game.slot_confirm_index = None
    game.title_screen = False
    game.marble_selecting = True
    game.upgrades_enabled = True  # a fresh save defaults to upgrades on
    game.difficulty = DEFAULT_DIFFICULTY  # and to the picker's default level
    game.mode = DEFAULT_MODE  # ...and to the picker's default mode
    game.seed_text = ""  # leave the seed field blank (random seed) by default
    tutorial.ensure_reached("setup")
    game._sync_tutorial_message()


def start_new_game_with_marble(game, marble_type):
    """Start the pending fresh game (in ``game.save_slot``) using the marble type.

    ``start_new_game_in_slot`` resets the game (which turns upgrades back on and
    the mode back to its default, and deals the opening run's trials at the
    difficulty it is given), so the new-save screen's upgrade toggle, mode and
    difficulty picks are put back around it.
    """
    slot = game.save_slot if game.save_slot is not None else 1
    upgrades_enabled = game.upgrades_enabled
    difficulty = game.difficulty
    mode = getattr(game, "mode", DEFAULT_MODE)
    start_new_game_in_slot(game, slot)
    game.marble_type = marble_type
    game.upgrades_enabled = upgrades_enabled
    game.difficulty = difficulty
    game.mode = mode
    game.marble_selecting = False
    tutorial.ensure_reached("roll")
    game._sync_tutorial_message()


def handle_slot_click(game, pos):
    """Route a click on the title screen's save slots (or confirm panel)."""
    if game.slot_confirm_index is not None:
        slot = game.slot_confirm_index + 1
        if slot_load_button_rect().collidepoint(pos):
            if load_slot(game, slot):
                game.title_screen = False  # a loaded game leaves the title screen
                game.slot_confirm_index = None
            # A refused load (a damaged file — see load_slot) leaves the panel
            # open on the message rather than dropping the player into a game
            # that was never loaded.
        elif slot_wipe_button_rect().collidepoint(pos):
            begin_new_game_selection(game, slot)
        elif slot_back_button_rect().collidepoint(pos):
            game.slot_confirm_index = None
        return
    for i in range(SAVE_SLOT_COUNT):
        if slot_rect(i).collidepoint(pos):
            # DAMAGED counts as occupied: this branch DELETES the slot, and a
            # file that failed to parse is not the player's permission to.
            if _slot_status(i + 1) != SLOT_EMPTY:
                game.slot_confirm_index = i
            else:
                begin_new_game_selection(game, i + 1)
            return


def slot_rect(index):
    """The screen rect for a save slot (index 0..5) on the slot screen."""
    cols = 2
    slot_w, slot_h = 280, 100
    gap_x, gap_y = 30, 30
    total_w = cols * slot_w + gap_x
    x0 = (SCREEN_WIDTH - total_w) // 2
    y0 = 180
    col = index % cols
    row = index // cols
    return pygame.Rect(x0 + col * (slot_w + gap_x), y0 + row * (slot_h + gap_y), slot_w, slot_h)


def slot_load_button_rect():
    """The LOAD button on a slot's confirm panel."""
    return pygame.Rect(SCREEN_WIDTH // 2 - 220, 470, 200, 48)


def slot_wipe_button_rect():
    """The WIPE & NEW button on a slot's confirm panel."""
    return pygame.Rect(SCREEN_WIDTH // 2 + 20, 470, 200, 48)


def slot_back_button_rect():
    """The BACK button on a slot's confirm panel."""
    return pygame.Rect(SCREEN_WIDTH // 2 - 90, 560, 180, 36)


def _draw_slot_box(game, index, rect):
    """Draw one save slot's box on the slot-select screen."""
    has = _slot_has_save(index + 1)
    damaged = _slot_status(index + 1) == SLOT_DAMAGED
    data = _read_slot(index + 1)
    # A slot is a button (user request: "spread the button hover/press code to
    # pack options, collection entries, and every button in the start menu"):
    # it brightens under the pointer and darkens while a click is held on it,
    # and its text rides a pixel up or down with the state. Imported here
    # because ui imports this module at import time.
    import ui as _ui
    hovered, pressed = _ui.button_state(rect)
    lift = _ui.button_lift(hovered, pressed)
    if has:
        fill, hover, press = (35, 40, 60), (52, 58, 90), (24, 28, 42)
        border, hover_border = (255, 215, 0), (255, 238, 130)
    elif damaged:
        fill, hover, press = (45, 30, 30), (68, 44, 44), (32, 20, 20)
        border, hover_border = (200, 90, 90), (240, 130, 130)
    else:
        fill, hover, press = (25, 25, 35), (38, 38, 54), (16, 16, 24)
        border, hover_border = (120, 120, 130), (180, 180, 195)
    colour = press if pressed else (hover if hovered else fill)
    pygame.draw.rect(game.screen, colour, rect, border_radius=10)
    pygame.draw.rect(game.screen, hover_border if (hovered or pressed) else border,
                     rect, 4 if (hovered or pressed) else 3, border_radius=10)
    slot_label = game.required_font.render(f"SLOT {index + 1}", True, WHITE)
    game.screen.blit(slot_label, (rect.x + 14, rect.y + 10 + lift))
    if has and data is not None:
        line1 = game.small_font.render(
            f"Round {data.get('round_index', 0) + 1}/{ROUND_COUNT}  "
            f"Run {data.get('run_in_round', 0) + 1}/{RUNS_PER_ROUND}",
            True, (200, 200, 200))
        line2 = game.small_font.render(f"Cash ${data.get('cash', 0)}", True, GREEN)
        mode = Mode.name(int(data.get("mode", DEFAULT_MODE)))
        line3 = game.small_font.render(
            f"{mode}  •  "
            f"Trial: {Trial.name(data['current_trial']) if data.get('current_trial') is not None else 'None'}"
            f"  •  Diff {data.get('difficulty', DEFAULT_DIFFICULTY)}",
            True, (200, 200, 200))
        game.screen.blit(line1, (rect.x + 14, rect.y + 34 + lift))
        game.screen.blit(line2, (rect.x + 14, rect.y + 54 + lift))
        game.screen.blit(line3, (rect.x + 14, rect.y + 74 + lift))
    elif damaged:
        # The file is there but will not parse, so the box must not offer a
        # new game: the slot is left for the player to rescue (see _slot_status).
        hurt = game.tiny_font.render(
            "Save file damaged — click to see it, nothing is deleted",
            True, (230, 160, 160))
        game.screen.blit(hurt, (rect.x + 14, rect.y + 52 + lift))
    else:
        empty = game.tiny_font.render("Empty — click to start a new run", True, (150, 150, 160))
        game.screen.blit(empty, (rect.x + 14, rect.y + 52 + lift))


def _draw_slot_confirm(game, index):
    """Draw the confirm panel for a non-empty slot (LOAD / WIPE & NEW)."""
    overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 200))
    game.screen.blit(overlay, (0, 0))
    panel = pygame.Rect(SCREEN_WIDTH // 2 - 260, 180, 520, 360)
    pygame.draw.rect(game.screen, (30, 30, 45), panel, border_radius=14)
    pygame.draw.rect(game.screen, (255, 215, 0), panel, 3, border_radius=14)
    heading = game.total_font.render(f"SLOT {index + 1}", True, WHITE)
    game.screen.blit(heading, heading.get_rect(center=(panel.centerx, panel.top + 44)))
    data = _read_slot(index + 1)
    if data is not None:
        trial_name = (Trial.name(data['current_trial'])
                      if data.get('current_trial') is not None else 'None')
        # The difficulty line spells its two knobs out rather than the level's
        # full description, which is too wide for the panel.
        level = data.get('difficulty', DEFAULT_DIFFICULTY)
        trials = Difficulty.trials_per_round(level)
        lines = [
            (f"Round {data.get('round_index', 0) + 1}/{ROUND_COUNT}  "
             f"Run {data.get('run_in_round', 0) + 1}/{RUNS_PER_ROUND}"),
            f"Mode: {Mode.name(int(data.get('mode', DEFAULT_MODE)))}",
            f"Cash ${data.get('cash', 0)}",
            f"Runs passed {data.get('runs_cleared', 0)}  •  failed {data.get('failed_runs', 0)}",
            f"Trial: {trial_name}",
            (f"Difficulty {level}: {trials} trial{'' if trials == 1 else 's'} "
             f"a round, {Difficulty.score_growth(level):g}x targets"),
        ]
        y = panel.top + 120
        for line in lines:
            surf = game.font.render(line, True, (220, 220, 220))
            game.screen.blit(surf, surf.get_rect(midtop=(panel.centerx, y)))
            y += 30
    elif _slot_status(index + 1) == SLOT_DAMAGED:
        # LOAD refuses a file that will not parse (see load_slot), so the panel
        # says why and offers the only two honest options: leave it be, or wipe.
        lines = [
            "This save file will not read.",
            "It has been left exactly as it is —",
            "back it up before wiping.",
        ]
        y = panel.top + 130
        for line in lines:
            surf = game.font.render(line, True, (230, 170, 170))
            game.screen.blit(surf, surf.get_rect(midtop=(panel.centerx, y)))
            y += 30
    import ui as _ui
    _ui.draw_button(game, slot_load_button_rect(), "LOAD", (40, 160, 40),
                    (58, 196, 58), (28, 122, 28), border_width=2, radius=0,
                    label_font=game.font)
    _ui.draw_button(game, slot_wipe_button_rect(), "WIPE & NEW", (180, 40, 40),
                    (216, 66, 66), (140, 26, 26), border_width=2, radius=0,
                    label_font=game.font)
    _ui.draw_button(game, slot_back_button_rect(), "BACK", (60, 60, 80),
                    (84, 84, 112), (44, 44, 60), border_width=2, radius=0,
                    label_font=game.small_font)
