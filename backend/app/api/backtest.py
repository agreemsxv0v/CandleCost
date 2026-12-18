import threading

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import current_user
from app.db.session import SessionLocal
from app.services import backtest

router = APIRouter(prefix="/backtest", tags=["backtest"], dependencies=[Depends(current_user)])
_lock = threading.Lock()
_state = {"running": False, "error": None}


def _job():
    db = SessionLocal()
    try:
        backtest.run_and_save(db)
        _state["error"] = None
    except Exception as e:
        _state["error"] = str(e)[:200]
    finally:
        db.close(); _state["running"] = False


@router.get("/setups")
def setups_result():
    return {"running": _state["running"], "error": _state["error"], "result": backtest.load_result()}


@router.post("/setups/run", status_code=202)
def run():
    with _lock:
        if _state["running"]:
            raise HTTPException(409, "A back-test is already running.")
        _state["running"] = True
    threading.Thread(target=_job, daemon=True).start()
    return {"started": True}
