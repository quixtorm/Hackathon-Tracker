# Hackathon Notifier (Telegram bot)

Sends your team a Telegram message as soon as a new hackathon is announced, so you can register early.

## What it watches

| Section | Sources |
|---|---|
| 🇺🇿 **Uzbekistan** | Public Telegram channels: @aihackathon_uz, @ai_alliance_uz, @itpark_uz, @startupbaseuz, @digitalgovuz, @it_events_uz, @mohirdev, @inha_uz, @innovationuz, @imkoniyatlaruz |
| 🌍 **Online, your tracks** | Devpost, Devfolio, Unstop, MLH: only online hackathons that match a track |
| 🏢 **Big Tech & AI companies** | Online hackathons by or with Anthropic/Claude, OpenAI, Google/Gemini, Microsoft, AWS, NVIDIA, Meta/Llama, Mistral, Hugging Face and more (Devpost company search), plus Starfield Labs (formerly lablab.ai). Any track. |

**Filters**
- **Tracks:** Transportation, Education, Finance & Economics. Keywords are matched in English, Russian and Uzbek.
- **AI must be allowed:**
  - Hackathons whose text bans AI are dropped.
  - Hackathons that mention AI are marked ✅.
  - Hackathons that say nothing about AI are still sent, marked ❔ "check rules". Set `STRICT_AI=true` to drop those.
- **Uzbek posts must invite people to register** (ro'yxatdan / ariza / регистрация / register). This skips photo reports and news posts.

## Interface

- **Buttons in the chat:** send `/menu` (or `/start`) to get these buttons:
  - 🇺🇿 Uzbekistan
  - 🌍 Online
  - 🏢 Big Tech
  - 🚗 Transport · 🎓 Education · 💰 Finance

  Tap a button to see the list.
- **📱 Mini App:** a page with tabs and track filters. It opens from the **"Hackathons"** button next to the message box, or from "📱 Open the app". It's hosted for free on GitHub Pages (`docs/index.html`).

## Run it: option A, on GitHub (no server, recommended)

GitHub Actions runs `python bot.py --once` about every 5 minutes. Each run:
1. answers new commands,
2. checks all sources,
3. sends alerts,
4. updates `docs/events.json` for the Mini App.

Setup:
1. Create a **public** repository on github.com, for example `hackathon-notifier`. Public repositories get unlimited free Actions minutes; private ones get 2,000 min/month, which isn't enough for checks every 5 minutes.
2. Push this folder to it.
   `.env` and `state/` are in `.gitignore`, so your token and your subscribers' chat ids are never uploaded.
3. Add the token: **Settings → Secrets and variables → Actions → New repository secret**, name `BOT_TOKEN`.
   Optionally, add a second secret `CHAT_IDS` with your team group's chat id.
4. Turn on the Mini App:
   - **Settings → Pages → Deploy from branch → `main` / `docs`**.
   - Then add an Actions **variable** (not a secret) named `WEBAPP_URL`, set to `https://<your-username>.github.io/hackathon-notifier/`.
5. **Actions** tab → "Hackathon tracker" → **Run workflow** to start it once. After that it runs on its own.

Limits on GitHub:
- **Alert speed:** alerts arrive within about 5–15 minutes. GitHub's minimum interval is 5 min, and runs sometimes start late.
- **Chat button delay:** chat buttons answer on the next run (a few minutes). The **Mini App opens instantly**, so it's the main interface in this mode.
- **Don't run both:** don't run the bot on your PC and on GitHub at the same time, or alerts will be sent twice.
- **State:** state is kept in the Actions cache. If the cache is ever lost, the bot just re-learns the current list silently. Chat-button subscribers would need to send `/start` again, but `CHAT_IDS` is never lost.

## Run it: option B, on a PC or server (instant)

1. Install the dependencies:
   ```
   pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and paste your token. Optionally add `WEBAPP_URL`.
3. Run `python bot.py`, or double-click `run.bat`. It checks Telegram channels every 90 s and websites every 10 min, and buttons answer instantly.

## Commands
- `/start`: subscribe and show the menu
- `/menu`: show sections and tracks
- `/status`: what the bot watches
- `/stop`: unsubscribe

To test without Telegram, run `python bot.py --dry-run`. It prints what would match right now.

## Customize (`config.py`)
- `UZ_TELEGRAM_CHANNELS`: add any public channel username.
- `TRACKS`: track keywords.
- `BIGTECH_COMPANIES` / `DEVPOST_COMPANY_QUERIES`: which companies count as "Big Tech".
