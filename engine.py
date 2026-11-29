# engine.py — KeyJoy mapping engine: turns keyboard + mouse input into a virtual Xbox 360
# controller (via ViGEmBus / vgamepad), so games that only read a gamepad can be played with
# keyboard and mouse. Nothing here touches any particular game's files or process; it only
# emits standard controller input that Windows hands to whichever game has focus, exactly like
# a real gamepad would.
from __future__ import annotations

import math
import threading
import time

import vgamepad as vg
from pynput import keyboard, mouse

import rules

ENGINE_VERSION = "1.0.0"

_AXIS_MAX = 32767
_TRIGGER_MAX = 255

# pynput -> our own binding-table key names (only the "special" keys need a mapping; a plain
# character key already comes through as that character, e.g. "w", "1").
_SPECIAL_KEYS = {
    keyboard.Key.space: "space", keyboard.Key.tab: "tab", keyboard.Key.esc: "esc",
    keyboard.Key.shift: "shift_l", keyboard.Key.shift_l: "shift_l", keyboard.Key.shift_r: "shift_r",
    keyboard.Key.ctrl: "ctrl_l", keyboard.Key.ctrl_l: "ctrl_l", keyboard.Key.ctrl_r: "ctrl_r",
    keyboard.Key.alt: "alt_l", keyboard.Key.alt_l: "alt_l", keyboard.Key.alt_r: "alt_r",
    keyboard.Key.enter: "enter", keyboard.Key.backspace: "backspace",
    keyboard.Key.up: "up", keyboard.Key.down: "down", keyboard.Key.left: "left", keyboard.Key.right: "right",
    **{getattr(keyboard.Key, f"f{i}"): f"f{i}" for i in range(1, 13)},
}


def key_name(key) -> str | None:
    """Normalizes a pynput key event into the string names used in rules.DEFAULT_PROFILE."""
    if key in _SPECIAL_KEYS:
        return _SPECIAL_KEYS[key]
    ch = getattr(key, "char", None)
    if ch:
        return ch.lower()
    return None


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


class Mapper:
    """One instance = one running (or stopped) keyboard/mouse -> virtual-gamepad session."""

    def __init__(self, profile: dict | None = None):
        self._lock = threading.RLock()
        self.profile: dict = dict(rules.DEFAULT_PROFILE)
        if profile:
            self.profile.update(profile)
        self._pad: vg.VX360Gamepad | None = None
        self._kb_listener: keyboard.Listener | None = None
        self._mouse_listener: mouse.Listener | None = None
        self._decay_thread: threading.Thread | None = None
        self._running = False
        self._enabled = True
        self._pressed_keys: set[str] = set()
        self._pressed_buttons: set[str] = set()
        self._right_stick = [0.0, 0.0]   # -1..1, what the mouse is currently driving towards
        self._right_stick_out = [0.0, 0.0]  # -1..1, what we actually send (decays toward 0)
        self._last_mouse_move = 0.0
        self._error = ""
        self._stop_event = threading.Event()

    # ---- lifecycle --------------------------------------------------------------------
    def start(self) -> tuple[bool, str]:
        with self._lock:
            if self._running:
                return False, "Already running"
            try:
                self._pad = vg.VX360Gamepad()
            except Exception as exc:
                self._error = f"ViGEmBus driver not available: {exc}"
                return False, self._error
            self._running = True
            self._enabled = True
            self._error = ""
            self._stop_event.clear()
            self._pressed_keys.clear()
            self._pressed_buttons.clear()
            self._right_stick = [0.0, 0.0]
            self._right_stick_out = [0.0, 0.0]
        self._kb_listener = keyboard.Listener(on_press=self._on_key_press, on_release=self._on_key_release)
        self._mouse_listener = mouse.Listener(
            on_move=self._on_mouse_move, on_click=self._on_mouse_click, on_scroll=self._on_mouse_scroll
        )
        self._kb_listener.start()
        self._mouse_listener.start()
        self._decay_thread = threading.Thread(target=self._decay_loop, daemon=True, name="keyjoy-decay")
        self._decay_thread.start()
        return True, "Started"

    def stop(self) -> None:
        with self._lock:
            if not self._running:
                return
            self._running = False
        self._stop_event.set()
        for listener in (self._kb_listener, self._mouse_listener):
            try:
                if listener is not None:
                    listener.stop()
            except Exception:
                pass
        if self._decay_thread is not None:
            self._decay_thread.join(timeout=1.0)
        self._release_everything()
        self._pad = None

    def is_running(self) -> bool:
        with self._lock:
            return self._running

    def set_enabled(self, enabled: bool) -> None:
        with self._lock:
            self._enabled = enabled
            if not enabled:
                self._release_everything(keep_pad=True)

    def is_enabled(self) -> bool:
        with self._lock:
            return self._enabled

    def update_profile(self, profile: dict) -> None:
        with self._lock:
            self.profile.update(profile)

    def get_state(self) -> dict:
        with self._lock:
            return {
                "running": self._running,
                "enabled": self._enabled,
                "error": self._error,
                "pressed_keys": sorted(self._pressed_keys),
                "pressed_buttons": sorted(self._pressed_buttons),
                "left_stick": self._left_stick_vector(),
                "right_stick": tuple(self._right_stick_out),
            }

    # ---- left stick (digital, from held keys) ------------------------------------------
    def _left_stick_vector(self) -> tuple[float, float]:
        kb = self.profile["key_bindings"]
        x = y = 0.0
        for k in self._pressed_keys:
            target = kb.get(k)
            if target == "LS_UP":
                y += 1.0
            elif target == "LS_DOWN":
                y -= 1.0
            elif target == "LS_LEFT":
                x -= 1.0
            elif target == "LS_RIGHT":
                x += 1.0
        length = math.hypot(x, y)
        if length > 1.0:   # diagonal (e.g. W+D) must not move faster than a single direction
            x, y = x / length, y / length
        return x, y

    # ---- apply state to the virtual pad -------------------------------------------------
    def _release_everything(self, keep_pad: bool = False) -> None:
        pad = self._pad
        if pad is None:
            return
        try:
            for name in rules.GAMEPAD_BUTTONS:
                attr = getattr(vg.XUSB_BUTTON, f"XUSB_GAMEPAD_{name}", None)
                if attr is not None:
                    pad.release_button(button=attr)
            pad.left_trigger(value=0)
            pad.right_trigger(value=0)
            pad.left_joystick(x_value=0, y_value=0)
            pad.right_joystick(x_value=0, y_value=0)
            pad.update()
        except Exception:
            pass
        with self._lock:
            self._pressed_buttons.clear()
            self._right_stick = [0.0, 0.0]
            self._right_stick_out = [0.0, 0.0]

    _TRIGGER_NAMES = {"LT", "RT"}

    def _apply_button(self, target: str, down: bool) -> None:
        pad = self._pad
        if pad is None or target in (None, "(unbound)") or target in rules.STICK_DIRECTIONS:
            return
        if target in rules.ENGINE_ACTIONS:
            if target == "TOGGLE_ENABLED" and down:
                self.set_enabled(not self.is_enabled())
            return
        if not self.is_enabled():
            return
        try:
            if target in self._TRIGGER_NAMES:
                value = _TRIGGER_MAX if down else 0
                (pad.right_trigger if target == "RT" else pad.left_trigger)(value=value)
            else:
                attr = getattr(vg.XUSB_BUTTON, f"XUSB_GAMEPAD_{target}", None)
                if attr is None:
                    return
                (pad.press_button if down else pad.release_button)(button=attr)
            pad.update()
        except Exception:
            pass
        with self._lock:
            if down:
                self._pressed_buttons.add(target)
            else:
                self._pressed_buttons.discard(target)

    def _apply_left_stick(self) -> None:
        pad = self._pad
        if pad is None:
            return
        x, y = self._left_stick_vector() if self.is_enabled() else (0.0, 0.0)
        try:
            pad.left_joystick(x_value=int(x * _AXIS_MAX), y_value=int(y * _AXIS_MAX))
            pad.update()
        except Exception:
            pass

    def _apply_right_stick(self) -> None:
        pad = self._pad
        if pad is None:
            return
        x, y = self._right_stick_out if self.is_enabled() else (0.0, 0.0)
        try:
            pad.right_joystick(x_value=int(_clamp(x, -1, 1) * _AXIS_MAX), y_value=int(_clamp(y, -1, 1) * _AXIS_MAX))
            pad.update()
        except Exception:
            pass

    # ---- input callbacks (run on pynput's own listener threads) ------------------------
    def _on_key_press(self, key) -> None:
        name = key_name(key)
        if name is None:
            return
        with self._lock:
            new = name not in self._pressed_keys
            self._pressed_keys.add(name)
            if name == self.profile.get("toggle_key") and new:
                toggle = True
            else:
                toggle = False
        if toggle:
            self.set_enabled(not self.is_enabled())
        if new:
            target = self.profile["key_bindings"].get(name)
            if target in rules.STICK_DIRECTIONS:
                self._apply_left_stick()
            elif target:
                self._apply_button(target, True)

    def _on_key_release(self, key) -> None:
        name = key_name(key)
        if name is None:
            return
        with self._lock:
            had = name in self._pressed_keys
            self._pressed_keys.discard(name)
        if had:
            target = self.profile["key_bindings"].get(name)
            if target in rules.STICK_DIRECTIONS:
                self._apply_left_stick()
            elif target:
                self._apply_button(target, False)

    def _on_mouse_click(self, x, y, button, pressed) -> None:
        name = {mouse.Button.left: "left", mouse.Button.right: "right", mouse.Button.middle: "middle"}.get(button)
        if name is None:
            return
        target = self.profile["mouse_bindings"].get(name)
        if target:
            self._apply_button(target, pressed)

    def _on_mouse_scroll(self, x, y, dx, dy) -> None:
        target = self.profile["mouse_bindings"].get("scroll_up" if dy > 0 else "scroll_down")
        if not target:
            return
        self._apply_button(target, True)

        def release():
            time.sleep(0.08)
            self._apply_button(target, False)

        threading.Thread(target=release, daemon=True).start()

    def _on_mouse_move(self, x, y) -> None:
        now = time.monotonic()
        with self._lock:
            last_x = getattr(self, "_last_x", x)
            last_y = getattr(self, "_last_y", y)
            self._last_x, self._last_y = x, y
            dt = now - (self._last_mouse_move or now)
            self._last_mouse_move = now
        dx, dy = x - last_x, y - last_y
        if dt <= 0:
            dt = 1 / 125
        invert = bool(self.profile.get("invert_y", False))

        # Speed-based, not position-based: this is what makes a flick-to-recenter mouse behave
        # like a stick that keeps turning while you're actively moving it.
        speed_x = dx / dt / 900.0
        speed_y = (dy / dt / 900.0) * (-1 if invert else 1)

        with self._lock:
            self._right_stick = [self._shape_axis(speed_x), self._shape_axis(-speed_y)]

    def _shape_axis(self, v: float) -> float:
        """Raw axis speed -> a -1..1 stick value, applying sensitivity, deadzone and curve."""
        sens = float(self.profile.get("mouse_sensitivity", 1.0))
        curve = float(self.profile.get("mouse_curve", 1.0))
        deadzone = float(self.profile.get("mouse_deadzone", 0.0))
        sign = 1 if v >= 0 else -1
        mag = abs(_clamp(v * sens, -1, 1))
        if mag < deadzone:
            return 0.0
        mag = (mag - deadzone) / (1 - deadzone) if deadzone < 1 else mag
        return sign * (mag ** curve)

    # ---- decay loop: keeps the right stick "coasting" briefly after the mouse stops -----
    def _decay_step(self, tick: float) -> None:
        with self._lock:
            decay_s = max(0.01, float(self.profile.get("stick_decay_ms", 90)) / 1000.0)
            target = self._right_stick
            out = self._right_stick_out
            alpha = _clamp(tick / decay_s, 0.0, 1.0)
            new_out = [out[0] + (target[0] - out[0]) * alpha, out[1] + (target[1] - out[1]) * alpha]
            # once the mouse is idle, target decays to 0 too, so the stick doesn't hang
            self._right_stick = [target[0] * (1 - alpha * 0.6), target[1] * (1 - alpha * 0.6)]
            self._right_stick_out = new_out

    def _decay_loop(self) -> None:
        tick = 1 / 90
        while not self._stop_event.wait(tick):
            self._decay_step(tick)
            self._apply_right_stick()


def list_available_targets() -> list[str]:
    return rules.ALL_TARGETS
