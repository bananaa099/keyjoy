# providers.py — application logic between the UI and the mapping engine.
import os
import threading

import driver
import engine
import rules
from vault import ProfileStore, ProfileError

APP_DIR = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "KeyJoy")

_LOCK = threading.RLock()
_INIT_DONE = False
_STORE: ProfileStore | None = None
_MAPPER: engine.Mapper | None = None
_CURRENT_PROFILE_NAME = rules.DEFAULT_PROFILE["name"]
_VERSION = 0


def _bump() -> None:
    global _VERSION
    with _LOCK:
        _VERSION += 1


def get_version() -> int:
    return _VERSION


def _init() -> None:
    global _INIT_DONE, _STORE, _MAPPER, _CURRENT_PROFILE_NAME
    with _LOCK:
        if _INIT_DONE:
            return
        _INIT_DONE = True
    os.makedirs(APP_DIR, exist_ok=True)
    _STORE = ProfileStore(APP_DIR)
    last = _STORE.get_last_used() or rules.DEFAULT_PROFILE["name"]
    try:
        profile = _STORE.load(last)
        _CURRENT_PROFILE_NAME = last
    except ProfileError:
        profile = dict(rules.DEFAULT_PROFILE)
        _CURRENT_PROFILE_NAME = profile["name"]
    _MAPPER = engine.Mapper(profile)


def get_about_info() -> dict:
    _init()
    return {
        "engine": engine.ENGINE_VERSION,
        "ruleset": rules.RULESET_VERSION,
        "data_dir": APP_DIR,
    }


# ---------------------------------------------------------------------------------------
# run state
# ---------------------------------------------------------------------------------------
def start_mapping() -> tuple[bool, str]:
    _init()
    ok, msg = _MAPPER.start()
    _bump()
    return ok, msg


_DRIVER_BUSY = False


def driver_available() -> bool:
    return driver.is_available()


def driver_busy() -> bool:
    return _DRIVER_BUSY


def install_driver() -> tuple[bool, str]:
    """Installs the ViGEmBus driver (blocking - call from a worker thread)."""
    global _DRIVER_BUSY
    _DRIVER_BUSY = True
    _bump()
    try:
        return driver.install()
    finally:
        _DRIVER_BUSY = False
        _bump()


def stop_mapping() -> tuple[bool, str]:
    _init()
    _MAPPER.stop()
    _bump()
    return True, "Stopped"


def toggle_enabled() -> tuple[bool, str]:
    _init()
    if not _MAPPER.is_running():
        return False, "Not running"
    _MAPPER.set_enabled(not _MAPPER.is_enabled())
    _bump()
    return True, "Enabled" if _MAPPER.is_enabled() else "Paused"


def get_status() -> dict:
    _init()
    state = _MAPPER.get_state()
    if _DRIVER_BUSY:
        text, level = "Installing ViGEmBus driver - please wait...", "warn"
    elif state["running"]:
        text = "Mapping active" if state["enabled"] else f"Paused ({_MAPPER.profile.get('toggle_key', 'F8').upper()} to resume)"
        level = "ok" if state["enabled"] else "warn"
    else:
        text = state["error"] or "Stopped"
        level = "danger" if state["error"] else "ok"
    state["text"] = text
    state["level"] = level
    state["profile_name"] = _CURRENT_PROFILE_NAME
    state["version"] = _VERSION
    return state


# ---------------------------------------------------------------------------------------
# profiles / bindings
# ---------------------------------------------------------------------------------------
def list_profiles() -> list[str]:
    _init()
    return _STORE.list_profiles()


def get_current_profile_name() -> str:
    _init()
    return _CURRENT_PROFILE_NAME


def get_profile() -> dict:
    _init()
    return dict(_MAPPER.profile)


def load_profile(name: str) -> tuple[bool, str]:
    global _CURRENT_PROFILE_NAME
    _init()
    try:
        profile = _STORE.load(name)
    except ProfileError as exc:
        return False, str(exc)
    _MAPPER.update_profile(profile)
    _CURRENT_PROFILE_NAME = name
    _STORE.set_last_used(name)
    _bump()
    return True, f"Loaded profile '{name}'"


def save_profile_as(name: str) -> tuple[bool, str]:
    global _CURRENT_PROFILE_NAME
    _init()
    name = name.strip()
    if not name:
        return False, "Name cannot be empty"
    _STORE.save(name, _MAPPER.profile)
    _CURRENT_PROFILE_NAME = name
    _STORE.set_last_used(name)
    _bump()
    return True, f"Saved as '{name}'"


def delete_profile(name: str) -> tuple[bool, str]:
    _init()
    if len(_STORE.list_profiles()) <= 1:
        return False, "Can't delete the only profile"
    _STORE.delete(name)
    _bump()
    return True, f"Deleted '{name}'"


def set_binding(kind: str, source: str, target: str) -> tuple[bool, str]:
    """kind: 'key' or 'mouse'. source: e.g. 'w' / 'left'. target: one of rules.ALL_TARGETS."""
    _init()
    if target not in rules.ALL_TARGETS:
        return False, f"Unknown target: {target}"
    table_name = "key_bindings" if kind == "key" else "mouse_bindings"
    profile = dict(_MAPPER.profile)
    table = dict(profile.get(table_name, {}))
    if target == "(unbound)":
        table.pop(source, None)
    else:
        table = {k: v for k, v in table.items() if v != target or kind != "key"}  # one key per button, keys only
        table[source] = target
    profile[table_name] = table
    _MAPPER.update_profile(profile)
    _bump()
    return True, f"{source} -> {target}"


def set_setting(key: str, value) -> tuple[bool, str]:
    _init()
    if key not in rules.SETTING_LABELS:
        return False, f"Unknown setting: {key}"
    _MAPPER.update_profile({key: value})
    _bump()
    return True, "Updated"
