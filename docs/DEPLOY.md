# Running CandleCost all the time

Goal: the app runs by itself, updates prices every weekday evening, and opens on your phone over HTTPS from anywhere, without being on the public internet.

You need: a computer (or free cloud VM) that stays on, [Docker](https://docs.docker.com/get-docker/), and a free [Tailscale](https://tailscale.com) account. Everything here is free.

## 1. Settings file
Create `backend/.env` (see `backend/.env.example`; `python scripts/make_env.py <username>` writes the password hash for you).
It must contain `SECRET_KEY`, `ADMIN_USERNAME`, `ADMIN_PASSWORD_HASH`, `DATA_ENCRYPTION_KEY`, and optionally `UPSTOX_ANALYTICS_TOKEN`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`.
The file is read by Docker at start; it is never copied into the image.
**Copy `DATA_ENCRYPTION_KEY` somewhere offline now** (password manager, paper). Without it your backups cannot be opened.

## 2. Start it
```
docker compose up -d --build
docker compose logs -f candlecost       # Ctrl+C to stop watching
```
The first start creates the database. To keep your existing data, copy it in once, before the first start:
```
docker compose create
docker cp backend/data/candlecast.db candlecost-candlecost-1:/app/data/candlecast.db
docker compose up -d
```
The app is now at http://localhost:8000 on that machine only (the port is bound to 127.0.0.1 on purpose).
`restart: unless-stopped` brings it back after a reboot. If the machine was off or asleep at 16:30 IST, the app notices on start and runs the missed update.

## 3. HTTPS on your phone with Tailscale
1. Install Tailscale on the host and on your phone, sign in to the same account.
2. In the Tailscale admin page: DNS → turn on **MagicDNS** and **HTTPS certificates**.
3. On the host: `tailscale serve --bg 8000`
4. Open the `https://<machine>.<tailnet>.ts.net` address it prints, on the phone. Add it to your home screen.

Only devices signed in to your Tailscale account can reach it. Do **not** use `tailscale funnel` (that would put it on the public internet).

## 4. Backups
After every nightly update the app writes an encrypted backup, then **restores it into a temporary file and checks it** (SQLite integrity check plus row counts). A failed check raises a red alert in the Daily brief and on Telegram.

To keep a copy off the machine, mount a folder that syncs somewhere else (a cloud-drive folder, Syncthing, a USB drive) and point the app at it:
```
# docker-compose.yml, under volumes:
- /path/to/synced/folder:/offsite
# backend/.env
BACKUP_COPY_DIR=/offsite
```
The copy is encrypted with your key, so the sync service cannot read it. The newest 14 are kept in both places.

**Practise a restore once** (do this now, not on the day you need it):
```
docker compose exec candlecost python scripts/verify_backup.py              # newest backup, prints ok/rows
docker compose exec candlecost python scripts/restore_backup.py data/backups/<file>.db.enc /tmp/restored.db
```
To roll back for real: `docker compose stop`, copy the restored file over `/app/data/candlecast.db` inside the volume, `docker compose start`.
To move to a new machine: install Docker, restore `backend/.env` (with the same key), copy a backup `.db.enc` into the volume, decrypt it with `restore_backup.py`, place it as `candlecast.db`.

## 5. Updating
```
git pull
docker compose up -d --build
```
Database changes are applied automatically on start. Take a backup first if you like: the app makes one after each nightly update.

## 6. Checks
- `docker compose ps` shows `healthy`.
- Pipeline health shows the 9 stages of the last run, all green or skipped. If prices fall 2 or more trading days behind, you get a Telegram alert (checked every hour) and buy ideas are hidden until it is fixed.
- The Daily brief says "Last update OK" and prices are from the last trading day.
- Settings → "Telegram alerts" says on. Use "Send test alert" on the Daily brief.
- Back up your encryption key offline, and test one restore.

## Limits to know
- One user, one machine, SQLite. That is fine for personal use, not for sharing with others.
- If the host is off for days, prices catch up from the data source on the next start (it fetches history), but alerts for those days are not sent.
- Docker was not available on the build machine, so the image files were written carefully but not built there. If `docker compose build` fails, send the error message.
