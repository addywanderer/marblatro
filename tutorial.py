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
    ("score",
     "Each roll's CHIPS x MULT is raised to a power set by DIST SCORE, "
     "TIME SCORE and UNIQUE, then added to TOTAL."),
    ("score_power",
     "That power is 0.5 + half their sum. Go farther, faster and touch "
     "more variety to score higher; reach REQUIRED to clear."),
    ("bar_left",
     "Info bar, left: CASH, LAST RUN, ENERGY, FAILED, LEVEL and ROLL. "
     "Energy pays for tools and refills each roll."),
    ("bar_left_more",
     "FAILED counts lost levels (3 ends the game). LEVEL and ROLL show "
     "which level and marble roll you are on."),
    ("bar_score",
     "Middle boxes: DISTANCE, REQUIRED, TIME, CHIPS, TOTAL and MULT, "
     "with DIST SCORE, TIME SCORE and UNIQUE beneath them."),
    ("bar_score_more",
     "DISTANCE is pixels travelled, TIME is the level's clock; the "
     "bottom factors feed your score power (1.00 is best)."),
    ("bar_trial",
     "The right box is this level's trial: one rule that changes the "
     "whole level. The buttons around it open your menus."),
    ("farewell",
     "That's everything for now! I'll stay down here if you need a hand. "
     "Good luck!"),
)
STEP_INDEX = {step_id: index for index, (step_id, _text) in enumerate(STEPS)}
# Modifier introductions are NOT part of the linear tutorial. Pip only explains
# one when the player actually obtains an item carrying that modifier, and each
# is queued separately so Golden, Diamond and Negative are never introduced all
# at once (user request: "make pip introduce golden, diamond, or negative items
# only when an item with that modifier is obtained, and not introduce all 3 at
# the same time").
MODIFIER_LESSONS = {
    "golden": "Golden doubles an item's magnitudes. Use a Golden tool or "
              "merge two copies to make one.",
    "diamond": "Diamond items are two Goldens merged, for quadruple the base "
               "magnitudes.",
    "negative": "Negative is a curse: score payoffs become x-6, while chances, "
                "counts and factors double.",
}
MODIFIER_ORDER = ("golden", "diamond", "negative")
ALL_TEXTS = frozenset(
    [text for _step_id, text in STEPS] + list(MODIFIER_LESSONS.values()))
ADVANCE_HINT = "ENTER / CLICK"

_cache = {"path": None, "data": None}


def reset():
    """Forget the cached state (called when the active profile changes)."""
    _cache["path"] = None
    _cache["data"] = None


def _blank():
    return {
        "started": False,
        "active": False,
        "step": 0,
        "completed": False,
        "modifier_queue": [],
        "modifier_seen": [],
    }


def _modifier_list(value):
    if not isinstance(value, list):
        return []
    keys = []
    for key in value:
        if key in MODIFIER_LESSONS and key not in keys:
            keys.append(key)
    return keys


def _has_modifier_lesson(data):
    return bool(data.get("modifier_queue"))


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
            data["started"] = bool(loaded.get(
                "started", data["active"] or data["completed"]))
            data["modifier_queue"] = _modifier_list(
                loaded.get("modifier_queue"))
            data["modifier_seen"] = _modifier_list(
                loaded.get("modifier_seen"))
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
    data = _blank()
    data.update({"started": True, "active": True})
    _save(data)
    return current_text()


def has_started():
    return bool(_load().get("started"))


def is_active():
    data = _load()
    return bool(data.get("active")) or _has_modifier_lesson(data)


def is_completed():
    return bool(_load().get("completed"))


def current_step_id():
    data = _load()
    queue = data.get("modifier_queue") or []
    if queue:
        return f"modifier_{queue[0]}"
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
    if step_id.startswith("modifier_"):
        return MODIFIER_LESSONS[step_id[len("modifier_"):]]
    return STEPS[STEP_INDEX[step_id]][1]


def advance():
    """Move one tutorial line forward, completing after the last one."""
    data = _load()
    queue = data.get("modifier_queue") or []
    if queue:
        queue.pop(0)
        data["modifier_queue"] = queue
        _save(data)
        return current_text()
    if not data.get("active"):
        return None
    data["step"] = int(data.get("step", 0)) + 1
    if data["step"] >= len(STEPS):
        data["step"] = len(STEPS)
        data["active"] = False
        data["completed"] = True
    _save(data)
    return current_text()


def note_modifier_obtained(modifier_key):
    """Queue Pip's lesson for a modifier the player just obtained.

    Only profiles that actually started the tutorial are taught, so existing
    profiles are left alone. Already-seen modifiers are ignored, and a queued
    lesson waits its turn so several modifiers are never introduced at once.
    """
    if modifier_key not in MODIFIER_LESSONS:
        return False
    data = _load()
    if not data.get("started"):
        return False
    seen = data.setdefault("modifier_seen", [])
    queue = data.setdefault("modifier_queue", [])
    if modifier_key in seen or modifier_key in queue:
        return False
    queue.append(modifier_key)
    seen.append(modifier_key)
    data["modifier_seen"] = _modifier_list(seen)
    _save(data)
    return True


def unseen_modifiers():
    """Modifier lessons this started profile has not been given yet."""
    data = _load()
    if not data.get("started"):
        return ()
    seen = set(data.get("modifier_seen") or ())
    return tuple(key for key in MODIFIER_ORDER if key not in seen)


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
    data["modifier_queue"] = []
    _save(data)
