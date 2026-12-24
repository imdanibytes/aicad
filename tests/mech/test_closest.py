"""Reading the state (one motion state, W2 spec §2.5): a passing sweep's closest pair, structured on its result
(`CheckResult.closest`), in `--json` and the check cache, and a line under `aicad build`'s counts (#66.2); and
`aicad measure FILE --clearances MOTION`, every pair a motion's sweep would check at the build pose, nearest first,
touching and overlapping pairs flagged (#63.3)."""
import json
from pathlib import Path

import pytest

from aicad import Part, build, verdicts
from aicad.checks import PASS, CheckResult
from aicad.cli import main
from aicad.core.units import mm
from aicad.diagnostics import closest_lines
from aicad.kernel.measure.clearances import clearances
from tests.mech import clearance_rig as C


def _sweep(rig, **kw):
    (sweep,) = build(rig, only=["turns"], **kw).checks
    return sweep


# --- the closest pair of a passing sweep (#66.2) ---------------------------------------------------------------------

@pytest.mark.parametrize("level", ["fast", "heavy"])
def test_a_passing_sweep_carries_its_closest_pair(level):
    sweep = _sweep(C.Rig(), level=level)
    assert sweep.passed, sweep.message
    a, b, distance, at = sweep.closest
    assert {a, b} == {"rig.car", "rig.base"} and distance.value == pytest.approx(1.0, abs=1e-6)
    assert at and f"closest {a} and {b}" in sweep.message  # the message's own pair, where it was read
    reply = sweep.to_dict()["closest"]
    assert reply == {"a": a, "b": b, "distance": {"value": pytest.approx(1.0, abs=1e-6), "unit": "mm"}, "at": at}


def test_a_failing_sweep_has_none():
    sweep = _sweep(type("Near", (C.Rig,), {"wall_x": 40.0})(), level="heavy")
    assert not sweep.passed and sweep.closest is None
    assert "closest" not in sweep.to_dict()


def test_the_closest_pair_is_kept_by_the_check_cache():
    sweep = _sweep(C.Rig())
    back, _ = verdicts.load_check(verdicts.dump_check(sweep, []))
    assert back.closest == sweep.closest


def _passing(name: str, path: str, d: float) -> CheckResult:
    return CheckResult(name, path, PASS, "clear", closest=(f"{path}.a", f"{path}.b", d * mm, f"x at {d:g}mm"))


def test_the_build_lines_are_nearest_first_and_capped():
    checks = [_passing(f"turns(m{i})", "rig", 20.0 - i) for i in range(12)]
    checks.append(_passing("turns(sub)", "rig.sub", 0.5))
    checks.append(CheckResult("turns(none)", "rig", PASS, "clear"))  # no closest: no line
    lines = closest_lines(checks)
    assert lines[0] == "turns(sub) (on rig.sub): closest a and b, 0.5mm at x at 0.5mm"
    assert lines[1] == "turns(m11): closest a and b, 9mm at x at 9mm"
    assert len(lines) == 11 and lines[-1].startswith("... and 3 more passing sweeps")
    assert closest_lines(checks[:2]) == ["turns(m1): closest a and b, 19mm at x at 19mm",
                                         "turns(m0): closest a and b, 20mm at x at 20mm"]


# --- through the CLI ------------------------------------------------------------------------------------------------

@pytest.fixture
def project(tmp_path, monkeypatch):
    def make(lift: float = 1.0, wall_x: float = 80.0) -> Path:
        root = tmp_path / f"rig_{lift:g}_{wall_x:g}"
        (root / "parts").mkdir(parents=True)
        (root / "project.toml").write_text("")
        (root / "parts" / "rig.py").write_text(C.RIG_FILE.format(lift=lift, wall_x=wall_x))
        monkeypatch.chdir(root)
        return root
    return make


def _run(capsys, *argv) -> tuple[int, str]:
    code = main(list(argv))
    return code, capsys.readouterr().out


def test_aicad_build_prints_the_closest_line_under_the_counts(project, capsys):
    project()
    code, out = _run(capsys, "build", "parts/rig.py", "--level", "fast", "--no-skills")
    lines = out.splitlines()
    counts = next(i for i, line in enumerate(lines) if line.startswith("ok — "))
    [line] = [x for x in lines if x.startswith("turns(car): closest ")]
    assert lines.index(line) > counts
    assert line.startswith("turns(car): closest car and base, 1mm at ") or \
        line.startswith("turns(car): closest base and car, 1mm at "), line
    code, out = _run(capsys, "build", "parts/rig.py", "--level", "fast", "--no-skills", "--json")
    [check] = json.loads(out)["checks"]
    assert check["closest"]["distance"] == {"value": pytest.approx(1.0, abs=1e-6), "unit": "mm"}
    code, out = _run(capsys, "build", "parts/rig.py", "--level", "fast", "--brief")
    assert "closest car" not in out and "closest base" not in out  # --brief: counts, failures, warnings


def test_a_failing_sweep_prints_no_closest_line(project, capsys):
    project(wall_x=40.0)
    code, out = _run(capsys, "build", "parts/rig.py", "--no-skills", "--level", "heavy")
    assert code == 1 and not any(line.startswith("turns(car): closest") for line in out.splitlines())


# --- clearances before a sweep (#63.3) ------------------------------------------------------------------------------

def test_the_clearances_list_a_touching_pair_and_a_gap():
    built = build(type("T", (C.Rig,), {"lift": 0.0, "peg": True})(), checks=False).built
    out = clearances(built, "travel", every=True)
    assert out["check"] == "turns(car)" and out["of"] == 3 and "more" not in out
    rows = {(r["a"], r["b"]): r for r in out["pairs"]}
    assert [r["distance"].value for r in out["pairs"]] == sorted(r["distance"].value for r in out["pairs"])
    assert rows[("t.car", "t.base")]["distance"].value == pytest.approx(0.0, abs=1e-3)
    assert rows[("t.car", "t.base")]["flag"] == "touch"
    assert rows[("t.car", "t.stud")]["flag"] == "overlap"
    assert rows[("t.car", "t.wall")]["distance"].value == pytest.approx(80.0 - 2.5 - 10.0, abs=1e-3)
    assert "flag" not in rows[("t.car", "t.wall")]


def test_the_clearances_list_the_nearest_and_count_the_rest():
    built = build(C.Rig(), checks=False).built
    out = clearances(built, "travel", limit=1)
    [row] = out["pairs"]
    assert (row["a"], row["b"]) == ("rig.car", "rig.base") and row["distance"].value == pytest.approx(1.0, abs=1e-3)
    assert out["more"]["count"] == 1 and out["more"]["at_least"].value <= 67.5 + 1e-3


def test_measure_clearances_through_the_cli(project, capsys):
    project(lift=0.0)
    code, out = _run(capsys, "measure", "parts/rig.py", "--clearances", "travel")
    assert code == 0
    lines = out.splitlines()
    assert lines[0] == "turns(car) at the build pose: 2 pairs (touch at or under 1e-06mm)"
    assert lines[1].split() == ["rig.car", "rig.base", "0mm", "touch"]
    assert lines[2].split() == ["rig.car", "rig.wall", "67.5mm"]
    code, out = _run(capsys, "measure", "parts/rig.py", "--clearances", "travel", "--json")
    reply = json.loads(out)["clearances"]
    assert [(p["a"], p["b"], p.get("flag")) for p in reply["pairs"]] == [("rig.car", "rig.base", "touch"),
                                                                        ("rig.car", "rig.wall", None)]
    assert reply["pairs"][1]["distance"] == {"value": pytest.approx(67.5, abs=1e-3), "unit": "mm"}


def test_an_unknown_motion_is_refused(project, capsys):
    project()
    code, out = _run(capsys, "measure", "parts/rig.py", "--clearances", "nope")
    assert code == 1
    assert "bad-expression" in out and "rig has no motion port 'nope'; it has travel" in out


def test_clearances_or_an_expression(project, capsys):
    project()
    code = main(["measure", "parts/rig.py"])
    assert code == 2 and "needs an 'expr' string (or 'clearances'" in capsys.readouterr().err
    code = main(["measure", "parts/rig.py", "rig.car.volume", "--clearances", "travel"])
    assert code == 2 and "not both" in capsys.readouterr().err


def test_the_clearances_of_a_spin():
    """A `mech.Spin`'s sweep (a `Revolved`, no belts) is listed like any other (fix batch 2: it crashed in `held`)."""
    from tests.mech.test_spin import Fan

    class Ported(Fan):
        def build(self):
            super().build()
            self.port("rotor", self.spin())

    built = build(Ported(), checks=False).built
    out = clearances(built, "rotor", every=True)
    assert out["pairs"] and {(r["a"], r["b"]) for r in out["pairs"]} >= {("ported.wheel", "ported.cup")}
    assert all(r["distance"].value >= 0 for r in out["pairs"])


class _Hollow(Part):
    def build(self):
        pass


def test_a_pair_with_nothing_to_meet_is_neither_listed_nor_counted():
    """A bodiless part is one of the sweep's pairs but has nothing to meet: `of` and `more` leave it out, so `more`
    never reads an infinite bound (`--json` would emit `Infinity`, not JSON)."""
    rig = type("H", (C.Rig,), {"build": lambda self: (C.Rig.build(self), setattr(self, "void", _Hollow()))})()
    out = clearances(build(rig, checks=False).built, "travel", every=True)
    assert out["of"] == 2 and len(out["pairs"]) == 2 and "more" not in out
    json.dumps({k: v for k, v in out.items() if k == "more"}, allow_nan=False)


def test_each_pair_is_flagged_against_its_own_lines_clear(monkeypatch):
    """A mixed sweep's lines may each have their own `clear`: a pair is flagged against its line's, not the widest."""
    import dataclasses

    from aicad.checks import Swept
    from aicad.kernel.measure import clearances as module

    built = build(C.Rig(), checks=False).built
    line = module.declaration(built, "travel")
    base = tuple(p for p in line.pairs if "base" in {getattr(q, "name", "") for q in p})
    wall = tuple(p for p in line.pairs if p not in base)
    assert base and wall
    lines = (dataclasses.replace(line, pairs=wall, clear=100 * mm), dataclasses.replace(line, pairs=base, clear=0.5 * mm))
    monkeypatch.setattr(module, "declaration", lambda root, names: Swept(name="sweep", sweeps=lines))
    rows = {(r["a"], r["b"]): r for r in module.clearances(built, "travel", every=True)["pairs"]}
    assert "flag" not in rows[("rig.car", "rig.base")]  # 1mm: over its own line's 0.5mm, under the wall line's 100mm
    assert rows[("rig.car", "rig.wall")]["flag"] == "touch"  # 67.5mm, under its own line's 100mm


def test_overlap_is_read_on_the_units_as_the_distance_placed_them(monkeypatch):
    """`overlap` reads the units the distance read (`placed`), each moved by its transform, not the parts as built."""
    from aicad.kernel.measure import clearances as module

    built = build(type("T", (C.Rig,), {"lift": 0.0})(), checks=False).built
    seen = []
    real = module._overlap
    monkeypatch.setattr(module, "_overlap", lambda *placed: seen.append(placed) or real(*placed))
    rows = {(r["a"], r["b"]): r for r in module.clearances(built, "travel", every=True)["pairs"]}
    assert rows[("t.car", "t.base")]["flag"] == "touch" and len(seen) == 1 and len(seen[0]) == 4


def test_the_nearest_sample_is_picked_by_the_reading_it_reports():
    """A pair resting on a tray by design is read lifted off it: its reading is its distance less the lift, and the
    nearest is picked by that reading (fix batch 2: by the raw distance, a farther pair was reported instead)."""
    from aicad.kernel.flexible_body import Resting
    from aicad.kernel.measure.sweep_steps import Sample, nearest, reading

    chain = Sample("x at 5mm", "r.chain", "r.tray", 0.015, (0, 0, 0))  # lifted 0.01 off: 0.005 apart
    post = Sample("x at 9mm", "r.car", "r.post", 0.008, (0, 0, 0))
    told = Sample("x at 1mm", "r.car", "r.wall", 0.001, (0, 0, 0))  # its second reading: 0.02
    trays = {("r.chain", "r.tray"): Resting(lift=0.01, note="", read=""), ("r.car", "r.post"): None,
             ("r.car", "r.wall"): None}
    disputed = {id(told): (None, 0.02)}
    assert nearest([post, chain, told], disputed, trays) is chain
    assert reading(chain, disputed, trays) == pytest.approx(0.005) and reading(told, disputed, trays) == 0.02
    assert nearest([], disputed, trays) is None
