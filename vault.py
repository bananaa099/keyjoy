# vault.py — profile storage for KeyJoy (plain JSON, nothing encrypted; there is nothing
# sensitive in a key-binding profile). Kept as its own module, same role as in the original
# project: a small, self-contained persistence layer that providers.py talks to.
from __future__ import annotations

import json
import os
import re

import rules


class ProfileError(Exception):
    pass


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", name.strip()).strip("_")
    return slug or "profile"


class ProfileStore:
    def __init__(self, base_dir: str):
        self.dir = os.path.join(base_dir, "profiles")
        self.state_path = os.path.join(base_dir, "state.json")
        os.makedirs(self.dir, exist_ok=True)
        if not self.list_profiles():
            self.save(rules.DEFAULT_PROFILE["name"], rules.DEFAULT_PROFILE)

    def _path(self, name: str) -> str:
        return os.path.join(self.dir, _slugify(name) + ".json")

    def list_profiles(self) -> list[str]:
        try:
            names = []
            for fn in sorted(os.listdir(self.dir)):
                if fn.endswith(".json"):
                    try:
                        with open(os.path.join(self.dir, fn), "r", encoding="utf-8") as fh:
                            names.append(json.load(fh).get("name", fn[:-5]))
                    except (OSError, ValueError):
                        continue
            return names
        except OSError:
            return []

    def load(self, name: str) -> dict:
        path = self._path(name)
        if not os.path.isfile(path):
            raise ProfileError(f"Profile not found: {name}")
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        merged = dict(rules.DEFAULT_PROFILE)
        merged.update(data)
        return merged

    def save(self, name: str, profile: dict) -> None:
        data = dict(profile)
        data["name"] = name
        tmp = self._path(name) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
        os.replace(tmp, self._path(name))

    def delete(self, name: str) -> None:
        try:
            os.remove(self._path(name))
        except OSError:
            pass

    def get_last_used(self) -> str:
        try:
            with open(self.state_path, "r", encoding="utf-8") as fh:
                return json.load(fh).get("last_profile", "")
        except (OSError, ValueError):
            return ""

    def set_last_used(self, name: str) -> None:
        try:
            with open(self.state_path, "w", encoding="utf-8") as fh:
                json.dump({"last_profile": name}, fh)
        except OSError:
            pass
