#!/usr/bin/env python3
"""抽船工具自动更新器。

检测：
- 浩舰 iWarship 的 ASIA 版本号 / 舰船数据版本
- Yuyuko / 浩舰等数据文件是否过期

当版本变化时自动刷新：
- Yuyuko 直营服 / 国服舰船库与直营服 ID 白名单
- 浩舰稀有度 / 技能树 / F-雷达 / 配件
- 重新生成 index.html 和 ships.json

用法：
    python auto_update.py              # 检查并更新一次（前台）
    python auto_update.py --check      # 只显示状态，不修改
    python auto_update.py --watch      # 后台循环检查（由 打开抽船.bat 启动）
    python auto_update.py --stop       # 让后台循环退出
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import traceback
import urllib.request
from datetime import datetime
from pathlib import Path

from source_digest import (
    APP,
    CN_SHIPS,
    DIRECT_SHIPS,
    IWSHIP_EQUIPMENT,
    IWSHIP_FLAGS,
    IWSHIP_RARITY,
    IWSHIP_SKILLS,
    SRC,
    WG_IDS,
    compute_source_digest,
)

BASE = "https://iwarship.net/wowsdb"
USER_AGENT = "DSH-WoWS-ShipRoll/1.0.0"
LOG_FILE = APP / "auto_update.log"
UPDATE_LOCK = APP / ".auto_update.lock"
WATCH_LOCK = APP / ".auto_update_watch.lock"
STOP_FILE = APP / "auto_update.stop"

UPDATE_INTERVAL_DEFAULT = 1800
REQUIRED_SOURCE_FILES = (
    DIRECT_SHIPS,
    CN_SHIPS,
    WG_IDS,
    IWSHIP_RARITY,
    IWSHIP_SKILLS,
    IWSHIP_FLAGS,
    IWSHIP_EQUIPMENT,
)
IWSHIP_FILES = (IWSHIP_RARITY, IWSHIP_SKILLS, IWSHIP_FLAGS, IWSHIP_EQUIPMENT)
SHIP_FILES = (DIRECT_SHIPS, CN_SHIPS, WG_IDS)


def now_text() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def load_config() -> dict:
    path = APP / "auto_update_config.json"
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


class Reporter:
    def __init__(self, console: bool, *, log: bool = True):
        self.console = console
        self.log = log
        self._rotate_log()

    def _rotate_log(self) -> None:
        if not self.log:
            return
        try:
            if LOG_FILE.exists() and LOG_FILE.stat().st_size > 2_000_000:
                backup = LOG_FILE.with_name(LOG_FILE.name + ".1")
                if backup.exists():
                    backup.unlink()
                LOG_FILE.replace(backup)
        except OSError:
            pass

    def write(self, line) -> None:
        text = f"{now_text()} {line}"
        if self.console:
            try:
                print(text, flush=True)
            except Exception:
                pass
        if self.log:
            try:
                with LOG_FILE.open("a", encoding="utf-8") as handle:
                    handle.write(text + "\n")
            except OSError:
                pass


class ExclusiveFileLock:
    """Windows 文件锁；进程崩溃也会由系统自动释放。"""

    def __init__(self, path: Path):
        self.path = path
        self.fd: int | None = None

    def acquire(self) -> bool:
        path = Path(self.path)
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(str(path), os.O_CREAT | os.O_RDWR, 0o600)
        try:
            if os.name == "nt":
                import msvcrt

                if os.fstat(fd).st_size == 0:
                    os.write(fd, b"0")
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(fd)
            return False
        try:
            os.ftruncate(fd, 0)
            os.write(fd, str(os.getpid()).encode("ascii", errors="replace"))
            os.lseek(fd, 0, os.SEEK_SET)
        except OSError:
            pass
        self.fd = fd
        return True

    def release(self) -> None:
        if self.fd is None:
            return
        try:
            if os.name == "nt":
                import msvcrt

                os.lseek(self.fd, 0, os.SEEK_SET)
                msvcrt.locking(self.fd, msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(self.fd, fcntl.LOCK_UN)
        except OSError:
            pass
        try:
            os.close(self.fd)
        finally:
            self.fd = None


def read_json(path: Path):
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def read_iws_versions() -> dict:
    values = {}
    for name, path in (
        ("rarity", IWSHIP_RARITY),
        ("skills", IWSHIP_SKILLS),
        ("flags", IWSHIP_FLAGS),
        ("equipment", IWSHIP_EQUIPMENT),
    ):
        document = read_json(path) or {}
        values[name] = {
            "versionId": document.get("versionId"),
            "gameVersion": str(document.get("gameVersion") or ""),
        }
    return values


def iws_matches(iws_versions: dict, site: dict) -> bool:
    site_id = site.get("versionId")
    site_game = str(site.get("gameVersion") or "")
    for item in iws_versions.values():
        if item.get("versionId") != site_id:
            return False
        if site_game and item.get("gameVersion") != site_game:
            return False
    return True


def source_files_missing() -> list[Path]:
    return [path for path in REQUIRED_SOURCE_FILES if not path.exists()]


def ship_sources_due(max_age_hours: float) -> bool:
    """直营服 / 国服 / 白名单任意一个超过最大间隔就刷新，失败的文件会在下次重试。"""
    if max_age_hours <= 0:
        return True
    max_age_seconds = max_age_hours * 3600
    now = time.time()
    for path in SHIP_FILES:
        if not path.exists():
            return True
        if now - path.stat().st_mtime > max_age_seconds:
            return True
    return False


def refresh_ship_lists(reporter: Reporter) -> bool:
    """刷新直营服、国服和直营服 ID 白名单。某个失败不影响另两个。"""
    direct_args = ["--server", "asia"]
    plugin_ships = APP.parent / "wows-plugin" / "data" / "ships.json"
    if plugin_ships.exists():
        direct_args += ["--mirror", str(plugin_ships)]
    commands = (
        ("refresh_direct_ships.py", direct_args),
        ("refresh_cn_ships.py", ["--out", str(CN_SHIPS)]),
        ("refresh_wg_ids.py", ["--out", str(WG_IDS)]),
    )
    all_ok = True
    for script, args in commands:
        if not run_child(script, args, reporter):
            all_ok = False
    return all_ok


def check_site_version() -> dict | None:
    url = f"{BASE}/index"
    last_error: Exception | None = None
    for attempt in range(2):
        try:
            request = urllib.request.Request(
                url,
                headers={
                    "User-Agent": USER_AGENT,
                    "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
                },
            )
            with urllib.request.urlopen(request, timeout=20) as response:
                raw = response.read()
                charset = response.headers.get_content_charset() or "utf-8"
                html = raw.decode(charset, errors="replace")
            match = re.search(r"const\s+serverVersion\s*=\s*(\{.*?\});", html, re.S)
            if not match:
                raise RuntimeError("数据库首页里没有 serverVersion")
            versions = json.loads(match.group(1))
            asia = versions.get("ASIA")
            if not isinstance(asia, dict):
                raise RuntimeError("serverVersion 中没有 ASIA")
            return {
                "versionId": int(asia["versionId"]),
                "gameVersion": str(asia.get("gameVersion") or ""),
            }
        except Exception as error:  # noqa: BLE001 - 网络检查失败时继续用旧数据
            last_error = error
            if attempt == 0:
                time.sleep(2)
    return {"error": str(last_error)}


def run_child(script: str, args: list[str], reporter: Reporter) -> bool:
    command = [sys.executable, str(SRC / script)] + [str(value) for value in args]
    reporter.write(f"[run] {script} {' '.join(str(value) for value in args)}")
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    creationflags = 0
    if os.name == "nt" and Path(sys.executable).name.lower() == "pythonw.exe":
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        process = subprocess.Popen(
            command,
            cwd=str(APP),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            env=env,
            creationflags=creationflags,
        )
    except OSError as error:
        reporter.write(f"  ! 无法启动 {script}: {error}")
        return False
    if process.stdout is not None:
        for line in process.stdout:
            reporter.write("  " + line.rstrip())
    code = process.wait()
    if code != 0:
        reporter.write(f"  ! {script} 退出码 {code}")
    return code == 0


def build_status(console: bool = True, *, log: bool = True) -> dict:
    reporter = Reporter(console, log=log)
    site = check_site_version()
    site_ok = site is not None and "error" not in site
    iws = read_iws_versions()
    missing = source_files_missing()
    site_changed = bool(site_ok and not iws_matches(iws, site))
    config = load_config()
    ship_refresh_hours_raw = config.get("shipRefreshHours", 24)
    if ship_refresh_hours_raw in (None, ""):
        ship_refresh_hours_raw = 24
    try:
        ship_refresh_hours = float(ship_refresh_hours_raw)
    except (TypeError, ValueError):
        ship_refresh_hours = 24
    ship_due = bool(
        site_changed
        or any(path in SHIP_FILES for path in missing)
        or ship_sources_due(ship_refresh_hours)
    )
    iws_due = bool(
        site_changed or any(path in IWSHIP_FILES for path in missing)
    )
    try:
        source_digest = compute_source_digest()
        digest_error = ""
    except Exception as error:  # noqa: BLE001
        source_digest = ""
        digest_error = str(error)

    built_meta = (read_json(APP / "ships.json") or {}).get("meta") or {}
    built_digest = str(built_meta.get("sourceDigest") or "")
    built_stale = bool(
        not (APP / "index.html").exists()
        or not built_digest
        or source_digest != built_digest
    )

    reporter.write("自动更新状态：")
    if site_ok:
        reporter.write(
            f"  浩舰 ASIA：{site['gameVersion']} (versionId={site['versionId']})"
        )
    else:
        reporter.write(f"  浩舰 ASIA：检查失败（{site.get('error') if site else '未知错误'}）")
    for name, item in iws.items():
        reporter.write(
            f"  本地浩舰 {name}：{item['gameVersion']} (versionId={item['versionId']})"
        )
    if missing:
        reporter.write("  缺失文件：" + ", ".join(str(path.name) for path in missing))
    reporter.write(f"  数据/代码指纹：{source_digest[:16] if source_digest else '无法计算'}")
    reporter.write(f"  已构建指纹：{built_digest[:16] if built_digest else '无'}")
    if digest_error:
        reporter.write(f"  指纹计算失败：{digest_error}")
    reporter.write(f"  舰船列表每日刷新：{'需要' if ship_due else '暂不需要'}")
    reporter.write(
        "  需要更新："
        + (
            "是"
            if (
                site_changed
                or ship_due
                or built_stale
                or missing
                or not site_ok
                or digest_error
            )
            else "否"
        )
    )
    return {
        "site": site,
        "siteOk": site_ok,
        "iws": iws,
        "siteChanged": site_changed,
        "shipDue": ship_due,
        "iwsDue": iws_due,
        "missing": missing,
        "sourceDigest": source_digest,
        "digestError": digest_error,
        "builtDigest": built_digest,
        "builtStale": built_stale,
        "reporter": reporter,
    }


def check_only() -> int:
    status = build_status(console=True, log=False)
    needed = bool(
        status["siteChanged"]
        or status["shipDue"]
        or status["iwsDue"]
        or status["builtStale"]
        or status["missing"]
        or status["digestError"]
        or not status["siteOk"]
    )
    return 1 if needed else 0


def update_once(
    console: bool = True,
    *,
    lock: bool = True,
    force: bool = False,
    force_ships: bool = False,
) -> int:
    config = load_config()
    if not config.get("enabled", True) and not force:
        return 0
    reporter = Reporter(console)
    reporter.write("自动更新检查开始")

    file_lock = ExclusiveFileLock(UPDATE_LOCK) if lock else None
    if file_lock is not None and not file_lock.acquire():
        reporter.write("另一个数据更新正在进行，跳过本次检查")
        return 0

    try:
        site = check_site_version()
        site_ok = site is not None and "error" not in site
        if not site_ok:
            reporter.write(f"浩舰版本检查失败：{site.get('error') if site else '未知错误'}")
        iws_versions = read_iws_versions()
        missing = source_files_missing()
        site_changed = bool(force or (site_ok and not iws_matches(iws_versions, site)))
        iws_missing = any(path in IWSHIP_FILES for path in missing)
        ship_missing = any(path in SHIP_FILES for path in missing)
        ship_refresh_hours_raw = config.get("shipRefreshHours", 24)
        if ship_refresh_hours_raw in (None, ""):
            ship_refresh_hours_raw = 24
        try:
            ship_refresh_hours = float(ship_refresh_hours_raw)
        except (TypeError, ValueError):
            ship_refresh_hours = 24
        ship_due = bool(
            force
            or force_ships
            or site_changed
            or ship_missing
            or ship_sources_due(ship_refresh_hours)
        )
        iws_due = bool(force or site_changed or iws_missing)

        if ship_due:
            reporter.write("刷新 Yuyuko 舰船列表 / 国服 / 直营服白名单")
            if not refresh_ship_lists(reporter):
                reporter.write("舰船列表有部分刷新失败，稍后重试")

        if iws_due:
            reporter.write("检测到浩舰/数据库版本变化，刷新稀有度、技能树、F/雷达和配件")
            if not run_child(
                "refresh_iwarship.py",
                [
                    "--out-dir",
                    str(SRC),
                    "--ships",
                    str(APP / "ships.json"),
                    "--all-site-ships",
                ],
                reporter,
            ):
                reporter.write("浩舰数据刷新未完成，稍后重试")

        # 重新判断是否还有未完成的版本更新。
        site_now = site if site_ok else None
        iws_now = read_iws_versions()
        site_pending = bool(site_now and not iws_matches(iws_now, site_now))
        missing_now = source_files_missing()
        if site_pending:
            reporter.write("浩舰数据尚未完全对齐，等待下一次自动重试")
            return 1
        if missing_now:
            reporter.write(
                "仍有数据文件缺失，暂不重建：" + ", ".join(path.name for path in missing_now)
            )
            return 1

        current_digest = compute_source_digest()
        built_meta = (read_json(APP / "ships.json") or {}).get("meta") or {}
        built_digest = str(built_meta.get("sourceDigest") or "")
        if source_digest_build_needed(current_digest, built_digest):
            reporter.write("数据/代码有变化，重建 index.html / ships.json")
            if not run_child("build.py", [], reporter):
                reporter.write("构建失败，保留上一版 index.html")
                return 1
            built_meta = (read_json(APP / "ships.json") or {}).get("meta") or {}
            if str(built_meta.get("sourceDigest") or "") != current_digest:
                reporter.write("构建完成但指纹未对齐，稍后重试")
                return 1
            reporter.write("自动更新完成")
        else:
            reporter.write("已是最新数据，无需重建")
        return 0
    except Exception as error:  # noqa: BLE001 - 后台循环必须能继续运行
        reporter.write(f"自动更新异常：{error}")
        reporter.write(traceback.format_exc())
        return 1
    finally:
        if file_lock is not None:
            file_lock.release()


def source_digest_build_needed(source_digest: str, built_digest: str) -> bool:
    return bool(
        not (APP / "index.html").exists()
        or not built_digest
        or source_digest != built_digest
    )


def sleep_with_stop(seconds: int) -> bool:
    deadline = time.monotonic() + max(1, seconds)
    while time.monotonic() < deadline:
        if STOP_FILE.exists():
            return False
        time.sleep(min(2.0, max(0.0, deadline - time.monotonic())))
    return True


def watch() -> int:
    config = load_config()
    if not config.get("enabled", True) or not config.get("backgroundEnabled", True):
        return 0
    reporter = Reporter(console=False)
    watch_lock = ExclusiveFileLock(WATCH_LOCK)
    if not watch_lock.acquire():
        return 0
    try:
        try:
            STOP_FILE.unlink()
        except FileNotFoundError:
            pass
        interval = max(30, int(config.get("checkIntervalSeconds") or UPDATE_INTERVAL_DEFAULT))
        reporter.write(f"后台自动更新已启动，检查间隔 {interval}s")
        while True:
            config = load_config()
            if not config.get("enabled", True) or not config.get("backgroundEnabled", True):
                reporter.write("后台自动更新已关闭")
                break
            try:
                update_once(console=False)
            except Exception as error:  # noqa: BLE001
                reporter.write(f"后台检查异常：{error}")
            if STOP_FILE.exists():
                reporter.write("收到停止请求，后台自动更新退出")
                break
            if not sleep_with_stop(interval):
                reporter.write("收到停止请求，后台自动更新退出")
                break
        return 0
    except Exception as error:  # noqa: BLE001
        reporter.write(f"后台自动更新异常：{error}")
        reporter.write(traceback.format_exc())
        return 1
    finally:
        try:
            STOP_FILE.unlink()
        except FileNotFoundError:
            pass
        watch_lock.release()


def spawn_watcher() -> bool:
    """启动完全脱离控制台的 --watch 后台进程（由启动器调用）。"""
    config = load_config()
    if not config.get("enabled", True) or not config.get("backgroundEnabled", True):
        return False
    script = Path(__file__).resolve()
    executable = Path(sys.executable).resolve()
    if executable.name.lower() != "pythonw.exe":
        candidate = executable.with_name("pythonw.exe")
        if candidate.exists():
            executable = candidate
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    kwargs = {
        "cwd": str(APP),
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "close_fds": True,
        "env": env,
    }
    if os.name == "nt":
        kwargs["creationflags"] = (
            subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS
        )
    else:
        kwargs["start_new_session"] = True
    try:
        subprocess.Popen([str(executable), str(script), "--watch"], **kwargs)
        return True
    except OSError:
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description="抽船工具自动更新器")
    parser.add_argument("--once", action="store_true", help="检查并更新一次（默认）")
    parser.add_argument("--check", action="store_true", help="只显示版本状态，不更新")
    parser.add_argument("--watch", action="store_true", help="后台循环检查")
    parser.add_argument("--stop", action="store_true", help="通知后台循环退出")
    parser.add_argument("--force", action="store_true", help="强制刷新一次数据")
    parser.add_argument(
        "--force-ships",
        action="store_true",
        help="只强制刷新 Yuyuko 船池（云端每日任务用，不强制重抓浩舰配件）",
    )
    parser.add_argument(
        "--spawn-watcher",
        action="store_true",
        help="单次检查后启动脱离控制台的 --watch 后台进程",
    )
    args = parser.parse_args()

    if args.stop:
        STOP_FILE.parent.mkdir(parents=True, exist_ok=True)
        STOP_FILE.write_text("stop\n", encoding="utf-8")
        print("已请求停止后台自动更新")
        return 0
    if args.check:
        return check_only()
    if args.watch:
        return watch()
    result = update_once(
        console=True,
        force=args.force,
        force_ships=args.force_ships,
    )
    if args.spawn_watcher:
        spawn_watcher()
    return result


if __name__ == "__main__":
    raise SystemExit(main())
