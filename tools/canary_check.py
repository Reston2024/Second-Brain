#!/usr/bin/env python3
"""Compare canary against control using the frozen canary policy. Fails closed.

Exit 0 = healthy (G6 may be requested)
Exit 2 = HOLD   (missing signal, too few requests, or window not yet elapsed)
Exit 3 = BREACH (stop and recover)

Usage: canary_check.py --policy project/canary-policy.yaml --telemetry telemetry.json

telemetry.json shape (produced by your monitoring export step):
  {"elapsed_minutes": 35,
   "canary":  {"requests": 900, "error_rate": 0.004, "p95_latency_ms": 210},
   "control": {"requests": 9000, "error_rate": 0.003, "p95_latency_ms": 200}}
"""
from __future__ import annotations

import argparse
import json
import sys

import yaml

HEALTHY, HOLD, BREACH = 0, 2, 3


def evaluate(policy: dict, tel: dict) -> tuple[int, list[str]]:
    notes: list[str] = []
    canary, control = tel.get("canary") or {}, tel.get("control") or {}
    if tel.get("elapsed_minutes") is None or tel["elapsed_minutes"] < policy["window_minutes"]:
        return HOLD, [f"window not complete (need {policy['window_minutes']} min)"]
    if (canary.get("requests") or 0) < policy["min_requests"]:
        return HOLD, [f"too few canary requests (need {policy['min_requests']})"]
    breach = False
    for m in policy["metrics"]:
        name = m["name"]
        c = canary.get(name)
        needs_control = "max_delta_vs_control" in m or "max_ratio_vs_control" in m
        base = control.get(name)
        if c is None or (needs_control and base is None):
            return HOLD, [f"missing telemetry for {name}"]
        if "max_value" in m and c > m["max_value"]:
            breach = True
            notes.append(f"{name} {c} exceeds max {m['max_value']}")
        if "max_delta_vs_control" in m and c - base > m["max_delta_vs_control"]:
            breach = True
            notes.append(f"{name} delta {c - base:.6g} exceeds {m['max_delta_vs_control']}")
        if "max_ratio_vs_control" in m and base > 0 and c / base > m["max_ratio_vs_control"]:
            breach = True
            notes.append(f"{name} ratio {c / base:.4g} exceeds {m['max_ratio_vs_control']}")
    return (BREACH, notes) if breach else (HEALTHY, ["all metrics within limits"])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--policy", required=True)
    ap.add_argument("--telemetry", required=True)
    args = ap.parse_args(argv)
    with open(args.policy, encoding="utf-8") as fh:
        policy = yaml.safe_load(fh)
    try:
        with open(args.telemetry, encoding="utf-8") as fh:
            tel = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"HOLD: telemetry unreadable ({exc})")
        return HOLD
    code, notes = evaluate(policy, tel)
    label = {HEALTHY: "HEALTHY", HOLD: "HOLD", BREACH: "BREACH"}[code]
    print(f"{label}: " + "; ".join(notes))
    return code


if __name__ == "__main__":
    sys.exit(main())
