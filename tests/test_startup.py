"""Start-up work (2026-11-10): numpy, pymupdf and PIL load behind the window, a file
that arrives before they are loaded waits for them, and the exe's start picture is
closed once the window is drawn.

    python -m pytest tests/test_startup.py -q

Every test runs in a fresh process: in a pytest process that already has numpy loaded
there is no way to see "not loaded yet". A slow or broken import is staged with a
finder put in front of sys.meta_path. Each process gets a temporary settings.json and
APPDATA, and the live site is blocked the same three ways tests/conftest.py blocks it
(urlopen, fetch's opener, check_async's fetcher) plus a dead proxy in the environment;
a process that tried anyway fails its test.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SAMPLE = os.path.join(ROOT, "samples", "sample_yellow_scan.pdf")
DEAD_PROXY = "http://127.0.0.1:9"

HEAD = r'''
import json, os, sys, threading, time
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, ROOT)

import urllib.error, urllib.request
TRIED = []
def _blocked(req, *a, **k):
    TRIED.append(str(getattr(req, "full_url", req)))
    raise urllib.error.URLError("no network in tests")
def _no_fetch(slug, version):
    TRIED.append(f"fetch({slug}, {version})")
    return None
urllib.request.urlopen = _blocked
import update_check as _uc
_uc.fetch.__kwdefaults__["opener"] = _blocked
_uc.check_async.__kwdefaults__["fetcher"] = _no_fetch
import i18n as _i18n
_i18n.SETTINGS_PATH = os.path.join(TMP, "settings.json")   # never the one next to main.py
with open(_i18n.SETTINGS_PATH, "w", encoding="utf-8") as _f:
    json.dump({"update_check": False}, _f)                   # the check is off, so nothing is even asked

def heavy():
    return {m: m in sys.modules for m in ("numpy", "pymupdf", "PIL.Image")}

class Slow:
    """Makes `import pymupdf` take 1.5 s, as it can from a onefile exe on a slow disk."""
    def find_spec(self, name, path=None, target=None):
        if name == "pymupdf":
            time.sleep(1.5)
        return None

class Broken:
    def find_spec(self, name, path=None, target=None):
        if name == "pymupdf":
            raise ImportError("boom pymupdf")
        return None

def digest(path):
    """The page images and sizes of a result PDF, so two runs can be compared."""
    import hashlib, pymupdf
    h = hashlib.sha256()
    doc = pymupdf.open(path)
    for page in doc:
        for img in page.get_images(full=True):
            h.update(doc.extract_image(img[0])["image"])
        h.update(repr((round(page.rect.width, 2), round(page.rect.height, 2))).encode())
    n = len(doc)
    doc.close()
    return f"{n}:{h.hexdigest()}"

def fake_splash():
    import types
    mod = types.ModuleType("pyi_splash")
    mod.calls = []
    mod.close = lambda: mod.calls.append(1)
    sys.modules["pyi_splash"] = mod
    return mod

def out(**kw):
    print("RESULT " + json.dumps(dict(kw, tried=TRIED), ensure_ascii=False), flush=True)
'''


def run(body: str, timeout: float = 120, **values) -> dict:
    tmp = tempfile.mkdtemp(prefix="scan_cleanup_startup_")
    try:
        script = os.path.join(tmp, "probe.py")
        with open(script, "w", encoding="utf-8") as f:
            f.write(f"ROOT = {ROOT!r}\nTMP = {tmp!r}\n")
            for k, v in values.items():
                f.write(f"{k} = {v!r}\n")
            f.write(HEAD + body)
        env = dict(os.environ, APPDATA=os.path.join(tmp, "appdata"), PYTHONIOENCODING="utf-8",
                   HTTP_PROXY=DEAD_PROXY, HTTPS_PROXY=DEAD_PROXY, NO_PROXY="")
        p = subprocess.run([sys.executable, script], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=env, timeout=timeout, cwd=tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    lines = [ln for ln in p.stdout.splitlines() if ln.startswith("RESULT ")]
    assert lines, f"no result, rc={p.returncode}\n{p.stdout[-800:]}\n{p.stderr[-1500:]}"
    assert p.returncode == 0, f"rc={p.returncode}\n{p.stderr[-1500:]}"
    result = json.loads(lines[-1][7:])
    assert result.pop("tried") == [], "the probe tried to reach the network"
    return result


@pytest.fixture
def pdf():
    """The sample scan, copied to a writable folder; the result lands next to it."""
    tmp = tempfile.mkdtemp(prefix="scan_cleanup_startup_pdf_")
    yield shutil.copy(SAMPLE, tmp)
    shutil.rmtree(tmp, ignore_errors=True)


# ------------------------------------------------------------ late imports
def test_importing_the_modules_loads_nothing_heavy():
    r = run("import cleanup, gui\nout(**heavy())\n")
    assert r == {"numpy": False, "pymupdf": False, "PIL.Image": False}


def test_window_comes_up_without_the_heavy_modules():
    r = run(r"""
import gui
app = gui.App()
app.root.update()
state = heavy()
state["title"] = app.root.title()
app.root.destroy()
out(**state)
""")
    assert r["title"]
    assert {k: v for k, v in r.items() if k != "title"} == {"numpy": False, "pymupdf": False, "PIL.Image": False}


def test_first_use_loads_and_swaps_in_the_real_modules():
    r = run(r"""
import cleanup
rect = cleanup.pymupdf.Rect(0, 0, 10, 20)
import numpy, pymupdf
from PIL import Image, ImageFilter
out(width=rect.width, np_real=cleanup.np is numpy, fitz_real=cleanup.pymupdf is pymupdf,
    image_real=cleanup.Image is Image, filter_real=cleanup.ImageFilter is ImageFilter,
    loaded=cleanup._heavy_loaded)
""")
    assert r == {"width": 10.0, "np_real": True, "fitz_real": True, "image_real": True, "filter_real": True,
                 "loaded": True}


def test_file_run_during_a_slow_import_gives_the_same_result(pdf):
    """The exe's case: the window is up, the modules are still loading in the
    background, and the user drops a file and presses Run at once."""
    out_a = os.path.join(os.path.dirname(pdf), "a.pdf")
    out_b = os.path.join(os.path.dirname(pdf), "b.pdf")
    plain = run(r"""
import cleanup
res = cleanup.process_pdf(PDF, cleanup.Options(), output_path=OUT)
out(pages=res.pages, failed=res.failed_pages, digest=digest(OUT))
""", PDF=pdf, OUT=out_a)
    early = run(r"""
import cleanup
sys.meta_path.insert(0, Slow())
threading.Thread(target=cleanup.preload_heavy, daemon=True).start()   # as gui.launch does
time.sleep(0.2)                                                        # the import is under way
t0 = time.perf_counter()
box = {}
def work():                                                            # the Run button's thread
    box["res"] = cleanup.process_pdf(PDF, cleanup.Options(), output_path=OUT)
th = threading.Thread(target=work)
th.start()
th.join()
out(pages=box["res"].pages, failed=box["res"].failed_pages, digest=digest(OUT),
    waited=time.perf_counter() - t0 > 1.0, loaded=cleanup._heavy_loaded)
""", PDF=pdf, OUT=out_b)
    assert plain["failed"] == [] and plain["pages"] == 3
    assert early["waited"] is True and early["loaded"] is True
    assert {k: early[k] for k in ("pages", "failed", "digest")} == plain


def test_broken_import_is_quiet_in_preload_and_raised_at_use_then_retried():
    r = run(r"""
import cleanup
sys.meta_path.insert(0, Broken())
cleanup.preload_heavy()                      # must not raise
flag = cleanup._heavy_loaded
try:
    cleanup.pymupdf.open
    err = None
except ImportError as e:                     # the real use reports it
    err = str(e)
del sys.meta_path[0]
cleanup.load_heavy()                         # and the next attempt succeeds
out(flag=flag, err=err, loaded=cleanup._heavy_loaded, width=cleanup.pymupdf.Rect(0, 0, 2, 3).width)
""")
    assert r == {"flag": False, "err": "boom pymupdf", "loaded": True, "width": 2.0}


def test_cli_works_with_the_late_imports(pdf):
    env = dict(os.environ, APPDATA=tempfile.mkdtemp(prefix="scan_cleanup_cli_"), PYTHONIOENCODING="utf-8",
               HTTP_PROXY=DEAD_PROXY, HTTPS_PROXY=DEAD_PROXY, NO_PROXY="")
    p = subprocess.run([sys.executable, os.path.join(ROOT, "main.py"), pdf, "-y", "--lang", "en"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=120,
                       cwd=os.path.dirname(pdf))
    shutil.rmtree(env["APPDATA"], ignore_errors=True)
    assert p.returncode == 0, p.stderr[-1500:]
    assert os.path.exists(os.path.join(os.path.dirname(pdf), "sample_yellow_scan_clean.pdf"))


# ------------------------------------------------------------ start picture
def test_launch_closes_the_splash_once_after_the_window_is_drawn():
    r = run(r"""
import gui, cleanup
splash = fake_splash()
seen = {}
APP = []
Real = gui.App
class Recording(Real):
    def __init__(self, *a, **k):
        Real.__init__(self, *a, **k)
        APP.append(self)
        self.root.after(2500, self.root.destroy)
gui.App = Recording
def on_close():
    seen.update(heavy())                      # nothing heavy yet: the preload starts after this
    seen["drawn"] = bool(APP) and bool(APP[0].root.winfo_viewable())
    splash.calls.append(1)
splash.close = on_close
gui.launch()
out(calls=len(splash.calls), at_close=seen, after=heavy(), loaded=cleanup._heavy_loaded)
""")
    assert r["calls"] == 1
    assert r["at_close"] == {"numpy": False, "pymupdf": False, "PIL.Image": False, "drawn": True}
    assert r["after"] == {"numpy": True, "pymupdf": True, "PIL.Image": True} and r["loaded"] is True


def test_splash_is_closed_when_the_window_cannot_be_made():
    r = run(r"""
import gui
splash = fake_splash()
def boom(*a, **k):
    raise RuntimeError("no display")
gui.App = boom
try:
    gui.launch()
    err = None
except RuntimeError as e:
    err = str(e)
out(calls=len(splash.calls), err=err)
""")
    assert r == {"calls": 1, "err": "no display"}


def test_close_splash_is_harmless_without_pyi_splash_or_when_it_fails():
    r = run(r"""
import gui
gui.close_splash()                           # plain Python: no pyi_splash at all
splash = fake_splash()
def bad():
    raise RuntimeError("socket gone")
splash.close = bad
gui.close_splash()
out(ok=True)
""")
    assert r == {"ok": True}
