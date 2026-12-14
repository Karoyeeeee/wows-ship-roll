#!/usr/bin/env python3
"""构建输入的组合指纹，用来判断本地数据是否需要重建。

只纳入真正影响 index.html 的数据字段和前端源文件；不纳入 fetchedAt、
builtAt 这类每次抓取都会变化、但内容没变的元数据。
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

SRC = Path(__file__).resolve().parent
APP = SRC.parent

DIRECT_SHIPS = SRC / "direct_ships.json"
CN_SHIPS = SRC / "cn_ships.json"
WG_IDS = SRC / "wg_ship_ids.json"
IWSHIP_FLAGS = SRC / "iwarship_flags.json"
IWSHIP_RARITY = SRC / "iwarship_rarity.json"
IWSHIP_SKILLS = SRC / "iwarship_skills.json"
IWSHIP_EQUIPMENT = SRC / "iwarship_equipment.json"

APP_CODE_FILES = (
    "app.js",
    "core.js",
    "style.css",
    "index.template.html",
    "build.py",
)

SHIP_FIELDS_DIRECT = (
    "id",
    "idx",
    "cn",
    "en",
    "level",
    "type",
    "nation",
    "group",
    "img",
)
SHIP_FIELDS_CN = ("id", "idx", "cn", "cn360", "en", "level", "type", "nation", "group", "img")


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _project_ships(ships: list[dict], fields: tuple[str, ...]) -> list[dict]:
    projected = [{key: ship.get(key) for key in fields} for ship in ships if isinstance(ship, dict)]
    projected.sort(key=lambda ship: (str(ship.get("id") or ""), str(ship.get("idx") or "")))
    return projected


def _flags_projection(document: dict) -> dict:
    flags = document.get("flags") or {}
    return {
        "source": document.get("source") or "",
        "site": document.get("site") or "",
        "gameVersion": document.get("gameVersion") or "",
        "versionId": document.get("versionId"),
        "method": document.get("method") or "",
        "flags": {
            str(key): {"f": bool(value.get("f")), "r": bool(value.get("r"))}
            for key, value in sorted(flags.items())
            if isinstance(value, dict)
        },
    }


def _equipment_projection(document: dict) -> dict:
    return {
        "source": document.get("source") or "",
        "site": document.get("site") or "",
        "gameVersion": document.get("gameVersion") or "",
        "versionId": document.get("versionId"),
        "catalog": document.get("catalog") or {},
        "ships": document.get("ships") or {},
    }


def _source_documents() -> dict:
    direct = _read(DIRECT_SHIPS)
    cn = _read(CN_SHIPS)
    wg = _read(WG_IDS)
    flags = _read(IWSHIP_FLAGS)
    rarity = _read(IWSHIP_RARITY)
    skills = _read(IWSHIP_SKILLS)
    equipment = _read(IWSHIP_EQUIPMENT)

    return {
        "direct_ships": {
            "meta": {
                "server": (direct.get("meta") or {}).get("server"),
                "source": (direct.get("meta") or {}).get("source"),
            },
            "ships": _project_ships(direct.get("ships") or [], SHIP_FIELDS_DIRECT),
        },
        "cn_ships": {
            "meta": {
                "server": (cn.get("meta") or {}).get("server"),
                "source": (cn.get("meta") or {}).get("source"),
            },
            "ships": _project_ships(cn.get("ships") or [], SHIP_FIELDS_CN),
        },
        "wg_ids": {
            "scheme": wg.get("scheme"),
            "serverType": wg.get("serverType"),
            "directServers": wg.get("directServers") or [],
            "lestaServer": wg.get("lestaServer"),
            "source": wg.get("source"),
            "wgIds": sorted(str(value) for value in wg.get("wgIds") or []),
            "lestaOnlyIds": sorted(str(value) for value in wg.get("lestaOnlyIds") or []),
        },
        "flags": _flags_projection(flags),
        "iwarship_rarity": {
            "source": rarity.get("source") or "",
            "site": rarity.get("site") or "",
            "gameVersion": rarity.get("gameVersion") or "",
            "versionId": rarity.get("versionId"),
            "rarities": rarity.get("rarities") or {},
        },
        "iwarship_skills": {
            "source": skills.get("source") or "",
            "site": skills.get("site") or "",
            "gameVersion": skills.get("gameVersion") or "",
            "versionId": skills.get("versionId"),
            "classes": skills.get("classes") or {},
        },
        "iwarship_equipment": _equipment_projection(equipment),
    }


def _canonical(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def compute_source_digest() -> str:
    """返回所有构建输入（数据 + 前端源文件）的组合 SHA-256。"""
    parts = _source_documents()
    code = {}
    for name in APP_CODE_FILES:
        path = SRC / name
        if not path.exists():
            raise FileNotFoundError(f"缺少构建源文件：{path}")
        code[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    parts["app_code"] = code
    return hashlib.sha256(_canonical(parts).encode("utf-8")).hexdigest()


def summarize_sources() -> dict:
    """供自动更新日志使用的简短版本信息。"""
    direct = _read(DIRECT_SHIPS)
    cn = _read(CN_SHIPS)
    flags = _read(IWSHIP_FLAGS)
    rarity = _read(IWSHIP_RARITY)
    return {
        "directShips": len(direct.get("ships") or []),
        "cnShips": len(cn.get("ships") or []),
        "flagsGameVersion": flags.get("gameVersion") or "",
        "iwarshipVersionId": rarity.get("versionId"),
        "iwarshipVersion": rarity.get("gameVersion") or "",
    }
