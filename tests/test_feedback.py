"""「의견 보내기」: the address it builds, the button, what happens when no browser opens.
The button only opens a page in the browser; nothing is sent from the program. These
tests never open a real browser and never reach the network: webbrowser.open is faked,
conftest.py blocks urlopen, and every test here also counts socket calls (must be 0)."""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import urllib.parse
import urllib.request
import webbrowser

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import i18n  # noqa: E402
import update_check as uc  # noqa: E402
from version import APP_VERSION, UPDATE_SLUG  # noqa: E402

KO = f"https://chaekgalpi.co.kr/tools/scanpdfcleanup?utm_source=app&utm_medium=feedback&v={APP_VERSION}#feedback"
EN = f"https://chaekgalpi.co.kr/en/tools/scanpdfcleanup?utm_source=app&utm_medium=feedback&v={APP_VERSION}#feedback"
LANGS = ("ko", "en", "ja", "zh-CN")


@pytest.fixture(autouse=True)
def no_network(monkeypatch, block_live_site):
    """Every way out is counted: urlopen (on top of conftest's block) and the socket layer."""
    tried: list[str] = []
    blocked_urlopen = urllib.request.urlopen  # conftest's

    def urlopen(req, *a, **k):
        tried.append(f"urlopen {getattr(req, 'full_url', req)}")
        return blocked_urlopen(req, *a, **k)

    def refuse(name):
        def call(*a, **k):
            tried.append(f"{name} {a[1:2] or a[:1]}")
            raise OSError("no network in tests")
        return call

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(socket.socket, "connect", refuse("socket.connect"))
    monkeypatch.setattr(socket.socket, "connect_ex", refuse("socket.connect_ex"))
    monkeypatch.setattr(socket, "create_connection", refuse("socket.create_connection"))
    monkeypatch.setattr(socket, "getaddrinfo", refuse("socket.getaddrinfo"))
    yield tried
    assert tried == [], f"a feedback test tried to reach the network: {tried}"
    assert block_live_site.calls == []


# ------------------------------------------------------------------ a. the address
@pytest.mark.parametrize("lang,expected", [("ko", KO), ("en", EN), ("ja", EN), ("zh-CN", EN)])
def test_each_language_gets_its_exact_address(lang, expected):
    assert uc.feedback_url(UPDATE_SLUG, APP_VERSION, lang) == expected


@pytest.mark.parametrize("lang", [None, "", "fr", "de", "zh-TW", "zh", "english", "  ", 5])
def test_an_unknown_language_gets_the_korean_address(lang):
    assert uc.feedback_url(UPDATE_SLUG, APP_VERSION, lang) == KO


@pytest.mark.parametrize("lang,expected", [("EN", EN), ("En", EN), ("zh-cn", EN), ("ZH-CN", EN), ("JA", EN),
                                           ("KO", KO), (" en ", EN)])
def test_language_codes_are_read_without_regard_to_case(lang, expected):
    assert uc.feedback_url(UPDATE_SLUG, APP_VERSION, lang) == expected


@pytest.mark.parametrize("lang", LANGS)
def test_the_address_is_the_tools_page_feedback_box(lang):
    url = uc.feedback_url(UPDATE_SLUG, APP_VERSION, lang)
    assert url.startswith("https://chaekgalpi.co.kr/")
    assert url.endswith("#feedback")
    parts = urllib.parse.urlsplit(url)
    assert (parts.scheme, parts.netloc, parts.fragment) == ("https", "chaekgalpi.co.kr", "feedback")
    assert parts.path in ("/tools/scanpdfcleanup", "/en/tools/scanpdfcleanup")
    q = urllib.parse.parse_qs(parts.query)
    assert q["utm_source"] == ["app"] and q["utm_medium"] == ["feedback"]
    assert "utm_source=app" in url and "utm_medium=feedback" in url


def test_the_address_is_never_a_download_or_an_api():
    for lang in LANGS:
        path = urllib.parse.urlsplit(uc.feedback_url(UPDATE_SLUG, APP_VERSION, lang)).path
        assert "download" not in path and "/api/" not in path


def test_the_address_does_not_depend_on_settings_or_a_server_answer(monkeypatch):
    """Only constants: an edited settings.json or a server answer cannot redirect it."""
    monkeypatch.setattr(i18n, "load_settings", lambda: {"feedback_url": "https://evil.example/"})
    before = uc.feedback_url(UPDATE_SLUG, APP_VERSION, "ko")
    uc.interpret({"updateAvailable": True, "latest": "9.9.9", "url": "https://chaekgalpi.co.kr/x",
                  "feedbackUrl": "https://evil.example/"}, APP_VERSION)
    assert uc.feedback_url(UPDATE_SLUG, APP_VERSION, "ko") == before == KO


# ------------------------------------------------------------------ b. the version
def version_in(url: str) -> list[str] | None:
    return urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).get("v")


@pytest.mark.parametrize("version", ["0.2.1", "v0.2.1", "1.0.0-beta+3", "0.1.4", "10.20.300"])
def test_the_version_comes_back_unchanged(version):
    url = uc.feedback_url(UPDATE_SLUG, version, "ko")
    assert version_in(url) == [version]
    assert url.endswith("#feedback")


def test_a_plus_sign_is_encoded_so_it_is_not_read_as_a_space():
    url = uc.feedback_url(UPDATE_SLUG, "1.0.0-beta+3", "en")
    assert "v=1.0.0-beta%2B3" in url


@pytest.mark.parametrize("version", ["", None, "   "])
def test_no_version_leaves_v_out(version):
    url = uc.feedback_url(UPDATE_SLUG, version, "ko")
    assert url == "https://chaekgalpi.co.kr/tools/scanpdfcleanup?utm_source=app&utm_medium=feedback#feedback"
    assert version_in(url) is None and "v=" not in url


@pytest.mark.parametrize("version", ["0.2 1", "a&utm_source=evil", "1#2", "버전 0.2", "x=y", "a/b?c",
                                     "%41", "1.0;rm", "\t0.2\t"])
def test_an_odd_version_cannot_break_the_address(version):
    url = uc.feedback_url(UPDATE_SLUG, version, "ko")
    parts = urllib.parse.urlsplit(url)
    q = urllib.parse.parse_qs(parts.query, keep_blank_values=True)
    assert parts.fragment == "feedback" and url.count("#") == 1
    assert parts.path == "/tools/scanpdfcleanup"
    assert q["utm_source"] == ["app"] and q["utm_medium"] == ["feedback"]  # not overridden by the value
    assert set(q) == {"utm_source", "utm_medium", "v"}
    assert q["v"] == [version.strip()]
    assert url.isascii() and " " not in url


def test_the_real_version_is_sent_as_it_is():
    assert version_in(uc.feedback_url(UPDATE_SLUG, APP_VERSION, "ko")) == [APP_VERSION]


# ------------------------------------------------------------------ the window
class Browser:
    """Stands in for webbrowser.open: records every address, answers as told."""

    def __init__(self, answer=True):
        self.urls: list[str] = []
        self.answer = answer

    def __call__(self, url, *a, **k):
        self.urls.append(url)
        if isinstance(self.answer, BaseException):
            raise self.answer
        return self.answer


@pytest.fixture(scope="module")
def window():
    """One real App for the whole module, with settings kept in memory and the update
    check recorded instead of run. One window, not one per test: creating many Tk
    interpreters in a row now and then fails on Windows ("couldn't read init.tcl")."""
    import gui
    import prefs as prefs_mod

    store: dict = {}
    checks: list = []
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(i18n, "load_settings", lambda: dict(store))
        mp.setattr(i18n, "save_settings", lambda d: store.update(d))
        mp.setattr(prefs_mod, "save", lambda p: None)
        i18n.init("ko")
        with pytest.MonkeyPatch.context() as start:  # only while the window starts: that is when it asks
            start.setattr(uc, "check_async", lambda *a, **k: checks.append(a[1:3]) or True)
            inst = gui.App()
        inst.root.update()
        inst.checks = checks
        yield inst
        try:
            inst.root.destroy()
        except Exception:
            pass
    i18n.init("ko")


@pytest.fixture
def app(window, monkeypatch):
    """The module's window, back in Korean with an empty log; message boxes are recorded."""
    import gui

    warnings: list = []
    monkeypatch.setattr(gui.messagebox, "showwarning", lambda *a, **k: warnings.append(a))
    window.warnings = warnings
    if i18n.current_lang() != "ko":
        switch_lang(window, "ko")
    window.txt_log.configure(state="normal")
    window.txt_log.delete("1.0", "end")
    window.txt_log.configure(state="disabled")
    yield window
    window.var_update_check.set(True)
    window.prefs.update_check = True


def switch_lang(app, code):
    app.cmb_lang.current(i18n.LANGS.index(code))
    app._on_lang()
    app.root.update()


def state(app):
    return (list(app.files), app._status_key, app.lbl_status.cget("text"), str(app.btn_run.cget("state")),
            str(app.cmb_lang.cget("state")), app.var_update_check.get(), app.prefs, i18n.current_lang())


# ------------------------------------------------------------------ c. the button
def test_pressing_it_opens_the_address_exactly_once(app, monkeypatch):
    browser = Browser()
    monkeypatch.setattr(webbrowser, "open", browser)
    app._open_feedback()
    assert browser.urls == [KO]
    assert app.warnings == []


def test_clicking_the_link_runs_the_same_thing(app, monkeypatch):
    browser = Browser()
    monkeypatch.setattr(webbrowser, "open", browser)
    app.lnk_feedback.event_generate("<Button-1>")
    app.root.update()
    assert browser.urls == [KO]


def test_the_link_can_be_pressed_from_the_keyboard(app, monkeypatch):
    browser = Browser()
    monkeypatch.setattr(webbrowser, "open", browser)
    assert str(app.lnk_feedback.cget("takefocus")) in ("1", "True", "true")
    app.lnk_feedback.focus_set()  # inside the test window only
    app.root.update()
    for key in ("<Return>", "<space>"):
        app.lnk_feedback.event_generate(key)
    app.root.update()
    assert browser.urls == [KO, KO]


@pytest.mark.parametrize("code,expected", [("en", EN), ("ja", EN), ("zh-CN", EN), ("ko", KO)])
def test_switching_language_changes_the_next_address(app, monkeypatch, code, expected):
    browser = Browser()
    monkeypatch.setattr(webbrowser, "open", browser)
    app._open_feedback()
    switch_lang(app, code)
    app._open_feedback()
    assert browser.urls == [KO, expected]


def test_the_link_sits_in_the_header_next_to_the_update_switch(app):
    info = app.lnk_feedback.grid_info()
    assert info["in"] is app.chk_update.master
    assert int(info["row"]) == 0 and int(info["column"]) == int(app.chk_update.grid_info()["column"]) - 1
    assert app.lnk_feedback.winfo_ismapped()


def test_a_press_without_a_fake_browser_is_caught_by_the_guard(app, block_live_site):
    """conftest.py stands in for webbrowser.open in every test: no real browser opens."""
    block_live_site.expected = True  # this one presses without its own fake, on purpose
    app._open_feedback()
    assert block_live_site.calls == [f"webbrowser.open({KO})"]
    assert len(app.warnings) == 1  # the guard answers False, as a machine with no browser would
    block_live_site.calls.clear()


# ------------------------------------------------------------------ d. when no browser opens
@pytest.mark.parametrize("answer", [False, None, webbrowser.Error("no runnable browser"),
                                    OSError("[WinError 1155] no application is associated"),
                                    PermissionError("denied"), RuntimeError("odd")],
                         ids=["False", "None", "webbrowser.Error", "OSError", "PermissionError", "RuntimeError"])
def test_no_browser_shows_the_address_and_leaves_everything_as_it_was(app, monkeypatch, answer):
    monkeypatch.setattr(webbrowser, "open", Browser(answer))
    before = state(app)
    app._open_feedback()  # must not raise
    app.root.update()
    assert len(app.warnings) == 1
    title, message = app.warnings[0][:2]
    assert title == "의견 보내기" and KO in message
    log = app.txt_log.get("1.0", "end")
    assert KO in log  # also left in the log, where it can be selected and copied
    assert state(app) == before
    assert app.root.winfo_exists()


@pytest.mark.parametrize("code,expected", [("ko", KO), ("en", EN), ("ja", EN), ("zh-CN", EN)])
def test_the_failure_notice_is_in_the_screen_language(app, monkeypatch, code, expected):
    monkeypatch.setattr(webbrowser, "open", Browser(False))
    switch_lang(app, code)
    app._open_feedback()
    title, message = app.warnings[0][:2]
    assert title == i18n.t("btn_feedback")
    assert message == i18n.t("msg_feedback_failed", url=expected)
    assert "{url}" not in message


def test_the_button_still_works_after_a_failure(app, monkeypatch):
    browser = Browser(False)
    monkeypatch.setattr(webbrowser, "open", browser)
    app._open_feedback()
    browser.answer = True
    app._open_feedback()
    assert browser.urls == [KO, KO] and len(app.warnings) == 1


# ------------------------------------------------------------------ e. the words
NEW_KEYS = ("btn_feedback", "msg_feedback_failed", "log_feedback_url")
WORDS = {"ko": "의견 보내기", "en": "Send feedback", "ja": "ご意見を送る", "zh-CN": "发送反馈"}


def lang_file(code):
    with open(os.path.join(ROOT, "lang", f"{code}.json"), encoding="utf-8") as f:
        return json.load(f)


@pytest.mark.parametrize("code", LANGS)
def test_the_new_words_are_in_every_language_file(code):
    data = lang_file(code)
    for key in NEW_KEYS:
        assert isinstance(data.get(key), str) and data[key].strip(), f"{code}: {key}"
    assert data["btn_feedback"] == WORDS[code]
    assert "{url}" in data["msg_feedback_failed"] and "{url}" in data["log_feedback_url"]


def test_every_language_file_has_the_same_keys():
    keys = {code: set(lang_file(code)) for code in LANGS}
    assert all(k == keys["ko"] for k in keys.values()), {c: keys["ko"] ^ k for c, k in keys.items()}


@pytest.mark.parametrize("code", LANGS)
def test_the_failure_notice_reads_in_each_language(code):
    i18n.init(code)
    text = i18n.t("msg_feedback_failed", url=EN)
    assert EN in text and text != "msg_feedback_failed"
    i18n.init("ko")


def test_switching_language_relabels_the_link(app):
    assert app.lnk_feedback.cget("text") == "의견 보내기"
    for code in ("en", "ja", "zh-CN", "ko"):
        switch_lang(app, code)
        assert app.lnk_feedback.cget("text") == WORDS[code]


# ------------------------------------------------------------------ f. nothing else changed
def test_the_update_check_is_scheduled_once_as_before(app, monkeypatch):
    monkeypatch.setattr(webbrowser, "open", Browser())
    asked = []
    monkeypatch.setattr(uc, "check_async", lambda *a, **k: asked.append(a) or True)
    assert app.checks == [(UPDATE_SLUG, APP_VERSION)]
    prefs_before = app.prefs
    app._open_feedback()
    app._open_feedback()
    assert app.checks == [(UPDATE_SLUG, APP_VERSION)] and asked == []  # pressing feedback asks nothing
    assert app.prefs == prefs_before and app.var_update_check.get() is True


def test_the_update_button_still_opens_the_tools_page(app, monkeypatch):
    browser = Browser()
    monkeypatch.setattr(webbrowser, "open", browser)
    url = "https://chaekgalpi.co.kr/tools/scanpdfcleanup?utm_source=app&utm_medium=update"
    app._on_update_result(uc.UpdateInfo("9.9.9", APP_VERSION, url, url.replace("/tools/", "/en/tools/")), False)
    app.root.update()
    assert app.frm_update.winfo_manager()
    app._update_open()
    assert browser.urls == [url] and not app.frm_update.winfo_manager()


def test_switching_off_the_update_check_does_not_hide_the_feedback_link(app):
    app.var_update_check.set(False)
    app._on_update_toggle()
    app.root.update()
    assert app.lnk_feedback.winfo_ismapped()


def run_cli(*args):
    return subprocess.run([sys.executable, os.path.join(ROOT, "main.py"), *args], capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=60, cwd=ROOT,
                          env=dict(os.environ, PYTHONIOENCODING="utf-8", HTTP_PROXY="http://127.0.0.1:9",
                                   HTTPS_PROXY="http://127.0.0.1:9"))


@pytest.mark.parametrize("lang", LANGS)
def test_cli_help_is_unchanged(lang):
    p = run_cli("--help", "--lang", lang)
    assert p.returncode == 0, p.stderr
    for opt in ("--whiten", "--contrast", "--mode", "--dpi", "--deskew", "--no-deskew", "--password",
                "--yes", "--lang", "--gui"):
        assert opt in p.stdout
    assert "feedback" not in p.stdout.lower() and WORDS[lang] not in p.stdout  # the CLI has no feedback option


def test_cli_has_no_version_option_as_before():
    """There never was a --version; argparse still refuses it the usual way."""
    p = run_cli("--version", "--lang", "en")
    assert p.returncode == 2 and "--version" in p.stderr
