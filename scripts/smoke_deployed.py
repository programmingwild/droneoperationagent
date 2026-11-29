"""Post-deploy smoke check: health, DB endpoints, SSE chat, HITL decision.

Usage:
  APP_URL=https://your-service.onrender.com python scripts/smoke_deployed.py
"""
from __future__ import annotations

import json
import os
import sys

import requests

BASE = os.getenv("APP_URL", "https://drone-ops-agent-2c27.onrender.com").rstrip("/")
CODE = os.getenv("APPROVAL_CODE", "")


def get(path: str) -> dict | list:
    res = requests.get(f"{BASE}{path}", timeout=90)
    res.raise_for_status()
    return res.json()


def main() -> int:
    health = get("/health")
    assert health.get("status") == "ok", health
    print("health", health.get("status"), "docs", health.get("vector_store_docs"))

    logs = get("/logs?limit=5")
    assert all(k in logs for k in ("tickets", "runs", "flight_logs")), logs
    print("logs", len(logs["tickets"]), "tickets", len(logs["runs"]), "runs")

    approval_id = None
    with requests.post(
        f"{BASE}/chat",
        json={"query": "Can I fly the VX-6 for a battery inspection mission?"},
        stream=True,
        timeout=180,
    ) as res:
        res.raise_for_status()
        for line in res.iter_lines(decode_unicode=True):
            if not line or not line.startswith("data: "):
                continue
            event = json.loads(line[6:])
            if event.get("type") == "approval_required":
                approval_id = event.get("approval_id")
                break
            if event.get("type") in ("final", "error"):
                print("chat", event.get("type"))
                break
    assert approval_id, "authorization query did not open a HITL approval"
    print("approval", approval_id)

    headers = {"X-Operator-Code": CODE} if CODE else {}
    res = requests.post(f"{BASE}/approve", json={
        "approval_id": approval_id,
        "approved": False,
        "decided_by": "smoke-check",
        "reason": "automated post-deploy smoke check",
    }, headers=headers, timeout=180)
    res.raise_for_status()
    print("decision", res.json().get("decision"))
    print("SMOKE OK")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"SMOKE FAILED: {exc}", file=sys.stderr)
        sys.exit(1)
