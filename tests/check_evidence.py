"""Recompute the headline figures from the published process and request rows."""

import csv
import json
import math
import statistics
from collections import defaultdict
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


def verify_request_rates():
    with (evidence / "request-rates.csv").open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    for row in rows:
        row["generated"] = int(row["generated"])
        row["decode_ms"] = int(row["decode_ms"])
        row["wall_ms"] = float(row["wall_ms"])

    processes = defaultdict(list)
    for row in rows:
        processes[row["process"]].append(row)
    suites = "dailyfixedp daily finish steadyfull matrixp exactp normalp screen storage".split()
    expected_processes = set()
    for suite in suites:
        summary = json.loads((evidence / f"{suite}.json").read_text(encoding="utf-8"))
        for process in summary["processes"]:
            label = process["label"]
            group = processes[label]
            assert len(group) == process["requests"], label
            assert all(row["suite"] == suite and row["arm"] == process["arm"] for row in group), label
            generated = sum(row["generated"] for row in group)
            assert generated == process["generated"], label
            assert math.isclose(sum(row["wall_ms"] for row in group) / 1000, process["wall_s"]), label
            assert math.isclose(1000 * generated / sum(row["decode_ms"] for row in group),
                                process["decode"]), label
            expected_processes.add(label)
    assert set(processes) == expected_processes | {"managed100"}
    assert len(expected_processes) == 87 and len(rows) == 546
    endurance = processes["managed100"]
    session = json.loads((evidence / "managed100.json").read_text(encoding="utf-8"))
    assert len(endurance) == len(session["requests_detail"]) == 100
    for row, original in zip(endurance, session["requests_detail"]):
        assert (row["case"], row["finish"], row["generated"], row["wall_ms"]) == (
            original["case"], original["finish"], original["tokens"], original["wall_ms"])

    def peak(label, group, denominator, expected):
        def rate(row):
            return 1000 * row["generated"] / row[denominator]

        row = max(group, key=rate)
        assert round(rate(row), 2) == expected, label
        print(f"{label}: {rate(row):.2f} tokens/s, {row['process']} request {row['request']}, "
              f"{row['generated']} generated tokens, finish={row['finish']}")
        return row

    split = [r for r in rows if r["arm"] == "release+split"]
    vendor = [r for r in rows if r["arm"] == "vendor"]
    completed_split = [r for r in split if r["finish"] == "stop"]
    assert peak("Highest recorded decode", rows, "decode_ms", 234.26)["finish"] == "length"
    assert peak("Released split-reader decode", split, "decode_ms", 232.49)["finish"] == "length"
    peak("Completed split-reader decode", completed_split, "decode_ms", 221.18)
    peak("Completed split-reader request throughput", completed_split, "wall_ms", 216.06)
    assert peak("Vendor decode", vendor, "decode_ms", 227.47)["finish"] == "length"
    peak("Completed vendor request throughput",
         [r for r in vendor if r["finish"] == "stop"], "wall_ms", 218.10)


if __name__ == "__main__":
    verify_matched()
    verify_endurance()
    verify_request_rates()
