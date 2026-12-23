"""Break a working design at random, one break at a time, and see whether its build notices.

    uv run python stress/mutate.py OUT.jsonl [--each 12] [--seed 1] [--jobs 3] EXAMPLE:parts/file.py ...

A break is one literal of the design's source: a length scaled by 0.7 or 1.3, a screw a size smaller, a material
swapped. Nothing inside a checks() is touched: a changed limit is not a changed design. A break is *caught* when the
build fails, *warned* when it passes with a warning its base has not, *silent* when it passes as before."""
import argparse, ast, json, random, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

EXAMPLES = Path(__file__).parent.parent / "examples"
SMALLER = {"M3": "M2_5", "M4": "M3", "M5": "M4", "M6": "M5", "M8": "M6", "M10": "M8"}
SWAP = {"steel": "pla", "pla": "tpu", "petg": "tpu", "aluminium_6061": "pla", "grey_iron": "pla", "brass": "pla",
        "stainless_316": "pla", "steel_4130": "aluminium_6061", "steel_s355": "pla", "abs": "tpu", "asa": "tpu"}


def breaks(text):
    """Every break of `text`: (line, column, end column, new text, what)."""
    out, skip = [], set()
    tree = ast.parse(text)
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and ("check" in node.name or node.name in ("probes", "drawing")):
            skip.update(id(n) for n in ast.walk(node))
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            skip.update(id(n) for n in ast.walk(node))
    for node in ast.walk(tree):
        if id(node) in skip:
            continue
        if (isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult) and isinstance(node.right, ast.Name)
                and node.right.id == "mm" and isinstance(node.left, ast.Constant) and node.left.value):
            n = node.left
            for k in (0.7, 1.3):
                out.append((n.lineno, n.col_offset, n.end_col_offset, f"{n.value * k:.6g}", f"{n.value}mm x{k}"))
        elif isinstance(node, ast.Name) and node.id in SMALLER and isinstance(node.ctx, ast.Load):
            out.append((node.lineno, node.col_offset, node.end_col_offset, SMALLER[node.id], f"{node.id} -> {SMALLER[node.id]}"))
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value in SWAP:
            out.append((node.lineno, node.col_offset, node.end_col_offset, f'"{SWAP[node.value]}"', f"{node.value} -> {SWAP[node.value]}"))
    return out


def build(root, file, timeout):
    t = time.monotonic()
    try:
        p = subprocess.run(["aicad", "build", file, "--level", "heavy", "--fail-fast", "--json", "--no-skills"], cwd=root,
                           capture_output=True, text=True, timeout=timeout)
        r = json.loads(p.stdout)
    except subprocess.TimeoutExpired:
        return dict(ok=None, how="timeout", seconds=timeout, warnings=[])
    except ValueError:
        return dict(ok=None, how="crash", seconds=round(time.monotonic() - t), why=(p.stderr or p.stdout)[-600:], warnings=[])
    warn = sorted({f"{d['code']} {d['path']}" for d in r["diagnostics"] if d["level"] == "warning" and not d["suppressed_reason"]})
    bad = [f"{c['name']}: {c['message'][:160]}" for c in r["checks"] if c["status"] == "fail"]
    bad += [f"{d['code']} {d['path']}: {d['message'][:160]}" for d in r["diagnostics"] if d["level"] == "error"]
    part = r.get("partial") or {}  # a --fail-fast run that ran every check still says it is partial
    ok = r["ok"] or (part.get("passed") and part["run"] == part["of"] and not bad)
    return dict(ok=ok, seconds=round(time.monotonic() - t), warnings=warn, why=(bad or [""])[0])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("targets", nargs="+")
    ap.add_argument("--each", type=int, default=12)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--timeout", type=float, default=400)
    a = ap.parse_args()
    tmp = Path(tempfile.mkdtemp())
    jobs, base = [], {}
    for target in a.targets:
        name, file = target.split(":")
        shutil.copytree(EXAMPLES / name, tmp / name)
        base[name] = build(tmp / name, file, 600)
        print("base", name, base[name], flush=True)
        text = (tmp / name / file).read_text()
        found = breaks(text)
        for i, b in enumerate(random.Random(f"{a.seed}{name}").sample(found, min(a.each, len(found)))):
            jobs.append((name, file, text, i, b))
    random.Random(a.seed).shuffle(jobs)

    def run(job):
        name, file, text, i, (line, c0, c1, new, what) = job
        root = tmp / f"{name}_{i}"
        shutil.copytree(tmp / name, root)
        lines = text.encode().split(b"\n")
        old = lines[line - 1]
        lines[line - 1] = old[:c0] + new.encode() + old[c1:]
        (root / file).write_bytes(b"\n".join(lines))
        r = build(root, file, a.timeout)
        shutil.rmtree(root)
        r["warnings"] = [w for w in r["warnings"] if w not in base[name]["warnings"]]
        r["how"] = r.get("how") or ("caught" if not r["ok"] else "warned" if r["warnings"] else "silent")
        return dict(object=name, line=line, what=what, code=old.decode().strip()[:170], **r)

    with ThreadPoolExecutor(a.jobs) as pool:
        for row in pool.map(run, jobs):
            with open(a.out, "a") as f:
                f.write(json.dumps(row) + "\n")
            print(row["how"], row["object"], row["line"], row["what"], row["seconds"], flush=True)
    shutil.rmtree(tmp)


if __name__ == "__main__":
    sys.exit(main())
