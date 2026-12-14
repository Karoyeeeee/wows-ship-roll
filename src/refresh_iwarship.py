#!/usr/bin/env python3
"""刷新浩舰 iWarship WoWSDB 数据快照。

抓取内容：
1. 稀有度 + F/雷达：/data/get-ship-detail/{versionId} 中 hull 表的 rarity、
   specials 的 rageMode/burstMode、ability 的 rls
2. 舰长技能树：/skill 页面内嵌的 skillData（按舰种，每级 1/2/3/4 点）
3. 可装配件：/detail/{versionId}-{shipIndex} 页面内嵌的 ship.modernization

用法：
    python refresh_iwarship.py
    python refresh_iwarship.py --skip-equipment
    python refresh_iwarship.py --all-site-ships
    python refresh_iwarship.py --workers 3 --refresh-cache

数据来源页面：https://iwarship.net/wowsdb/index
脚本只使用 Python 标准库。配件页会逐舰抓取，首次运行需要几分钟。
`--all-site-ships` 会按浩舰 hull 里的全部舰船抓取，适合准备给新船池使用。
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import re
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = "https://iwarship.net/wowsdb"
USER_AGENT = "DSH-WoWS-Tools/1.0"
TZ = timezone(timedelta(hours=8))


def now_iso() -> str:
    return datetime.now(tz=TZ).isoformat(timespec="seconds")


def http_get(url: str, *, timeout: int = 90, retries: int = 4) -> str:
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            request = urllib.request.Request(
                url,
                headers={
                    "User-Agent": USER_AGENT,
                    "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
                },
            )
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read()
                charset = response.headers.get_content_charset() or "utf-8"
                return raw.decode(charset, errors="replace")
        except urllib.error.HTTPError as error:
            last_error = error
            if error.code == 404 or error.code not in (408, 425, 429, 500, 502, 503, 504):
                raise
            wait = min(12.0, 1.5 * (attempt + 1))
            print(f"  HTTP {error.code}，{wait:.1f}s 后重试：{url}", file=sys.stderr)
            time.sleep(wait)
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            last_error = error
            if attempt + 1 >= retries:
                break
            wait = min(12.0, 1.5 * (attempt + 1))
            print(f"  网络错误，{wait:.1f}s 后重试：{url}", file=sys.stderr)
            time.sleep(wait)
    raise RuntimeError(f"请求失败：{url}：{last_error}")


def extract_js_json_parse(text: str, variable: str):
    pattern = re.compile(
        r"var\s+" + re.escape(variable) + r"\s*=\s*JSON\.parse\(\"((?:\\.|[^\"\\])*)\"\)"
    )
    match = pattern.search(text)
    if not match:
        raise ValueError(f"页面中没有 var {variable} = JSON.parse(...)")
    inner = json.loads('"' + match.group(1) + '"')
    return json.loads(inner)


def atomic_write(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_suffix(path.suffix + ".tmp")
    temp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    temp_path.replace(path)


def read_pool_indexes(ships_path: Path) -> list[str]:
    document = json.loads(ships_path.read_text(encoding="utf-8"))
    indexes: list[str] = []
    seen: set[str] = set()
    for key in ("ships", "cnShips"):
        for ship in document.get(key, []):
            idx = str(ship.get("idx") or "").strip()
            if idx and idx not in seen:
                seen.add(idx)
                indexes.append(idx)
    if not indexes:
        raise RuntimeError(f"{ships_path} 中没有找到船池 indexes")
    return indexes


def fetch_site_info() -> tuple[str, int, str]:
    html = http_get(f"{BASE}/index")
    match = re.search(r"const\s+serverVersion\s*=\s*(\{.*?\});", html, re.S)
    if not match:
        raise RuntimeError("数据库首页里没有 serverVersion")
    versions = json.loads(match.group(1))
    asia = versions.get("ASIA")
    if not isinstance(asia, dict):
        raise RuntimeError(f"serverVersion 中没有 ASIA：{list(versions)}")
    version_id = int(asia["versionId"])
    game_version = str(asia.get("gameVersion") or "")
    return game_version, version_id, f"{BASE}/index"


def _read_table(payload: dict, key: str) -> list:
    raw = payload.get(key)
    if isinstance(raw, str):
        table = json.loads(raw)
    elif isinstance(raw, list):
        table = raw
    else:
        raise RuntimeError(f"get-ship-detail 中没有 {key} 表")
    if not isinstance(table, list):
        raise RuntimeError(f"get-ship-detail 的 {key} 表不是数组")
    return table


def fetch_rarities_and_flags(version_id: int) -> tuple[dict[str, str], dict[str, dict]]:
    """从同一个 get-ship-detail 响应里同时取稀有度、F 技能和雷达标记。

    F = specials 里出现 rageMode（作战指令）或 burstMode（替代射击模式）。
    雷达 = ability 行的 rls 非空。
    atbaManualMode / adrenaline 不属于本工具定义的 F，不计入。
    """
    payload = json.loads(http_get(f"{BASE}/data/get-ship-detail/{version_id}"))
    hull = _read_table(payload, "hull")
    specials = _read_table(payload, "specials")
    ability = _read_table(payload, "ability")

    rarities: dict[str, str] = {}
    flag_indexes: set[str] = set()
    conflicts: list[str] = []
    for row in hull:
        idx = str(row.get("index") or "")
        rarity = row.get("rarity")
        if idx:
            flag_indexes.add(idx)
        if not idx or not rarity:
            continue
        previous = rarities.get(idx)
        if previous is not None and previous != rarity:
            conflicts.append(idx)
        rarities[idx] = str(rarity)
    if conflicts:
        raise RuntimeError(f"同一舰船出现多个稀有度：{conflicts[:10]}")
    if not rarities:
        raise RuntimeError("hull 表没有读到稀有度")

    flags: dict[str, dict] = {
        idx: {"f": False, "r": False} for idx in sorted(flag_indexes)
    }
    for row in ability:
        idx = str(row.get("index") or "")
        if not idx:
            continue
        item = flags.setdefault(idx, {"f": False, "r": False})
        if row.get("rls"):
            item["r"] = True
    for row in specials:
        idx = str(row.get("index") or "")
        if not idx:
            continue
        item = flags.setdefault(idx, {"f": False, "r": False})
        special = row.get("specials") or {}
        if isinstance(special, dict) and ("rageMode" in special or "burstMode" in special):
            item["f"] = True

    if not flags:
        raise RuntimeError("没有从 get-ship-detail 提取到 F/雷达索引")
    if not any(item["f"] for item in flags.values()):
        raise RuntimeError("specials 里没有找到 rageMode/burstMode，无法提取 F 标记")
    if not any(item["r"] for item in flags.values()):
        raise RuntimeError("ability 里没有找到 rls，无法提取雷达标记")
    return rarities, flags


def fetch_skill_trees() -> dict:
    html = http_get(f"{BASE}/skill")
    data = extract_js_json_parse(html, "skillData")
    raw_skills = data.get("skills")
    if not isinstance(raw_skills, dict):
        raise RuntimeError("skillData 中没有 skills")
    classes: dict[str, list[list[dict]]] = {}
    for ship_class, tiers in raw_skills.items():
        class_tiers: list[list[dict]] = []
        for tier_index, tier in enumerate(tiers):
            skills: list[dict] = []
            for skill in tier:
                skill_id = str(skill.get("index") or "").strip()
                name = str(skill.get("name") or "").strip()
                if not skill_id or not name:
                    raise RuntimeError(f"技能缺少 index/name：{skill}")
                skills.append(
                    {
                        "id": skill_id,
                        "name": name,
                        # 技能树行号就是点数：第一行 1 点，第四行 4 点。
                        "cost": tier_index + 1,
                    }
                )
            class_tiers.append(skills)
        classes[str(ship_class)] = class_tiers
    if not classes:
        raise RuntimeError("skillData 中没有舰种技能树")
    return classes


def parse_ship_page(html: str, expected_idx: str) -> tuple[list[list[str]], dict[str, dict]]:
    ship = extract_js_json_parse(html, "ship")
    page_idx = str(ship.get("index") or "")
    if page_idx != expected_idx:
        raise RuntimeError(f"配件页 index 不一致：期望 {expected_idx}，页面是 {page_idx}")
    raw_slots = ship.get("modernization")
    if not isinstance(raw_slots, list):
        raise RuntimeError("ship.modernization 缺失")

    slots: list[list[str]] = []
    catalog: dict[str, dict] = {}
    for raw_slot in raw_slots:
        slot_ids: list[str] = []
        for item in raw_slot or []:
            if not isinstance(item, dict):
                continue
            item_id = str(item.get("index") or "").strip()
            if not item_id:
                continue
            name = str(item.get("name") or "").strip() or item_id
            item_type = item.get("type")
            try:
                item_type = int(item_type)
            except (TypeError, ValueError):
                item_type = 0
            previous = catalog.get(item_id)
            if previous is not None and previous["name"] != name:
                raise RuntimeError(
                    f"配件 {item_id} 名称不一致：{previous['name']} / {name}"
                )
            catalog[item_id] = {"name": name, "type": item_type}
            slot_ids.append(item_id)
        slots.append(slot_ids)

    while slots and not slots[-1]:
        slots.pop()
    return slots, catalog


def fetch_equipment(
    indexes: list[str],
    version_id: int,
    cache_root: Path,
    workers: int,
    refresh_cache: bool,
) -> tuple[dict[str, list[list[str]]], dict[str, dict], list[str]]:
    cache_dir = cache_root / str(version_id)
    cache_dir.mkdir(parents=True, exist_ok=True)

    def load_one(idx: str):
        page_path = cache_dir / f"{idx}.html"
        html = None
        if not refresh_cache and page_path.exists():
            try:
                html = page_path.read_text(encoding="utf-8")
                slots, catalog = parse_ship_page(html, idx)
                return idx, slots, catalog, False
            except Exception:
                html = None
        if html is None:
            url = f"{BASE}/detail/{version_id}-{idx}"
            html = http_get(url)
            page_path.write_text(html, encoding="utf-8")
            time.sleep(0.08)
        slots, catalog = parse_ship_page(html, idx)
        return idx, slots, catalog, True

    ships: dict[str, list[list[str]]] = {}
    catalog: dict[str, dict] = {}
    failed: list[str] = []
    completed = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {executor.submit(load_one, idx): idx for idx in indexes}
        for future in concurrent.futures.as_completed(futures):
            idx = futures[future]
            try:
                ship_idx, slots, items, _ = future.result()
                ships[ship_idx] = slots
                for item_id, item in items.items():
                    previous = catalog.get(item_id)
                    if previous is not None and previous != item:
                        raise RuntimeError(f"配件 {item_id} 元数据不一致")
                    catalog[item_id] = item
            except Exception as error:
                failed.append(f"{idx}: {error}")
                print(f"  ! {idx} 失败：{error}", file=sys.stderr)
            completed += 1
            if completed % 25 == 0 or completed == len(indexes):
                print(f"  配件页 {completed}/{len(indexes)}，失败 {len(failed)}", flush=True)
    return ships, catalog, failed


def main() -> None:
    parser = argparse.ArgumentParser(description="刷新浩舰 iWarship WoWSDB 数据")
    parser.add_argument(
        "--ships",
        default=str(Path(__file__).resolve().parent.parent / "ships.json"),
        help="当前船池文件（用于确定要抓取哪些船的配件）",
    )
    parser.add_argument(
        "--out-dir",
        default=str(Path(__file__).resolve().parent),
        help="输出目录（默认 src/）",
    )
    parser.add_argument("--version-id", type=int, default=None, help="覆盖数据库 versionId")
    parser.add_argument("--skip-equipment", action="store_true", help="只刷新稀有度、技能树和 F/雷达")
    parser.add_argument(
        "--all-site-ships",
        action="store_true",
        help="按浩舰 hull 里的全部舰船抓配件，而不是只按当前 ships.json 船池",
    )
    parser.add_argument("--workers", type=int, default=3, help="配件页并发数")
    parser.add_argument(
        "--cache-dir",
        default=str(Path(tempfile.gettempdir()) / "iwarship-detail-cache"),
        help="配件页缓存目录",
    )
    parser.add_argument("--refresh-cache", action="store_true", help="忽略缓存重新抓取配件页")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    ships_path = Path(args.ships)
    game_version, version_id, source_url = fetch_site_info()
    if args.version_id is not None:
        version_id = args.version_id
    print(f"浩舰版本：{game_version}（versionId={version_id}）")

    rarities, flags = fetch_rarities_and_flags(version_id)
    rarities_payload = {
        "source": f"{BASE}/data/get-ship-detail/{version_id}",
        "site": source_url,
        "gameVersion": game_version,
        "versionId": version_id,
        "fetchedAt": now_iso(),
        "rarities": rarities,
    }
    flags_payload = {
        "source": f"{BASE}/data/get-ship-detail/{version_id}",
        "site": source_url,
        "gameVersion": game_version,
        "versionId": version_id,
        "fetchedAt": now_iso(),
        "method": "specials.rageMode / specials.burstMode；ability.rls",
        "flags": flags,
    }
    f_count = sum(1 for item in flags.values() if item["f"])
    radar_count = sum(1 for item in flags.values() if item["r"])
    print(f"稀有度：{len(rarities)} 艘")
    print(f"F / 雷达：{len(flags)} 个索引，F {f_count} 艘，雷达 {radar_count} 艘")

    skills = fetch_skill_trees()
    skills_payload = {
        "source": f"{BASE}/skill",
        "site": source_url,
        "gameVersion": game_version,
        "versionId": version_id,
        "fetchedAt": now_iso(),
        "classes": skills,
    }
    print(f"技能树：{', '.join(f'{name}({sum(len(t) for t in tiers)}个)' for name, tiers in skills.items())}")

    if args.skip_equipment:
        atomic_write(out_dir / "iwarship_rarity.json", rarities_payload)
        atomic_write(out_dir / "iwarship_skills.json", skills_payload)
        atomic_write(out_dir / "iwarship_flags.json", flags_payload)
        print("已写入 iwarship_rarity.json / iwarship_skills.json / iwarship_flags.json")
        return

    indexes = sorted(rarities) if args.all_site_ships else read_pool_indexes(ships_path)
    print(f"配件页：按{'浩舰全部舰船' if args.all_site_ships else '当前船池'} {len(indexes)} 艘逐舰抓取，缓存 {args.cache_dir}")
    ships, catalog, failed = fetch_equipment(
        indexes,
        version_id,
        Path(args.cache_dir),
        max(1, args.workers),
        args.refresh_cache,
    )
    equipment_payload = {
        "source": f"{BASE}/detail/{version_id}-{{shipIndex}}",
        "site": source_url,
        "gameVersion": game_version,
        "versionId": version_id,
        "fetchedAt": now_iso(),
        "shipCount": len(ships),
        "catalog": catalog,
        "ships": ships,
    }
    if failed:
        print(f"有 {len(failed)} 艘配件页失败，本次不改写数据文件（下次会复用缓存）：", file=sys.stderr)
        for line in failed[:20]:
            print(f"  {line}", file=sys.stderr)
        raise SystemExit(1)

    # 等稀有度、技能、F/雷达、配件全部成功后再一起落盘，避免自动更新读到半套数据。
    atomic_write(out_dir / "iwarship_rarity.json", rarities_payload)
    atomic_write(out_dir / "iwarship_skills.json", skills_payload)
    atomic_write(out_dir / "iwarship_flags.json", flags_payload)
    atomic_write(out_dir / "iwarship_equipment.json", equipment_payload)
    print(f"配件：{len(ships)} 艘，{len(catalog)} 项 -> iwarship_equipment.json")
    print("已写入 iwarship_rarity.json / iwarship_skills.json / iwarship_flags.json / iwarship_equipment.json")


if __name__ == "__main__":
    main()
