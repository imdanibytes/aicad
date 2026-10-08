# Kernel performance, round 2: gear distances, exact refilter, glued guard

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Take the three largest remaining build costs found in
`docs/superpowers/research/2026-10-08-performance-review.md` out of a gearbox build without changing any verdict:
P13 (a whole-solid distance fallback, 2.5s when it fires), P12 (the rigid sweep's distances, ~3.5s a gearbox), P11
(the guard's defect boolean, 2.4–3.4s on a gear ring's cut, gated on evidence).

**Architecture:** All three live in two functions. `kernel/measure.py` `_Unit.distance` gets an exact, widening
near-face filter (P13), then a reduction for prism pairs moved across their axis: the distance between their top
ends' edges (P12). `kernel/ops.py` `_require_sound` reads its defect boolean glued (`BOPAlgo_GlueShift`) and confirms
any reading above the noise unglued (P11), adopted only after an audit across the corpus, the test suite and the
fuzz profile shows glue and no glue never disagree. A durable `tools/compare_builds.py` checks every task against
the commit before it.

**Tech Stack:** Python 3.12+, OCP (OpenCascade 8.0.1), pytest + hypothesis, uv.

## Global Constraints

- Start from the branch holding the round-1 performance work (`claude/codebase-performance-review-e9d7ee`, after
  its commit); base commit for comparisons: that commit.
- No verdict may change: every check (status, message, measured value) and diagnostic (code, level, path, message),
  and every geometry fingerprint, is identical to the base on the corpus (`tools/compare_builds.py compare`, exit 0).
  The one allowed difference: P12 moves a rigid sweep or `PartDistance` sample's reported location along the prism
  axis (compare with `--ignore-location` for that task only, then check xy by hand as Task 3 says).
- Laptop load: never run two full test suites at once (another session may be running one: `ps -eo pid,command |
  grep -E "[p]ytest"` first); iterate on targeted tests; one full suite at the end of each task; kill only processes
  you started. A native-crash probe runs under `uv run python tools/quiet.py`.
- Code style: match the surrounding code: docstrings that say what and why in plain sentences, no comment noise,
  lines at most 120 characters, `# builtin-ok: <why>` on any broad `except Exception`.
- Every new OCCT behaviour found gets an entry in `docs/superpowers/occt-issues.md` in the same commit (next free ID
  is OCCT-041), with an index row.
- Commit messages: the repo's style (a sentence saying what changed and the measured effect), ending with
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Timing: `AICAD_TIMING=1` prints per-span totals at exit (`src/aicad/timing.py`); spans `check.distance`,
  `check.RigidSweep`, `check.PartDistance` and `guard.sound` are the ones these tasks move.

---

### Task 1: A build comparison tool

**Files:**
- Create: `tools/compare_builds.py`
- Test: `tests/test_compare_builds.py`

**Interfaces:**
- Produces: `uv run python tools/quiet.py tools/compare_builds.py dump OUT.json [ROOT ...]` (writes
  `{"aicad": <path of the aicad imported>, "builds": {<part file relative to the repo>: {"seconds", "ok", "geometry",
  "checks", "diagnostics"}}}`) and `... compare BASE.json NEW.json [--tol 1e-6] [--ignore-location]` (prints one row
  per part file, exit 1 when any differs). Functions `close(a, b, tol) -> bool` and `differences(base: dict, new:
  dict, tol: float, ignore_location: bool) -> dict[str, list[str]]` (part file → its problems, empty when same).

- [ ] **Step 1: Write the failing test**

```python
"""tools/compare_builds.py: what two dumps of the same builds disagree on."""
import importlib.util
from pathlib import Path

TOOL = Path(__file__).resolve().parents[1] / "tools" / "compare_builds.py"
spec = importlib.util.spec_from_file_location("compare_builds", TOOL)
compare_builds = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compare_builds)


def _build(**changes):
    out = {"seconds": 1.0, "ok": True, "geometry": "sha256:a",
           "checks": [{"path": "p", "name": "gap", "status": "pass", "message": "m",
                       "measured": {"value": 1.0, "unit": "mm"}, "expected": None, "location": [0.0, 0.0, 3.0]}],
           "diagnostics": [{"level": "warning", "code": "thin-wall", "path": "p", "message": "w",
                            "location": [1.0, 2.0, 3.0], "suppressed_reason": None}]}
    out.update(changes)
    return out


def test_numbers_agree_within_the_tolerance_and_text_exactly():
    assert compare_builds.close({"value": 1.0}, {"value": 1.0 + 1e-9}, 1e-6)
    assert not compare_builds.close({"value": 1.0}, {"value": 1.001}, 1e-6)
    assert not compare_builds.close("0.5mm", "0.50mm", 1e-6)


def test_each_kind_of_difference_is_named():
    base = {"a.py": _build(), "b.py": _build(), "c.py": _build()}
    moved = _build()
    moved["checks"][0]["location"] = [0.0, 0.0, 1.5]
    new = {"a.py": _build(geometry="sha256:b"), "b.py": moved}
    got = compare_builds.differences(base, new, 1e-6, ignore_location=False)
    assert got == {"a.py": ["geometry differs"], "b.py": ["checks differ"], "c.py": ["missing from one run"]}
    assert compare_builds.differences(base, {**new, "c.py": _build()}, 1e-6, ignore_location=True)["b.py"] == []
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest -q tests/test_compare_builds.py`
Expected: FAIL (`FileNotFoundError` / no module: the tool does not exist yet)

- [ ] **Step 3: Write the tool**

```python
"""Dump, or compare, what the builds of a set of projects say: each check
result, diagnostic and geometry fingerprint, and each build's time. For
showing a performance change changes no verdict:

    uv run python tools/quiet.py tools/compare_builds.py dump new.json
    PYTHONPATH=<a checkout of the base>/src uv run python tools/quiet.py tools/compare_builds.py dump base.json
    uv run python tools/compare_builds.py compare base.json new.json [--tol 1e-6] [--ignore-location]

`dump` builds every `parts/*.py` of each ROOT given (a project: a directory
holding project.toml), by default the corpus of the 2026-10-08 performance
review, each in a fresh in-memory cache, with the aicad it imports (the
base's, under `PYTHONPATH`); the part files are always this checkout's.
`compare` prints a row per part file with both times and exits 1 when any
differs: geometry, or a check or diagnostic (numbers within `--tol`,
relative above 1; text exactly; `--ignore-location` leaves locations out)."""
import argparse
import json
import sys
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


def dump(out: str, given: list[str]) -> None:
    from aicad.worker import quiet_fatal_signals

    quiet_fatal_signals()
    import aicad
    from aicad.cache import BuildCache
    from aicad.kernel.fingerprint import fingerprint
    from aicad.project import build_file

    builds = {}
    for root in roots(given):
        for file in sorted((root / "parts").glob("*.py")):
            start = time.perf_counter()
            result = build_file(str(file.relative_to(root)), root=root, cache=BuildCache(None))
            seconds = time.perf_counter() - start
            data = result.to_dict()
            builds[file.relative_to(REPO).as_posix()] = {
                "seconds": round(seconds, 3), "ok": data["ok"],
                "geometry": fingerprint(result.built) if result.built is not None else None,
                "checks": [{k: c.get(k) for k in CHECK_KEYS} for c in data["checks"]],
                "diagnostics": [{k: d.get(k) for k in DIAGNOSTIC_KEYS} for d in data["diagnostics"]],
            }
            print(f"{seconds:7.2f}s  {file.relative_to(REPO)}", file=sys.stderr)
    Path(out).write_text(json.dumps({"aicad": aicad.__file__, "builds": builds}, indent=1, sort_keys=True))
    print(f"aicad from {aicad.__file__}", file=sys.stderr)


def close(a, b, tol: float) -> bool:
    """`a == b`, but numbers within `tol` (relative, above 1)."""
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    d = sub.add_parser("dump")
    d.add_argument("out")
    d.add_argument("roots", nargs="*")
    c = sub.add_parser("compare")
    c.add_argument("base")
    c.add_argument("new")
    c.add_argument("--tol", type=float, default=1e-6)
    c.add_argument("--ignore-location", action="store_true")
    args = parser.parse_args()
    if args.command == "dump":
        dump(args.out, args.roots)
        return 0
    return compare(args.base, args.new, args.tol, args.ignore_location)


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest -q tests/test_compare_builds.py`
Expected: PASS (2 tests)

- [ ] **Step 5: Record the base dump** (kept out of git, in the session's scratch directory, `$S` below)

```bash
git worktree add --detach "$S/base" HEAD
PYTHONPATH="$S/base/src" uv run python tools/quiet.py tools/compare_builds.py dump "$S/base.json"
```

Expected: the last stderr line reads `aicad from <$S/base/src>/aicad/__init__.py`; about 45s. Keep `$S/base` until
Task 6.

- [ ] **Step 6: Commit**

```bash
git add tools/compare_builds.py tests/test_compare_builds.py
git commit -m "tools/compare_builds.py: dump each corpus build's checks, diagnostics, geometry fingerprint and time, and compare two dumps (numbers within a tolerance, text exactly), for showing a performance change changes no verdict

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 2: P13, an exact widening near-face filter (no whole-solid fallback)

`_Unit.distance` (`src/aicad/kernel/measure.py`, class `_Unit`) measures only the faces whose boxes lie within
`_NEAR` (1mm) of the other unit's; when the distance found is over 1mm, or no face is that near, it measures the
whole undivided solids: 2.55s for a planet against a ring, against 0.12s for the near faces. A box's distance is a
lower bound on its face's, so the filter can widen exactly instead: re-measure over the faces within the distance
found, and when a reach holds no face, double it from the boxes' own distance.

**Files:**
- Modify: `src/aicad/kernel/measure.py` (`_Unit.__init__`, `_Unit.distance`; new `_nearest`)
- Test: `tests/kernel/test_rigid_sweep.py`

**Interfaces:**
- Produces: `_nearest(xs: list[tuple[shape, Bnd_Box]], ys: list[tuple[shape, Bnd_Box]]) -> tuple[float,
  list[tuple[tuple, tuple]]]` (exact `_solutions` of the two sets, measuring only shapes near the other side), used
  again by Task 3 on edges.

- [ ] **Step 1: Write the failing test** (append to `tests/kernel/test_rigid_sweep.py`)

```python
class Bar(Assembly):
    """A 100mm bar, and a block 8mm off its side: further than `_NEAR`."""

    def build(self):
        self.bar = Long().at(0 * mm, 0 * mm)
        self.block = Block().at(0 * mm, 18 * mm)


class Long(Part):
    def build(self):
        self.body = Box(100 * mm, 10 * mm, 10 * mm)


def test_far_units_are_measured_on_their_nearest_faces_only(monkeypatch):
    """Beyond `_NEAR` the filter widens to the distance found, never to the
    whole solids: the bar's far pieces (its faces divided, `_divided`) are
    left out, and the distance is still exact."""
    from aicad.kernel import measure
    from aicad.kernel.faces import faces_of

    result = build(Bar())
    bar, block = (measure._Unit(result.built.children[name]) for name in ("bar", "block"))
    sizes, real = [], measure._solutions
    monkeypatch.setattr(measure, "_solutions", lambda a, b: sizes.append(len(faces_of(a))) or real(a, b))
    value, pairs = bar.distance(block)
    assert value == pytest.approx(8.0, abs=1e-9)
    assert sizes and max(sizes) < len(bar.faces)
    assert all(abs(p[1] - 5.0) < 1e-6 and abs(q[1] - 13.0) < 1e-6 for p, q in pairs)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest -q tests/kernel/test_rigid_sweep.py -k nearest_faces_only`
Expected: FAIL on `max(sizes) < len(bar.faces)` (today the fallback measures the whole solid, every face)

- [ ] **Step 3: Implement** in `src/aicad/kernel/measure.py`

In `_Unit.__init__`, make the face boxes from geometry alone, so each holds its face (a triangulation left on a face
can make its box smaller than the face, which would break the lower bound):

```python
        for face in faces_of(_divided(self.shape)):
            box = Bnd_Box()
            BRepBndLib.Add_s(face, box, False)
            self.faces.append((face, box))
```

Replace `_Unit.distance` with:

```python
    def distance(self, other: "_Unit", mine: gp_Trsf | None = None, theirs: gp_Trsf | None = None):
        """`_solutions` of the two units, each moved (None: as placed),
        between only the faces near each other (`_nearest`: exact). A unit
        wholly inside the other (no faces touching, whatever their distance;
        `BRepExtrema_DistShapeShape` reads the gap between their faces) is
        0."""
        fx, points_x, _ = self.at(mine)
        fy, points_y, _ = other.at(theirs)
        value, pairs = _nearest(fx, fy)
        if value > _EPS and (other.holds(points_x, theirs) or self.holds(points_y, mine)):
            value = 0.0
        return value, pairs
```

Add after `_union`:

```python
def _nearest(xs: list, ys: list) -> tuple[float, list[tuple[tuple, tuple]]]:
    """`_solutions` between the shapes of `xs` and `ys` (each `(shape, box)`,
    the box holding its shape), measuring only those whose boxes lie within
    a reach of the other side's: first `_NEAR` (a planet against the few ring
    teeth beside it, not all 42). A box's distance is a lower bound on its
    shape's, so a distance found within the reach is exact (every shape left
    out is further); one found beyond it is measured again over the shapes
    within it, which then hold every closer pair; a reach that holds none
    doubles from the boxes' own distance. Never the whole solids (2.55s for a
    planet 2mm off a ring's teeth, against 0.12s near them)."""
    if not xs or not ys:
        raise _KernelFailure("nothing to measure")
    reach = _NEAR
    while True:
        around_x = _union(xs)
        near_y = [(s, b) for s, b in ys if b.Distance(around_x) <= reach]
        around_y = _union(near_y)
        near_x = [(s, b) for s, b in xs if near_y and b.Distance(around_y) <= reach]
        if near_x and near_y:
            value, pairs = _solutions(_compound(s for s, _ in near_x), _compound(s for s, _ in near_y))
            if value <= reach:
                return value, pairs
            reach = value
        else:
            reach = 2 * max(reach, around_x.Distance(_union(ys)))
```

`_Unit.at` returns the moved shape first, which nothing reads now: drop it, so `at` returns `([(face, box)],
points, origin)`, as `distance` above unpacks it:

```python
    def at(self, trsf: gp_Trsf | None):
        """`([(face, box)], points, origin)` moved by `trsf` (None: as
        placed); a box moved is the box of the moved box, so it still holds
        its face."""
        if trsf is None:
            return self.faces, self.points, self.origin
        loc = TopLoc_Location(trsf)
        return ([(f.Moved(loc), b.Transformed(trsf)) for f, b in self.faces],
                [p.Transformed(trsf) for p in self.points], self.origin.Transformed(trsf))
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest -q tests/kernel/test_rigid_sweep.py tests/mech/test_turns.py tests/mech/test_planetary.py`
Expected: PASS (the existing pair tests measure 20mm apart, beyond `_NEAR`: they now run the widening path)

- [ ] **Step 5: Compare against the base and time the cliff**

```bash
uv run python tools/quiet.py tools/compare_builds.py dump "$S/p13.json"
uv run python tools/compare_builds.py compare "$S/base.json" "$S/p13.json"
```

Expected: `0 differ`. If locations differ (the order OCCT lists equal closest pairs in), re-run with
`--ignore-location`, open the differing build's checks in both dumps and confirm each moved location is another
closest point (its distance to both bodies equal to the measured value within 1e-6); record that in the commit
message.

Then time the case the fallback hit: a planet moved 2mm off the ring (toward the sun; `planets[0]` sits at
x = 16.6mm), before and after. Save as `$S/cliff.py`:

```python
import time

from OCP.gp import gp_Trsf, gp_Vec

from aicad.kernel.measure import _Unit
from aicad.project import build_file

result = build_file("parts/gearbox.py", root="examples/gearbox")
planet, ring = (_Unit(result.built.children[name]) for name in ("planets[0]", "ring"))
away = gp_Trsf()
away.SetTranslation(gp_Vec(-2, 0, 0))
start = time.perf_counter()
value, _ = planet.distance(ring, away)
print(f"{value:.6f}mm in {time.perf_counter() - start:.2f}s")
```

Run `uv run python $S/cliff.py` and `PYTHONPATH="$S/base/src" uv run python $S/cliff.py`. Expected: the same
distance (to 1e-6), about 0.15s here against about 2.6s at the base.

- [ ] **Step 6: Commit**

```bash
git add src/aicad/kernel/measure.py tests/kernel/test_rigid_sweep.py
git commit -m "Distances between units widen their near-face filter exactly instead of falling back to the whole solids: a distance found beyond the reach is measured again over the faces within it (a box's distance is a lower bound), and a reach holding no face doubles from the boxes' distance; a planet 2mm off a ring 2.6s to <0.2s; face boxes from geometry alone, so each holds its face

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: P12, prism pairs measured across their axis

Gears are prisms: every face is either an end (a plane square to the axis, at one of two heights) or swept along the
axis (a plane, cylinder or surface of extrusion parallel to it); `examples/gearbox` checked: sun, planets and ring
all are, with ends at 0 and 6mm; the carrier (three end heights) is not. Two prisms on parallel axes whose height
ranges overlap are as far apart as their sections, and a rigid sweep's motions turn about and shift across the
checking part's z axis, so the distance between their top ends' edges, brought into one plane, is the distance
(0.0072s against 0.12s per step, equal to 2e-8 on the gearbox). Anything else keeps Task 2's face path.

**Files:**
- Modify: `src/aicad/kernel/measure.py` (`_Unit`, `_part_distance`, `_parted_by_slack`, `sweep_samples`; new `_Prism`,
  `_prism`, `_planar_about`, `_moved`, `_node_axis`)
- Test: `tests/kernel/test_rigid_sweep.py`

**Interfaces:**
- Consumes: `_nearest(xs, ys)` from Task 2.
- Produces: `_Unit.distance(other, mine=None, theirs=None, axis=None)`: with `axis` (a unit 3-tuple, world), a prism
  pair moved across it is measured on its ends' edges; `_planar_about(trsf: gp_Trsf | None, axis) -> bool`.

- [ ] **Step 1: Write the failing tests** (append to `tests/kernel/test_rigid_sweep.py`)

```python
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec

from aicad.kernel import measure

Z = (0.0, 0.0, 1.0)


def test_prisms_are_measured_across_their_axis(monkeypatch):
    """Blocks are prisms along z: every sample of the sweep is read on their
    ends' edges, and equals what their faces read."""
    result = build(Pair())
    node = result.built
    across = []
    real = measure._Unit._across
    monkeypatch.setattr(measure._Unit, "_across", lambda *a: across.append(1) or real(*a))
    got = [s.distance for s in sweep_samples(node, _sweep(node.part))]
    assert got == pytest.approx([20.0, 10.0, 0.0, math.hypot(20, 20)], abs=1e-9)
    assert len(across) >= 4
    a, b = (measure._Unit(node.children[n]) for n in ("a", "b"))
    assert a.distance(b, axis=Z)[0] == pytest.approx(a.distance(b)[0], abs=1e-9)


class Stepped(Part):
    """A slab with a post: ends at three heights, so not one prism."""

    def build(self):
        self.slab = Box(40 * mm, 40 * mm, 2 * mm)
        self.post = Box(4 * mm, 4 * mm, 20 * mm).on(self.slab.top)


class Over(Assembly):
    def build(self):
        self.stand = Stepped().at(0 * mm, 0 * mm)
        self.block = Block().at(15 * mm, 0 * mm, 3 * mm)  # 1mm above the slab, 8mm from the post


def test_a_part_that_is_not_one_prism_is_measured_on_its_faces():
    result = build(Over())
    stand, block = (measure._Unit(result.built.children[n]) for n in ("stand", "block"))
    assert stand.prism(Z) is None and block.prism(Z) is not None
    assert stand.distance(block, axis=Z)[0] == pytest.approx(1.0, abs=1e-9)


class Stack(Assembly):
    def build(self):
        self.low = Block().at(0 * mm, 0 * mm)
        self.high = Block().at(0 * mm, 0 * mm, 15 * mm)  # 5mm above: no height in common


def test_prisms_one_above_the_other_are_measured_on_their_faces():
    result = build(Stack())
    low, high = (measure._Unit(result.built.children[n]) for n in ("low", "high"))
    assert low._across(high, None, None, Z) is None
    assert low.distance(high, axis=Z)[0] == pytest.approx(5.0, abs=1e-9)


def test_only_motions_across_the_axis_keep_heights():
    turn = gp_Trsf()
    turn.SetRotation(gp_Ax1(gp_Pnt(5, 5, 0), gp_Dir(0, 0, 1)), 0.7)
    tilt = gp_Trsf()
    tilt.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(1, 0, 0)), 0.1)
    lift, slide = gp_Trsf(), gp_Trsf()
    lift.SetTranslation(gp_Vec(0, 0, 1))
    slide.SetTranslation(gp_Vec(3, -2, 0))
    assert measure._planar_about(None, Z) and measure._planar_about(turn, Z) and measure._planar_about(slide, Z)
    assert not measure._planar_about(tilt, Z) and not measure._planar_about(lift, Z)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest -q tests/kernel/test_rigid_sweep.py -k "axis or prism or heights"`
Expected: FAIL (`_Unit` has no `_across` / `prism`; `distance` takes no `axis`)

- [ ] **Step 3: Implement** in `src/aicad/kernel/measure.py`

Imports to add: `from OCP.BRepAdaptor import BRepAdaptor_Surface`, `from OCP.GeomAbs import GeomAbs_Cylinder,
GeomAbs_Plane, GeomAbs_SurfaceOfExtrusion`, and `edges_of` to the `aicad.kernel.faces` import.

Add near `_NEAR`:

```python
_PARALLEL = 1 - 1e-12  # |cos| at least this: parallel to an axis
_LEVEL = 1e-9  # mm: two heights along an axis this close are one


@dataclass(frozen=True)
class _Prism:
    """A unit swept along an axis between two ends: its heights along the
    axis (`low`, `high`, as placed) and its top end's edges, each with its
    box (`_prism`)."""

    low: float
    high: float
    edges: tuple


def _height(p, axis) -> float:
    return p.X() * axis[0] + p.Y() * axis[1] + p.Z() * axis[2]


def _prism(shape, axis) -> _Prism | None:
    """`shape` as one prism along `axis`, or None: every face an end (a plane
    square to `axis`) at one of two heights, or swept along it (a plane, a
    cylinder or a surface of extrusion parallel to it), and every vertex at
    one of those heights, so no side stops short of an end. Its sections
    across `axis` are then all one, the top end's."""
    ends = []
    for face in faces_of(shape):
        surface = BRepAdaptor_Surface(face)
        kind = surface.GetType()
        if kind == GeomAbs_Plane:
            along = abs(sum(n * a for n, a in zip(plane_normal(face), axis)))
            if along >= _PARALLEL:
                ends.append((face, _height(surface.Plane().Location(), axis)))
                continue
            if along > 1 - _PARALLEL:
                return None
        elif kind in (GeomAbs_Cylinder, GeomAbs_SurfaceOfExtrusion):
            d = surface.Cylinder().Axis().Direction() if kind == GeomAbs_Cylinder else surface.Direction()
            if abs(d.X() * axis[0] + d.Y() * axis[1] + d.Z() * axis[2]) < _PARALLEL:
                return None
        else:
            return None
    if not ends:
        return None
    low, high = min(h for _, h in ends), max(h for _, h in ends)
    at_end = lambda h: min(abs(h - low), abs(h - high)) <= _LEVEL  # noqa: E731
    if high - low <= _LEVEL or not all(at_end(h) for _, h in ends):
        return None
    if not all(min(abs(_height(BRep_Tool.Pnt_s(v), axis) - low), abs(_height(BRep_Tool.Pnt_s(v), axis) - high))
               <= 1e-6 for v in vertices_of(shape)):
        return None
    edges = []
    for face, h in ends:
        if abs(h - high) <= _LEVEL:
            for edge in edges_of(face):
                box = Bnd_Box()
                BRepBndLib.Add_s(edge, box, False)
                edges.append((edge, box))
    return _Prism(low, high, tuple(edges))


def _planar_about(trsf: gp_Trsf | None, axis) -> bool:
    """Whether `trsf` (None: no motion) keeps every point's height along
    `axis`: it turns about an axis parallel to it, never over, and shifts
    across it (a rigid sweep's motions do; a slack shift between origins at
    different heights does not)."""
    if trsf is None:
        return True
    d = gp_Vec(*axis).Transformed(trsf)
    t = trsf.TranslationPart()
    return (d.X() * axis[0] + d.Y() * axis[1] + d.Z() * axis[2] >= _PARALLEL
            and abs(t.X() * axis[0] + t.Y() * axis[1] + t.Z() * axis[2]) <= _LEVEL)


def _moved(items, trsf: gp_Trsf | None) -> list:
    """`(shape, box)` items moved by `trsf` (None: as they are)."""
    if trsf is None:
        return list(items)
    loc = TopLoc_Location(trsf)
    return [(s.Moved(loc), b.Transformed(trsf)) for s, b in items]


def _node_axis(node: Built) -> tuple:
    """The checking part's own z axis in world: what its motions turn about."""
    z = gp_Vec(0, 0, 1) if node.placement is None else gp_Vec(0, 0, 1).Transformed(node.placement)
    return (z.X(), z.Y(), z.Z())
```

In `_Unit.__init__` add `self._prisms: dict = {}` and these methods (replace `distance` again):

```python
    def prism(self, axis) -> _Prism | None:
        """`_prism` of the unit as placed, along `axis`, made once per axis."""
        key = tuple(round(c, 12) for c in axis)
        if key not in self._prisms:
            self._prisms[key] = _prism(self.shape, axis)
        return self._prisms[key]

    def _across(self, other: "_Unit", mine, theirs, axis):
        """`_nearest` of two prisms along `axis` moved across it, between
        their top ends' edges brought into one plane (their sections are
        the same at every height they share), with the closest points put
        halfway up the heights they share; None when they are not such a
        pair: not both prisms, a motion that changes heights, or no height in
        common (one above the other)."""
        px, py = self.prism(axis), other.prism(axis)
        if px is None or py is None or not (_planar_about(mine, axis) and _planar_about(theirs, axis)):
            return None
        low, high = max(px.low, py.low), min(px.high, py.high)
        if high - low <= _EPS:
            return None
        lift = gp_Trsf()
        lift.SetTranslation(gp_Vec(*(c * (px.high - py.high) for c in axis)))
        value, pairs = _nearest(_moved(px.edges, mine), _moved(py.edges, lift if theirs is None else
                                                                   lift.Multiplied(theirs)))
        drop = (low + high) / 2 - px.high
        return value, [tuple(tuple(c + drop * a for c, a in zip(p, axis)) for p in pair) for pair in pairs]

    def distance(self, other: "_Unit", mine: gp_Trsf | None = None, theirs: gp_Trsf | None = None, axis=None):
        """`_solutions` of the two units, each moved (None: as placed): with
        `axis`, a prism pair moved across it on its ends' edges (`_across`:
        a gear's teeth, 17 times faster), else between only the faces near
        each other (`_nearest`); both exact. A unit wholly inside the other
        (no faces touching, whatever their distance;
        `BRepExtrema_DistShapeShape` reads the gap between their faces) is
        0."""
        found = None if axis is None else self._across(other, mine, theirs, axis)
        if found is None:
            fx, points_x, _ = self.at(mine)
            fy, points_y, _ = other.at(theirs)
            found = _nearest(fx, fy)
        else:
            points_x = self.points if mine is None else [p.Transformed(mine) for p in self.points]
            points_y = other.points if theirs is None else [p.Transformed(theirs) for p in other.points]
        value, pairs = found
        if value > _EPS and (other.holds(points_x, theirs) or self.holds(points_y, mine)):
            value = 0.0
        return value, pairs
```

Pass the axis from the callers:
- `_part_distance`: `axis = _node_axis(node)` once; `ux.distance(uy, axis=axis)`; `_parted_by_slack(ux, uy, None,
  None, decl.slack.value, _EPS, axis)`.
- `sweep_samples`: `axis = _node_axis(node)` once; `ux.distance(uy, tx, ty, axis)`; `_parted_by_slack(ux, uy, tx, ty,
  decl.slack.value, decl.clear.value, axis)`.
- `_parted_by_slack(..., clear: float, axis=None)`: `ux.distance(uy, tx, shift if ty is None else
  shift.Multiplied(ty), axis)[0]`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest -q tests/kernel/test_rigid_sweep.py tests/mech`
Expected: PASS

- [ ] **Step 5: Compare against the base**

```bash
AICAD_TIMING=1 uv run aicad build examples/gearbox/parts/gearbox.py --timeout 0 2>&1 | grep -E "check\.(distance|RigidSweep|PartDistance)"
uv run python tools/quiet.py tools/compare_builds.py dump "$S/p12.json"
uv run python tools/compare_builds.py compare "$S/base.json" "$S/p12.json" --ignore-location
```

Expected: `check.RigidSweep` total about 1.5s (was ~5s at the base); compare `0 differ`. Then without
`--ignore-location`: only the gearbox and G1 probe builds may differ, only in checks named by `meshes`/`turns`; for
each differing location, its x and y must match the base's within 1e-6 and its z must be the middle of the gears'
shared height (3.0 on both). Write a three-line script reading both JSON files to show that, and paste its output
in the commit message.

- [ ] **Step 6: Commit**

```bash
git add src/aicad/kernel/measure.py tests/kernel/test_rigid_sweep.py
git commit -m "Rigid sweeps and part distances measure prism pairs across their axis: two prisms on the checking part's z axis whose heights overlap are as far apart as their sections, read between their top ends' edges in one plane (0.007s against 0.12s a step); any other pair, motion or height keeps the face path; the gearbox's sweep ~5s to ~1.5s, every verdict the same, its closest points now reported halfway up the gears

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 4: P11 audit, does glue ever read a defect differently?

`ops._require_sound` (`src/aicad/kernel/ops.py`) judges a guarded cut by `vol(after ∩ tool)` and a fuse by
`vol(tool − after)`, the defect boolean: 3.6s on the gearbox ring's cut, the costliest call in the build. A sound
result meets its tool only along shared faces, which OCCT's `BOPAlgo_GlueShift` intersects about 6x faster; glue is
documented valid only where shapes meet by coincidence, and a defect is real overlap, so a glued reading could miss
one. This task adds a developer audit and runs it; Task 5 adopts glue only if the audit's gate passes.

**Files:**
- Modify: `src/aicad/kernel/ops.py` (`_require_sound`; new `_glued`, `_defect_volume`, `GUARD_GLUE`, `AUDIT_ENV`)
- Test: `tests/kernel/test_boolean_guards.py`

**Interfaces:**
- Produces: `GUARD_GLUE: bool` (False in this task), `_glued(op_class, a, b)` (a built glued boolean),
  `_defect_volume(op_class, a, b, noise: float, feature, what: str) -> float`; env `AICAD_GUARD_AUDIT=<path>`
  appends one JSON line per defect reading: `{"what", "glued", "unglued", "noise", "glued_s", "unglued_s"}`
  (`glued` null when the glued boolean did not finish).

- [ ] **Step 1: Write the failing tests** (append to `tests/kernel/test_boolean_guards.py`)

```python
import json


@pytest.mark.parametrize("glue", [False, True])
def test_injected_defects_are_read_glued_or_not(glue, monkeypatch):
    """The membrane and the void of the tests above, an island left inside a
    through cut, and a sliver along the tool's wall are refused with glue on
    or off: glue alone never passes a defect (`_defect_volume`)."""
    monkeypatch.setattr(ops, "GUARD_GLUE", glue)
    plate = box("plate", 100, 100, 10)
    tool = box("tool", 20, 20, 30, at=(40, 40, -10))
    good = BRepAlgoAPI_Cut(plate.shape, tool.shape).Shape()
    ops._require_sound(plate.shape, tool.shape, good, "f", "cut")
    island = BRepAlgoAPI_Fuse(good, box("island", 2, 2, 2, at=(49, 49, 4)).shape).Shape()
    sliver = BRepAlgoAPI_Fuse(good, box("sliver", 0.05, 20, 10, at=(40, 40, 0)).shape).Shape()
    for bad in (island, sliver):
        with pytest.raises(KernelOpError) as exc:
            ops._require_sound(plate.shape, tool.shape, bad, "f", "cut")
        assert exc.value.code == "feature-failed"


def test_the_audit_reads_every_defect_both_ways(tmp_path, monkeypatch):
    out = tmp_path / "audit.jsonl"
    monkeypatch.setenv("AICAD_GUARD_AUDIT", str(out))
    plate = box("plate", 100, 100, 10)
    tool = box("tool", 20, 20, 30, at=(40, 40, -10))
    ops._require_sound(plate.shape, tool.shape, BRepAlgoAPI_Cut(plate.shape, tool.shape).Shape(), "f", "cut")
    [row] = [json.loads(line) for line in out.read_text().splitlines()]
    assert row["what"] == "cut" and row["glued"] == pytest.approx(0.0, abs=1e-9) == row["unglued"]
    assert row["noise"] > 0 and row["glued_s"] >= 0 and row["unglued_s"] >= 0
```

Also run the existing `test_a_membrane_left_across_a_through_cut_is_refused` and
`test_a_void_in_what_a_fuse_adds_is_refused` with glue on (Step 4 below).

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest -q tests/kernel/test_boolean_guards.py -k "glued or audit"`
Expected: FAIL (`ops` has no `GUARD_GLUE`; no audit file written)

- [ ] **Step 3: Implement** in `src/aicad/kernel/ops.py`

Imports to add: `import json`, `import os`, `import time`, and `BOPAlgo_GlueEnum` to the `OCP.BOPAlgo` import.

After `_intersected`:

```python
# The defect boolean glued (`BOPAlgo_GlueShift`): a sound result meets its tool only along shared faces, which glue
# intersects ~6x faster (a gear ring's cut: 3.6s to 0.6s). Off until the audit (`AUDIT_ENV`) shows glue never reads a
# defect differently (docs/superpowers/plans/2026-10-08-aicad-kernel-perf-2.md, Task 4; OCCT-041).
GUARD_GLUE = False
AUDIT_ENV = "AICAD_GUARD_AUDIT"  # developer: a path; each defect is read glued and unglued, both appended as JSON


def _glued(op_class, a, b):
    """`op_class` (`BRepAlgoAPI_Common` or `BRepAlgoAPI_Cut`) of `a` and `b`,
    glued, built."""
    arguments, tools = List_TopoDS_Shape(), List_TopoDS_Shape()
    arguments.Append(a)
    tools.Append(b)
    op = op_class()
    op.SetArguments(arguments)
    op.SetTools(tools)
    op.SetGlue(BOPAlgo_GlueEnum.BOPAlgo_GlueShift)
    op.Build()
    return op


def _defect_volume(op_class, a, b, noise: float, feature: Hashable, what: str) -> float:
    """The volume of `op_class(a, b)`, a guarded boolean's defect. With
    `GUARD_GLUE`, read glued first, and a glued reading above `noise` (or a
    glued boolean that did not finish) is read again unglued, which stands:
    glue alone never refuses a result. With `AUDIT_ENV` set, both are read
    and appended to its file."""
    audit = os.environ.get(AUDIT_ENV)
    if not GUARD_GLUE and not audit:
        return _measured(op_class(a, b), feature, what)
    start = time.perf_counter()
    op = _glued(op_class, a, b)
    glued = _guard_volume(op.Shape()) if op.IsDone() else None
    glued_s = time.perf_counter() - start
    if GUARD_GLUE and not audit and glued is not None and glued <= noise:
        return glued
    start = time.perf_counter()
    unglued = _measured(op_class(a, b), feature, what)
    if audit:
        try:
            with open(audit, "a", encoding="utf-8") as f:
                f.write(json.dumps({"what": what, "glued": glued, "unglued": unglued, "noise": noise,
                                    "glued_s": round(glued_s, 4),
                                    "unglued_s": round(time.perf_counter() - start, 4)}) + "\n")
        except OSError:
            pass
    return unglued
```

In `_require_sound`, read the material first, then the defect against the noise:

```python
    _require_within(before, tool, after, feature, what)
    tool_volume = _guard_volume(tool)
    material = (_cut_volume(tool, before, feature, what, pave) if what == "fuse"
                else _common_volume(before, tool, feature, what, pave))
    effect_noise = _noise(tool_volume)
    noise = _noise(material) if material > effect_noise else effect_noise
    defect = (_defect_volume(BRepAlgoAPI_Cut, tool, after, noise, feature, what) if what == "fuse"
              else _defect_volume(BRepAlgoAPI_Common, after, tool, noise, feature, what))
```

(the rest of `_require_sound`, from `if what == "fuse" and defect > noise:` on, is unchanged).

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest -q tests/kernel/test_boolean_guards.py`
Then with glue forced on for the whole file (a throwaway `conftest`-free way):
`uv run python -c "import aicad.kernel.ops as o; o.GUARD_GLUE = True; import pytest, sys; sys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', 'tests/kernel/test_boolean_guards.py']))"`
Expected: PASS both times.

- [ ] **Step 5: Commit the audit**

```bash
git add src/aicad/kernel/ops.py tests/kernel/test_boolean_guards.py
git commit -m "The guard's defect boolean can be read glued (GUARD_GLUE, off) and audited: AICAD_GUARD_AUDIT=<path> reads every defect glued and unglued and appends both; a glued reading above the noise is always read again unglued, so glue alone never refuses

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

- [ ] **Step 6: Run the audit** (one at a time; nothing else heavy running)

```bash
export AICAD_GUARD_AUDIT="$S/audit.jsonl"
uv run python tools/quiet.py tools/compare_builds.py dump "$S/audit-corpus.json"
uv run pytest -q -p no:cacheprovider tests/kernel
uv run pytest -q -p no:cacheprovider tests/kernel/test_fuzz_ops.py -k random --hypothesis-profile=fuzz
unset AICAD_GUARD_AUDIT
```

The fuzz run (1000 random programs, workers isolated) takes about an hour: start it in the background and leave the
laptop otherwise idle.

- [ ] **Step 7: Judge the gate** with this script (save as `$S/gate.py`, run `uv run python $S/gate.py
  $S/audit.jsonl`):

```python
import json, sys
rows = [json.loads(line) for line in open(sys.argv[1])]
disagree = [r for r in rows if r["glued"] is None or (r["glued"] <= r["noise"]) != (r["unglued"] <= r["noise"])]
missed = [r for r in disagree if r["glued"] is not None and r["glued"] <= r["noise"] < r["unglued"]]
off = max((abs(r["glued"] - r["unglued"]) / max(r["noise"], 1e-12) for r in rows if r["glued"] is not None), default=0)
saved = sum(r["unglued_s"] for r in rows) - sum(r["glued_s"] for r in rows)
print(f"{len(rows)} readings; {len(disagree)} verdicts differ, {len(missed)} defects glue missed; "
      f"worst |glued - unglued| {off:.3g} of the noise; glue saves {saved:.1f}s")
```

**Gate: adopt glue (Task 5) only if `defects glue missed` is 0 across all of Step 6.** A row where glue read a defect
the unglued boolean did not is harmless (it is read again unglued) but report the count. If any defect was missed,
stop: leave `GUARD_GLUE = False`, skip Task 5, and write OCCT-041 (Task 5 Step 3) with status `open` and the missed
rows as its trigger; tell the user.

---

### Task 5: P11 adopt glue (only if Task 4's gate passed)

**Files:**
- Modify: `src/aicad/kernel/ops.py` (`GUARD_GLUE = True`, its comment)
- Modify: `docs/superpowers/occt-issues.md` (OCCT-041 in section G, an index row)
- Test: `tests/kernel/test_boolean_guards.py`

- [ ] **Step 1: Write the failing test**

```python
def test_the_defect_boolean_is_glued():
    """Adopted after the audit (plans/2026-10-08-aicad-kernel-perf-2.md Task 4): see OCCT-041."""
    assert ops.GUARD_GLUE is True
```

- [ ] **Step 2: Run it to verify it fails** — `uv run pytest -q tests/kernel/test_boolean_guards.py -k glued`;
  Expected: FAIL (`assert False is True`)

- [ ] **Step 3: Flip it and record why.** Set `GUARD_GLUE = True` and change its comment's last sentence to: `The
  audit (... Task 4) read N defects both ways across the corpus, the kernel tests and 1000 fuzz programs with no
  defect missed (OCCT-041).` (N from the gate's output). Add OCCT-041 to `docs/superpowers/occt-issues.md`, section
  G, using every field of the catalog's template:

```markdown
### OCCT-041: the defect boolean is slow on shapes that share faces; glue reads it ~6x faster

- **Operation / API:** `BRepAlgoAPI_Common` / `BRepAlgoAPI_Cut` with `SetGlue(BOPAlgo_GlueShift)`, in
  `ops._defect_volume` (the guard's `vol(after ∩ tool)` / `vol(tool − after)`).
- **Class:** precision (performance; glue is documented valid only for shapes meeting by coincidence).
- **Symptom:** the unglued defect boolean of a gear ring's cut took 3.6s, the most of any call in a gearbox build;
  glued 0.61s, the same reading.
- **Trigger:** `examples/gearbox` (the ring's toothed cut); measured in
  `docs/superpowers/research/2026-10-08-performance-review.md` P11.
- **Cause:** a sound result's walls are pieces of the tool's faces: coincident faces are OCCT's slowest boolean case.
- **aicad's handling:** `ops.GUARD_GLUE`: read glued; a glued reading above the noise, or a glued boolean that does not
  finish, is read again unglued and that stands, so glue never refuses alone. Adopted after an audit
  (`AICAD_GUARD_AUDIT`) of <N> readings over the corpus, `tests/kernel` and 1000 fuzz programs: no defect missed.
  Re-run the audit (plan Task 4 Steps 6–7) on any OCCT upgrade.
- **Status:** handled.
- **Found:** performance review round 2 (2026-10-08).
- **Upstream:** not a defect.
```

  and the index row `| OCCT-041 | Defect boolean slow on coincident faces; glue ~6x faster | precision | handled |`.

- [ ] **Step 4: Run tests** — `uv run pytest -q tests/kernel/test_boolean_guards.py tests/kernel/test_fuzz_ops.py`;
  Expected: PASS. Then compare: `uv run python tools/quiet.py tools/compare_builds.py dump "$S/p11.json" && uv run
  python tools/compare_builds.py compare "$S/p12.json" "$S/p11.json"`; Expected: `0 differ`, the gearbox ~2.5s
  faster.

- [ ] **Step 5: Commit**

```bash
git add src/aicad/kernel/ops.py docs/superpowers/occt-issues.md tests/kernel/test_boolean_guards.py
git commit -m "The guard's defect boolean is read glued (OCCT-041): after an audit of <N> readings (corpus, kernel tests, 1000 fuzz programs) with no defect missed; a reading above the noise is still read unglued; the gearbox ring's cut 3.6s to ~0.6s

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 6: Verify and record

**Files:**
- Modify: `docs/superpowers/research/2026-10-08-performance-review.md` (the "Done on this branch" table: P11–P13
  rows with the measured numbers, and "Still open" without them)

- [ ] **Step 1:** Full suite once: `uv run pytest -q -p no:cacheprovider` — Expected: all pass (2 skips).
- [ ] **Step 2:** Final compare: `uv run python tools/compare_builds.py compare "$S/base.json" "$S/p11.json"
  --ignore-location` (or `$S/p12.json` if Task 5 was skipped) — Expected: `0 differ`; copy its last line (totals)
  into the review's table.
- [ ] **Step 3:** Remove the base checkout: `git worktree remove "$S/base"`; check no stray processes:
  `ps -eo pid,command | grep -E "[a]icad|[p]ytest"` (kill only your own).
- [ ] **Step 4: Commit**

```bash
git add docs/superpowers/research/2026-10-08-performance-review.md
git commit -m "Performance review: round 2 measured (P11-P13)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```
