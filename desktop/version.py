from __future__ import annotations

import os

APP_NAME = "小红书采集工作台"
APP_ID = "XhsWorkbench"
GITHUB_REPO = os.getenv("XHS_GITHUB_REPO", "xiewuchen666/xhs-workbench")
DEFAULT_VERSION = "1.0.3"


def get_app_version() -> str:
    """
    获取当前应用版本号：优先读取构建阶段固化的 _build_meta.py，其次读取环境变量。
    """
    try:
        from desktop import _build_meta  # type: ignore[attr-defined]

        ver = str(getattr(_build_meta, "APP_VERSION", "")).strip()
        if ver:
            return ver
    except ImportError:
        pass

    env_ver = os.getenv("XHS_APP_VERSION", "").strip()
    return env_ver.lstrip("v") if env_ver else DEFAULT_VERSION
