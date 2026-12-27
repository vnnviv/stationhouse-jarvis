"""What Jarvis needs from Windows: reading words on a picture, and keeping its window at the side of the screen.

Both use parts that ship with Windows, so nothing unsigned has to run and no picture leaves the computer.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import time

WINDOW_TITLE = "Jarvis beside you"
_NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# Windows' built-in text reader, one line of text per line of output.
_OCR = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Wait-Op($op, $type) { $t = $asTask.MakeGenericMethod($type).Invoke($null, @($op)); $t.Wait() | Out-Null; $t.Result }
$file = Wait-Op ([Windows.Storage.StorageFile]::GetFileFromPathAsync($env:JARVIS_PICTURE)) ([Windows.Storage.StorageFile])
$stream = Wait-Op ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$decoder = Wait-Op ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bitmap = Wait-Op ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
(Wait-Op ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])).Lines | ForEach-Object { $_.Text }
$stream.Dispose()
"""


def read_words(png: bytes) -> str | None:
    """The words on a picture, or None when Windows can't read it. The picture is deleted straight after."""
    if sys.platform != "win32":
        return None
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        path = os.path.join(d, "screen.png")
        with open(path, "wb") as f:
            f.write(png)
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", _OCR], capture_output=True,
                               text=True, encoding="utf-8", errors="replace", timeout=30, creationflags=_NOWIN,
                               env={**os.environ, "JARVIS_PICTURE": path})
        except (OSError, subprocess.TimeoutExpired) as e:
            print(f"reading the screen failed: {e}", file=sys.stderr)
            return None
    if r.returncode:
        print(f"reading the screen failed: {r.stderr[:300]}", file=sys.stderr)
        return None
    return r.stdout.strip()


def browser() -> str | None:
    """Chrome first, because it can turn speech into text on the computer. Edge is on every Windows 11 PC."""
    places = [("Google", "Chrome", "Application", "chrome.exe"), ("Microsoft", "Edge", "Application", "msedge.exe")]
    for parts in places:
        for root in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            path = os.path.join(os.environ.get(root, ""), *parts)
            if os.environ.get(root) and os.path.isfile(path):
                return path
    return shutil.which("google-chrome") or shutil.which("chromium")


def open_side_window(url: str) -> bool:
    """Open Jarvis in a small window of its own. On Windows it's then kept at the right edge, above other windows."""
    browser = browser()
    if not browser:
        return False
    try:
        subprocess.Popen([browser, f"--app={url}", "--window-size=390,860"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as e:
        print(f"the side window didn't open: {e}", file=sys.stderr)
        return False
    if sys.platform == "win32":
        for _ in range(60):
            if _dock():
                break
            time.sleep(0.25)
    return True


def _dock() -> bool:
    import ctypes
    from ctypes import wintypes

    user = ctypes.WinDLL("user32")
    # Without this, positions are wrong on a display that Windows scales. Older Windows lacks the call.
    if hasattr(user, "SetThreadDpiAwarenessContext"):
        user.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        user.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
        user.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
    user.FindWindowW.argtypes, user.FindWindowW.restype = [wintypes.LPCWSTR, wintypes.LPCWSTR], wintypes.HWND
    user.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND] + [ctypes.c_int] * 4 + [wintypes.UINT]
    user.GetDpiForWindow.argtypes = [wintypes.HWND]
    hwnd = user.FindWindowW(None, WINDOW_TITLE)
    if not hwnd:
        return False
    area = wintypes.RECT()
    user.SystemParametersInfoW(0x30, 0, ctypes.byref(area), 0)  # the screen without the taskbar
    width = round(390 * (user.GetDpiForWindow(hwnd) or 96) / 96)
    topmost = wintypes.HWND(-1)
    return bool(user.SetWindowPos(hwnd, topmost, area.right - width, area.top, width, area.bottom - area.top, 0x40))
