"""The layout experiment's runs: prepare a session, gate it, lint its layout, record its cost.

    uv run python -m evals.layouts.run prepare --run DIR --object robot_arm --layout A --task build --rep 1
    uv run python -m evals.layouts.run collect --run DIR --session ID --report FILE --tokens N --tools N --ms N
    uv run python -m evals.layouts.run gate --run DIR [--session ID]
    uv run python -m evals.layouts.run table --run DIR

A session is `DIR/sessions/<object>-<layout>-<task>-<rep>/` holding `prompt.md` (what the Sonnet agent is given),
`bin/aicad` (the checkout's aicad, traced to `trace.jsonl`) and `project/`. For `build` the project starts empty; for
a change task it starts as `objects/<object>/start/<layout>/`. The agent runs as a subagent (model sonnet) with the
prompt; its report and usage line are saved by `collect`. `gate` re-runs build and test with the checkout's aicad, and
the layout linter, into `gates.json`. Like the rest of `evals/`, nothing here imports aicad: it runs the CLI.
"""
import argparse
import json
import os
import shutil
import stat
import subprocess
from pathlib import Path

from evals.layouts.lint import lint

HERE = Path(__file__).resolve().parent
CHECKOUT = HERE.parents[1]
MAIN = {"robot_arm": "parts/arm.py", "espresso": "parts/espresso.py"}
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")


def _fill(text: str, values: dict) -> str:
    for k, v in values.items():
        text = text.replace("{{" + k + "}}", v)
    return text


def prepare(run: Path, obj: str, layout: str, task: str, rep: int) -> Path:
    sid = f"{obj}-{layout}-{task}-{rep}"
    s = run / "sessions" / sid
    if s.exists():
        raise SystemExit(f"{sid} exists")
    project = s / "project"
    seeded = HERE / "objects" / obj / f"start_{task}" / layout  # a task with its own start (a seeded fault)
    start = seeded if seeded.is_dir() else HERE / "objects" / obj / "start" / layout
    if task == "build":
        project.mkdir(parents=True)
        (project / ".gitignore").write_text("out/\n.aicad/\n")
        start_line = "It is empty: build the object there."
        task_text = (HERE / "objects" / obj / "brief.md").read_text()
    else:
        shutil.copytree(start, project, ignore=IGNORE)
        start_line = "It holds the user's existing project: change it as the task asks, and keep everything else."
        task_text = (HERE / "objects" / obj / "tasks" / f"{task}.md").read_text()
    binp = s / "bin" / "aicad"
    binp.parent.mkdir(parents=True)
    binp.write_text(f'#!/bin/sh\nexport AICAD_TRACE="{s / "trace.jsonl"}"\n'
                    f'exec uv run --quiet --project "{CHECKOUT}" aicad "$@"\n')
    binp.chmod(binp.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    card = (HERE / "cards" / f"{layout}.md").read_text().replace("<object>", Path(MAIN[obj]).stem)
    prompt = _fill((HERE / "brief.md").read_text(), {
        "session": sid, "project": str(project), "start": start_line, "checkout": str(CHECKOUT), "aicad": str(binp),
        "main": MAIN[obj], "card": card, "task": task_text})
    (s / "prompt.md").write_text(prompt)
    (s / "session.json").write_text(json.dumps({"object": obj, "layout": layout, "task": task, "rep": rep,
                                                "commit": _commit()}, indent=1))
    return s


def _commit() -> str:
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=CHECKOUT, capture_output=True, text=True).stdout.strip()


def _aicad(args: list[str], timeout: int = 1800) -> dict:
    env = {k: v for k, v in os.environ.items() if k != "AICAD_TRACE"}
    try:
        p = subprocess.run(["uv", "run", "--quiet", "--project", str(CHECKOUT), "aicad", *args], capture_output=True,
                           text=True, timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return {"exit": 124, "reply": None}
    try:
        reply = json.loads(p.stdout)
    except json.JSONDecodeError:
        reply = None
    return {"exit": p.returncode, "reply": reply, "stderr": p.stderr[-2000:]}


def gate(s: Path) -> dict:
    meta = json.loads((s / "session.json").read_text())
    project, main = s / "project", MAIN[meta["object"]]
    b = _aicad(["build", main, "--root", str(project), "--json", "--timeout", "1500"])
    t = _aicad(["test", str(project), "--json", "--timeout", "1500"])
    reply = b["reply"] or {}
    checks = reply.get("checks") or []
    failed = [c.get("name") for c in checks if isinstance(c, dict) and c.get("status") not in ("pass", "skip")]
    errors = [d for d in reply.get("diagnostics") or [] if isinstance(d, dict) and d.get("level") == "error"
              and not d.get("suppressed_reason")]
    g = {"build": {"ok": bool(reply.get("ok")), "exit": b["exit"], "checks": len(checks), "failed": failed,
                   "errors": [e.get("code") for e in errors]},
         "test": {"ok": bool((t["reply"] or {}).get("ok")), "exit": t["exit"]},
         "lint": lint(project, meta["layout"], Path(main).stem)}
    g["passed"] = g["build"]["ok"] and g["test"]["ok"] and not g["lint"]
    (s / "gates.json").write_text(json.dumps(g, indent=1))
    return g


def collect(s: Path, report: Path, tokens: int, tools: int, ms: int) -> None:
    shutil.copy(report, s / "report.md")
    (s / "usage.json").write_text(json.dumps({"total_tokens": tokens, "tool_uses": tools, "duration_ms": ms}))


def table(run: Path) -> list[dict]:
    rows = []
    for s in sorted((run / "sessions").iterdir()):
        row = json.loads((s / "session.json").read_text())
        row["id"] = s.name
        for name in ("usage", "gates", "metrics"):
            p = s / f"{name}.json"
            row[name] = json.loads(p.read_text()) if p.exists() else None
        rows.append(row)
    return rows


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="evals.layouts.run")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--run", type=Path, required=True)
    p.add_argument("--object", required=True, choices=sorted(MAIN))
    p.add_argument("--layout", required=True, choices=["A", "B", "C", "D"])
    p.add_argument("--task", required=True)
    p.add_argument("--rep", type=int, required=True)
    c = sub.add_parser("collect")
    c.add_argument("--run", type=Path, required=True)
    c.add_argument("--session", required=True)
    c.add_argument("--report", type=Path, required=True)
    c.add_argument("--tokens", type=int, required=True)
    c.add_argument("--tools", type=int, required=True)
    c.add_argument("--ms", type=int, required=True)
    g = sub.add_parser("gate")
    g.add_argument("--run", type=Path, required=True)
    g.add_argument("--session")
    t = sub.add_parser("table")
    t.add_argument("--run", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.cmd == "prepare":
        print(prepare(a.run, a.object, a.layout, a.task, a.rep) / "prompt.md")
    elif a.cmd == "collect":
        collect(a.run / "sessions" / a.session, a.report, a.tokens, a.tools, a.ms)
    elif a.cmd == "gate":
        for s in sorted((a.run / "sessions").iterdir()):
            if a.session in (None, s.name):
                print(s.name, json.dumps(gate(s)))
    elif a.cmd == "table":
        print(json.dumps(table(a.run), indent=1))


if __name__ == "__main__":
    main()
