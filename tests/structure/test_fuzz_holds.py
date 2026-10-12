"""Fuzzing `holds` and the frame model (E1 spec §3) with R1's extrusions (R1 spec §2): random T-slot beams of
every catalogue profile, any length, laid along any axis and turned about it, loaded at their end or at a slot's
mouth by any force, held as a cantilever, fixed at both ends or pinned at both ends.

Oracles (each independent of the solver):
- closed-form Timoshenko beams (F·a³/(3EI) + F·a/(κGA) and the end-moment terms for a cantilever; each half a
  guided cantilever for a beam fixed at both ends; F·L³/(48EI) + F·L/(4κGA) pinned at both ends), with the section's
  I about the axis the placement puts across the load, T·a/(GJ) of torsion with the catalogue's J, the load point
  moved by the section's rotation (`u + θ x r`);
- the textbook F·L³/(k·E·I) (k 3, 48, 192), within the Timoshenko shear term;
- statics: every solve's reactions balance its loads, force and moment, whatever the supports;
- placement: the beam's own axes by `axis_frame`'s documented rule (z the axis; x the first of +x, +y, +z not
  parallel to it, made square; y = z x x; `turn` about z);
- twins: a frame built flat and the same frame nested in a parent at any pose (turned about z when its weight is a
  load, any way when it is not) give the same verdict;
- the catalogue section, never a slice: every beam of an extrusion's member carries the spec's A, Ix, Iy and J
  (scaled at random for a spec of your own), with EN AW-6063's E and Hydro's G;
- E1 printed members unchanged: a solid PETG bar's tip moves by its sliced rectangle's EI, κGA and Saint-Venant J;
- a random set of supports and loads (moments, kinds, weight) never raises a built-in exception.

    uv run pytest -q -p no:randomly tests/structure/test_fuzz_holds.py --hypothesis-profile=fuzz
"""
import dataclasses
import math
import re
from contextlib import contextmanager
from unittest import mock

import numpy as np
import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from aicad import Assembly, Box, Datum, Load, N, Part, Support, build, deg, holds, mm
from aicad.core.units import Quantity
from aicad.kernel import structure as kstruct
from aicad.parts import Extrusion
from aicad.parts import frame_data as fd
from aicad.profile import Profile

E_AL, G_AL = 69000.0, 26000.0  # EN AW-6063 (Hydro), pinned by test_r1_extrusion
KAPPA = 5 / 6
NAMED = {"+x": (1, 0, 0), "-x": (-1, 0, 0), "+y": (0, 1, 0), "-y": (0, -1, 0), "+z": (0, 0, 1), "-z": (0, 0, -1)}
PROFILES = sorted(fd.EXTRUSIONS)

# --- oracles ---------------------------------------------------------------------------------------------------------


def own_axes(axis, turn: float) -> np.ndarray:
    """The beam's own x, y, z (rows, world axes) for `.at(..., turn, axis=axis)`: `axis_frame`'s documented rule."""
    n = np.asarray(NAMED.get(axis, axis), float)
    n = n / np.linalg.norm(n)
    for ref in np.eye(3):
        d = float(ref @ n)
        if abs(d) < 1 - 1e-9:
            u = ref - d * n
            u = u / np.linalg.norm(u)
            break
    v = np.cross(n, u)
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    return np.vstack([c * u + s * v, -s * u + c * v, n])


def slot_ports(spec) -> dict:
    """Each slot port's name -> its mouth's offset (x, y) in the section and its outward normal (own axes)."""
    names = {"+x": "x", "-x": "-x", "+y": "y", "-y": "-y"}
    w, h = spec.w.value, spec.h.value
    out, counts = {}, {}
    for side, o in spec.slots():
        k = counts.get(side, 0)
        counts[side] = k + 1
        sign = 1.0 if side.startswith("+") else -1.0
        r = (sign * w / 2, o) if side.endswith("x") else (o, sign * h / 2)
        normal = (sign, 0.0) if side.endswith("x") else (0.0, sign)
        out[f"slot_{names[side]}{k}"] = (r, normal)
    return out


@dataclasses.dataclass
class Section:
    A: float
    Ix: float  # about own x: resists bending along own y
    Iy: float  # about own y: resists bending along own x
    J: float
    E: float
    G: float


def section_of(spec) -> Section:
    return Section(spec.area.value, spec.ix.value, spec.iy.value, spec.j.value, E_AL, G_AL)


def _moment(r, F) -> np.ndarray:
    return np.cross(np.array([r[0], r[1], 0.0]), F)


def cantilever(sec: Section, a: float, F, r) -> np.ndarray:
    """Own-axes displacement of the point at section offset `r`, height `a`, of a cantilever fixed at z = 0 with the
    force `F` (own axes) acting there (Timoshenko: exact for a point load on a uniform beam)."""
    F = np.asarray(F, float)
    Mx, My, Mz = _moment(r, F)
    Fx, Fy, Fz = F
    ux = Fx * a ** 3 / (3 * sec.E * sec.Iy) + My * a ** 2 / (2 * sec.E * sec.Iy) + Fx * a / (KAPPA * sec.G * sec.A)
    ty = Fx * a ** 2 / (2 * sec.E * sec.Iy) + My * a / (sec.E * sec.Iy)
    uy = Fy * a ** 3 / (3 * sec.E * sec.Ix) - Mx * a ** 2 / (2 * sec.E * sec.Ix) + Fy * a / (KAPPA * sec.G * sec.A)
    tx = -Fy * a ** 2 / (2 * sec.E * sec.Ix) + Mx * a / (sec.E * sec.Ix)
    u = np.array([ux, uy, Fz * a / (sec.E * sec.A)])
    t = np.array([tx, ty, Mz * a / (sec.G * sec.J)])
    return u + np.cross(t, np.array([r[0], r[1], 0.0]))


def fixed_fixed(sec: Section, L: float, F, r) -> np.ndarray:
    """The same at mid-span of a beam fixed at both ends: each half a beam of l = L/2 fixed at its far end, the two
    halves' couplings cancelling; translation 24EI/(l³(1+Φ)), rotation 2(4+Φ)EI/(l(1+Φ)), Φ = 12EI/(κGAl²)."""
    F = np.asarray(F, float)
    Mx, My, Mz = _moment(r, F)
    Fx, Fy, Fz = F
    l = L / 2
    py = 12 * sec.E * sec.Iy / (KAPPA * sec.G * sec.A * l * l)
    px = 12 * sec.E * sec.Ix / (KAPPA * sec.G * sec.A * l * l)
    ux = Fx * l ** 3 * (1 + py) / (24 * sec.E * sec.Iy)
    uy = Fy * l ** 3 * (1 + px) / (24 * sec.E * sec.Ix)
    ty = My * l * (1 + py) / (2 * (4 + py) * sec.E * sec.Iy)
    tx = Mx * l * (1 + px) / (2 * (4 + px) * sec.E * sec.Ix)
    u = np.array([ux, uy, Fz * l / (2 * sec.E * sec.A)])
    t = np.array([tx, ty, Mz * l / (2 * sec.G * sec.J)])
    return u + np.cross(t, np.array([r[0], r[1], 0.0]))


def simply_supported(sec: Section, L: float, F) -> np.ndarray:
    """Mid-span of a beam pinned at both ends, a force across it through its axis: F·L³/(48EI) + F·L/(4κGA)."""
    Fx, Fy, _ = F
    shear = L / (4 * KAPPA * sec.G * sec.A)
    return np.array([Fx * (L ** 3 / (48 * sec.E * sec.Iy) + shear), Fy * (L ** 3 / (48 * sec.E * sec.Ix) + shear),
                     0.0])


# --- the solves, spied -----------------------------------------------------------------------------------------------


@contextmanager
def solves():
    """Every `frame.solve` holds runs: `(frame, fixed, loads, solution)`."""
    seen = []
    real = kstruct.solve

    def spy(frame, fixed, loads, **kw):
        sol = real(frame, fixed, loads, **kw)
        seen.append((frame, fixed, loads, sol))
        return sol

    with mock.patch.object(kstruct, "solve", spy):
        yield seen


def assert_balanced(frame, loads, sol):
    """The reactions balance the loads: Σ F = 0 and Σ (M + p x F) = 0 about the origin."""
    total = np.zeros(6)
    scale_f, scale_p = 1e-9, 1.0
    for k, f in list(loads.items()) + list(sol.reactions.items()):
        p = np.asarray(frame.nodes[k], float)
        total[:3] += f[:3]
        total[3:] += f[3:] + np.cross(p, f[:3])
        scale_f = max(scale_f, float(np.abs(f[:3]).max()), float(np.abs(f[3:]).max()) / 1e3)
        scale_p = max(scale_p, float(np.abs(p).max()))
    assert np.abs(total[:3]).max() <= 1e-6 * scale_f, (total, loads, sol.reactions)
    assert np.abs(total[3:]).max() <= 1e-6 * scale_f * scale_p * 10, (total, loads, sol.reactions)


def no_crash(result):
    assert not [d for d in result.diagnostics if d.code == "user-code-error"], result.diagnostics


def load_u(frame, loads, sol) -> np.ndarray:
    [k] = list(loads)
    return np.asarray(sol.u[k][:3], float)


# --- the models ------------------------------------------------------------------------------------------------------


def beam_assembly(spec, L, axis, turn, port, force, supports, *, deflection=None, weight=False, extra=()):
    """An assembly of one extrusion placed `.at(0, 0, 0, turn, axis=axis)`, `force` (world, N) at `port` ("top" or a
    slot) as a short Load, held by `supports` (("bottom", "fixed"), ...)."""

    class Beam(Assembly):
        def build(self):
            ext = (Extrusion(spec.name, length=L * mm) if fd.EXTRUSIONS.get(spec.name) is spec else
                   Extrusion(spec=spec, length=L * mm))
            self.beam = ext.at(0 * mm, 0 * mm, 0 * mm, turn * deg, axis=axis)

        def checks(self):
            loads = [Load(getattr(self.beam, port), tuple(f * N for f in force), kind="short"), *extra]
            if weight:
                loads.append("weight")
            yield holds(self.beam, loads=loads,
                        supports=[Support(getattr(self.beam, p), kind) for p, kind in supports],
                        deflection=deflection)

    return Beam()


def examples(n: int) -> int:
    """`n` under the derandomized `ci` profile (each build is a few tenths of a second); the profile's own count
    (`fuzz`: 1000) when hunting."""
    return min(n, settings.default.max_examples) if settings.default.derandomize else settings.default.max_examples


finite = dict(allow_nan=False, allow_infinity=False)
lengths = st.floats(60, 600, **finite)
turns = st.floats(-180, 180, **finite)
directions = st.tuples(*[st.floats(-1, 1, **finite)] * 3).filter(lambda v: math.sqrt(sum(c * c for c in v)) > 0.2)
axes = st.one_of(st.sampled_from(sorted(NAMED)), directions)
forces = st.tuples(*[st.floats(-40, 40, **finite)] * 3).filter(lambda f: max(abs(c) for c in f) > 0.5)


def _build(assembly, profile=None):
    with solves() as seen:
        result = build(assembly, profile) if profile is not None else build(assembly)
    no_crash(result)
    [c] = [c for c in result.checks if c.name.startswith("holds")]
    return result, c, list(seen)


# --- 1. a cantilever, any profile, pose, port and force: the Timoshenko closed form, vector by vector ------------


@settings(max_examples=examples(25))
@given(st.sampled_from(PROFILES), lengths, axes, turns, st.data(), forces, st.floats(0.3, 3, **finite))
def test_a_cantilever_moves_its_load_point_as_timoshenko_says(name, L, axis, turn, data, force, ratio):
    spec = fd.EXTRUSIONS[name]
    port = data.draw(st.sampled_from(["top", *slot_ports(spec)]), label="port")
    R = own_axes(axis, turn)
    if port == "top":
        r, a = (0.0, 0.0), L
    else:
        r, a = slot_ports(spec)[port][0], L / 2
    expected = R.T @ cantilever(section_of(spec), a, R @ np.asarray(force, float), r)
    size = float(np.linalg.norm(expected))
    assume(abs(ratio - 1) > 1e-3)
    limit = ratio * size
    _, c, seen = _build(beam_assembly(spec, L, axis, turn, port, force, [("bottom", "fixed")],
                                      deflection=limit * mm))
    assert len(seen) == 2  # one case, both bounds: a single member has no joints to tell them apart
    for frame, fixed, loads, sol in seen:
        assert_balanced(frame, loads, sol)
        u = load_u(frame, loads, sol)
        assert np.allclose(u, expected, rtol=1e-5, atol=1e-7 * size + 1e-12), (u, expected)
        [(ground, reaction)] = sol.reactions.items()  # determinate: the support takes -F and -(p - s) x F
        [(k, f)] = loads.items()
        arm = np.subtract(frame.nodes[k], frame.nodes[ground])
        assert np.allclose(reaction[:3], -np.asarray(force), atol=1e-6 * max(map(abs, force)))
        assert np.allclose(reaction[3:], -np.cross(arm, force), atol=1e-6 * max(map(abs, force)) * (L + 100))
    assert c.measured.value == pytest.approx(size, rel=1e-5)
    assert c.passed == (ratio > 1), c.message  # the deflection limit decides it: the stresses are far below
    if not c.passed:
        assert "deflects" in c.message and "even with its joints rigid" in c.message, c.message


# --- 2. F·L³/(k·E·I) with the right I, within the shear term --------


def _zero_offset_slot(spec, along: int):
    """A slot port whose mouth's normal is own x (`along` 0) or own y (1) and lies on the section's axis."""
    for p, (r, normal) in slot_ports(spec).items():
        if abs(normal[along]) == 1 and abs(r[1 - along]) < 1e-9:
            return p, r
    return None, None


@settings(max_examples=examples(25))
@given(st.sampled_from(PROFILES), lengths, axes, turns, st.sampled_from(["cantilever", "pinned", "fixed"]),
       st.sampled_from([0, 1]), st.sampled_from([-1.0, 1.0]), st.floats(1, 60, **finite))
def test_a_principal_load_deflects_f_l3_over_k_e_i_with_the_i_across_it(name, L, axis, turn, held, along, sign, F):
    """k 3 at a cantilever's tip, 48 and 192 at mid-span pinned or fixed at both ends; I Iy for a load along the
    section's x (its w side), Ix along its y; the measured deflection between F·L³/(k·E·I) and that plus the shear
    term F·L/(κGA) (cantilever) or F·L/(4κGA)."""
    spec = fd.EXTRUSIONS[name]
    R = own_axes(axis, turn)
    I = spec.iy.value if along == 0 else spec.ix.value
    if held == "cantilever":
        port, k, shear = "top", 3, F * L / (KAPPA * G_AL * spec.area.value)
        supports = [("bottom", "fixed")]
    else:
        port, _ = _zero_offset_slot(spec, along)
        assume(port is not None)
        k, shear = (48 if held == "pinned" else 192), F * L / (4 * KAPPA * G_AL * spec.area.value)
        supports = [("bottom", held), ("top", held)]
    force = tuple(sign * F * R[along])
    _, c, seen = _build(beam_assembly(spec, L, axis, turn, port, force, supports))
    assert c.measured is not None, c.message
    bending = F * L ** 3 / (k * E_AL * I)
    for frame, _, loads, sol in seen:
        assert_balanced(frame, loads, sol)
        u = load_u(frame, loads, sol)
        along_u = float(u @ R[along]) * sign
        assert bending * (1 - 1e-6) <= along_u <= (bending + shear) * (1 + 1e-6), (along_u, bending, shear)
        assert along_u == pytest.approx(bending + shear, rel=1e-5)
        if held != "pinned":  # FREE-TWIST (see test_free_twist_is_left_where_it_is): pinned at both ends the beam
            # is free to twist about its axis, and the solve leaves an arbitrary share of that twist in its answer
            assert np.linalg.norm(u - float(u @ R[along]) * R[along]) <= 1e-6 * (bending + shear)
    if held != "pinned":  # FREE-TWIST: the measured deflection reads that twist too (up to about 1% over)
        assert c.measured.value == pytest.approx(bending + shear, rel=1e-5)


@pytest.mark.xfail(strict=True, reason="FREE-TWIST: a free motion the loads do no work on (a beam pinned at both "
                   "ends twisting about its axis) is not left where it is: frame._equilibrium's answer is orthogonal "
                   "to it in its diagonally scaled reduced space, not zero along it, so the load point moves across "
                   "the load and holds' deflection reads 0.37% over F·L³/(48EI) + F·L/(4κGA)")
def test_free_twist_is_left_where_it_is():
    """The minimal repro: a 60mm HFS5-2020 pinned at both ends, 1N at its slot_x0 mouth along its normal (through
    its axis: no torque). The load point moves 1.2573e-5mm along the load (exact) and 1.08e-6mm across it."""
    spec = fd.EXTRUSIONS["HFS5-2020"]
    _, c, seen = _build(beam_assembly(spec, 60, "+z", 0, "slot_x0", (-1, 0, 0), [("bottom", "pinned"),
                                                                                 ("top", "pinned")]))
    expected = 60 ** 3 / (48 * E_AL * spec.iy.value) + 60 / (4 * KAPPA * G_AL * spec.area.value)
    frame, _, loads, sol = seen[0]
    assert abs(load_u(frame, loads, sol)[1]) <= 1e-6 * expected
    assert c.measured.value == pytest.approx(expected, rel=1e-5)


# --- 3. fixed at both ends, any slot, any force: the guided halves ----------------------------------------------------


@settings(max_examples=examples(20))
@given(st.sampled_from(PROFILES), lengths, axes, turns, st.data(), forces)
def test_a_beam_fixed_at_both_ends_moves_its_slot_as_its_halves_say(name, L, axis, turn, data, force):
    spec = fd.EXTRUSIONS[name]
    port = data.draw(st.sampled_from(sorted(slot_ports(spec))), label="port")
    R = own_axes(axis, turn)
    r = slot_ports(spec)[port][0]
    expected = R.T @ fixed_fixed(section_of(spec), L, R @ np.asarray(force, float), r)
    _, c, seen = _build(beam_assembly(spec, L, axis, turn, port, force, [("bottom", "fixed"), ("top", "fixed")]))
    assert seen, c.message
    for frame, _, loads, sol in seen:
        assert_balanced(frame, loads, sol)
        u = load_u(frame, loads, sol)
        size = float(np.linalg.norm(expected))
        assert np.allclose(u, expected, rtol=1e-5, atol=1e-7 * size + 1e-12), (u, expected)
    assert c.measured.value == pytest.approx(float(np.linalg.norm(expected)), rel=1e-5)


# --- 4. J (and A, I) only through the catalog section -----------------------------------------------------------------


@settings(max_examples=examples(20))
@given(st.sampled_from(PROFILES), st.floats(0.2, 5, **finite), st.floats(0.5, 2, **finite),
       st.floats(0.5, 2, **finite), lengths, axes, turns, st.data(), forces)
def test_an_extrusions_member_is_its_catalog_section_of_your_own_too(name, kj, ka, ki, L, axis, turn, data, force):
    """A spec of your own (the catalogue's scaled: J by `kj`, A by `ka`, both I by `ki`): every beam of its member
    carries exactly the spec's A, Ix, Iy and J, EN AW-6063's E and Hydro's G; its slot moves as the cantilever
    oracle says with that J (torsion matters at a slot off the axis)."""
    base = fd.EXTRUSIONS[name]

    def q(x, k, dim):
        return Quantity(x.value * k, dim)

    spec = dataclasses.replace(base, name="MY-" + name.split("-")[1], j=q(base.j, kj, base.j.dim),
                               area=q(base.area, ka, "area"), ix=q(base.ix, ki, base.ix.dim),
                               iy=q(base.iy, ki, base.iy.dim))
    port = data.draw(st.sampled_from(sorted(slot_ports(spec))), label="port")
    R = own_axes(axis, turn)
    r = slot_ports(spec)[port][0]
    expected = R.T @ cantilever(section_of(spec), L / 2, R @ np.asarray(force, float), r)
    result, c, seen = _build(beam_assembly(spec, L, axis, turn, port, force, [("bottom", "fixed")]))
    assert result.ok or c.passed is not None
    for frame, _, loads, sol in seen:
        assert frame.beams
        for b in frame.beams:
            assert (b.E, b.G) == (E_AL, G_AL)
            assert b.J == pytest.approx(spec.j.value, rel=1e-12)
            assert b.A == pytest.approx(spec.area.value, rel=1e-12)
            assert sorted((b.Iy, b.Iz)) == pytest.approx(sorted((spec.ix.value, spec.iy.value)), rel=1e-9)
            assert b.Ay == b.Az == pytest.approx(KAPPA * spec.area.value, rel=1e-12)
        assert_balanced(frame, loads, sol)
        u = load_u(frame, loads, sol)
        size = float(np.linalg.norm(expected))
        assert np.allclose(u, expected, rtol=1e-5, atol=1e-7 * size + 1e-12), (u, expected)


# --- 5. turning (and moving) the whole frame changes no verdict: flat and nested twins --------------------------------

_NUMBER = re.compile(r"-?\d+(?:\.\d+)?(?:e[+-]?\d+)?")
_ALONG = re.compile(r"at -?\d+(?:\.\d+)?(?:e[+-]?\d+)?mm along it")


_LD_NOTE = re.compile(r"; \S+ L/d \S+: approximate \(Timoshenko\)")
_LD_WARN = re.compile(r"(; also )?\S+ is not a beam \(L/d \S+, under 2\): outside the beam model, needs FEA(; )?")
_FOLD = re.compile(r"turns it \S+ rad")
_WORST = re.compile(r"the worst member at x(\S+) of its allowable")


def _unit(message: str) -> float:
    """The last printed digit's unit of a message's worst use (x0.00789: 1e-5)."""
    text = _WORST.search(message).group(1)
    mantissa, _, exp = text.partition("e")
    places = len(mantissa.split(".")[1]) if "." in mantissa else 0
    return 10.0 ** (-places + (int(exp) if exp else 0))


def _component_rotation(seen) -> float:
    """holds' "folds" figure: the largest rotation component (world axes) over every solve."""
    return max((float(np.abs(sol.u[:, 3:]).max()) for *_, sol in seen), default=0.0)


def _rotation(seen) -> float:
    """The largest rotation's size over every solve (any axes)."""
    return max((float(np.linalg.norm(sol.u[:, 3:], axis=1).max()) for *_, sol in seen), default=0.0)


def _same_verdict(a, b, seen_a=(), seen_b=()):
    if a.measured is None or b.measured is None:
        assert a.measured is None and b.measured is None
    else:
        assert a.measured.value == pytest.approx(b.measured.value, rel=1e-6, abs=1e-12)
    assert _rotation(seen_a) == pytest.approx(_rotation(seen_b), rel=1e-6, abs=1e-15)
    if (_component_rotation(seen_a) > 0.1) != (_component_rotation(seen_b) > 0.1):
        # FOLD (see test_a_fold_does_not_depend_on_the_frames_turn): "folds" reads the largest rotation component
        # in world axes, so the pose decides it; the rest of the verdict then differs with it
        return
    ua, ub = (float(_WORST.search(m).group(1)) if _WORST.search(m) else None for m in (a.message, b.message))
    if ua is not None and ub is not None and max(ua, ub) <= 1e-9:
        # ZONE-BLIND: no station read a stress (every one in a zone); LD-NOISE (see
        # test_a_short_beams_l_over_d_does_not_depend_on_its_pose): its L/d then takes its depth from a rounding-noise
        # moment's direction, so needs-fea comes and goes with the pose
        assert (a.passed, a.code) == (b.passed, b.code), (a.message, b.message)
        return
    if ua is not None and ub is not None and max(ua, ub) > 1e-9 and abs(ua - ub) > 1.01 * _unit(a.message):
        # (under 1e-9: rounding, ZONE-BLIND's member whose every station is in a zone)
        # STATION-TIE (see test_the_peak_under_a_point_load_is_read): a station touching a beam's end is read on
        # that beam (its end's forces, the peak under a load) or not as the float overlap rounds, which the pose
        # sets; the worst use moves by up to the peak's share, and the pass/fail with it only where it crosses 1
        assert ua == pytest.approx(ub, rel=0.35), (a.message, b.message)
        if (ua > 1) == (ub > 1):
            assert (a.passed, a.code) == (b.passed, b.code), (a.message, b.message)
        return
    # LD-NOISE: L/d's depth is read at whichever station ties for the peak (or along a noise gradient), so its
    # figure, its "approximate" note and needs-fea come and go with the pose
    no_ld = lambda w: None if w == "needs-fea" else w  # noqa: E731
    assert (a.passed, a.code, no_ld(a.warns)) == (b.passed, b.code, no_ld(b.warns)), (a.message, b.message)
    # where along it the worst station is: a tie between two stations of equal stress (a beam fixed at both ends,
    # loaded at mid-span) is broken by the stations' order, which the member's axis sign (the world's) sets
    a_msg, b_msg = (_ALONG.sub("at # along it", m) for m in (a.message, b.message))
    # FOLD: the figure "folds" prints is the largest rotation component, which the pose sets
    a_msg, b_msg = (_FOLD.sub("turns it # rad", m) for m in (a_msg, b_msg))
    a_msg, b_msg = (_LD_NOTE.sub("", _LD_WARN.sub("", m)) for m in (a_msg, b_msg))

    def skeleton(m):  # numbers out, paths flat, and the brackets LD-NOISE's removed warning leaves
        m = _NUMBER.sub("#", m.replace(".inner.", ".").replace("inner.", ""))
        return " ".join(m.replace("(", " ").replace(")", " ").split())

    assert skeleton(a_msg) == skeleton(b_msg), (a.message, b.message)
    for x, y in zip(_NUMBER.findall(a_msg), _NUMBER.findall(b_msg)):  # printed to 3 figures: a last digit
        last = 10.0 ** -(len(x.split("e")[0].split(".")[1]) if "." in x.split("e")[0] else 0)
        assert float(x) == pytest.approx(float(y), rel=0.01, abs=1.5 * last), (a.message, b.message)


# SQUARE-T (see test_a_square_sections_torsion_stress_does_not_depend_on_its_turn): a section whose two second
# moments are equal (2020, 4040, 3030) reads its torsion stress's wall t along arbitrary principal axes, so turning it
# changes its stress; the twins below take the profiles with two different I's
OBLONG = [p for p in PROFILES if fd.EXTRUSIONS[p].ix.value != fd.EXTRUSIONS[p].iy.value]


@settings(max_examples=examples(15))
@given(st.sampled_from(OBLONG), lengths, axes, turns, st.data(),
       st.tuples(*[st.floats(-3000, 3000, **finite)] * 3).filter(lambda f: max(abs(c) for c in f) > 0.5),
       st.sampled_from(["cantilever", "fixed"]), st.booleans(),
       st.tuples(*[st.floats(-500, 500, **finite)] * 3), turns, axes)
def test_turning_the_whole_frame_changes_no_verdict(name, L, axis, turn, data, force, held, weight, at, spin,
                                                    outer_axis):
    """The beam with its holds in an Inner assembly, built flat and placed in a parent at `at`, turned `spin` (about
    z only when its weight is a load: gravity does not turn with it; any `outer_axis` otherwise): the same pass/fail,
    code, warning, deflection and message. Loads up to 3kN, so stress and buckling fail sometimes."""
    spec = fd.EXTRUSIONS[name]
    port = data.draw(st.sampled_from(["top", *slot_ports(spec)] if held == "cantilever" else sorted(slot_ports(spec))),
                     label="port")
    supports = [("bottom", "fixed")] if held == "cantilever" else [("bottom", "fixed"), ("top", "fixed")]
    inner = beam_assembly(spec, L, axis, turn, port, force, supports, weight=weight)
    Inner = type(inner)

    class Outer(Assembly):
        def build(self):
            self.inner = Inner().at(at[0] * mm, at[1] * mm, at[2] * mm, spin * deg,
                                    axis=None if weight else outer_axis)

    _, flat, seen_flat = _build(Inner())
    _, nested, seen = _build(Outer())
    _same_verdict(flat, nested, seen_flat, seen)
    for frame, _, loads, sol in seen:
        assert_balanced(frame, loads, sol)


def _torqued_post(turn, name="HFS5-2020"):
    class Post(Assembly):
        def build(self):
            self.beam = Extrusion(name, length=100 * mm).at(0 * mm, 0 * mm, 0 * mm, turn * deg)

        def checks(self):
            yield holds(self.beam, loads=Load(self.beam.top, (0.01 * N, 0 * N, 0 * N),
                                              moment=(0 * N * mm, 0 * N * mm, 1000 * N * mm), kind="short"),
                        supports=Support(self.beam.bottom, "fixed"))

    return Post()


@pytest.mark.xfail(strict=True, reason="SQUARE-T: kernel.structure._stress takes the torsion stress's wall t as "
                   "min(extent along e1, extent along e2), the section's principal axes; a square section's (Ix = Iy: "
                   "HFS5-2020, -4040, HFS6-3030, a printed square bar) are arbitrary (the world's, not its outline's), "
                   "so turned 30° its t reads 27.3mm, not 20mm, and its stress rises up to √2 at 45°")
def test_a_square_sections_torsion_stress_does_not_depend_on_its_turn():
    """The minimal repro: a 100mm HFS5-2020 post, fixed at its foot, 1N·m about its axis at its top: x0.898 of its
    allowable upright, x1.23 turned 30° (fails), x1.27 turned 45°."""
    def use(turn):
        [c] = build(_torqued_post(turn)).checks
        return c.passed, float(c.message.split("the worst member at x")[1].split(" ")[0])

    assert use(30) == use(0)
    assert use(45) == use(0)


# --- 6. E1 printed members: a solid PETG bar, sliced, unchanged by R1 -------------------------------------------------

SOLID = Profile(process="fdm", material="petg", infill=1.0)
E_PETG, G_PETG = 1500.0, 1500.0 / 2.6


def saint_venant(a: float, b: float) -> float:
    """J of a solid a x b rectangle (a ≥ b), the series (Timoshenko & Goodier)."""
    a, b = max(a, b), min(a, b)
    s = sum(math.tanh(n * math.pi * a / (2 * b)) / n ** 5 for n in range(1, 60, 2))
    return a * b ** 3 / 3 * (1 - 192 / math.pi ** 5 * b / a * s)


def _bar(length, width, thickness):
    class Bar(Part):
        """A PETG bar along its own x, printed flat; root at its -x end, tip and a corner at its +x end."""

        process = "fdm"
        material = "petg"

        def build(self):
            self.body = Box(length * mm, width * mm, thickness * mm)
            mid = thickness / 2 * mm
            self.root_frame = Datum.frame(at=(-length / 2 * mm, 0 * mm, mid), normal="-x")
            self.tip_frame = Datum.frame(at=(length / 2 * mm, 0 * mm, mid), normal="+x")
            self.corner_frame = Datum.frame(at=(length / 2 * mm, width / 2 * mm, mid), normal="+x")
            self.port("root", self.root_frame)
            self.port("tip", self.tip_frame)
            self.port("corner", self.corner_frame)

    return Bar()


@settings(max_examples=examples(15))
@given(st.floats(60, 160, **finite), st.floats(5, 20, **finite), st.floats(4, 12, **finite), axes, turns,
       st.sampled_from(["tip", "corner"]), st.floats(-1, 1, **finite), st.floats(-1, 1, **finite))
def test_a_printed_bar_bends_and_twists_as_its_rectangle_says(length, width, thickness, axis, turn, port, fy, fz):
    """A solid PETG bar (infill 1) along its own x, fixed at its root, a force across it at its tip or a corner of
    its end (own y, z): EI and κGA of its w x t rectangle, Saint-Venant's J (Roark's fit, which the slice uses, is
    within 0.5%). Placed anywhere: its print direction turns with it, so its E is along its layers."""
    assume(abs(fy) + abs(fz) > 0.05)
    R = own_axes(axis, turn)
    w, t, L = width, thickness, length
    # the section in the oracle's terms: its x own y (w), its y own z (t), its axis own x
    sec = Section(w * t, w * t ** 3 / 12, t * w ** 3 / 12, saint_venant(w, t), E_PETG, G_PETG)
    r = (0.0, 0.0) if port == "tip" else (w / 2, 0.0)
    expected_own = cantilever(sec, L, (fy, fz, 0.0), r)  # (own y, own z, own x)
    expected = R.T @ np.array([expected_own[2], expected_own[0], expected_own[1]])
    force = tuple(R.T @ np.array([0.0, fy, fz]))
    bar = _bar(length, width, thickness)

    class Holder(Assembly):
        def build(self):
            self.bar = bar.at(0 * mm, 0 * mm, 0 * mm, turn * deg, axis=axis)

        def checks(self):
            yield holds(self.bar, loads=Load(getattr(self.bar, port), tuple(f * N for f in force), kind="short"),
                        supports=Support(self.bar.root, "fixed"))

    _, c, seen = _build(Holder(), SOLID)
    assert seen, c.message
    for frame, _, loads, sol in seen:
        assert_balanced(frame, loads, sol)
        u = load_u(frame, loads, sol)
        size = float(np.linalg.norm(expected))
        assert np.allclose(u, expected, rtol=0.01, atol=0.01 * size), (u, expected)
    assert c.measured.value == pytest.approx(float(np.linalg.norm(expected)), rel=0.01)


# --- 7. any supports and loads: never a built-in exception, and every solve balances ----------------------------------

kinds = st.sampled_from(["fixed", "pinned"])


@settings(max_examples=examples(25))
@given(st.sampled_from(PROFILES), lengths, axes, turns, st.data())
def test_any_supports_and_loads_never_raise_and_always_balance(name, L, axis, turn, data):
    spec = fd.EXTRUSIONS[name]
    ports = ["top", "bottom", *slot_ports(spec)]
    supports = data.draw(st.lists(st.tuples(st.sampled_from(ports), kinds), min_size=1, max_size=3,
                                  unique_by=lambda s: s[0]), label="supports")
    loads = data.draw(st.lists(st.tuples(st.sampled_from(ports), forces,
                                         st.one_of(st.none(), st.tuples(*[st.floats(-5000, 5000, **finite)] * 3)),
                                         st.sampled_from(["short", "sustained"])), min_size=1, max_size=3),
                      label="loads")
    weight = data.draw(st.booleans(), label="weight")
    limit = data.draw(st.one_of(st.none(), st.floats(0.001, 10, **finite)), label="deflection")

    class Any(Assembly):
        def build(self):
            self.beam = Extrusion(name, length=L * mm).at(0 * mm, 0 * mm, 0 * mm, turn * deg, axis=axis)

        def checks(self):
            items = [Load(getattr(self.beam, p), tuple(f * N for f in force), kind=kind,
                          moment=None if m is None else tuple(x * N * mm for x in m))
                     for p, force, m, kind in loads]
            yield holds(self.beam, loads=items + (["weight"] if weight else []),
                        supports=[Support(getattr(self.beam, p), k) for p, k in supports],
                        deflection=None if limit is None else limit * mm)

    _, c, seen = _build(Any())
    assert c.message
    for frame, _, loads_, sol in seen:
        assert_balanced(frame, loads_, sol)
    if c.measured is not None:
        assert math.isfinite(c.measured.value) and c.measured.value >= 0
        if limit is not None and c.passed:
            assert c.measured.value <= limit * (1 + 1e-9)


# --- the bugs the twins found, pinned --------------------------------------------------------------------------------


@pytest.mark.xfail(strict=True, reason="FOLD: kernel.structure._readings takes a reading's rotation as "
                   "np.abs(sol.u[:, 3:]).max(), the largest component in world axes, not the largest rotation's size: "
                   "a 0.12 rad fold turned 45° about z reads 0.085 rad and passes")
def test_a_fold_does_not_depend_on_the_frames_turn():
    """The minimal repro: a 150 x 10 x 6 solid PETG arm, fixed at its root, 2.9N down at its tip, in a room turned
    `spin` about z: it folds (0.12 rad) at 0° and 20°, and passes (x0.366) at 45°."""
    class Arm(Assembly):
        def build(self):
            self.bar = _bar(150, 10, 6)

        def checks(self):
            yield holds(self.bar, loads=Load(self.bar.tip, (0 * N, 0 * N, -2.9 * N), kind="short"),
                        supports=Support(self.bar.root, "fixed"))

    def verdict(spin):
        class Room(Assembly):
            def build(self):
                self.arm = Arm().at(0 * mm, 0 * mm, 0 * mm, spin * deg)

        [c] = build(Room(), SOLID).checks
        return c.passed, c.message.startswith("folds")

    assert verdict(0) == (False, True)
    assert verdict(45) == verdict(0)


@pytest.mark.xfail(strict=True, reason="STATION-TIE: a member's stress is read at its slice stations only (never at "
                   "a beam's end, where a point load's moment peaks), and a station touching a beam's end is read on "
                   "it (with that end's forces) only when kernel.members._beam's float overlap rounds above 0, so the "
                   "pose decides it: a 477mm HFS5-2040 fixed at both ends reads x0.00266 flat and x0.00271 nested in a "
                   "parent turned 1° about x")
def test_the_worst_stress_does_not_depend_on_the_frames_pose():
    spec = fd.EXTRUSIONS["HFS5-2040"]
    Inner = type(beam_assembly(spec, 477, "+x", 1.0, "slot_-x0", (0, 1, 0), [("bottom", "fixed"), ("top", "fixed")]))

    class Outer(Assembly):
        def build(self):
            self.inner = Inner().at(0 * mm, 0 * mm, 0 * mm, 1 * deg, axis="+x")

    _, flat, _ = _build(Inner())
    _, nested, _ = _build(Outer())
    assert _WORST.search(flat.message).group(1) == _WORST.search(nested.message).group(1), (flat.message,
                                                                                            nested.message)


@pytest.mark.xfail(strict=True, reason="STATION-TIE: the peak bending stress under a point load (P·L/4·c/I at "
                   "mid-span) is never read: the stations within a section depth of the load are skipped as its "
                   "Saint-Venant zone ('the joint check covers it', but no check covers a Load's or a Support's) and "
                   "the next is a station's width further, so a 400mm HFS5-2020 pinned at both ends, 100N at mid-span, "
                   "reads 10.8MPa against 13.5MPa (x0.80; fixed at both ends x0.67)")
@pytest.mark.parametrize("held, k", [("pinned", 4), ("fixed", 8)])
def test_the_peak_under_a_point_load_is_read(held, k):
    spec = fd.EXTRUSIONS["HFS5-2020"]
    _, c, _ = _build(beam_assembly(spec, 400, "+z", 0, "slot_x0", (-100, 0, 0), [("bottom", held), ("top", held)]))
    read = [i for i in c.inputs if "short loads, rigid" in i.name][0].value.value
    assert read >= 0.95 * 100 * 400 / k * 10 / spec.iy.value, read


@pytest.mark.xfail(strict=True, reason="ZONE-BLIND: every station within a section depth of a support or a load is "
                   "skipped as a Saint-Venant zone (kernel.structure._readings' `zone`), and nothing rates the member "
                   "there; a short beam whose stations all lie in zones reads no stress at all: a 94mm HFS5-2040 "
                   "cantilever with 50kN at its mid slot passes at x5e-13 of its allowable (M·c/I at its foot 916MPa)")
def test_a_short_cantilever_reads_its_foots_stress():
    spec = fd.EXTRUSIONS["HFS5-2040"]
    _, c, _ = _build(beam_assembly(spec, 94, "+z", 0, "slot_y0", (0, 50000, 0), [("bottom", "fixed")]))
    assert not c.passed, c.message


@pytest.mark.xfail(strict=True, reason="LD-NOISE: kernel.structure._stress takes a station's depth (L/d's d) along its "
                   "bending gradient, and the member's governing depth from its most stressed station, zones too; "
                   "where no station carries a moment (ZONE-BLIND) that gradient is rounding noise, so a 66mm "
                   "HFS5-2080 fixed at both ends reads L/d under 2 (needs-fea) flat and L/d 2 (approximate) nested "
                   "in a parent turned to +x; with stress read, the depth of whichever station ties for the peak")
def test_a_short_beams_l_over_d_does_not_depend_on_its_pose():
    spec = fd.EXTRUSIONS["HFS5-2080"]
    Inner = type(beam_assembly(spec, 66, "+x", -154.0, "slot_-x0", (713, 0, -2073),
                               [("bottom", "fixed"), ("top", "fixed")]))

    class Outer(Assembly):
        def build(self):
            self.inner = Inner().at(0 * mm, 0 * mm, 9 * mm, 0 * deg, axis="+x")

    _, flat, _ = _build(Inner())
    _, nested, _ = _build(Outer())
    assert flat.warns == nested.warns, (flat.message, nested.message)
