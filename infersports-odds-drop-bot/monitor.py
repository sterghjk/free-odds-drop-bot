import json, os, sqlite3, urllib.request, urllib.parse
from datetime import datetime, timezone

BASE = "https://api.infersports.dev"
API_KEY = os.environ["INFERSPORTS_API_KEY"]
BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
THRESHOLD = float(os.environ.get("DROP_THRESHOLD", "10"))
MAX_EVENTS = int(os.environ.get("MAX_EVENTS_PER_RUN", "13"))
DB = "odds_history.sqlite3"

def api_get(path, params=None):
    url = BASE + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={
        "Authorization": f"Bearer {API_KEY}",
        "Accept": "application/json",
    })
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())

def send_telegram(message):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    body = json.dumps({"chat_id": CHAT_ID, "text": message}).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        r.read()

def event_list(data):
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        if isinstance(data.get("data"), list):
            return data["data"]
        if isinstance(data.get("matches"), list):
            return data["matches"]
    return []

def main():
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    # One live list plus today's scheduled football and basketball fixtures.
    live = event_list(api_get("/v1/events/live"))
    scheduled = []
    for sport in ("football", "basketball"):
        payload = api_get("/v1/events", {
            "date": today, "sport": sport, "status": "scheduled", "limit": 200
        })
        scheduled.extend(event_list(payload))

    # Prefer live fixtures, then scheduled fixtures; cap requests to stay within free quota.
    seen, events = set(), []
    for ev in live + scheduled:
        eid = ev.get("event_id") or ev.get("id")
        sport = (ev.get("sport") or "").lower()
        if eid and sport in ("football", "basketball") and eid not in seen:
            seen.add(eid)
            events.append(ev)
    events = events[:MAX_EVENTS]

    conn = sqlite3.connect(DB)
    conn.execute("""CREATE TABLE IF NOT EXISTS history (
        k TEXT PRIMARY KEY, odds REAL NOT NULL
    )""")
    alerts = []
    quotes_seen = 0

    for ev in events:
        event_id = ev.get("event_id") or ev.get("id")
        home = ev.get("home_team") or ev.get("home") or "Home"
        away = ev.get("away_team") or ev.get("away") or "Away"
        sport = (ev.get("sport") or "").lower()
        status = (ev.get("status") or ("live" if ev in live else "scheduled")).lower()
        try:
            block = api_get(f"/v1/events/{urllib.parse.quote(str(event_id), safe='')}/odds",
                            {"format": "decimal"})
        except Exception as exc:
            print(f"Could not get odds for {event_id}: {exc}")
            continue

        for q in block.get("odds", []):
            bookmaker = str(q.get("bookmaker", "unknown")).lower()
            market = q.get("market_type", "unknown")
            period = q.get("period", "full_time")
            line = q.get("line")
            prices = q.get("prices") or {}
            for selection, raw_price in prices.items():
                try:
                    price = float(raw_price)
                except (TypeError, ValueError):
                    continue
                if price <= 1:
                    continue
                key = "|".join(map(str, [
                    event_id, bookmaker, market, period, line, selection
                ]))
                old = conn.execute("SELECT odds FROM history WHERE k=?", (key,)).fetchone()
                if old:
                    previous = float(old[0])
                    drop = (previous - price) / previous * 100
                    if drop >= THRESHOLD:
                        alerts.append(
                            f"📉 ODDS DROP: {drop:.1f}%\n"
                            f"{sport.title()} | {home} vs {away} ({status})\n"
                            f"{bookmaker} | {market} / {period}\n"
                            f"{selection} | {previous:.2f} → {price:.2f}"
                        )
                conn.execute(
                    "INSERT INTO history(k, odds) VALUES(?,?) "
                    "ON CONFLICT(k) DO UPDATE SET odds=excluded.odds",
                    (key, price)
                )
                quotes_seen += 1

    conn.commit()
    conn.close()
    for msg in alerts:
        send_telegram(msg)
    print(f"Events checked: {len(events)}; quotes checked: {quotes_seen}; alerts sent: {len(alerts)}.")
    print("Note: event selection is capped to protect the free API request quota.")

if __name__ == "__main__":
    main()
