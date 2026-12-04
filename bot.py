"""Hackathon notifier bot.

python bot.py             always-on mode (PC / server): instant buttons, checks every 90 s / 10 min
python bot.py --once      one pass, then exit (GitHub Actions runs this every ~5 min)
python bot.py --dry-run   print what would be sent, touch nothing
"""
import html
import json
import logging
import sys
import threading
import time

import requests

import config
import sources
from filters import Event, judge

logging.basicConfig(stream=sys.stdout, level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("bot")
API = f"https://api.telegram.org/bot{config.BOT_TOKEN}"
lock = threading.RLock()

CATEGORIES = {
    "uz": "🇺🇿 Uzbekistan",
    "intl": "🌍 Online · your tracks",
    "bigtech": "🏢 Big Tech & AI companies",
}
TRACK_KEYS = {"tr": "🚗 Transportation", "ed": "🎓 Education", "fi": "💰 Finance & Economics"}


# ---------------- state (one JSON file) ----------------

def load_state() -> dict:
    try:
        s = json.loads(config.STATE_PATH.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        s = {}
    for k, v in {"seen": {}, "matches": [], "subscribers": [], "seeded": [], "offset": 0}.items():
        s.setdefault(k, v)
    return s


STATE = load_state()


def save_state() -> None:
    with lock:
        now = time.time()
        # forget old items so the file stays small
        STATE["seen"] = {k: t for k, t in STATE["seen"].items() if now - t < 180 * 86400}
        STATE["matches"] = [m for m in STATE["matches"] if now - m["found"] < 120 * 86400][-400:]
        config.STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
        tmp = config.STATE_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(STATE, ensure_ascii=False, indent=0), encoding="utf-8")
        tmp.replace(config.STATE_PATH)
        export_events()


def export_events() -> None:
    """Public list for the Mini App. Contains only hackathon info, no chat ids."""
    data = {"updated": int(time.time()), "events": STATE["matches"]}
    config.EVENTS_EXPORT.parent.mkdir(parents=True, exist_ok=True)
    new = json.dumps(data, ensure_ascii=False, indent=1)
    old = config.EVENTS_EXPORT.read_text(encoding="utf-8") if config.EVENTS_EXPORT.exists() else ""
    # don't rewrite (and git-commit) the file when only the timestamp would change
    if old and json.loads(old).get("events") == data["events"]:
        return
    config.EVENTS_EXPORT.write_text(new, encoding="utf-8")


def subscribers() -> list[str]:
    return sorted(set(STATE["subscribers"]) | set(config.EXTRA_CHAT_IDS))


# ---------------- telegram bot api ----------------

def tg(method: str, **params):
    try:
        r = requests.post(f"{API}/{method}", json=params, timeout=30)
        data = r.json()
        if not data.get("ok"):
            log.warning("%s failed: %s", method, str(data)[:200])
            if data.get("error_code") == 403 and "chat_id" in params:  # user blocked the bot
                with lock:
                    cid = str(params["chat_id"])
                    if cid in STATE["subscribers"]:
                        STATE["subscribers"].remove(cid)
        return data
    except requests.RequestException as e:
        log.warning("%s failed: %s", method, e)
        return {}


def send(chat_id, text: str, keyboard=None) -> None:
    p = {"chat_id": chat_id, "text": text[:4000], "parse_mode": "HTML",
         "link_preview_options": {"is_disabled": True}}
    if keyboard:
        p["reply_markup"] = {"inline_keyboard": keyboard}
    tg("sendMessage", **p)


def broadcast(text: str) -> None:
    for cid in subscribers():
        send(cid, text, keyboard=[[{"text": "📋 Menu", "callback_data": "menu"}]])


# ---------------- formatting ----------------

AI_LABEL = {"allowed": "✅ AI-friendly", "unclear": "❔ AI rules not stated — check"}
e = html.escape


def to_record(ev: Event, v) -> dict:
    snippet = ev.text[:500] + ("…" if len(ev.text) > 500 else "") if ev.scope == "uz" else ""
    return {"uid": ev.uid, "category": v.category, "title": ev.title.strip(), "url": ev.url,
            "tracks": v.tracks, "ai": v.ai, "source": ev.source,
            "when": f"posted {ev.when[:10]}" if ev.uid.startswith("tg:") and ev.when else ev.when,
            "company": v.company, "prize": ev.extra.get("prize", ""), "snippet": snippet,
            "links": ev.extra.get("links", []), "found": int(time.time())}


def format_alert(m: dict) -> str:
    lines = [f"🚨 <b>New hackathon</b> · {CATEGORIES[m['category']]}", "", f"<b>{e(m['title'])}</b>"]
    if m.get("company") and m["company"] != "AI partners":
        lines.append(f"🏢 {e(m['company'])}")
    if m["tracks"]:
        lines.append("Tracks: " + ", ".join(m["tracks"]))
    elif m["category"] == "uz":
        lines.append("Tracks: open / not stated")
    lines.append(AI_LABEL.get(m["ai"], m["ai"]))
    if m["when"]:
        lines.append(f"🗓 {e(m['when'])}")
    if m.get("prize") and m["prize"] not in ("$0", "0"):
        lines.append(f"🏆 {e(m['prize'])}")
    if m.get("snippet"):
        lines += ["", e(m["snippet"])]
    for link in m.get("links", []):
        lines.append(f"🔗 {e(link)}")
    lines += ["", f"👉 <a href=\"{e(m['url'])}\">Open</a> · via {e(m['source'])}"]
    return "\n".join(lines)


def format_line(i: int, m: dict) -> str:
    bits = [f"{i}. <a href=\"{e(m['url'])}\"><b>{e(m['title'][:90])}</b></a>"]
    meta = []
    if m.get("company") and m["company"] != "AI partners":
        meta.append("🏢 " + e(m["company"]))
    if m["when"]:
        meta.append("🗓 " + e(m["when"]))
    meta.append("✅ AI" if m["ai"] == "allowed" else "❔ AI")
    bits.append("   " + " · ".join(meta))
    return "\n".join(bits)


# ---------------- scanning ----------------

def _too_old(stamp: str, days: int) -> bool:
    try:
        t = time.mktime(time.strptime(stamp[:10], "%Y-%m-%d"))
    except ValueError:
        return False
    return time.time() - t > days * 86400


def process(events: list[Event], notify: bool = True) -> list[str]:
    """Dedupe + filter + alert. The first time a source is seen its items are only remembered
    (no flood of old posts); they still show up in the menu."""
    sent = []
    with lock:
        seeded = set(STATE["seeded"])
    for ev in events:
        src = ev.uid.split("/")[0] if ev.uid.startswith("tg:") else ev.uid.split(":")[0]
        with lock:
            if ev.uid in STATE["seen"]:
                continue
            STATE["seen"][ev.uid] = time.time()
        v = judge(ev)
        if not v.ok:
            continue
        first_time = src not in seeded
        if first_time and src == "starfield":
            continue  # that page also lists past events; only new ones after the first run count
        if ev.uid.startswith("tg:") and _too_old(ev.when, days=45):
            continue  # old channel post found on the first scan
        rec = to_record(ev, v)
        with lock:
            STATE["matches"].append(rec)
        if notify and not first_time:
            broadcast(format_alert(rec))
            sent.append(ev.uid)
            log.info("ALERT %s %s", ev.uid, ev.title)
    with lock:
        for ev in events:
            src = ev.uid.split("/")[0] if ev.uid.startswith("tg:") else ev.uid.split(":")[0]
            if src not in STATE["seeded"]:
                STATE["seeded"].append(src)
    save_state()
    return sent


# ---------------- menu / interface ----------------

def main_menu(is_private: bool) -> list:
    def count(pred):
        return sum(1 for m in STATE["matches"] if pred(m))
    kb = [
        [{"text": f"🇺🇿 Uzbekistan ({count(lambda m: m['category'] == 'uz')})", "callback_data": "cat:uz"}],
        [{"text": f"🌍 Online · your tracks ({count(lambda m: m['category'] == 'intl')})", "callback_data": "cat:intl"}],
        [{"text": f"🏢 Big Tech & AI companies ({count(lambda m: m['category'] == 'bigtech')})", "callback_data": "cat:bigtech"}],
        [{"text": "🚗 Transport", "callback_data": "trk:tr"},
         {"text": "🎓 Education", "callback_data": "trk:ed"},
         {"text": "💰 Finance", "callback_data": "trk:fi"}],
    ]
    if config.WEBAPP_URL:
        btn = {"web_app": {"url": config.WEBAPP_URL}} if is_private else {"url": config.WEBAPP_URL}
        kb.append([{"text": "📱 Open the app", **btn}])
    return kb


def list_view(key: str) -> tuple[str, list]:
    kind, val = key.split(":", 1)
    if kind == "cat":
        items = [m for m in STATE["matches"] if m["category"] == val]
        title = CATEGORIES[val]
    else:
        track = TRACK_KEYS[val]
        items = [m for m in STATE["matches"] if track in m["tracks"]]
        title = track
    items = sorted(items, key=lambda m: m["found"], reverse=True)[:12]
    if not items:
        body = "Nothing here yet — I'll message you as soon as something appears."
    else:
        body = "\n\n".join(format_line(i + 1, m) for i, m in enumerate(items))
    return f"<b>{title}</b>\n\n{body}", [[{"text": "⬅️ Back", "callback_data": "menu"}]]


HELP = (
    "👋 I message you as soon as a new hackathon appears.\n\n"
    "🇺🇿 Uzbekistan — Telegram channels\n"
    "🌍 Online — Devpost, Devfolio, Unstop, MLH (Transport / Education / Finance)\n"
    "🏢 Big Tech — Anthropic, OpenAI, Google, AWS, NVIDIA… + Starfield Labs (lablab.ai)\n"
    "Only hackathons where AI use is allowed.\n\n"
    "Tap a section below 👇   /stop — unsubscribe"
)


def handle_message(msg: dict) -> None:
    chat = msg["chat"]
    cid = str(chat["id"])
    private = chat.get("type") == "private"
    text = (msg.get("text") or "").strip().split("@")[0].lower()
    if text.startswith("/start"):
        with lock:
            if cid not in STATE["subscribers"]:
                STATE["subscribers"].append(cid)
        send(cid, "✅ Subscribed!\n\n" + HELP, main_menu(private))
    elif text.startswith("/stop"):
        with lock:
            if cid in STATE["subscribers"]:
                STATE["subscribers"].remove(cid)
        send(cid, "Unsubscribed. Send /start to come back.")
    elif text.startswith(("/menu", "/recent", "/help")):
        send(cid, HELP, main_menu(private))
    elif text.startswith("/status"):
        send(cid, f"Channels: {e(', '.join('@' + c for c in config.UZ_TELEGRAM_CHANNELS))}\n"
                  f"Web: {', '.join(sources.WEB_SOURCES)}\n"
                  f"Checked {len(STATE['seen'])} items · {len(STATE['matches'])} matches · "
                  f"{len(subscribers())} subscribers")


def handle_callback(cq: dict) -> None:
    data = cq.get("data", "")
    msg = cq.get("message") or {}
    chat = msg.get("chat", {})
    private = chat.get("type") == "private"
    if data == "menu":
        text, kb = HELP, main_menu(private)
    elif data.startswith(("cat:", "trk:")):
        text, kb = list_view(data)
    else:
        text, kb = None, None
    if text and msg:
        r = tg("editMessageText", chat_id=chat["id"], message_id=msg["message_id"], text=text,
               parse_mode="HTML", link_preview_options={"is_disabled": True},
               reply_markup={"inline_keyboard": kb})
        if not r.get("ok") and "not modified" not in str(r):
            send(chat["id"], text, kb)
    tg("answerCallbackQuery", callback_query_id=cq["id"])


def handle_update(u: dict) -> None:
    try:
        if "message" in u:
            handle_message(u["message"])
        elif "callback_query" in u:
            handle_callback(u["callback_query"])
    except Exception:  # noqa: BLE001
        log.exception("update failed")


def poll_updates(timeout: int) -> None:
    r = requests.get(f"{API}/getUpdates", timeout=timeout + 15, params={
        "timeout": timeout, "offset": STATE["offset"],
        "allowed_updates": json.dumps(["message", "callback_query"])})
    for u in r.json().get("result", []):
        with lock:
            STATE["offset"] = u["update_id"] + 1
        handle_update(u)


def setup_menu_button() -> None:
    if config.WEBAPP_URL:
        tg("setChatMenuButton", menu_button={"type": "web_app", "text": "Hackathons",
                                             "web_app": {"url": config.WEBAPP_URL}})
    tg("setMyCommands", commands=[
        {"command": "menu", "description": "Sections & tracks"},
        {"command": "start", "description": "Subscribe to alerts"},
        {"command": "status", "description": "What I'm watching"},
        {"command": "stop", "description": "Unsubscribe"},
    ])


# ---------------- modes ----------------

def run_forever() -> None:
    setup_menu_button()
    stop = threading.Event()

    def loop(name, fetch, every):
        while not stop.is_set():
            try:
                process(fetch())
            except Exception:  # noqa: BLE001
                log.exception("%s loop error", name)
            stop.wait(every)

    def updates():
        while not stop.is_set():
            try:
                poll_updates(50)
                save_state()
            except Exception as ex:  # noqa: BLE001
                log.warning("getUpdates: %s", ex)
                time.sleep(5)

    for target, args in ((updates, ()),
                         (loop, ("telegram", sources.all_telegram, config.TELEGRAM_POLL_SECONDS)),
                         (loop, ("web", sources.all_web, config.WEB_POLL_SECONDS))):
        threading.Thread(target=target, args=args, daemon=True).start()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        stop.set()


def run_once() -> None:
    """For GitHub Actions: answer pending commands, scan everything, alert, save, exit."""
    setup_menu_button()
    poll_updates(0)
    process(sources.all_telegram() + sources.all_web())
    poll_updates(0)  # answer anything that arrived during the scan
    save_state()


def dry_run() -> None:
    events = sources.all_telegram() + sources.all_web()
    hits = 0
    for ev in events:
        v = judge(ev)
        if v.ok:
            hits += 1
            print("\n" + "=" * 60 + "\n" + format_alert(to_record(ev, v)))
    print(f"\nFetched {len(events)} items, {hits} match.")


def main() -> None:
    if "--dry-run" in sys.argv:
        return dry_run()
    if not config.BOT_TOKEN:
        sys.exit("BOT_TOKEN missing. Put it in .env (local) or in GitHub repo secrets.")
    me = requests.get(f"{API}/getMe", timeout=20).json()
    if not me.get("ok"):
        # never print the token itself, only its shape
        sys.exit(f"Telegram rejected BOT_TOKEN ({me.get('description')}). It is {len(config.BOT_TOKEN)} "
                 "characters long; a real token looks like 1234567890:AAx... (about 46 chars). "
                 "Re-create the BOT_TOKEN secret and paste only the token.")
    log.info("Running as @%s", me["result"]["username"])
    run_once() if "--once" in sys.argv else run_forever()


if __name__ == "__main__":
    main()
