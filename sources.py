"""Fetchers. Each returns a list of filters.Event. A failing source never stops the others."""
import html
import logging
import re

import requests
from bs4 import BeautifulSoup

import config
from filters import Event

log = logging.getLogger("sources")
UA = {"User-Agent": "Mozilla/5.0 (hackathon-notifier bot)"}
TIMEOUT = 25


def _strip_html(s: str) -> str:
    return BeautifulSoup(s or "", "html.parser").get_text(" ", strip=True)


# ---------------- Uzbekistan: public Telegram channels ----------------

def telegram_channel(channel: str) -> list[Event]:
    r = requests.get(f"https://t.me/s/{channel}", headers=UA, timeout=TIMEOUT)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    out = []
    for m in soup.select(".tgme_widget_message"):
        post = m.get("data-post")  # "channel/123"
        body = m.select_one(".tgme_widget_message_text")
        if not post or not body:
            continue
        text = body.get_text("\n", strip=True)
        links = [a["href"] for a in body.select("a[href]") if a["href"].startswith("http")]
        t = m.select_one("time")
        # title = first line that has real words (skip emoji-only / hashtag lines)
        first_line = next((ln for ln in text.split("\n")
                           if sum(c.isalpha() for c in ln) >= 8 and not ln.startswith("#")),
                          text[:80])[:120]
        out.append(Event(
            uid=f"tg:{post}", source=f"Telegram @{channel}", title=first_line,
            url=f"https://t.me/{post}", text=text, scope="uz",
            when=t["datetime"][:16].replace("T", " ") if t and t.has_attr("datetime") else "",
            extra={"links": links[:3]},
        ))
    return out


def all_telegram() -> list[Event]:
    events = []
    for ch in config.UZ_TELEGRAM_CHANNELS:
        try:
            events += telegram_channel(ch)
        except Exception as e:  # noqa: BLE001
            log.warning("telegram @%s failed: %s", ch, e)
    return events


# ---------------- International online hackathons ----------------

def _devpost_page(params: dict, company: str = "") -> list[Event]:
    r = requests.get("https://devpost.com/api/hackathons",
                     params={"status[]": ["upcoming", "open"], **params}, headers=UA, timeout=TIMEOUT)
    r.raise_for_status()
    out = []
    for h in r.json().get("hackathons", []):
        if h.get("invite_only"):
            continue
        loc = (h.get("displayed_location") or {}).get("location", "")
        themes = ", ".join(t["name"] for t in h.get("themes", []))
        org = h.get("organization_name") or ""
        out.append(Event(
            uid=f"devpost:{h['id']}", source="Devpost", title=h["title"], url=h["url"],
            text=f"{themes}\n{org}", scope="intl", company=company,
            online=loc.lower() == "online", when=h.get("submission_period_dates", ""),
            extra={"prize": _strip_html(h.get("prize_amount", "")), "org": org},
        ))
    return out


def devpost() -> list[Event]:
    out = []
    for page in (1, 2, 3):
        out += _devpost_page({"order_by": "recently-added", "page": page})
    return out


def devpost_companies() -> list[Event]:
    """Devpost search by company name. A hit is only trusted if the company
    also appears in title/organizer, or the search term is very specific."""
    out = []
    for q in config.DEVPOST_COMPANY_QUERIES:
        for ev in _devpost_page({"search": q}):
            label = q.title()
            if q in ("anthropic", "claude", "openai", "mistral", "hugging face"):
                ev.company = label  # specific enough: these words only appear if they sponsor
            out.append(ev)
    return out


def starfield() -> list[Event]:
    """Starfield Labs (formerly lablab.ai): online AI hackathons with AI-company partners."""
    r = requests.get("https://starfieldlabs.ai/ai-hackathons", headers=UA, timeout=TIMEOUT)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    out, seen = [], set()
    for a in soup.select('a[href^="/ai-hackathons/"]'):
        slug = a["href"].split("/ai-hackathons/")[1].split("?")[0]
        title = a.get_text(" ", strip=True)
        if not slug or slug in seen or not title:
            continue
        seen.add(slug)
        out.append(Event(
            uid=f"starfield:{slug}", source="Starfield Labs (lablab.ai)", title=title,
            url=f"https://starfieldlabs.ai/ai-hackathons/{slug}", text="AI hackathon, online",
            scope="intl", online=True, company="AI partners",
        ))
    return out


def devfolio() -> list[Event]:
    r = requests.post(
        "https://api.devfolio.co/api/search/hackathons",
        json={"type": "application_open", "from": 0, "size": 60},
        headers=UA, timeout=TIMEOUT,
    )
    r.raise_for_status()
    out = []
    for hit in r.json().get("hits", {}).get("hits", []):
        s = hit["_source"]
        if s.get("private"):
            continue
        themes = ", ".join(t["name"] for t in s.get("themes") or [])
        reg_end = (s.get("hackathon_setting") or {}).get("reg_ends_at") or ""
        out.append(Event(
            uid=f"devfolio:{s['uuid']}", source="Devfolio", title=s["name"],
            url=f"https://{s['slug']}.devfolio.co/",
            text=f"{s.get('tagline') or ''}\n{themes}\n{(s.get('desc') or '')[:600]}", scope="intl",
            rules=s.get("desc") or "",
            online=bool(s.get("is_online")),
            when=f"registration until {reg_end[:10]}" if reg_end else "",
            extra={"org": s.get("hosted_by") or ""} if isinstance(s.get("hosted_by"), str) else {},
        ))
    return out


def unstop() -> list[Event]:
    r = requests.get(
        "https://unstop.com/api/public/opportunity/search-result",
        params={"opportunity": "hackathons", "per_page": 40, "oppstatus": "open"},
        headers=UA, timeout=TIMEOUT,
    )
    r.raise_for_status()
    out = []
    for o in r.json().get("data", {}).get("data", []):
        tags = ", ".join(t.get("name", "") for t in (o.get("tags") or []))
        details = _strip_html(o.get("details", ""))
        out.append(Event(
            uid=f"unstop:{o['id']}", source="Unstop", title=o["title"],
            url=o.get("seo_url") or f"https://unstop.com/{o.get('public_url', '')}",
            text=f"{tags}\n{details[:600]}", rules=details, scope="intl",
            online=o.get("region") == "online",
            when=f"ends {o['end_date'][:10]}" if o.get("end_date") else "",
        ))
    return out


def mlh() -> list[Event]:
    from datetime import date
    year = date.today().year + (1 if date.today().month >= 7 else 0)  # MLH seasons run Jul->Jun
    r = requests.get(f"https://mlh.io/seasons/{year}/events", headers=UA, timeout=TIMEOUT)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    out = []
    for a in soup.select("a[href]"):
        if "utm_campaign=events" not in a["href"]:
            continue
        parts = [p for p in a.get_text("|", strip=True).split("|") if p]
        text = " ".join(parts)
        if not parts:
            continue
        url = a["href"].split("?")[0]
        title = parts[1] if len(parts) > 1 and len(parts[0]) < 4 else parts[0]
        out.append(Event(
            uid=f"mlh:{url}", source="MLH", title=title, url=url, text=text, scope="intl",
            online=("In-Person" not in text) and ("digital" in text.lower() or "online" in text.lower()),
            when=" ".join(p for p in parts if re.match(r"^[A-Z]{3} \d", p)),
        ))
    return out


WEB_SOURCES = {"Devpost": devpost, "Devpost (companies)": devpost_companies,
               "Starfield Labs": starfield, "Devfolio": devfolio, "Unstop": unstop, "MLH": mlh}


def all_web() -> list[Event]:
    events = []
    for name, fn in WEB_SOURCES.items():
        try:
            got = fn()
            log.info("%s: %d events", name, len(got))
            events += got
        except Exception as e:  # noqa: BLE001
            log.warning("%s failed: %s", name, e)
    return events


def unescape(s: str) -> str:
    return html.unescape(s)
