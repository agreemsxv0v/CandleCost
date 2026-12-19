import asyncio
from contextlib import asynccontextmanager
from datetime import time
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api import auth, backtest, brief, discover, journal, longterm, market, news, paper, pipeline, planner, rules, scanner, stocks
from app.config import get_settings
from app.db.session import get_db
from app.services.scheduler import run_forever, watchdog_forever


@asynccontextmanager
async def lifespan(_: FastAPI):
    cfg = get_settings()
    task = watchdog = None
    if cfg.nightly_update_enabled:
        task = asyncio.create_task(run_forever(time.fromisoformat(cfg.nightly_update_time)))
        watchdog = asyncio.create_task(watchdog_forever())
    yield
    if task:
        task.cancel()
    if watchdog:
        watchdog.cancel()

app = FastAPI(title="CandleCost API", version="0.1.0", lifespan=lifespan)
_cfg = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in _cfg.cors_origins.split(",") if o.strip()],
    allow_origin_regex=_cfg.cors_origin_regex,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def security_headers(request, call_next):
    resp = await call_next(request)
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "no-referrer")
    resp.headers.setdefault("Cache-Control", "no-store")  # prices and journal must not sit in a shared cache
    return resp


app.include_router(auth.router, prefix="/api/v1")
app.include_router(stocks.router, prefix="/api/v1")
app.include_router(scanner.router, prefix="/api/v1")
app.include_router(planner.router, prefix="/api/v1")
app.include_router(journal.router, prefix="/api/v1")
app.include_router(pipeline.router, prefix="/api/v1")
app.include_router(rules.router, prefix="/api/v1")
app.include_router(market.router, prefix="/api/v1")
app.include_router(backtest.router, prefix="/api/v1")
app.include_router(paper.router, prefix="/api/v1")
app.include_router(brief.router, prefix="/api/v1")
app.include_router(news.router, prefix="/api/v1")
app.include_router(longterm.router, prefix="/api/v1")
app.include_router(discover.router, prefix="/api/v1")


@app.get("/health/live", tags=["health"])
def live():
    return {"status": "ok"}


@app.get("/health/ready", tags=["health"])
def ready(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ready", "database": "ok"}


def _serve_site() -> None:
    """When STATIC_DIR points at the built website, serve it from here, so the app is one address on one port."""
    root = Path(_cfg.static_dir).resolve() if _cfg.static_dir else None
    if not root or not (root / "index.html").is_file():
        return

    @app.get("/{path:path}", include_in_schema=False)
    def site(path: str):
        if path.startswith(("api/", "health/")) or path in ("api", "docs", "openapi.json"):
            raise HTTPException(404)
        f = (root / path).resolve()
        if path and f.is_file() and root in f.parents:     # a real file inside the site folder (never outside it)
            return FileResponse(f, headers={"Cache-Control": "public, max-age=31536000, immutable"} if path.startswith("assets/") else {})
        if path.startswith("assets/") or Path(path).suffix:  # a missing script/image is a 404, not the app page
            raise HTTPException(404)
        return FileResponse(root / "index.html")           # any other address: the app's own router decides


_serve_site()
