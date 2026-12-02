from __future__ import annotations

import atexit
import ctypes
import logging
import os
import platform
import signal
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path
from typing import Any
from urllib.parse import urlencode, urlparse

import requests
import webview
from werkzeug.serving import make_server

from desktop.tray import TrayController
from desktop.updater import AutoUpdater
from desktop.version import APP_ID, APP_NAME, get_app_version

APP_VERSION = get_app_version()
IS_WINDOWS = sys.platform.startswith("win")
IS_MACOS = sys.platform == "darwin"


def get_project_root() -> Path:
    """
    获取源码或打包运行时的资源根目录。
    """
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass)
    return Path(__file__).resolve().parent.parent


def get_executable_dir() -> Path:
    """
    获取当前可执行文件所在目录，用于判断绿色便携模式。
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def resolve_app_data_root() -> Path:
    """
    解析跨平台持久化数据根目录：
    1. 环境变量 XHS_APP_DATA_DIR 优先
    2. 程序同级存在 portable.flag 时采用绿色便携目录
    3. 冻结打包版使用系统标准 AppData / Application Support 目录
    4. 源码开发模式沿用仓库根目录，保持与既有开发数据兼容
    """
    custom = os.getenv("XHS_APP_DATA_DIR", "").strip()
    if custom:
        return Path(custom).expanduser().resolve()

    exe_dir = get_executable_dir()
    if (exe_dir / "portable.flag").exists():
        return exe_dir / "data"

    if not getattr(sys, "frozen", False):
        return get_project_root()

    if IS_WINDOWS:
        base = os.getenv("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / APP_ID
    if IS_MACOS:
        return Path.home() / "Library" / "Application Support" / APP_ID
    return Path.home() / ".local" / "share" / APP_ID


def setup_logging(log_file: Path) -> logging.Logger:
    """
    初始化桌面启动器日志系统，统一输出至本地日志文件。
    """
    log_file.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("xhs_desktop")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    if not getattr(sys, "frozen", False):
        stream_handler = logging.StreamHandler()
        stream_handler.setFormatter(formatter)
        logger.addHandler(stream_handler)

    return logger


def pick_free_port(preferred: int) -> int:
    """
    优先绑定常用本地端口；若已被占用则自动申请系统空闲端口，避免多开或端口冲突闪退。
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind(("127.0.0.1", preferred))
            return preferred
        except OSError:
            pass

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def locate_asset_file(filename: str) -> Path | None:
    """
    查找应用图标等打包静态资源（兼容源码运行与 PyInstaller 打包目录）。
    """
    root = get_project_root()
    exe_dir = get_executable_dir()
    candidates = [
        root / "assets" / filename,
        root / "packaging" / "assets" / filename,
        exe_dir / "assets" / filename,
    ]
    for path in candidates:
        if path.is_file():
            return path
    return None


def locate_mcp_binary() -> Path | None:
    """
    按打包内置目录 -> 可执行文件同级 bin -> 源码目录的优先级查找 xiaohongshu-mcp 二进制。
    """
    binary_name = "xiaohongshu-mcp.exe" if IS_WINDOWS else "xiaohongshu-mcp"
    root = get_project_root()
    exe_dir = get_executable_dir()
    candidates = [
        root / "bin" / binary_name,
        exe_dir / "bin" / binary_name,
        exe_dir / binary_name,
        root / "xiaohongshu-mcp-src" / binary_name,
    ]
    for path in candidates:
        if path.is_file():
            return path
    return None


class _WindowsJobObject:
    """
    Windows 内核级 Job Object（JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE）：
    将子进程树绑定到主进程句柄，即便主进程崩溃或被任务管理器强杀，
    操作系统也会自动终止 xiaohongshu-mcp 及其所有浏览器子进程，杜绝僵尸进程残留。
    """

    def __init__(self, logger: logging.Logger) -> None:
        self.logger = logger
        self.handle: int | None = None
        if not IS_WINDOWS:
            return
        try:
            kernel32 = ctypes.windll.kernel32
            kernel32.CreateJobObjectW.restype = ctypes.c_void_p
            kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
            kernel32.SetInformationJobObject.restype = ctypes.c_int
            kernel32.SetInformationJobObject.argtypes = [
                ctypes.c_void_p,
                ctypes.c_int,
                ctypes.c_void_p,
                ctypes.c_uint32,
            ]
            kernel32.OpenProcess.restype = ctypes.c_void_p
            kernel32.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
            kernel32.AssignProcessToJobObject.restype = ctypes.c_int
            kernel32.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            kernel32.CloseHandle.restype = ctypes.c_int
            kernel32.CloseHandle.argtypes = [ctypes.c_void_p]

            job = kernel32.CreateJobObjectW(None, None)
            if not job:
                return

            class IO_COUNTERS(ctypes.Structure):
                _fields_ = [
                    ("ReadOperationCount", ctypes.c_uint64),
                    ("WriteOperationCount", ctypes.c_uint64),
                    ("OtherOperationCount", ctypes.c_uint64),
                    ("ReadTransferCount", ctypes.c_uint64),
                    ("WriteTransferCount", ctypes.c_uint64),
                    ("OtherTransferCount", ctypes.c_uint64),
                ]

            class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
                _fields_ = [
                    ("PerProcessUserTimeLimit", ctypes.c_int64),
                    ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", ctypes.c_uint32),
                    ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t),
                    ("ActiveProcessLimit", ctypes.c_uint32),
                    ("Affinity", ctypes.c_size_t),
                    ("PriorityClass", ctypes.c_uint32),
                    ("SchedulingClass", ctypes.c_uint32),
                ]

            class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
                _fields_ = [
                    ("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION),
                    ("IoInfo", IO_COUNTERS),
                    ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t),
                ]

            JOB_OBJECT_EXTENDED_LIMIT_INFORMATION_CLASS = 9
            JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000

            info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
            info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE

            ok = kernel32.SetInformationJobObject(
                ctypes.c_void_p(job),
                JOB_OBJECT_EXTENDED_LIMIT_INFORMATION_CLASS,
                ctypes.byref(info),
                ctypes.sizeof(info),
            )
            if ok:
                self.handle = int(job)
            else:
                kernel32.CloseHandle(ctypes.c_void_p(job))
        except OSError as exc:
            self.logger.warning("初始化 Windows Job Object 失败: %s", exc)

    def assign(self, pid: int) -> None:
        if not IS_WINDOWS or not self.handle:
            return
        try:
            kernel32 = ctypes.windll.kernel32
            PROCESS_ALL_ACCESS = 0x1F0FFF
            proc_handle = kernel32.OpenProcess(PROCESS_ALL_ACCESS, False, int(pid))
            if not proc_handle:
                return
            try:
                kernel32.AssignProcessToJobObject(
                    ctypes.c_void_p(self.handle),
                    ctypes.c_void_p(proc_handle),
                )
            finally:
                kernel32.CloseHandle(ctypes.c_void_p(proc_handle))
        except OSError as exc:
            self.logger.warning("绑定子进程到 Job Object 失败: %s", exc)

    def close(self) -> None:
        if IS_WINDOWS and self.handle:
            try:
                ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(self.handle))
            except OSError:
                pass
            self.handle = None


class McpProcessManager:
    """
    托管 xiaohongshu-mcp 子进程生命周期，保证无黑框启动并在应用退出时彻底回收子进程树。
    """

    def __init__(
        self,
        binary_path: Path | None,
        port: int,
        mcp_data_dir: Path,
        log_file: Path,
        logger: logging.Logger,
    ) -> None:
        self.binary_path = binary_path
        self.port = port
        self.mcp_data_dir = mcp_data_dir
        self.log_file = log_file
        self.logger = logger
        self.process: subprocess.Popen[bytes] | None = None
        self._job = _WindowsJobObject(logger)
        self._lock = threading.Lock()
        self._stopped = False

    def start(self) -> None:
        with self._lock:
            if self._stopped or self.process is not None:
                return
            if not self.binary_path or not self.binary_path.is_file():
                self.logger.error("未找到 xiaohongshu-mcp 可执行文件，跳过自动拉起")
                return

            self.mcp_data_dir.mkdir(parents=True, exist_ok=True)
            self.log_file.parent.mkdir(parents=True, exist_ok=True)

            if not IS_WINDOWS:
                try:
                    os.chmod(self.binary_path, 0o755)
                except OSError as exc:
                    self.logger.warning("设置 MCP 可执行权限失败: %s", exc)

            env = os.environ.copy()
            env["COOKIES_PATH"] = str(self.mcp_data_dir / "cookies.json")
            env["XHS_MCP_LOG_FILE"] = str(self.log_file)

            cmd = [
                str(self.binary_path),
                "-port",
                f"127.0.0.1:{self.port}",
                "-log-file",
                str(self.log_file),
            ]

            popen_kwargs: dict[str, Any] = {
                "cwd": str(self.mcp_data_dir),
                "env": env,
                "stdout": subprocess.DEVNULL,
                "stderr": subprocess.DEVNULL,
            }
            if IS_WINDOWS:
                # 禁用控制台窗口弹出，确保 Windows 桌面版无黑框
                popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
            else:
                popen_kwargs["start_new_session"] = True

            self.logger.info("启动本地采集引擎: %s (port=%d)", self.binary_path, self.port)
            self.process = subprocess.Popen(cmd, **popen_kwargs)
            self._job.assign(self.process.pid)

    def wait_until_ready(self, timeout_seconds: float = 90.0) -> bool:
        """
        后台轮询等待 MCP 健康检查就绪（首次运行可能正在下载内置浏览器，耐心等待）。
        """
        deadline = time.monotonic() + timeout_seconds
        url = f"http://127.0.0.1:{self.port}/health"
        while time.monotonic() < deadline and not self._stopped:
            proc = self.process
            if proc is not None and proc.poll() is not None:
                self.logger.error("MCP 进程提前退出，退出码=%s，请检查日志 %s", proc.returncode, self.log_file)
                return False
            try:
                resp = requests.get(url, timeout=1.5)
                if resp.status_code == 200:
                    self.logger.info("本地采集引擎已就绪: %s", url)
                    return True
            except requests.RequestException:
                pass
            time.sleep(0.8)
        return False

    def stop(self) -> None:
        with self._lock:
            self._stopped = True
            proc = self.process
            self.process = None

        if proc is None:
            return
        if proc.poll() is not None:
            return

        self.logger.info("正在终止本地采集引擎进程树 (pid=%d)", proc.pid)
        try:
            if IS_WINDOWS:
                subprocess.run(
                    ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
                    timeout=6,
                    check=False,
                )
            else:
                os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except OSError as exc:
            self.logger.warning("停止 MCP 进程时发生异常: %s", exc)
        finally:
            self._job.close()


class WorkbenchServerThread:
    """
    在同进程后台线程中运行 Flask 工作台服务，支持无阻塞启动与退出时优雅关闭。
    """

    def __init__(self, flask_app: Any, port: int, logger: logging.Logger) -> None:
        self.port = port
        self.logger = logger
        self.server = make_server("127.0.0.1", port, flask_app, threaded=True)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def start(self) -> None:
        self.logger.info("启动工作台本地服务: http://127.0.0.1:%d", self.port)
        self.thread.start()

    def stop(self) -> None:
        self.logger.info("关闭工作台本地服务")
        try:
            self.server.shutdown()
        except OSError as exc:
            self.logger.warning("关闭工作台服务异常: %s", exc)


class DesktopApi:
    """
    暴露给前端 window.pywebview.api 的桌面原生桥接方法。
    """

    def __init__(
        self,
        workbench_base: str,
        data_root: Path,
        updater: AutoUpdater,
        logger: logging.Logger,
    ) -> None:
        self.workbench_base = workbench_base.rstrip("/")
        self.data_root = data_root
        self.updater = updater
        self.logger = logger
        self._window: Any = None

    def bind_window(self, window: Any) -> None:
        self._window = window

    def get_desktop_info(self) -> dict[str, Any]:
        return {
            "app_name": APP_NAME,
            "version": APP_VERSION,
            "platform": platform.system(),
            "arch": platform.machine(),
            "data_dir": str(self.data_root),
            "is_frozen": bool(getattr(sys, "frozen", False)),
            "is_portable": (get_executable_dir() / "portable.flag").exists(),
        }

    def check_for_update(self) -> dict[str, Any]:
        return self.updater.check_for_update()

    def start_auto_update(self) -> dict[str, Any]:
        return self.updater.start_download_and_install()

    def get_update_progress(self) -> dict[str, Any]:
        return self.updater.get_state()

    def cancel_update(self) -> dict[str, Any]:
        return self.updater.cancel_update()

    def open_external_url(self, url: str) -> dict[str, Any]:
        parsed = urlparse(str(url or "").strip())
        if parsed.scheme not in {"http", "https"}:
            return {"ok": False, "error": "仅允许打开 HTTP/HTTPS 外部链接"}
        webbrowser.open(url)
        return {"ok": True}

    def open_data_dir(self) -> dict[str, Any]:
        self.data_root.mkdir(parents=True, exist_ok=True)
        try:
            if IS_WINDOWS:
                os.startfile(str(self.data_root))  # type: ignore[attr-defined]
            elif IS_MACOS:
                subprocess.Popen(["open", str(self.data_root)])
            else:
                subprocess.Popen(["xdg-open", str(self.data_root)])
            return {"ok": True}
        except OSError as exc:
            self.logger.warning("打开数据目录失败: %s", exc)
            return {"ok": False, "error": str(exc)}

    def save_export_file(
        self,
        kind: str,
        fmt: str,
        keyword: str = "",
        scope: str = "7d",
        suggested_name: str = "小红书数据.xlsx",
    ) -> dict[str, Any]:
        """
        调用系统原生保存文件对话框，并将工作台导出的 Excel / CSV 写入目标路径。
        """
        if self._window is None:
            return {"ok": False, "error": "窗口尚未就绪"}
        if kind not in {"search", "accounts", "notes"}:
            return {"ok": False, "error": "不支持的导出类型"}

        is_xlsx = fmt == "xlsx"
        file_types = (
            ("Excel 工作簿 (*.xlsx)",) if is_xlsx else ("CSV 文件 (*.csv)",)
        )
        save_dialog_type = getattr(
            getattr(webview, "FileDialog", None),
            "SAVE",
            getattr(webview, "SAVE_DIALOG", 20),
        )
        selected = self._window.create_file_dialog(
            save_dialog_type,
            save_filename=suggested_name,
            file_types=file_types,
        )
        if not selected:
            return {"ok": False, "cancelled": True}

        target_path = Path(selected[0] if isinstance(selected, (list, tuple)) else str(selected))
        expected_ext = ".xlsx" if is_xlsx else ".csv"
        if target_path.suffix.lower() != expected_ext:
            target_path = target_path.with_suffix(expected_ext)

        params: dict[str, str] = {"format": "xlsx" if is_xlsx else "csv"}
        if kind == "search":
            if keyword:
                params["keyword"] = keyword
            if scope:
                params["scope"] = scope

        export_url = f"{self.workbench_base}/api/export/{kind}?{urlencode(params)}"
        try:
            resp = requests.get(export_url, timeout=30)
            if resp.status_code != 200:
                msg = "导出失败"
                try:
                    msg = resp.json().get("error") or msg
                except ValueError:
                    pass
                return {"ok": False, "error": msg}

            target_path.parent.mkdir(parents=True, exist_ok=True)
            target_path.write_bytes(resp.content)
            return {"ok": True, "path": str(target_path)}
        except (requests.RequestException, OSError) as exc:
            self.logger.error("保存导出文件失败: %s", exc)
            return {"ok": False, "error": str(exc)}


def compute_window_geometry() -> tuple[int, int, tuple[int, int]]:
    """
    结合当前主屏逻辑分辨率计算初始窗口尺寸与最小尺寸，
    避免 Windows 125%/150% DPI 缩放下最小高度顶满屏幕而无法自由拖拽缩放。
    """
    width, height = 1360, 840
    try:
        if IS_WINDOWS:
            user32 = ctypes.windll.user32
            try:
                user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
            except (AttributeError, OSError):
                pass
            class RECT(ctypes.Structure):
                _fields_ = [
                    ("left", ctypes.c_long),
                    ("top", ctypes.c_long),
                    ("right", ctypes.c_long),
                    ("bottom", ctypes.c_long),
                ]
            rect = RECT()
            SPI_GETWORKAREA = 0x0030
            if user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(rect), 0):
                dpi = 96
                try:
                    dpi = max(96, int(user32.GetDpiForSystem()))
                except (AttributeError, OSError):
                    dpi = 96
                scale = dpi / 96.0
                work_w = int((rect.right - rect.left) / scale)
                work_h = int((rect.bottom - rect.top) / scale)
                width = min(1360, max(920, int(work_w * 0.88)))
                height = min(840, max(620, int(work_h * 0.86)))
        else:
            screens = webview.screens
            if screens:
                sw, sh = int(screens[0].width), int(screens[0].height)
                width = min(1360, max(920, int(sw * 0.86)))
                height = min(840, max(620, int(sh * 0.84)))
    except Exception:  # noqa: BLE001
        pass

    min_w = min(860, width)
    min_h = min(560, height)
    return width, height, (min_w, min_h)


def load_workbench_module() -> Any:
    """
    在注入跨平台环境变量后动态导入工作台 Flask 模块，确保数据库与 MCP 地址生效。
    """
    workbench_dir = get_project_root() / "xhs-workbench"
    if workbench_dir.is_dir() and str(workbench_dir) not in sys.path:
        sys.path.insert(0, str(workbench_dir))

    import app as workbench_app  # type: ignore[import-not-found]

    return workbench_app


def main() -> int:
    data_root = resolve_app_data_root()
    is_dev_root = (not getattr(sys, "frozen", False)) and data_root == get_project_root()

    if is_dev_root:
        workbench_data_dir = data_root / "xhs-workbench" / "data"
        mcp_data_dir = data_root / "mcp-data"
        log_dir = data_root / "mcp-data"
    else:
        workbench_data_dir = data_root / "workbench"
        mcp_data_dir = data_root / "mcp"
        log_dir = data_root / "logs"

    logger = setup_logging(log_dir / "desktop.log")
    logger.info("=== 启动 %s v%s (%s/%s) ===", APP_NAME, APP_VERSION, platform.system(), platform.machine())
    logger.info("数据根目录: %s", data_root)

    mcp_port = pick_free_port(18060)
    workbench_port = pick_free_port(18080)
    workbench_base = f"http://127.0.0.1:{workbench_port}"

    # 必须在导入 xhs-workbench/app.py 之前注入环境变量
    os.environ["XHS_WORKBENCH_DATA_DIR"] = str(workbench_data_dir)
    os.environ["XHS_MCP_BASE"] = f"http://127.0.0.1:{mcp_port}"
    os.environ["COOKIES_PATH"] = str(mcp_data_dir / "cookies.json")
    os.environ["XHS_MCP_LOG_FILE"] = str(log_dir / "mcp.log")

    mcp_manager = McpProcessManager(
        binary_path=locate_mcp_binary(),
        port=mcp_port,
        mcp_data_dir=mcp_data_dir,
        log_file=log_dir / "mcp.log",
        logger=logger,
    )

    workbench_mod = load_workbench_module()
    workbench_mod.init_db()
    workbench_mod.start_background_refresh()

    server_thread = WorkbenchServerThread(workbench_mod.app, workbench_port, logger)
    server_thread.start()

    # 异步拉起 MCP 引擎，不阻塞原生窗口秒开
    def bootstrap_mcp() -> None:
        mcp_manager.start()
        mcp_manager.wait_until_ready(timeout_seconds=120.0)

    threading.Thread(target=bootstrap_mcp, daemon=True).start()

    cleaned_up = False
    cleanup_lock = threading.Lock()

    def cleanup() -> None:
        nonlocal cleaned_up
        with cleanup_lock:
            if cleaned_up:
                return
            cleaned_up = True
        mcp_manager.stop()
        server_thread.stop()

    atexit.register(cleanup)

    window_holder: list[Any] = []
    tray_holder: list[TrayController] = []
    allow_real_close = threading.Event()

    def quit_application(reason: str = "用户通过托盘/状态栏请求退出") -> None:
        logger.info("正在退出应用：%s", reason)
        allow_real_close.set()
        if tray_holder:
            tray_holder[0].dispose()
        cleanup()
        # Windows 下不再额外调用 window.destroy()，避免与外部关闭消息竞态触发 pywebview KeyError('master')；
        # 托盘图标、MCP 进程树（含 Job Object 兜底）与 Flask 均已清理完毕，直接安全退出。
        if not IS_WINDOWS and window_holder:
            try:
                window_holder[0].destroy()
            except Exception as exc:  # noqa: BLE001
                logger.warning("销毁窗口时异常: %s", exc)
        os._exit(0)

    def request_exit_for_update() -> None:
        quit_application("收到自动更新重启指令")

    updater = AutoUpdater(
        exe_dir=get_executable_dir(),
        logger=logger,
        on_request_exit=request_exit_for_update,
    )

    api = DesktopApi(
        workbench_base=workbench_base,
        data_root=data_root,
        updater=updater,
        logger=logger,
    )
    init_w, init_h, min_size = compute_window_geometry()
    window = webview.create_window(
        title=APP_NAME,
        url=workbench_base,
        js_api=api,
        width=init_w,
        height=init_h,
        min_size=min_size,
        resizable=True,
        # Windows 11 自带标准 Sizable 窗口阴影与四角拖拽热区；
        # 关闭 pywebview 的 DwmExtendFrameIntoClientArea(shadow=True) 以避免阻挡对角拉伸命中区。
        shadow=not IS_WINDOWS,
        background_color="#F5F6F8",
        text_select=True,
    )
    window_holder.append(window)
    api.bind_window(window)

    tray = TrayController(
        window=window,
        icon_ico=locate_asset_file("icon.ico"),
        icon_png=locate_asset_file("icon.png"),
        on_open_data_dir=lambda: api.open_data_dir(),
        on_quit=lambda: quit_application("用户点击退出程序"),
        should_allow_close=allow_real_close.is_set,
        logger=logger,
    )
    tray_holder.append(tray)

    def on_shown() -> None:
        tray.setup()

    def on_closing() -> bool:
        if allow_real_close.is_set():
            return True
        # Windows 端交由 TrayController 监听 WinForms FormClosing 按 CloseReason 精准拦截；
        # macOS 端在此拦截窗口红叉关闭，收起到顶部状态栏并隐藏程序坞图标。
        if IS_MACOS and tray.setup():
            tray.hide_to_tray()
            return False
        return True

    def on_closed() -> None:
        if allow_real_close.is_set():
            tray.dispose()
            cleanup()

    window.events.shown += on_shown
    window.events.closing += on_closing
    window.events.closed += on_closed

    try:
        # Windows 优先使用 Edge WebView2，macOS 自动使用原生 Cocoa WKWebView
        gui_backend = "edgechromium" if IS_WINDOWS else None
        webview.start(gui=gui_backend, debug=False)
    finally:
        tray.dispose()
        cleanup()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
