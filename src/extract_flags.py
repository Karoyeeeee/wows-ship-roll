#!/usr/bin/env python3
"""从战舰世界客户端的 GameParams.data 提取 F 技能 / 雷达标记。

用法：
    python extract_flags.py <GameParams.data> --out flags.json \
        --server ASIA --game-version 15.11.0.0.13699633

GameParams.data 可以用 wowsunpack 从游戏客户端解出来（content/GameParams.data）。
脚本只使用 Python 标准库。

判定规则：
  雷达   ShipAbilities 中引用了监视雷达类消耗品（PCY019/PCY020/PCY032/PCY066）
  F 技能 舰船组件中出现 RageMode（作战指令）或 SwitchableModeArtilleryModule（替代射击模式）
"""

from __future__ import annotations

import argparse
import io
import json
import pickle
import zlib
from datetime import datetime, timezone
from pathlib import Path


class _Stub:
    def __setstate__(self, state):
        if isinstance(state, dict):
            self.__dict__.update(state)
        else:
            self._state = state


class GPData(_Stub):
    pass


class TypeInfo(_Stub):
    pass


class GameParamsUnpickler(pickle.Unpickler):
    def find_class(self, module, name):
        if module == "GameParams":
            return {"GPData": GPData, "TypeInfo": TypeInfo}.get(
                name, type(name, (_Stub,), {})
            )
        return super().find_class(module, name)


def load_game_params(path: Path):
    """支持原始 GameParams.data（字节反转 + zlib + pickle）或已解压的 pickle。"""
    raw = path.read_bytes()

    if raw[:1] == b"\x80":
        payload = raw
    else:
        payload = zlib.decompress(raw[::-1])

    obj = GameParamsUnpickler(io.BytesIO(payload)).load()
    if not isinstance(obj, dict):
        raise RuntimeError("GameParams 解析结果不是 dict")
    return obj


def contains_rls_consumable(value, depth=0, seen=None) -> bool:
    if depth > 3:
        return False
    if seen is None:
        seen = set()
    if id(value) in seen:
        return False
    seen.add(id(value))

    data = getattr(value, "__dict__", None)
    if data is not None:
        if data.get("consumableType") == "rls":
            return True
        return any(
            contains_rls_consumable(v, depth + 1, seen)
            for v in data.values()
            if not isinstance(v, (str, int, float, bool, type(None)))
        )
    if isinstance(value, (list, tuple)):
        return any(contains_rls_consumable(v, depth + 1, seen) for v in value)
    if isinstance(value, dict):
        return any(contains_rls_consumable(v, depth + 1, seen) for v in value.values())
    return False


def find_key(value, target, depth=0, max_depth=3) -> bool:
    if depth > max_depth:
        return False

    data = getattr(value, "__dict__", None)
    if data is not None:
        for key, child in data.items():
            if str(key) == target:
                return True
            if find_key(child, target, depth + 1, max_depth):
                return True
        return False

    if isinstance(value, (list, tuple)):
        return any(find_key(v, target, depth + 1, max_depth) for v in value[:12])

    if isinstance(value, dict):
        for key, child in value.items():
            if str(key) == target:
                return True
            if find_key(child, target, depth + 1, max_depth):
                return True

    return False


def extract(gp: dict, region: str = "ASIA") -> dict:
    if region not in gp:
        raise RuntimeError(
            f"没有区域 {region}，可选：{', '.join(k for k in gp if k)}"
        )

    data = gp[region]

    radar_keys = {
        key
        for key, obj in data.items()
        if key.startswith("PCY") and contains_rls_consumable(obj)
    }

    flags: dict[str, dict] = {}
    for key, obj in data.items():
        info = getattr(obj, "__dict__", {})
        type_info = info.get("typeinfo")
        if getattr(type_info, "type", None) != "Ship":
            continue

        idx = info.get("index")
        if not idx:
            continue

        radar = False
        abilities = info.get("ShipAbilities")
        if abilities is not None:
            for slot in abilities.__dict__.values():
                for ability in getattr(slot, "abils", []) or []:
                    ability_key = ability[0] if isinstance(ability, (list, tuple)) else ability
                    if ability_key in radar_keys:
                        radar = True
                        break
                if radar:
                    break

        has_f = find_key(obj, "RageMode") or find_key(
            obj, "SwitchableModeArtilleryModule"
        )

        item = flags.setdefault(str(idx), {"f": False, "r": False})
        item["f"] = bool(item["f"] or has_f)
        item["r"] = bool(item["r"] or radar)

    return flags


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("game_params", help="content/GameParams.data 的路径")
    parser.add_argument("--out", default="flags.json")
    parser.add_argument("--server", default="ASIA")
    parser.add_argument("--game-version", default="")
    args = parser.parse_args()

    gp = load_game_params(Path(args.game_params))
    flags = extract(gp, args.server)

    payload = {
        "gameVersion": args.game_version,
        "server": args.server,
        "source": "World of Warships GameParams.data (local client)",
        "extractedAt": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "flags": flags,
    }
    Path(args.out).write_text(
        json.dumps(payload, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )

    f_count = sum(1 for v in flags.values() if v["f"])
    radar_count = sum(1 for v in flags.values() if v["r"])
    print(f"ship indexes: {len(flags)}  F: {f_count}  radar: {radar_count}")
    print("写入:", Path(args.out).resolve())


if __name__ == "__main__":
    main()
