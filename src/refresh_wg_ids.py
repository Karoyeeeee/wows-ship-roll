#!/usr/bin/env python3
"""刷新「直营服舰船 ID 白名单」。

只保留 Wargaming 直营服（亚/欧/美）的舰船 ID；莱斯塔专属的舰船 ID 记进
lestaOnlyIds 仅作核对，不进入船池。亚/欧/美三服当前舰船列表一致。

用法：
    python refresh_wg_ids.py --out wg_ship_ids.json
"""

from __future__ import annotations

import argparse
import json
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE = "https://v3-api.wows.shinoaki.com"
CLIENT_TYPE = "DSH;1.0.0"
DIRECT_SERVERS = ("asia", "eu", "na")
LESTA_SERVER = "ru"


def fetch_ships(server: str) -> list[dict]:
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


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="wg_ship_ids.json")
    args = parser.parse_args()

    direct_lists = {server: fetch_ships(server) for server in DIRECT_SERVERS}
    lesta_list = fetch_ships(LESTA_SERVER)

    direct_ids: set[str] = set()
    for server, ships in direct_lists.items():
        for ship in ships:
            if ship.get("serverType") != "WG":
                raise RuntimeError(f"{server} 列表里出现了非 WG 记录：{ship.get('nameEnglish')}")
            direct_ids.add(str(ship["shipId"]))

    lesta_ids = {str(ship["shipId"]) for ship in lesta_list}
    lesta_only = sorted(lesta_ids - direct_ids)
    shared = sorted(direct_ids & lesta_ids)

    payload = {
        "scheme": "wg-direct",
        "serverType": "WG",
        "directServers": list(DIRECT_SERVERS),
        "lestaServer": LESTA_SERVER,
        "fetchedAt": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "source": "Yuyuko /public/wows/encyclopedia/ship/search",
        "wgIds": sorted(direct_ids),
        "lestaOnlyIds": lesta_only,
        "sharedIds": shared,
        "counts": {
            "direct": len(direct_ids),
            "lesta": len(lesta_ids),
            "shared": len(shared),
            "lestaOnly": len(lesta_only),
        },
    }

    Path(args.out).write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(
        f"直营服 {len(direct_ids)} 艘；莱斯塔 {len(lesta_ids)} 艘；"
        f"共用 {len(shared)}；莱斯塔专属 {len(lesta_only)}"
    )
    print("写入:", Path(args.out).resolve())


if __name__ == "__main__":
    main()
