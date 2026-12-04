"""The line that asks for a word once a job is done (tool-ask, 12-04).

From the third run that saved a PDF, one line appears under the status: a question,
「의견·제안 보내기」 and 「다시 보지 않기」. No window, no focus taken. Either link
switches it off for good. Only a count and an off flag are kept in settings.

These tests never open a real browser and never reach the network (conftest blocks
urlopen and webbrowser; here every socket call is counted too, and must be 0). The
real settings.json is never read or written: settings live in a dict per test."""
from __future__ import annotations

import json
import os
import socket
import sys
import urllib.parse
import webbrowser

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import cleanup  # noqa: E402
import i18n  # noqa: E402
import prefs as prefs_mod  # noqa: E402
import update_check as uc  # noqa: E402
from version import APP_VERSION, UPDATE_SLUG  # noqa: E402

KO = f"https://chaekgalpi.co.kr/tools/scanpdfcleanup?utm_source=app&utm_medium=ask&v={APP_VERSION}#feedback"
EN = f"https://chaekgalpi.co.kr/en/tools/scanpdfcleanup?utm_source=app&utm_medium=ask&v={APP_VERSION}#feedback"
LANGS = ("ko", "en", "ja", "zh-CN")
WORDS = {  # instruction §2, the same as the web version
    "ko": ("도움이 됐나요? 써 보신 소감이나 바라는 점을 들려주세요.", "의견·제안 보내기", "다시 보지 않기"),
    "en": ("Did this help? Tell us how it went or what you would like.", "Feedback & suggestions",
           "Don't show again"),
    "ja": ("お役に立ちましたか？使ってみたご感想やご要望をお聞かせください。", "ご意見・ご提案を送る", "今後表示しない"),
    "zh-CN": ("有帮助吗？欢迎告诉我们使用感受或建议。", "发送意见和建议", "不再显示"),
}
REAL_SETTINGS = i18n.SETTINGS_PATH


def _stamp():
    try:
        st = os.stat(REAL_SETTINGS)
        return st.st_size, st.st_mtime_ns
    except OSError:
        return None


@pytest.fixture(scope="module", autouse=True)
def real_settings_untouched():
    before = _stamp()
    yield
    assert _stamp() == before, "a test changed the user's settings.json"


@pytest.fixture(autouse=True)
def no_network(monkeypatch, block_live_site):
    tried: list[str] = []

    def refuse(name):
        def call(*a, **k):
            tried.append(name)
            raise OSError("no network in tests")
        return call

    monkeypatch.setattr(socket.socket, "connect", refuse("socket.connect"))
    monkeypatch.setattr(socket.socket, "connect_ex", refuse("socket.connect_ex"))
    monkeypatch.setattr(socket, "create_connection", refuse("socket.create_connection"))
    monkeypatch.setattr(socket, "getaddrinfo", refuse("socket.getaddrinfo"))
    yield
    assert tried == [] and block_live_site.calls == []


@pytest.fixture
def store(monkeypatch):
    """settings.json in memory."""
    data: dict = {}
    monkeypatch.setattr(i18n, "load_settings", lambda: json.loads(json.dumps(data)))
    monkeypatch.setattr(i18n, "save_settings", lambda d: (data.clear(), data.update(json.loads(json.dumps(d)))))
    return data


class Browser:
    def __init__(self, answer=True):
        self.urls: list[str] = []
        self.answer = answer

    def __call__(self, url, *a, **k):
        self.urls.append(url)
        return self.answer


# ------------------------------------------------------------------ a. counting rule
def test_first_and_second_success_show_nothing_third_shows_the_line():
    p = prefs_mod.Prefs()
    seen = []
    for _ in range(5):
        prefs_mod.count_success(p)
        seen.append(prefs_mod.should_ask(p))
    assert seen == [False, False, True, True, True] and p.ask_count == 5


def test_once_switched_off_it_never_asks_and_stops_counting():
    p = prefs_mod.Prefs(ask_count=7, ask_off=True)
    prefs_mod.count_success(p)
    assert not prefs_mod.should_ask(p) and p.ask_count == 7


def test_the_count_stops_at_its_ceiling():
    p = prefs_mod.Prefs(ask_count=prefs_mod.ASK_COUNT_MAX)
    prefs_mod.count_success(p)
    assert p.ask_count == prefs_mod.ASK_COUNT_MAX and prefs_mod.should_ask(p)


def test_a_fresh_install_starts_at_zero_and_on(store):
    p = prefs_mod.load()
    assert (p.ask_count, p.ask_off) == (0, False)


@pytest.mark.parametrize("raw,count,off", [
    ({"ask_count": 3, "ask_off": True}, 3, True),
    ({"ask_count": -5}, 0, False),
    ({"ask_count": True, "ask_off": 1}, 0, False),  # a flag is not a number, a number is not a flag
    ({"ask_count": "4", "ask_off": "yes"}, 0, False),
    ({"ask_count": 10 ** 12}, prefs_mod.ASK_COUNT_MAX, False),
    ({"ask_count": 2.9}, 0, False),
])
def test_an_edited_settings_file_cannot_break_it(store, raw, count, off):
    store.update(raw)
    p = prefs_mod.load()
    assert (p.ask_count, p.ask_off) == (count, off)


def test_save_keeps_only_the_two_fields_next_to_the_rest(store):
    store.update({"lang": "ko", "options": {"dpi": 300}})
    p = prefs_mod.load()
    prefs_mod.count_success(p)
    prefs_mod.save(p)
    assert store["ask_count"] == 1 and store["ask_off"] is False
    assert store["lang"] == "ko" and store["options"] == {"dpi": 300}
    assert set(store) - {"lang", "options"} == {"update_check", "update_check_last", "update_check_skipped",
                                                "ask_count", "ask_off"}


# ------------------------------------------------------------------ b. the address
@pytest.mark.parametrize("lang,expected", [("ko", KO), ("en", EN), ("ja", EN), ("zh-CN", EN)])
def test_each_language_gets_its_ask_address(lang, expected):
    assert uc.feedback_url(UPDATE_SLUG, APP_VERSION, lang, medium="ask") == expected


def test_one_korean_page_and_three_english_pages():
    urls = [uc.feedback_url(UPDATE_SLUG, APP_VERSION, c, medium="ask") for c in LANGS]
    assert sum("/tools/" in u and "/en/tools/" not in u for u in urls) == 1
    assert sum("/en/tools/" in u for u in urls) == 3
    for u in urls:
        assert u.startswith("https://chaekgalpi.co.kr/") and u.endswith("#feedback")
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(u).query)
        assert q == {"utm_source": ["app"], "utm_medium": ["ask"], "v": [APP_VERSION]}


def test_the_header_link_still_says_feedback():
    assert "utm_medium=feedback" in uc.feedback_url(UPDATE_SLUG, APP_VERSION, "ko")
    assert uc.feedback_url(UPDATE_SLUG, APP_VERSION, "ko", medium="feedback") == \
        uc.feedback_url(UPDATE_SLUG, APP_VERSION, "ko")


@pytest.mark.parametrize("medium", ["", "x", "ask&utm_source=evil", "ASK", None, 5])
def test_an_unknown_medium_falls_back_to_feedback(medium):
    u = uc.feedback_url(UPDATE_SLUG, APP_VERSION, "ko", medium=medium)
    assert "utm_medium=feedback" in u and "evil" not in u


# ------------------------------------------------------------------ c. the words
def lang_file(code):
    with open(os.path.join(ROOT, "lang", f"{code}.json"), encoding="utf-8") as f:
        return json.load(f)


@pytest.mark.parametrize("code", LANGS)
def test_the_words_match_the_instruction(code):
    data = lang_file(code)
    q, go, close = WORDS[code]
    assert (data["ask_question"], data["ask_go"], data["ask_close"]) == (q, go, close)
    assert data["btn_feedback"] == go  # the header link has the same name now


@pytest.mark.parametrize("code", LANGS)
def test_no_reward_or_rating_words(code):
    text = " ".join(lang_file(code)[k] for k in ("ask_question", "ask_go", "ask_close")).lower()
    for word in ("별점", "보상", "선물", "추첨", "광고", "reward", "gift", "star", "rate", "prize",
                 "報酬", "プレゼント", "星", "奖励", "礼品", "评分"):
        assert word not in text, f"{code}: {word}"


# ------------------------------------------------------------------ d. the window
@pytest.fixture(scope="module")
def window():
    """One real App for the module (several Tk interpreters in a row sometimes fail on
    Windows). Settings live in `window.store`; the update check is not run."""
    import gui

    data: dict = {}
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(i18n, "load_settings", lambda: json.loads(json.dumps(data)))
        mp.setattr(i18n, "save_settings", lambda d: (data.clear(), data.update(json.loads(json.dumps(d)))))
        mp.setattr(gui.messagebox, "showinfo", lambda *a, **k: None)
        i18n.init("ko")
        with pytest.MonkeyPatch.context() as start:  # only while the window starts: that is when it asks
            start.setattr(uc, "check_async", lambda *a, **k: True)
            inst = gui.App()
        inst.root.update()
        inst.store = data
        yield inst
        try:
            inst.root.destroy()
        except Exception:
            pass
    i18n.init("ko")


@pytest.fixture
def app(window):
    """The window as a fresh install: count 0, line on, hidden, Korean."""
    window.prefs.ask_count, window.prefs.ask_off = 0, False
    window.store.pop("ask_count", None)
    window.store.pop("ask_off", None)
    window._hide_ask()
    if i18n.current_lang() != "ko":
        switch_lang(window, "ko")
    window.root.update()
    return window


def switch_lang(app, code):
    app.cmb_lang.current(i18n.LANGS.index(code))
    app._on_lang()
    app.root.update()


def shown(app) -> bool:
    app.root.update_idletasks()
    return bool(app.frm_ask.winfo_manager())


def finish(app, *, count=1, cancelled=False):
    app._finished(cancelled=cancelled, count=count, failed=0)
    app.root.update()


def test_the_line_appears_from_the_third_finished_job(app):
    seen = []
    for _ in range(4):
        finish(app)
        seen.append(shown(app))
    assert seen == [False, False, True, True]
    assert app.store["ask_count"] == 4


def test_cancelled_and_all_failed_runs_are_not_counted(app):
    finish(app, cancelled=True)
    finish(app, count=0)
    finish(app, cancelled=True, count=2)  # cancelled after saving some files: still not counted
    assert app.prefs.ask_count == 0 and not shown(app)


def test_the_line_sits_under_the_status_in_the_bottom_row(app):
    app.prefs.ask_count = 2
    finish(app)
    info = app.frm_ask.grid_info()
    assert info["in"] == app.lbl_status.master and int(info["row"]) == int(app.lbl_status.grid_info()["row"]) + 1
    assert app.lbl_status.cget("text") == "완료"


def test_no_window_opens_and_focus_stays_where_it_was(app):
    before = set(app.root.winfo_children())
    focus = app.root.focus_get()
    app.prefs.ask_count = 2
    finish(app)
    assert shown(app)
    assert set(app.root.winfo_children()) == before  # no Toplevel added
    assert app.root.focus_get() is focus


@pytest.mark.parametrize("code,expected", [("ko", KO), ("en", EN), ("ja", EN), ("zh-CN", EN)])
def test_send_opens_the_ask_address_once_and_switches_it_off(app, monkeypatch, code, expected):
    browser = Browser()
    monkeypatch.setattr(webbrowser, "open", browser)
    switch_lang(app, code)
    app.prefs.ask_count = 2
    finish(app)
    app.lnk_ask_go.event_generate("<Button-1>")
    app.root.update()
    assert browser.urls == [expected]
    assert app.prefs.ask_off is True and app.store["ask_off"] is True and not shown(app)
    finish(app)
    assert not shown(app)


def test_when_no_browser_opens_the_address_goes_to_the_log_without_a_window(app, monkeypatch):
    import gui

    boxes = []
    monkeypatch.setattr(webbrowser, "open", Browser(answer=False))
    monkeypatch.setattr(gui.messagebox, "showwarning", lambda *a, **k: boxes.append(a))
    app.prefs.ask_count = 2
    finish(app)
    app._ask_go()
    assert KO in app.txt_log.get("1.0", "end") and boxes == [] and app.prefs.ask_off


def test_dont_show_again_hides_it_for_good_without_opening_anything(app, monkeypatch):
    browser = Browser()
    monkeypatch.setattr(webbrowser, "open", browser)
    app.prefs.ask_count = 2
    finish(app)
    app.lnk_ask_close.event_generate("<Button-1>")
    app.root.update()
    assert browser.urls == [] and not shown(app) and app.store["ask_off"] is True
    for _ in range(3):
        finish(app)
    assert not shown(app)


def test_the_links_answer_enter_and_space_and_tab_reaches_them(app):
    """Bindings only: forcing the OS focus here would take it from whatever else is open
    (and left the next test module's window without it)."""
    for link in (app.lnk_ask_go, app.lnk_ask_close):
        assert str(link.cget("takefocus")) in ("1", "True", "true")
        for seq in ("<Button-1>", "<Return>", "<space>"):
            assert link.bind(seq), seq


def test_ignoring_it_keeps_it_for_the_next_job(app):
    app.prefs.ask_count = 2
    finish(app)
    finish(app)
    assert shown(app) and not app.prefs.ask_off


@pytest.mark.parametrize("code", LANGS)
def test_switching_language_relabels_the_line(app, code):
    app.prefs.ask_count = 2
    finish(app)
    switch_lang(app, code)
    q, go, close = WORDS[code]
    assert (app.lbl_ask.cget("text"), app.lnk_ask_go.cget("text"), app.lnk_ask_close.cget("text")) == (q, go, close)
    assert app.lnk_feedback.cget("text") == go


class SyncThread:
    """run()'s worker, run at start() in this thread: root.after needs the Tk thread
    when no mainloop is turning, and the order of events stays fixed."""

    def __init__(self, target=None, daemon=None, **kw):
        self.target = target

    def start(self):
        self.target()

    def is_alive(self):
        return False


def test_settings_hold_only_the_count_never_a_file_name(app, monkeypatch, tmp_path):
    """A real run() with process_pdf faked: one success, then the stored settings are checked."""
    import gui

    monkeypatch.setattr(gui.threading, "Thread", SyncThread)
    src = str(tmp_path / "내 스캔 책.pdf")

    def fake_process(path, opts, **kw):
        return cleanup.FileResult(input_path=path, output_path=path[:-4] + "_clean.pdf", pages=3)

    monkeypatch.setattr(cleanup, "process_pdf", fake_process)
    app.files, app.page_counts, app.passwords = [src], {src: 3}, {}
    try:
        app.run()
        app.root.update()  # runs what the worker queued with root.after
    finally:
        app.files, app.page_counts = [], {}
    assert app.prefs.ask_count == 1
    dumped = json.dumps(app.store, ensure_ascii=False)
    assert "스캔" not in dumped and "_clean" not in dumped and str(tmp_path.name) not in dumped


def test_a_new_run_takes_the_line_away_until_it_finishes(app, monkeypatch, tmp_path):
    import gui

    monkeypatch.setattr(gui.threading, "Thread", SyncThread)
    src = str(tmp_path / "a.pdf")
    monkeypatch.setattr(cleanup, "process_pdf",
                        lambda path, opts, **kw: (_ for _ in ()).throw(RuntimeError("broken file")))
    app.prefs.ask_count = 2
    finish(app)
    assert shown(app)
    app.files, app.page_counts, app.passwords = [src], {src: 1}, {}
    try:
        app.run()
        assert not shown(app)  # hidden while it runs
        app.root.update()  # runs what the worker queued with root.after
    finally:
        app.files, app.page_counts = [], {}
    assert not shown(app) and app.prefs.ask_count == 3  # the failed run was not counted


def test_a_press_without_a_fake_browser_is_caught_by_the_guard(app, block_live_site):
    """conftest's stand-in records it: no real browser is opened."""
    app.prefs.ask_count = 2
    finish(app)
    app._ask_go()
    assert block_live_site.calls == [f"webbrowser.open({KO})"]
    block_live_site.calls.clear()
