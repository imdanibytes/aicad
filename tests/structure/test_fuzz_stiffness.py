"""Property-based fuzz of `structure.stiffness_ok` (engine spec §2.6, E6):

- the point's deflection scales linearly with the load: any load direction and size on one loop (a T-nut corner with
  a banded bracket; a bonded cantilever), each band end's reading over its force the same compliance;
- a stiffer material never deflects more: the same cantilever in two materials, the higher modulus's centre the
  smaller or equal;
- a band's soft end is never stiffer than its stiff end: every direction, at every pose (a mechanism soft end is the
  softest of all).

`ci` runs a few examples; the `fuzz` profile runs more:

    uv run pytest -q -p no:randomly tests/structure/test_fuzz_stiffness.py --hypothesis-profile=fuzz
"""
import dataclasses
import functools
import math

import numpy as np
from hypothesis import Phase, given, settings
from hypothesis import strategies as st

from aicad import Part, build
from aicad.kernel.units import view
from aicad.process import mechanical_of
from aicad.profile import Profile
from aicad.kits.structure.kernel.stiffness_measured import band_of, free_at, solve_loop
from aicad.kits.structure.kernel.stiffness_loops import build_loop
from tests.structure.e6_rigs import cantilever, corner

FUZZ = settings.default.max_examples >= 1000
MATERIALS = ("aluminium_6061", "steel", "steel_4130", "steel_s355", "brass", "stainless_316", "grey_iron", "petg", "pla",
             "abs")


def examples(ci: int, fuzz: int) -> settings:
    return settings(max_examples=fuzz if FUZZ else ci, deadline=None,
                    phases=[p for p in Phase if p is not Phase.explain])


@functools.cache
def _rig(which: str):
    """`(node, decl)`: a rig built once, without its checks, and its `stiffness_ok` declaration."""
    result = build((corner() if which == "corner" else cantilever())(), checks=False)
    decl = next(d for d in result.built.part.checks() if type(d).__name__ == "StiffnessOk")
    return view(result.built), decl


def _readings(which: str, loads: tuple):
    node, decl = _rig(which)
    decl = dataclasses.replace(decl, loads=loads)
    loop = build_loop(node, decl, Profile())
    return solve_loop(node, loop, decl)


unit = st.tuples(st.floats(-1, 1), st.floats(-1, 1), st.floats(-1, 1)).filter(lambda u: sum(c * c for c in u) > 0.04)


@examples(4, 60)
@given(st.sampled_from(["corner", "cantilever"]), unit, st.floats(0.5, 200.0), st.floats(1.5, 20.0))
def test_the_deflection_scales_linearly_with_the_load(which, u, f, scale):
    n = math.sqrt(sum(c * c for c in u))
    d = tuple(c / n for c in u)
    one = _readings(which, (("along it", d, f),))
    more = _readings(which, (("along it", d, f * scale),))
    assert len(one) == len(more) > 0
    for a, b in zip(one, more):
        assert (a.pose, a.end, bool(a.free)) == (b.pose, b.end, bool(b.free))
        if a.free:
            continue
        assert math.isclose(b.delta, a.delta * scale, rel_tol=1e-6, abs_tol=1e-12), (a, b)
        assert math.isclose(b.cross, a.cross * scale, rel_tol=1e-6, abs_tol=1e-9), (a, b)


@examples(4, 30)
@given(st.sampled_from(MATERIALS), st.sampled_from(MATERIALS), st.sampled_from(["x", "y", "z"]))
def test_a_stiffer_material_never_deflects_more(a, b, axis):
    def modulus(name):
        class Probe(Part):
            material = name
            process = "cnc"

            def build(self):
                pass

        return mechanical_of(Probe(), Profile())[1].e.value

    def centre(name):
        result = build(cantilever(material=name)())
        [c] = [c for c in result.checks if c.name.startswith("stiffness_ok")]
        head = next(line for line in c.message.splitlines() if f"along {axis} at" in line)
        return float(head.split("centre ")[1].split("µm")[0])

    if modulus(a) > modulus(b):
        a, b = b, a
    assert centre(b) <= centre(a), (a, b, axis)


@examples(4, 60)
@given(st.sampled_from(["corner", "cantilever"]), unit, st.floats(0.5, 200.0))
def test_the_soft_end_is_never_stiffer_than_the_stiff_end(which, u, f):
    n = math.sqrt(sum(c * c for c in u))
    readings = _readings(which, (("along it", tuple(c / n for c in u), f),))
    stiff = band_of(readings, 0, "stiff")
    assert stiff is not None
    soft = band_of(readings, 0, "soft")
    if soft is None:  # a mechanism at the soft end: softer than any finite stiff end
        assert free_at(readings, 0, "soft") is not None
        return
    centre = band_of(readings, 0, "centre")
    assert np.isfinite(soft[0]) and soft[0] >= stiff[0] - 1e-12 * max(1.0, abs(stiff[0])), (soft, stiff)
    if centre is not None:
        assert stiff[0] - 1e-12 <= centre[0] <= soft[0] + 1e-12, (stiff, centre, soft)
    for r in readings:  # pose by pose too
        if r.end != "stiff" or r.free:
            continue
        twin = next(s for s in readings if s.pose == r.pose and s.end == "soft" and s.direction == r.direction)
        assert twin.free or twin.delta >= r.delta - 1e-12 * max(1.0, abs(r.delta)), (r, twin)
