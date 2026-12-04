"""settings.json values that are not processing options, with type checking.

The file sits next to the exe where anyone can edit it, so nothing in it is
trusted: a wrong type or an impossible value falls back to the default. The
processing options live under "options" and are read by gui._saved_options.
"""
from __future__ import annotations

import dataclasses

import i18n

ASK_FROM = 3  # the line asking for a word appears from the third finished job on
ASK_COUNT_MAX = 9999  # the count stops here; only "3 or more" matters


@dataclasses.dataclass
class Prefs:
    update_check: bool = True  # once a day, ask the tools site whether a newer version exists
    update_check_last: str = ""  # YYYY-MM-DD of the last check the server answered
    update_check_skipped: str = ""  # "Later" was pressed for this version: do not show it again
    # Finished jobs (a run that saved at least one PDF). Only this number is kept,
    # never a file name or anything about the files.
    ask_count: int = 0
    ask_off: bool = False  # "Feedback & suggestions" or "Don't show again" was pressed


def load() -> Prefs:
    raw = i18n.load_settings()
    default = Prefs()

    def typed(key: str, kind: type):
        value = raw.get(key)
        # bool is an int subclass; a flag must not pass as a number or vice versa
        ok = isinstance(value, kind) and (kind is bool or not isinstance(value, bool))
        return value if ok else getattr(default, key)

    return Prefs(
        update_check=typed("update_check", bool),
        update_check_last=typed("update_check_last", str).strip()[:10],
        update_check_skipped=typed("update_check_skipped", str).strip()[:32],
        ask_count=max(0, min(typed("ask_count", int), ASK_COUNT_MAX)),
        ask_off=typed("ask_off", bool),
    )


def count_success(p: Prefs) -> None:
    """One more finished job. Once the line is switched off nothing is counted."""
    if not p.ask_off:
        p.ask_count = min(p.ask_count + 1, ASK_COUNT_MAX)


def should_ask(p: Prefs) -> bool:
    return not p.ask_off and p.ask_count >= ASK_FROM


def save(p: Prefs) -> None:
    settings = i18n.load_settings()
    settings.update(dataclasses.asdict(p))
    i18n.save_settings(settings)
