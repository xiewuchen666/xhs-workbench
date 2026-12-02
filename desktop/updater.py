from __future__ import annotations

import hashlib
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import requests

from desktop.version import APP_NAME, GITHUB_REPO, get_app_version

IS_WINDOWS = sys.platform.startswith("win")
IS_MACOS = sys.platform == "darwin"


def parse_semver(version_text: str) -> tuple[int, ...]:
    """
    将版本号字符串（如 v1.2.3 / 1.2.3-beta）解析为可比较的整数元组。
    """
    cleaned = str(version_text or "").strip().lstrip("vV")
    core = cleaned.split("-", 1)[0].split("+", 1)[0]
    nums = [int(part) for part in re.findall(r"\d+", core)]
    return tuple(nums) if nums else (0,)


def is_newer_version(latest: str, current: str) -> bool:
    """
    判断 latest 是否严格高于 current。
    """
    a = parse_semver(latest)
    b = parse_semver(current)
    max_len = max(len(a), len(b))
    a_pad = a + (0,) * (max_len - len(a))
    b_pad = b + (0,) * (max_len - len(b))
    return a_pad > b_pad


def parse_sha256sums(text: str) -> dict[str, str]:
    """
    解析 GitHub Release 附带的 SHA256SUMS.txt，返回 {文件名: 小写哈希} 映射。
    """
    result: dict[str, str] = {}
    for line in str(text or "").splitlines():
        line = line.strip()
        if not line:
            continue
        match = re.match(r"^([0-9a-fA-F]{64})\s+\*?(.+)$", line)
        if match:
            digest = match.group(1).lower()
            filename = Path(match.group(2).strip()).name
            result[filename] = digest
    return result


def compute_file_sha256(file_path: Path) -> str:
    hasher = hashlib.sha256()
    with file_path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest().lower()


def select_platform_asset(
    assets: list[dict[str, Any]],
    *,
    is_windows: bool = IS_WINDOWS,
    is_macos: bool = IS_MACOS,
    is_portable: bool = False,
) -> tuple[dict[str, Any] | None, str, dict[str, Any] | None]:
    """
    根据当前操作系统与安装形态匹配对应的 Release 安装包及 SHA256 校验文件。
    返回 (匹配资产, 安装模式, SHA256SUMS 资产)。
    """
    sha_asset = next(
        (a for a in assets if str(a.get("name", "")).upper() == "SHA256SUMS.TXT"),
        None,
    )

    if is_windows:
        if is_portable:
            portable = next(
                (a for a in assets if str(a.get("name", "")).lower().endswith("windows-x64-portable.zip")),
                None,
            )
            if portable:
                return portable, "windows_portable", sha_asset
        setup = next(
            (a for a in assets if str(a.get("name", "")).lower().endswith("windows-x64-setup.exe")),
            None,
        )
        if setup:
            return setup, "windows_setup", sha_asset
        portable = next(
            (a for a in assets if str(a.get("name", "")).lower().endswith("windows-x64-portable.zip")),
            None,
        )
        if portable:
            return portable, "windows_portable", sha_asset

    if is_macos:
        dmg = next(
            (a for a in assets if str(a.get("name", "")).lower().endswith("macos-arm64.dmg")),
            None,
        )
        if dmg:
            return dmg, "macos_dmg", sha_asset

    return None, "manual", sha_asset


def detect_macos_app_bundle() -> Path | None:
    """
    在 macOS 上通过当前可执行文件路径向上查找所属的 .app 包目录。
    """
    if not IS_MACOS:
        return None
    for parent in Path(sys.executable).resolve().parents:
        if parent.suffix == ".app":
            return parent
    default_app = Path(f"/Applications/{APP_NAME}.app")
    return default_app if default_app.exists() else None


class AutoUpdater:
    """
    跨平台自动更新管理器：负责查询 GitHub Latest Release、流式下载并校验 SHA256、
    拉起平台原生无感升级脚本并触发旧进程退出。
    """

    def __init__(
        self,
        exe_dir: Path,
        logger: logging.Logger,
        on_request_exit: Callable[[], None],
        repo: str = GITHUB_REPO,
    ) -> None:
        self.exe_dir = exe_dir
        self.logger = logger
        self.on_request_exit = on_request_exit
        self.repo = repo
        self.current_version = get_app_version()
        self.is_frozen = bool(getattr(sys, "frozen", False))
        self.is_portable = (exe_dir / "portable.flag").exists()

        self._lock = threading.Lock()
        self._cancel_event = threading.Event()
        self._latest_info: dict[str, Any] | None = None
        self._state: dict[str, Any] = {
            "stage": "idle",
            "percent": 0,
            "downloaded_bytes": 0,
            "total_bytes": 0,
            "message": "",
            "error": "",
            "latest_version": "",
        }

    def _set_state(self, **kwargs: Any) -> None:
        with self._lock:
            self._state.update(kwargs)

    def get_state(self) -> dict[str, Any]:
        with self._lock:
            return dict(self._state)

    def cancel_update(self) -> dict[str, Any]:
        self._cancel_event.set()
        return {"ok": True}

    def check_for_update(self) -> dict[str, Any]:
        api_url = f"https://api.github.com/repos/{self.repo}/releases/latest"
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": f"XhsWorkbench/{self.current_version}",
        }
        try:
            resp = requests.get(api_url, headers=headers, timeout=15)
        except requests.RequestException as exc:
            self.logger.warning("检测更新请求失败: %s", exc)
            return {
                "ok": False,
                "current_version": self.current_version,
                "error": f"无法连接更新服务器：{exc}",
            }

        if resp.status_code == 404:
            return {
                "ok": True,
                "has_update": False,
                "current_version": self.current_version,
                "latest_version": self.current_version,
                "message": "当前已是最新版本",
            }
        if resp.status_code != 200:
            return {
                "ok": False,
                "current_version": self.current_version,
                "error": f"更新服务返回异常（状态码 {resp.status_code}），请稍后重试",
            }

        data = resp.json()
        tag_name = str(data.get("tag_name") or "").strip()
        latest_version = tag_name.lstrip("vV")
        has_update = bool(latest_version) and is_newer_version(latest_version, self.current_version)
        assets = data.get("assets") or []
        asset, install_mode, sha_asset = select_platform_asset(
            assets,
            is_windows=IS_WINDOWS,
            is_macos=IS_MACOS,
            is_portable=self.is_portable,
        )

        info: dict[str, Any] = {
            "ok": True,
            "has_update": has_update,
            "current_version": self.current_version,
            "latest_version": latest_version or self.current_version,
            "release_name": str(data.get("name") or tag_name or latest_version),
            "release_notes": str(data.get("body") or "").strip(),
            "published_at": str(data.get("published_at") or ""),
            "release_url": str(data.get("html_url") or f"https://github.com/{self.repo}/releases"),
            "asset_name": str(asset.get("name") or "") if asset else "",
            "asset_size": int(asset.get("size") or 0) if asset else 0,
            "asset_url": str(asset.get("browser_download_url") or "") if asset else "",
            "sha256_url": str(sha_asset.get("browser_download_url") or "") if sha_asset else "",
            "install_mode": install_mode,
            "can_auto_install": bool(has_update and asset and self.is_frozen and install_mode != "manual"),
            "is_frozen": self.is_frozen,
        }
        with self._lock:
            self._latest_info = info
        return info

    def start_download_and_install(self) -> dict[str, Any]:
        with self._lock:
            if self._state["stage"] in {"downloading", "verifying", "installing"}:
                return {"ok": True, "already_running": True}
            info = self._latest_info

        if not info or not info.get("has_update"):
            return {"ok": False, "error": "当前没有可安装的新版本"}
        if not info.get("asset_url"):
            return {"ok": False, "error": "该版本未包含当前系统的安装包"}
        if not self.is_frozen:
            return {
                "ok": False,
                "error": "源码开发模式不支持原地覆盖安装，请使用打包后的客户端或前往 Release 下载",
            }

        self._cancel_event.clear()
        self._set_state(
            stage="downloading",
            percent=0,
            downloaded_bytes=0,
            total_bytes=int(info.get("asset_size") or 0),
            message="正在连接下载服务器…",
            error="",
            latest_version=info["latest_version"],
        )
        threading.Thread(
            target=self._run_update_worker,
            args=(dict(info),),
            daemon=True,
        ).start()
        return {"ok": True}

    def _run_update_worker(self, info: dict[str, Any]) -> None:
        temp_dir = Path(tempfile.mkdtemp(prefix=f"xhs-update-{info['latest_version']}-"))
        asset_name = info["asset_name"]
        target_file = temp_dir / asset_name
        headers = {"User-Agent": f"XhsWorkbench/{self.current_version}"}

        try:
            self.logger.info("开始下载更新包: %s", info["asset_url"])
            with requests.get(info["asset_url"], headers=headers, stream=True, timeout=30) as resp:
                resp.raise_for_status()
                total = int(resp.headers.get("Content-Length") or info.get("asset_size") or 0)
                downloaded = 0
                with target_file.open("wb") as fh:
                    for chunk in resp.iter_content(chunk_size=256 * 1024):
                        if self._cancel_event.is_set():
                            self._set_state(stage="cancelled", message="已取消更新下载")
                            shutil.rmtree(temp_dir, ignore_errors=True)
                            return
                        if not chunk:
                            continue
                        fh.write(chunk)
                        downloaded += len(chunk)
                        pct = int(downloaded * 100 / total) if total > 0 else 0
                        self._set_state(
                            stage="downloading",
                            percent=min(99, pct),
                            downloaded_bytes=downloaded,
                            total_bytes=total,
                            message=f"正在下载 v{info['latest_version']}…",
                        )

            # 校验 SHA256 完整性
            if info.get("sha256_url"):
                self._set_state(stage="verifying", percent=100, message="正在校验安装包完整性 (SHA256)…")
                sha_resp = requests.get(info["sha256_url"], headers=headers, timeout=15)
                if sha_resp.status_code == 200:
                    checksums = parse_sha256sums(sha_resp.text)
                    expected = checksums.get(asset_name)
                    if expected:
                        actual = compute_file_sha256(target_file)
                        if actual != expected:
                            raise RuntimeError("安装包 SHA256 校验失败，文件可能已损坏，已中止更新")
                        self.logger.info("安装包 SHA256 校验通过: %s", actual)

            self._set_state(stage="installing", percent=100, message="正在应用更新并准备重启…")
            mode = info["install_mode"]
            if mode == "windows_setup":
                self._apply_windows_setup(target_file, temp_dir)
            elif mode == "windows_portable":
                self._apply_windows_portable(target_file, temp_dir)
            elif mode == "macos_dmg":
                self._apply_macos_dmg(target_file, temp_dir)
            else:
                raise RuntimeError(f"不支持的自动安装模式: {mode}")

            # 稍作等待让前端收到 installing 状态后再关闭主进程
            time.sleep(0.6)
            self.on_request_exit()
        except Exception as exc:  # noqa: BLE001 - 更新线程顶层兜底上报前端
            self.logger.error("自动更新失败: %s", exc)
            self._set_state(stage="error", error=str(exc), message=f"更新失败：{exc}")

    def _apply_windows_setup(self, installer_exe: Path, temp_dir: Path) -> None:
        """
        通过轻量无黑框脚本先等待当前主进程完全退出并释放所有文件句柄，
        再静默执行新版本 setup.exe，彻底避免覆盖安装时的文件占用报错，并在安装后清理临时文件。
        """
        pid = os.getpid()
        script_path = temp_dir / "apply_setup_update.ps1"
        script_body = f"""
$ErrorActionPreference = "SilentlyContinue"
$targetPid = {pid}
for ($i = 0; $i -lt 60; $i++) {{
    if (-not (Get-Process -Id $targetPid -ErrorAction SilentlyContinue)) {{ break }}
    Start-Sleep -Milliseconds 300
}}
Start-Sleep -Milliseconds 600
$installer = "{str(installer_exe)}"
$proc = Start-Process -FilePath $installer -ArgumentList @("/SILENT", "/CLOSEAPPLICATIONS", "/NORESTART") -PassThru
if ($proc) {{
    $proc.WaitForExit()
}}
Start-Sleep -Seconds 2
Remove-Item -Path "{str(temp_dir)}" -Recurse -Force -ErrorAction SilentlyContinue
"""
        script_path.write_text(script_body, encoding="utf-8")
        self.logger.info("启动 Windows 静默更新调度脚本: %s (installer=%s)", script_path, installer_exe)
        subprocess.Popen(
            [
                "powershell",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(script_path),
            ],
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
            close_fds=True,
        )

    def _apply_windows_portable(self, zip_path: Path, temp_dir: Path) -> None:
        extract_dir = temp_dir / "extracted"
        extract_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(extract_dir)

        exe_name = Path(sys.executable).name
        source_root = extract_dir
        for found in extract_dir.rglob(exe_name):
            source_root = found.parent
            break

        target_root = self.exe_dir
        pid = os.getpid()
        script_path = temp_dir / "apply_portable_update.ps1"
        script_body = f"""
$ErrorActionPreference = "SilentlyContinue"
$targetPid = {pid}
for ($i = 0; $i -lt 40; $i++) {{
    if (-not (Get-Process -Id $targetPid -ErrorAction SilentlyContinue)) {{ break }}
    Start-Sleep -Milliseconds 500
}}
$src = "{str(source_root)}"
$dst = "{str(target_root)}"
Get-ChildItem -Path $src -Force | ForEach-Object {{
    if ($_.Name -eq "data" -or $_.Name -eq "portable.flag") {{ return }}
    $destPath = Join-Path $dst $_.Name
    if (Test-Path $destPath) {{
        Remove-Item -Path $destPath -Recurse -Force -ErrorAction SilentlyContinue
    }}
    Copy-Item -Path $_.FullName -Destination $destPath -Recurse -Force
}}
Start-Process -FilePath (Join-Path $dst "{exe_name}")
Start-Sleep -Seconds 2
Remove-Item -Path "{str(temp_dir)}" -Recurse -Force -ErrorAction SilentlyContinue
"""
        script_path.write_text(script_body, encoding="utf-8")
        self.logger.info("启动 Windows 绿色便携版覆盖更新脚本: %s", script_path)
        subprocess.Popen(
            [
                "powershell",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(script_path),
            ],
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
            close_fds=True,
        )

    def _apply_macos_dmg(self, dmg_path: Path, temp_dir: Path) -> None:
        target_app = detect_macos_app_bundle() or Path(f"/Applications/{APP_NAME}.app")
        pid = os.getpid()
        script_path = temp_dir / "apply_macos_update.sh"
        script_body = f"""#!/usr/bin/env bash
set -euo pipefail
TARGET_PID="{pid}"
DMG_PATH="{str(dmg_path)}"
TARGET_APP="{str(target_app)}"
APP_NAME="{APP_NAME}.app"
TEMP_DIR="{str(temp_dir)}"
MOUNT_DIR="$TEMP_DIR/mnt"
BACKUP_APP="${{TARGET_APP}}.bak"

for _ in $(seq 1 40); do
  if ! kill -0 "$TARGET_PID" 2>/dev/null; then
    break
  fi
  sleep 0.5
done

mkdir -p "$MOUNT_DIR"
hdiutil attach "$DMG_PATH" -mountpoint "$MOUNT_DIR" -nobrowse -quiet
cleanup_mount() {{
  hdiutil detach "$MOUNT_DIR" -quiet || hdiutil detach "$MOUNT_DIR" -force -quiet || true
}}
trap cleanup_mount EXIT

NEW_APP="$MOUNT_DIR/$APP_NAME"
if [[ ! -d "$NEW_APP" ]]; then
  NEW_APP="$(find "$MOUNT_DIR" -maxdepth 2 -name '*.app' -print -quit)"
fi
if [[ -z "$NEW_APP" || ! -d "$NEW_APP" ]]; then
  exit 1
fi

rm -rf "$BACKUP_APP"
if [[ -d "$TARGET_APP" ]]; then
  mv "$TARGET_APP" "$BACKUP_APP"
fi

if cp -R "$NEW_APP" "$TARGET_APP"; then
  xattr -cr "$TARGET_APP" 2>/dev/null || true
  rm -rf "$BACKUP_APP"
else
  if [[ -d "$BACKUP_APP" ]]; then
    mv "$BACKUP_APP" "$TARGET_APP"
  fi
  exit 1
fi

cleanup_mount
trap - EXIT
open -n "$TARGET_APP"
sleep 2
rm -rf "$TEMP_DIR"
"""
        script_path.write_text(script_body, encoding="utf-8")
        os.chmod(script_path, 0o755)
        self.logger.info("启动 macOS .dmg 自动更新脚本: %s", script_path)
        subprocess.Popen(
            ["/bin/bash", str(script_path)],
            start_new_session=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
        )
