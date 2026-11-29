# rules.py — binding data for KeyJoy (data only, no logic).
#
# A "binding" maps one physical input (a keyboard key or a mouse button) to one virtual Xbox 360
# gamepad control. `engine.py` reads this data; it never hardcodes bindings itself, so the whole
# layout is editable from the UI and saveable as a named profile (see vault.py).
from __future__ import annotations

RULESET_VERSION = "2026.11.29"

# Buttons on a virtual Xbox 360 pad that a key/mouse-button can be mapped to.
GAMEPAD_BUTTONS = [
    "A", "B", "X", "Y",
    "LB", "RB", "LT", "RT",
    "BACK", "START",
    "LEFT_THUMB", "RIGHT_THUMB",
    "DPAD_UP", "DPAD_DOWN", "DPAD_LEFT", "DPAD_RIGHT",
]

# Special targets beyond simple buttons: the four directions of the left stick (driven by
# held keys, e.g. WASD) and a few engine-level actions that are not sent to the game at all.
STICK_DIRECTIONS = ["LS_UP", "LS_DOWN", "LS_LEFT", "LS_RIGHT"]
ENGINE_ACTIONS = ["TOGGLE_ENABLED"]

ALL_TARGETS = ["(unbound)"] + GAMEPAD_BUTTONS + STICK_DIRECTIONS + ENGINE_ACTIONS

# A default, generic profile: common WASD + mouse-look + left-click/right-click shooter layout.
# Nothing here is tuned for one specific game - every row is editable in the Bindings tab.
DEFAULT_PROFILE = {
    "name": "Default (WASD shooter)",
    "mouse_sensitivity": 2.0,      # multiplies raw mouse delta before it becomes stick deflection
    "mouse_curve": 1.3,            # >1 = more precision near center, faster past it (an exponent)
    "mouse_deadzone": 0.04,        # fraction of the stick range that counts as "centered"
    "invert_y": False,
    "stick_decay_ms": 90,          # how long the right stick keeps drifting after the mouse stops
    "toggle_key": "f8",            # pause/resume emulation without closing the app
    "key_bindings": {
        "w": "LS_UP", "a": "LS_LEFT", "s": "LS_DOWN", "d": "LS_RIGHT",
        "space": "A", "ctrl_l": "B", "shift_l": "LEFT_THUMB",
        "e": "X", "q": "Y", "r": "X",
        "1": "DPAD_UP", "2": "DPAD_RIGHT", "3": "DPAD_DOWN", "4": "DPAD_LEFT",
        "tab": "BACK", "esc": "START",
    },
    "mouse_bindings": {
        "left": "RT", "right": "LT", "middle": "RIGHT_THUMB",
        "scroll_up": "DPAD_RIGHT", "scroll_down": "DPAD_LEFT",
    },
}

# Human-readable labels for the settings panel.
SETTING_LABELS = {
    "mouse_sensitivity": "Mouse sensitivity",
    "mouse_curve": "Mouse response curve",
    "mouse_deadzone": "Mouse deadzone",
    "invert_y": "Invert Y axis",
    "stick_decay_ms": "Stick decay (ms)",
    "toggle_key": "Pause/resume key",
}
