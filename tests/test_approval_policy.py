from fastapi.testclient import TestClient

from backend.app import main
from backend.app.db import Approval, get_session


class DummyGraph:
    def update_state(self, config, values):
        return None

    def invoke(self, state, config):
        return {"final": {"answer": "decision recorded"}}


def _seed():
    with get_session() as s:
        s.merge(Approval(id="AP-POLICYTEST", thread_id="t-policy",
                         action="TAKEOFF_AUTHORIZATION", summary="test", decision="PENDING"))
        s.commit()


def _clean():
    with get_session() as s:
        s.query(Approval).filter(Approval.id == "AP-POLICYTEST").delete()
        s.commit()


def test_approve_requires_a_reason(monkeypatch):
    monkeypatch.setattr(main.settings, "approval_code", None)
    monkeypatch.setattr(main, "get_graph", lambda: DummyGraph())
    _seed()
    try:
        res = TestClient(main.app).post("/approve", json={
            "approval_id": "AP-POLICYTEST", "approved": False, "decided_by": "tester",
        })
        assert res.status_code == 422
        assert "reason" in res.json()["detail"]
    finally:
        _clean()


def test_approve_rejects_wrong_operator_code(monkeypatch):
    monkeypatch.setattr(main.settings, "approval_code", "s3cret")
    monkeypatch.setattr(main, "get_graph", lambda: DummyGraph())
    _seed()
    try:
        res = TestClient(main.app).post("/approve", json={
            "approval_id": "AP-POLICYTEST", "approved": False,
            "decided_by": "tester", "reason": "not safe",
        }, headers={"X-Operator-Code": "wrong"})
        assert res.status_code == 401
    finally:
        _clean()


def test_health_reports_approval_auth(monkeypatch):
    monkeypatch.setattr(main.settings, "approval_code", "s3cret")
    assert TestClient(main.app).get("/health").json()["approval_auth"] is True
