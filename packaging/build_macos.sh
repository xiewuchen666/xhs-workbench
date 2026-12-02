#!/usr/bin/env bash
set -euo pipefail

VERSION="${1:-1.0.0}"
PYTHON_BIN="${PYTHON_BIN:-python3}"
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MCP_SRC_DIR="$ROOT_DIR/xiaohongshu-mcp-src"
MCP_OUT_BIN="$MCP_SRC_DIR/xiaohongshu-mcp"
APP_NAME="小红书采集工作台"
APP_BUNDLE="$ROOT_DIR/dist/${APP_NAME}.app"
ARTIFACT_DIR="$ROOT_DIR/release-artifacts"

echo "=== [1/5] 编译 xiaohongshu-mcp (darwin/arm64, v${VERSION}) ==="
(
  cd "$MCP_SRC_DIR"
  GOOS=darwin GOARCH=arm64 CGO_ENABLED=0 \
    go build -trimpath -ldflags "-s -w -X main.version=v${VERSION}" -o "$MCP_OUT_BIN" .
)
chmod +x "$MCP_OUT_BIN"

echo "=== [2/5] 生成 macOS .icns 应用图标 ==="
"$PYTHON_BIN" "$ROOT_DIR/packaging/generate_icons.py"

echo "=== [3/5] 使用 PyInstaller 构建 .app 桌面应用 ==="
printf 'APP_VERSION = "%s"\n' "$VERSION" > "$ROOT_DIR/desktop/_build_meta.py"
export XHS_APP_VERSION="$VERSION"
export XHS_MCP_BINARY="$MCP_OUT_BIN"
(
  cd "$ROOT_DIR"
  rm -rf build dist
  "$PYTHON_BIN" -m PyInstaller --clean --noconfirm "$ROOT_DIR/packaging/xhs_workbench.spec"
)

if [[ ! -d "$APP_BUNDLE" ]]; then
  echo "错误：未找到生成的 .app 包：$APP_BUNDLE" >&2
  exit 1
fi

echo "=== [4/5] 对 .app 进行 Ad-hoc 签名以适配 Apple Silicon ==="
codesign --force --deep --sign - "$APP_BUNDLE"

echo "=== [5/5] 制作拖拽式 macOS .dmg 安装镜像 ==="
mkdir -p "$ARTIFACT_DIR"
DMG_STAGE="$ROOT_DIR/build/dmg-stage"
rm -rf "$DMG_STAGE"
mkdir -p "$DMG_STAGE"
cp -R "$APP_BUNDLE" "$DMG_STAGE/"
ln -s /Applications "$DMG_STAGE/Applications"

DMG_PATH="$ARTIFACT_DIR/XhsWorkbench-v${VERSION}-macos-arm64.dmg"
rm -f "$DMG_PATH"
hdiutil create \
  -volname "$APP_NAME" \
  -srcfolder "$DMG_STAGE" \
  -ov \
  -format UDZO \
  "$DMG_PATH"

echo "已生成 macOS 安装镜像: $DMG_PATH"
