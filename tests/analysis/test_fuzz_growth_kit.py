"""The growth kit's fuzz (analysis layer spec §4 row P5): `growth.free`'s plugin on random growth trees:

- a port at the anchor's point has shift 0, whatever the temperatures;
- shift is linear in ΔT: every part's T − T_ref scaled by k scales every shift by k;
- shift is 0 at ΔT = 0;
- every band (each shift axis, each strain, a hot gap's) holds its nominal and the value at temperatures and α drawn
  anywhere inside their bands (interior draws, not only the corners), one α per material;
- a uniform ΔT on parts of one isotropic material moves any port by α·ΔT times its distance from the anchor's point,
  whatever path it takes (the bar's law, any tree);
- the facet store keeps a shift (a vec3 with its band) and gives it back as it was.

    uv run pytest tests/analysis/test_fuzz_growth_kit.py --hypothesis-profile=fuzz
"""
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad.analysis import Backbone, PartKey, PortKey
from aicad.analysis import store as fs
from aicad.analysis.plugin import FacetValue
from aicad.kits.growth.growth_model import (Expansion, FreeGrowth, GrowthPart, GrowthPort, hot_gap, levers,
                                     strain_band)

pytestmark = pytest.mark.fuzz

SCOPE, ANCHOR = "m", "m.p0"
MATERIALS = {"al": (23.1e-6, 23.0e-6, 23.6e-6), "steel": (12e-6, 10.8e-6, 13e-6), "pla": (68e-6, 41e-6, 68e-6),
             "cfrp": (2e-6, -0.8e-6, 30e-6)}
coord = st.floats(-500, 500, allow_nan=False)
point = st.tuples(coord, coord, coord)


@st.composite
def models(draw, wood: bool = True):
    """`(tree, ports, exps, temps, bands)`: a random tree of 1 to 8 parts (each's parent an earlier one), entries and
    ports anywhere, materials, temperatures and their bands."""
    n = draw(st.integers(1, 8))
    keys = [PartKey(f"m.p{i}") for i in range(n)]
    tree = {}
    for i, k in enumerate(keys):
        parent = None if i == 0 else keys[draw(st.integers(0, i - 1))]
        grain = None
        if wood and draw(st.integers(0, 4)) == 0:
            g = draw(st.sampled_from([(1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), (0.6, 0.8, 0.0)]))
            grain = g
        tree[k] = GrowthPart(parent, draw(point), grain, "contact")
    exps = {}
    for k in keys:
        name = draw(st.sampled_from(sorted(MATERIALS)))
        along = (3.8e-6, 3.1e-6, 4.5e-6) if tree[k].grain is not None else None
        exps[k] = Expansion(name if along is None else "oak", MATERIALS[name] if along is None
                            else (36e-6, 15e-6, 54e-6), along, "")
    temps, bands = {}, {}
    for k in keys:
        t = draw(st.floats(-20, 150))
        below, above = draw(st.floats(0, 30)), draw(st.floats(0, 30))
        temps[k], bands[k] = t, (t - below, t + above)
    ports = {PortKey(f"{k.path}.q{j}"): GrowthPort(k, draw(point)) for k in keys for j in range(draw(st.integers(0, 2)))}
    ports[PortKey("m.p0.at_anchor")] = GrowthPort(keys[0], tree[keys[0]].entry)
    return tree, ports, exps, temps, bands


def _solve(tree, ports, exps, temps, bands, t_ref=20.0):
    entities = {"part": list(tree), "port": list(ports)}
    plugin = FreeGrowth(SCOPE, ANCHOR, t_ref)
    views = dict(zip(plugin.views, ({k: (v, v.via) for k, v in tree.items()},
                                    {k: (v, "") for k, v in ports.items()},
                                    {k: (v, "typical") for k, v in exps.items()})))
    backbone = Backbone(entities, {name: (lambda v=v: (v, {})) for name, v in views.items()})

    class Temps:
        name = "toy.temperature"
        version = 1
        reads = ()
        writes = ("mean_temperature",)
        source = None

        def solve(self, view):
            return {"mean_temperature": FacetValue(dict(temps), self.name, bands=dict(bands))}

    return backbone.solve(("shift", "strain"), plugins=(plugin, Temps()))


def _direct(tree, exps, temps, alphas, part, at, t_ref=20.0):
    """The shift of `at` on `part` by the definition: each lever's growth at each part's T and its material's α."""
    out = [0.0, 0.0, 0.0]
    for k, v in levers(tree, part, at):
        g = tree[k].grain
        if g is None:
            parts = [(alphas[(exps[k].name, "across")], v)]
        else:
            s = sum(x * y for x, y in zip(v, g))
            along = tuple(s * x for x in g)
            parts = [(alphas[(exps[k].name, "along")], along),
                     (alphas[(exps[k].name, "across")], tuple(x - y for x, y in zip(v, along)))]
        for a, vec in parts:
            for i in range(3):
                out[i] += a * (temps[k] - t_ref) * vec[i]
    return out


def _tol(*values) -> float:
    return 1e-9 * (1.0 + max(abs(x) for x in values))


@given(models())
def test_a_port_at_the_anchor_does_not_move(model):
    tree, ports, exps, temps, bands = model
    shift = _solve(*model)["shift"].values[PortKey("m.p0.at_anchor")]
    assert shift == (0.0, 0.0, 0.0)


@given(models(), st.floats(-5, 5))
def test_shift_is_linear_in_dt_and_0_at_dt_0(model, k):
    tree, ports, exps, temps, bands = model
    base = _solve(*model)["shift"].values
    scaled = {p: 20.0 + k * (t - 20.0) for p, t in temps.items()}
    got = _solve(tree, ports, exps, scaled, {p: (scaled[p], scaled[p]) for p in scaled})["shift"].values
    cold = _solve(tree, ports, exps, {p: 20.0 for p in temps}, {p: (20.0, 20.0) for p in temps})["shift"].values
    for p in base:
        for a, b in zip(got[p], base[p]):
            assert a == pytest.approx(k * b, rel=1e-9, abs=1e-12)
        assert cold[p] == (0.0, 0.0, 0.0)


def _draw_alphas(draw, exps) -> dict:
    """One α per material and way, anywhere in its band."""
    out = {}
    for e in exps.values():
        for way, fig in (("across", e.across), ("along", e.along)):
            if fig is not None and (e.name, way) not in out:
                out[(e.name, way)] = draw(st.floats(fig[1], fig[2]))
    return out


@given(models(), st.data())
def test_every_band_holds_interior_draws(model, data):
    tree, ports, exps, temps, bands = model
    solved = _solve(*model)
    shift, strain = solved["shift"], solved["strain"]
    nominal = {(e.name, w): (e.across if w == "across" else e.along)[0]
               for e in exps.values() for w in ("across", "along") if (e.across if w == "across" else e.along)}
    for _ in range(3):
        drawn = {k: data.draw(st.floats(*bands[k])) for k in temps}
        alphas = _draw_alphas(data.draw, exps)
        for p, gp in ports.items():
            lo, hi = shift.bands[p]
            for i, (got, want) in enumerate(zip(_direct(tree, exps, drawn, alphas, gp.part, gp.point),
                                                shift.values[p])):
                assert lo[i] - _tol(lo[i]) <= got <= hi[i] + _tol(hi[i]), (p, i, got, lo[i], hi[i])
                assert lo[i] <= want <= hi[i]
        for k, e in exps.items():
            got = alphas[(e.name, "across")] * (drawn[k] - 20.0)
            lo, hi = strain.bands[k]
            assert lo - _tol(lo) <= got <= hi + _tol(hi) and lo <= strain.values[k] <= hi
    # the nominal is the definition at the nominal figures
    for p, gp in ports.items():
        want = _direct(tree, exps, temps, nominal, gp.part, gp.point)
        assert shift.values[p] == pytest.approx(tuple(want), rel=1e-9, abs=1e-12)


@given(models(), st.data())
def test_a_hot_gap_s_band_holds_interior_draws(model, data):
    tree, ports, exps, temps, bands = model
    keys = sorted(tree)
    a, b = data.draw(st.sampled_from(keys)), data.draw(st.sampled_from(keys))
    p, q = data.draw(point), data.draw(point)
    if sum((x - y) ** 2 for x, y in zip(p, q)) <= 1e-18:  # gap_hot_ok refuses a gap under 1e-9mm (no normal)
        return
    cold = sum((x - y) ** 2 for x, y in zip(p, q)) ** 0.5
    nominal, lo, hi = hot_gap(tree, exps, temps, bands, 20.0, a, p, b, q, cold)
    assert lo <= nominal <= hi
    n = tuple((y - x) / cold for x, y in zip(p, q))
    for _ in range(3):
        drawn = {k: data.draw(st.floats(*bands[k])) for k in temps}
        alphas = _draw_alphas(data.draw, exps)
        ua = _direct(tree, exps, drawn, alphas, a, p)
        ub = _direct(tree, exps, drawn, alphas, b, q)
        got = cold + sum((y - x) * c for x, y, c in zip(ua, ub, n))
        assert lo - _tol(lo, cold) <= got <= hi + _tol(hi, cold), (got, lo, hi)


@given(models(wood=False), st.floats(-40, 120))
def test_one_material_at_one_temperature_grows_from_the_anchor_s_point(model, t):
    tree, ports, exps, temps, bands = model
    one = {k: Expansion("al", MATERIALS["al"]) for k in tree}
    shift = _solve(tree, ports, one, {k: t for k in tree}, {k: (t, t) for k in tree})["shift"].values
    origin = tree[PartKey(ANCHOR)].entry
    for p, gp in ports.items():
        want = tuple(MATERIALS["al"][0] * (t - 20.0) * (x - o) for x, o in zip(gp.point, origin))
        assert shift[p] == pytest.approx(want, rel=1e-9, abs=1e-9)


@given(models())
def test_the_store_keeps_a_shift_and_its_band(model):
    shift = _solve(*model)["shift"]
    back = fs.unpack(fs.pack("x", shift, "vec3"), "x", "vec3")
    assert back.values == shift.values and back.bands == shift.bands and back.origins == shift.origins
    assert fs.value_digest(back) == fs.value_digest(shift)


def test_strain_band_takes_a_negative_alpha_s_corners():
    e = Expansion("cfrp", MATERIALS["cfrp"])
    nominal, lo, hi = strain_band(e, 60.0, (40.0, 80.0), 20.0)
    assert lo == pytest.approx(-0.8e-6 * 60) and hi == pytest.approx(30e-6 * 60) and lo <= nominal <= hi
