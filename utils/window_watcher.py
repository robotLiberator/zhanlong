import logging
import threading
import time

try:
    import win32gui
except ImportError:
    win32gui = None

logger = logging.getLogger(__name__)


def list_open_windows():
    if win32gui is None:
        return []

    windows = []

    def _enum_cb(hwnd, _):
        try:
            if not win32gui.IsWindowVisible(hwnd):
                return
            title = (win32gui.GetWindowText(hwnd) or "").strip()
            if title:
                windows.append((hwnd, title))
        except Exception:
            pass

    try:
        win32gui.EnumWindows(_enum_cb, None)
    except Exception:
        return []

    windows.sort(key=lambda item: item[1].lower())
    return windows


class WindowProfileWatcher:
    def __init__(self, profile_store, on_profile_change, interval=0.75, stable_hits=2):
        self.profile_store = profile_store
        self.on_profile_change = on_profile_change
        self.interval = interval
        self.stable_hits = stable_hits
        self.current_profile = None
        self._candidate_profile = None
        self._candidate_hits = 0
        self._stop_event = threading.Event()
        self._thread = None
        self._enabled = win32gui is not None
        self._paused = False

        if not self._enabled:
            logger.warning("win32gui unavailable; window profile watcher disabled")

    def start(self):
        if not self._enabled:
            return
        if self._thread is not None and self._thread.is_alive():
            return

        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop_event.set()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=max(self.interval * 2, 0.1))

    def set_paused(self, paused: bool):
        self._paused = bool(paused)
        if self._paused:
            self._candidate_profile = None
            self._candidate_hits = 0

    def _get_foreground_title(self):
        if not self._enabled:
            return ""
        try:
            hwnd = win32gui.GetForegroundWindow()
            if not hwnd:
                return ""
            return win32gui.GetWindowText(hwnd) or ""
        except Exception:
            return ""

    def _run(self):
        while not self._stop_event.is_set():
            if self._paused:
                self._candidate_profile = None
                self._candidate_hits = 0
                self._stop_event.wait(self.interval)
                continue

            title = self._get_foreground_title()
            matched = self.profile_store.match_window_title(title) if title else None

            if not matched:
                self._candidate_profile = None
                self._candidate_hits = 0
            elif matched == self.current_profile:
                self._candidate_profile = None
                self._candidate_hits = 0
            elif matched == self._candidate_profile:
                self._candidate_hits += 1
            else:
                self._candidate_profile = matched
                self._candidate_hits = 1

            if (
                matched
                and matched != self.current_profile
                and self._candidate_hits >= self.stable_hits
            ):
                try:
                    self.on_profile_change(matched)
                    self.current_profile = matched
                except Exception:
                    logger.exception("Window profile change callback failed")

            self._stop_event.wait(self.interval)
