from __future__ import annotations

import csv
import io
import json
import math
import os
import re
import sqlite3
import sys
import threading
import time
import uuid
from collections.abc import Callable
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote, unquote, urljoin, urlparse

import requests
from flask import Flask, jsonify, render_template, request, send_file
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

BASE_DIR = Path(__file__).resolve().parent


def resolve_resource_dir() -> Path:
    """
    解析模板与静态资源目录，兼容源码直跑与 PyInstaller 桌面打包环境。
    """
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        root = Path(meipass)
        for candidate in (root / "xhs-workbench", root):
            if (candidate / "templates").is_dir():
                return candidate
    return BASE_DIR


RESOURCE_DIR = resolve_resource_dir()


def resolve_data_dir() -> Path:
    """
    解析工作台数据存储目录，优先读取环境变量 XHS_WORKBENCH_DATA_DIR，
    便于后续封装为独立桌面应用时将数据与程序目录解耦。
    """
    custom = os.getenv("XHS_WORKBENCH_DATA_DIR", "").strip()
    if custom:
        return Path(custom).expanduser().resolve()
    return BASE_DIR / "data"


DB_PATH = resolve_data_dir() / "xhs_workbench.db"
MCP_BASE = os.getenv("XHS_MCP_BASE", "http://localhost:18060").rstrip("/")
AUTO_REFRESH_SECONDS = int(os.getenv("AUTO_REFRESH_SECONDS", "3600"))
LOGIN_CACHE_TTL_SECONDS = int(os.getenv("LOGIN_CACHE_TTL_SECONDS", "90"))
SPEED_MIN_WINDOW_MINUTES = 30
SEARCH_MIN_LIKES = 100
SEARCH_SAFETY_MAX_ITEMS = 3000
SEARCH_NO_MATCH_SCROLLS = 5
STOP_REASON_LABELS: dict[str, str] = {
    "no_more": "已无更多结果",
    "low_likes_threshold": f"连续{SEARCH_NO_MATCH_SCROLLS}屏无新增百赞笔记",
    "stagnant": "页面加载停滞（可能已到底或网络波动）",
    "max_items": "已达单次扫描安全上限",
    "timeout": "达到单次采集时间上限",
    "round_limit": "达到最大滚动轮数",
    "captcha_or_blocked": "触发平台验证或访问受限",
}
XHS_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/140 Safari/537.36"
URL_RE = re.compile(r"https?://[^\s<>\"'）】，。！？；]+")

app = Flask(
    __name__,
    template_folder=str(RESOURCE_DIR / "templates"),
    static_folder=str(RESOURCE_DIR / "static"),
)

_BACKGROUND_REFRESH_STARTED = False
_BACKGROUND_REFRESH_LOCK = threading.Lock()

COLLECTION_WAKE = threading.Event()
COLLECTION_RUN_LOCK = threading.Lock()
COLLECTION_RUNTIME = {
    "running": False,
    "active_task": "",
    "last_started_at": "",
    "last_finished_at": "",
    "last_error": "",
}
LOGIN_CACHE_LOCK = threading.Lock()
LOGIN_STATUS_CACHE: dict[str, Any] = {
    "data": None,
    "updated_monotonic": 0.0,
    "updated_at": "",
}
SEARCH_JOBS_LOCK = threading.Lock()
SEARCH_JOBS: dict[str, dict[str, Any]] = {}
SEARCH_JOB_ORDER: list[str] = []
ACTIVE_SEARCH_JOB_ID: str = ""
MAX_STORED_SEARCH_JOBS = 20


class McpBusyError(RuntimeError):
    """
    当工作台或 MCP 正在执行其他浏览器任务时抛出的互斥忙异常。
    """


def now_text() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


@contextmanager
def db_conn():
    """
    获取 SQLite 连接上下文管理器，退出时自动提交（异常时回滚）并显式关闭连接。

    NOTE: Python 原生 `with sqlite3.connect(...) as conn:` 仅管理事务不关闭连接，
    改为上下文管理器可避免文件句柄滞留并统一配置 15 秒锁等待超时。
    """
    conn = sqlite3.connect(DB_PATH, timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=15000;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def ensure_column(conn: sqlite3.Connection, table: str, column: str, ddl: str) -> None:
    cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with db_conn() as conn:
        conn.executescript(
            """
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS search_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                keyword TEXT NOT NULL,
                ran_at TEXT NOT NULL,
                result_count INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS latest_search_result (
                id INTEGER PRIMARY KEY CHECK(id = 1),
                keyword TEXT NOT NULL,
                ran_at TEXT NOT NULL,
                result_count INTEGER NOT NULL DEFAULT 0,
                exhausted INTEGER NOT NULL DEFAULT 0,
                rule TEXT NOT NULL DEFAULT '',
                feeds_json TEXT NOT NULL DEFAULT '[]'
            );
            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS account_watch (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL UNIQUE,
                xsec_token TEXT NOT NULL,
                nickname TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                last_error TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS account_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                account_id INTEGER NOT NULL,
                captured_at TEXT NOT NULL,
                followers INTEGER NOT NULL DEFAULT 0,
                following INTEGER NOT NULL DEFAULT 0,
                interactions INTEGER NOT NULL DEFAULT 0,
                note_count INTEGER NOT NULL DEFAULT 0,
                raw_json TEXT NOT NULL,
                FOREIGN KEY(account_id) REFERENCES account_watch(id) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS note_watch (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                feed_id TEXT NOT NULL UNIQUE,
                xsec_token TEXT NOT NULL,
                title TEXT NOT NULL DEFAULT '',
                author TEXT NOT NULL DEFAULT '',
                user_id TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                last_error TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS note_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                note_id INTEGER NOT NULL,
                captured_at TEXT NOT NULL,
                liked INTEGER NOT NULL DEFAULT 0,
                collected INTEGER NOT NULL DEFAULT 0,
                comments INTEGER NOT NULL DEFAULT 0,
                shared INTEGER NOT NULL DEFAULT 0,
                title TEXT NOT NULL DEFAULT '',
                author TEXT NOT NULL DEFAULT '',
                raw_json TEXT NOT NULL,
                FOREIGN KEY(note_id) REFERENCES note_watch(id) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS account_posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                account_id INTEGER NOT NULL,
                feed_id TEXT NOT NULL,
                xsec_token TEXT NOT NULL DEFAULT '',
                title TEXT NOT NULL DEFAULT '',
                cover TEXT NOT NULL DEFAULT '',
                liked INTEGER NOT NULL DEFAULT 0,
                first_seen_at TEXT NOT NULL,
                last_seen_at TEXT NOT NULL,
                is_new INTEGER NOT NULL DEFAULT 0,
                UNIQUE(account_id, feed_id),
                FOREIGN KEY(account_id) REFERENCES account_watch(id) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS keyword_pool_notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                keyword TEXT NOT NULL,
                feed_id TEXT NOT NULL,
                xsec_token TEXT NOT NULL DEFAULT '',
                type TEXT NOT NULL DEFAULT '',
                title TEXT NOT NULL DEFAULT '',
                user_id TEXT NOT NULL DEFAULT '',
                nickname TEXT NOT NULL DEFAULT '',
                avatar TEXT NOT NULL DEFAULT '',
                liked INTEGER NOT NULL DEFAULT 0,
                collected INTEGER NOT NULL DEFAULT 0,
                comments INTEGER NOT NULL DEFAULT 0,
                shared INTEGER NOT NULL DEFAULT 0,
                cover TEXT NOT NULL DEFAULT '',
                publish_date TEXT NOT NULL DEFAULT '',
                first_seen_at TEXT NOT NULL,
                last_seen_at TEXT NOT NULL,
                seen_count INTEGER NOT NULL DEFAULT 1,
                last_run_id INTEGER NOT NULL DEFAULT 0,
                UNIQUE(keyword, feed_id)
            );
            CREATE INDEX IF NOT EXISTS idx_keyword_pool_kw_liked ON keyword_pool_notes(keyword, liked DESC);
            """
        )
        ensure_column(conn, "account_watch", "avatar", "TEXT NOT NULL DEFAULT ''")
        ensure_column(conn, "account_snapshots", "new_notes", "INTEGER NOT NULL DEFAULT 0")
        ensure_column(conn, "account_snapshots", "approx_fields", "TEXT NOT NULL DEFAULT ''")
        ensure_column(conn, "note_watch", "cover", "TEXT NOT NULL DEFAULT ''")
        ensure_column(conn, "note_snapshots", "approx_fields", "TEXT NOT NULL DEFAULT ''")
        ensure_column(conn, "latest_search_result", "scanned_count", "INTEGER NOT NULL DEFAULT 0")
        ensure_column(conn, "latest_search_result", "stop_reason", "TEXT NOT NULL DEFAULT ''")
        ensure_column(conn, "latest_search_result", "rounds", "INTEGER NOT NULL DEFAULT 0")
        ensure_column(conn, "search_runs", "scanned_count", "INTEGER NOT NULL DEFAULT 0")
        ensure_column(conn, "search_runs", "stop_reason", "TEXT NOT NULL DEFAULT ''")
        ensure_column(conn, "search_runs", "rounds", "INTEGER NOT NULL DEFAULT 0")
        ensure_column(conn, "search_runs", "new_count", "INTEGER NOT NULL DEFAULT 0")
        # 首次升级回填：若笔记池为空且存在最近一次搜索结果，平滑导入历史结果。
        pool_cnt = conn.execute("SELECT COUNT(*) FROM keyword_pool_notes").fetchone()[0]
        if pool_cnt == 0:
            latest = conn.execute("SELECT keyword, ran_at, feeds_json FROM latest_search_result WHERE id=1").fetchone()
            if latest and latest["keyword"]:
                try:
                    old_feeds = json.loads(latest["feeds_json"] or "[]")
                except (TypeError, json.JSONDecodeError):
                    old_feeds = []
                if old_feeds:
                    upsert_keyword_pool(conn, str(latest["keyword"]), old_feeds, str(latest["ran_at"] or now_text()), 0)
        # 安全默认：升级后自动采集保持暂停，需用户手动点击“开始采集”。
        conn.execute("INSERT OR IGNORE INTO app_settings(key,value) VALUES('auto_collection_enabled','0')")


def get_setting(key: str, default: str = "") -> str:
    with db_conn() as conn:
        row = conn.execute("SELECT value FROM app_settings WHERE key=?", (key,)).fetchone()
    return str(row["value"]) if row else default


def set_setting(key: str, value: str) -> None:
    with db_conn() as conn:
        conn.execute(
            "INSERT INTO app_settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, str(value)),
        )


def collection_enabled() -> bool:
    return get_setting("auto_collection_enabled", "0") == "1"


def collection_status() -> dict:
    """
    返回自动采集与当前任务占用状态。
    """
    return {
        "enabled": collection_enabled(),
        "running": bool(COLLECTION_RUNTIME["running"]),
        "active_task": str(COLLECTION_RUNTIME.get("active_task") or ""),
        "interval_seconds": AUTO_REFRESH_SECONDS,
        "last_started_at": COLLECTION_RUNTIME["last_started_at"],
        "last_finished_at": COLLECTION_RUNTIME["last_finished_at"],
        "last_error": COLLECTION_RUNTIME["last_error"],
    }


@contextmanager
def try_platform_task(task_name: str):
    """
    非阻塞获取工作台全局平台任务锁，避免手动操作与后台定时任务并发启动浏览器。
    """
    if not COLLECTION_RUN_LOCK.acquire(blocking=False):
        current = COLLECTION_RUNTIME.get("active_task") or "其他采集任务"
        raise McpBusyError(f"正在执行{current}，请稍候")
    COLLECTION_RUNTIME["active_task"] = task_name
    try:
        yield
    finally:
        COLLECTION_RUNTIME["active_task"] = ""
        COLLECTION_RUN_LOCK.release()


def invalidate_login_status_cache() -> None:
    """
    主动清空登录状态缓存，用于退出登录、获取二维码或检测到登录失效时。
    """
    with LOGIN_CACHE_LOCK:
        LOGIN_STATUS_CACHE["data"] = None
        LOGIN_STATUS_CACHE["updated_monotonic"] = 0.0
        LOGIN_STATUS_CACHE["updated_at"] = ""


def _fetch_and_cache_login_status() -> dict[str, Any]:
    """
    向 MCP 发起真实登录状态检查并更新内存缓存。
    """
    login_resp = mcp_call("GET", "/api/v1/login/status", timeout=20)
    login_data = login_resp.get("data") or {}
    if not isinstance(login_data, dict):
        login_data = {}
    with LOGIN_CACHE_LOCK:
        LOGIN_STATUS_CACHE["data"] = dict(login_data)
        LOGIN_STATUS_CACHE["updated_monotonic"] = time.monotonic()
        LOGIN_STATUS_CACHE["updated_at"] = now_text()
    return login_data


def get_login_status(*, force: bool = False) -> tuple[dict[str, Any], bool, bool]:
    """
    获取小红书登录状态，返回 (login_data, from_cache, is_busy)。

    NOTE: 优先命中短期内存缓存以消除每分钟冷启浏览器的风控隐患；
    当采集任务持锁忙碌时直接返回最近缓存值并标记 busy=True，避免状态轮询排队超时。
    """
    now_mono = time.monotonic()
    with LOGIN_CACHE_LOCK:
        cached_data = dict(LOGIN_STATUS_CACHE["data"]) if isinstance(LOGIN_STATUS_CACHE["data"], dict) else None
        age = now_mono - float(LOGIN_STATUS_CACHE["updated_monotonic"])

    if not force and cached_data is not None and age < LOGIN_CACHE_TTL_SECONDS:
        return cached_data, True, False

    if COLLECTION_RUN_LOCK.locked():
        fallback = cached_data if cached_data is not None else {"is_logged_in": collection_enabled()}
        return fallback, True, True

    try:
        login_data = _fetch_and_cache_login_status()
    except McpBusyError:
        fallback = cached_data if cached_data is not None else {"is_logged_in": collection_enabled()}
        return fallback, True, True

    return login_data, False, False


def parse_count(value: Any) -> int:
    """
    将小红书互动数或粉丝数统一解析为非负整数。

    NOTE: 必须先剥离末尾 "+" 再识别单位后缀，且不能使用正则删除非数字字符兜底，
    否则 "10万+" 或 "1.2w" 会被误解析为 0 或 1。
    """
    if value is None or isinstance(value, bool):
        return 0
    if isinstance(value, int):
        return max(0, value)
    if isinstance(value, float):
        return int(round(value)) if math.isfinite(value) and value >= 0 else 0

    text = str(value).strip().replace(",", "")
    if not text:
        return 0
    if text.endswith("+"):
        text = text[:-1].strip()
    if not text:
        return 0

    mult = 1
    lower = text.lower()
    if text.endswith("亿"):
        mult, text = 100_000_000, text[:-1].strip()
    elif text.endswith("万") or lower.endswith("w"):
        mult, text = 10_000, text[:-1].strip()
    elif text.endswith("千") or lower.endswith("k"):
        mult, text = 1_000, text[:-1].strip()

    try:
        num = float(text)
    except ValueError:
        return 0
    if not math.isfinite(num) or num < 0:
        return 0
    return int(round(num * mult))


def unwrap_api_data(result: dict) -> dict:
    data = result.get("data") or {}
    if isinstance(data, dict) and isinstance(data.get("data"), dict):
        data = data["data"]
    return data if isinstance(data, dict) else {}


def mcp_call(method: str, path: str, *, params: dict | None = None, payload: dict | None = None, timeout: int = 90) -> dict:
    url = f"{MCP_BASE}{path}"
    resp = requests.request(method, url, params=params, json=payload, timeout=timeout)
    try:
        data = resp.json()
    except Exception as exc:
        raise RuntimeError(f"MCP 返回非 JSON: HTTP {resp.status_code}") from exc
    if resp.status_code == 409 or (isinstance(data, dict) and data.get("code") == "BROWSER_BUSY"):
        msg = (data.get("error") or data.get("details") or "正在执行其他采集任务，请稍候") if isinstance(data, dict) else "正在执行其他采集任务，请稍候"
        raise McpBusyError(str(msg))
    if resp.status_code >= 400:
        msg = str(data.get("details") or data.get("error") or f"HTTP {resp.status_code}")
        if "未登录" in msg or "请先登录" in msg:
            invalidate_login_status_cache()
        raise RuntimeError(msg)
    if isinstance(data, dict) and data.get("success") is False:
        msg = str(data.get("message") or data.get("error") or "MCP 调用失败")
        if "未登录" in msg or "请先登录" in msg:
            invalidate_login_status_cache()
        raise RuntimeError(msg)
    return data


def note_url(feed_id: str, token: str = "") -> str:
    base = f"https://www.xiaohongshu.com/discovery/item/{feed_id}"
    if not token:
        return base
    return f"{base}?xsec_token={quote(token, safe='')}&xsec_source=pc_search"


def profile_url(user_id: str, token: str = "") -> str:
    base = f"https://www.xiaohongshu.com/user/profile/{user_id}"
    if not token:
        return base
    return f"{base}?xsec_token={quote(token, safe='')}&xsec_source=pc_search"


APPROX_COUNT_MARKERS = ("万", "千", "亿", "w", "k", "+")


def is_approx_count(value: Any) -> bool:
    """
    判断平台返回的原始计数值是否为近似读数（如 "1.2万"、"10万+"、"1.5k"）。
    """
    if value is None or isinstance(value, (bool, int, float)):
        return False
    text = str(value).strip().lower()
    return any(marker in text for marker in APPROX_COUNT_MARKERS)


def publish_datetime_from_feed_id(feed_id: str) -> datetime | None:
    """
    从 24 位 hex feed_id 的前 8 位时间戳还原北京时间 naive datetime，供新笔记窗口判断复用。
    """
    try:
        if len(feed_id) < 8:
            return None
        ts = int(feed_id[:8], 16)
        beijing = timezone(timedelta(hours=8))
        return datetime.fromtimestamp(ts, tz=beijing).replace(tzinfo=None)
    except (TypeError, ValueError, OverflowError):
        return None


def publish_date_from_feed_id(feed_id: str) -> str:
    dt = publish_datetime_from_feed_id(feed_id)
    return dt.strftime("%Y-%m-%d") if dt else ""


def format_watch_error(exc: Exception) -> str:
    """
    为监控刷新错误补充可读的 xsec_token 过期提示。
    """
    msg = str(exc)
    lower = msg.lower()
    token_hints = ("403", "无权限", "无法浏览", "已失效", "xsec_token", "not found in notedetailmap", "userpagedata")
    if any(h in lower or h in msg for h in token_hints) and "重新粘贴分享口令" not in msg:
        return f"{msg}（xsec_token 可能已过期，请重新粘贴分享口令更新）"
    return msg


def renew_watch_tokens_from_feeds(conn: sqlite3.Connection, feeds: list[dict[str, Any]]) -> dict[str, int]:
    """
    当关键词采集或账号主页刷新抓到最新 xsec_token 时，自动静默续期已监控的笔记与账号 token。
    """
    note_renewed = 0
    account_renewed = 0
    seen_users: set[str] = set()
    for feed in feeds:
        token = str(feed.get("xsec_token") or "").strip()
        if not token:
            continue
        feed_id = str(feed.get("feed_id") or "").strip()
        if feed_id:
            cur = conn.execute(
                "UPDATE note_watch SET xsec_token=? WHERE feed_id=? AND xsec_token<>?",
                (token, feed_id, token),
            )
            note_renewed += cur.rowcount or 0
        user_id = str(feed.get("user_id") or "").strip()
        if user_id and user_id not in seen_users:
            seen_users.add(user_id)
            cur = conn.execute(
                "UPDATE account_watch SET xsec_token=? WHERE user_id=? AND xsec_token<>?",
                (token, user_id, token),
            )
            account_renewed += cur.rowcount or 0
    return {"notes": note_renewed, "accounts": account_renewed}


def normalize_feed(feed: dict) -> dict:
    card = feed.get("noteCard") or {}
    user = card.get("user") or {}
    interact = card.get("interactInfo") or {}
    cover = card.get("cover") or {}
    feed_id = feed.get("id", "")
    token = feed.get("xsecToken", "")
    user_id = user.get("userId", "")
    return {
        "feed_id": feed_id,
        "xsec_token": token,
        "type": card.get("type", ""),
        "title": card.get("displayTitle", "") or "（无标题）",
        "user_id": user_id,
        "nickname": user.get("nickname") or user.get("nickName") or "",
        "avatar": user.get("avatar", ""),
        "liked": parse_count(interact.get("likedCount")),
        "liked_raw": str(interact.get("likedCount") or ""),
        "collected": parse_count(interact.get("collectedCount")),
        "collected_raw": str(interact.get("collectedCount") or ""),
        "comments": parse_count(interact.get("commentCount")),
        "comments_raw": str(interact.get("commentCount") or ""),
        "shared": parse_count(interact.get("sharedCount")),
        "shared_raw": str(interact.get("sharedCount") or ""),
        "cover": cover.get("urlDefault") or cover.get("urlPre") or cover.get("url") or "",
        "note_url": note_url(feed_id, token) if feed_id else "",
        "profile_url": profile_url(user_id, token) if user_id else "",
        "publish_date": publish_date_from_feed_id(feed_id) if feed_id else "",
    }


def extract_account_metrics(data: dict) -> dict:
    basic = data.get("userBasicInfo") or {}
    metrics = {"followers": 0, "following": 0, "interactions": 0}
    approx: list[str] = []
    for item in data.get("interactions") or []:
        typ = str(item.get("type", "")).lower()
        name = str(item.get("name", ""))
        raw_count = item.get("count")
        count = parse_count(raw_count)
        if typ == "fans" or "粉丝" in name:
            metrics["followers"] = count
            if is_approx_count(raw_count):
                approx.append("followers")
        elif typ in ("follows", "follow") or "关注" in name:
            metrics["following"] = count
            if is_approx_count(raw_count):
                approx.append("following")
        elif typ == "interaction" or "获赞" in name or "收藏" in name:
            metrics["interactions"] = count
            if is_approx_count(raw_count):
                approx.append("interactions")
    feeds = [normalize_feed(x) for x in (data.get("feeds") or []) if x.get("id")]
    return {
        "nickname": basic.get("nickname", ""),
        "avatar": basic.get("imageb") or basic.get("images") or "",
        "red_id": basic.get("redId", ""),
        "desc": basic.get("desc", ""),
        "followers": metrics["followers"],
        "following": metrics["following"],
        "interactions": metrics["interactions"],
        "note_count": len(feeds),
        "approx_fields": ",".join(sorted(set(approx))),
        "feeds": feeds,
    }


def extract_note_metrics(data: dict) -> dict:
    note = data.get("note") or {}
    interact = note.get("interactInfo") or {}
    user = note.get("user") or {}
    images = note.get("imageList") or []
    cover = ""
    if images:
        cover = images[0].get("urlDefault") or images[0].get("urlPre") or ""
    raw_map = {
        "liked": interact.get("likedCount"),
        "collected": interact.get("collectedCount"),
        "comments": interact.get("commentCount"),
        "shared": interact.get("sharedCount"),
    }
    approx = sorted(k for k, v in raw_map.items() if is_approx_count(v))
    return {
        "title": note.get("title", "") or "（无标题）",
        "author": user.get("nickname") or user.get("nickName") or "",
        "user_id": user.get("userId", ""),
        "liked": parse_count(raw_map["liked"]),
        "collected": parse_count(raw_map["collected"]),
        "comments": parse_count(raw_map["comments"]),
        "shared": parse_count(raw_map["shared"]),
        "approx_fields": ",".join(approx),
        "cover": cover,
    }


def parse_timestamp(text: str) -> datetime | None:
    try:
        return datetime.strptime(text, "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        return None


def parse_approx_fields(raw: Any) -> list[str]:
    """
    将逗号分隔的近似字段字符串解析为去重列表。
    """
    if not raw:
        return []
    return [part.strip() for part in str(raw).split(",") if part.strip()]


def growth_speed_from_snapshots(
    snaps: list[dict[str, Any]],
    fields: list[str],
    min_window_minutes: int = SPEED_MIN_WINDOW_MINUTES,
) -> tuple[dict[str, float | None], float, bool, list[str]]:
    """
    从按 id 降序排列的快照列表中寻找距最新快照至少 min_window_minutes 分钟的最近基准快照计算小时增速。

    NOTE: 避免几秒内连点刷新把 +1 赞放大成几百赞/小时的虚假增速；
    同时返回参与计算的快照中哪些字段为近似读数（如 "1.2万"），供前端显示 ≈ 提示。
    """
    empty_speed: dict[str, float | None] = {f: None for f in fields}
    if len(snaps) < 2:
        return empty_speed, 0.0, False, []

    latest = snaps[0]
    latest_dt = parse_timestamp(str(latest.get("captured_at") or ""))
    if not latest_dt:
        return empty_speed, 0.0, False, []

    base: dict[str, Any] | None = None
    actual_minutes = 0.0
    for candidate in snaps[1:]:
        cand_dt = parse_timestamp(str(candidate.get("captured_at") or ""))
        if not cand_dt:
            continue
        diff_min = (latest_dt - cand_dt).total_seconds() / 60.0
        if actual_minutes == 0.0 and diff_min > 0:
            actual_minutes = round(diff_min, 1)
        if diff_min >= min_window_minutes:
            base = candidate
            actual_minutes = round(diff_min, 1)
            break

    if base is None:
        return empty_speed, actual_minutes, True, sorted(set(parse_approx_fields(latest.get("approx_fields"))))

    hours = max(actual_minutes / 60.0, min_window_minutes / 60.0)
    speed: dict[str, float | None] = {}
    for f in fields:
        speed[f] = round((int(latest.get(f, 0)) - int(base.get(f, 0))) / hours, 1)

    approx_union = sorted(
        set(parse_approx_fields(latest.get("approx_fields"))) | set(parse_approx_fields(base.get("approx_fields")))
    )
    return speed, actual_minutes, False, approx_union


def growth_speed(latest: dict | None, prev: dict | None, fields: list[str]) -> tuple[dict, float]:
    """
    兼容旧调用的辅助封装，内部走最小时间窗口保护逻辑。
    """
    if not latest or not prev:
        return {f: None for f in fields}, 0.0
    speed, minutes, _, _ = growth_speed_from_snapshots([latest, prev], fields)
    return speed, minutes


def refresh_account(account_id: int) -> dict:
    with db_conn() as conn:
        row = conn.execute("SELECT * FROM account_watch WHERE id=?", (account_id,)).fetchone()
        old_ids = {r["feed_id"] for r in conn.execute("SELECT feed_id FROM account_posts WHERE account_id=?", (account_id,)).fetchall()}
        last_snap = conn.execute(
            "SELECT captured_at FROM account_snapshots WHERE account_id=? ORDER BY id DESC LIMIT 1",
            (account_id,),
        ).fetchone()
    if not row:
        raise RuntimeError("账号监控项不存在")
    try:
        result = mcp_call("POST", "/api/v1/user/profile", payload={"user_id": row["user_id"], "xsec_token": row["xsec_token"], "tab": "note"})
        data = unwrap_api_data(result)
        metrics = extract_account_metrics(data)
        captured = now_text()

        # O9: 仅当 feed_id 未记录过且发布时间晚于“上次成功刷新时间 - 1 天”时判为新笔记；
        # 首屏因置顶变动露出的历史老帖静默补录进 account_posts 但不标新。
        last_dt = parse_timestamp(str(last_snap["captured_at"])) if last_snap else None
        cutoff_dt = (last_dt - timedelta(days=1)) if last_dt else None
        new_ids: set[str] = set()
        if old_ids:
            for feed in metrics["feeds"]:
                fid = str(feed["feed_id"])
                if fid in old_ids:
                    continue
                pub_dt = publish_datetime_from_feed_id(fid)
                if cutoff_dt is None or pub_dt is None or pub_dt >= cutoff_dt:
                    new_ids.add(fid)

        with db_conn() as conn:
            conn.execute("UPDATE account_posts SET is_new=0 WHERE account_id=?", (account_id,))
            for feed in metrics["feeds"]:
                is_new = 1 if feed["feed_id"] in new_ids else 0
                conn.execute(
                    """INSERT INTO account_posts(account_id,feed_id,xsec_token,title,cover,liked,first_seen_at,last_seen_at,is_new)
                    VALUES(?,?,?,?,?,?,?,?,?)
                    ON CONFLICT(account_id,feed_id) DO UPDATE SET
                      xsec_token=excluded.xsec_token,title=excluded.title,cover=excluded.cover,liked=excluded.liked,
                      last_seen_at=excluded.last_seen_at,is_new=excluded.is_new""",
                    (account_id, feed["feed_id"], feed["xsec_token"], feed["title"], feed["cover"], feed["liked"], captured, captured, is_new),
                )
            # O11.3: 主页抓到的笔记若正在 note_watch 监控中，自动静默续期其 xsec_token
            renew_watch_tokens_from_feeds(conn, metrics["feeds"])
            conn.execute(
                "UPDATE account_watch SET nickname=?, avatar=?, updated_at=?, last_error='' WHERE id=?",
                (metrics["nickname"] or row["nickname"], metrics["avatar"] or row["avatar"], captured, account_id),
            )
            conn.execute(
                """INSERT INTO account_snapshots(account_id,captured_at,followers,following,interactions,note_count,new_notes,approx_fields,raw_json)
                VALUES(?,?,?,?,?,?,?,?,?)""",
                (
                    account_id, captured, metrics["followers"], metrics["following"],
                    metrics["interactions"], metrics["note_count"], len(new_ids),
                    metrics["approx_fields"], json.dumps(data, ensure_ascii=False),
                ),
            )
        return account_dto(account_id)
    except Exception as exc:
        err_text = format_watch_error(exc)
        with db_conn() as conn:
            conn.execute("UPDATE account_watch SET last_error=?, updated_at=? WHERE id=?", (err_text, now_text(), account_id))
        raise RuntimeError(err_text) from exc


def refresh_note(note_id: int) -> dict:
    with db_conn() as conn:
        row = conn.execute("SELECT * FROM note_watch WHERE id=?", (note_id,)).fetchone()
    if not row:
        raise RuntimeError("笔记监控项不存在")
    try:
        result = mcp_call("POST", "/api/v1/feeds/detail", payload={"feed_id": row["feed_id"], "xsec_token": row["xsec_token"], "load_all_comments": False})
        data = unwrap_api_data(result)
        metrics = extract_note_metrics(data)
        captured = now_text()
        with db_conn() as conn:
            conn.execute(
                "UPDATE note_watch SET title=?, author=?, user_id=?, cover=?, updated_at=?, last_error='' WHERE id=?",
                (metrics["title"] or row["title"], metrics["author"] or row["author"], metrics["user_id"] or row["user_id"], metrics["cover"] or row["cover"], captured, note_id),
            )
            conn.execute(
                """INSERT INTO note_snapshots(note_id,captured_at,liked,collected,comments,shared,title,author,approx_fields,raw_json)
                VALUES(?,?,?,?,?,?,?,?,?,?)""",
                (
                    note_id, captured, metrics["liked"], metrics["collected"],
                    metrics["comments"], metrics["shared"], metrics["title"],
                    metrics["author"], metrics["approx_fields"], json.dumps(data, ensure_ascii=False),
                ),
            )
        return note_dto(note_id)
    except Exception as exc:
        err_text = format_watch_error(exc)
        with db_conn() as conn:
            conn.execute("UPDATE note_watch SET last_error=?, updated_at=? WHERE id=?", (err_text, now_text(), note_id))
        raise RuntimeError(err_text) from exc


def extract_raw_counts_from_snapshot(snap: dict[str, Any] | None, kind: str) -> dict[str, str]:
    """
    从快照的 raw_json 中提取平台原始计数字符串（如 "10万+"、"2.5万"），
    用于前端按小红书习惯直观展示万级数字与 10万+ 标记。
    """
    if not snap or not snap.get("raw_json"):
        return {}
    try:
        data = json.loads(str(snap["raw_json"]))
    except (TypeError, json.JSONDecodeError):
        return {}
    if not isinstance(data, dict):
        return {}

    if kind == "account":
        raw_counts: dict[str, str] = {}
        for item in data.get("interactions") or []:
            typ = str(item.get("type", "")).lower()
            name = str(item.get("name", ""))
            raw_val = str(item.get("count") or "").strip()
            if typ == "fans" or "粉丝" in name:
                raw_counts["followers"] = raw_val
            elif typ in ("follows", "follow") or "关注" in name:
                raw_counts["following"] = raw_val
            elif typ == "interaction" or "获赞" in name or "收藏" in name:
                raw_counts["interactions"] = raw_val
        return raw_counts

    note = data.get("note") or {}
    interact = note.get("interactInfo") or {}
    return {
        "liked": str(interact.get("likedCount") or "").strip(),
        "collected": str(interact.get("collectedCount") or "").strip(),
        "comments": str(interact.get("commentCount") or "").strip(),
        "shared": str(interact.get("sharedCount") or "").strip(),
    }


def account_dto(account_id: int) -> dict:
    with db_conn() as conn:
        row = conn.execute("SELECT * FROM account_watch WHERE id=?", (account_id,)).fetchone()
        snaps = conn.execute("SELECT * FROM account_snapshots WHERE account_id=? ORDER BY id DESC LIMIT 2", (account_id,)).fetchall()
        new_posts = conn.execute("SELECT * FROM account_posts WHERE account_id=? AND is_new=1 ORDER BY id DESC LIMIT 20", (account_id,)).fetchall()
    if not row:
        return {}
    latest = dict(snaps[0]) if snaps else None
    prev = dict(snaps[1]) if len(snaps) > 1 else None
    delta = {f: (latest[f] - prev[f]) if latest and prev else 0 for f in ["followers", "following", "interactions", "note_count"]}
    raw_counts = extract_raw_counts_from_snapshot(latest, "account")
    approx_set = set(parse_approx_fields(latest.get("approx_fields")) if latest else [])
    for k, v in raw_counts.items():
        if is_approx_count(v):
            approx_set.add(k)
    token = row["xsec_token"]
    return {
        "id": row["id"], "user_id": row["user_id"], "nickname": row["nickname"], "avatar": row["avatar"],
        "created_at": row["created_at"], "updated_at": row["updated_at"], "last_error": row["last_error"],
        "profile_url": profile_url(row["user_id"], token), "latest": latest, "delta": delta,
        "approx_fields": sorted(approx_set), "raw_counts": raw_counts,
        "new_notes": [
            {"feed_id": p["feed_id"], "title": p["title"], "liked": p["liked"], "cover": p["cover"], "note_url": note_url(p["feed_id"], p["xsec_token"])}
            for p in new_posts
        ],
    }


def note_dto(note_id: int) -> dict:
    with db_conn() as conn:
        row = conn.execute("SELECT * FROM note_watch WHERE id=?", (note_id,)).fetchone()
        snaps_rows = conn.execute("SELECT * FROM note_snapshots WHERE note_id=? ORDER BY id DESC LIMIT 60", (note_id,)).fetchall()
        acc_token_row = (
            conn.execute("SELECT xsec_token FROM account_watch WHERE user_id=?", (row["user_id"],)).fetchone()
            if row and row["user_id"]
            else None
        )
    if not row:
        return {}
    snaps = [dict(r) for r in snaps_rows]
    latest = snaps[0] if snaps else None
    prev = snaps[1] if len(snaps) > 1 else None
    fields = ["liked", "collected", "comments", "shared"]
    delta = {f: (latest[f] - prev[f]) if latest and prev else 0 for f in fields}
    speed, elapsed_minutes, speed_too_short, speed_approx_fields = growth_speed_from_snapshots(snaps, fields)
    raw_counts = extract_raw_counts_from_snapshot(latest, "note")
    approx_set = set(parse_approx_fields(latest.get("approx_fields")) if latest else [])
    for k, v in raw_counts.items():
        if is_approx_count(v):
            approx_set.add(k)
    profile_token = str(acc_token_row["xsec_token"]) if acc_token_row and acc_token_row["xsec_token"] else row["xsec_token"]
    return {
        "id": row["id"], "feed_id": row["feed_id"], "title": row["title"], "author": row["author"], "user_id": row["user_id"], "cover": row["cover"],
        "created_at": row["created_at"], "updated_at": row["updated_at"], "last_error": row["last_error"], "latest": latest, "delta": delta,
        "speed": speed, "speed_window_minutes": elapsed_minutes, "speed_too_short": speed_too_short,
        "approx_fields": sorted(approx_set), "speed_approx_fields": speed_approx_fields, "raw_counts": raw_counts,
        "note_url": note_url(row["feed_id"], row["xsec_token"]),
        "profile_url": profile_url(row["user_id"], profile_token) if row["user_id"] else "",
    }


def safe_export_value(value: Any) -> Any:
    if value is None:
        return ""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@"):  # 防止表格公式注入
        return "'" + value
    return value


def recent_cutoff_date(days: int = 7) -> str:
    """
    返回距今 days 天前的本地日期字符串（YYYY-MM-DD），用于过滤近 7 天笔记池。
    """
    return (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")


def upsert_keyword_pool(
    conn: sqlite3.Connection,
    keyword: str,
    feeds: list[dict[str, Any]],
    ran_at: str,
    run_id: int,
) -> int:
    """
    将本轮关键词采集结果合并入 keyword_pool_notes，并返回本次新发现的笔记数。

    NOTE: 已有笔记保留 first_seen_at 并递增 seen_count，刷新最新互动数与 xsec_token，
    防止单次搜索排序抖动导致历史已发现笔记丢失。
    """
    existing_ids = {
        str(r["feed_id"])
        for r in conn.execute("SELECT feed_id FROM keyword_pool_notes WHERE keyword=?", (keyword,)).fetchall()
    }
    new_count = 0
    for feed in feeds:
        feed_id = str(feed.get("feed_id") or "").strip()
        if not feed_id:
            continue
        if feed_id not in existing_ids:
            new_count += 1
            existing_ids.add(feed_id)
        conn.execute(
            """INSERT INTO keyword_pool_notes(
                keyword, feed_id, xsec_token, type, title, user_id, nickname, avatar,
                liked, collected, comments, shared, cover, publish_date,
                first_seen_at, last_seen_at, seen_count, last_run_id
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,1,?)
            ON CONFLICT(keyword, feed_id) DO UPDATE SET
                xsec_token=CASE WHEN excluded.xsec_token<>'' THEN excluded.xsec_token ELSE keyword_pool_notes.xsec_token END,
                type=CASE WHEN excluded.type<>'' THEN excluded.type ELSE keyword_pool_notes.type END,
                title=CASE WHEN excluded.title<>'' THEN excluded.title ELSE keyword_pool_notes.title END,
                user_id=CASE WHEN excluded.user_id<>'' THEN excluded.user_id ELSE keyword_pool_notes.user_id END,
                nickname=CASE WHEN excluded.nickname<>'' THEN excluded.nickname ELSE keyword_pool_notes.nickname END,
                avatar=CASE WHEN excluded.avatar<>'' THEN excluded.avatar ELSE keyword_pool_notes.avatar END,
                liked=excluded.liked,
                collected=excluded.collected,
                comments=excluded.comments,
                shared=excluded.shared,
                cover=CASE WHEN excluded.cover<>'' THEN excluded.cover ELSE keyword_pool_notes.cover END,
                publish_date=CASE WHEN excluded.publish_date<>'' THEN excluded.publish_date ELSE keyword_pool_notes.publish_date END,
                last_seen_at=excluded.last_seen_at,
                seen_count=keyword_pool_notes.seen_count + 1,
                last_run_id=excluded.last_run_id""",
            (
                keyword,
                feed_id,
                str(feed.get("xsec_token") or ""),
                str(feed.get("type") or ""),
                str(feed.get("title") or ""),
                str(feed.get("user_id") or ""),
                str(feed.get("nickname") or ""),
                str(feed.get("avatar") or ""),
                int(feed.get("liked") or 0),
                int(feed.get("collected") or 0),
                int(feed.get("comments") or 0),
                int(feed.get("shared") or 0),
                str(feed.get("cover") or ""),
                str(feed.get("publish_date") or publish_date_from_feed_id(feed_id)),
                ran_at,
                ran_at,
                run_id,
            ),
        )
    return new_count


def query_keyword_pool(keyword: str, scope: str = "7d") -> dict[str, Any]:
    """
    读取本地已累积的关键词笔记池（零平台请求）。
    scope='7d' 时默认过滤 publish_date 早于近 7 天的过期笔记，scope='all' 返回全量历史池。
    """
    normalized_scope = "all" if str(scope).lower() == "all" else "7d"
    cutoff = recent_cutoff_date(7)
    with db_conn() as conn:
        all_rows = conn.execute(
            "SELECT * FROM keyword_pool_notes WHERE keyword=? ORDER BY liked DESC, last_seen_at DESC",
            (keyword,),
        ).fetchall()
        latest_run = conn.execute(
            "SELECT * FROM search_runs WHERE keyword=? ORDER BY id DESC LIMIT 1",
            (keyword,),
        ).fetchone()

    total_pool_count = len(all_rows)
    latest_run_id = max((int(r["last_run_id"] or 0) for r in all_rows), default=0)
    recent_rows = [
        r for r in all_rows
        if not str(r["publish_date"] or "") or str(r["publish_date"]) >= cutoff
    ]
    selected_rows = all_rows if normalized_scope == "all" else recent_rows

    feeds: list[dict[str, Any]] = []
    for r in selected_rows:
        feed_id = str(r["feed_id"])
        token = str(r["xsec_token"] or "")
        user_id = str(r["user_id"] or "")
        seen_count = int(r["seen_count"] or 1)
        row_run_id = int(r["last_run_id"] or 0)
        is_new = bool(latest_run_id > 0 and row_run_id == latest_run_id and seen_count == 1)
        feeds.append({
            "feed_id": feed_id,
            "xsec_token": token,
            "type": str(r["type"] or ""),
            "title": str(r["title"] or "（无标题）"),
            "user_id": user_id,
            "nickname": str(r["nickname"] or ""),
            "avatar": str(r["avatar"] or ""),
            "liked": int(r["liked"] or 0),
            "collected": int(r["collected"] or 0),
            "comments": int(r["comments"] or 0),
            "shared": int(r["shared"] or 0),
            "cover": str(r["cover"] or ""),
            "note_url": note_url(feed_id, token) if feed_id else "",
            "profile_url": profile_url(user_id, token) if user_id else "",
            "publish_date": str(r["publish_date"] or publish_date_from_feed_id(feed_id)),
            "first_seen_at": str(r["first_seen_at"] or ""),
            "last_seen_at": str(r["last_seen_at"] or ""),
            "seen_count": seen_count,
            "is_new": is_new,
            "in_latest_run": bool(latest_run_id > 0 and row_run_id == latest_run_id),
        })

    run_keys = set(latest_run.keys()) if latest_run else set()
    ran_at = str(latest_run["ran_at"]) if latest_run else (feeds[0]["last_seen_at"] if feeds else "")
    scanned_count = int(latest_run["scanned_count"]) if latest_run and "scanned_count" in run_keys else len(feeds)
    stop_reason = str(latest_run["stop_reason"] or "") if latest_run and "stop_reason" in run_keys else ""
    rounds = int(latest_run["rounds"] or 0) if latest_run and "rounds" in run_keys else 0
    new_count = int(latest_run["new_count"] or 0) if latest_run and "new_count" in run_keys else sum(1 for f in feeds if f["is_new"])
    exhausted = stop_reason in {"low_likes_threshold", "no_more"}

    return {
        "keyword": keyword,
        "scope": normalized_scope,
        "ran_at": ran_at,
        "count": len(feeds),
        "total_count": len(feeds),
        "pool_recent_count": len(recent_rows),
        "pool_total_count": total_pool_count,
        "scanned_count": max(scanned_count, len(feeds)),
        "matched_count": len(feeds),
        "new_count": new_count,
        "exhausted": exhausted,
        "stop_reason": stop_reason,
        "stop_reason_text": format_stop_reason(stop_reason, exhausted),
        "rounds": rounds,
        "feeds": feeds,
        "rule": f"最多点赞 · 一周内 · 点赞≥{SEARCH_MIN_LIKES}",
    }


def list_pool_keywords() -> list[dict[str, Any]]:
    """
    列出本地笔记池中所有历史搜索关键词及近 7 天 / 全量计数。
    """
    cutoff = recent_cutoff_date(7)
    with db_conn() as conn:
        rows = conn.execute(
            """SELECT keyword,
                      COUNT(*) AS total_count,
                      SUM(CASE WHEN publish_date='' OR publish_date>=? THEN 1 ELSE 0 END) AS recent_count,
                      MAX(last_seen_at) AS last_seen_at
               FROM keyword_pool_notes
               GROUP BY keyword
               ORDER BY last_seen_at DESC, keyword ASC""",
            (cutoff,),
        ).fetchall()
    return [
        {
            "keyword": str(r["keyword"]),
            "total_count": int(r["total_count"] or 0),
            "recent_count": int(r["recent_count"] or 0),
            "last_seen_at": str(r["last_seen_at"] or ""),
        }
        for r in rows
    ]


def export_dataset(kind: str, *, keyword: str = "", scope: str = "7d") -> tuple[str, list[str], list[list[Any]]]:
    if kind == "search":
        target_keyword = keyword.strip()
        ran_at = ""
        feeds: list[dict[str, Any]] = []
        if not target_keyword:
            with db_conn() as conn:
                row = conn.execute("SELECT keyword,ran_at,feeds_json FROM latest_search_result WHERE id=1").fetchone()
            if row:
                target_keyword = str(row["keyword"] or "")
                ran_at = str(row["ran_at"] or "")
                try:
                    feeds = json.loads(row["feeds_json"] or "[]")
                except (TypeError, json.JSONDecodeError):
                    feeds = []
        if target_keyword:
            pool = query_keyword_pool(target_keyword, scope)
            if pool["feeds"] or keyword.strip():
                feeds = pool["feeds"]
                ran_at = pool["ran_at"] or ran_at
        headers = ["发布时间", "标题", "作者", "点赞", "收藏", "评论", "分享", "发现次数", "首次发现", "最近发现", "笔记ID", "作者ID", "笔记链接", "作者主页"]
        rows = [[
            f.get("publish_date", ""), f.get("title", ""), f.get("nickname", ""),
            f.get("liked", 0), f.get("collected", 0), f.get("comments", 0), f.get("shared", 0),
            f.get("seen_count", 1), f.get("first_seen_at", ""), f.get("last_seen_at", ""),
            f.get("feed_id", ""), f.get("user_id", ""), f.get("note_url", ""), f.get("profile_url", ""),
        ] for f in feeds]
        scope_tag = "全部池" if str(scope).lower() == "all" else "近7天"
        label = f"关键词_{target_keyword or '关键词'}_{scope_tag}_{ran_at[:10] if ran_at else datetime.now().strftime('%Y-%m-%d')}"
        return label, headers, rows

    if kind == "accounts":
        with db_conn() as conn:
            ids = [r["id"] for r in conn.execute("SELECT id FROM account_watch ORDER BY id DESC").fetchall()]
        items = [account_dto(i) for i in ids]
        headers = ["账号", "用户ID", "粉丝", "粉丝较上次", "关注", "关注较上次", "获赞与收藏", "互动较上次", "主页首屏可见笔记数", "首屏条数较上次", "本次新增笔记", "近似字段", "最近刷新", "主页链接", "最后错误"]
        rows = []
        for a in items:
            latest, delta = a.get("latest") or {}, a.get("delta") or {}
            rows.append([
                a.get("nickname") or a.get("user_id", ""), a.get("user_id", ""),
                latest.get("followers", 0), delta.get("followers", 0),
                latest.get("following", 0), delta.get("following", 0),
                latest.get("interactions", 0), delta.get("interactions", 0),
                latest.get("note_count", 0), delta.get("note_count", 0),
                len(a.get("new_notes") or []), ",".join(a.get("approx_fields") or []),
                a.get("updated_at", ""), a.get("profile_url", ""), a.get("last_error", ""),
            ])
        return f"账号监控_{datetime.now().strftime('%Y-%m-%d')}", headers, rows

    if kind == "notes":
        with db_conn() as conn:
            ids = [r["id"] for r in conn.execute("SELECT id FROM note_watch ORDER BY id DESC").fetchall()]
        items = [note_dto(i) for i in ids]
        headers = ["发布时间", "笔记", "作者", "点赞", "点赞较上次", "收藏", "收藏较上次", "评论", "评论较上次", "分享", "分享较上次", "点赞速度/小时", "收藏速度/小时", "评论速度/小时", "统计窗口/分钟", "近似字段", "最近刷新", "笔记ID", "作者ID", "笔记链接", "作者主页", "最后错误"]
        rows = []
        for n in items:
            latest, delta, speed = n.get("latest") or {}, n.get("delta") or {}, n.get("speed") or {}
            rows.append([
                publish_date_from_feed_id(n.get("feed_id", "")), n.get("title", ""), n.get("author", ""),
                latest.get("liked", 0), delta.get("liked", 0),
                latest.get("collected", 0), delta.get("collected", 0),
                latest.get("comments", 0), delta.get("comments", 0),
                latest.get("shared", 0), delta.get("shared", 0),
                "" if speed.get("liked") is None else speed.get("liked"),
                "" if speed.get("collected") is None else speed.get("collected"),
                "" if speed.get("comments") is None else speed.get("comments"),
                n.get("speed_window_minutes", 0), ",".join(n.get("approx_fields") or []),
                n.get("updated_at", ""), n.get("feed_id", ""), n.get("user_id", ""),
                n.get("note_url", ""), n.get("profile_url", ""), n.get("last_error", ""),
            ])
        return f"笔记监控_{datetime.now().strftime('%Y-%m-%d')}", headers, rows

    raise ValueError("不支持的导出类型")


def export_csv_bytes(headers: list[str], rows: list[list[Any]]) -> bytes:
    buf = io.StringIO(newline="")
    writer = csv.writer(buf)
    writer.writerow(headers)
    for row in rows:
        writer.writerow([safe_export_value(v) for v in row])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def export_xlsx_bytes(sheet_name: str, headers: list[str], rows: list[list[Any]]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = re.sub(r"[\/*?:\[\]]", "_", sheet_name)[:31] or "数据"
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "A2"
    header_fill = PatternFill("solid", fgColor="1F4E78")
    header_font = Font(color="FFFFFF", bold=True)
    imported_font = Font(color="008000")
    for col, header in enumerate(headers, 1):
        cell = ws.cell(1, col, header)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for r_idx, row in enumerate(rows, 2):
        for c_idx, value in enumerate(row, 1):
            cell = ws.cell(r_idx, c_idx, safe_export_value(value))
            cell.font = imported_font
            cell.alignment = Alignment(vertical="top")
            if isinstance(value, int):
                cell.number_format = "#,##0"
            elif isinstance(value, float):
                cell.number_format = "#,##0.0"
    ws.auto_filter.ref = ws.dimensions
    ws.row_dimensions[1].height = 24
    for c_idx, header in enumerate(headers, 1):
        samples = [str(header)] + [str(row[c_idx-1]) if c_idx-1 < len(row) and row[c_idx-1] is not None else "" for row in rows[:200]]
        width = min(max(10, max((len(x) for x in samples), default=10) + 2), 48)
        if "链接" in header or "主页" in header:
            width = 42
        elif "标题" in header or header == "笔记":
            width = 32
        ws.column_dimensions[get_column_letter(c_idx)].width = width
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def extract_first_url(text: str) -> str:
    match = URL_RE.search(text or "")
    if not match:
        raise RuntimeError("没有识别到分享链接")
    return match.group(0).rstrip(".,，。!！?？")


def unwrap_redirect_target(url: str) -> str:
    current = url
    for _ in range(4):
        parsed = urlparse(current)
        qs = parse_qs(parsed.query)
        target = (qs.get("redirectPath") or qs.get("redirect") or [""])[0]
        if not target:
            break
        current = unquote(target)
    return current


SHORT_SHARE_DOMAINS = ("xhslink.cn", "xhslink.com")
XHS_MAIN_DOMAIN = "xiaohongshu.com"
MAX_SHARE_REDIRECTS = 6
TARGET_SHARE_PATH_RE = re.compile(r"/(?:user/profile|discovery/item|explore)/[A-Za-z0-9]+")


def is_short_share_host(host: str) -> bool:
    """
    判断主机名是否为小红书官方短链域名。

    NOTE: 必须做精确域名或子域名后缀匹配，防止 xhslink.cn.example.com 等域名绕过校验触发 SSRF。
    """
    normalized = (host or "").strip().lower().rstrip(".")
    return normalized in SHORT_SHARE_DOMAINS or any(
        normalized.endswith(f".{domain}") for domain in SHORT_SHARE_DOMAINS
    )


def is_allowed_xhs_url(url: str) -> bool:
    """
    校验 URL 的协议与主机名是否属于小红书允许的域名范围。
    """
    parsed = urlparse(url)
    if parsed.scheme.lower() not in {"http", "https"}:
        return False
    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if not host:
        return False
    return (
        host == XHS_MAIN_DOMAIN
        or host.endswith(f".{XHS_MAIN_DOMAIN}")
        or is_short_share_host(host)
    )


def resolve_share_url(text: str) -> str:
    """
    从分享口令文本中提取并展开小红书目标链接。

    NOTE: 逐跳校验重定向目标域名，防止恶意域名或开放重定向引发 SSRF；
    一旦跳转落地到已包含目标路径的小红书主站链接即停止继续请求，避免无状态客户端额外请求主站。
    """
    url = extract_first_url(text)
    if not is_allowed_xhs_url(url):
        raise RuntimeError("不是小红书链接")

    initial_host = (urlparse(url).hostname or "").lower()
    if is_short_share_host(initial_host):
        for _ in range(MAX_SHARE_REDIRECTS):
            resp = requests.get(
                url,
                headers={"User-Agent": XHS_UA},
                allow_redirects=False,
                timeout=20,
            )
            try:
                location = resp.headers.get("Location", "").strip()
                is_redirect = resp.status_code in {301, 302, 303, 307, 308} and bool(location)
            finally:
                resp.close()
            if not is_redirect:
                break
            next_url = urljoin(url, location)
            if not is_allowed_xhs_url(next_url):
                raise RuntimeError("不是小红书链接")
            url = next_url
            unwrapped = unwrap_redirect_target(url)
            next_host = (urlparse(unwrapped).hostname or "").lower()
            if not is_short_share_host(next_host) and TARGET_SHARE_PATH_RE.search(urlparse(unwrapped).path):
                url = unwrapped
                break

    final_url = unwrap_redirect_target(url)
    if not is_allowed_xhs_url(final_url):
        raise RuntimeError("不是小红书链接")
    return final_url.replace("http://www.xiaohongshu.com", "https://www.xiaohongshu.com")


def parse_account_share(text: str) -> dict:
    url = resolve_share_url(text)
    parsed = urlparse(url)
    match = re.search(r"/user/profile/([A-Za-z0-9]+)", parsed.path)
    if not match:
        raise RuntimeError("这个口令里没有识别到小红书账号主页")
    qs = parse_qs(parsed.query)
    token = (qs.get("xsec_token") or [""])[0]
    if not token:
        raise RuntimeError("账号主页链接缺少 xsec_token，建议重新复制分享口令")
    nickname = ""
    m = re.search(r"@([^\n]+?)\s+在小红书", text or "")
    if m:
        nickname = m.group(1).strip()
    return {"user_id": match.group(1), "xsec_token": token, "nickname": nickname, "resolved_url": url}


def parse_note_share(text: str) -> dict:
    url = resolve_share_url(text)
    parsed = urlparse(url)
    match = re.search(r"/(?:discovery/item|explore)/([A-Za-z0-9]+)", parsed.path)
    if not match:
        raise RuntimeError("这个口令里没有识别到小红书笔记")
    qs = parse_qs(parsed.query)
    token = (qs.get("xsec_token") or [""])[0]
    if not token:
        raise RuntimeError("笔记链接缺少 xsec_token，建议重新复制分享口令")
    return {"feed_id": match.group(1), "xsec_token": token, "resolved_url": url}


def upsert_account(user_id: str, token: str, nickname: str = "") -> tuple[int, dict]:
    created = now_text()
    with db_conn() as conn:
        conn.execute(
            """INSERT INTO account_watch(user_id,xsec_token,nickname,created_at,updated_at,last_error)
            VALUES(?,?,?,?,?, '') ON CONFLICT(user_id) DO UPDATE SET xsec_token=excluded.xsec_token,
            nickname=CASE WHEN excluded.nickname<>'' THEN excluded.nickname ELSE account_watch.nickname END,updated_at=excluded.updated_at""",
            (user_id, token, nickname, created, created),
        )
        row = conn.execute("SELECT id FROM account_watch WHERE user_id=?", (user_id,)).fetchone()
    return row["id"], refresh_account(row["id"])


def upsert_note(feed_id: str, token: str, title: str = "", author: str = "", user_id: str = "", cover: str = "") -> tuple[int, dict]:
    created = now_text()
    with db_conn() as conn:
        conn.execute(
            """INSERT INTO note_watch(feed_id,xsec_token,title,author,user_id,cover,created_at,updated_at,last_error)
            VALUES(?,?,?,?,?,?,?,?, '') ON CONFLICT(feed_id) DO UPDATE SET xsec_token=excluded.xsec_token,
            title=CASE WHEN excluded.title<>'' THEN excluded.title ELSE note_watch.title END,
            author=CASE WHEN excluded.author<>'' THEN excluded.author ELSE note_watch.author END,
            user_id=CASE WHEN excluded.user_id<>'' THEN excluded.user_id ELSE note_watch.user_id END,
            cover=CASE WHEN excluded.cover<>'' THEN excluded.cover ELSE note_watch.cover END,updated_at=excluded.updated_at""",
            (feed_id, token, title, author, user_id, cover, created, created),
        )
        row = conn.execute("SELECT id FROM note_watch WHERE feed_id=?", (feed_id,)).fetchone()
    return row["id"], refresh_note(row["id"])


@app.get("/")
def index():
    return render_template("index.html", auto_refresh_minutes=max(1, AUTO_REFRESH_SECONDS // 60))


@app.get("/api/update/check")
def api_update_check():
    """
    网页直跑模式下的只读更新检测兜底接口；桌面打包客户端优先使用 pywebview 原生自动更新引擎。
    """
    repo = os.getenv("XHS_GITHUB_REPO", "xiewuchen666/xhs-workbench").strip()
    current_version = os.getenv("XHS_APP_VERSION", "1.0.0").strip().lstrip("vV")
    url = f"https://api.github.com/repos/{repo}/releases/latest"
    try:
        resp = requests.get(
            url,
            headers={"Accept": "application/vnd.github+json", "User-Agent": f"XhsWorkbench/{current_version}"},
            timeout=12,
        )
    except requests.RequestException as exc:
        return jsonify({"ok": False, "current_version": current_version, "error": f"检测更新失败：{exc}"}), 502

    if resp.status_code == 404:
        return jsonify({
            "ok": True,
            "has_update": False,
            "current_version": current_version,
            "latest_version": current_version,
            "message": "当前已是最新版本（仓库暂未发布更高版本）",
        })
    if resp.status_code != 200:
        return jsonify({"ok": False, "current_version": current_version, "error": f"GitHub 返回 {resp.status_code}"}), 502

    data = resp.json()
    latest = str(data.get("tag_name") or "").strip().lstrip("vV")

    def _ver_tuple(text: str) -> tuple[int, ...]:
        core = text.split("-", 1)[0].split("+", 1)[0]
        parts = [int(x) for x in re.findall(r"\d+", core)]
        return tuple(parts) if parts else (0,)

    a, b = _ver_tuple(latest), _ver_tuple(current_version)
    max_len = max(len(a), len(b))
    has_update = bool(latest) and (a + (0,) * (max_len - len(a))) > (b + (0,) * (max_len - len(b)))
    return jsonify({
        "ok": True,
        "has_update": has_update,
        "current_version": current_version,
        "latest_version": latest or current_version,
        "release_name": str(data.get("name") or latest),
        "release_notes": str(data.get("body") or "").strip(),
        "release_url": str(data.get("html_url") or f"https://github.com/{repo}/releases"),
        "can_auto_install": False,
    })


@app.get("/api/status")
def api_status():
    try:
        force = str(request.args.get("force", "")).lower() in {"1", "true", "yes"}
        health = mcp_call("GET", "/health", timeout=10)
        login_data, cached, busy = get_login_status(force=force)
        # 仅在真实完成检查且确认未登录时才暂停定时采集，避免任务忙碌期间误停。
        if not busy and not login_data.get("is_logged_in") and collection_enabled():
            set_setting("auto_collection_enabled", "0")
            COLLECTION_RUNTIME["last_error"] = "登录已失效，自动采集已暂停"
            COLLECTION_WAKE.set()
        return jsonify({
            "ok": True,
            "mcp": health.get("data", {}),
            "login": login_data,
            "login_cached": cached,
            "busy": busy,
            "auto_refresh_seconds": AUTO_REFRESH_SECONDS,
            "collection": collection_status(),
        })
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc), "auto_refresh_seconds": AUTO_REFRESH_SECONDS, "collection": collection_status()}), 502


@app.post("/api/logout")
def api_logout():
    try:
        mcp_call("DELETE", "/api/v1/login/cookies", timeout=20)
        invalidate_login_status_cache()
        set_setting("auto_collection_enabled", "0")
        COLLECTION_RUNTIME["last_error"] = "已退出登录，自动采集已暂停"
        COLLECTION_WAKE.set()
        return jsonify({"ok": True})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 502


@app.post("/api/collection/control")
def api_collection_control():
    body = request.get_json(silent=True) or {}
    enabled = bool(body.get("enabled", False))
    if enabled:
        try:
            login, _, busy = get_login_status(force=False)
        except Exception as exc:
            return jsonify({"ok": False, "error": str(exc)}), 502
        if busy and not login.get("is_logged_in"):
            return jsonify({"ok": False, "code": "TASK_BUSY", "error": "正在执行其他采集任务，请稍候"}), 409
        if not login.get("is_logged_in"):
            return jsonify({"ok": False, "error": "当前未登录，请先扫码登录"}), 409
        set_setting("auto_collection_enabled", "1")
        COLLECTION_RUNTIME["last_error"] = ""
        COLLECTION_WAKE.set()
    else:
        set_setting("auto_collection_enabled", "0")
        COLLECTION_WAKE.set()
    return jsonify({"ok": True, "collection": collection_status()})


@app.get("/api/export/<kind>")
def api_export(kind: str):
    fmt = str(request.args.get("format", "csv")).lower()
    if kind not in {"search", "accounts", "notes"}:
        return jsonify({"ok": False, "error": "不支持的导出类型"}), 404
    if fmt not in {"csv", "xlsx"}:
        return jsonify({"ok": False, "error": "仅支持 CSV 或 Excel"}), 400
    try:
        export_keyword = str(request.args.get("keyword", "")).strip()
        export_scope = str(request.args.get("scope", "7d")).strip().lower()
        label, headers, rows = export_dataset(kind, keyword=export_keyword, scope=export_scope)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        safe_label = re.sub(r'[\/:*?"<>|]+', "_", label)[:60]
        if fmt == "csv":
            bio = io.BytesIO(export_csv_bytes(headers, rows))
            return send_file(bio, mimetype="text/csv; charset=utf-8", as_attachment=True, download_name=f"{safe_label}_{stamp}.csv")
        bio = io.BytesIO(export_xlsx_bytes(label, headers, rows))
        return send_file(bio, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", as_attachment=True, download_name=f"{safe_label}_{stamp}.xlsx")
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


@app.get("/api/login/qrcode")
def api_login_qrcode():
    invalidate_login_status_cache()
    try:
        result = mcp_call("GET", "/api/v1/login/qrcode", timeout=30)
        data = result.get("data") or {}
        return jsonify({
            "ok": True,
            "is_logged_in": bool(data.get("is_logged_in", False)),
            "timeout": data.get("timeout", "4m0s"),
            "img": data.get("img", ""),
        })
    except McpBusyError as exc:
        return jsonify({"ok": False, "code": "TASK_BUSY", "error": str(exc)}), 409
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 502


def format_stop_reason(stop_reason: str, exhausted: bool) -> str:
    """
    将 MCP 返回的停止原因码映射为界面可读的中文说明。
    """
    code = (stop_reason or "").strip()
    if code in STOP_REASON_LABELS:
        return STOP_REASON_LABELS[code]
    if code:
        return code
    return "已达到停止条件" if exhausted else "采集已结束"


@app.get("/api/search/latest")
def api_search_latest():
    with db_conn() as conn:
        row = conn.execute("SELECT * FROM latest_search_result WHERE id=1").fetchone()
    if not row:
        return jsonify({"ok": True, "has_result": False})
    try:
        feeds = json.loads(row["feeds_json"] or "[]")
    except (TypeError, json.JSONDecodeError):
        feeds = []
    keys = set(row.keys())
    total_count = int(row["result_count"] or len(feeds))
    scanned_count = int(row["scanned_count"]) if "scanned_count" in keys and row["scanned_count"] else total_count
    stop_reason = str(row["stop_reason"] or "") if "stop_reason" in keys else ""
    rounds = int(row["rounds"] or 0) if "rounds" in keys else 0
    exhausted = bool(row["exhausted"])
    return jsonify({
        "ok": True,
        "has_result": True,
        "keyword": row["keyword"],
        "ran_at": row["ran_at"],
        "count": len(feeds),
        "total_count": total_count,
        "scanned_count": max(scanned_count, len(feeds)),
        "matched_count": total_count,
        "exhausted": exhausted,
        "stop_reason": stop_reason,
        "stop_reason_text": format_stop_reason(stop_reason, exhausted),
        "rounds": rounds,
        "feeds": feeds,
        "rule": row["rule"] or f"最多点赞 · 一周内 · 点赞≥{SEARCH_MIN_LIKES}",
    })


def run_keyword_search_locked(
    keyword: str,
    *,
    on_stage: Callable[[str, int, int], None] | None = None,
) -> dict[str, Any]:
    """
    执行单次关键词深度采集并将结果合并写入本地笔记池（调用方须已持有 COLLECTION_RUN_LOCK）。
    """
    if on_stage is not None:
        on_stage("采集近7天高赞笔记 (1/1)", 1, 1)

    min_likes = SEARCH_MIN_LIKES
    safety_max_items = SEARCH_SAFETY_MAX_ITEMS
    result = mcp_call(
        "POST",
        "/api/v1/feeds/search/deep",
        payload={
            "keyword": keyword,
            "filters": {"sort_by": "最多点赞", "publish_time": "一周内"},
            "max_items": safety_max_items,
            "min_likes": min_likes,
            "stop_after_no_match_scrolls": SEARCH_NO_MATCH_SCROLLS,
        },
        timeout=330,
    )
    raw = unwrap_api_data(result)
    unique: dict[str, dict[str, Any]] = {}
    for item in raw.get("feeds") or []:
        feed = normalize_feed(item)
        feed_id = feed.get("feed_id") or ""
        if not feed_id or feed.get("liked", 0) < min_likes:
            continue
        prev = unique.get(feed_id)
        if prev is None or feed.get("liked", 0) > prev.get("liked", 0):
            unique[feed_id] = feed

    if on_stage is not None:
        on_stage("合并写入关键词笔记池", 1, 1)

    feeds = sorted(unique.values(), key=lambda x: x.get("liked", 0), reverse=True)
    total_count = len(feeds)
    scanned_count = max(int(raw.get("scanned_count") or 0), total_count)
    stop_reason = str(raw.get("stop_reason") or "")
    rounds = int(raw.get("rounds") or 0)
    exhausted = bool(raw.get("exhausted", False))
    stop_reason_text = format_stop_reason(stop_reason, exhausted)
    ran_at = now_text()
    rule = f"最多点赞 · 一周内 · 点赞≥{SEARCH_MIN_LIKES}"
    feeds_json = json.dumps(feeds, ensure_ascii=False, separators=(",", ":"))

    with db_conn() as conn:
        cur = conn.execute(
            """INSERT INTO search_runs(keyword,ran_at,result_count,scanned_count,stop_reason,rounds,new_count)
            VALUES(?,?,?,?,?,?,0)""",
            (keyword, ran_at, total_count, scanned_count, stop_reason, rounds),
        )
        run_id = int(cur.lastrowid or 0)
        new_count = upsert_keyword_pool(conn, keyword, feeds, ran_at, run_id)
        renew_watch_tokens_from_feeds(conn, feeds)
        if run_id > 0:
            conn.execute("UPDATE search_runs SET new_count=? WHERE id=?", (new_count, run_id))
        conn.execute(
            """INSERT INTO latest_search_result(id,keyword,ran_at,result_count,exhausted,rule,feeds_json,scanned_count,stop_reason,rounds)
            VALUES(1,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET keyword=excluded.keyword,ran_at=excluded.ran_at,
            result_count=excluded.result_count,exhausted=excluded.exhausted,rule=excluded.rule,
            feeds_json=excluded.feeds_json,scanned_count=excluded.scanned_count,
            stop_reason=excluded.stop_reason,rounds=excluded.rounds""",
            (keyword, ran_at, total_count, int(exhausted), rule, feeds_json, scanned_count, stop_reason, rounds),
        )

    pool_7d = query_keyword_pool(keyword, "7d")
    return {
        "keyword": keyword,
        "ran_at": ran_at,
        "count": total_count,
        "total_count": total_count,
        "scanned_count": scanned_count,
        "matched_count": total_count,
        "new_count": new_count,
        "pool_recent_count": pool_7d["pool_recent_count"],
        "pool_total_count": pool_7d["pool_total_count"],
        "exhausted": exhausted,
        "stop_reason": stop_reason,
        "stop_reason_text": stop_reason_text,
        "rounds": rounds,
        "feeds": feeds,
        "pool_feeds": pool_7d["feeds"],
        "rule": rule,
    }


def _snapshot_search_job(job: dict[str, Any]) -> dict[str, Any]:
    """
    生成可 JSON 序列化的后台采集任务快照，并实时计算已耗时。
    """
    status = str(job.get("status") or "queued")
    started_mono = float(job.get("started_monotonic") or 0.0)
    finished_mono = float(job.get("finished_monotonic") or 0.0)
    if finished_mono > 0:
        elapsed = max(0.0, finished_mono - started_mono)
    elif started_mono > 0:
        elapsed = max(0.0, time.monotonic() - started_mono)
    else:
        elapsed = 0.0
    return {
        "job_id": str(job.get("job_id") or ""),
        "keyword": str(job.get("keyword") or ""),
        "status": status,
        "stage": str(job.get("stage") or ""),
        "stage_index": int(job.get("stage_index") or 1),
        "stage_total": int(job.get("stage_total") or 1),
        "started_at": str(job.get("started_at") or ""),
        "finished_at": str(job.get("finished_at") or ""),
        "elapsed_seconds": round(elapsed, 1),
        "error": str(job.get("error") or ""),
        "result": job.get("result"),
    }


@app.get("/api/search/keywords")
def api_search_keywords():
    return jsonify({"ok": True, "items": list_pool_keywords()})


@app.get("/api/search/pool")
def api_search_pool():
    keyword = str(request.args.get("keyword", "")).strip()
    if not keyword:
        return jsonify({"ok": False, "error": "缺少 keyword 参数"}), 400
    scope = str(request.args.get("scope", "7d")).strip().lower()
    return jsonify({"ok": True, **query_keyword_pool(keyword, scope)})


@app.post("/api/search/start")
def api_search_start():
    global ACTIVE_SEARCH_JOB_ID
    body = request.get_json(silent=True) or {}
    keyword = str(body.get("keyword", "")).strip()
    if not keyword:
        return jsonify({"ok": False, "error": "请输入关键词"}), 400

    # 先在请求线程非阻塞抢占全局平台任务锁，避免并发点击造成竞态；锁所有权转交后台线程释放。
    if not COLLECTION_RUN_LOCK.acquire(blocking=False):
        current = COLLECTION_RUNTIME.get("active_task") or "其他采集任务"
        return jsonify({"ok": False, "code": "TASK_BUSY", "error": f"正在执行{current}，请稍候"}), 409

    job_id = uuid.uuid4().hex[:12]
    started_at = now_text()
    started_mono = time.monotonic()
    job: dict[str, Any] = {
        "job_id": job_id,
        "keyword": keyword,
        "status": "running",
        "stage": "准备启动采集任务",
        "stage_index": 1,
        "stage_total": 1,
        "started_at": started_at,
        "started_monotonic": started_mono,
        "finished_at": "",
        "finished_monotonic": 0.0,
        "error": "",
        "result": None,
    }
    COLLECTION_RUNTIME["active_task"] = f"关键词采集「{keyword}」"
    with SEARCH_JOBS_LOCK:
        SEARCH_JOBS[job_id] = job
        SEARCH_JOB_ORDER.append(job_id)
        ACTIVE_SEARCH_JOB_ID = job_id
        while len(SEARCH_JOB_ORDER) > MAX_STORED_SEARCH_JOBS:
            old_id = SEARCH_JOB_ORDER.pop(0)
            if old_id != ACTIVE_SEARCH_JOB_ID:
                SEARCH_JOBS.pop(old_id, None)

    def _on_stage(stage_text: str, idx: int, total: int) -> None:
        with SEARCH_JOBS_LOCK:
            job["stage"] = stage_text
            job["stage_index"] = idx
            job["stage_total"] = total

    def _worker() -> None:
        global ACTIVE_SEARCH_JOB_ID
        try:
            res = run_keyword_search_locked(keyword, on_stage=_on_stage)
            summary = {k: v for k, v in res.items() if k not in {"feeds", "pool_feeds"}}
            with SEARCH_JOBS_LOCK:
                job["status"] = "done"
                job["stage"] = "采集完成"
                job["finished_at"] = now_text()
                job["finished_monotonic"] = time.monotonic()
                job["result"] = summary
        except Exception as exc:
            with SEARCH_JOBS_LOCK:
                job["status"] = "failed"
                job["stage"] = "采集失败"
                job["finished_at"] = now_text()
                job["finished_monotonic"] = time.monotonic()
                job["error"] = str(exc)
        finally:
            with SEARCH_JOBS_LOCK:
                if ACTIVE_SEARCH_JOB_ID == job_id:
                    ACTIVE_SEARCH_JOB_ID = ""
            COLLECTION_RUNTIME["active_task"] = ""
            COLLECTION_RUN_LOCK.release()

    try:
        threading.Thread(target=_worker, daemon=True).start()
    except Exception as exc:
        with SEARCH_JOBS_LOCK:
            job["status"] = "failed"
            job["error"] = str(exc)
            if ACTIVE_SEARCH_JOB_ID == job_id:
                ACTIVE_SEARCH_JOB_ID = ""
        COLLECTION_RUNTIME["active_task"] = ""
        COLLECTION_RUN_LOCK.release()
        return jsonify({"ok": False, "error": f"启动后台采集任务失败: {exc}"}), 500

    with SEARCH_JOBS_LOCK:
        snap = _snapshot_search_job(job)
    return jsonify({"ok": True, "job": snap})


@app.get("/api/search/jobs/current")
def api_search_job_current():
    with SEARCH_JOBS_LOCK:
        job = SEARCH_JOBS.get(ACTIVE_SEARCH_JOB_ID) if ACTIVE_SEARCH_JOB_ID else None
        if job and job.get("status") in {"queued", "running"}:
            return jsonify({"ok": True, "has_active": True, "job": _snapshot_search_job(job)})
    return jsonify({"ok": True, "has_active": False, "job": None})


@app.get("/api/search/jobs/<job_id>")
def api_search_job_detail(job_id: str):
    with SEARCH_JOBS_LOCK:
        job = SEARCH_JOBS.get(job_id)
        if not job:
            return jsonify({"ok": False, "error": "采集任务不存在或已过期"}), 404
        snap = _snapshot_search_job(job)
    return jsonify({"ok": True, "job": snap})


@app.post("/api/search")
def api_search():
    body = request.get_json(silent=True) or {}
    keyword = str(body.get("keyword", "")).strip()
    if not keyword:
        return jsonify({"ok": False, "error": "请输入关键词"}), 400
    try:
        with try_platform_task(f"关键词采集「{keyword}」"):
            res = run_keyword_search_locked(keyword)
            return jsonify({"ok": True, **res})
    except McpBusyError as exc:
        return jsonify({"ok": False, "code": "TASK_BUSY", "error": str(exc)}), 409
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 502


@app.get("/api/accounts")
def api_accounts():
    with db_conn() as conn:
        ids = [r["id"] for r in conn.execute("SELECT id FROM account_watch ORDER BY id DESC").fetchall()]
    return jsonify({"ok": True, "items": [account_dto(i) for i in ids]})


@app.post("/api/accounts/watch")
def api_account_watch():
    body = request.get_json(silent=True) or {}
    user_id, token = str(body.get("user_id", "")).strip(), str(body.get("xsec_token", "")).strip()
    if not user_id or not token:
        return jsonify({"ok": False, "error": "user_id 和 xsec_token 必填"}), 400
    try:
        with try_platform_task("账号监控添加"):
            _, item = upsert_account(user_id, token, str(body.get("nickname", "")).strip())
        return jsonify({"ok": True, "item": item})
    except McpBusyError as exc:
        return jsonify({"ok": False, "code": "TASK_BUSY", "error": str(exc)}), 409
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 502


@app.post("/api/accounts/watch-share")
def api_account_watch_share():
    body = request.get_json(silent=True) or {}
    try:
        parsed = parse_account_share(str(body.get("text", "")))
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
    try:
        with try_platform_task("账号监控添加"):
            _, item = upsert_account(parsed["user_id"], parsed["xsec_token"], parsed["nickname"])
        return jsonify({"ok": True, "parsed": parsed, "item": item})
    except McpBusyError as exc:
        return jsonify({"ok": False, "code": "TASK_BUSY", "error": str(exc)}), 409
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 502


@app.post("/api/accounts/<int:account_id>/refresh")
def api_account_refresh(account_id: int):
    try:
        with try_platform_task("账号刷新"):
            return jsonify({"ok": True, "item": refresh_account(account_id)})
    except McpBusyError as exc:
        return jsonify({"ok": False, "code": "TASK_BUSY", "error": str(exc)}), 409
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 502


@app.post("/api/accounts/refresh-all")
def api_accounts_refresh_all():
    try:
        with try_platform_task("账号全部刷新"):
            with db_conn() as conn:
                ids = [r["id"] for r in conn.execute("SELECT id FROM account_watch ORDER BY id").fetchall()]
            errors = []
            for i in ids:
                try:
                    refresh_account(i)
                except McpBusyError:
                    raise
                except Exception as exc:
                    errors.append({"id": i, "error": str(exc)})
                time.sleep(0.8)
            return jsonify({"ok": not errors, "errors": errors, "items": [account_dto(i) for i in ids]})
    except McpBusyError as exc:
        return jsonify({"ok": False, "code": "TASK_BUSY", "error": str(exc)}), 409


@app.delete("/api/accounts/<int:account_id>")
def api_account_delete(account_id: int):
    with db_conn() as conn:
        conn.execute("DELETE FROM account_posts WHERE account_id=?", (account_id,))
        conn.execute("DELETE FROM account_snapshots WHERE account_id=?", (account_id,))
        conn.execute("DELETE FROM account_watch WHERE id=?", (account_id,))
    return jsonify({"ok": True})


@app.get("/api/notes")
def api_notes():
    with db_conn() as conn:
        ids = [r["id"] for r in conn.execute("SELECT id FROM note_watch ORDER BY id DESC").fetchall()]
    return jsonify({"ok": True, "items": [note_dto(i) for i in ids]})


@app.post("/api/notes/watch")
def api_note_watch():
    body = request.get_json(silent=True) or {}
    feed_id, token = str(body.get("feed_id", "")).strip(), str(body.get("xsec_token", "")).strip()
    if not feed_id or not token:
        return jsonify({"ok": False, "error": "feed_id 和 xsec_token 必填"}), 400
    try:
        with try_platform_task("笔记监控添加"):
            _, item = upsert_note(feed_id, token, str(body.get("title", "")).strip(), str(body.get("author", "")).strip(), str(body.get("user_id", "")).strip(), str(body.get("cover", "")).strip())
        return jsonify({"ok": True, "item": item})
    except McpBusyError as exc:
        return jsonify({"ok": False, "code": "TASK_BUSY", "error": str(exc)}), 409
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 502


@app.post("/api/notes/watch-share")
def api_note_watch_share():
    body = request.get_json(silent=True) or {}
    try:
        parsed = parse_note_share(str(body.get("text", "")))
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
    try:
        with try_platform_task("笔记监控添加"):
            _, item = upsert_note(parsed["feed_id"], parsed["xsec_token"])
        return jsonify({"ok": True, "parsed": parsed, "item": item})
    except McpBusyError as exc:
        return jsonify({"ok": False, "code": "TASK_BUSY", "error": str(exc)}), 409
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 502


@app.post("/api/notes/<int:note_id>/refresh")
def api_note_refresh(note_id: int):
    try:
        with try_platform_task("笔记刷新"):
            return jsonify({"ok": True, "item": refresh_note(note_id)})
    except McpBusyError as exc:
        return jsonify({"ok": False, "code": "TASK_BUSY", "error": str(exc)}), 409
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 502


@app.post("/api/notes/refresh-all")
def api_notes_refresh_all():
    try:
        with try_platform_task("笔记全部刷新"):
            with db_conn() as conn:
                ids = [r["id"] for r in conn.execute("SELECT id FROM note_watch ORDER BY id").fetchall()]
            errors = []
            for i in ids:
                try:
                    refresh_note(i)
                except McpBusyError:
                    raise
                except Exception as exc:
                    errors.append({"id": i, "error": str(exc)})
                time.sleep(0.8)
            return jsonify({"ok": not errors, "errors": errors, "items": [note_dto(i) for i in ids]})
    except McpBusyError as exc:
        return jsonify({"ok": False, "code": "TASK_BUSY", "error": str(exc)}), 409


@app.delete("/api/notes/<int:note_id>")
def api_note_delete(note_id: int):
    with db_conn() as conn:
        conn.execute("DELETE FROM note_snapshots WHERE note_id=?", (note_id,))
        conn.execute("DELETE FROM note_watch WHERE id=?", (note_id,))
    return jsonify({"ok": True})


HISTORY_RANGE_HOURS: dict[str, int] = {
    "24h": 24,
    "7d": 24 * 7,
    "30d": 24 * 30,
}


def query_snapshot_history(table: str, fk_col: str, item_id: int, cols: str, range_key: str) -> tuple[str, list[dict[str, Any]]]:
    """
    按时间范围查询账号或笔记的历史快照，支持 24h / 7d / 30d / all（默认 7d）。
    """
    normalized = str(range_key or "7d").strip().lower()
    if normalized not in {"24h", "7d", "30d", "all"}:
        normalized = "7d"

    with db_conn() as conn:
        if normalized == "all":
            rows = conn.execute(
                f"SELECT {cols} FROM {table} WHERE {fk_col}=? ORDER BY id ASC",
                (item_id,),
            ).fetchall()
            return normalized, [dict(r) for r in rows]

        cutoff = (datetime.now() - timedelta(hours=HISTORY_RANGE_HOURS[normalized])).strftime("%Y-%m-%d %H:%M:%S")
        rows = conn.execute(
            f"SELECT {cols} FROM {table} WHERE {fk_col}=? AND captured_at>=? ORDER BY id ASC",
            (item_id, cutoff),
        ).fetchall()
        # 若默认 7d 窗口内暂无快照但存在更早历史，回退展示最近 50 条避免图表空白
        if not rows and not range_key:
            fallback = conn.execute(
                f"SELECT {cols} FROM {table} WHERE {fk_col}=? ORDER BY id DESC LIMIT 50",
                (item_id,),
            ).fetchall()
            return normalized, [dict(r) for r in reversed(fallback)]
        return normalized, [dict(r) for r in rows]


@app.get("/api/accounts/<int:account_id>/history")
def api_account_history(account_id: int):
    raw_range = str(request.args.get("range", "")).strip()
    used_range, items = query_snapshot_history(
        "account_snapshots",
        "account_id",
        account_id,
        "captured_at,followers,following,interactions,note_count,new_notes,approx_fields",
        raw_range,
    )
    return jsonify({"ok": True, "range": used_range, "items": items})


@app.get("/api/notes/<int:note_id>/history")
def api_note_history(note_id: int):
    raw_range = str(request.args.get("range", "")).strip()
    used_range, items = query_snapshot_history(
        "note_snapshots",
        "note_id",
        note_id,
        "captured_at,liked,collected,comments,shared,approx_fields",
        raw_range,
    )
    return jsonify({"ok": True, "range": used_range, "items": items})


def run_collection_cycle() -> None:
    if not COLLECTION_RUN_LOCK.acquire(blocking=False):
        return
    COLLECTION_RUNTIME["running"] = True
    COLLECTION_RUNTIME["active_task"] = "自动采集"
    COLLECTION_RUNTIME["last_started_at"] = now_text()
    COLLECTION_RUNTIME["last_error"] = ""
    try:
        now_mono = time.monotonic()
        with LOGIN_CACHE_LOCK:
            cached_data = dict(LOGIN_STATUS_CACHE["data"]) if isinstance(LOGIN_STATUS_CACHE["data"], dict) else None
            age = now_mono - float(LOGIN_STATUS_CACHE["updated_monotonic"])
        if cached_data is not None and age < LOGIN_CACHE_TTL_SECONDS:
            login = cached_data
        else:
            login = _fetch_and_cache_login_status()

        if not login.get("is_logged_in"):
            set_setting("auto_collection_enabled", "0")
            COLLECTION_RUNTIME["last_error"] = "登录已失效，自动采集已暂停"
            return
        with db_conn() as conn:
            account_ids = [r["id"] for r in conn.execute("SELECT id FROM account_watch ORDER BY id").fetchall()]
            note_ids = [r["id"] for r in conn.execute("SELECT id FROM note_watch ORDER BY id").fetchall()]
        errors = []
        for aid in account_ids:
            if not collection_enabled():
                break
            try:
                refresh_account(aid)
            except Exception as exc:
                errors.append(f"账号{aid}: {exc}")
            time.sleep(1)
        if collection_enabled():
            for nid in note_ids:
                if not collection_enabled():
                    break
                try:
                    refresh_note(nid)
                except Exception as exc:
                    errors.append(f"笔记{nid}: {exc}")
                time.sleep(1)
        if errors:
            COLLECTION_RUNTIME["last_error"] = "；".join(errors[:5])
    finally:
        COLLECTION_RUNTIME["running"] = False
        COLLECTION_RUNTIME["active_task"] = ""
        COLLECTION_RUNTIME["last_finished_at"] = now_text()
        COLLECTION_RUN_LOCK.release()


def background_refresh() -> None:
    # 关键词采集始终只由用户手动触发；这里只处理账号监控和单篇笔记监控。
    while True:
        if not collection_enabled():
            COLLECTION_WAKE.wait(timeout=5)
            COLLECTION_WAKE.clear()
            continue
        run_collection_cycle()
        # 一轮完成后等待60分钟；暂停/再次开始会立即唤醒。
        COLLECTION_WAKE.wait(timeout=AUTO_REFRESH_SECONDS)
        COLLECTION_WAKE.clear()


def start_background_refresh() -> None:
    """
    幂等启动后台定时刷新线程，避免桌面启动器重复初始化。
    """
    global _BACKGROUND_REFRESH_STARTED
    with _BACKGROUND_REFRESH_LOCK:
        if _BACKGROUND_REFRESH_STARTED:
            return
        _BACKGROUND_REFRESH_STARTED = True
        threading.Thread(target=background_refresh, daemon=True).start()


if __name__ == "__main__":
    init_db()
    start_background_refresh()
    app.run(host="127.0.0.1", port=18080, debug=False, threaded=True)
