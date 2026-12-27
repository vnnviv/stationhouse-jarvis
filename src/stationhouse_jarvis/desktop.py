"""The Windows parts of Jarvis: microphone, picture of the screen, drawing on the screen, voice and the pause key.

They use what ships with Windows (through ctypes and Windows PowerShell), so nothing unsigned has to run.
"""
from __future__ import annotations

import ctypes
import json
import os
import re
import secrets
import socket
import struct
import subprocess
import sys
import threading
import time
from importlib.resources import files

RATE = 16000
BLOCK = 800  # 50 ms
_NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class Helper:
    """One PowerShell script, reached over a private local connection that needs a one-time key."""

    def __init__(self, script: str):
        text = files(__package__).joinpath("windows", script).read_text(encoding="utf-8")
        key = secrets.token_hex(16)
        self._lock = threading.Lock()
        with socket.create_server(("127.0.0.1", 0)) as s:
            s.settimeout(30)
            env = {**os.environ, "JARVIS_PORT": str(s.getsockname()[1]), "JARVIS_KEY": key}
            self.process = subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Sta", "-Command", _load(env, text)],
                                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, env=env, creationflags=_NOWIN)
            while True:
                conn, _ = s.accept()
                conn.settimeout(60)
                self._file = conn.makefile("rw", encoding="utf-8", newline="\n")
                if self._file.readline().lstrip("\ufeff").strip() == key and self._file.readline().strip() == "ready":
                    self._conn = conn
                    return
                conn.close()

    def send(self, **message) -> None:
        try:
            with self._lock:
                self._file.write(json.dumps(message) + "\n")
                self._file.flush()
        except (OSError, ValueError) as e:
            print(f"a helper stopped: {e}", file=sys.stderr)

    def ask(self, **message) -> dict:
        with self._lock:
            self._file.write(json.dumps(message) + "\n")
            self._file.flush()
            answer = json.loads(self._file.readline() or '{"error": "the helper stopped"}')
        if answer.get("error"):
            raise OSError(answer["error"])
        return answer

    def patient(self) -> None:
        """Wait as long as it takes for an answer: someone may be typing it."""
        self._conn.settimeout(None)

    def close(self) -> None:
        self._conn.close()
        self.process.terminate()


def _load(env: dict, text: str) -> str:
    """Hand the script over through the environment, because a command line has a length limit."""
    size = 30000
    parts = [text[i:i + size] for i in range(0, len(text), size)]
    for i, part in enumerate(parts):
        env[f"JARVIS_SCRIPT_{i}"] = part
    joined = " + ".join(f"$env:JARVIS_SCRIPT_{i}" for i in range(len(parts)))
    return f". ([scriptblock]::Create({joined}))"


def click_through(pid: int) -> int:
    """Let the mouse pass through the drawing, and keep it out of Alt+Tab. Returns how many windows were set."""
    from ctypes import wintypes

    user = ctypes.WinDLL("user32")
    call = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user.EnumWindows.argtypes = [call, wintypes.LPARAM]
    user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    user.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
    user.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    done = []

    def each(hwnd, _):
        owner, title = wintypes.DWORD(), ctypes.create_unicode_buffer(64)
        user.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        user.GetWindowTextW(hwnd, title, 64)
        if owner.value == pid and title.value == "Jarvis overlay":
            # transparent to the mouse, no taskbar or Alt+Tab entry, never takes the keyboard
            user.SetWindowLongW(hwnd, -20, user.GetWindowLongW(hwnd, -20) | 0x20 | 0x80 | 0x08000000)
            done.append(hwnd)
        return True

    user.EnumWindows(call(each), 0)
    return len(done)


def screen_width() -> float:
    """The main screen's width in the units the overlay is drawn in."""
    user = ctypes.WinDLL("user32")
    user.SetThreadDpiAwarenessContext.argtypes, user.SetThreadDpiAwarenessContext.restype = [ctypes.c_void_p], ctypes.c_void_p
    before = user.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
    try:
        return user.GetSystemMetrics(0) * 96 / (user.GetDpiForSystem() or 96)
    finally:
        user.SetThreadDpiAwarenessContext(before)


def front_handle() -> int:
    """The window the person is using."""
    from ctypes import wintypes

    get = ctypes.WinDLL("user32").GetForegroundWindow
    get.argtypes, get.restype = [], wintypes.HWND
    return get() or 0


BROWSERS = {"msedge", "chrome", "brave", "vivaldi", "opera", "firefox", "chromium"}


def program(pid: int) -> str:
    """The name of a running program, such as "msedge", or nothing."""
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32")
    kernel.OpenProcess.argtypes, kernel.OpenProcess.restype = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD], wintypes.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    if not (process := kernel.OpenProcess(0x1000, False, pid)):  # the right to ask for its name and little else
        return ""
    size, path = wintypes.DWORD(500), ctypes.create_unicode_buffer(500)
    try:
        known = kernel.QueryFullProcessImageNameW(process, 0, path, ctypes.byref(size))
    finally:
        kernel.CloseHandle(process)
    return path.value.rsplit("\\", 1)[-1].lower().removesuffix(".exe") if known else ""


def title(window: int) -> str:
    """What a window calls itself, such as the name of the paper that is open in it."""
    from ctypes import wintypes

    user = ctypes.WinDLL("user32")
    user.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    name = ctypes.create_unicode_buffer(300)
    user.GetWindowTextW(window, name, 300)
    return name.value


def front_page() -> tuple | None:
    """The window in use and its title, when it is a web browser. The title only tells when another page opens."""
    from ctypes import wintypes

    user = ctypes.WinDLL("user32")
    user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    if not (window := front_handle()):
        return None
    pid, title = wintypes.DWORD(), ctypes.create_unicode_buffer(300)
    user.GetWindowThreadProcessId(window, ctypes.byref(pid))
    if program(pid.value) not in BROWSERS:
        return None
    user.GetWindowTextW(window, title, 300)
    return window, title.value


def front_window() -> tuple | None:
    """Where the window in use is, as shares of the main screen (left, top, right, bottom)."""
    from ctypes import wintypes

    user = ctypes.WinDLL("user32")
    user.SetThreadDpiAwarenessContext.argtypes, user.SetThreadDpiAwarenessContext.restype = [ctypes.c_void_p], ctypes.c_void_p
    user.GetForegroundWindow.restype = wintypes.HWND
    user.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    before = user.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
    try:
        r, w, h = wintypes.RECT(), user.GetSystemMetrics(0), user.GetSystemMetrics(1)
        hwnd = user.GetForegroundWindow()
        if not hwnd or not user.GetWindowRect(hwnd, ctypes.byref(r)):
            return None
        return r.left / w, r.top / h, r.right / w, r.bottom / h
    finally:
        user.SetThreadDpiAwarenessContext(before)


def let_front(pid: int) -> None:
    """Allow one of Jarvis's own helpers to come to the front, so that typing goes to it."""
    ctypes.WinDLL("user32").AllowSetForegroundWindow(pid)


def photograph(path: str) -> None:
    """Save a picture of the main screen, at its real size, as a BMP file."""
    from ctypes import wintypes

    user, gdi = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
    H = wintypes.HANDLE
    user.SetThreadDpiAwarenessContext.argtypes, user.SetThreadDpiAwarenessContext.restype = [H], H
    user.GetDC.argtypes, user.GetDC.restype = [H], H
    user.ReleaseDC.argtypes = [H, H]
    gdi.CreateCompatibleDC.argtypes, gdi.CreateCompatibleDC.restype = [H], H
    gdi.CreateCompatibleBitmap.argtypes, gdi.CreateCompatibleBitmap.restype = [H, ctypes.c_int, ctypes.c_int], H
    gdi.SelectObject.argtypes, gdi.SelectObject.restype = [H, H], H
    gdi.BitBlt.argtypes = [H] + [ctypes.c_int] * 4 + [H, ctypes.c_int, ctypes.c_int, wintypes.DWORD]
    gdi.GetDIBits.argtypes = [H, H, wintypes.UINT, wintypes.UINT, ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT]
    gdi.DeleteObject.argtypes = gdi.DeleteDC.argtypes = [H]
    before = user.SetThreadDpiAwarenessContext(H(-4))
    w, h = user.GetSystemMetrics(0), user.GetSystemMetrics(1)
    screen = user.GetDC(None)
    memory = gdi.CreateCompatibleDC(screen)
    bitmap = gdi.CreateCompatibleBitmap(screen, w, h)
    old = gdi.SelectObject(memory, bitmap)
    try:
        ok = gdi.BitBlt(memory, 0, 0, w, h, screen, 0, 0, 0x00CC0020)
        gdi.SelectObject(memory, old)
        info = struct.pack("<IiiHHIIiiII", 40, w, h, 1, 32, 0, w * h * 4, 0, 0, 0, 0)
        pixels = ctypes.create_string_buffer(w * h * 4)
        ok = ok and gdi.GetDIBits(memory, bitmap, 0, h, pixels, ctypes.create_string_buffer(info, 52), 0)
    finally:
        gdi.DeleteObject(bitmap)
        gdi.DeleteDC(memory)
        user.ReleaseDC(None, screen)
        user.SetThreadDpiAwarenessContext(before)
    if not ok:
        raise OSError("Windows didn't let me see the screen")
    with open(path, "wb") as f:
        f.write(b"BM" + struct.pack("<IHHI", 54 + len(pixels), 0, 0, 54) + info)
        f.write(pixels)


class _Header(ctypes.Structure):
    _fields_ = [("data", ctypes.c_void_p), ("length", ctypes.c_uint32), ("recorded", ctypes.c_uint32),
                ("user", ctypes.c_void_p), ("flags", ctypes.c_uint32), ("loops", ctypes.c_uint32),
                ("next", ctypes.c_void_p), ("reserved", ctypes.c_void_p)]


def microphone(stop: threading.Event):
    """Yield 50 ms pieces of sound from the default microphone until `stop` is set."""
    mm = ctypes.WinDLL("winmm")
    handle = ctypes.c_void_p()
    kind = struct.pack("<HHIIHHH", 1, 1, RATE, RATE * 2, 2, 16, 0)
    for f in (mm.waveInPrepareHeader, mm.waveInAddBuffer, mm.waveInUnprepareHeader):
        f.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32]
    for f in (mm.waveInStart, mm.waveInReset, mm.waveInClose):
        f.argtypes = [ctypes.c_void_p]
    mm.waveInOpen.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_uint32]
    if mm.waveInOpen(ctypes.byref(handle), 0xFFFFFFFF, kind, 0, 0, 0):
        raise OSError("no microphone is available, or Windows is blocking it")
    size = ctypes.sizeof(_Header)
    buffers = [ctypes.create_string_buffer(BLOCK * 2) for _ in range(20)]  # one second of slack
    heads = [_Header(ctypes.addressof(b), BLOCK * 2) for b in buffers]
    try:
        for h in heads:
            mm.waveInPrepareHeader(handle, ctypes.byref(h), size)
            mm.waveInAddBuffer(handle, ctypes.byref(h), size)
        mm.waveInStart(handle)
        i, last = 0, time.monotonic()
        while not stop.is_set():
            if heads[i].flags & 1:
                sound = buffers[i].raw[:heads[i].recorded]
                heads[i].flags &= ~1
                mm.waveInAddBuffer(handle, ctypes.byref(heads[i]), size)
                i, last = (i + 1) % len(heads), time.monotonic()
                yield sound
            elif time.monotonic() - last > 3:
                raise OSError("the microphone stopped sending sound")
            else:
                time.sleep(0.01)
    finally:
        mm.waveInReset(handle)
        for h in heads:
            mm.waveInUnprepareHeader(handle, ctypes.byref(h), size)
        mm.waveInClose(handle)


def microphone_user() -> str | None:
    """The name of another app that is using the microphone now, such as a call, or None."""
    import winreg

    base = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone"

    def busy(path):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as k:
                names = [winreg.EnumKey(k, i) for i in range(winreg.QueryInfoKey(k)[0])]
        except OSError:
            return
        for name in names:
            if name == "NonPackaged":
                yield from busy(path + "\\" + name)
                continue
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path + "\\" + name) as k:
                    if winreg.QueryValueEx(k, "LastUsedTimeStart")[0] and not winreg.QueryValueEx(k, "LastUsedTimeStop")[0]:
                        yield name
            except OSError:
                pass

    return next((n for n in map(app_name, busy(base)) if n != "Python"), None)


def app_name(key: str) -> str:
    """'C:#Program Files#Zoom#bin#Zoom.exe' to 'Zoom', and 'Microsoft.Teams_8wekyb3d8bbwe' to 'Teams'."""
    name = re.sub(r"\.exe$", "", key.split("#")[-1], flags=re.I).split("_")[0].split(".")[-1]
    return "Python" if re.match(r"pythonw?\d*$", name, re.I) else name[:1].upper() + name[1:]


def pause_key(pressed, chosen, type_pressed=None) -> None:
    """Call `pressed` whenever the pause key is typed in any app, and `type_pressed` for Ctrl+Shift+Enter.

    `chosen` first gets its name, or None if none is free. Blocks."""
    from ctypes import wintypes

    user = ctypes.WinDLL("user32")
    # Not Ctrl+Alt: voice typing apps such as Wispr Flow can catch Alt before Windows sees it.
    codes = {"Space": 0x20, "F9": 0x78, "F10": 0x79}
    key = next((k for k, code in codes.items() if user.RegisterHotKey(None, 1, 0x0002 | 0x0004 | 0x4000, code)), None)
    chosen(key and f"Ctrl+Shift+{key}")
    if key is None:
        return
    if type_pressed and not user.RegisterHotKey(None, 2, 0x0002 | 0x0004 | 0x4000, 0x0D):
        print("Ctrl+Shift+Enter is taken by another app, so typing is off", file=sys.stderr)
    message = wintypes.MSG()
    while user.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
        if message.message == 0x0312:
            (type_pressed if message.wParam == 2 else pressed)()


def escape_twice(pressed, wanted) -> None:
    """Call `pressed` when Esc is hit twice within a second, while `wanted()` is true. Other apps still get the key."""
    user = ctypes.WinDLL("user32")
    user.GetAsyncKeyState.restype = ctypes.c_short
    was, last = False, 0.0
    while True:
        if not wanted():
            was, last = False, 0.0
            time.sleep(0.2)
            continue
        down = user.GetAsyncKeyState(0x1B) < 0
        if down and not was:
            now = time.monotonic()
            if now - last < 1:
                pressed()
                now = 0.0
            last = now
        was = down
        time.sleep(0.03)


KEYS = {"enter": 0x0D, "tab": 0x09, "escape": 0x1B, "space": 0x20, "backspace": 0x08, "delete": 0x2E, "up": 0x26, "down": 0x28, "left": 0x25,
        "right": 0x27, "home": 0x24, "end": 0x23, "page up": 0x21, "page down": 0x22, "f5": 0x74, "ctrl": 0x11, "shift": 0x10, "alt": 0x12,
        "plus": 0xBB, "minus": 0xBD}


class _Key(ctypes.Structure):
    _fields_ = [("code", ctypes.c_uint16), ("scan", ctypes.c_uint16), ("flags", ctypes.c_uint32), ("time", ctypes.c_uint32),
                ("extra", ctypes.c_size_t)]


class _Input(ctypes.Structure):
    _fields_ = [("kind", ctypes.c_uint32), ("key", _Key), ("rest", ctypes.c_byte * 8)]  # as large as the mouse version


def _send(keys: list) -> None:
    """Press keys: each entry is (code, scan, flags)."""
    user = ctypes.WinDLL("user32")
    user.SendInput.argtypes = [ctypes.c_uint, ctypes.c_void_p, ctypes.c_int]
    block = (_Input * len(keys))(*[_Input(1, _Key(*k, 0, 0)) for k in keys])
    if user.SendInput(len(keys), block, ctypes.sizeof(_Input)) != len(keys):
        raise OSError("Windows didn't let me type there")


def press_keys(names: list) -> None:
    """Hold the keys down in order and let them go again, such as ["ctrl", "c"]."""
    codes = [KEYS.get(n) or ord(n.upper()) for n in names]
    far = {0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2E}  # keys that also exist on the number pad
    down = [(c, 0, 1 if c in far else 0) for c in codes]
    _send(down + [(c, s, f | 2) for c, s, f in reversed(down)])


def write_text(text: str) -> None:
    """Type words where the cursor of the keyboard is, whatever the keyboard's language."""
    units = struct.unpack(f"<{len(text.encode('utf-16-le')) // 2}H", text.encode("utf-16-le"))
    _send([(0, u, 4 | up) for u in units for up in (0, 2)])


def touched() -> tuple[int, int, int]:
    """Where the mouse is, and when the mouse or keyboard was last used."""
    class Last(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint32), ("time", ctypes.c_uint32)]

    from ctypes import wintypes

    user = ctypes.WinDLL("user32")
    at, last = wintypes.POINT(), Last(ctypes.sizeof(Last), 0)
    user.GetCursorPos(ctypes.byref(at))
    user.GetLastInputInfo(ctypes.byref(last))
    return at.x, at.y, last.time


def bring_front(window: int) -> bool:
    """Bring a window to the front, opening it first if it is minimised."""
    from ctypes import wintypes

    user = ctypes.WinDLL("user32")
    for f in (user.IsIconic, user.SetForegroundWindow, user.BringWindowToTop):
        f.argtypes = [wintypes.HWND]
    user.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user.SwitchToThisWindow.argtypes, user.SwitchToThisWindow.restype = [wintypes.HWND, wintypes.BOOL], None
    if user.IsIconic(window):
        user.ShowWindow(window, 9)
    if not user.SetForegroundWindow(window):
        user.SwitchToThisWindow(window, True)
    for _ in range(20):
        if front_handle() == window:
            return True
        time.sleep(0.05)
    return False


def window_do(window: int, what: str) -> None:
    """Close, minimise or enlarge a window. Closing asks the app nicely, so it can still offer to save."""
    from ctypes import wintypes

    user = ctypes.WinDLL("user32")
    user.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    if what == "close":
        user.PostMessageW(window, 0x0010, 0, 0)
    else:
        user.ShowWindow(window, {"minimize": 6, "maximize": 3}[what])


def screen_changed(path: str, before: bytes | None) -> tuple[bool, bytes]:
    """Compare some points of a saved picture with the last one, which is far quicker than reading it."""
    with open(path, "rb") as f:
        now = f.read()[54::4 * 97]
    if before is None or len(before) != len(now):
        return True, now
    return sum(abs(a - b) > 24 for a, b in zip(before, now)) > len(now) * 0.003, now


def play(path: str, seconds: float, stop: threading.Event) -> None:
    import winsound

    winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)
    if stop.wait(seconds):
        winsound.PlaySound(None, 0)
