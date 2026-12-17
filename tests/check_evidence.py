"""Recompute the headline figures from the published process and request rows."""

import csv
import json
import math
import statistics
from pathlib import Path


evidence = Path(__file__).resolve().parents[1] / "evidence"


def verify_matched():
    with (evidence / "dailyfixedp.csv").open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    summary = json.loads((evidence / "dailyfixedp-sustain.json").read_text(encoding="utf-8"))
    pairs = {}
    for row in rows:
        block = row["label"].split("_")[1]
        assert row["arm"] not in pairs.setdefault(block, {})
        pairs[block][row["arm"]] = row
    arms = {"vendor", "release+split"}
    assert len(pairs) == 6 and all(pair.keys() == arms for pair in pairs.values())
    assert all(float(pair["release+split"]["decode"]) > float(pair["vendor"]["decode"])
               for pair in pairs.values())
    for arm in ("vendor", "release+split"):
        processes = [row for row in rows if row["arm"] == arm]
        generated = sum(int(row["generated"]) for row in processes)
        requests = sum(int(row["requests"]) for row in processes)
        decode_seconds = sum(int(row["generated"]) / float(row["decode"]) for row in processes)
        wall_seconds = sum(float(row["wall_s"]) for row in processes)
        values = {
            "n": requests,
            "generated": generated,
            "decode_seconds": decode_seconds,
            "wall_seconds": wall_seconds,
            "generated_per_decode_s": generated / decode_seconds,
            "generated_per_wall_s": generated / wall_seconds,
            "max_gap_ms": max(float(row["worst_gap"]) for row in processes),
        }
        for key, value in values.items():
            assert math.isclose(value, summary[arm]["all"][key], abs_tol=0.001), (arm, key, value)
        median = statistics.median(float(row["wall_s"]) for row in processes)
        print(f"{arm}: {requests} requests, {generated / decode_seconds:.2f} decode tokens/s, "
              f"{generated / wall_seconds:.2f} request tokens/s, "
              f"{wall_seconds:.2f} s total, {median:.2f} s median per process")


def verify_endurance():
    session = json.loads((evidence / "managed100.json").read_text(encoding="utf-8"))
    requests = session["requests_detail"]
    generated = sum(row["tokens"] for row in requests)
    assert len(requests) == session["complete"] == 100
    assert generated == session["generated"] == 151_376
    assert all(row["finish"] in ("stop", "tool_calls") for row in requests)
    assert session["same_process"] and session["usage_match"]
    print(f"Endurance: {len(requests)} requests, {generated:,} generated tokens, "
          f"{generated / session['seconds']:.2f} tokens/s across the session")


if __name__ == "__main__":
    verify_matched()
    verify_endurance()
