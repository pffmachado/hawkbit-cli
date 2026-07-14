from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


def _default_config_dir() -> Path:
    if os.name == "nt":
        appdata = os.getenv("APPDATA")
        if appdata:
            return Path(appdata) / "hawkbit"
        return Path.home() / "AppData" / "Roaming" / "hawkbit"
    xdg_config_home = os.getenv("XDG_CONFIG_HOME")
    if xdg_config_home:
        return Path(xdg_config_home) / "hawkbit"
    return Path.home() / ".config" / "hawkbit"


CONFIG_DIR = _default_config_dir()
CONFIG_FILE = CONFIG_DIR / "config.json"


class HawkbitCliError(Exception):
    """Base error for CLI-level failures."""


def ensure_config_dir() -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)


def load_config() -> dict[str, Any]:
    if not CONFIG_FILE.exists():
        return {"profiles": {}}
    with CONFIG_FILE.open("r", encoding="utf-8") as file:
        data = json.load(file)
    if "profiles" not in data or not isinstance(data["profiles"], dict):
        raise HawkbitCliError(f"Invalid config format in {CONFIG_FILE}")
    return data


def save_config(data: dict[str, Any]) -> None:
    ensure_config_dir()
    with CONFIG_FILE.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=2, sort_keys=True)
        file.write("\n")


def get_profile(profile: str) -> dict[str, Any]:
    config = load_config()
    profiles = config.get("profiles", {})
    if profile not in profiles:
        raise HawkbitCliError(
            f"Profile '{profile}' does not exist. Run 'hawkbit config set --profile {profile} ...'"
        )
    return profiles[profile]


def merge_not_none(base: dict[str, Any], updates: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in updates.items():
        if value is not None:
            merged[key] = value
    return merged


def mask_secret(value: str | None) -> str | None:
    if value is None:
        return None
    if len(value) <= 2:
        return "*" * len(value)
    return f"{value[0]}{'*' * (len(value) - 2)}{value[-1]}"


def config_file_path() -> Path:
    return CONFIG_FILE