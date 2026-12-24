"""P7 (analysis layer spec §2.4 item 7, §4 row P7): `resistance(at="temperature")` in the electrics kit. Beside a
`thermal.network` it closes the loop resistance -> heat -> temperature -> resistance, which the core solves as one
coupling group; with no network there is no loop (each cable at 20°C). A forced runaway fails the network, the resistance line and
every reader with `analysis-unconverged`."""
import pytest

from aicad import A, W, build
from aicad.kits import thermal
from aicad.analysis.entity_keys import CableKey
from aicad.errors import AicadError
from aicad.kits import electrics_facets
from aicad.kits.electrics_facets import ALPHA_CU, at_temperature, resistance
from tests.analysis.test_losses import _rig

ONLY = ["thermal", "electrics.resistance"]


def _hot(*extra, network=True):
    rig = _rig(1 * A)

    def checks(self):
        for part in (self.src, self.a, self.b):
            yield thermal.source(part, 1 * W)
        if network:
            yield thermal.network(ambient=30)
        yield from (e(self) for e in extra)

    return type("Hot", (type(rig),), {"checks": checks})()


def _solved(part, only=ONLY):
    """facet -> FacetValue of the network (or the resistance alone) as the build's run solved it."""
    from aicad.analysis.kernel.compose import solve
    from aicad.check_run import CheckRun, running
    from aicad.kernel.mass import MassReader
    from aicad.kernel.measure.base import aicad_errors_only
    from aicad.kernel.measure.run import _declared

    result = build(part, only=only)
    built, profile = result.built, result.profile
    (declared, _), _ = _declared(built, aicad_errors_only)
    asked = next(d for d in declared if d.function == ("thermal.network" if any(
        x.function == "thermal.network" for x in declared) else "electrics.resistance"))
    with running(CheckRun(mass=MassReader(built, profile))):
        return result, solve(built, asked, profile, declared)


def test_copper_rises_by_its_coefficient():
    assert ALPHA_CU == 0.00393
    assert at_temperature(1.0, 20.0) == 1.0
    assert at_temperature(2.0, 70.0) == pytest.approx(2.0 * (1 + 0.00393 * 50))


def test_at_temperature_beside_a_network_is_one_coupling_group():
    result, found = _solved(_hot(lambda s: resistance(at="temperature")))
    lines = {c.name: c for c in result.checks}
    for name in ("thermal.network", "electrics.resistance"):
        assert lines[name].passed and "coupled: electrics.hot_resistance ⇄ electrics.losses ⇄ thermal.network: " \
            in lines[name].message, lines[name].message
    res, temps, heat = found["resistance"], found["temperature"], found["heat"]
    plain = build(_hot(), only=ONLY)
    for c in ("c1", "c2", "c3"):
        key = next(k for k in res.values if k.path.endswith("." + c))
        t = temps.values[key]
        r20 = _r20(key, plain)
        assert t > 30
        # at the temperature its last sweep read: within the facet's tol (0.01K) of the one published
        assert res.values[key] == pytest.approx(at_temperature(r20, t), abs=at_temperature(r20, 20 + 0.01) - r20)
        lo, hi = res.bands[key]
        assert lo <= res.values[key] <= hi
    assert any(i.name == "coupled" for i in heat.assumed)


def _r20(key: CableKey, result) -> float:
    from aicad.check_run import CheckRun, running
    from aicad.kits.electrics_facets.kernel.heat_reader import heat_of
    from aicad.kernel.mass import MassReader

    with running(CheckRun(mass=MassReader(result.built, result.profile))):
        return heat_of(result.built, result.profile)["resistance"].values[key]


def test_with_no_network_each_cable_stays_at_20():
    result, found = _solved(_hot(lambda s: resistance(at="temperature"), network=False),
                            only=["electrics.resistance"])
    line = {c.name: c for c in result.checks}["electrics.resistance"]
    assert line.passed and "coupled" not in line.message, line.message
    res = found["resistance"]
    key = next(iter(res.values))
    assert res.values[key] == pytest.approx(_r20(key, result), rel=1e-12)
    assert "at 20°C: no analysis here solves its temperature" in res.origins[key]


@pytest.mark.parametrize("bad", ["hot", True, 60, None])
def test_a_bad_at_is_refused(bad):
    with pytest.raises(AicadError, match="resistance\\(at=\\) takes") as err:
        resistance(at=bad)
    assert err.value.code == "bad-check-args"


def test_a_forced_runaway_fails_every_reader_unconverged(monkeypatch):
    monkeypatch.setattr(electrics_facets, "ALPHA_CU", 3.0)  # a conductor 750 times copper's: a runaway
    result = build(_hot(lambda s: resistance(at="temperature"), lambda s: thermal.temps_ok(s.a, below=200)),
                   only=ONLY)
    lines = {c.name: c for c in result.checks}
    for name in ("thermal.network", "electrics.resistance", "thermal.temps_ok(a)"):
        assert lines[name].status == "fail" and lines[name].code == "analysis-unconverged", lines[name].message
        assert "diverging" in lines[name].message


def test_a_section_between_the_tables_reads_the_nearest_scaled_by_section(monkeypatch):
    """A core between IEC 60228's sections (AWG 22's 0.326mm², the router's stepper leads) reads the nearest section's
    loop resistance scaled by section, and says it derived it."""
    from types import SimpleNamespace

    from aicad.kits.wiring import rules as cr
    from aicad.kits.electrics_facets.kernel import heat_reader as hr
    from aicad.core.units import mm, mm2

    monkeypatch.setattr(hr, "given_length", lambda c: 500 * mm)
    lead = SimpleNamespace(path="rig.lead", spec=SimpleNamespace(name="AWG22", mm2=0.326 * mm2))
    values, _ = hr.resistances(SimpleNamespace(cables=[lead], by_path={}))
    ohm, how = values[CableKey("rig.lead")]
    assert 0.326 not in cr.RESISTANCE
    assert ohm == pytest.approx(cr.loop_resistance(0.34, 500.0) * 0.34 / 0.326)
    assert how == ("0.326mm² out and back over 500mm (the length it comes in), derived: IEC 60228 class 5's 0.34mm² "
                   "at 20°C, scaled by section")
