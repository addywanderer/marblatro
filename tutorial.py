"""Pip's first-profile tutorial.

A newly created profile starts a short guided introduction, told through the
bottom-left helper text by the game's character (see character.py). Progress is
stored per profile in tutorial.json, so finishing or skipping it is remembered
when that profile is opened again. Existing profiles have no tutorial file and
are left alone.
"""

import json
import os

import player_paths

FILE_PATH = player_paths.default_file("tutorial.json")

# (id, line). Kept short so each line fits the bottom-left speech bubble.
STEPS = (
    ("welcome",
     "Hi! I'm Pip, your marble guide. Let's get you rolling!"),
    ("slot",
     "Pick an empty save slot below to start your first game."),
    ("setup",
     "Choose a mode and difficulty, then press START."),
    ("roll",
     "Place items on the board, then press T to roll a marble. "
     "One marble is one roll."),
    ("tools",
     "Aim a tool at a structure and press S to open it. Tools return to "
     "the deck, and energy refills each roll."),
    ("level",
     "Clear a level's score or its enemies, then press Y to move on. "
     "Each level has one trial."),
    ("farewell",
     "That's the basics! I'll stay down here if you need a hand. Good luck!"),
)
STEP_INDEX = {step_id: index for index, (step_id, _text) in enumerate(STEPS)}
ALL_TEXTS = frozenset(text for _step_id, text in STEPS)
ADVANCE_HINT = "ENTER / CLICK"

_cache = {"path": None, "data": None}


def reset():
    """Forget the cached state (called when the active profile changes)."""
    _cache["path"] = None
    _cache["data"] = None


def _blank():
    return {"active": False, "step": 0, "completed": False}


def _load():
    if _cache["path"] != FILE_PATH:
        reset()
    if _cache["data"] is not None:
        if not _cache["data"].get("active") or os.path.exists(FILE_PATH):
            return _cache["data"]
        reset()
    data = _blank()
    try:
        with open(FILE_PATH, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        if isinstance(loaded, dict):
            data["active"] = bool(loaded.get("active", False))
            data["step"] = max(0, min(len(STEPS), int(loaded.get("step", 0))))
            data["completed"] = bool(loaded.get("completed", False))
    except (OSError, ValueError, TypeError):
        pass
    _cache["path"] = FILE_PATH
    _cache["data"] = data
    return data


def _save(data):
    _cache["path"] = FILE_PATH
    _cache["data"] = data
    folder = os.path.dirname(FILE_PATH)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(FILE_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def start_for_new_profile():
    """Start the tutorial at its first step for a newly created profile."""
    data = {"active": True, "step": 0, "completed": False}
    _save(data)
    return current_text()


def is_active():
    return bool(_load().get("active"))


def is_completed():
    return bool(_load().get("completed"))


def current_step_id():
    data = _load()
    if not data.get("active"):
        return None
    index = int(data.get("step", 0))
    if index >= len(STEPS):
        return None
    return STEPS[index][0]


def current_text():
    step_id = current_step_id()
    if step_id is None:
        return None
    return STEPS[STEP_INDEX[step_id]][1]


def advance():
    """Move one tutorial line forward, completing after the last one."""
    data = _load()
    if not data.get("active"):
        return None
    data["step"] = int(data.get("step", 0)) + 1
    if data["step"] >= len(STEPS):
        data["step"] = len(STEPS)
        data["active"] = False
        data["completed"] = True
        _save(data)
        return None
    _save(data)
    return current_text()


def ensure_reached(step_id):
    """Jump forward to ``step_id`` if the tutorial is active and behind it.

    Used by the real game milestones (starting a save, rolling a marble, moving
    on from a level), so a player who never clicks through the lines still sees
    the right lesson at the moment it matters.
    """
    data = _load()
    if not data.get("active"):
        return False
    target = STEP_INDEX[step_id]
    if int(data.get("step", 0)) >= target:
        return False
    data["step"] = target
    _save(data)
    return True


def finish():
    """End the tutorial for this profile (called when it is skipped/finished)."""
    data = _load()
    data["step"] = len(STEPS)
    data["active"] = False
    data["completed"] = True
    _save(data)
