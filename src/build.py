#!/usr/bin/env python3
"""把双船池（直营服 / 国服）+ F/雷达标记整理出来，并生成单文件小程序。

数据来源：
1. 抽船/src/direct_ships.json    直营服（亚/欧/美，共用 asia 数据）舰船库
2. 抽船/src/cn_ships.json        国服（Yuyuko server=cn）舰船库快照
3. 抽船/src/iwarship_flags.json   浩舰 WoWSDB 的 F / 雷达标记（specials / ability）
4. 抽船/src/wg_ship_ids.json     直营服白名单 / 莱斯塔专属舰船 ID 比对
5. 抽船/src/iwarship_rarity.json 浩舰 WoWSDB 舰船稀有度快照
6. 抽船/src/iwarship_skills.json 浩舰 WoWSDB 舰长技能树快照
7. 抽船/src/iwarship_equipment.json 浩舰 WoWSDB 每艘船可装配件快照

用法：python build.py
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone, timedelta
from pathlib import Path

from source_digest import compute_source_digest

SRC = Path(__file__).resolve().parent
APP = SRC.parent
SHIP_DB = SRC / "direct_ships.json"
CN_SHIP_DB = SRC / "cn_ships.json"
IWSHIP_RARITY = SRC / "iwarship_rarity.json"
IWSHIP_SKILLS = SRC / "iwarship_skills.json"
IWSHIP_FLAGS = SRC / "iwarship_flags.json"
IWSHIP_EQUIPMENT = SRC / "iwarship_equipment.json"

# 这些分组不是当前可正常游玩/使用的独立舰船：
#   preserved     旧版本保留数据（名字里带旧版本日期）
#   clan/event    带方括号的军团战/活动复制体
#   demo*/pt      测试服、未实装或没有数据的记录
#   coopOnly      与正常科技树舰船重复的“仅人机”记录（如施里芬）
EXCLUDED_GROUPS = {
    "preserved",
    "clan",
    "event",
    "unavailable-pt",
    "disabled-pt",
    "coopOnly",
    "demoWithoutStats",
    "demoWithoutStatsPrem",
    "demoWithoutStats-pt",
    "demoWithoutStatsPrem-pt",
}

# 抽船界面的三类船池（银币船 / 金币船 / 特种船）。
# Yuyuko 的 group 分类是 WG 数据里的内部划组，和玩家常说的三类并非一一对应：
#   - upgradeable 是科技树银币船；start 新手船；superShip 超战（银币研发）；
#     earlyAccess 是科技树提前体验、experimental 是试验型，二者都用科技树经济。
#   - premium 是旧式加值船；special 是普通加值船（金币船）；
#     specialUnsellable 是绝版、不可出售的金币船。
#   - ultimate 是 X 级资源/活动特种船。
# 未知分组仍归入特种船，避免以后新增分组时整池更新直接失败。
CATEGORY_ORDER = ["silver", "gold", "special"]
CATEGORY_LABELS = {
    "silver": "银币船",
    "gold": "金币船",
    "special": "特种船",
}
CATEGORY_BY_GROUP = {
    "upgradeable": "silver",
    "start": "silver",
    "superShip": "silver",
    "earlyAccess": "silver",
    "experimental": "silver",
    "premium": "gold",
    "special": "gold",
    "specialUnsellable": "gold",
    "ultimate": "special",
}
UNKNOWN_GROUP_CATEGORY = "special"

LEVEL_MAX = 11
TZ = timezone(timedelta(hours=8))
DIRECT_LABEL = "直营服"
CN_LABEL = "国服"
RARITY_ORDER = ["Common", "Uncommon", "Rare", "Epic", "Legendary"]
DIRECT_EXCLUDE_RULE = (
    "支持 1–11 级直营服舰船；排除非直营服（莱斯塔专属）、辅助舰、测试/未实装、"
    "旧版 preserved、clan/event 方括号重复体、无图记录；排除当前浩舰索引中查不到的舰船。"
)
CN_EXCLUDE_RULE = (
    "支持 1–11 级国服舰船；排除莱斯塔专属、辅助舰、测试/未实装、旧版 preserved、"
    "clan/event 方括号重复体、无图记录；排除当前浩舰索引中查不到的舰船。"
)


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def date_from_meta(meta: dict) -> str:
    built_ms = int(meta.get("builtAt") or 0)
    if built_ms:
        return datetime.fromtimestamp(built_ms / 1000, tz=TZ).strftime("%Y-%m-%d")
    fetched = str(meta.get("fetchedAt") or "").strip()
    if fetched:
        try:
            moment = datetime.fromisoformat(fetched)
            if moment.tzinfo is None:
                moment = moment.replace(tzinfo=TZ)
            return moment.astimezone(TZ).strftime("%Y-%m-%d")
        except ValueError:
            pass
    return ""


def build_pool(
    records: list[dict],
    *,
    direct: bool,
    name_field: str,
    flags: dict,
    wg_ids: set[str],
    lesta_only_ids: set[str],
    rarities: dict[str, str],
) -> tuple[list[dict], dict[str, int]]:
    excluded: dict[str, int] = {}
    included: list[dict] = []

    for rec in records:
        reason = None
        if not isinstance(rec.get("level"), int) or not (1 <= rec["level"] <= LEVEL_MAX):
            reason = f"levelOutside1-{LEVEL_MAX}"
        elif rec.get("type") == "Auxiliary":
            reason = "auxiliary"
        elif rec.get("group") in EXCLUDED_GROUPS:
            reason = "legacyOrTest"
        elif str(rec.get("id")) in lesta_only_ids:
            reason = "lestaOnly"
        elif direct and str(rec.get("id")) not in wg_ids:
            reason = "notDirectServer"
        elif not rec.get("img"):
            reason = "noImage"
        elif clean(rec.get("cn", "")).startswith("[") or clean(rec.get("en", "")).startswith("["):
            reason = "bracketDuplicate"
        elif rec.get("idx") not in flags:
            reason = "notInGameData"

        if reason:
            excluded[reason] = excluded.get(reason, 0) + 1
            continue

        idx = rec["idx"]
        img = clean(rec["img"])
        img_large = img.replace("-medium.png", "-large.png") if "-medium.png" in img else ""
        display_cn = clean(rec.get(name_field)) or clean(rec.get("cn"))
        group = clean(rec.get("group"))
        category = CATEGORY_BY_GROUP.get(group, UNKNOWN_GROUP_CATEGORY)

        included.append(
            {
                "id": rec.get("id"),
                "idx": idx,
                "cn": display_cn,
                "en": clean(rec.get("en")),
                "level": rec["level"],
                "type": rec.get("type"),
                "nation": rec.get("nation"),
                "group": group,
                "category": category,
                "img": img,
                "imgLarge": img_large,
                "rarity": str(rarities.get(idx) or ""),
                "hasF": bool(flags[idx]["f"]),
                "hasRadar": bool(flags[idx]["r"]),
            }
        )

    return included, excluded


def pool_stats(ships: list[dict]) -> dict[str, int]:
    return {
        "count": len(ships),
        "fCount": sum(1 for ship in ships if ship["hasF"]),
        "radarCount": sum(1 for ship in ships if ship["hasRadar"]),
        "bothCount": sum(1 for ship in ships if ship["hasF"] and ship["hasRadar"]),
    }


def rarity_stats(ships: list[dict]) -> dict[str, int]:
    counts = {rarity: 0 for rarity in RARITY_ORDER}
    for ship in ships:
        rarity = ship.get("rarity")
        if rarity:
            counts[rarity] = counts.get(rarity, 0) + 1
    return counts


def category_stats(ships: list[dict]) -> dict[str, int]:
    counts = {category: 0 for category in CATEGORY_ORDER}
    for ship in ships:
        category = ship.get("category")
        if category in counts:
            counts[category] += 1
        else:
            counts[UNKNOWN_GROUP_CATEGORY] = counts.get(UNKNOWN_GROUP_CATEGORY, 0) + 1
    return counts


def build_equipment(raw_equipment: dict, pool_ships: list[dict]) -> dict:
    raw_catalog = raw_equipment.get("catalog") or {}
    raw_ships = raw_equipment.get("ships") or {}
    if not raw_catalog or not raw_ships:
        raise RuntimeError("iwarship_equipment.json 中没有配件数据，请先刷新浩舰数据")

    catalog_ids = sorted(raw_catalog)
    catalog = [
        {
            "name": str(raw_catalog[item_id].get("name") or item_id),
            "type": int(raw_catalog[item_id].get("type") or 0),
        }
        for item_id in catalog_ids
    ]
    id_to_num = {item_id: index for index, item_id in enumerate(catalog_ids)}

    pool_indexes = sorted({ship["idx"] for ship in pool_ships})
    missing = [idx for idx in pool_indexes if idx not in raw_ships]
    if missing:
        raise RuntimeError(
            f"浩舰配件数据缺少 {len(missing)} 艘船：{missing[:10]}（请重新运行 refresh_iwarship.py）"
        )

    ships: dict[str, list[list[int]]] = {}
    for idx in pool_indexes:
        slots: list[list[int]] = []
        for raw_slot in raw_ships.get(idx) or []:
            slot_nums: list[int] = []
            for item_id in raw_slot or []:
                if item_id not in id_to_num:
                    raise RuntimeError(f"{idx} 的配件 {item_id} 不在配件目录中")
                slot_nums.append(id_to_num[item_id])
            slots.append(slot_nums)
        ships[idx] = slots

    missing_ships = [ship["en"] for ship in pool_ships if not any(raw_ships.get(ship["idx"]) or [])]
    if missing_ships:
        print(f"警告：{len(missing_ships)} 艘船没有任何配件槽位：{missing_ships[:10]}")

    return {"catalog": catalog, "ships": ships, "shipCount": len(ships)}


def main() -> None:
    ship_db = json.loads(SHIP_DB.read_text(encoding="utf-8"))
    cn_ship_db = json.loads(CN_SHIP_DB.read_text(encoding="utf-8"))
    flags_doc = json.loads(IWSHIP_FLAGS.read_text(encoding="utf-8"))
    flags = flags_doc["flags"]
    wg_doc = json.loads((SRC / "wg_ship_ids.json").read_text(encoding="utf-8"))
    wg_ids = {str(value) for value in wg_doc.get("wgIds", [])}
    lesta_only_ids = {str(value) for value in wg_doc.get("lestaOnlyIds", [])}
    if not wg_ids:
        raise RuntimeError("wg_ship_ids.json 里没有直营服舰船 ID")

    rarity_doc = json.loads(IWSHIP_RARITY.read_text(encoding="utf-8"))
    skill_doc = json.loads(IWSHIP_SKILLS.read_text(encoding="utf-8"))
    equipment_doc = json.loads(IWSHIP_EQUIPMENT.read_text(encoding="utf-8"))
    rarities = {str(idx): str(rarity) for idx, rarity in rarity_doc.get("rarities", {}).items()}

    direct_ships, direct_excluded = build_pool(
        ship_db["ships"],
        direct=True,
        name_field="cn",
        flags=flags,
        wg_ids=wg_ids,
        lesta_only_ids=lesta_only_ids,
        rarities=rarities,
    )
    cn_ships, cn_excluded = build_pool(
        cn_ship_db["ships"],
        direct=False,
        name_field="cn360",
        flags=flags,
        wg_ids=wg_ids,
        lesta_only_ids=lesta_only_ids,
        rarities=rarities,
    )

    direct_ships.sort(key=lambda s: (s["level"], s["cn"]))
    cn_ships.sort(key=lambda s: (s["level"], s["cn"]))

    missing_rarities = [s["en"] for s in direct_ships + cn_ships if not s.get("rarity")]
    if missing_rarities:
        raise RuntimeError(
            f"有 {len(missing_rarities)} 艘船没有稀有度：{missing_rarities[:10]}（请运行 refresh_iwarship.py）"
        )
    bad_rarities = sorted(
        {s["rarity"] for s in direct_ships + cn_ships if s.get("rarity") not in RARITY_ORDER}
    )
    if bad_rarities:
        raise RuntimeError(f"出现未知稀有度：{bad_rarities}")

    skill_trees = skill_doc.get("classes") or {}
    missing_skill_types = sorted(
        {s["type"] for s in direct_ships + cn_ships if s.get("type") not in skill_trees}
    )
    if missing_skill_types:
        raise RuntimeError(f"缺少这些舰种的舰长技能树：{missing_skill_types}")
    equipment = build_equipment(equipment_doc, direct_ships + cn_ships)
    if not skill_trees or not equipment["catalog"] or not equipment["ships"]:
        raise RuntimeError("浩舰技能树或配件数据为空")

    bad_lesta = [s["en"] for s in direct_ships + cn_ships if str(s["id"]) in lesta_only_ids]
    if bad_lesta:
        raise RuntimeError(f"船池里混入了莱斯塔专属船：{bad_lesta[:5]}")

    unknown_groups = sorted(
        {
            ship["group"]
            for ship in direct_ships + cn_ships
            if ship.get("group") not in CATEGORY_BY_GROUP
        }
    )
    if unknown_groups:
        print(
            "警告：出现未知舰船分组，已归入特种船："
            + ", ".join(unknown_groups)
            + "（请检查 CATEGORY_BY_GROUP）"
        )

    direct_meta = ship_db.get("meta", {})
    cn_meta = cn_ship_db.get("meta", {})
    direct_date = date_from_meta(direct_meta)
    cn_date = date_from_meta(cn_meta)
    built_ms = int(direct_meta.get("builtAt") or 0)
    now = datetime.now(tz=TZ).strftime("%Y-%m-%d %H:%M:%S")

    direct_stats = pool_stats(direct_ships)
    cn_stats = pool_stats(cn_ships)

    direct_pool_meta = {
        "key": "direct",
        "label": DIRECT_LABEL,
        "servers": ["asia", "eu", "na"],
        "server": direct_meta.get("server", "asia"),
        "nameField": "nameCn",
        "source": "Yuyuko 战舰世界开放接口 v3 / encyclopedia/ship/search?server=asia",
        "shipDbTotal": len(ship_db.get("ships", [])),
        "dataDate": direct_date,
        **direct_stats,
        "rarityCounts": rarity_stats(direct_ships),
        "categoryCounts": category_stats(direct_ships),
        "excluded": direct_excluded,
        "excludeRule": DIRECT_EXCLUDE_RULE,
    }
    cn_pool_meta = {
        "key": "cn",
        "label": CN_LABEL,
        "servers": ["cn"],
        "server": cn_meta.get("server", "cn"),
        "nameField": "nameCn360",
        "source": "Yuyuko 战舰世界开放接口 v3 / encyclopedia/ship/search?server=cn",
        "shipDbTotal": len(cn_ship_db.get("ships", [])),
        "dataDate": cn_date,
        **cn_stats,
        "rarityCounts": rarity_stats(cn_ships),
        "categoryCounts": category_stats(cn_ships),
        "excluded": cn_excluded,
        "excludeRule": CN_EXCLUDE_RULE,
    }

    iwarship_version = (
        rarity_doc.get("gameVersion")
        or skill_doc.get("gameVersion")
        or equipment_doc.get("gameVersion")
        or ""
    )
    iwarship_version_id = rarity_doc.get("versionId") or equipment_doc.get("versionId")
    iwarship_fetched_at = equipment_doc.get("fetchedAt") or rarity_doc.get("fetchedAt") or ""
    source_digest = compute_source_digest()

    payload = {
        "meta": {
            "title": "战舰世界 · 组队抽船",
            "dataDate": direct_date,
            "cnDataDate": cn_date,
            "builtAt": now,
            "sourceDigest": source_digest,
            "shipDbSource": direct_pool_meta["source"],
            "shipDbBuiltAt": built_ms,
            "shipDbServer": direct_meta.get("server", "asia"),
            "shipDbTotal": len(ship_db.get("ships", [])),
            "scope": (
                f"直营服（亚/欧/美）与国服双船池；直营服池使用 WG 白名单且不含莱斯塔专属船；"
                f"国服池使用 Yuyuko 国服接口数据；两套船池分别由对应服务器账号读取使用。"
            ),
            "wgOnly": True,
            "wgSnapshot": {
                "directServers": wg_doc.get("directServers", []),
                "fetchedAt": wg_doc.get("fetchedAt", ""),
                "wgCount": len(wg_ids),
                "lestaCount": (wg_doc.get("counts") or {}).get("lesta"),
                "sharedCount": (wg_doc.get("counts") or {}).get("shared"),
                "lestaOnlyCount": len(lesta_only_ids),
            },
            "poolCount": direct_stats["count"],
            "gameVersion": flags_doc.get("gameVersion", ""),
            "flagSource": "浩舰 iWarship WoWSDB / get-ship-detail（specials + ability）",
            "fCount": direct_stats["fCount"],
            "radarCount": direct_stats["radarCount"],
            "bothCount": direct_stats["bothCount"],
            "iwarshipSite": "https://iwarship.net/wowsdb/index",
            "iwarshipVersion": iwarship_version,
            "iwarshipVersionId": iwarship_version_id,
            "iwarshipFetchedAt": iwarship_fetched_at,
            "raritySource": "浩舰 iWarship WoWSDB / get-ship-detail hull rarity",
            "skillSource": "浩舰 iWarship WoWSDB / skill",
            "equipmentSource": "浩舰 iWarship WoWSDB / detail modernization",
            "rarityOrder": RARITY_ORDER,
            "rarityLabels": {
                "Common": "普通",
                "Uncommon": "特殊",
                "Rare": "稀有",
                "Epic": "史诗",
                "Legendary": "传奇",
            },
            "rarityNote": "稀有度只做展示，不参与、也不改变任何抽取概率。",
            "categoryOrder": CATEGORY_ORDER,
            "categoryLabels": CATEGORY_LABELS,
            "categoryByGroup": CATEGORY_BY_GROUP,
            "categoryNotes": {
                "silver": "科技树、超战、抢先体验、试验型等银币/科技树经济舰船",
                "gold": "加值船与绝版加值船（金币船）",
                "special": "X 级资源/活动特种船",
            },
            "skillPointLimit": 21,
            "equipmentCatalogCount": len(equipment["catalog"]),
            "equipmentShipCount": len(equipment["ships"]),
            "fNote": "F 键技能：作战指令（Combat Instructions）或替代射击模式（Alternative Fire Modes）",
            "radarNote": "监视雷达消耗品（Surveillance Radar）",
            "excluded": direct_excluded,
            "excludeRule": DIRECT_EXCLUDE_RULE,
            "levelRange": [1, LEVEL_MAX],
            "pools": {
                "direct": direct_pool_meta,
                "cn": cn_pool_meta,
            },
        },
        "ships": direct_ships,
        "cnShips": cn_ships,
        "skillTrees": skill_trees,
        "equipment": equipment,
    }

    # 方便以后维护的数据文件（美化版）
    (APP / "ships.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8"
    )

    # 内嵌进 HTML 的压缩版
    embedded = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")

    template = (SRC / "index.template.html").read_text(encoding="utf-8")
    style = (SRC / "style.css").read_text(encoding="utf-8")
    core_js = (SRC / "core.js").read_text(encoding="utf-8")
    app_js = (SRC / "app.js").read_text(encoding="utf-8")

    html = template
    html = html.replace("/*__STYLE__*/", style)
    html = html.replace("/*__SHIPS_JSON__*/", embedded)
    html = html.replace("/*__CORE_JS__*/", core_js)
    html = html.replace("/*__APP_JS__*/", app_js)
    (APP / "index.html").write_text(html, encoding="utf-8")

    print(f"直营服舰船库: {direct_pool_meta['shipDbTotal']}  →  船池: {direct_stats['count']}")
    print(f"国服舰船库:   {cn_pool_meta['shipDbTotal']}  →  船池: {cn_stats['count']}")
    print(f"直营服白名单: {len(wg_ids)} 艘；莱斯塔专属: {len(lesta_only_ids)} 艘（均未入池）")
    print("直营服排除明细:", direct_excluded)
    print("国服排除明细:", cn_excluded)
    print(
        f"直营服 F: {direct_stats['fCount']}  雷达: {direct_stats['radarCount']}  两者都有: {direct_stats['bothCount']}"
    )
    print(
        f"国服 F: {cn_stats['fCount']}  雷达: {cn_stats['radarCount']}  两者都有: {cn_stats['bothCount']}"
    )
    print(
        f"稀有度（直营服）: {rarity_stats(direct_ships)}  （国服）: {rarity_stats(cn_ships)}"
    )
    print(
        f"类型（直营服）: {category_stats(direct_ships)}  （国服）: {category_stats(cn_ships)}"
    )
    print(
        f"技能树：{', '.join(f'{name}({sum(len(tier) for tier in tiers)}个)' for name, tiers in skill_trees.items())}"
    )
    print(
        f"配件：{equipment['shipCount']} 艘船，目录 {len(equipment['catalog'])} 项"
    )
    print("数据指纹:", source_digest[:16])
    print("写入:", APP / "index.html")
    print("写入:", APP / "ships.json")


if __name__ == "__main__":
    main()
