"""The layout pilot's numbers: per session, per cell, and the layout effect against run noise.

    uv run python -m evals.layouts.analyse --run DIR [--json OUT]

Cost is the API-equivalent $ from each transcript (evals.probe_runs, Sonnet list prices). On a log scale: run noise
is the spread of the repeats inside a cell (object, task, layout); the layout effect is B's mean over A's in each
(object, task), and its average over them with each object weighted equally.
"""
import argparse
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

MEASURES = ("cost", "calls", "minutes", "tokens", "project_reads", "edits")


def _row(s: Path) -> dict:
    meta = json.loads((s / "session.json").read_text())
    m = json.loads((s / "metrics.json").read_text())["runs"][0]
    g = json.loads((s / "gates.json").read_text())
    j = json.loads((s / "judge.json").read_text()) if (s / "judge.json").exists() else None
    kinds = m["calls"]["by_kind"]
    t = m["tokens"]
    return {**{k: meta[k] for k in ("object", "layout", "task", "rep")}, "id": s.name,
            "passed": g["passed"] and (j is None or j["passed"]),
            "cost": m["cost"]["total"], "calls": m["calls"]["total"], "minutes": m["time"]["wall_s"] / 60,
            "tokens": sum(t[k] for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens",
                                         "output_tokens")),
            "project_reads": kinds.get("read project", {}).get("calls", 0),
            "edits": kinds.get("edit project", {}).get("calls", 0)}


def analyse(run: Path) -> dict:
    rows = [_row(s) for s in sorted((run / "sessions").iterdir()) if (s / "metrics.json").exists()]
    cells = defaultdict(list)
    for r in rows:
        cells[(r["object"], r["task"], r["layout"])].append(r)
    out = {"rows": rows, "cells": [], "effects": {}, "noise": {}}
    for (o, t, l), rs in sorted(cells.items()):
        out["cells"].append({"object": o, "task": t, "layout": l, "n": len(rs), "passed": sum(r["passed"] for r in rs),
                             **{k: statistics.mean(r[k] for r in rs) for k in MEASURES}})
    for k in ("cost", "calls", "minutes", "tokens"):
        # run noise: within-cell sd of log values, pooled; layout effect: log(B/A) per (object, task)
        sds = [statistics.stdev([math.log(r[k]) for r in rs]) for rs in cells.values() if len(rs) > 1]
        out["noise"][k] = math.exp(math.sqrt(statistics.mean(s * s for s in sds))) - 1 if sds else None
        per = {}
        for (o, t) in {(o, t) for (o, t, _) in cells}:
            a, b = cells.get((o, t, "A")), cells.get((o, t, "B"))
            if a and b:
                per[f"{o}/{t}"] = math.exp(statistics.mean(math.log(r[k]) for r in b)
                                           - statistics.mean(math.log(r[k]) for r in a)) - 1
        out["effects"][k] = per
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="evals.layouts.analyse")
    ap.add_argument("--run", type=Path, required=True)
    ap.add_argument("--json", type=Path)
    a = ap.parse_args(argv)
    res = analyse(a.run)
    if a.json:
        a.json.write_text(json.dumps(res, indent=1))
    print(f"{'session':28} pass   cost$ calls   min  proj-reads edits")
    for r in res["rows"]:
        print(f"{r['id']:28} {'yes' if r['passed'] else 'NO ':4} {r['cost']:6.2f} {r['calls']:5} {r['minutes']:5.1f} "
              f"{r['project_reads']:10} {r['edits']:5}")
    print("\nrun noise (typical repeat-to-repeat spread):", {k: f"{v:+.0%}" for k, v in res["noise"].items() if v})
    for k, per in res["effects"].items():
        print(f"B vs A, {k}:", {c: f"{v:+.0%}" for c, v in sorted(per.items())})


if __name__ == "__main__":
    main()
