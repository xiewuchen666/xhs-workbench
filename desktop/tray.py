from __future__ import annotations

import logging
import sys
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from desktop.version import APP_NAME

IS_WINDOWS = sys.platform.startswith("win")
IS_MACOS = sys.platform == "darwin"


class TrayController:
    """
    跨平台系统托盘 / macOS 顶部状态栏控制器：
    - Windows：使用 WinForms 原生 NotifyIcon，关闭窗口最小化到托盘，左键恢复、右键退出。
    - macOS：使用 Cocoa 原生 NSStatusBar，关闭窗口隐藏并切 Accessory 策略（程序坞不显示），点击顶部状态栏恢复或退出。
    """

    def __init__(
        self,
        window: Any,
        icon_ico: Path | None,
        icon_png: Path | None,
        on_open_data_dir: Callable[[], None],
        on_quit: Callable[[], None],
        should_allow_close: Callable[[], bool],
        logger: logging.Logger,
    ) -> None:
        self.window = window
        self.icon_ico = icon_ico
        self.icon_png = icon_png
        self.on_open_data_dir = on_open_data_dir
        self.on_quit = on_quit
        self.should_allow_close = should_allow_close
        self.logger = logger

        self._initialized = False
        self._balloon_shown = False
        self._lock = threading.Lock()

        # 保持原生对象强引用，避免 .NET / PyObjC 垃圾回收导致托盘菜单失效
        self._win_notify: Any = None
        self._win_menu: Any = None
        self._mac_status_item: Any = None
        self._mac_target: Any = None
        self._mac_menu: Any = None

    def setup(self) -> bool:
        """
        在原生窗口就绪后初始化托盘或状态栏图标（幂等）。
        """
        with self._lock:
            if self._initialized:
                return True
            self._initialized = True

        try:
            if IS_WINDOWS:
                return self._setup_windows()
            if IS_MACOS:
                return self._setup_macos()
        except Exception as exc:  # noqa: BLE001 - 托盘初始化异常不应阻断主程序运行
            self.logger.warning("初始化系统托盘/状态栏失败，将回退普通关闭行为: %s", exc)
            with self._lock:
                self._initialized = False
        return False

    def hide_to_tray(self) -> None:
        if IS_WINDOWS:
            self._hide_windows()
        elif IS_MACOS:
            self._hide_macos()

    def show_window(self) -> None:
        if IS_WINDOWS:
            self._show_windows()
        elif IS_MACOS:
            self._show_macos()

    def dispose(self) -> None:
        try:
            if IS_WINDOWS:
                self._dispose_windows()
            elif IS_MACOS:
                self._dispose_macos()
        except Exception as exc:  # noqa: BLE001
            self.logger.warning("清理托盘/状态栏图标时异常: %s", exc)

    # ------------------------------------------------------------------
    # Windows WinForms 原生系统托盘实现
    # ------------------------------------------------------------------

    def _run_on_win_ui(self, fn: Callable[[], None], async_invoke: bool = True) -> None:
        form = getattr(self.window, "native", None)
        if form is None:
            return
        from System import Action  # type: ignore[import-not-found]

        if form.InvokeRequired:
            if async_invoke:
                form.BeginInvoke(Action(fn))
            else:
                form.Invoke(Action(fn))
        else:
            if async_invoke:
                form.BeginInvoke(Action(fn))
            else:
                fn()

    def _setup_windows(self) -> bool:
        form = getattr(self.window, "native", None)
        if form is None:
            return False

        import System.Windows.Forms as WinForms  # type: ignore[import-not-found]
        from System.Drawing import Icon  # type: ignore[import-not-found]

        def _create() -> None:
            if self._win_notify is not None:
                return
            menu = WinForms.ContextMenuStrip()

            item_show = WinForms.ToolStripMenuItem("显示主窗口")
            item_show.Click += lambda _s, _e: self._show_windows()

            item_data = WinForms.ToolStripMenuItem("打开数据目录")
            item_data.Click += lambda _s, _e: threading.Thread(
                target=self.on_open_data_dir, daemon=True
            ).start()

            item_quit = WinForms.ToolStripMenuItem("退出程序")
            item_quit.Click += lambda _s, _e: threading.Thread(
                target=self.on_quit, daemon=True
            ).start()

            menu.Items.Add(item_show)
            menu.Items.Add(item_data)
            menu.Items.Add(WinForms.ToolStripSeparator())
            menu.Items.Add(item_quit)

            notify = WinForms.NotifyIcon()
            if self.icon_ico and self.icon_ico.is_file():
                notify.Icon = Icon(str(self.icon_ico))
            elif getattr(form, "Icon", None) is not None:
                notify.Icon = form.Icon
            notify.Text = APP_NAME
            notify.ContextMenuStrip = menu
            notify.Visible = True

            def _on_mouse_click(_sender: Any, args: Any) -> None:
                if args.Button == WinForms.MouseButtons.Left:
                    self._show_windows()

            notify.MouseClick += _on_mouse_click
            notify.MouseDoubleClick += lambda _s, _e: self._show_windows()

            # 直接在 WinForms FormClosing 中按 CloseReason 精准区分：
            # 仅拦截用户主动点关闭按钮（UserClosing）最小化到托盘；
            # 安装器升级（Restart Manager / WindowsShutDown）、任务管理器或程序主动退出直接放行。
            def _on_form_closing(_sender: Any, args: Any) -> None:
                try:
                    if self.should_allow_close():
                        return
                    if args.CloseReason == WinForms.CloseReason.UserClosing:
                        args.Cancel = True
                        self._hide_windows()
                    else:
                        threading.Thread(target=self.on_quit, daemon=True).start()
                except Exception as exc:  # noqa: BLE001
                    self.logger.warning("处理窗口关闭事件异常: %s", exc)

            form.FormClosing += _on_form_closing

            self._win_menu = menu
            self._win_notify = notify
            self.logger.info("Windows 系统托盘图标已就绪")

        self._run_on_win_ui(_create, async_invoke=False)
        return self._win_notify is not None

    def _hide_windows(self) -> None:
        form = getattr(self.window, "native", None)
        if form is None:
            return
        import System.Windows.Forms as WinForms  # type: ignore[import-not-found]

        def _do_hide() -> None:
            if self._win_notify is not None:
                self._win_notify.Visible = True
            form.ShowInTaskbar = False
            form.Hide()
            if self._win_notify is not None and not self._balloon_shown:
                self._balloon_shown = True
                try:
                    self._win_notify.ShowBalloonTip(
                        2500,
                        APP_NAME,
                        "已最小化到系统托盘，后台采集继续运行；右键托盘图标可退出。",
                        WinForms.ToolTipIcon.Info,
                    )
                except Exception:  # noqa: BLE001
                    pass

        self._run_on_win_ui(_do_hide, async_invoke=True)

    def _show_windows(self) -> None:
        form = getattr(self.window, "native", None)
        if form is None:
            return
        import System.Windows.Forms as WinForms  # type: ignore[import-not-found]

        def _do_show() -> None:
            form.ShowInTaskbar = True
            if form.WindowState == WinForms.FormWindowState.Minimized:
                form.WindowState = WinForms.FormWindowState.Normal
            form.Show()
            form.BringToFront()
            form.Activate()

        self._run_on_win_ui(_do_show, async_invoke=True)

    def _dispose_windows(self) -> None:
        notify = self._win_notify
        menu = self._win_menu
        self._win_notify = None
        self._win_menu = None
        if notify is None:
            return

        def _cleanup() -> None:
            try:
                notify.Visible = False
                notify.Dispose()
            except Exception:  # noqa: BLE001
                pass
            if menu is not None:
                try:
                    menu.Dispose()
                except Exception:  # noqa: BLE001
                    pass

        self._run_on_win_ui(_cleanup, async_invoke=False)

    # ------------------------------------------------------------------
    # macOS Cocoa 原生顶部状态栏（NSStatusBar）实现
    # ------------------------------------------------------------------

    def _setup_macos(self) -> bool:
        import AppKit  # type: ignore[import-not-found]
        import Foundation  # type: ignore[import-not-found]
        import objc  # type: ignore[import-not-found]
        from PyObjCTools import AppHelper  # type: ignore[import-not-found]

        controller = self

        class _MacStatusMenuTarget(Foundation.NSObject):
            @objc.IBAction
            def showMainWindow_(self, _sender: Any) -> None:
                controller.show_window()

            @objc.IBAction
            def openDataDirectory_(self, _sender: Any) -> None:
                threading.Thread(target=controller.on_open_data_dir, daemon=True).start()

            @objc.IBAction
            def quitApplication_(self, _sender: Any) -> None:
                threading.Thread(target=controller.on_quit, daemon=True).start()

        def _create() -> None:
            if self._mac_status_item is not None:
                return
            status_bar = AppKit.NSStatusBar.systemStatusBar()
            status_item = status_bar.statusItemWithLength_(AppKit.NSVariableStatusItemLength)
            button = status_item.button()
            if button is not None:
                loaded_img = None
                if self.icon_png and self.icon_png.is_file():
                    img = AppKit.NSImage.alloc().initWithContentsOfFile_(str(self.icon_png))
                    if img is not None:
                        img.setSize_(Foundation.NSMakeSize(18.0, 18.0))
                        loaded_img = img
                if loaded_img is not None:
                    button.setImage_(loaded_img)
                    button.setToolTip_(APP_NAME)
                else:
                    button.setTitle_("小红书")

            target = _MacStatusMenuTarget.alloc().init()
            menu = AppKit.NSMenu.alloc().init()

            item_show = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                "显示主窗口", "showMainWindow:", ""
            )
            item_show.setTarget_(target)
            menu.addItem_(item_show)

            item_data = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                "打开数据目录", "openDataDirectory:", ""
            )
            item_data.setTarget_(target)
            menu.addItem_(item_data)

            menu.addItem_(AppKit.NSMenuItem.separatorItem())

            item_quit = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                "退出程序", "quitApplication:", "q"
            )
            item_quit.setTarget_(target)
            menu.addItem_(item_quit)

            status_item.setMenu_(menu)
            self._mac_target = target
            self._mac_menu = menu
            self._mac_status_item = status_item
            self.logger.info("macOS 顶部状态栏图标已就绪")

        AppHelper.callAfter(_create)
        return True

    def _hide_macos(self) -> None:
        import AppKit  # type: ignore[import-not-found]
        from PyObjCTools import AppHelper  # type: ignore[import-not-found]

        def _do_hide() -> None:
            self.window.hide()
            # 切换为 Accessory 策略：收起到顶部状态栏且程序坞(Dock)不显示图标
            AppKit.NSApp.setActivationPolicy_(AppKit.NSApplicationActivationPolicyAccessory)

        AppHelper.callAfter(_do_hide)

    def _show_macos(self) -> None:
        import AppKit  # type: ignore[import-not-found]
        import Foundation  # type: ignore[import-not-found]
        from PyObjCTools import AppHelper  # type: ignore[import-not-found]

        def _do_show() -> None:
            # 恢复 Regular 策略：重新在程序坞显示并置顶激活主窗口
            AppKit.NSApp.setActivationPolicy_(AppKit.NSApplicationActivationPolicyRegular)
            self.window.show()
            AppKit.NSApp.activateIgnoringOtherApps_(Foundation.YES)

        AppHelper.callAfter(_do_show)

    def _dispose_macos(self) -> None:
        status_item = self._mac_status_item
        self._mac_status_item = None
        if status_item is None:
            return
        import AppKit  # type: ignore[import-not-found]
        from PyObjCTools import AppHelper  # type: ignore[import-not-found]

        AppHelper.callAfter(
            lambda: AppKit.NSStatusBar.systemStatusBar().removeStatusItem_(status_item)
        )
