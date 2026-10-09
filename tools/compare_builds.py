"""Dump, or compare, what the builds of a set of projects say: each check
result, diagnostic and geometry fingerprint, and each build's time. For
showing a performance change changes no verdict:

    uv run python tools/quiet.py tools/compare_builds.py dump new.json
    PYTHONPATH=<a checkout of the base>/src uv run python tools/quiet.py tools/compare_builds.py dump base.json
    uv run python tools/compare_builds.py compare base.json new.json [--tol 1e-6] [--ignore-location]
    uv run python tools/quiet.py tools/compare_builds.py dump --warm warm.json

`dump` builds every `parts/*.py` of each ROOT given (a project: a directory
holding project.toml), by default the corpus of the 2026-10-08 performance
review, each in a fresh in-memory cache, with the aicad it imports (the
base's, under `PYTHONPATH`); the part files are always this checkout's. It
builds from a copy of each root in a temporary directory: some corpus projects
live inside the aicad package (`src/aicad/skills/*/example`), and aicad treats
files under its own package as library code, not user code, so built in place
they would be judged differently by this checkout's aicad than by the base's
(a different directory). Records are keyed by the part file's path relative to
the repo (absolute for a root outside it). `--warm` builds each part file
twice in one cache and records the second build (and its time, and whether
its verdicts were replayed from the cache rather than linted and checked):
compared with a cold dump of the same code it shows the build cache, the
verdict cache among it, replies exactly as a fresh build.
`compare` prints a row per part file with both times and exits 1 when any
differs: geometry, or a check or diagnostic (numbers within `--tol`,
relative above 1; text exactly; `--ignore-location` leaves locations out)."""
import argparse
import json
import math
import shutil
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CORPUS = ("examples/*", "src/aicad/skills/*/example", "docs/superpowers/practice/m2/*",
          "docs/superpowers/practice/m2d/round-3/*", "docs/superpowers/practice/bed/slat_bed-2",
          "docs/superpowers/practice/g1-probe-after/project", "docs/superpowers/practice/m6a-probe-after/project")
CHECK_KEYS = ("path", "name", "status", "message", "measured", "expected", "location")
DIAGNOSTIC_KEYS = ("level", "code", "path", "message", "location", "suppressed_reason")


def roots(given: list[str]) -> list[Path]:
    if given:
        return [Path(g).resolve() for g in given]
    return sorted(p for pattern in CORPUS for p in REPO.glob(pattern) if (p / "project.toml").is_file())


def _key(file: Path) -> str:
    """The part file's path relative to the repo, or absolute outside it."""
    try:
        return file.relative_to(REPO).as_posix()
    except ValueError:
        return file.as_posix()


def dump(out: str, given: list[str], warm: bool = False) -> None:
    from aicad.worker import quiet_fatal_signals

    quiet_fatal_signals()
    import aicad
    import aicad._build as build_module
    from aicad.cache import BuildCache
    from aicad.kernel.fingerprint import fingerprint
    from aicad.project import build_file

    checked = [1]  # one entry per build that linted and checked (not replayed); never empty for an aicad
    real = getattr(build_module, "_verdicts", None)  # without a verdict cache (a base before it), nothing replays
    if real is not None:
        build_module._verdicts = lambda *a: checked.append(1) or real(*a)
    builds = {}
    for root in roots(given):
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / root.name
            shutil.copytree(root, copy, ignore=shutil.ignore_patterns(".aicad", "out", "__pycache__"))
            for file in sorted((root / "parts").glob("*.py")):
                cache = BuildCache(None)
                if warm:
                    build_file(str(file.relative_to(root)), root=copy, cache=cache)
                if real is not None:
                    checked.clear()
                start = time.perf_counter()
                result = build_file(str(file.relative_to(root)), root=copy, cache=cache)
                seconds = time.perf_counter() - start
                data = result.to_dict()
                key = _key(file)
                builds[key] = {
                    "seconds": round(seconds, 3), "ok": data["ok"],
                    "geometry": fingerprint(result.built) if result.built is not None else None,
                    "checks": [{k: c.get(k) for k in CHECK_KEYS} for c in data["checks"]],
                    "diagnostics": [{k: d.get(k) for k in DIAGNOSTIC_KEYS} for d in data["diagnostics"]],
                    "replayed": result.built is not None and not checked,
                }
                print(f"{seconds:7.2f}s  {key}", file=sys.stderr)
    Path(out).write_text(json.dumps({"aicad": aicad.__file__, "warm": warm, "builds": builds}, indent=1,
                                    sort_keys=True))
    replayed = sum(b["replayed"] for b in builds.values())
    print(f"aicad from {aicad.__file__}; {replayed} of {len(builds)} builds replayed their verdicts", file=sys.stderr)


def close(a, b, tol: float) -> bool:
    """`a == b`, but numbers within `tol` (relative, above 1); NaN equals NaN."""
    if a == b:
        return True
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        if math.isnan(a) and math.isnan(b):
            return True
        return abs(a - b) <= tol * max(1.0, abs(a), abs(b))
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(close(x, y, tol) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(close(a[k], b[k], tol) for k in a)
    return a == b


def differences(base: dict, new: dict, tol: float, ignore_location: bool) -> dict[str, list[str]]:
    out = {}
    for name in sorted(base.keys() | new.keys()):
        x, y = base.get(name), new.get(name)
        if x is None or y is None:
            out[name] = ["missing from one run"]
            continue
        problems = []
        if x["ok"] != y["ok"]:
            problems.append("ok differs")
        if x["geometry"] != y["geometry"]:
            problems.append("geometry differs")
        for kind in ("checks", "diagnostics"):
            xs, ys = x[kind], y[kind]
            if ignore_location:
                xs = [{k: v for k, v in e.items() if k != "location"} for e in xs]
                ys = [{k: v for k, v in e.items() if k != "location"} for e in ys]
            if not close(xs, ys, tol):
                problems.append(f"{kind} differ")
        out[name] = problems
    return out


def compare(base_file: str, new_file: str, tol: float, ignore_location: bool) -> int:
    base, new = (json.loads(Path(f).read_text())["builds"] for f in (base_file, new_file))
    found = differences(base, new, tol, ignore_location)
    for name, problems in found.items():
        a, b = base.get(name, {}).get("seconds", 0.0), new.get(name, {}).get("seconds", 0.0)
        print(f"{name:75} {a:7.2f}s -> {b:7.2f}s  {'; '.join(problems) or 'same'}")
    total = (sum(v["seconds"] for v in base.values()), sum(v["seconds"] for v in new.values()))
    differ = sum(1 for p in found.values() if p)
    print(f"{len(found)} part files, {differ} differ; {total[0]:.1f}s -> {total[1]:.1f}s")
    return 1 if differ else 0


def parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    d = sub.add_parser("dump")
    d.add_argument("--warm", action="store_true", help="record each part file's second build in one cache")
    d.add_argument("out")
    d.add_argument("roots", nargs="*")
    c = sub.add_parser("compare")
    c.add_argument("base")
    c.add_argument("new")
    c.add_argument("--tol", type=float, default=1e-6)
    c.add_argument("--ignore-location", action="store_true")
    return parser


def main() -> int:
    args = parser().parse_args()
    if args.command == "dump":
        dump(args.out, args.roots, args.warm)
        return 0
    return compare(args.base, args.new, args.tol, args.ignore_location)


if __name__ == "__main__":
    sys.exit(main())
