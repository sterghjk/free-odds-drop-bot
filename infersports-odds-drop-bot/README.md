# InferSports Odds Drop Monitor

GitHub Actions runs this monitor every five minutes (subject to GitHub's scheduling delays). It checks football and basketball fixtures, fetches current decimal odds from InferSports, compares each quote with the previous observation, and sends a Telegram message after a drop of at least 10%.

## Required GitHub Actions secrets

- `INFERSPORTS_API_KEY` — InferSports API key
- `TELEGRAM_BOT_TOKEN` — BotFather token
- `TELEGRAM_CHAT_ID` — Telegram chat ID

Add them under **Settings → Secrets and variables → Actions**.

## Important limits

- This is polling, not a continuous live stream. A move can happen between checks and be missed.
- InferSports Free has selected Asian bookmakers, not every bookmaker. Pinnacle is not part of the standard Free tier.
- The script checks at most 13 events per run to limit API usage. It prioritizes live events and then scheduled fixtures. At a five-minute schedule this is designed to stay near the published 5,000-request daily quota, but actual usage depends on fixture counts and successful calls.
- It only alerts for bookmakers and markets actually returned by the API. It does not scrape bookmaker websites.
- First successful check stores a baseline; an alert can only occur after a later check shows a decrease.
- The SQLite history is restored through GitHub Actions cache. Cache is best-effort storage, not a permanent database.

## Setup

Upload `monitor.py` to the repository root, and upload `.github/workflows/monitor.yml` preserving the folder structure. Add the three secrets above. Open **Actions → Odds Drop Monitor → Run workflow** to test.
