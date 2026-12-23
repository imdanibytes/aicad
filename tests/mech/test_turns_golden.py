"""E1 task 1: the golden harness, the identity oracle for the `mech.turns_ok` refactor (plan
 §3 task 1).

Every `turns_ok` an example (or a probe fixture) declares is collected without building any geometry: each root is
recorded (`aicad.project.recorded`, its `build()` run, no solids), every part of its tree has its `checks()` called
the way `kernel.measure.run._declare` does (under `_CHECKING`, so `short_name` reads as in a build), and each
`RigidSweep`/`Swept` it yields is fingerprinted into plain JSON: every dataclass field; parts and ports by path;
motions with floats rounded to 1e-9; `between(t)` at each of `ts` and at 0.37; `resolve({part: +1})` and
`resolve({part: -1})` fingerprinted again; a grid's slides and each line's samples. A callable the fingerprint does not
evaluate is recorded by its qualname (`between`: by its own name, `at`). The checks themselves never run.

The test compares the fingerprints with `tests/mech/golden/turns_decls.json.gz` and, on a mismatch, names the target,
the declaration (its index, check name and source line) and the first differing fields by their JSON path.

Re-record (only on purpose: the golden is recorded on the code before E1 changes anything):

    uv run python -m tests.mech.test_turns_golden --record
    AICAD_RECORD_GOLDEN=1 uv run pytest tests/mech/test_turns_golden.py
"""
import dataclasses
import gzip
import json
import math
import os
import re
import sys
from enum import Enum
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
GOLDEN = Path(__file__).resolve().parent / "golden" / "turns_decls.json.gz"

# (key, project root relative to the repo, target): every root whose tree declares a `turns_ok`
TARGETS = [
    ("chair", "examples/chair", "parts/chair.py"),
    ("gearbox", "examples/gearbox", "parts/gearbox.py"),
    ("plotter", "examples/plotter", "parts/plotter.py"),
    ("plotter_axis", "examples/plotter_axis", "parts/axis.py"),
    ("reducer", "examples/reducer", "parts/reducer.py"),
    ("router", "examples/router", "parts/router.py"),
    ("weak_router", "examples/router", "variants/weak_router.py"),
    ("slide", "examples/slide", "parts/slide.py"),
    ("stage", "examples/stage", "parts/stage.py"),
    ("vise", "examples/vise", "parts/vise.py"),
    ("plotter_probe", "tests/fixtures/plotter_probe", "parts/plotter.py"),
    ("plotter_probe2", "tests/fixtures/plotter_probe2", "parts/plotter.py"),
    ("plotter_probe2_nplotter", "tests/fixtures/plotter_probe2", "parts/nplotter.py"),
    ("plotter_probe2_low_flat", "tests/fixtures/plotter_probe2", "parts/low.py:LowFlat"),
    ("plotter_probe2_low_nest", "tests/fixtures/plotter_probe2", "parts/low.py:LowNest"),
    ("skill_slide", "src/aicad/skills/building-mechanisms/example", "parts/slide.py"),
]

# (key, rig class name below): the kinds no example declares, on the suite's own small rigs (`_rigs()`)
RIGS = [
    ("rig_spur_pair", "SpurPair"),
    ("rig_worm_pair", "WormPairRig"),
    ("rig_rack_pair_back", "RackPairBack"),
    ("rig_belt_train", "BeltTrain"),
    ("rig_belt_train_under", "BeltTrainUnder"),
    ("rig_belt_train_nested", "BeltTrainNested"),
]

PLACES = 9  # floats rounded to 1e-9
T_EXTRA = 0.37  # `between` is read at each of `ts` and here, off every step
MAX_DEPTH = 12


# --- fingerprints ---------------------------------------------------------------------------------------------------


def _num(x: float):
    if math.isnan(x) or math.isinf(x):
        return repr(x)
    r = round(float(x), PLACES)
    return 0.0 if r == 0 else r


def _source(text):
    """A `file.py:LINE` source relative to the repo (an absolute path differs between checkouts); one in this file
    (a rig's, below) is `<harness>`, so editing the harness never moves the golden."""
    if isinstance(text, str) and text.startswith(str(REPO)):
        if text.startswith((__file__ + ":", str(Path(__file__).resolve()) + ":")):
            return "<harness>"
        return os.path.relpath(text, REPO)
    return text


def _qualname(obj) -> str:
    return getattr(obj, "__qualname__", None) or type(obj).__qualname__


class _Printer:
    """Fingerprints one declaration: `fp(obj)` gives plain JSON; parts, ports and motions by value, never id()."""

    def __init__(self):
        self.stack: set[int] = set()

    def fp(self, obj, depth: int = 0):
        from aicad.core.part import Part, PartPattern, Port
        from aicad.core.units import Quantity

        if obj is None or isinstance(obj, (bool, str)):
            return _source(obj) if isinstance(obj, str) else obj
        if isinstance(obj, int):
            return obj
        if isinstance(obj, float):
            return _num(obj)
        if isinstance(obj, Enum):
            return {"enum": f"{type(obj).__qualname__}.{obj.name}"}
        if isinstance(obj, Quantity):
            return {"q": _num(obj.value), "dim": obj.dim}
        if isinstance(obj, Part):
            return {"part": obj.path}
        if isinstance(obj, PartPattern):
            return {"pattern": obj.path}
        if isinstance(obj, Port):
            owner = getattr(obj, "part", None) or getattr(obj, "owner", None)
            return {"port": f"{getattr(owner, 'path', '?')}:{getattr(obj, 'name', '?')}"}
        if hasattr(obj, "tolist") and hasattr(obj, "dtype"):  # numpy
            return self.fp(obj.tolist(), depth)
        if depth > MAX_DEPTH:
            return {"deep": _qualname(obj)}
        if isinstance(obj, (tuple, list)):
            return [self.fp(x, depth + 1) for x in obj]
        if isinstance(obj, (set, frozenset)):
            items = [self.fp(x, depth + 1) for x in obj]
            return {"set": sorted(items, key=lambda x: json.dumps(x, sort_keys=True))}
        if isinstance(obj, dict):
            items = [[self.fp(k, depth + 1), self.fp(v, depth + 1)] for k, v in obj.items()]
            return {"dict": items}
        if isinstance(obj, type):
            return {"type": obj.__qualname__}
        if id(obj) in self.stack:
            return {"cycle": _qualname(obj)}
        self.stack.add(id(obj))
        try:
            if dataclasses.is_dataclass(obj):
                return self._dataclass(obj, depth)
            if callable(obj) and (not hasattr(obj, "__dict__") or hasattr(obj, "__code__") or hasattr(obj, "__func__")):
                return {"callable": _qualname(obj)}  # a function or method the fingerprint does not evaluate
            state = getattr(obj, "__dict__", None)
            if state is None:
                return {"opaque": _qualname(obj), "repr": repr(obj)}
            return {"object": type(obj).__qualname__,
                    **{k: self.fp(v, depth + 1) for k, v in sorted(state.items()) if not k.startswith("__")}}
        finally:
            self.stack.discard(id(obj))

    def _dataclass(self, obj, depth: int):
        from aicad.checks import RigidSweep, Swept

        out = {"type": type(obj).__qualname__}
        for f in dataclasses.fields(obj):
            value = getattr(obj, f.name)
            if f.name == "function":
                out[f.name] = value
            elif isinstance(obj, RigidSweep) and f.name in ("between", "resolve", "grid"):
                out[f.name] = getattr(self, f"_{f.name}")(obj, value, depth)
            elif f.name == "joints":  # the motion by its name: what it does is in `between`, and it holds memos by id()
                out[f.name] = [[reading, type(motion).__qualname__, motion.name] for reading, motion in value]
            elif isinstance(obj, Swept) and f.name == "sweeps":
                out[f.name] = [self.fp(s, depth + 1) for s in value]
            else:
                out[f.name] = self.fp(value, depth + 1)
        return out

    def _between(self, decl, between, depth):
        if between is None:
            return None
        ts = sorted({*(float(t) for t in decl.ts), T_EXTRA})
        # the step function by its own name only ("at"): where it is defined (a builder's locals) is no part of the
        # declaration, and E1 (c) moves the builders' steps into one builder
        return {"callable": _qualname(between).rsplit(".", 1)[-1],
                "at": [[_num(t), self.fp(between(t), depth + 1)] for t in ts]}

    def _resolve(self, decl, resolve, depth):
        from aicad.errors import AicadError

        if resolve is None:
            return None
        parts = list(dict.fromkeys(link[4] for link in decl.belt_links))
        out = {"callable": _qualname(resolve)}
        for sign in (1, -1):  # one sign may run the slide off its range: that refusal is recorded, word for word
            try:
                out[str(sign)] = self.fp(resolve({p: sign for p in parts}), depth + 1)
            except AicadError as err:
                out[str(sign)] = {"refused": type(err).__qualname__, "code": err.code, "message": str(err)}
        return out

    def _grid(self, decl, grid, depth):
        if grid is None:
            return None
        out = {"type": type(grid).__qualname__,
               "n": grid.n, "skip": self.fp(grid.skip, depth + 1),
               "slides": [self._slide(s, depth + 1) for s in grid.slides],
               "others": [self._slide(s, depth + 1) for s in grid.others],
               "bent": self.fp(grid.bent, depth + 1), "rigid": self.fp(grid.rigid, depth + 1)}
        units = [u for pair in decl.pairs for u in pair]
        units = list({id(u): u for u in units}.values())
        out["moves"] = [[self.fp(u), [_num(grid.moves(u, i)) for i in range(len(grid.slides))]] for u in units]
        lines = []
        for k in range(len(grid.slides)):
            rest = [s for i, s in enumerate(grid.slides) if i != k]
            for where in ("at", "lo", "hi"):
                ps = tuple(getattr(s, where) for s in rest)
                at, ts, span = grid.line(k, ps)
                samples = sorted({*ts, T_EXTRA})
                lines.append({"k": k, "others": where, "ts": self.fp(ts), "span": _num(span),
                              "at": [[_num(t), self.fp(at(t), depth + 1)] for t in samples]})
        out["lines"] = lines
        return out

    def _slide(self, s, depth):
        out = self.fp(s, depth)
        if isinstance(out, dict):
            out["repr"] = repr(s)
        return out


def fingerprint(decl) -> dict:
    return _Printer().fp(decl)


# --- collecting -----------------------------------------------------------------------------------------------------


def _parts(part):
    """`part` and every part below it, in the recorded tree's order (a pattern's instances each)."""
    from aicad.core.part import PartPattern

    yield part
    for child in part.children.values():
        if isinstance(child, PartPattern):
            for inst in child.instances:
                yield from _parts(inst)
        else:
            yield from _parts(child)


def collect(root: str, target: str) -> list[dict]:
    """Every `RigidSweep`/`Swept` the tree of `target` declares, fingerprinted, in tree order."""
    from aicad.project import recorded

    with recorded(target, root=REPO / root) as top:
        return _collected(top)


def _collected(top) -> list[dict]:
    """`top`'s tree's sweeps: each part's `checks()` called as `kernel.measure.run._declare` calls it."""
    from aicad.checks import _CHECKING, RigidSweep, Swept
    from aicad.core.declaration import Declaration

    out = []
    for part in _parts(top):
        token = _CHECKING.set(part)
        try:
            declared = part.checks()
            if declared is None:
                continue
            if isinstance(declared, Declaration):
                declared = [declared]
            items = iter(declared)
            index = 0
            while True:
                try:
                    decl = next(items)
                except StopIteration:
                    break
                except Exception as err:  # noqa: BLE001 - a checks() that needs the model: noted, never hidden
                    out.append({"part": part.path, "error": f"{type(err).__name__}: {err}"[:300]})
                    break
                index += 1
                if isinstance(decl, (RigidSweep, Swept)):
                    out.append({"part": part.path, "index": index - 1, "label": decl.label,
                                "decl": fingerprint(decl)})
        finally:
            _CHECKING.reset(token)
    return out


def _rigs() -> dict:
    """The rigs: the pair kinds (`turns_ok(a, b, mesh)`: spur, worm, a rack the other way) and a belt train's deferred
    sweep (`belt_links`, `resolve`), on `tests.mech.test_train`'s and `test_belt_motion`'s assemblies; their checks()
    are this file's, so their sources are `<harness>`."""
    from aicad import Assembly, deg, mm
    from aicad.kits import mech
    from tests.mech.test_belt_motion import Axis, LowPost
    from tests.mech.test_train import DRIVE, RACK, SPUR, Drive, RackDrive, Spur

    class SpurPair(Spur):
        def checks(self):
            yield mech.turns_ok(self.a, self.b, SPUR)

    class WormPairRig(Drive):
        def checks(self):
            yield mech.turns_ok(self.worm, self.wheel, DRIVE, steps=6)

    class RackPairBack(RackDrive):
        def checks(self):
            yield mech.turns_ok(self.pinion, self.rack, RACK, over=-15 * deg)

    class BeltTrain(Axis):
        start = 100 * mm

        def checks(self):
            yield mech.turns_ok(self, mech.Train([(self.belt, self.pulley, self.slide())]), over=360 * deg)

    class BeltTrainUnder(Axis):
        under = True

        def checks(self):
            yield mech.turns_ok(self, mech.Train([(self.belt, self.pulley, self.slide())]), over=50 * mm)

    class Driven90(BeltTrain):
        post = LowPost

    class BeltTrainNested(Assembly):
        def build(self):
            self.axis = Driven90().at(50 * mm, 20 * mm, 0 * mm, turn=90 * deg)

    return {c.__name__: c for c in (SpurPair, WormPairRig, RackPairBack, BeltTrain, BeltTrainUnder, BeltTrainNested)}


def collect_rig(name: str) -> list[dict]:
    from aicad.profile import Profile, using

    with using(Profile()):
        return _collected(_rigs()[name]())


def record_all(keys=None) -> dict:
    out = {key: collect(root, target) for key, root, target in TARGETS if keys is None or key in keys}
    out.update({key: collect_rig(name) for key, name in RIGS if keys is None or key in keys})
    return out


def _load_golden() -> dict:
    with gzip.open(GOLDEN, "rt", encoding="utf-8") as f:
        return json.load(f)


def _write_golden(data: dict) -> None:
    GOLDEN.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, sort_keys=True, indent=1)
    with gzip.GzipFile(GOLDEN, "wb", mtime=0) as f:  # mtime 0: the same data gives the same bytes
        f.write(text.encode())


# --- diffs ----------------------------------------------------------------------------------------------------------


def _diff(a, b, path="", out=None, limit=20):
    out = [] if out is None else out
    if len(out) >= limit:
        return out
    if type(a) is not type(b):
        out.append(f"{path or '/'}: golden {_short(a)} != now {_short(b)}")
    elif isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a:
                out.append(f"{path}/{k}: new field {_short(b[k])}")
            elif k not in b:
                out.append(f"{path}/{k}: field gone (was {_short(a[k])})")
            else:
                _diff(a[k], b[k], f"{path}/{k}", out, limit)
    elif isinstance(a, list):
        if len(a) != len(b):
            out.append(f"{path}: length {len(a)} != {len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            _diff(x, y, f"{path}[{i}]", out, limit)
    elif a != b:
        out.append(f"{path or '/'}: golden {_short(a)} != now {_short(b)}")
    return out


def _short(x) -> str:
    text = json.dumps(x, sort_keys=True)
    return text if len(text) <= 160 else text[:157] + "..."


def explain(key: str, golden: list, now: list) -> str:
    lines = [f"{key}: the turns_ok declarations changed"]
    if len(golden) != len(now):
        lines.append(f"  {len(golden)} declarations recorded, {len(now)} now: "
                     f"golden {[(d.get('part'), d.get('label')) for d in golden]}, "
                     f"now {[(d.get('part'), d.get('label')) for d in now]}")
    for i, (g, n) in enumerate(zip(golden, now)):
        found = _diff(g, n)
        if found:
            source = (g.get("decl") or {}).get("source")
            lines.append(f"  declaration {i}: {g.get('part')} {g.get('label')!r} ({source}):")
            lines += [f"    {d}" for d in found]
    return "\n".join(lines)


# --- the test -------------------------------------------------------------------------------------------------------

RECORDING = os.environ.get("AICAD_RECORD_GOLDEN") == "1"
KEYS = [t[0] for t in TARGETS] + [r[0] for r in RIGS]


@pytest.mark.skipif(not RECORDING, reason="records the golden only with AICAD_RECORD_GOLDEN=1")
def test_record_the_golden():
    _write_golden(json.loads(json.dumps(record_all(), sort_keys=True)))


@pytest.mark.skipif(RECORDING, reason="recording the golden")
@pytest.mark.parametrize("key", KEYS)
def test_turns_declarations_match_the_golden(key):
    now = json.loads(json.dumps(record_all({key})[key], sort_keys=True))  # as stored: tuples as lists
    golden = _load_golden()
    assert key in golden, f"{key} has no golden: record it (AICAD_RECORD_GOLDEN=1)"
    assert now == golden[key], explain(key, golden[key], now)


@pytest.mark.skipif(RECORDING, reason="recording the golden")
def test_the_golden_covers_every_turns_ok_line():
    """Every `yield mech.turns_ok(` line in the targets' projects is the source of a recorded declaration, and every
    key recorded at least one. (A checks() that needs the built model ends where it reads it: the chair's `stands_ok`,
    after its sweeps; that refusal is recorded as an `error` row and compared too.)"""
    golden = _load_golden()
    assert set(golden) == set(KEYS)
    for key, decls in golden.items():
        assert any("decl" in d for d in decls), key
    sources = {d["decl"]["source"] for decls in golden.values() for d in decls if "decl" in d}
    missing = []
    for root in sorted({r for _, r, _ in TARGETS if not r.startswith("src/")}):
        for file in sorted((REPO / root).rglob("*.py")):
            for n, line in enumerate(file.read_text().splitlines(), 1):
                if re.match(r"\s+(yield|return) mech\.turns_ok\(", line):
                    where = f"{os.path.relpath(file, REPO)}:{n}"
                    if where not in sources:
                        missing.append(where)
    assert not missing, missing


if __name__ == "__main__":
    if "--record" in sys.argv:
        _write_golden(json.loads(json.dumps(record_all(), sort_keys=True)))
        print(f"recorded {GOLDEN.relative_to(REPO)}")
    else:
        data = record_all()
        print(json.dumps({k: [(d.get("part"), d.get("label"), d.get("error")) for d in v] for k, v in data.items()},
                         indent=1))
