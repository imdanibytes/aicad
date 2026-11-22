"""Judge a change task of the layout experiment (evals/layouts): pass or fail, from goldens, whatever the layout.

    uv run python tools/layout_judge.py OBJECT TASK PROJECT

Records the project's layout-blind golden (tools/layout_golden.py) and compares it with the object's start golden
(`evals/layouts/objects/<object>/golden.json`) by the task's rule in `objects/<object>/tasks/judge.json`:

- every check passes and the build is ok;
- `moved`: each named part's world box is the start's shifted by `by` (mm, x y z), within 0.01mm;
- `moved_each`: {part: [dx, dy, dz]}, each part's own shift;
- `fixed`: each named part's box and mass are the start's;
- `boxed`: each named part's box is the start's (its openings may change);
- `only`: no part outside these path prefixes differs from the start (box or mass).

Prints JSON {"passed": bool, "why": [...]} and exits 1 when it fails.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from layout_golden import record  # noqa: E402

LAYOUTS = Path(__file__).resolve().parents[1] / "evals" / "layouts"
MAIN = {"robot_arm": "parts/arm.py", "espresso": "parts/espresso.py"}
TOL = 0.01


def _close(a, b, by=(0, 0, 0)):
    if a is None or b is None:
        return a == b
    want = [v + by[i % 3] for i, v in enumerate(b)]
    return all(abs(x - y) <= TOL for x, y in zip(a, want))


def judge(obj: str, task: str, project: Path) -> dict:
    rule = json.loads((LAYOUTS / "objects" / obj / "tasks" / "judge.json").read_text())[task]
    start = json.loads((LAYOUTS / "objects" / obj / "golden.json").read_text())
    got = record(project, MAIN[obj])
    why = []
    if not got.get("ok"):
        why.append("the build is not ok")
    why += [f"check fails: {c.get('name')}" for c in got.get("checks", []) if c.get("status") not in ("pass", "skip")]
    a, b = got.get("parts", {}), start["parts"]
    for p in rule.get("moved", []):
        if p not in a or not _close(a[p].get("bbox"), b[p].get("bbox"), rule.get("by")):
            why.append(f"{p} not moved by {rule['by']}: {a.get(p, {}).get('bbox')} from {b[p].get('bbox')}")
    for p, by in rule.get("moved_each", {}).items():
        if p not in a or not _close(a[p].get("bbox"), b[p].get("bbox"), by):
            why.append(f"{p} not moved by {by}: {a.get(p, {}).get('bbox')} from {b[p].get('bbox')}")
    for p in rule.get("fixed", []):
        if p not in a or not _close(a[p].get("bbox"), b[p].get("bbox")) or \
                abs((a[p].get("mass_g") or 0) - (b[p].get("mass_g") or 0)) > 0.01:
            why.append(f"{p} changed")
    for p in rule.get("boxed", []):
        if p not in a or not _close(a[p].get("bbox"), b[p].get("bbox")):
            why.append(f"{p} moved or resized")
    if "only" in rule:
        for p in sorted(set(a) | set(b)):
            if any(p == q or p.startswith(q + ".") or p.startswith(q + "[") for q in rule["only"]):
                continue
            if p not in a or p not in b or not _close(a[p].get("bbox"), b[p].get("bbox")) or \
                    abs((a[p].get("mass_g") or 0) - (b[p].get("mass_g") or 0)) > 0.01:
                why.append(f"{p} changed, outside {rule['only']}")
    return {"passed": not why, "why": why[:30]}


if __name__ == "__main__":
    out = judge(sys.argv[1], sys.argv[2], Path(sys.argv[3]).resolve())
    print(json.dumps(out, indent=1))
    sys.exit(0 if out["passed"] else 1)
