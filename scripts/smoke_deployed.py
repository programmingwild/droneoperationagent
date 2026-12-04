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

    # Deterministic mission phrase + a couple of retries for LLM variability.
    query = os.getenv("SMOKE_QUERY", "Plan a battery mission for the VX-6 and check go no-go")
    approval_id = None
    for attempt in range(1, 4):
        with requests.post(f"{BASE}/chat", json={"query": query}, stream=True, timeout=180) as res:
            res.raise_for_status()
            for line in res.iter_lines(decode_unicode=True):
                if not line or not line.startswith("data: "):
                    continue
                event = json.loads(line[6:])
                if event.get("type") == "approval_required":
                    approval_id = event.get("approval_id")
                    break
                if event.get("type") == "error":
                    print("chat error", event.get("error"))
                    break
                if event.get("type") == "final":
                    final = event.get("answer") or ""
                    print("chat final", (final or "").replace("\n", " ")[:160])
                    break
        if approval_id:
            break
        print(f"no HITL approval on attempt {attempt}/3; retrying")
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
