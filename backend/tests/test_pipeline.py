def test_pipeline_health_and_manual_run(authed, monkeypatch):
    from app.services import pipeline, scheduler
    from tests.conftest import FakeSource

    monkeypatch.setattr(scheduler, "get_source", lambda: FakeSource())  # never touch the network in tests
    monkeypatch.setattr(pipeline, "get_source", lambda: FakeSource())  # the nine-stage run imports its own copy
    authed.post("/api/v1/stocks", json={"symbol": "TCS", "exchange": "NSE"})
    d = authed.get("/api/v1/pipeline").json()
    assert d["stages"] == ["Data", "Validation", "Rules", "Risk"] and d["grid"][0]["symbol"] == "TCS" and len(d["grid"][0]["row"]) == 4
    assert d["grid"][0]["row"][0] == "pass" and d["sources"][0]["name"] == "fake" and d["runs"] == [] and d["jobs"][0]["enabled"] is True
    assert authed.post("/api/v1/pipeline/run").status_code == 202  # background task runs inside TestClient
    d = authed.get("/api/v1/pipeline").json()
    assert d["runs"][0]["trigger"] == "manual" and d["runs"][0]["status"] == "ok" and d["running"] is False


def test_second_run_rejected_while_one_is_running(authed):
    from app.services.scheduler import begin_run
    begin_run("nightly")  # left in 'running'
    assert authed.post("/api/v1/pipeline/run").status_code == 409


def test_status_endpoint(authed):
    s = authed.get("/api/v1/pipeline/status").json()
    assert s["status"] == "none" and s["started_at"] is None and s["next"] is not None


def test_timestamps_carry_a_timezone(authed):
    # a bare timestamp is read by browsers as local time; ours are UTC and must say so
    h = authed.get("/api/v1/auth/history").json()
    assert h and h[0]["at"].endswith("+00:00")
    from app.services.scheduler import begin_run
    begin_run("manual")
    assert authed.get("/api/v1/pipeline/status").json()["started_at"].endswith("+00:00")


def test_rules_endpoint_reports_real_values(authed):
    d = authed.get("/api/v1/rules").json()
    by = {r["label"]: r["value"] for r in d["active"]}
    assert by["Risk per trade"] == "1%" and by["Max position size"] == "20%" and by["Stop distance"] == "2 × ATR"
    assert d["planned"] and all("note" in r for r in d["planned"])
