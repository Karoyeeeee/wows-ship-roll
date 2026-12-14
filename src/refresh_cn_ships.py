#!/usr/bin/env python3
"""刷新国服舰船库快照。

Yuyuko 的 `encyclopedia/ship/search?server=cn` 会返回国服使用的舰船记录，
包括标准中文名（nameCn）、国服本地化名（nameCn360）和国服同套的舰船 ID。
这里把它整理成和 wows-plugin/data/ships.json 相同的字段格式，供构建脚本
生成独立的国服船池。

用法：
    python refresh_cn_ships.py --out cn_ships.json
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE = "https://v3-api.wows.shinoaki.com"
CLIENT_TYPE = "DSH;1.0.0"
SERVER = "cn"


def fetch_ships() -> list[dict]:
    url = f"{BASE}/public/wows/encyclopedia/ship/search?{urllib.parse.urlencode({'server': SERVER})}"
    request = urllib.request.Request(
        url,
        headers={
            "Yuyuko-Client-Type": CLIENT_TYPE,
            "accept": "application/json",
            "User-Agent": "DSH-WoWS-ShipRoll/1.0.0",
        },
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        payload = json.load(response)

    if payload.get("code") != 200 or not isinstance(payload.get("data"), list):
        raise RuntimeError(f"拉取 {SERVER} 舰船列表失败：{payload.get('message')}")
    return payload["data"]


def normalize(ship: dict) -> dict:
    return {
        "id": ship.get("shipId"),
        "idx": ship.get("shipIndexId"),
        "cn": ship.get("nameCn") or "",
        "cn360": ship.get("nameCn360") or "",
        "en": ship.get("nameEnglish") or "",
        "ru": ship.get("nameRu") or "",
        "level": ship.get("level"),
        "type": ship.get("shipType") or "",
        "nation": ship.get("country") or "",
        "group": ship.get("groupType") or "",
        "img": ship.get("imgMedium") or ship.get("imgSmall") or ship.get("imgLarge") or "",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="cn_ships.json")
    args = parser.parse_args()

    raw_ships = fetch_ships()
    non_wg = [ship.get("nameEnglish") for ship in raw_ships if ship.get("serverType") != "WG"]
    if non_wg:
        raise RuntimeError(f"国服舰船列表里出现了非 WG 记录：{non_wg[:5]}")

    ships = [normalize(ship) for ship in raw_ships]
    payload = {
        "meta": {
            "builtAt": int(time.time() * 1000),
            "fetchedAt": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
            "server": SERVER,
            "total": len(ships),
            "source": f"Yuyuko /public/wows/encyclopedia/ship/search?server={SERVER}",
        },
        "ships": ships,
    }

    out = Path(args.out)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"国服舰船快照：{len(ships)} 条")
    print("写入:", out.resolve())


if __name__ == "__main__":
    main()
