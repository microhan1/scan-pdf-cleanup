"""Start the built exe and time its start picture and its window (2026-11-10).

    python tests/measure_startup.py <exe> [runs=4] [--shot picture.png] [--open file.pdf] [--close]

- No internet: HTTP(S)_PROXY point at a dead proxy, so the new-version check cannot
  reach the site (global rule 8). APPDATA and TEMP go to a temporary folder per run, and
  the exe is copied once into a temporary folder of its own, so its settings.json never
  touches a real one (and the virus scan of a freshly copied exe hits run 1 only); a _MEI*
  folder left by the forced kill is removed with the run's folder.
- Only windows of this exe's own processes are counted, not a copy the user has open.
- A window with a title bar (WS_CAPTION) is the program window; one without is the start
  picture (PyInstaller's splash, titled "tk").
- Taskbar entries: visible, unowned windows without WS_EX_TOOLWINDOW.
- --open <pdf>: the exe is started with that file, as when a PDF is dropped on it, and
  the window is photographed 8 s later (the preview must be there).
- --close: the window is closed with WM_CLOSE as soon as it appears, while the heavy
  modules are still loading; the exit code and leftover _MEI* folders are reported.
Times are seconds since the process was started; the first run is a cold start and is
listed but left out of the average.
"""
import ctypes
import os
import shutil
import subprocess
import sys
import tempfile
import time
from ctypes import wintypes

sys.stdout.reconfigure(encoding="utf-8")

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
user32.SetProcessDPIAware()

GWL_STYLE, GWL_EXSTYLE = -16, -20
WS_CAPTION, WS_EX_TOOLWINDOW = 0x00C00000, 0x00000080
GW_OWNER = 4
WM_CLOSE = 0x0010
DEAD_PROXY = "http://127.0.0.1:9"
user32.GetWindowLongW.restype = ctypes.c_long
user32.GetWindow.restype = wintypes.HWND
kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE


class PE(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD), ("szExeFile", wintypes.WCHAR * 260)]


def family(root_pid):
    """root_pid and its descendants (a onefile exe starts itself a second time)."""
    snap = kernel32.CreateToolhelp32Snapshot(2, 0)
    pe = PE()
    pe.dwSize = ctypes.sizeof(PE)
    parents = {}
    ok = kernel32.Process32FirstW(snap, ctypes.byref(pe))
    while ok:
        parents[pe.th32ProcessID] = pe.th32ParentProcessID
        ok = kernel32.Process32NextW(snap, ctypes.byref(pe))
    kernel32.CloseHandle(snap)
    found = {root_pid}
    grew = True
    while grew:
        grew = False
        for pid, parent in parents.items():
            if parent in found and pid not in found:
                found.add(pid)
                grew = True
    return found


def windows_of(pids):
    out = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in pids:
            n = user32.GetWindowTextLengthW(hwnd)
            buf = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(hwnd, buf, n + 1)
            style = user32.GetWindowLongW(hwnd, GWL_STYLE)
            ex = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            r = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(r))
            out.append(dict(hwnd=hwnd, title=buf.value, pid=pid.value,
                            caption=(style & WS_CAPTION) == WS_CAPTION,
                            taskbar=not (ex & WS_EX_TOOLWINDOW) and not user32.GetWindow(hwnd, GW_OWNER),
                            size=(r.right - r.left, r.bottom - r.top)))
        return True
    user32.EnumWindows(cb, 0)
    return out


def shot(hwnd, path):
    """The start picture, by screen grab: it is not DPI-aware and PrintWindow misses its scaling."""
    from PIL import ImageGrab
    r = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    ImageGrab.grab((r.left, r.top, r.right, r.bottom), all_screens=True).save(path)
    print("   captured:", path, (r.left, r.top, r.right, r.bottom), flush=True)


def print_window(hwnd, path):
    """The program window alone, by PrintWindow, so another window on top is not in the picture."""
    from PIL import Image
    gdi32 = ctypes.windll.gdi32
    r = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    w, h = r.right - r.left, r.bottom - r.top
    hdc = user32.GetWindowDC(hwnd)
    mem = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    gdi32.SelectObject(mem, bmp)
    user32.PrintWindow(hwnd, mem, 2)  # PW_RENDERFULLCONTENT

    class BMI(ctypes.Structure):
        _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                    ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                    ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                    ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]
    bmi = BMI(ctypes.sizeof(BMI), w, -h, 1, 32, 0)
    buf = ctypes.create_string_buffer(w * h * 4)
    gdi32.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bmi), 0)
    Image.frombuffer("RGB", (w, h), buf, "raw", "BGRX", 0, 1).save(path)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(mem)
    user32.ReleaseDC(hwnd, hdc)
    print("   captured (PrintWindow):", path, (w, h), flush=True)


def is_main(w):
    return w["caption"] and w["title"] and w["title"] != "tk"


def start(exe, args=()):
    """Start the (already copied) exe with a fresh APPDATA and TEMP, offline."""
    root = tempfile.mkdtemp(prefix="scan_cleanup_measure_")
    tmp = os.path.join(root, "tmp")
    os.makedirs(tmp)
    env = dict(os.environ, APPDATA=os.path.join(root, "appdata"), TEMP=tmp, TMP=tmp,
               HTTP_PROXY=DEAD_PROXY, HTTPS_PROXY=DEAD_PROXY, http_proxy=DEAD_PROXY, https_proxy=DEAD_PROXY,
               NO_PROXY="", no_proxy="")
    t0 = time.perf_counter()
    proc = subprocess.Popen([exe, *args], env=env, cwd=root)
    return root, tmp, proc, t0


def finish(root, tmp, proc):
    mei = len([d for d in os.listdir(tmp) if d.startswith("_MEI")]) if os.path.isdir(tmp) else 0
    if proc.poll() is None:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
        time.sleep(1.0)
    shutil.rmtree(root, ignore_errors=True)
    return mei


def measure(exe, shot_path=None, limit=60):
    root, tmp, proc, t0 = start(exe)
    res = dict(splash=None, window=None, splash_gone=None, tasks_max=0, tasks_after=None, leftover=None)
    try:
        pids, last_family, settled = family(proc.pid), 0.0, None
        while time.perf_counter() - t0 < limit:
            now = time.perf_counter() - t0
            if now - last_family > 0.1:
                pids, last_family = family(proc.pid), now
            ws = windows_of(pids)
            plain = [w for w in ws if not w["caption"]]
            main = [w for w in ws if is_main(w)]
            res["tasks_max"] = max(res["tasks_max"], sum(w["taskbar"] for w in ws))
            if plain and res["splash"] is None:
                res["splash"] = now
                res["splash_info"] = {k: plain[0][k] for k in ("title", "taskbar", "size")}
                if shot_path:
                    time.sleep(0.15)
                    shot(plain[0]["hwnd"], shot_path)
            if main and res["window"] is None:
                res["window"], settled = now, now
                res["title"] = main[0]["title"]
            if res["window"] is not None and not plain and res["splash_gone"] is None:
                res["splash_gone"] = now
            if settled is not None and now - settled > 3.0:
                res["tasks_after"] = sum(w["taskbar"] for w in ws)
                res["leftover"] = len(plain)
                break
            time.sleep(0.01)
    finally:
        res["mei"] = finish(root, tmp, proc)
    return res


def close_check(exe):
    """Close the window the moment it appears (the modules still loading behind it)."""
    root, tmp, proc, t0 = start(exe)
    try:
        main = []
        while time.perf_counter() - t0 < 60 and not main:
            main = [w for w in windows_of(family(proc.pid)) if is_main(w)]
            time.sleep(0.01)
        assert main, "no window"
        user32.PostMessageW(main[0]["hwnd"], WM_CLOSE, 0, 0)
        t1 = time.perf_counter()
        rc = proc.wait(timeout=30)
        took = time.perf_counter() - t1
        time.sleep(0.5)
        left = [d for d in os.listdir(tmp) if d.startswith("_MEI")]
        return rc, took, len(left)
    finally:
        finish(root, tmp, proc)


def open_check(exe, pdf, shot_path, wait=8.0):
    """Start with a PDF, as a drop on the exe does, and photograph the window after `wait` s."""
    work = tempfile.mkdtemp(prefix="scan_cleanup_open_")
    local_pdf = shutil.copy(pdf, work)
    root, tmp, proc, t0 = start(exe, [local_pdf])
    try:
        main = []
        while time.perf_counter() - t0 < 60 and not main:
            main = [w for w in windows_of(family(proc.pid)) if is_main(w)]
            time.sleep(0.01)
        assert main, "no window"
        t_win = time.perf_counter() - t0
        time.sleep(wait)
        print_window(main[0]["hwnd"], shot_path)
        alive = proc.poll() is None
        return t_win, alive
    finally:
        finish(root, tmp, proc)
        shutil.rmtree(work, ignore_errors=True)


def fmt(v):
    return f"{v:.2f}" if isinstance(v, float) else "-"


def main():
    args = sys.argv[1:]
    shot_path = pdf = None
    close = False
    if "--shot" in args:
        i = args.index("--shot")
        shot_path = args[i + 1]
        del args[i:i + 2]
    if "--open" in args:
        i = args.index("--open")
        pdf = args[i + 1]
        del args[i:i + 2]
    if "--close" in args:
        close = True
        args.remove("--close")
    n = int(args[1]) if len(args) > 1 else 4
    print(f"{args[0]}  ({os.path.getsize(args[0]) / 1024 / 1024:.1f}MB)")
    home = tempfile.mkdtemp(prefix="scan_cleanup_exe_")   # the exe's own folder: its settings.json lands here
    exe = shutil.copy(args[0], home)
    try:
        run_all(exe, n, shot_path, pdf, close)
    finally:
        shutil.rmtree(home, ignore_errors=True)


def run_all(exe, n, shot_path, pdf, close):
    if pdf:
        t_win, alive = open_check(exe, pdf, shot_path or "open_check.png")
        print(f"started with a PDF: window after {t_win:.2f}s · still running after the wait: {alive}")
        return
    if close:
        for k in range(1, n + 1):
            rc, took, left = close_check(exe)
            ok = rc == 0 and left == 0 and took < 10
            print(f"close {k}: exit code {rc} · closed in {took:.2f}s · _MEI left {left} · {'ok' if ok else 'FAIL'}",
                  flush=True)
        return
    print("run | splash(s) | window(s) | splash gone(s) | taskbar max | taskbar after | splash left | _MEI  "
          "(run 1 is cold and left out of the average)")
    rows = []
    for k in range(1, n + 1):
        r = measure(exe, shot_path if k == 2 else None)
        rows.append(r)
        print(f"{k} | {fmt(r['splash'])} | {fmt(r['window'])} | {fmt(r['splash_gone'])} | {r['tasks_max']} | "
              f"{r['tasks_after']} | {r['leftover']} | {r['mei']}", flush=True)
        if r.get("splash_info"):
            print("   splash window:", r["splash_info"], flush=True)
    win = [r["window"] for r in rows[1:] if r["window"]]
    spl = [r["splash"] for r in rows[1:] if r["splash"]]
    if win:
        print(f"average from run 2: window {sum(win) / len(win):.2f}s"
              + (f" · splash {sum(spl) / len(spl):.2f}s" if spl else ""))


if __name__ == "__main__":
    main()
