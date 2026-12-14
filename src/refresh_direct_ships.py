#!/usr/bin/env python3
"""刷新直营服舰船库（src/direct_ships.json）。

与 wows-plugin 的 sync-ships.mjs 使用同一个 Yuyuko 战舰列表接口，字段也保持一致。
自动更新器使用这个 Python 版本，页面构建本身也只需要抽船目录内的这份数据。

用法：
    python refresh_direct_ships.py
    python refresh_direct_ships.py --out path\\to\\ships.json
    python refresh_direct_ships.py --mirror ..\\..\\wows-plugin\\data\\ships.json
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://v3-api.wows.shinoaki.com"
CLIENT_TYPE = "DSH;1.0.0"
SERVER = "asia"


def fetch_ships(server: str = SERVER) -> list[dict]:
    url = f"{BASE}/public/wows/encyclopedia/ship/search?{urllib.parse.urlencode({'server': server})}"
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
        raise RuntimeError(f"拉取 {server} 舰船列表失败：{payload.get('message')}")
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
    parser.add_argument(
        "--out",
        default=str(Path(__file__).resolve().parent / "direct_ships.json"),
    )
    parser.add_argument(
        "--mirror",
        default="",
        help="可选：同时镜像一份到 wows-plugin/data/ships.json，供战绩插件使用",
    )
    parser.add_argument("--server", default=SERVER)
    args = parser.parse_args()

    raw_ships = fetch_ships(args.server)
    non_wg = [ship.get("nameEnglish") for ship in raw_ships if ship.get("serverType") != "WG"]
    if non_wg:
        raise RuntimeError(f"直营服舰船列表里出现了非 WG 记录：{non_wg[:5]}")

    ships: list[dict] = []
    seen: set = set()
    for ship in raw_ships:
        if not ship or not ship.get("shipId") or ship["shipId"] in seen:
            continue
        seen.add(ship["shipId"])
        ships.append(normalize(ship))
    if not ships:
        raise RuntimeError("接口返回了 0 条战舰，保持现有本地库不动")

    payload = {
        "meta": {
            "builtAt": int(time.time() * 1000),
            "server": args.server,
            "total": len(ships),
            "source": "yuyuko:encyclopedia/ship/search",
        },
        "ships": ships,
    }

    serialized = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    targets = [Path(args.out)]
    if args.mirror:
        targets.append(Path(args.mirror))
    for target in targets:
        target.parent.mkdir(parents=True, exist_ok=True)
        temp = target.with_suffix(target.suffix + ".tmp")
        temp.write_text(serialized, encoding="utf-8")
        temp.replace(target)
        print("写入:", target.resolve())
    print(f"直营服舰船快照：{len(ships)} 条")


if __name__ == "__main__":
    main()
