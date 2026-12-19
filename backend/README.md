# CandleCost backend

FastAPI + SQLAlchemy + SQLite (free, no install) + yfinance (free prices).

## Run
```
cd backend
py -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python scripts\make_env.py <username>      # asks for a password, stores only its hash
.venv\Scripts\alembic upgrade head                        # creates data/candlecast.db
.venv\Scripts\uvicorn app.main:app --host 0.0.0.0 --port 8000
```
API docs: http://localhost:8000/docs  ·  tests: `.venv\Scripts\python -m pytest`

## Endpoints
Health checks (no login, no `/api/v1` prefix): `GET /health/live`, `GET /health/ready`

Everything under `/api/v1` needs a Bearer token except login. Full list with try-it-out at `/docs`.
- `POST /auth/login`, `GET /auth/me`
- `GET/POST /stocks`, `GET/DELETE /stocks/{symbol}`, `POST /stocks/{symbol}/refresh`
- `GET /stocks/{symbol}/candles?range=1w|1m|3m|6m|1y|all` (candles + SMA/RSI/ATR/MACD)
- `/scanner`, `/planner`, `/journal`, `/limits`, `/pipeline`, `/paper`, `/brief`, `/longterm`, `/news/{symbol}`, `/backtest`, `/alerts`

## Running it all the time
See [docs/DEPLOY.md](../docs/DEPLOY.md): Docker, HTTPS on your phone with Tailscale, backups and restore.
