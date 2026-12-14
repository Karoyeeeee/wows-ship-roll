#!/usr/bin/env python3
r"""从本机 WoWS 客户端自动提取 F 技能 / 雷达标记。

游戏版本更新后，game_info.xml 的 client installed 版本会变化。这个脚本：
1. 读取当前客户端版本与 bin/<build>/idx；
2. 用客户端目录里的 wowsunpack.exe 解出 content/GameParams.data；
3. 调 extract_flags.extract() 生成 flags.json。

不依赖手动找 GameParams 路径。客户端目录可在 auto_update_config.json 里配置。

用法：
    python refresh_flags_from_client.py
    python refresh_flags_from_client.py --out flags.json --game-dir E:\wws\World_of_Warships
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from extract_flags import extract as extract_flags_map, load_game_params
from wows_client import SRC, build_id_from_version, parse_game_info_version, pick_game_client

DEFAULT_OUT = SRC / "flags.json"
SERVER = "ASIA"
SOURCE = "World of Warships GameParams.data (local client)"


def _game_dir_from_args(value: str | None):
    if value:
        path = Path(value).expanduser()
        if not path.is_dir():
            raise RuntimeError(f"游戏目录不存在：{path}")
        version = parse_game_info_version(path)
        if not version:
            raise RuntimeError(f"没有在游戏目录找到 game_info.xml 客户端版本：{path}")
        return {
            "path": path,
            "version": version,
            "build": build_id_from_version(version),
        }
    return pick_game_client()


def _extract_game_params(client: dict) -> Path:
    game_dir: Path = client["path"]
    version: str = client["version"]
    build: str = client.get("build") or build_id_from_version(version)
    if not build:
        raise RuntimeError(f"无法从客户端版本取得 build 编号：{version}")
    idx_dir = game_dir / "bin" / build / "idx"
    if not idx_dir.is_dir():
        raise RuntimeError(f"客户端版本 {version} 的 bin\\{build}\\idx 不存在，游戏可能还没更新完")
    unpacker = game_dir / "wowsunpack.exe"
    if not unpacker.exists():
        raise RuntimeError(f"找不到 wowsunpack.exe，无法自动解包 GameParams：{unpacker}")

    cache_root = Path(tempfile.gettempdir()) / "wows-roll-auto-update" / "gameparams" / build
    game_params = cache_root / "content" / "GameParams.data"
    if game_params.exists() and game_params.stat().st_size > 1_000_000:
        return game_params

    if cache_root.exists():
        shutil.rmtree(cache_root, ignore_errors=True)
    cache_root.mkdir(parents=True, exist_ok=True)
    command = [
        str(unpacker),
        f"bin\\{build}\\idx",
        "-x",
        "-p",
        r"..\..\..\res_packages",
        "-I",
        "content/GameParams.data",
        "-o",
        str(cache_root),
    ]
    result = subprocess.run(
        command,
        cwd=str(game_dir),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
        creationflags=(getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0),
    )
    if result.returncode != 0 or not game_params.exists():
        tail = (result.stdout or "")[-1200:] + (result.stderr or "")[-1200:]
        raise RuntimeError(
            f"wowsunpack 解包 GameParams 失败（退出码 {result.returncode}）：{tail.strip()}"
        )
    if game_params.stat().st_size <= 1_000_000:
        raise RuntimeError(f"解包出的 GameParams.data 过小，可能不完整：{game_params}")
    return game_params


def build_flags_document(client: dict) -> dict:
    game_params = _extract_game_params(client)
    game_params = Path(game_params)
    try:
        gp = load_game_params(game_params)
    except Exception:
        # 缓存可能被中断解包损坏，清掉重来一次
        shutil.rmtree(game_params.parents[1], ignore_errors=True)
        game_params = _extract_game_params(client)
        gp = load_game_params(game_params)
    flags = extract_flags_map(gp, SERVER)
    return {
        "gameVersion": client["version"],
        "server": SERVER,
        "source": SOURCE,
        "gameDir": str(client["path"]),
        "gameParamsBuild": client.get("build") or build_id_from_version(client["version"]),
        "extractedAt": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "flags": flags,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--game-dir", default="")
    args = parser.parse_args()

    client = _game_dir_from_args(args.game_dir or None)
    if not client:
        raise SystemExit(
            "没有找到 WoWS 客户端；请在 auto_update_config.json 配置 preferredGameDir，或用 --game-dir 指定"
        )

    payload = build_flags_document(client)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    temp = out.with_suffix(out.suffix + ".tmp")
    temp.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    temp.replace(out)

    flags = payload["flags"]
    f_count = sum(1 for value in flags.values() if value.get("f"))
    radar_count = sum(1 for value in flags.values() if value.get("r"))
    print(f"客户端版本：{client['version']}（{client['path']}）")
    print(f"ship indexes: {len(flags)}  F: {f_count}  radar: {radar_count}")
    print("写入:", out.resolve())


if __name__ == "__main__":
    main()
