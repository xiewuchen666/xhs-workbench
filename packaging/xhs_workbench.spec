# -*- mode: python ; coding: utf-8 -*-
"""
小红书采集工作台 · 跨平台 PyInstaller 构建配置（支持 Windows x64 与 macOS arm64）
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all

ROOT_DIR = Path(SPECPATH).resolve().parent
WORKBENCH_DIR = ROOT_DIR / "xhs-workbench"
ASSETS_DIR = ROOT_DIR / "packaging" / "assets"
IS_WINDOWS = sys.platform.startswith("win")
IS_MACOS = sys.platform == "darwin"

APP_BUNDLE_NAME = "小红书采集工作台"
APP_VERSION = os.getenv("XHS_APP_VERSION", "1.0.0")

mcp_binary_name = "xiaohongshu-mcp.exe" if IS_WINDOWS else "xiaohongshu-mcp"
mcp_override = os.getenv("XHS_MCP_BINARY", "").strip()
mcp_binary_path = (
    Path(mcp_override).resolve()
    if mcp_override
    else (ROOT_DIR / "xiaohongshu-mcp-src" / mcp_binary_name)
)

if not mcp_binary_path.is_file():
    raise FileNotFoundError(
        f"未找到编译好的 MCP 二进制文件: {mcp_binary_path}，请先运行对应平台构建脚本编译 Go 源码。"
    )

datas = [
    (str(WORKBENCH_DIR / "templates"), "xhs-workbench/templates"),
    (str(WORKBENCH_DIR / "static"), "xhs-workbench/static"),
    (str(ASSETS_DIR / "icon.ico"), "assets"),
    (str(ASSETS_DIR / "icon.png"), "assets"),
]
binaries = [
    (str(mcp_binary_path), "bin"),
]

hiddenimports = [
    "app",
    "desktop.version",
    "desktop.updater",
    "desktop.tray",
    "desktop._build_meta",
    "flask",
    "jinja2",
    "werkzeug",
    "openpyxl",
    "requests",
    "sqlite3",
    "webview",
]

# 显式收集 pywebview 及其平台桥接运行库（Windows WebView2/pythonnet、macOS Cocoa）
packages_to_collect = ["webview"]
if IS_WINDOWS:
    packages_to_collect.extend(["pythonnet", "clr_loader"])
    hiddenimports.extend(["webview.platforms.edgechromium", "clr", "pythonnet"])
elif IS_MACOS:
    hiddenimports.extend(["webview.platforms.cocoa"])

for pkg in packages_to_collect:
    pkg_datas, pkg_binaries, pkg_hidden = collect_all(pkg)
    datas += pkg_datas
    binaries += pkg_binaries
    hiddenimports += pkg_hidden

icon_file = str(ASSETS_DIR / ("icon.ico" if IS_WINDOWS else "icon.icns"))
if not Path(icon_file).is_file():
    icon_file = None

a = Analysis(
    [str(ROOT_DIR / "desktop" / "launcher.py")],
    pathex=[str(ROOT_DIR), str(WORKBENCH_DIR)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "numpy", "pandas", "pytest"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_BUNDLE_NAME if IS_WINDOWS else "XhsWorkbench",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    icon=icon_file,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="XhsWorkbench",
)

if IS_MACOS:
    app = BUNDLE(
        coll,
        name=f"{APP_BUNDLE_NAME}.app",
        icon=icon_file,
        bundle_identifier="com.xhsworkbench.desktop",
        info_plist={
            "CFBundleDisplayName": APP_BUNDLE_NAME,
            "CFBundleName": APP_BUNDLE_NAME,
            "CFBundleShortVersionString": APP_VERSION,
            "CFBundleVersion": APP_VERSION,
            "LSMinimumSystemVersion": "12.0",
            "NSHighResolutionCapable": True,
            "NSAppTransportSecurity": {
                "NSAllowsLocalNetworking": True,
            },
        },
    )
