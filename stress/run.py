"""Run the stress objects and compare each with what was written down before the run.

    uv run python stress/run.py [OBJECT ...] [--level fast] [--timeout 600] [--only NAME] [--out results.jsonl]

Each parts file has `EXPECT = {"Class -o a=b": {...}}`, of plain values, whose keys are the build target and overrides:
  ok=True|False      whether the build should pass
  code="..."         a code or check name (a prefix) that a failing or warned build must name (any of a tuple)
  measure={expr: (value, relative tolerance)}
  note="..."         why
"""
import argparse, ast, json, math, os, re, resource, shlex, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent


def expected(path: Path) -> dict:
    """A parts file's EXPECT, read without importing it: its own plain module values (`T5 = math.tan(...)`) count."""
    known = {"__builtins__": {}, "dict": dict, "math": math}
    for node in ast.parse(path.read_text()).body:
        if isinstance(node, ast.Assign) and node.targets[0].id != "__main_part__":
            try:
                value = eval(compile(ast.Expression(node.value), str(path), "eval"), known)
            except NameError:
                continue  # made with aicad's names: EXPECT uses none of them
            if node.targets[0].id == "EXPECT":
                return value
            known[node.targets[0].id] = value
    return {}


def aicad(root, args, timeout):
    t = time.monotonic()
    p = subprocess.Popen(["/usr/bin/env", "aicad", *args], cwd=root, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        out, err = p.communicate(timeout=timeout)
        code = p.returncode
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, 9)
        out, err = p.communicate()
        code = "timeout"
    return code, out, err, time.monotonic() - t


def number(text):
    m = re.search(r"= (-?[\d.]+(?:e[+-]?\d+)?)", text)
    return float(m.group(1)) if m else None


def run(job):
    path, key, want, level, timeout = job
    root = path.parent.parent
    cls, *over = shlex.split(key)
    target = f"{path.relative_to(root)}:{cls}"
    code, out, err, dt = aicad(root, ["build", target, *over, "--json", "--level", level, "--no-skills"], timeout)
    row = dict(object=root.name, file=path.stem, case=key, level=level, exit=code, seconds=round(dt, 1), want_ok=want.get("ok"))
    try:
        reply = json.loads(out)
    except ValueError:
        reply = None
    diags = (reply or {}).get("diagnostics", [])
    bad = [d for d in diags if d.get("level", d.get("severity")) not in ("info", "ok", "pass", "allowed")]
    row["ok"] = reply.get("ok") if reply else None
    row["said"] = [f"{d.get('level', d.get('severity'))} {d.get('code')} {d.get('part_path') or d.get('path') or ''}: {d.get('message', '')[:260]}" for d in bad][:12]
    row["said"] = [f"FAIL {c['name']} {c.get('code') or ''}: {c['message'][:260]}" for c in (reply or {}).get("checks", [])
                   if c["status"] not in ("pass", "ok")][:8] + row["said"]
    if reply is None:
        row["crash"] = (err or out)[-1500:]
    findings = []
    if reply is None:
        findings.append("TIMEOUT" if code == "timeout" else "CRASH")
    elif row["ok"] != want.get("ok"):
        findings.append("WRONG PASS" if row["ok"] else "WRONG FAIL")
    codes = want.get("code")
    if reply is not None and codes:
        codes = (codes,) if isinstance(codes, str) else codes
        if not any(c in s for s in row["said"] for c in codes):
            findings.append("NOT NAMED " + "|".join(codes))
    if reply is not None and want.get("measure"):
        exprs = list(want["measure"])
        c, o, e, _ = aicad(root, ["measure", target, *over, *exprs], timeout)
        lines = [ln for ln in o.splitlines() if " = " in ln]
        row["measured"] = {}
        for expr in exprs:
            v, tol = want["measure"][expr]
            got = next((number(ln) for ln in lines if ln.startswith(expr + " =")), None)
            row["measured"][expr] = [got, v]
            if got is None:
                findings.append(f"NO MEASURE {expr}: {(o + e)[-200:]}")
            elif abs(got - v) > tol * abs(v):
                findings.append(f"WRONG NUMBER {expr} = {got}, exact {v:.6g} ({(got / v - 1) * 100:+.3f}%)")
    row["findings"] = findings
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("objects", nargs="*")
    ap.add_argument("--level", default="heavy")
    ap.add_argument("--timeout", type=float, default=600)
    ap.add_argument("--only", default="")
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--out")
    a = ap.parse_args()
    jobs = []
    for obj in a.objects or sorted(p.name for p in HERE.iterdir() if (p / "parts").is_dir()):
        for path in sorted((HERE / obj / "parts").glob("*.py")):
            for key, want in expected(path).items():
                if a.only in key:
                    jobs.append((path, key, want, want.get("level", a.level), want.get("timeout", a.timeout)))
    good = 0
    with ThreadPoolExecutor(a.jobs) as pool:
        for row in pool.map(run, jobs):
            if a.out:
                with open(a.out, "a") as f:
                    f.write(json.dumps(row) + "\n")
            good += not row["findings"]
            print(f"{'as expected' if not row['findings'] else 'FINDING    '}  {row['object']}/{row['file']}:{row['case']}  "
                  f"ok={row['ok']} {row['seconds']}s  {'; '.join(row['findings'])}", flush=True)
            if not row["findings"] and row["ok"] is False:
                print("       because", next(s for s in [*row["said"], "?"] if not s.startswith("warning"))[:230])
            for s in row["said"] if row["findings"] else []:
                print("      ", s)
            if "crash" in row:
                print("      ", row["crash"][-900:])
    print(f"{good} of {len(jobs)} as expected; peak memory of a build {resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss // 1024} MB")


if __name__ == "__main__":
    sys.exit(main())
