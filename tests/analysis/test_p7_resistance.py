"""P7 (analysis layer spec §2.4 item 7, §4 row P7): `resistance(at="temperature")` in the electrics kit. Beside a
`thermal.network` it closes the loop resistance -> heat -> temperature -> resistance, which the core solves as one
coupling group; `at=<°C>` and no network make no loop. A forced runaway fails the network, the resistance line and
every reader with `analysis-unconverged`."""
import pytest

from aicad import A, W, build, thermal
from aicad.analysis.entity_keys import CableKey
from aicad.errors import AicadError
from aicad.kits import electrics_facets
from aicad.kits.electrics_facets import ALPHA_CU, at_temperature, resistance
from tests.analysis.test_p2_losses import _rig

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
    from aicad.kernel.measure.run import _declared
    from aicad.kernel.measure.base import aicad_errors_only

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
    from aicad.kernel.heat_reader import heat_of
    from aicad.kernel.mass import MassReader

    with running(CheckRun(mass=MassReader(result.built, result.profile))):
        return heat_of(result.built, result.profile)["resistance"].values[key]


def test_a_fixed_conductor_temperature_makes_no_loop():
    result, found = _solved(_hot(lambda s: resistance(at=60)))
    line = {c.name: c for c in result.checks}["electrics.resistance"]
    assert line.passed and "coupled" not in line.message and "at 60°C" in line.message, line.message
    res = found["resistance"]
    key = next(iter(res.values))
    assert res.values[key] == pytest.approx(_r20(key, result) * (1 + ALPHA_CU * 40), rel=1e-9)
    assert not any(i.name == "coupled" for i in found["temperature"].assumed)


def test_with_no_network_each_cable_stays_at_20():
    result, found = _solved(_hot(lambda s: resistance(at="temperature"), network=False),
                            only=["electrics.resistance"])
    line = {c.name: c for c in result.checks}["electrics.resistance"]
    assert line.passed and "coupled" not in line.message, line.message
    res = found["resistance"]
    key = next(iter(res.values))
    assert res.values[key] == pytest.approx(_r20(key, result), rel=1e-12)
    assert "at 20°C: no analysis here solves its temperature" in res.origins[key]


@pytest.mark.parametrize("bad", ["hot", True, 400, -80])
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
