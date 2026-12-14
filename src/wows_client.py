#!/usr/bin/env python3
"""抽船自动更新用：发现本机 WoWS 客户端并读取版本。"""

from __future__ import annotations

import json
import os
import xml.etree.ElementTree as ET
from pathlib import Path

SRC = Path(__file__).resolve().parent
APP = SRC.parent
CONFIG_FILE = APP / "auto_update_config.json"

DEFAULT_GAME_DIRS = [
    r"E:\wws\World_of_Warships",
    r"E:\steam\steamapps\common\World of Warships",
]


def load_config() -> dict:
    if not CONFIG_FILE.exists():
        return {}
    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _expand(path_text: str) -> Path:
    expanded = os.path.expandvars(os.path.expanduser(str(path_text).strip()))
    return Path(expanded)


def configured_game_dirs(config: dict | None = None) -> list[Path]:
    config = config if isinstance(config, dict) else load_config()
    values: list[str] = []
    env_value = os.environ.get("WOWS_GAME_DIR", "").strip()
    if env_value:
        values.append(env_value)
    preferred = config.get("preferredGameDir")
    if isinstance(preferred, str) and preferred.strip():
        values.append(preferred)
    for item in config.get("gameDirs") or []:
        if isinstance(item, str) and item.strip():
            values.append(item)
    for item in DEFAULT_GAME_DIRS:
        values.append(item)

    paths: list[Path] = []
    seen: set[str] = set()
    for value in values:
        path = _expand(value)
        key = str(path).lower()
        if key in seen:
            continue
        seen.add(key)
        paths.append(path)
    return paths


def parse_game_info_version(game_dir: Path) -> str | None:
    game_info = game_dir / "game_info.xml"
    if not game_info.exists():
        return None
    try:
        root = ET.parse(game_info).getroot()
    except (ET.ParseError, OSError):
        return None
    for node in root.iter("version"):
        if node.attrib.get("name") == "client":
            value = node.attrib.get("installed") or node.attrib.get("available")
            if value:
                return value.strip()
    return None


def version_tuple(version: str) -> tuple:
    numbers = []
    for bit in str(version or "").split("."):
        try:
            numbers.append(int(bit))
        except ValueError:
            numbers.append(0)
    return tuple(numbers)


def build_id_from_version(version: str) -> str:
    parts = str(version or "").split(".")
    if parts and parts[-1].isdigit():
        return parts[-1]
    return ""


def site_semantic_version(site_version: str) -> tuple:
    numbers = []
    for bit in str(site_version or "").split("."):
        try:
            numbers.append(int(bit))
        except ValueError:
            numbers.append(0)
    if numbers and numbers[0] == 0:
        numbers = numbers[1:]
    return tuple(numbers)


def client_matches_site(client_version: str, site_version: str) -> bool:
    if not site_version:
        return False
    site = site_semantic_version(site_version)
    client = version_tuple(client_version)
    if not site:
        return False
    return client[: len(site)] == site


def find_game_clients() -> list[dict]:
    clients: list[dict] = []
    seen: set[str] = set()
    for path in configured_game_dirs():
        info_key = str(path).lower()
        if info_key in seen:
            continue
        seen.add(info_key)
        if not path.is_dir():
            continue
        version = parse_game_info_version(path)
        if not version:
            continue
        clients.append(
            {
                "path": path,
                "version": version,
                "build": build_id_from_version(version),
            }
        )
    return clients


def pick_game_client(site_version: str | None = None) -> dict | None:
    config = load_config()
    preferred_text = config.get("preferredGameDir")
    preferred = _expand(preferred_text) if isinstance(preferred_text, str) and preferred_text.strip() else None
    clients = find_game_clients()
    if not clients:
        return None

    if preferred is not None:
        for client in clients:
            if client["path"] == preferred:
                return client

    if site_version:
        matching = [c for c in clients if client_matches_site(c["version"], site_version)]
        if matching:
            return max(matching, key=lambda c: version_tuple(c["version"]))

    return max(clients, key=lambda c: version_tuple(c["version"]))


def build_label(version: str) -> str:
    return version
