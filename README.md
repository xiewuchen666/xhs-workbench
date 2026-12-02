# 小红书采集工作台（XHS Workbench）

独立桌面版小红书数据采集与监控工作台，支持 **Windows (x64)** 与 **macOS (Apple Silicon arm64)** 双端独立窗口运行。

## 核心功能

- **笔记监控**：持续追踪单篇小红书笔记点赞 / 收藏 / 评论变化，按小时折算增长速率，主从联动查看互动面积趋势图。
- **账号监控**：监控对标博主粉丝、获赞收藏及主页新发布笔记动态。
- **关键词采集**：按「最多点赞 · 一周内 · 点赞 ≥ 100」自动滚动采集并沉淀至本地历史词池，一键转入持续监控。
- **桌面原生体验**：
  - 独立窗口运行，无黑框命令行；启动自动托管内置 `xiaohongshu-mcp` 引擎，退出自动清理子进程树。
  - **常驻后台托盘 / 状态栏**：Windows 点击关闭最小化到系统托盘（左键恢复、右键退出）；macOS 点击关闭收起到顶部状态栏且程序坞中不显示。
  - **程序内一键自动更新**：点击顶部或设置中的「检测更新」，发现新版本自动流式下载、校验 SHA256 并静默安装重启（支持 Windows 安装版 / 绿色便携版与 macOS `.dmg`）。
  - 原生系统保存文件对话框导出 Excel (`.xlsx`) / CSV (`.csv`)。
  - 自动检测空闲端口，多开无冲突；数据与程序目录解耦。

## 目录结构

```text
├── desktop/                     # 跨平台独立窗口启动器 (pywebview)
│   └── launcher.py
├── xhs-workbench/               # Flask 工作台后端、前端与单元测试
│   ├── app.py
│   ├── templates/index.html
│   ├── static/{css,js}/
│   └── tests/
├── xiaohongshu-mcp-src/         # Go 版小红书采集引擎源码
├── packaging/                   # 双端打包脚本、图标生成器与 Inno Setup 配置
│   ├── xhs_workbench.spec
│   ├── generate_icons.py
│   ├── build_windows.ps1
│   ├── build_macos.sh
│   └── windows/installer.iss
└── .github/workflows/
    └── build-release.yml        # GitHub Actions 双端自动构建与 Release 发布
```

## 本地构建

### Windows (x64)

```powershell
# 1. 安装核心与打包依赖
pip install -r xhs-workbench/requirements.txt
pip install -r packaging/requirements-desktop.txt

# 2. 一键构建（自动编译 Go 引擎、封装桌面程序、生成便携 ZIP 与 Setup 安装包）
.\packaging\build_windows.ps1 -Version 1.0.0
```

产物位于 `release-artifacts/`：
- `XhsWorkbench-v1.0.0-windows-x64-portable.zip`（绿色便携版，数据存放在同级 `data/`）
- `XhsWorkbench-v1.0.0-windows-x64-setup.exe`（标准安装程序，需安装 Inno Setup 6，数据存放在 `%LOCALAPPDATA%\XhsWorkbench`）

### macOS (Apple Silicon arm64)

```bash
pip3 install -r xhs-workbench/requirements.txt
pip3 install -r packaging/requirements-desktop.txt
chmod +x packaging/build_macos.sh
./packaging/build_macos.sh 1.0.0
```

产物位于 `release-artifacts/XhsWorkbench-v1.0.0-macos-arm64.dmg`。

> **macOS 首次打开提示**：由于默认采用本地 Ad-hoc 签名未经过 Apple 公证，首次拖拽至「应用程序」后若系统提示无法验证开发者，请在终端执行一次：
> ```bash
> xattr -cr "/Applications/小红书采集工作台.app"
> ```

## GitHub 自动构建双端安装包

将仓库推送到 GitHub 后，支持两种自动构建方式：

1. **自动发布 Release**：推送 `v` 开头的版本标签即可自动跑测试并构建 Windows + macOS 安装包并发布到 Releases：
   ```bash
   git init
   git add .
   git commit -m "feat: desktop workbench with dual-platform packaging"
   git remote add origin <你的 GitHub 仓库地址>
   git push -u origin main
   git tag v1.0.0
   git push origin v1.0.0
   ```
2. **手动触发构建**：在 GitHub 仓库的 **Actions → Build & Release Desktop Apps → Run workflow** 点击运行，构建完成后在 Artifacts 中直接下载双端产物。
