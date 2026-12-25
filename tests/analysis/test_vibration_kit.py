"""The vibration kit (`aicad.kits.vibration`, analysis layer spec §4 P8): `first_mode[structure]` from a stiffness
check's loop, read through the facet, on a cantilever rig: identical to the check's own "first mode" lines; `mode_ok`'s
verdicts; `modulus` read by facet name (a modulus analysis of the same checks() quarters E: the mode halves, in
a build and in `aicad analyse` alike, and an enclosing assembly's own modulus analysis never reaches it); `of=`'s
refusals; the facet store replaying the solve; and the kit's registration (help, analyse table, no other kit
imported). The router's golden is `test_vibration_router_golden.py`; the fuzz `test_fuzz_vibration.py`."""
import re
from pathlib import Path

import pytest

from aicad.materials import dense
from aicad import Assembly, Hz, N, build, mm
from aicad.kits import structure
from aicad.analysis import kits
from aicad import kit as registry
from aicad.analysis import store as fs
from aicad.analysis.kernel.compose import solve
from aicad.cache import BuildCache
from aicad.kits import vibration
from aicad.kits.vibration import lowest, structure_key
from aicad.profile import Profile
from tests.analysis import vib_kit
from tests.analysis.vib_kit import sk_vib
from tests.structure.e6_rigs import cantilever

BASE = cantilever()
LINE = re.compile(r"first mode ([0-9.e+]+)Hz \(lumped; Dunkerley ([0-9.e+]+) ≤ f ≤ Rayleigh ([0-9.e+]+)\)")


class Rig(BASE):
    floor = 100.0
    hot = None

    def checks(self):
        s = structure.stiffness_ok(self.bar.end, self.base, load=10 * N, within=1 * mm)
        yield s
        if self.hot is not None:
            yield sk_vib.hot_modulus(factor=self.hot)
        yield vibration.modes(of=s)
        yield vibration.mode_ok(at_least=self.floor * Hz)


def _checks(result, prefix: str) -> dict:
    return {c.name: c for c in result.checks if c.name.startswith(prefix)}


def _lines(message: str) -> list:
    return [tuple(float(v) for v in m) for m in LINE.findall(message)]


def test_f1_is_the_stiffness_checks_lowest_first_mode():
    """f1 is the lowest of `stiffness_ok`'s "first mode" lines, its band the least Dunkerley and Rayleigh bounds."""
    got = build(Rig(), only=["stiffness_ok", "vibration"])
    stiff = _checks(got, "stiffness_ok")["stiffness_ok(bar.end, base)"]
    lines = _lines(stiff.message)
    assert len(lines) == 3
    modes = _checks(got, "vibration.")["vibration.modes"]
    assert modes.status == "pass"
    f1 = modes.measured
    assert f"{f1:.3g}" == f"{min(l[0] for l in lines):.3g}"
    want = (f"f1 {min(l[0] for l in lines):.3g}Hz (Dunkerley {min(l[1] for l in lines):.3g} ≤ f ≤ Rayleigh "
            f"{min(l[2] for l in lines):.3g}): vibration.modes: stiffness_ok(bar.end, base)'s loop, along ")
    assert modes.message.startswith(want), modes.message


def test_f1_is_first_modes_exactly():
    """The facet's value and band are the core's query's own floats, not a re-reading of its text."""
    from aicad.kernel.units import view
    from aicad.kits.structure.kernel.stiffness_report import first_modes

    rig = Rig()
    built = build(rig, checks=False).built
    declared = list(built.part.checks())
    decl = next(d for d in declared if isinstance(d, vibration.ModesAnalysis))
    f1 = solve(built, decl, Profile(), declared)["first_mode"]
    key = structure_key(built.part.path)
    of = next(d for d in declared if d.label.startswith("stiffness_ok"))
    rows = first_modes(view(built), of, Profile(), declared)
    assert f1.values[key] == min(r.band.lumped for r in rows)
    assert f1.bands[key] == (min(r.band.dunkerley for r in rows), min(r.band.rayleigh for r in rows))


def test_mode_ok_passes_over_its_floor_and_fails_under_it():
    over = _checks(build(Rig(), only=["vibration"]), "vibration.")["vibration.mode_ok"]
    assert over.status == "pass" and "at or over 100Hz" in over.message
    under = _checks(build(type("Low", (Rig,), {"floor": 1000.0})(), only=["vibration"]), "vibration.")
    got = under["vibration.mode_ok"]
    assert got.status == "fail" and got.code == "mode-too-low" and "under 1000Hz" in got.message


def test_the_deflection_and_the_first_mode_are_foretold_of_the_made_machine():
    """What `aicad canary` asks for: a dial against the push the check solved, and the note the thing rings at."""
    got = build(Rig(), only=["stiffness_ok", "vibration"])
    [stiff] = _checks(got, "stiffness_ok").values()
    along = {f.what.rsplit(" ", 1)[-1]: f for f in stiff.foretells}
    assert set(along) == {"x", "y", "z"} and {f.stage for f in along.values()} == {"loaded"}
    assert all("with 10N" in f.how and (f.unit, f.at_most) == ("mm", 1.0) and f.low <= f.likely <= f.high for f in along.values())
    mode = _checks(got, "vibration.")["vibration.mode_ok"]
    [f] = mode.foretells
    assert (f.likely, f.unit, f.at_least) == (mode.measured, "Hz", 100.0) and f.low < f.likely < f.high


def test_a_plain_build_runs_neither():
    got = build(Rig())
    assert not _checks(got, "vibration.")


@pytest.fixture
def hot_kit():
    with registry.registered(vib_kit.KIT):
        yield


def test_modulus_is_read_by_facet_name(hot_kit):
    """A modulus analysis of the same checks() (the test's skeleton kit: each part's E x 0.25) is solved first and
    the loop reads it: the bar's E alone sets this loop (the base is its ground), so f1 halves."""
    plain = _checks(build(Rig(), only=["vibration"]), "vibration.")["vibration.modes"].measured
    hot = _checks(build(type("Hot", (Rig,), {"hot": 0.25})(), only=["vibration"]), "vibration.")
    assert hot["vibration.modes"].measured == pytest.approx(plain / 2, rel=1e-9)


def test_analyse_reads_the_same_modulus(hot_kit, tmp_path):
    """`aicad analyse` solves it with the same modulus as a build (its run has no requested analyses: the view
    installs its own)."""
    from aicad.analyse import analyse

    (tmp_path / "project.toml").write_text("")
    src = Path(__file__).resolve().parent / "vibration_rig.py"
    (tmp_path / "rig.py").write_text(src.read_text())
    out = analyse("rig.py", tmp_path)
    assert not out.errors, out.errors
    [hot] = [s for s in out.scoped if s.said == "vibration.modes"]
    f1 = hot.facets["first_mode"]
    [(_, value)] = f1.values.items()
    plain = _checks(build(Rig(), only=["vibration"]), "vibration.")["vibration.modes"].measured
    assert value == pytest.approx(plain / 2, rel=1e-9)


class Outer(Assembly):
    """An enclosing assembly whose own modulus analysis (x0.25) holds the rig: the rig's modes read the rig's own
    checks()' modulus (none: the fallback), never the enclosing one's."""

    def build(self):
        self.rig = Rig()

    def checks(self):
        yield sk_vib.hot_modulus(factor=0.25)


def test_an_enclosing_modulus_analysis_never_reaches_it(hot_kit):
    plain = _checks(build(Rig(), only=["vibration"]), "vibration.")["vibration.modes"].measured
    got = build(Outer(), only=["vibration", "sk_vib"])
    [modes] = [c for c in got.checks if c.name == "vibration.modes"]
    assert modes.measured == pytest.approx(plain, rel=1e-12)


def test_the_kit_never_changes_the_stiffness_checks_own_modulus(hot_kit):
    """The review's case: the enclosing x0.25 modulus reaches the rig's stiffness_ok (a requested analysis covering
    it) but not its modes; the kit's loop, solved on the fallback, must never be the one the check reads (a run's
    loops are keyed by geometry, not modulus), in either order."""
    def stiff(result):
        return next(c for c in result.checks if c.name.startswith("stiffness_ok")).message

    alone = stiff(build(Outer(), only=["sk_vib", "stiffness_ok"]))
    beside = build(Outer(), only=["sk_vib", "stiffness_ok", "vibration"])
    assert stiff(beside) == alone and "first mode 141Hz" in alone
    plain = _checks(build(Rig(), only=["vibration"]), "vibration.")["vibration.modes"].measured
    [modes] = [c for c in beside.checks if c.name == "vibration.modes"]
    assert modes.measured == pytest.approx(plain, rel=1e-12)


class Two(BASE):
    def checks(self):
        yield structure.stiffness_ok(self.bar.end, self.base, load=10 * N, within=1 * mm, name="a")
        yield structure.stiffness_ok(self.bar.mid, self.base, load=10 * N, within=1 * mm, name="b")
        yield vibration.modes(of=self.of)

    of = None


@pytest.mark.parametrize("of, code, words", [
    (None, "bad-check-args", "yields 2 stiffness checks"),
    ("c", "bad-check-args", "of that name"),
])
def test_of_must_say_which_loop(of, code, words):
    got = build(type("T", (Two,), {"of": of})(), only=["vibration"])
    [modes] = [c for c in got.checks if c.name == "vibration.modes"]
    assert modes.status == "error" or modes.status == "fail", modes
    assert words in modes.message


def test_of_by_name_picks_that_loop():
    a = build(type("A", (Two,), {"of": "a"})(), only=["vibration"])
    b = build(type("B", (Two,), {"of": "b"})(), only=["vibration"])
    fa = next(c for c in a.checks if c.name == "vibration.modes")
    fb = next(c for c in b.checks if c.name == "vibration.modes")
    assert "a's loop" in fa.message and "b's loop" in fb.message
    # one structure, two loops loaded at different points: the masses are the same parts, so the lumped mode is too
    assert fa.measured == pytest.approx(fb.measured, rel=1e-6)


def test_no_stiffness_check_is_missing_input():
    class Bare(BASE):
        def checks(self):
            yield vibration.modes()

    got = build(Bare(), only=["vibration"])
    [modes] = [c for c in got.checks if c.name == "vibration.modes"]
    assert "yields none" in modes.message


def test_bad_arguments_are_refused_at_the_call():
    from aicad.core.graph import ModelError

    with pytest.raises(ModelError, match="frequency"):
        vibration.mode_ok(at_least=3 * mm)
    with pytest.raises(ModelError, match="0Hz or more"):
        vibration.mode_ok(at_least=-1)
    with pytest.raises(ModelError, match="a stiffness check's declaration"):
        vibration.modes(of=3)


def test_the_store_replays_the_solve(tmp_path):
    cache = BuildCache.for_root(tmp_path)
    fs.reset_counts()
    first = build(Rig(), only=["vibration"], cache=cache)
    assert fs.COUNTS["solves"]["vibration.modes"] >= 1
    fs.reset_counts()
    again = build(Rig(), only=["vibration"], cache=cache)
    assert fs.COUNTS["solves"].get("vibration.modes", 0) == 0 and fs.COUNTS["replays"]["vibration.modes"] >= 1
    assert _checks(again, "vibration.")["vibration.modes"].measured == \
        _checks(first, "vibration.")["vibration.modes"].measured
    fs.reset_counts()
    heavy = build(Rig(), Profile(materials={"aluminium_6061": dense("aluminium_6061", "project", 5.4)}),
                  only=["vibration"], cache=cache)
    assert fs.COUNTS["solves"]["vibration.modes"] >= 1
    assert _checks(heavy, "vibration.")["vibration.modes"].measured < _checks(first, "vibration.")[
        "vibration.modes"].measured


def test_lowest():
    rows = (("along x", "p", "band", 10.0, 20.0, 400.0, "", "g"), ("along y", "q", "band", 8.0, 15.0, 30.0, "", "g"))
    row, lo, hi = lowest(rows)
    assert row[0] == "along y" and (lo, hi) == (8.0, 30.0)
    assert lowest(rows + (("along z", "p", "zero", 0.0, 0.0, 0.0, "a mass", "g"),))[1:] == (0.0, 0.0)
    assert "can't tell" in lowest(rows + (("along z", "p", "unknown", 0.0, 0.0, 0.0, "why", ""),))
    # 0Hz is the lowest whatever a direction it can't read would give
    assert lowest(rows + (("along z", "p", "unknown", 0.0, 0.0, 0.0, "why", ""),
                          ("along w", "p", "zero", 0.0, 0.0, 0.0, "a mass", "g")))[1:] == (0.0, 0.0)
    assert "no mass" in lowest(())
    assert "can't be read: no loop" in lowest((("refused", "no loop", "bad-load"),))


def test_the_kit_is_built_in_with_its_help_and_table(capsys):
    from aicad.analysis.help import analyses_text
    from aicad.cli import main

    assert "vibration" in {k.name for k in registry.every_kit()}
    assert "mode-too-low" in {c.code for c in kits.codes()}
    assert "vibration.modes" in analyses_text()
    assert main(["help", "vibration"]) == 0 and "aicad help vibration" in capsys.readouterr().out
