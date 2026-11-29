"""Open the desktop app: start the local server, update stale data, show the window."""

from __future__ import annotations

import sys

from referees.desktop.icon import ICON_FILE
from referees.desktop.server import AppServer
from referees.desktop.update import STATE_DIR, needs_update

APP_ID = "Referees.RefereeCards"  # its own taskbar button, not grouped with other Python windows


def _windows_identity() -> None:
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        except (AttributeError, OSError):
            pass


def _set_window_icon(window) -> None:
    """Show the app icon in the title bar and taskbar (Windows window only; best effort)."""
    if sys.platform != "win32" or not ICON_FILE.exists():
        return
    try:
        from System import Action  # pythonnet, installed with pywebview
        from System.Drawing import Icon

        form = window.native
        form.Invoke(Action(lambda: setattr(form, "Icon", Icon(str(ICON_FILE)))))
    except Exception as e:  # noqa: BLE001 - a missing icon must never stop the app
        print(f"Window icon not set: {e}", file=sys.stderr)


def run() -> None:
    import webview  # pywebview: a window using the Edge engine (WebView2) built into Windows

    _windows_identity()
    server = AppServer()
    server.start()
    if needs_update(server.tables_dir):
        server.updater.start()  # in the background; the window shows the old data meanwhile

    window = webview.create_window(
        "Referee cards",
        server.url,
        width=1440,
        height=920,
        min_size=(900, 600),
        background_color="#0D1117",
        text_select=True,
    )
    window.events.shown += lambda: _set_window_icon(window)
    # Closing the app stops a running update (the previous data stays).
    window.events.closed += server.updater.cancel
    # private_mode=False + storage_path: the last view (league, sport, open match) is remembered.
    webview.start(private_mode=False, storage_path=str(STATE_DIR / "webview"))
    server.stop()
