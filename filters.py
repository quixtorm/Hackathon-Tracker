"""Decides whether a found event is worth an alert, and which section it belongs to."""
import re
from dataclasses import dataclass, field

import config


@dataclass
class Event:
    uid: str            # unique id, e.g. "devpost:123" or "tg:itpark_uz/22256"
    source: str         # human readable source name
    title: str
    url: str
    text: str = ""      # description / post text used for matching
    scope: str = "intl"  # "uz" or "intl"
    online: bool | None = None
    when: str = ""      # dates / deadline as given by the source
    rules: str = ""     # long full description: only scanned for "no AI" rules, not for tracks
    company: str = ""   # set by sources that are company hackathons by nature
    extra: dict = field(default_factory=dict)


@dataclass
class Verdict:
    ok: bool
    tracks: list[str]
    ai: str  # "allowed", "unclear", "banned"
    reason: str = ""
    category: str = ""  # "uz" | "intl" | "bigtech"
    company: str = ""


def _norm(s: str) -> str:
    s = s.lower()
    for ch in "ʻʼ’‘`´":
        s = s.replace(ch, "'")
    # some Uzbek channels write with Turkish-style letters
    for a, b in (("ş", "sh"), ("ç", "ch"), ("ğ", "g'"), ("ö", "o'")):
        s = s.replace(a, b)
    return s


def _has_word(text: str, word: str) -> bool:
    # short keywords (ai, ml, defi, bank, aws) must be whole words; longer ones are stems
    if len(word) <= 4:
        return re.search(rf"(?<![\w]){re.escape(word)}(?![\w])", text) is not None
    return word in text


def match_tracks(text: str) -> list[str]:
    t = _norm(text)
    return [name for name, words in config.TRACKS.items() if any(_has_word(t, w) for w in words)]


def match_company(text: str) -> str:
    t = _norm(text)
    for c in config.BIGTECH_COMPANIES:
        if re.search(rf"(?<![\w]){re.escape(c)}(?![\w])", t):
            return c.title() if len(c) > 4 else c.upper()
    return ""


def ai_policy(text: str) -> str:
    t = _norm(text)
    if any(re.search(p, t) for p in config.AI_BANNED_PATTERNS):
        return "banned"
    if any(_has_word(t, w) for w in config.AI_POSITIVE_WORDS):
        return "allowed"
    return "unclear"


def is_hackathon(text: str) -> bool:
    t = _norm(text)
    return any(w in t for w in config.HACKATHON_WORDS)


def is_online(text: str) -> bool:
    t = _norm(text)
    return any(_has_word(t, w) for w in config.ONLINE_WORDS)


def judge(ev: Event) -> Verdict:
    full = f"{ev.title}\n{ev.text}"
    tracks = match_tracks(full)
    ai = ai_policy(f"{full}\n{ev.rules}")

    def no(reason):
        return Verdict(False, tracks, ai, reason)

    if ai == "banned":
        return no("AI not allowed")
    if config.STRICT_AI and ai != "allowed":
        return no("AI rules unclear (STRICT_AI)")

    if ev.scope == "uz":
        if not is_hackathon(full):
            return no("not a hackathon post")
        t = _norm(full)
        if not any(w in t for w in config.REGISTRATION_WORDS):
            return no("no registration call (report/news post)")
        if any(w in t for w in config.RESULTS_WORDS) and "ro'yxatdan" not in t and "registr" not in t:
            return no("looks like a results post")
        if config.UZ_REQUIRE_TRACK and not tracks:
            return no("no track match")
        return Verdict(True, tracks, ai, category="uz")

    # international: must be online
    online = ev.online if ev.online is not None else is_online(full)
    if not online:
        return no("not online")
    # only title + organizer, so "register via Google Form" doesn't count as a Google hackathon
    company = ev.company or match_company(f"{ev.title}\n{ev.extra.get('org', '')}")
    if company:  # Big Tech section: any track
        return Verdict(True, tracks, ai, category="bigtech", company=company)
    if config.INTL_REQUIRE_TRACK and not tracks:
        return no("no track match")
    return Verdict(True, tracks, ai, category="intl")
