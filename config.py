"""All settings live here. Secrets come from the .env file."""
import os
from pathlib import Path

ROOT = Path(__file__).parent


def _load_env(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_env(ROOT / ".env")

import re as _re

# Tolerate a token pasted with spaces, quotes, newlines or a "BOT_TOKEN=" prefix
_raw = os.environ.get("BOT_TOKEN", "")
# Telegram tokens are "<digits>:<35 chars>"; exact length also handles a token pasted twice
_m = _re.search(r"\d{6,12}:[A-Za-z0-9_-]{35}", _raw)
BOT_TOKEN = _m.group(0) if _m else _raw.strip()
# Optional: comma-separated chat ids that always get alerts (e.g. your team group).
# People can also just send /start to the bot to subscribe.
EXTRA_CHAT_IDS = [c.strip() for c in os.environ.get("CHAT_IDS", "").split(",") if c.strip()]

# private: seen items, subscribers. On Railway set STATE_DIR to the volume mount path (e.g. /data)
# so subscribers survive redeploys.
STATE_PATH = Path(os.environ.get("STATE_DIR") or ROOT / "state") / "state.json"
EVENTS_EXPORT = ROOT / "docs" / "events.json"    # public: feeds the Mini App (GitHub Pages)

# URL of the Mini App (GitHub Pages), e.g. https://yourname.github.io/hackathon-notifier/
WEBAPP_URL = os.environ.get("WEBAPP_URL", "").strip()

# ---- Big Tech / AI company hackathons (online, any track) ----
BIGTECH_COMPANIES = [
    "anthropic", "claude", "openai", "chatgpt", "google", "gemini", "deepmind", "gemma",
    "microsoft", "azure", "github copilot", "meta", "llama", "nvidia", "aws", "amazon",
    "mistral", "hugging face", "huggingface", "ibm", "watsonx", "apple", "cohere",
    "elevenlabs", "perplexity", "deepseek", "xai", "grok", "cloudflare",
    "databricks", "snowflake", "stripe", "twilio", "samsung", "intel", "qualcomm", "oracle",
]
# Extra Devpost searches so company hackathons are found even if they are not in the newest list
DEVPOST_COMPANY_QUERIES = ["anthropic", "claude", "openai", "gemini", "google", "microsoft",
                           "nvidia", "aws", "meta llama", "mistral", "hugging face"]

# How often to check (seconds). Telegram channels are the fastest Uzbek source.
TELEGRAM_POLL_SECONDS = int(os.environ.get("TELEGRAM_POLL_SECONDS", "90"))
WEB_POLL_SECONDS = int(os.environ.get("WEB_POLL_SECONDS", "600"))

# Public Telegram channels where Uzbek hackathons get announced.
# Read via https://t.me/s/<name> -- no Telegram login needed. Add more freely.
UZ_TELEGRAM_CHANNELS = [
    "aihackathon_uz",     # National AI Hackathon
    "ai_alliance_uz",     # AI Alliance Uzbekistan
    "itpark_uz",          # IT Park Uzbekistan
    "startupbaseuz",      # Startup base / IT Park startups
    "digitalgovuz",       # Ministry of Digital Technologies news
    "it_events_uz",       # IT events in Uzbekistan
    "mohirdev",           # MohirDev community
    "inha_uz",            # INHA University Tashkent
    "innovationuz",
    "imkoniyatlaruz",     # opportunities / grants channel
]

# For Uzbek hackathons: alert even if no track keyword matched (many are open-theme).
# Missing a local hackathon is worse than one extra message.
UZ_REQUIRE_TRACK = os.environ.get("UZ_REQUIRE_TRACK", "false").lower() == "true"

# For international online hackathons: only alert when a track matches (otherwise too noisy).
INTL_REQUIRE_TRACK = True

# If true, skip hackathons whose AI rules are not stated. Default: alert, but mark "check rules".
STRICT_AI = os.environ.get("STRICT_AI", "false").lower() == "true"

# Lowercase keyword stems in English / Russian / Uzbek (latin + cyrillic).
TRACKS = {
    "🚗 Transportation": [
        "transport", "mobility", "logistic", "traffic", "transit", "smart city", "smartcity",
        "railway", "aviation", "autonomous vehicle", "ev charging", "supply chain", "ride-shar",
        "транспорт", "логистик", "мобильност", "трафик", "дорожн", "логистика",
        "logistika", "avtomobil", "temir yo'l", "aviatsiya", "aviation", "авиац",
    ],
    "🎓 Education": [
        # note: plain "learning" is excluded on purpose -- it would match "machine learning"
        "education", "edtech", "ed-tech", "e-learning", "online learning", "learning platform",
        "school", "teacher", "classroom", "mooc",
        "student success", "tutor",
        "образован", "обучен", "edtech", "школ", "учител",
        "ta'lim", "talim", "o'quv", "maktab", "o'qituvchi", "ta’lim",
        "таълим", "ўқув",
    ],
    "💰 Finance & Economics": [
        "fintech", "finance", "financial", "banking", "bank", "banks", "payment", "economy",
        "economic", "insurtech", "insurance", "defi", "trading", "credit scor", "credit risk",
        "lending", "regtech", "tax", "taxes", "accounting",
        "финанс", "финтех", "банк", "платеж", "платёж", "эконом", "страхов", "налог",
        "moliya", "iqtisod", "to'lov", "soliq", "sug'urta", "fintex",
        "молия", "иқтисод", "тўлов",
    ],
}

HACKATHON_WORDS = [
    "hackathon", "hackaton", "hakaton", "xakaton", "хакатон", "ҳакатон", "ideathon",
    "datathon", "buildathon", "codefest", "game jam",
]

# Signals a post is a call to register (not a results/report post).
# Uzbek posts must contain one of these, so "hackathon started" / photo-report posts are skipped.
REGISTRATION_WORDS = [
    "registr", "register", "sign up", "signup", "apply", "application", "deadline", "open call",
    "регистрац", "заявк", "зарегистр", "участвовать", "подать",
    "ro'yxatdan", "royxatdan", "ariza", "qabul qilish", "ishtirok etish uchun", "ro'yxat",
    "рўйхатдан", "ариза",
]
RESULTS_WORDS = [
    "winners", "winner", "победител", "итоги", "g'olib", "golib", "results announced",
    "награжден", "taqdirlan", "yakunlandi", "завершил", "day two", "day three",
]

AI_BANNED_PATTERNS = [
    r"\bno\s+ai\b", r"ai[- ]generated (code|content|submissions?) (is|are) (not allowed|prohibited|banned)",
    r"(use|usage) of (ai|generative ai|llms?|chatgpt)[^.]{0,40}(not allowed|prohibited|forbidden|banned)",
    r"without (the use of )?(ai|chatgpt|copilot)", r"ai tools? (are|is) (not allowed|prohibited|banned)",
    r"запрещ\w* [^.]{0,30}(ии|ai|chatgpt|нейросет)", r"без (использования )?(ии|ai|нейросет)",
    r"(ии|нейросет\w*) [^.]{0,20}запрещ",
    r"sun'iy intellekt[^.]{0,40}(taqiqlan|mumkin emas)",
]
AI_POSITIVE_WORDS = [
    "ai", "a.i.", "artificial intelligence", "machine learning", "ml", "llm", "genai",
    "generative", "gpt", "ai agent", "agentic", "copilot", "ии", "искусственн", "нейросет",
    "sun'iy intellekt", "сунъий интеллект",
]

ONLINE_WORDS = ["online", "virtual", "remote", "digital", "онлайн", "onlayn", "anywhere"]
