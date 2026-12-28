"""The character who speaks through the bottom-left helper text.

The yellow helper line used to be plain feedback. It is now Pip's dialogue:
every helper message and every tutorial line is spoken by this character. The
story is intentionally a placeholder for now -- name, colour and portrait live
here so it can be expanded without touching the message system.
"""

NAME = "Pip"
DISPLAY_NAME = "PIP"
ROLE = "Your marble guide"
COLOR = (255, 255, 50)
ACCENT = (255, 215, 0)

# Placeholder for the character's story, to be written later.
STORY = ""


def line(text):
    """A line of dialogue from Pip."""
    return f"{NAME}: {text}"
