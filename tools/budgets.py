"""M6c's scale budgets (spec 2026-10-24-aicad-m6c-scale-design.md §9): measure the scale fixture
(`tests/fixtures/machine_scale`) and, on request, the router, and compare against this machine's baselines.

    uv run python tools/budgets.py                    # measure the fixture, print against this host's baselines
    uv run python tools/budgets.py --router           # the router too (minutes: a cold build and a render)
    uv run python tools/budgets.py --record           # measure and write this host's entry in the baselines
    uv run python tools/budgets.py --record --router  # the full entry, as the merge records it on theaiserver

Every measurement is a fresh `aicad` subprocess on a copy of the example in a temp dir, so the project's
`.aicad/cache` and the solve store (`$AICAD_CACHE_DIR`, pointed at a temp dir) start empty:

- `cold_build_s`: `aicad build` with both stores empty; `build_text_bytes`: its reply's size;
- `render_s`: `aicad render` at the default views (iso, front, top), warm;
- `inspect_bytes`: the root `aicad inspect` reply's size, warm;
- `step_s`, `step_bytes`: `aicad export --format step`, warm, and the file's size;
- `warm_edit_s`: `aicad build` after a one-leaf edit (a Panel's sheet 300mm -> 301mm), warm otherwise.

The fixture's numbers are medians of `FIXTURE_RUNS` runs; the router's (`cold_build_s`, `render_s`) one run.
Baselines are per hostname in `tests/budgets/baselines.json`; a measurement over `REGRESSION` x its baseline is
a regression. The absolute budgets (`ABSOLUTE`) hold on any machine. `tests/budgets/test_budgets.py`
asserts both (the `budget` marker; the router's only with `AICAD_BUDGETS=router`).
"""
import argparse
import json
import os
import shutil
import socket
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASELINES = ROOT / "tests" / "budgets" / "baselines.json"
FIXTURE = ROOT / "tests" / "fixtures" / "machine_scale"
ROUTER = ROOT / "examples" / "router"
FIXTURE_RUNS = 3
REGRESSION = 2.0
# spec §9 and §13: on any machine
ABSOLUTE = {
    "fixture.cold_build_s": 90.0,
    "fixture.warm_edit_s": 5.0,
    "fixture.render_s": 10.0,
    "fixture.inspect_bytes": 9000,
}
EDIT = ("self.sheet = Box(300 * mm, 3 * mm, 200 * mm)", "self.sheet = Box(301 * mm, 3 * mm, 200 * mm)")
UNITS = {"_s": "s", "_bytes": " B"}


def host() -> str:
    return socket.gethostname()


def _copy(example: Path, into: Path) -> Path:
    dest = into / example.name
    shutil.copytree(example, dest, ignore=shutil.ignore_patterns(".aicad", "out", "__pycache__"))
    return dest


def _aicad(project: Path, store: Path, *args: str, timeout: float = 1800) -> tuple[float, bytes]:
    """Run `aicad ARGS` in a fresh interpreter from `project`: (wall seconds, stdout). A failure raises."""
    env = {**os.environ, "AICAD_CACHE_DIR": str(store)}
    env.pop("AICAD_TIMING", None)
    start = time.perf_counter()
    run = subprocess.run([sys.executable, "-c", "from aicad.cli import main; raise SystemExit(main())", *args],
                         cwd=project, env=env, capture_output=True, timeout=timeout)
    seconds = time.perf_counter() - start
    if run.returncode != 0:
        raise RuntimeError(f"aicad {' '.join(args)} exited {run.returncode} in {project}:\n"
                           f"{run.stdout.decode(errors='replace')[-2000:]}\n{run.stderr.decode(errors='replace')[-2000:]}")
    return seconds, run.stdout


def measure_fixture_once() -> dict[str, float]:
    with tempfile.TemporaryDirectory(prefix="aicad-budget-") as tmp:
        tmp = Path(tmp)
        project, store = _copy(FIXTURE, tmp), tmp / "store"
        target = "parts/machine_scale.py"
        out: dict[str, float] = {}
        out["cold_build_s"], text = _aicad(project, store, "build", target)
        out["build_text_bytes"] = len(text)
        out["render_s"], _ = _aicad(project, store, "render", target)
        _, text = _aicad(project, store, "inspect", target)
        out["inspect_bytes"] = len(text)
        out["step_s"], _ = _aicad(project, store, "export", target, "--format", "step")
        steps = sorted((project / "out").rglob("*.step")) + sorted((project / "out").rglob("*.stp"))
        if not steps:
            raise RuntimeError(f"export --format step wrote no .step under {project / 'out'}")
        out["step_bytes"] = steps[0].stat().st_size
        source = project / target
        text = source.read_text(encoding="utf-8")
        if text.count(EDIT[0]) != 1:
            raise RuntimeError(f"the one-leaf edit's line is not in {target} exactly once: {EDIT[0]!r}")
        source.write_text(text.replace(*EDIT), encoding="utf-8")
        out["warm_edit_s"], _ = _aicad(project, store, "build", target)
        return out


def measure_fixture(runs: int = FIXTURE_RUNS) -> dict[str, float]:
    """The fixture's measurements, each the median of `runs` runs."""
    samples = [measure_fixture_once() for _ in range(runs)]
    return {f"fixture.{k}": _round(statistics.median(s[k] for s in samples)) for k in samples[0]}


def measure_router() -> dict[str, float]:
    """The router's cold build and warm render (one run: minutes)."""
    with tempfile.TemporaryDirectory(prefix="aicad-budget-") as tmp:
        tmp = Path(tmp)
        project, store = _copy(ROUTER, tmp), tmp / "store"
        cold, _ = _aicad(project, store, "build", "parts/router.py")
        render, _ = _aicad(project, store, "render", "parts/router.py")
        return {"router.cold_build_s": _round(cold), "router.render_s": _round(render)}


def _round(value: float) -> float:
    return round(value, 2) if isinstance(value, float) else value


def load_baselines(path: Path = BASELINES) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"hosts": {}}


def host_baselines(name: str | None = None, data: dict | None = None) -> dict[str, float]:
    data = load_baselines() if data is None else data
    return data.get("hosts", {}).get(name or host(), {}).get("values", {})


def regressions(measured: dict[str, float], baselines: dict[str, float], factor: float = REGRESSION) -> list[str]:
    """One line per measurement over `factor` x its baseline (a measurement without a baseline is not one)."""
    return [f"{k}: {_fmt(k, v)} > {factor:g} x baseline {_fmt(k, baselines[k])}"
            for k, v in measured.items() if baselines.get(k) and v > factor * baselines[k]]


def over_absolute(measured: dict[str, float]) -> list[str]:
    return [f"{k}: {_fmt(k, v)} > budget {_fmt(k, ABSOLUTE[k])}" for k, v in measured.items()
            if k in ABSOLUTE and v > ABSOLUTE[k]]


def _fmt(key: str, value: float) -> str:
    unit = next((u for suffix, u in UNITS.items() if key.endswith(suffix)), "")
    return f"{value:,.2f}{unit}" if unit == "s" else f"{value:,}{unit}"


def table(measured: dict[str, float], baselines: dict[str, float]) -> str:
    rows = []
    for k, v in measured.items():
        base = baselines.get(k)
        ratio = f"{v / base:.2f}x" if base else "-"
        budget = _fmt(k, ABSOLUTE[k]) if k in ABSOLUTE else "-"
        rows.append(f"  {k:<26} {_fmt(k, v):>12}   baseline {_fmt(k, base) if base else '-':>12} {ratio:>6}   budget {budget}")
    return "\n".join(rows)


def record(measured: dict[str, float], name: str | None = None, path: Path = BASELINES, note: str | None = None) -> dict:
    """Write `measured` into host `name`'s entry (keys not measured now keep their old values)."""
    data = load_baselines(path)
    entry = data.setdefault("hosts", {}).setdefault(name or host(), {})
    entry["values"] = {**entry.get("values", {}), **measured}
    entry["recorded"] = date.today().isoformat()
    entry["cpus"] = os.cpu_count()
    if note:
        entry["note"] = note
    data["hosts"] = dict(sorted(data["hosts"].items()))
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return data


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--record", action="store_true", help="write this host's baselines")
    parser.add_argument("--router", action="store_true", help="measure the router too (minutes)")
    parser.add_argument("--runs", type=int, default=FIXTURE_RUNS, help="fixture runs to take the median of")
    parser.add_argument("--note", help="with --record: a note stored in the host's entry")
    args = parser.parse_args(argv)
    measured = measure_fixture(args.runs)
    if args.router:
        measured |= measure_router()
    baselines = host_baselines()
    print(f"{host()} ({os.cpu_count()} CPUs), fixture median of {args.runs}:")
    print(table(measured, baselines))
    problems = over_absolute(measured) + regressions(measured, baselines)
    for line in problems:
        print(f"OVER  {line}")
    if args.record:
        record(measured, note=args.note)
        print(f"recorded {host()}'s baselines in {BASELINES.relative_to(ROOT)}")
    elif not baselines:
        print(f"no baselines for {host()}: `tools/budgets.py --record` writes them")
    return 1 if problems and not args.record else 0


if __name__ == "__main__":
    raise SystemExit(main())
