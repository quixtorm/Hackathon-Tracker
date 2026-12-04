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
- **📱 Mini App (optional):** a page with tabs and track filters (`docs/index.html`). To use it, host it on GitHub Pages and set `WEBAPP_URL`.

## Run it: on Railway (always on, recommended)

Railway runs `python bot.py` non-stop (settings in `railway.json`). Buttons answer instantly, Telegram channels are checked every 90 s, websites every 10 min.

1. Go to railway.com and sign in with GitHub. Pick the **Hobby** plan.
2. Click **New Project → Deploy from GitHub repo** and choose this repository.
3. Open the service, go to the **Variables** tab and add:
   - `BOT_TOKEN`: the Telegram bot token from @BotFather
   - `STATE_DIR` = `/data`
   - optionally `CHAT_IDS`: your Telegram id or a group id that should always get alerts
4. Right-click the service → **Attach volume**, mount path `/data`. The bot keeps its memory and subscribers there, so redeploys don't reset them.
5. Railway deploys on its own. In **Deployments → View logs** you should see `Running as @just_tracker_bot`.
6. Send `/start` to the bot.

Every push to GitHub redeploys the bot automatically.

**Run only one copy of the bot at a time** (not Railway and your PC together), or alerts will arrive twice.

## Run it: on your PC

1. Install the dependencies:
   ```
   pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and paste your token.
3. Run `python bot.py`, or double-click `run.bat`.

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
